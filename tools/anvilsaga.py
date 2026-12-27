#!/usr/bin/env python3
"""Independent, standard-library-only Anvil Saga Locale extractor/patcher.

Designed for Unity SerializedFile format v20, little-endian metadata, TextAsset 'Locale'.
The Unity file is read from the user's own installation; it is not redistributed.
All writes require --apply and are applied via same-directory temporary file.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import shutil
import subprocess
import struct
import sys
import tempfile
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GAME_DIR_ENV = "ANVIL_SAGA_GAME_DIR"
RESOURCE_REL = Path("Anvil Saga_Data") / "resources.assets"
TRANSLATIONS = ROOT / "data/translation_pl.tsv"
BACKUP_SUFFIX = ".anvil-saga-pl.original.bak"
STATE_SUFFIX = ".anvil-saga-pl.state.json"


class PatchError(Exception):
    pass


def require(cond: bool, message: str) -> None:
    if not cond:
        raise PatchError(message)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def digest_file(path: Path) -> str:
    sha = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(4 * 1024 * 1024), b""):
            sha.update(chunk)
    return sha.hexdigest()


def get_u32be(b: bytes, off: int) -> int:
    return struct.unpack_from(">I", b, off)[0]


def get_i32(b: bytes, off: int) -> int:
    return struct.unpack_from("<i", b, off)[0]


def get_u32(b: bytes, off: int) -> int:
    return struct.unpack_from("<I", b, off)[0]


def align(x: int, n: int) -> int:
    return (x + n - 1) & ~(n - 1)


@dataclass(frozen=True)
class AssetObject:
    path_id: int
    start: int
    size: int
    cls: int
    metadata_pos: int


@dataclass
class LocaleAsset:
    path: Path
    metadata: bytearray
    file_size: int
    data_offset: int
    objects: list[AssetObject]
    target: AssetObject
    name_prefix: bytes
    text: str
    old_span: int
    next_start: int


def get_locale(path: Path) -> LocaleAsset:
    require(path.is_file(), f"Nie znaleziono pliku gry: {path}")
    with path.open("rb") as f:
        h = f.read(20)
        require(len(h) == 20, "Plik Unity jest zbyt krótki")
        _, declared_size, version, data_off = struct.unpack_from(">IIII", h)
        require(version == 20, f"Nieobsługiwana wersja SerializedFile: {version}; wymagane 20")
        require(h[16] == 0, "Nieobsługiwany format big-endian")
        real_size = path.stat().st_size
        require(declared_size == real_size, "Nagłówek Unity ma inną długość pliku niż rzeczywista")
        require(20 < data_off < real_size and data_off < 128 * 1024 * 1024,
                "Nieprawidłowy lub zbyt duży nagłówek zasobu")
        f.seek(0)
        meta = bytearray(f.read(data_off))
        require(len(meta) == data_off, "Niekompletne metadane")
        pos = 20
        version_end = meta.find(b"\0", pos)
        require(pos < version_end < pos + 256, "Brak poprawnego pola Unity version")
        pos = version_end + 1 + 4
        require(pos < len(meta), "Przerwany nagłówek metadanych")
        has_type_tree = bool(meta[pos]); pos += 1
        type_count = get_i32(meta, pos); pos += 4
        require(0 < type_count < 100000, "Nieprawidłowa liczba typów")
        classes: list[int] = []
        for _ in range(type_count):
            require(pos + 23 <= len(meta), "Ucięta definicja typu")
            cid = get_i32(meta, pos)
            classes.append(cid)
            pos += 7
            if cid == 114:
                pos += 16
            pos += 16
            if has_type_tree:
                require(pos + 8 <= len(meta), "Ucięte drzewo typów")
                n_nodes = get_i32(meta, pos)
                n_bytes = get_i32(meta, pos + 4)
                require(0 <= n_nodes < 1000000 and 0 <= n_bytes < 100000000,
                        "Nieprawidłowy rozmiar drzewa typów")
                pos += 8 + n_nodes * 24 + n_bytes
                require(pos <= len(meta), "Drzewo typów poza obszarem metadanych")
        obj_count = get_i32(meta, pos); pos += 4
        require(0 < obj_count < 2000000, "Nieprawidłowa liczba obiektów")
        objects: list[AssetObject] = []
        for _ in range(obj_count):
            pos = align(pos, 4)
            require(pos + 20 <= len(meta), "Ucięta tabela obiektów")
            path_id, start, size, tid = struct.unpack_from("<qIIi", meta, pos)
            require(0 <= tid < len(classes), "Nieważny identyfikator typu obiektu")
            require(start <= real_size - data_off and size <= real_size - data_off - start,
                    "Obiekt wskazuje poza plik")
            objects.append(AssetObject(path_id, start, size, classes[tid], pos))
            pos += 20
        matches = []
        for obj in objects:
            if obj.cls != 49 or obj.size < 12:
                continue
            f.seek(data_off + obj.start)
            name_len_buf = f.read(4)
            if len(name_len_buf) != 4:
                continue
            name_len = get_i32(name_len_buf, 0)
            if not (0 < name_len <= 256 and 4 + name_len <= obj.size):
                continue
            if f.read(name_len) == b"Locale":
                matches.append(obj)
        require(len(matches) == 1, f"Oczekiwano jednego TextAsset 'Locale', znaleziono {len(matches)}")
        target = matches[0]
        f.seek(data_off + target.start)
        name_len = get_i32(f.read(4), 0)
        name_part_size = align(4 + name_len, 4)
        require(name_part_size + 4 <= target.size, "Nieprawidłowy TextAsset Locale")
        f.seek(data_off + target.start)
        name_prefix = f.read(name_part_size)
        text_len = get_i32(f.read(4), 0)
        require(0 <= text_len <= target.size - name_part_size - 4, "Nieprawidłowa długość Locale")
        data = f.read(text_len)
        require(len(data) == text_len, "Ucięte dane Locale")
        try:
            content = data.decode("utf-8-sig")
        except UnicodeDecodeError as ex:
            raise PatchError("Locale nie jest UTF-8") from ex
        starts = sorted({o.start for o in objects if o.start > target.start})
        require(bool(starts), "Locale jest ostatnim obiektem: ten wariant nie jest obsługiwany")
        next_start = starts[0]
        require(target.start + target.size <= next_start, "Locale nakłada się na następny obiekt")
        old_span = next_start - target.start
        require(old_span % 8 == 0, "Nietypowe wyrównanie obiektów (oczekiwano 8 bajtów)")
        f.seek(data_off + target.start + target.size)
        padding = f.read(old_span - target.size)
        require(all(v == 0 for v in padding), "Nietypowe dane w obszarze wyrównania Locale")
        return LocaleAsset(path, meta, real_size, data_off, objects, target, name_prefix,
                           content, old_span, next_start)


def split_locale(line: str) -> list[str]:
    """Split underscore-separated row, preserving underscores inside quoted fields."""
    columns: list[str] = []
    buf: list[str] = []
    quoted = False
    for ch in line:
        if ch == '"':
            quoted = not quoted
        if ch == "_" and not quoted:
            columns.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
    columns.append("".join(buf))
    return columns if not quoted else [line]


def entries(text: str):
    for number, line in enumerate(text.split("\n"), 1):
        columns = split_locale(line)
        if len(columns) == 7:
            key = columns[0]
            yield number, key, digest(key.encode("utf-8")), columns


def public_skeleton_and_private_source(asset: LocaleAsset, source_out: Path,
                                       skeleton_out: Path) -> None:
    e = list(entries(asset.text))
    require(len(e) >= 100, f"Znaleziono tylko {len(e)} poprawnych wierszy Locale")
    source_out.parent.mkdir(parents=True, exist_ok=True)
    skeleton_out.parent.mkdir(parents=True, exist_ok=True)
    # English and internal keys never need to be uploaded to a public repo.
    with source_out.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(["line", "key_sha256", "key", "english"])
        for number, key, kh, cols in e:
            w.writerow([number, kh, key, cols[1]])
    with skeleton_out.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(["line", "key_sha256", "pl"])
        for number, _, kh, _ in e:
            w.writerow([number, kh, ""])
    print(f"Eksport: {len(e)} wierszy")
    print(f"  Źródło lokalne (nie publikować): {source_out}")
    print(f"  Szablon tłumaczenia: {skeleton_out}")


def load_translations(path: Path) -> dict[tuple[int, str], str]:
    require(path.is_file(), f"Brak pliku tłumaczenia: {path}")
    out: dict[tuple[int, str], str] = {}
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, delimiter="\t")
        require(reader.fieldnames == ["line", "key_sha256", "pl"],
                "Nieprawidłowy nagłówek TSV: wymagane line, key_sha256, pl")
        for rec in reader:
            require(None not in rec, "Nieprawidłowa liczba kolumn TSV")
            try:
                number = int(rec["line"])
            except (TypeError, ValueError) as ex:
                raise PatchError(f"Nieprawidłowy numer wiersza: {rec['line']}") from ex
            kh = rec["key_sha256"]
            require(re.fullmatch(r"[0-9a-f]{64}", kh or "") is not None, "Nieprawidłowy key_sha256")
            value = rec["pl"]
            require(value is not None, "Pusta kolumna TSV")
            require("\n" not in value and "\r" not in value and "\t" not in value,
                    f"Fizyczne znaki końca linii lub tabulatory w tłumaczeniu {number}")
            require('"' not in value, f"Znaki ASCII cudzysłowu w tłumaczeniu {number}: użyj „…”")
            pair = (number, kh)
            require(pair not in out, f"Zduplikowany wpis {pair}")
            out[pair] = value
    return out


TOKEN_PATTERN = re.compile(r"<[^<>]+>|\{[^{}]+\}|\\n|#[A-Za-z][A-Za-z0-9_]*")


def unquote(s: str) -> str:
    if s.startswith('"') and s.endswith('"'):
        return s[1:-1]
    return s


def validate_tokens(english: str, polish: str, line: int) -> None:
    a = Counter(TOKEN_PATTERN.findall(unquote(english)))
    b = Counter(TOKEN_PATTERN.findall(polish))
    require(a == b, f"Niezgodne tagi/zmienne w wierszu {line}: {dict(a)} != {dict(b)}")


def make_locale_text(asset: LocaleAsset, translations: dict[tuple[int, str], str],
                     allow_partial: bool = False) -> tuple[str, int, int]:
    # Reordering fallback must never auto-fill duplicated source keys.
    # The game's real Locale has five such duplicated keys with different EN text.
    # Matching them by hash alone would silently apply the wrong translation.
    source_key_counts: Counter[str] = Counter()
    for original_line in asset.text.split("\n"):
        original_cols = split_locale(original_line)
        if len(original_cols) == 7:
            source_key_counts[digest(original_cols[0].encode("utf-8"))] += 1
    by_key: dict[str, set[str]] = defaultdict(set)
    for (_, kh), value in translations.items():
        if value.strip():
            by_key[kh].add(value)
    unique = {kh: next(iter(v)) for kh, v in by_key.items()
              if len(v) == 1 and source_key_counts[kh] == 1}
    result: list[str] = []
    matched = 0
    eligible = 0
    for number, line in enumerate(asset.text.split("\n"), 1):
        cols = split_locale(line)
        if len(cols) != 7:
            result.append(line)
            continue
        eligible += 1
        key_hash = digest(cols[0].encode("utf-8"))
        pl = translations.get((number, key_hash), "") or unique.get(key_hash, "")
        if pl.strip():
            validate_tokens(cols[1], pl, number)
            cols[2] = f'"{pl}"' if "_" in pl else pl
            matched += 1
        else:
            # Keep original English as a fallback; never silently retain Russian.
            cols[2] = cols[1]
        result.append("_".join(cols))
    require(eligible > 100, f"Niepoprawny plik Locale: tylko {eligible} wierszy")
    require(allow_partial or matched == eligible,
            f"Niepełne tłumaczenie: {matched}/{eligible}. Użyj --allow-partial do testów")
    require(matched > 0, "Nie znaleziono ani jednego dopasowanego tłumaczenia")
    return "\n".join(result), matched, eligible


def copy_bytes(src, dst, count: int) -> None:
    while count:
        block = src.read(min(count, 4 * 1024 * 1024))
        require(bool(block), "Nieoczekiwany koniec pliku przy kopiowaniu")
        dst.write(block)
        count -= len(block)


def patched_file(asset: LocaleAsset, content: str, dest: Path) -> None:
    utf8 = content.encode("utf-8")
    body = asset.name_prefix + struct.pack("<I", len(utf8)) + utf8
    body += b"\x00" * (align(len(body), 4) - len(body))
    new_object_size = len(body)
    new_span = align(new_object_size, 8)
    delta = new_span - asset.old_span
    new_total = asset.file_size + delta
    require(0 <= new_total <= 0xFFFFFFFF, "Nowy plik przekracza zakres formatu v20")
    new_meta = bytearray(asset.metadata)
    struct.pack_into("<I", new_meta, asset.target.metadata_pos + 12, new_object_size)
    for obj in asset.objects:
        if obj.start > asset.target.start:
            next_pos = obj.start + delta
            require(0 <= next_pos <= 0xFFFFFFFF, "Offset obiektu nie mieści się w formacie")
            struct.pack_into("<I", new_meta, obj.metadata_pos + 8, next_pos)
    struct.pack_into(">I", new_meta, 4, new_total)
    with asset.path.open("rb") as fin, dest.open("wb") as fout:
        fout.write(new_meta)
        fin.seek(asset.data_offset)
        copy_bytes(fin, fout, asset.target.start)
        fout.write(body)
        fout.write(b"\0" * (new_span - len(body)))
        fin.seek(asset.data_offset + asset.next_start)
        copy_bytes(fin, fout, asset.file_size - asset.data_offset - asset.next_start)
        fout.flush()
        os.fsync(fout.fileno())
    require(dest.stat().st_size == new_total, "Nieprawidłowa długość zbudowanego pliku")
    check = get_locale(dest)
    require(check.text == content, "Weryfikacja nowego zasobu nie powiodła się")


def running_game() -> bool:
    if sys.platform.startswith("linux"):
        for proc in Path("/proc").iterdir():
            if not proc.name.isdigit():
                continue
            try:
                comm = (proc / "comm").read_text(errors="replace").strip().lower()
                if comm.startswith("anvil saga") or comm.startswith("anvilsaga"):
                    return True
            except (OSError, PermissionError):
                continue
    elif sys.platform == "win32":
        # Avoid rewriting a live Unity asset while the Windows game is running.
        try:
            tasks = subprocess.run(["tasklist", "/FO", "CSV", "/NH"],
                                   capture_output=True, text=True, errors="replace",
                                   timeout=8, check=False)
            if tasks.returncode == 0:
                for item in csv.reader(tasks.stdout.splitlines()):
                    if item and item[0].strip().lower() in ("anvil saga.exe", "anvilsaga.exe"):
                        return True
        except (OSError, subprocess.TimeoutExpired):
            pass
    return False


def atomic_copy(src: Path, dest: Path) -> None:
    fd, name = tempfile.mkstemp(prefix=".anvilsaga-", suffix=".tmp", dir=dest.parent)
    os.close(fd)
    tmp = Path(name)
    try:
        shutil.copy2(src, tmp)
        os.replace(tmp, dest)
    finally:
        tmp.unlink(missing_ok=True)


def state_file(resource: Path) -> Path:
    return Path(str(resource) + STATE_SUFFIX)


def backup_file(resource: Path) -> Path:
    return Path(str(resource) + BACKUP_SUFFIX)


def install(args) -> None:
    resource = args.game_dir / RESOURCE_REL
    backup = backup_file(resource)
    state_path = state_file(resource)
    require(not running_game(), "Gra Anvil Saga jest uruchomiona. Zamknij ją przed zmianami")
    require(resource.is_file(), f"Brak pliku: {resource}")
    state = None
    if state_path.exists():
        state = json.loads(state_path.read_text(encoding="utf-8"))
        require(backup.exists(), "Brak kopii oryginału, mimo istniejącego stanu instalacji")
        require(digest_file(backup) == state["original_sha256"], "Kopia oryginału ma inny hash")
        require(digest_file(resource) == state["installed_sha256"],
                "Plik gry zmodyfikowano po instalacji: bezpieczne ponowienie niemożliwe")
        source = backup
    else:
        require(not backup.exists(), "Istnieje kopia zapasowa bez stanu instalacji: wymagana kontrola ręczna")
        require(not Path(str(resource) + ".bak").exists(),
                "Znaleziono resources.assets.bak (prawdopodobnie inny mod). Najpierw przywróć czystą wersję gry")
        source = resource
    asset = get_locale(source)
    translations = load_translations(args.tsv)
    text, matched, total = make_locale_text(asset, translations, args.allow_partial)
    print(f"Dopasowano {matched}/{total} wierszy; plik oryginalny SHA256 {digest_file(source)}")
    if not args.apply:
        print("TRYB PODGLĄDU: nie zapisano żadnych plików. Dodaj --apply, aby zainstalować")
        return
    require(os.access(resource.parent, os.W_OK) and os.access(resource, os.W_OK),
            "Brak uprawnień zapisu do katalogu/zasobu gry: uruchom instalator jako właściciel Steam")
    # Create a private pristine copy once. Never overwrite it on upgrade/reinstall.
    if state is None:
        atomic_copy(resource, backup)
        require(digest_file(resource) == digest_file(backup), "Kopia oryginału nie przeszła weryfikacji")
    fd, name = tempfile.mkstemp(prefix=".anvil-saga-pl-", suffix=".assets", dir=resource.parent)
    os.close(fd)
    temp = Path(name)
    try:
        patched_file(asset, text, temp)
        patched_hash = digest_file(temp)
        os.chmod(temp, resource.stat().st_mode & 0o777)
        os.replace(temp, resource)
        new_state = {"schema": 1, "original_sha256": digest_file(backup),
                     "installed_sha256": patched_hash, "matched": matched, "total": total}
        # Failure to save state means uninstall cannot verify patch safely.
        fd2, tmpname = tempfile.mkstemp(prefix=".anvil-saga-state-", dir=resource.parent)
        with os.fdopen(fd2, "w", encoding="utf-8") as f:
            json.dump(new_state, f, indent=2)
            f.flush(); os.fsync(f.fileno())
        os.replace(tmpname, state_path)
        print("ZAINSTALOWANO. W grze wybierz drugi język (Русский).")
    finally:
        temp.unlink(missing_ok=True)


def uninstall(args) -> None:
    resource = args.game_dir / RESOURCE_REL
    backup = backup_file(resource)
    state_path = state_file(resource)
    require(not running_game(), "Gra Anvil Saga jest uruchomiona")
    require(state_path.exists() and backup.exists(), "Brak stanu/kopii polskiego moda: niczego nie przywracam")
    state = json.loads(state_path.read_text(encoding="utf-8"))
    require(digest_file(backup) == state["original_sha256"], "Naruszona kopia oryginału")
    require(resource.is_file() and digest_file(resource) == state["installed_sha256"],
            "Plik gry zmienił się po instalacji; odinstalowanie zatrzymane")
    if not args.apply:
        print("TRYB PODGLĄDU: kopia jest poprawna, przywrócenie możliwe. Dodaj --apply")
        return
    atomic_copy(backup, resource)
    require(digest_file(resource) == state["original_sha256"], "Błąd weryfikacji przywróconego zasobu")
    state_path.unlink()
    # Keep backup as an extra safety copy? Remove only after successful verification.
    backup.unlink()
    print("ODINSTALOWANO. Oryginalny resources.assets przywrócony.")


def main(argv=None):
    p = argparse.ArgumentParser(description="Anvil Saga — polski patch lokalizacji (Unity v20)")
    sub = p.add_subparsers(dest="action", required=True)
    scan = sub.add_parser("inspect", help="Diagnostyka pliku Locale, bez zapisu")
    extract = sub.add_parser("extract", help="Eksport prywatnego źródła EN i pustego TSV PL")
    inst = sub.add_parser("install", help="Instalacja PL; bez --apply tylko podgląd")
    unst = sub.add_parser("uninstall", help="Przywrócenie oryginału; bez --apply tylko podgląd")
    for sp in (scan, extract, inst, unst):
        sp.add_argument("--game-dir", type=Path, default=None,
                        help="Katalog gry zawierający Anvil Saga_Data; alternatywnie ANVIL_SAGA_GAME_DIR")
    extract.add_argument("--source-out", type=Path, default=ROOT / "work/source_english.tsv")
    extract.add_argument("--skeleton-out", type=Path, default=ROOT / "work/translation_pl_skeleton.tsv")
    inst.add_argument("--tsv", type=Path, default=TRANSLATIONS)
    inst.add_argument("--allow-partial", action="store_true", help="Testy: niepełne PL zastępuj EN")
    for sp in (inst, unst):
        sp.add_argument("--apply", action="store_true", help="Zapisz zmiany w katalogu gry")
    args = p.parse_args(argv)
    if args.game_dir is None:
        configured = os.environ.get(GAME_DIR_ENV, "").strip()
        if not configured:
            p.error("Podaj --game-dir <katalog gry> lub ustaw ANVIL_SAGA_GAME_DIR")
        args.game_dir = Path(configured)
    args.game_dir = args.game_dir.expanduser().resolve()
    try:
        if args.action == "inspect":
            asset = get_locale(args.game_dir / RESOURCE_REL)
            rows = list(entries(asset.text))
            print(f"Plik: {asset.path}")
            print(f"SerializedFile v20, Locale: {len(rows)} rekordów, {len(asset.text.encode('utf-8'))} B")
            print(f"SHA256 Locale: {digest(asset.text.encode('utf-8'))}")
            print("Plik gry nie został zmieniony")
        elif args.action == "extract":
            public_skeleton_and_private_source(get_locale(args.game_dir / RESOURCE_REL),
                                               args.source_out, args.skeleton_out)
        elif args.action == "install":
            install(args)
        elif args.action == "uninstall":
            uninstall(args)
    except (PatchError, OSError, ValueError, KeyError) as error:
        print(f"BŁĄD: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
