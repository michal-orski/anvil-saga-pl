"""Synthetic Steam discovery / frontend tests, no real game installation required."""
import csv
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools.game_launcher import (
    discover_games, normalized_path, select_game, steam_libraries, vdf_fields,
)
from tools.anvilsaga import entries, get_locale
from test_patcher import make_synthetic_resource

ROOT = Path(__file__).resolve().parents[1]
LAUNCHER = ROOT / "tools" / "game_launcher.py"


class TestSteamDiscovery(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.primary = self.base / "steam client"
        self.external = self.base / "other drive" / "Games Steam"
        self.primary.joinpath("steamapps").mkdir(parents=True)
        self.external.joinpath("steamapps").mkdir(parents=True)

    def _game(self, lib: Path, folder: str = "Anvil Saga") -> Path:
        game = lib / "steamapps/common" / folder
        asset = game / "Anvil Saga_Data/resources.assets"
        asset.parent.mkdir(parents=True, exist_ok=True)
        asset.write_bytes(b"not a real asset, discovery checks only existence")
        return game

    def _manifest(self, lib: Path, install_dir: str) -> None:
        (lib / "steamapps/appmanifest_1587540.acf").write_text(
            f'"AppState"\n{{\n "appid" "1587540"\n "installdir" "{install_dir}"\n}}\n',
            encoding="utf-8",
        )

    def test_autodetect_second_library_and_custom_installdir(self):
        actual = self._game(self.external, "Chosen Custom Folder")
        self._manifest(self.external, "Chosen Custom Folder")
        self.primary.joinpath("steamapps/libraryfolders.vdf").write_text(
            '"libraryfolders"\n{\n "0" { "path" "' + str(self.primary) + '" }\n'
            ' "1" { "path" "' + str(self.external) + '" "apps" { "1587540" "1" } }\n}\n',
            encoding="utf-8",
        )
        games = discover_games(platform_name="linux", environ={"STEAM_PATH": str(self.primary)},
                               home=self.base / "unused-home")
        self.assertEqual(games, [actual.resolve()])

    def test_debian_installation_and_flatpak_roots(self):
        home = self.base / "home"
        native = home / ".steam/debian-installation"
        flatpak = home / ".var/app/com.valvesoftware.Steam/.local/share/Steam"
        game_a = self._game(native)
        game_b = self._game(flatpak)
        games = discover_games(platform_name="linux", environ={}, home=home)
        self.assertEqual(set(games), {game_a.resolve(), game_b.resolve()})

    def test_explicit_steam_path_limits_search_even_if_home_has_game(self):
        selected = self._game(self.primary)
        home = self.base / "user-home"
        self._game(home / ".steam/debian-installation")
        found = discover_games(platform_name="linux",
                               environ={"STEAM_PATH": str(self.primary)}, home=home)
        self.assertEqual(found, [selected.resolve()])

    def test_windows_root_via_configured_steam_path(self):
        game = self._game(self.primary)
        games = discover_games(platform_name="win32", environ={"STEAM_PATH": str(self.primary)},
                               home=self.base / "unused-home")
        self.assertEqual(games, [game.resolve()])

    def test_windows_vdf_escaped_backslash(self):
        path = self.primary / "steamapps/libraryfolders.vdf"
        path.write_text('"libraryfolders" { "0" { "path" "D:\\\\SteamLibrary" } }', encoding='utf-8')
        self.assertIn(("path", r"D:\SteamLibrary"), vdf_fields(path))

    def test_env_override_is_first_and_duplicates_are_removed(self):
        game = self._game(self.primary)
        games = discover_games(platform_name="linux",
                               environ={"STEAM_PATH": str(self.primary),
                                        "ANVIL_SAGA_GAME_DIR": str(game)},
                               home=self.base / "unused-home")
        self.assertEqual(games, [game.resolve()])

    def test_dialog_can_select_manual_path_over_autodiscovery(self):
        detected = self._game(self.primary)
        custom = self._game(self.external)
        answers = iter(["m", str(custom)])
        chosen = select_game([detected], interactive=True, input_fn=lambda _: next(answers))
        self.assertEqual(chosen, custom.resolve())

    def test_dialog_can_select_second_detected_game(self):
        a, b = self._game(self.primary), self._game(self.external)
        self.assertEqual(select_game([a, b], interactive=True,
                                     input_fn=lambda _: "2"), b)

    def test_noninteractive_multiple_requires_override(self):
        a, b = self._game(self.primary), self._game(self.external)
        self.assertIsNone(select_game([a, b], interactive=False))

    def test_folder_and_asset_are_valid_game_dir_inputs(self):
        game = self._game(self.primary)
        self.assertEqual(normalized_path(game / "Anvil Saga_Data"), game.resolve())
        self.assertEqual(normalized_path(game / "Anvil Saga_Data/resources.assets"), game.resolve())

    def test_no_game_without_resources_asset(self):
        self._manifest(self.primary, "Anvil Saga")
        self.assertEqual(discover_games(platform_name="linux",
                         environ={"STEAM_PATH": str(self.primary)},
                         home=self.base / "unused-home"), [])


class TestFrontendEndToEnd(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.steam = self.base / "SteamLibrary"
        self.game = self.steam / "steamapps/common/Anvil Saga"
        self.resource = self.game / "Anvil Saga_Data/resources.assets"
        self.resource.parent.mkdir(parents=True)
        make_synthetic_resource(self.resource)
        self.before = hashlib.sha256(self.resource.read_bytes()).hexdigest()
        self.tsv = self.base / "translation.tsv"
        rows = list(entries(get_locale(self.resource).text))
        with self.tsv.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle, delimiter="\t", lineterminator="\n")
            writer.writerow(["line", "key_sha256", "pl"])
            for i, _, keyhash, _ in rows:
                translation = ("Witaj {0} <b>kowalu</b> \\n #apprentice"
                               if i == 2 else f"Przekład {i}")
                writer.writerow([i, keyhash, translation])
        self.env = os.environ.copy()
        for name in ("ANVIL_SAGA_GAME_DIR", "STEAM_PATH", "STEAM_DIR", "STEAMROOT"):
            self.env.pop(name, None)
        self.env["STEAM_PATH"] = str(self.steam)

    def run_launcher(self, *args):
        return subprocess.run([sys.executable, str(LAUNCHER), *args],
                              cwd=self.base, env=self.env, capture_output=True, text=True)

    def test_autodetect_preview_does_not_change_game(self):
        result = self.run_launcher("install", "--non-interactive", "--tsv", str(self.tsv))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Automatycznie wybrano", result.stdout)
        self.assertIn("TRYB PODGLĄDU", result.stdout)
        self.assertEqual(hashlib.sha256(self.resource.read_bytes()).hexdigest(), self.before)

    def test_autodetect_install_and_uninstall_keep_original_hash(self):
        result = self.run_launcher("install", "--non-interactive", "--apply", "--tsv", str(self.tsv))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("ZAINSTALOWANO", result.stdout)
        self.assertNotEqual(hashlib.sha256(self.resource.read_bytes()).hexdigest(), self.before)
        result = self.run_launcher("uninstall", "--non-interactive", "--apply")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(hashlib.sha256(self.resource.read_bytes()).hexdigest(), self.before)

    @unittest.skipIf(os.name == "nt", "Test pliku .sh wymaga powłoki Bash")
    def test_bash_wrapper_autodetects_and_previews(self):
        script = ROOT / "install-linux.sh"
        result = subprocess.run(["bash", str(script), "--non-interactive", "--tsv", str(self.tsv)],
                                cwd=self.base, env=self.env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("TRYB PODGLĄDU", result.stdout)
        self.assertEqual(hashlib.sha256(self.resource.read_bytes()).hexdigest(), self.before)

    def test_explicit_custom_path_is_accepted(self):
        self.env["STEAM_PATH"] = str(self.base / "missing-steam")
        result = self.run_launcher("install", "--game-dir", str(self.game),
                                   "--non-interactive", "--tsv", str(self.tsv))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("TRYB PODGLĄDU", result.stdout)
        self.assertEqual(hashlib.sha256(self.resource.read_bytes()).hexdigest(), self.before)

    def test_env_override_selects_game_even_when_steam_has_another_copy(self):
        alternative = self.base / "manually selected" / "Anvil Saga"
        asset = alternative / "Anvil Saga_Data/resources.assets"
        asset.parent.mkdir(parents=True)
        make_synthetic_resource(asset)
        self.env["ANVIL_SAGA_GAME_DIR"] = str(alternative)
        result = self.run_launcher("install", "--non-interactive", "--tsv", str(self.tsv))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f"Katalog gry: {alternative.resolve()}", result.stdout)
        self.assertEqual(hashlib.sha256(self.resource.read_bytes()).hexdigest(), self.before)

    def test_custom_path_wins_over_detection(self):
        bad = self.base / "other" / "Anvil Saga"
        result = self.run_launcher("install", "--non-interactive", "--game-dir", str(bad),
                                   "--tsv", str(self.tsv))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("BŁĄD", result.stderr)
        self.assertEqual(hashlib.sha256(self.resource.read_bytes()).hexdigest(), self.before)

    def test_windows_wrappers_exist_and_use_platform_agnostic_python(self):
        for name, action in (("install-windows.cmd", "install"),
                             ("uninstall-windows.cmd", "uninstall")):
            code = (ROOT / name).read_text(encoding="utf-8")
            self.assertIn("game_launcher.py", code)
            self.assertIn(action + " %*", code)


if __name__ == "__main__":
    unittest.main()
