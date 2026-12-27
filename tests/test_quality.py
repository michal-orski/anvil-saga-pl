import csv
import tempfile
import unittest
from pathlib import Path
from tools.anvilsaga import PatchError, digest
from tools.check_translations import check


class TestQuality(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        base = Path(self.temp.name)
        self.source = base / 'source_english.tsv'
        self.polish = base / 'translation_pl.tsv'
        with self.source.open('w', encoding='utf-8', newline='') as f1, self.polish.open('w', encoding='utf-8', newline='') as f2:
            src = csv.writer(f1, delimiter='\t', lineterminator='\n')
            dst = csv.writer(f2, delimiter='\t', lineterminator='\n')
            src.writerow(['line', 'key_sha256', 'key', 'english'])
            dst.writerow(['line', 'key_sha256', 'pl'])
            for i in range(1, 101):
                key = f'Key{i}'
                kh = digest(key.encode())
                src.writerow([i, kh, key, 'Hello {0}' if i == 2 else f'Blacksmith {i}'])
                dst.writerow([i, kh, 'Cześć {0}' if i == 2 else f'Kowal {i}'])

    def tearDown(self):
        self.temp.cleanup()

    def test_quality_complete(self):
        result = check(self.source, self.polish)
        self.assertEqual((result['total'], result['translated']), (100, 100))

    def test_quality_fails_on_invalid_placeholder(self):
        text = self.polish.read_text(encoding='utf-8').replace('Cześć {0}', 'Cześć {1}')
        self.polish.write_text(text, encoding='utf-8')
        with self.assertRaises(PatchError):
            check(self.source, self.polish)

    def test_quality_fails_on_empty_record_unless_partial(self):
        text = self.polish.read_text(encoding='utf-8').replace('Kowal 99', '')
        self.polish.write_text(text, encoding='utf-8')
        with self.assertRaises(PatchError):
            check(self.source, self.polish)
        res = check(self.source, self.polish, allow_partial=True)
        self.assertEqual(res['translated'], 99)
