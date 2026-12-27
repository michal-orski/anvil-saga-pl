import csv
import hashlib
import json
import shutil
import struct
import tempfile
import subprocess
import sys
import unittest
from pathlib import Path

from tools.anvilsaga import (PatchError, align, digest, entries, get_locale,
                             load_translations, make_locale_text, patched_file,
                             public_skeleton_and_private_source, split_locale)


def textasset(name: str, text: str) -> bytes:
    nb = name.encode('utf-8')
    blob = struct.pack('<I', len(nb)) + nb
    blob += b'\0' * (align(len(blob), 4) - len(blob))
    tb = text.encode('utf-8')
    blob += struct.pack('<I', len(tb)) + tb
    blob += b'\0' * (align(len(blob), 4) - len(blob))
    return blob


def make_synthetic_resource(path: Path) -> str:
    lines = []
    for i in range(1, 151):
        en = 'Welcome {0} <b>smith</b> \\n #apprentice' if i == 2 else f'Blacksmith {i}'
        if i == 3:
            en = '"Forge_of_the_year"'
        lines.append(f'Key{i:03d}_{en}_Русский {i}_Deutsch {i}_French {i}_Italian {i}_Spanish {i}')
    locale = '\n'.join(lines)
    a = textasset('Locale', locale)
    b = textasset('Other', 'Unchanged')
    data = a + b'\0' * (align(len(a), 8) - len(a)) + b
    start_b = align(len(a), 8)
    md = bytearray(4096)
    cursor = 20
    def put(blob):
        nonlocal cursor
        md[cursor:cursor + len(blob)] = blob
        cursor += len(blob)
    put(b'2020.3.8f1\0')
    put(struct.pack('<i', 13))  # target platform
    put(b'\0')  # no type tree
    put(struct.pack('<i', 1))
    put(struct.pack('<i', 49) + b'\0' + struct.pack('<h', -1) + b'\0' * 16)
    put(struct.pack('<i', 2))
    cursor = align(cursor, 4)
    put(struct.pack('<qIIi', 6596, 0, len(a), 0))
    cursor = align(cursor, 4)
    put(struct.pack('<qIIi', 9999, start_b, len(b), 0))
    struct.pack_into('>IIII', md, 0, 4096, 4096 + len(data), 20, 4096)
    md[16] = 0
    path.write_bytes(md + data)
    return locale


