import tempfile
import unittest
from pathlib import Path
from scripts.cleanup_project import find_candidates, run

class TestCleanup(unittest.TestCase):
    def test_preview_leaves_files_untouched(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root/'work').mkdir()
            (root/'translation_pl_etap08.tsv').write_text('old')
            (root/'work'/'source_english.tsv').write_text('private')
            result = run(root, apply=False)
            self.assertEqual(len(result['moved']), 0)
            self.assertTrue((root/'translation_pl_etap08.tsv').exists())
            self.assertTrue((root/'work'/'source_english.tsv').exists())

    def test_apply_moves_only_certain_old_files(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root/'data').mkdir()
            (root/'work').mkdir()
            (root/'data'/'translation_pl.tsv').write_text('active')
            (root/'work'/'source_english.tsv').write_text('private')
            (root/'translation_pl_etap08_7401-9400.tsv').write_text('obsolete')
            (root/'scripts').mkdir()
            (root/'scripts'/'setup_host_access.sh').write_text('legacy')
            (root/'work'/'anvil-test.ABC123').mkdir()
            (root/'work'/'anvil-test.ABC123'/'resources.assets').write_text('test')
            result = run(root, apply=True)
            self.assertEqual(len(result['moved']),3)
            self.assertFalse((root/'translation_pl_etap08_7401-9400.tsv').exists())
            self.assertFalse((root/'work'/'anvil-test.ABC123').exists())
            self.assertFalse((root/'scripts'/'setup_host_access.sh').exists())
            self.assertEqual((root/'data'/'translation_pl.tsv').read_text(), 'active')
            self.assertEqual((root/'work'/'source_english.tsv').read_text(), 'private')
            self.assertTrue((Path(result['target'])/'translation_pl_etap08_7401-9400.tsv').exists())

    def test_does_not_target_backups_or_git(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root/'work'/'manual-backup').mkdir(parents=True)
            (root/'work'/'manual-backup'/'resources.assets.backup').write_text('keep')
            (root/'work'/'source_english.tsv').write_text('keep')
            (root/'.git').mkdir()
            (root/'data').mkdir()
            (root/'data'/'translation_pl.tsv').write_text('keep')
            self.assertEqual(find_candidates(root),[])
