#!/usr/bin/env python3
"""User-facing Steam discovery and safe interactive launcher for Anvil Saga PL.

Uses only the Python standard library. The actual patching and backup logic stays
in anvilsaga.py; this frontend never edits resources.assets itself.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Callable, Mapping

ROOT = Path(__file__).resolve().parents[1]
PATCHER = ROOT / "tools" / "anvilsaga.py"
GAME_APPID = "1587540"
GAME_RELATIVE_ASSET = Path("Anvil Saga_Data") / "resources.assets"

# Steam VDF quoted string; backslashes are escapes for paths on Windows.
VDF_FIELD = re.compile(r'"([^"\\]+)"\s+"((?:\\.|[^"\\])*)"')


def vdf_unescape(value: str) -> str:
    # Decode Steam's escaped backslashes and quotes without interpreting \t or \n
    # as control characters in legitimate Windows paths.
    return value.replace('\\\\', '\\').replace('\\"', '"')


def vdf_fields(path: Path) -> list[tuple[str, str]]:
    try:
        contents = path.read_text(encoding="utf-8-sig", errors="replace")
    except (OSError, UnicodeError):
        return []
    return [(name.lower(), vdf_unescape(value)) for name, value in VDF_FIELD.findall(contents)]


def normalized_path(raw: str | Path) -> Path:
    s = str(raw).strip().strip('"').strip("'")
    s = os.path.expandvars(s)
    candidate = Path(s).expanduser().resolve()
    if candidate.name.lower() == "resources.assets" and candidate.parent.name.lower() == "anvil saga_data":
        return candidate.parent.parent
    if candidate.name.lower() == "anvil saga_data":
        return candidate.parent
    return candidate


def valid_game(path: Path) -> bool:
    return (path / GAME_RELATIVE_ASSET).is_file()


def windows_registry_roots() -> list[Path]:
    if sys.platform != "win32":
        return []
    try:
        import winreg
    except ImportError:
        return []
    found = []
    for hive, subkey, value in (
        (winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam", "SteamPath"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Valve\Steam", "InstallPath"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath"),
    ):
        try:
            with winreg.OpenKey(hive, subkey) as k:
                stored, _ = winreg.QueryValueEx(k, value)
                if stored:
                    found.append(Path(stored))
        except OSError:
            pass
    return found


def steam_roots(*, platform_name: str | None = None,
                environ: Mapping[str, str] | None = None,
                home: Path | None = None) -> list[Path]:
    platform_name = platform_name or sys.platform
    environ = os.environ if environ is None else environ
    home = Path.home() if home is None else home
    # When a Steam root is explicitly supplied, treat it as the complete
    # search scope. Otherwise a private/home Steam library can make a test or
    # scripted operation ambiguous even though STEAM_PATH was specified.
    explicit = [Path(environ[key]) for key in ("STEAM_PATH", "STEAM_DIR", "STEAMROOT")
                if environ.get(key)]
    if explicit:
        return unique_paths(explicit)
    raw: list[Path] = []
    if platform_name == "win32":
        if sys.platform == "win32":
            raw += windows_registry_roots()
        for key in ("PROGRAMFILES(X86)", "ProgramFiles(x86)", "PROGRAMFILES", "ProgramFiles"):
            if environ.get(key):
                raw.append(Path(environ[key]) / "Steam")
        if environ.get("LOCALAPPDATA"):
            raw.append(Path(environ["LOCALAPPDATA"]) / "Steam")
    else:
        raw += [
            home / ".steam/debian-installation", home / ".steam/root",
            home / ".steam/steam", home / ".local/share/Steam",
            home / ".var/app/com.valvesoftware.Steam/.local/share/Steam",
            home / ".var/app/com.valvesoftware.Steam/.steam/steam",
            home / "snap/steam/common/.local/share/Steam",
            home / "snap/steam/common/.steam/root",
        ]
        if environ.get("XDG_DATA_HOME"):
            raw.append(Path(environ["XDG_DATA_HOME"]) / "Steam")
    return unique_paths(raw)


def unique_paths(paths: list[Path]) -> list[Path]:
    result: list[Path] = []
    known: set[str] = set()
    for p in paths:
        try:
            normalized = normalized_path(p)
        except (ValueError, OSError):
            continue
        key = str(normalized).casefold() if os.name == 'nt' else str(normalized)
        if key not in known:
            known.add(key)
            result.append(normalized)
    return result


def steam_libraries(roots: list[Path]) -> list[Path]:
    libraries: list[Path] = list(roots)
    for root in roots:
        for vdf in (root / "steamapps/libraryfolders.vdf", root / "config/libraryfolders.vdf"):
            for field, raw in vdf_fields(vdf):
                if field == "path" and raw.strip():
                    libraries.append(Path(raw))
    return unique_paths(libraries)


def discover_games(*, platform_name: str | None = None,
                   environ: Mapping[str, str] | None = None,
                   home: Path | None = None) -> list[Path]:
    environ = os.environ if environ is None else environ
    found: list[Path] = []
    if environ.get("ANVIL_SAGA_GAME_DIR"):
        candidate = normalized_path(environ["ANVIL_SAGA_GAME_DIR"])
        if valid_game(candidate):
            found.append(candidate)
    for library in steam_libraries(steam_roots(platform_name=platform_name, environ=environ, home=home)):
        steamapps = library / "steamapps"
        manifest = steamapps / f"appmanifest_{GAME_APPID}.acf"
        install_dirs = [v for k, v in vdf_fields(manifest) if k == "installdir"]
        for directory in [*install_dirs, "Anvil Saga"]:
            if not directory or "/" in directory or "\\" in directory or directory in (".", ".."):
                continue  # never traverse outside the Steam common directory
            candidate = steamapps / "common" / directory
            if valid_game(candidate):
                found.append(candidate)
    return unique_paths(found)


def select_game(paths: list[Path], *, interactive: bool,
                input_fn: Callable[[str], str] = input) -> Path | None:
    if paths:
        print("Znalezione instalacje Anvil Saga:")
        for n, game in enumerate(paths, 1):
            print(f"  {n}. {game}")
    else:
        print("Nie wykryto automatycznie instalacji Anvil Saga.")
    if not interactive:
        if len(paths) == 1:
            print(f"Automatycznie wybrano: {paths[0]}")
            return paths[0]
        if len(paths) > 1:
            print("Wykryto kilka instalacji. Wskaż jedną przy pomocy --game-dir.", file=sys.stderr)
        else:
            print("Podaj lokalizację gry przez --game-dir lub ANVIL_SAGA_GAME_DIR.", file=sys.stderr)
        return None

    while True:
        instructions = "Wybierz numer, M — własna ścieżka, Q — anuluj"
        if paths:
            instructions += " [Enter = 1]"
        answer = input_fn(instructions + ": ").strip()
        if answer.lower() == "q":
            return None
        if answer.lower() == "m" or (not paths and not answer):
            manual = input_fn("Wpisz katalog gry (z Anvil Saga_Data): ").strip()
            if not manual:
                print("Nie podano ścieżki.")
                continue
            chosen = normalized_path(manual)
        elif not answer and paths:
            chosen = paths[0]
        elif answer.isdigit() and 1 <= int(answer) <= len(paths):
            chosen = paths[int(answer) - 1]
        elif not paths and answer:
            chosen = normalized_path(answer)
        else:
            print("Nieprawidłowy wybór.")
            continue
        if not valid_game(chosen):
            print(f"Nie znaleziono Anvil Saga_Data/resources.assets w: {chosen}")
            continue
        return chosen


def patch(action: str, game: Path, *, apply: bool, tsv: str | None = None,
          allow_partial: bool = False) -> int:
    cmd = [sys.executable, str(PATCHER), action, "--game-dir", str(game)]
    if tsv is not None:
        cmd += ["--tsv", tsv]
    if allow_partial:
        cmd += ["--allow-partial"]
    if apply:
        cmd.append("--apply")
    return subprocess.run(cmd, check=False).returncode


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Anvil Saga PL — wykrywanie gry, wybór ścieżki i bezpieczna instalacja")
    parser.add_argument("action", choices=("install", "uninstall"))
    parser.add_argument("--game-dir", metavar="KATALOG", help="Ręczne wskazanie folderu gry (pomija wykrywanie)")
    parser.add_argument("--apply", action="store_true", help="Wykonaj operację po pomyślnym podglądzie")
    parser.add_argument("--non-interactive", action="store_true", help="Nie pytaj o wybór ani potwierdzenie")
    parser.add_argument("--list", action="store_true", help="Pokaż znalezione instalacje i zakończ")
    parser.add_argument("--tsv", metavar="PLIK", help="Własny TSV (tylko instalacja, dla zaawansowanych)")
    parser.add_argument("--allow-partial", action="store_true", help="Niepełne TSV (tylko do testów)")
    args = parser.parse_args(argv)
    if args.action != "install" and (args.tsv or args.allow_partial):
        parser.error("--tsv i --allow-partial są dostępne tylko podczas instalacji")
    discovered = discover_games()
    if args.list:
        if discovered:
            for item in discovered:
                print(item)
            return 0
        print("Nie znaleziono instalacji Steam Anvil Saga.")
        return 1
    interactive = sys.stdin.isatty() and not args.non_interactive
    # Explicit game directory (CLI or environment) takes precedence over
    # auto-discovered installations. This also makes unattended usage safe
    # when more than one Steam library contains the game.
    selected_dir = args.game_dir or os.environ.get("ANVIL_SAGA_GAME_DIR")
    if selected_dir:
        game = normalized_path(selected_dir)
        if not valid_game(game):
            print(f"BŁĄD: nie ma pliku {GAME_RELATIVE_ASSET} w {game}", file=sys.stderr)
            return 2
    else:
        try:
            game = select_game(discovered, interactive=interactive)
        except (EOFError, KeyboardInterrupt):
            print("\nAnulowano.")
            return 1
        if game is None:
            return 2 if not interactive else 1
    print(f"Katalog gry: {game}", flush=True)
    print("Sprawdzam zasób i możliwość wykonania operacji (bez zapisu)...", flush=True)
    code = patch(args.action, game, apply=False, tsv=args.tsv, allow_partial=args.allow_partial)
    if code:
        return code
    if args.apply:
        confirmed = True
    elif interactive:
        question = "ZAINSTALOWAĆ spolszczenie? [t/N]: " if args.action == "install" else "PRZYWRÓCIĆ oryginalną wersję? [t/N]: "
        try:
            confirmed = input(question).strip().lower() in ("t", "tak", "y", "yes")
        except (EOFError, KeyboardInterrupt):
            confirmed = False
    else:
        confirmed = False
    if not confirmed:
        print("Nie wykonano zmian. Aby zatwierdzić w trybie konsolowym, dodaj --apply.")
        return 0
    print("Wykonuję operację na wskazanym katalogu gry...", flush=True)
    return patch(args.action, game, apply=True, tsv=args.tsv, allow_partial=args.allow_partial)


if __name__ == "__main__":
    raise SystemExit(main())
