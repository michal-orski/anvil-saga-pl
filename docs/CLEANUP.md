# Czyszczenie katalogu projektu — bez utraty danych

Prace porządkowe dotyczą wyłącznie katalogu repozytorium. Skrypt nie dotyka plików w instalacji gry ani kopii wykonanych przez instalator. Projekt może znajdować się w dowolnej lokalizacji.

## Podgląd

```bash
python3 scripts/cleanup_project.py
```

Polecenie wyszukuje rozpoznane historyczne paczki w katalogu głównym (nigdy `data/translation_pl.tsv`), stare archiwa ZIP, szablon `work/translation_pl_skeleton.tsv`, katalogi testowe `work/anvil-test.*`, pamięci podręczne Pythona i nieaktualne dokumenty/konfiguracje poprzednich wersji projektu.

## Przeniesienie do kwarantanny

```bash
python3 scripts/cleanup_project.py --apply
```

Kandydaci zostaną **przeniesieni, nie skasowani** do `work/cleanup-quarantine/<data>/`. Katalog jest ignorowany przez Git. Zapisany `MANIFEST.txt` pozwala sprawdzić, które pliki przeniesiono.

Jeżeli pliki są śledzone przez Git, skrypt pomija je i wypisuje `POMINIĘTO (Git)`. Przed wykonaniem `git rm` konieczny jest osobny przegląd zmian.

## Chronione pliki

- `data/translation_pl.tsv` — aktualny przekład QA03.
- `work/source_english.tsv` — prywatne źródło do korekty językowej.
- `work/manual-backup/` — ręczne kopie danych testowych.
- Pliki `resources.assets`, kopie i pliki stanu instalatora w katalogu gry.
- Kod narzędzi, testy, dokumentacja, `.gitignore` i `.github/`.

Przed i po sprzątaniu uruchom testy. Nie używaj `sudo`.