class TestUnityPatcher(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.asset = self.root / 'resources.assets'
        self.original = make_synthetic_resource(self.asset)

    def tearDown(self):
        self.temp.cleanup()

    def test_extract_and_patch_roundtrip(self):
        parsed = get_locale(self.asset)
        self.assertEqual(self.original, parsed.text)
        self.assertEqual(len(list(entries(parsed.text))), 150)
        private = self.root / 'source.tsv'
        skeleton = self.root / 'translation.tsv'
        public_skeleton_and_private_source(parsed, private, skeleton)
        with private.open(encoding='utf-8', newline='') as f:
            self.assertEqual(len(list(csv.DictReader(f, delimiter='\t'))), 150)
        with skeleton.open(encoding='utf-8', newline='') as f:
            rows = list(csv.DictReader(f, delimiter='\t'))
        for row in rows:
            n = int(row['line'])
            row['pl'] = ('Witaj {0} <b>kowalu</b> \\n #apprentice' if n == 2
                         else '„Kuźnia_roku”' if n == 3 else f'Kowal {n}')
        with skeleton.open('w', encoding='utf-8', newline='') as f:
            w = csv.DictWriter(f, fieldnames=['line', 'key_sha256', 'pl'], delimiter='\t', lineterminator='\n')
            w.writeheader(); w.writerows(rows)
        translated, matched, total = make_locale_text(parsed, load_translations(skeleton))
        self.assertEqual((matched, total), (150, 150))
        out = self.root / 'modified.assets'
        patched_file(parsed, translated, out)
        new = get_locale(out)
        self.assertIn('Witaj {0} <b>kowalu</b> \\n #apprentice', new.text)
        self.assertIn('„Kuźnia_roku”', new.text)
        self.assertEqual(len(list(entries(new.text))), 150)
        self.assertGreater(len(new.text), 1000)
        self.assertNotEqual(digest(out.read_bytes()), digest(self.asset.read_bytes()))

    def test_reject_bad_placeholders(self):
        p = get_locale(self.asset)
        translations = {(2, digest('Key002'.encode())): 'Witaj {1} <b>kowalu</b> \\n #apprentice'}
        with self.assertRaises(PatchError):
            make_locale_text(p, translations, allow_partial=True)

    def test_duplicate_source_key_never_inherits_other_line_translation(self):
        asset = get_locale(self.asset)
        # Two different strings share exactly the same engine key/hash.
        asset.text = asset.text.replace('Key002_', 'Key001_', 1)
        partial = {(1, digest(b'Key001')): 'Kowal pierwszy'}
        text, matched, total = make_locale_text(asset, partial, allow_partial=True)
        self.assertEqual((matched, total), (1, 150))
        self.assertIn('Key001_Blacksmith 1_Kowal pierwszy_', text)
        self.assertIn('Key001_Welcome {0}', text)

    def test_partial_requires_explicit_flag(self):
        p = get_locale(self.asset)
        trans = {(1, digest('Key001'.encode())): 'Kowal!'}
        with self.assertRaises(PatchError):
            make_locale_text(p, trans)
        translated, matched, eligible = make_locale_text(p, trans, allow_partial=True)
        self.assertEqual((matched, eligible), (1, 150))
        self.assertIn('Key002_Welcome', translated)

    def test_installer_uninstaller_dryrun_and_apply(self):
        game_dir = self.root / "Anvil Saga"
        target = game_dir / "Anvil Saga_Data" / "resources.assets"
        target.parent.mkdir(parents=True)
        shutil.copy2(self.asset, target)
        original_hash = hashlib.sha256(target.read_bytes()).hexdigest()
        rows = list(entries(get_locale(target).text))
        tsv = self.root / 'translation_pl.tsv'
        with tsv.open('w', encoding='utf-8', newline='') as f:
            w = csv.writer(f, delimiter='\t', lineterminator='\n')
            w.writerow(['line', 'key_sha256', 'pl'])
            for i, key, keyhash, cols in rows:
                translation = 'Witaj {0} <b>kowalu</b> \\n #apprentice' if i == 2 else f'Kowal {i}'
                w.writerow([i, keyhash, translation])
        script = Path(__file__).resolve().parents[1] / 'tools' / 'anvilsaga.py'
        def cli(*args):
            return subprocess.run([sys.executable, str(script), *args, '--game-dir', str(game_dir)],
                                  capture_output=True, text=True)
        dryrun = cli('install', '--tsv', str(tsv))
        self.assertEqual(dryrun.returncode, 0, dryrun.stderr)
        self.assertEqual(hashlib.sha256(target.read_bytes()).hexdigest(), original_hash)
        installed = cli('install', '--tsv', str(tsv), '--apply')
        self.assertEqual(installed.returncode, 0, installed.stderr)
        self.assertNotEqual(hashlib.sha256(target.read_bytes()).hexdigest(), original_hash)
        self.assertTrue(Path(str(target) + '.anvil-saga-pl.original.bak').exists())
        self.assertTrue(Path(str(target) + '.anvil-saga-pl.state.json').exists())
        no_write = cli('uninstall')
        self.assertEqual(no_write.returncode, 0, no_write.stderr)
        self.assertNotEqual(hashlib.sha256(target.read_bytes()).hexdigest(), original_hash)
        removed = cli('uninstall', '--apply')
        self.assertEqual(removed.returncode, 0, removed.stderr)
        self.assertEqual(hashlib.sha256(target.read_bytes()).hexdigest(), original_hash)
        self.assertFalse(Path(str(target) + '.anvil-saga-pl.state.json').exists())

    def test_refuses_conflicting_backup(self):
        game_dir = self.root / "Anvil Saga"
        target = game_dir / "Anvil Saga_Data" / "resources.assets"
        target.parent.mkdir(parents=True)
        shutil.copy2(self.asset, target)
        Path(str(target) + '.bak').write_bytes(b'other mod backup')
        script = Path(__file__).resolve().parents[1] / 'tools' / 'anvilsaga.py'
        proc = subprocess.run([sys.executable, str(script), 'install', '--game-dir', str(game_dir)],
                              capture_output=True, text=True)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn('resources.assets.bak', proc.stderr)

    def test_refuses_unsupported_version(self):
        blob = bytearray(self.asset.read_bytes())
        struct.pack_into('>I', blob, 8, 21)
        self.asset.write_bytes(blob)
        with self.assertRaises(PatchError):
            get_locale(self.asset)

    def test_quoted_underscore_split(self):
        self.assertEqual(split_locale('x_"y_z"_r_a_b_c_d'), ['x', '"y_z"', 'r', 'a', 'b', 'c', 'd'])
        self.assertEqual(len(split_locale('x_y_z')), 3)


    def test_refuses_uninstall_after_external_asset_change(self):
        game_dir = self.root / "Anvil Saga"
        target = game_dir / "Anvil Saga_Data" / "resources.assets"
        target.parent.mkdir(parents=True)
        shutil.copy2(self.asset, target)
        rows = list(entries(get_locale(target).text))
        tsv = self.root / 'translation_pl.tsv'
        with tsv.open('w', encoding='utf-8', newline='') as f:
            w = csv.writer(f, delimiter='\t', lineterminator='\n')
            w.writerow(['line', 'key_sha256', 'pl'])
            for i, key, keyhash, cols in rows:
                value = 'Witaj {0} <b>kowalu</b> \\n #apprentice' if i == 2 else f'Kowal {i}'
                w.writerow([i, keyhash, value])
        script = Path(__file__).resolve().parents[1] / 'tools' / 'anvilsaga.py'
        def cli(*args):
            return subprocess.run([sys.executable, str(script), *args, '--game-dir', str(game_dir)],
                                  capture_output=True, text=True)
        installed = cli('install', '--tsv', str(tsv), '--apply')
        self.assertEqual(installed.returncode, 0, installed.stderr)
        backup = Path(str(target) + '.anvil-saga-pl.original.bak')
        self.assertTrue(backup.exists())
        with target.open('ab') as out:
            out.write(b'CHANGED BY SOME OTHER MOD')
        changed_hash = hashlib.sha256(target.read_bytes()).hexdigest()
        restore = cli('uninstall', '--apply')
        self.assertNotEqual(restore.returncode, 0)
        self.assertEqual(hashlib.sha256(target.read_bytes()).hexdigest(), changed_hash)
        self.assertTrue(backup.exists())

    def test_reinstall_reuses_pristine_backup(self):
        game_dir = self.root / "Anvil Saga"
        target = game_dir / "Anvil Saga_Data" / "resources.assets"
        target.parent.mkdir(parents=True)
        shutil.copy2(self.asset, target)
        original_sha = hashlib.sha256(target.read_bytes()).hexdigest()
        rows = list(entries(get_locale(target).text))
        tsv = self.root / 'translation_pl.tsv'
        script = Path(__file__).resolve().parents[1] / 'tools' / 'anvilsaga.py'
        def cli(*args):
            return subprocess.run([sys.executable, str(script), *args, '--game-dir', str(game_dir)],
                                  capture_output=True, text=True)
        def write_translations(suffix):
            with tsv.open('w', encoding='utf-8', newline='') as f:
                w = csv.writer(f, delimiter='\t', lineterminator='\n')
                w.writerow(['line', 'key_sha256', 'pl'])
                for i, key, keyhash, cols in rows:
                    value = 'Witaj {0} <b>kowalu</b> \\n #apprentice' if i == 2 else f'Kowal {i} {suffix}'
                    w.writerow([i, keyhash, value])
        write_translations('A')
        install1 = cli('install', '--tsv', str(tsv), '--apply')
        self.assertEqual(install1.returncode, 0, install1.stderr)
        hash1 = hashlib.sha256(target.read_bytes()).hexdigest()
        write_translations('B')
        install2 = cli('install', '--tsv', str(tsv), '--apply')
        self.assertEqual(install2.returncode, 0, install2.stderr)
        hash2 = hashlib.sha256(target.read_bytes()).hexdigest()
        self.assertNotEqual(hash1, hash2)
        backup = Path(str(target) + '.anvil-saga-pl.original.bak')
        self.assertEqual(hashlib.sha256(backup.read_bytes()).hexdigest(), original_sha)
        restore = cli('uninstall', '--apply')
        self.assertEqual(restore.returncode, 0, restore.stderr)
        self.assertEqual(hashlib.sha256(target.read_bytes()).hexdigest(), original_sha)


if __name__ == '__main__':
    unittest.main()
