#!/usr/bin/env python3
"""Pre-publication checks; no game access, modifications or network activity."""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEXT_SUFFIXES = {'.md', '.py', '.sh', '.cmd', '.yml', '.yaml', '.toml', '.json', '.txt'}
PRIVATE_NAMES = {'source_english.tsv', 'resources.assets'}
PRIVATE_PREFIXES = ('work/', 'references/', '.env', '.venv/', '__pycache__/')
ABSOLUTE_HOME = re.compile(r'(?<![A-Za-z0-9])/home/[A-Za-z0-9_.-]+/')
WINDOWS_HOME = re.compile(r'[A-Za-z]:\\Users\\[^\\\s"\']+\\', re.IGNORECASE)


def dangerous(rel: str) -> bool:
    parts = rel.replace('\\', '/').split('/')
    return (any(rel.startswith(p) for p in PRIVATE_PREFIXES)
            or any(p in PRIVATE_NAMES for p in parts)
            or any(p.startswith('resources.assets.') for p in parts)
            or rel.endswith(('.assets', '.bak', '.pyc')))


def git_index(root: Path) -> list[str]:
    result = subprocess.run(['git', '-C', str(root), 'ls-files', '-z'],
                            capture_output=True, check=False)
    if result.returncode:
        return []
    return [p.decode('utf-8', errors='replace') for p in result.stdout.split(b'\0') if p]


def audit(root: Path = ROOT) -> list[str]:
    errors = []
    ignore = root / '.gitignore'
    if not ignore.exists():
        errors.append('Brak .gitignore w katalogu repozytorium.')
    else:
        ignored = ignore.read_text(encoding='utf-8')
        if not any(x.strip() in ('work/', '/work/') for x in ignored.splitlines()):
            errors.append('.gitignore nie ignoruje katalogu work/.')
    for rel in git_index(root):
        if dangerous(rel):
            errors.append(f'Prywatny lub niepożądany plik w indeksie Git: {rel}')
    # Do not scan files in work/, archives, caches or .git.
    for f in root.rglob('*'):
        if not f.is_file() or f.is_symlink():
            continue
        rel = f.relative_to(root)
        if any(s in ('.git', 'work', '__pycache__', '.venv', 'references') for s in rel.parts):
            continue
        if f.suffix not in TEXT_SUFFIXES:
            continue
        text = f.read_text(encoding='utf-8', errors='replace')
        if ABSOLUTE_HOME.search(text) or WINDOWS_HOME.search(text):
            errors.append(f'Wykryto ścieżkę konkretnego użytkownika: {rel}')
    # Public data may be checked without private game assets or original English text.
    data = root / 'data/translation_pl.tsv'
    if not data.exists():
        errors.append('Brak publicznego pliku tłumaczenia data/translation_pl.tsv')
    else:
        sys.path.insert(0, str(root))
        from tools.anvilsaga import PatchError, load_translations
        try:
            rows = load_translations(data)
            if len(rows) != 9815:
                errors.append(f'Niepoprawna liczba rekordów: {len(rows)}, oczekiwano 9815')
            if any(not t.strip() for t in rows.values()):
                errors.append('W publicznym TSV są puste tłumaczenia')
        except (PatchError, ValueError, OSError) as exc:
            errors.append(f'Niepoprawny TSV: {exc}')
    return errors


def main() -> int:
    errors = audit()
    if errors:
        for item in errors:
            print('BŁĄD: ' + item, file=sys.stderr)
        return 2
    print('PASS: Bez znanych prywatnych plików w indeksie Git, ścieżek kont użytkowników i błędów publicznej tabeli.')
    print('Przed publikacją ręcznie przejrzyj także: git diff --cached --name-only oraz git diff --cached.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
