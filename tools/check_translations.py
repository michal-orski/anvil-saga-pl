#!/usr/bin/env python3
"""Offline QA of private English extract and public Polish translation table.

Does not read or modify the installed game. Run as a module from repository root.
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

from tools.anvilsaga import PatchError, TRANSLATIONS, ROOT, digest, load_translations, validate_tokens


def check(source: Path, translations_path: Path, allow_partial: bool = False) -> dict:
    translations = load_translations(translations_path)
    if not source.is_file():
        raise PatchError(f"Nie znaleziono lokalnego źródła EN: {source}")
    seen: set[tuple[int, str]] = set()
    count = translated = 0
    missing: list[int] = []
    invalid: list[tuple[int, str]] = []
    with source.open('r', encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f, delimiter='\t')
        if reader.fieldnames != ['line', 'key_sha256', 'key', 'english']:
            raise PatchError('Błędny nagłówek pliku źródłowego EN')
        for row in reader:
            if None in row or not all(row.get(k) is not None for k in reader.fieldnames):
                raise PatchError('Nieprawidłowa liczba kolumn w pliku źródłowym EN')
            try:
                number = int(row['line'])
            except ValueError as ex:
                raise PatchError('Nieprawidłowy numer wiersza w źródle EN') from ex
            key_hash = row['key_sha256']
            if digest(row['key'].encode('utf-8')) != key_hash:
                raise PatchError(f'Źródło EN ma nieważny hash klucza: linia {number}')
            entry = (number, key_hash)
            if entry in seen:
                raise PatchError(f'Zduplikowany wpis EN: {number}')
            seen.add(entry)
            count += 1
            polish = translations.get(entry, '')
            if not polish.strip():
                missing.append(number)
                continue
            try:
                validate_tokens(row['english'], polish, number)
            except PatchError as ex:
                invalid.append((number, str(ex)))
            translated += 1

    if count < 100:
        raise PatchError(f'W źródle tylko {count} rekordów — zweryfikuj ekstrakcję')
    unused = sorted(set(translations) - seen)
    result = {'total': count, 'translated': translated, 'missing': missing,
              'invalid': invalid, 'unused': unused}
    print(f'Pokrycie: {translated}/{count} ({translated / count:.1%})')
    print(f'Brakujących: {len(missing)}; błędnych znaczników: {len(invalid)}; obcych wpisów: {len(unused)}')
    if missing:
        print('Przykładowe numery brakujących wierszy:', ', '.join(map(str, missing[:20])))
    for number, message in invalid[:20]:
        print(f'Linia {number}: {message}')
    if unused:
        print('Pierwsze niedopasowane identyfikatory:', unused[:10])
    if invalid or unused or (missing and not allow_partial):
        raise PatchError('Kontrola QA niezaliczona')
    return result


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description='Kontrola PL bez dostępu do plików gry')
    p.add_argument('--source', type=Path, default=ROOT / 'work/source_english.tsv')
    p.add_argument('--translations', type=Path, default=TRANSLATIONS)
    p.add_argument('--allow-partial', action='store_true', help='Dopuszczaj brakujące tłumaczenia na etapie pracy')
    args = p.parse_args(argv)
    try:
        check(args.source, args.translations, args.allow_partial)
    except (OSError, PatchError, ValueError) as ex:
        print(f'BŁĄD: {ex}', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
