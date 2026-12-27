import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts.preflight_publication import audit, dangerous
from tools.anvilsaga import load_translations

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'tools' / 'anvilsaga.py'


class TestPortableDistribution(unittest.TestCase):
    def test_public_tsv_is_complete(self):
        rows = load_translations(ROOT / 'data' / 'translation_pl.tsv')
        self.assertEqual(len(rows), 9815)
        self.assertTrue(all(v.strip() for v in rows.values()))

    def test_missing_game_directory_has_actionable_error(self):
        env = os.environ.copy()
        env.pop('ANVIL_SAGA_GAME_DIR', None)
        result = subprocess.run([sys.executable, str(SCRIPT), 'inspect'],
                                cwd=tempfile.gettempdir(), env=env,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn('--game-dir', result.stderr)
        self.assertIn('ANVIL_SAGA_GAME_DIR', result.stderr)

    def test_env_game_dir_is_recognized_from_other_working_directory(self):
        with tempfile.TemporaryDirectory() as temp:
            game = Path(temp) / 'Example Steam' / 'Anvil Saga'
            asset = game / 'Anvil Saga_Data' / 'resources.assets'
            asset.parent.mkdir(parents=True)
            asset.write_bytes(b'bad')
            env = os.environ.copy()
            env['ANVIL_SAGA_GAME_DIR'] = str(game)
            result = subprocess.run([sys.executable, str(SCRIPT), 'inspect'],
                                    cwd=tempfile.gettempdir(), env=env,
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 2)
            self.assertIn('Plik Unity jest zbyt krótki', result.stderr)

    def test_private_paths_fail_audit(self):
        for item in ('work/source_english.tsv', 'work/manual-backup/file',
                     'Anvil Saga_Data/resources.assets', 'resources.assets.anvil-saga-pl.state.json'):
            self.assertTrue(dangerous(item), item)
        self.assertFalse(dangerous('data/translation_pl.tsv'))

    def test_preflight_succeeds_on_release_files(self):
        self.assertEqual(audit(ROOT), [])


if __name__ == '__main__':
    unittest.main()
