#!/usr/bin/env python3
"""Conservative cleanup preview / quarantine for Anvil Saga PL.

Only project files; no access to the game installation. Never deletes data.
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEST_DIR = re.compile(r'^anvil-test\.[A-Za-z0-9]{6,}$')


def tracked(root: Path) -> set[str]:
    if not (root / '.git').exists():
        return set()
    result = subprocess.run(['git', '-C', str(root), 'ls-files', '-z'],
                            capture_output=True, check=True)
    return {p.decode('utf-8') for p in result.stdout.split(b'\0') if p}


def find_candidates(root: Path) -> list[Path]:
    """Only exact legacy names, generated caches and known test folders."""
    out: set[Path] = set()
    for pat in ('translation_pl_etap*.tsv', 'translation_pl_QA*.tsv',
                'anvil-saga-pl-starter*.zip', 'anvil-saga-pl-etap*.zip'):
        out.update(p for p in root.glob(pat) if p.is_file())
    for name in ('docs/PLAN.md', 'docs/ENVIRONMENT.md',
                 'scripts/setup_host_access.sh', 'work/translation_pl_skeleton.tsv'):
        path = root / name
        if path.is_file():
            out.add(path)
    work = root / 'work'
    if work.is_dir():
        out.update(p for p in work.iterdir()
                   if p.is_dir() and TEST_DIR.fullmatch(p.name))
    for path in root.rglob('__pycache__'):
        if '.git' not in path.relative_to(root).parts and 'work' not in path.relative_to(root).parts and path.is_dir():
            out.add(path)
    for path in root.rglob('.pytest_cache'):
        if '.git' not in path.relative_to(root).parts and 'work' not in path.relative_to(root).parts and path.is_dir():
            out.add(path)
    # Never follow symlinks or include parents of the active translation / source.
    return sorted([p for p in out if not p.is_symlink() and p.resolve().is_relative_to(root.resolve())],
                  key=lambda p: str(p.relative_to(root)))


def run(root: Path, apply: bool = False) -> dict:
    root = root.resolve()
    assert root.is_dir(), 'Brak katalogu projektu'
    candidates = find_candidates(root)
    tracked_files = tracked(root)
    movable = []
    skipped = []
    for p in candidates:
        rel = p.relative_to(root).as_posix()
        if rel in tracked_files or any(t.startswith(rel + '/') for t in tracked_files):
            skipped.append(rel)
        else:
            movable.append((p, rel))
    print(f'Projekt: {root}')
    print(f'Kandydatów do przeniesienia: {len(movable)}; śledzonych w Git (pominięto): {len(skipped)}')
    for _, rel in movable:
        print(('PRZENIOSĘ' if apply else 'PODGLĄD') + ': ' + rel)
    for rel in skipped:
        print('POMINIĘTO (Git): ' + rel)
    if not apply:
        print('Nic nie zmieniono. Opcja --apply przenosi wskazane pliki do kwarantanny w work/.')
        return {'moved': [], 'skipped': skipped}
    if not movable:
        print('Brak plików do przeniesienia.')
        return {'moved': [], 'skipped': skipped}
    stamp = dt.datetime.now().strftime('%Y%m%d-%H%M%S')
    target = root / 'work' / 'cleanup-quarantine' / stamp
    if target.exists():
        raise RuntimeError(f'Kwarantanna już istnieje: {target}')
    target.mkdir(parents=True)
    moved = []
    for src, rel in movable:
        dest = target / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.exists():
            raise RuntimeError(f'Nie nadpisuję pliku: {dest}')
        shutil.move(str(src), str(dest))
        moved.append(rel)
    (target / 'MANIFEST.txt').write_text('\n'.join(moved) + '\n', encoding='utf-8')
    print(f'Przeniesiono {len(moved)} elementów do: {target}')
    print('Nie usunięto żadnego pliku trwale. Zweryfikuj kwarantannę przed jej ręcznym usunięciem.')
    return {'moved': moved, 'skipped': skipped, 'target': str(target)}


def main(argv=None):
    ap = argparse.ArgumentParser(description='Podgląd i kwarantanna plików Anvil Saga PL')
    ap.add_argument('--apply', action='store_true', help='Przenieś do kwarantanny; bez tego tylko raport')
    args = ap.parse_args(argv)
    run(ROOT, apply=args.apply)


if __name__ == '__main__':
    main()
