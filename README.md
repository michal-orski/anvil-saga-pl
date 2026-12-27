# Anvil Saga PL — nieoficjalne spolszczenie (beta)

Polskie tłumaczenie gry **Anvil Saga**: interfejs, opisy, samouczek i dialogi. Projekt społecznościowy, niepowiązany oficjalnie z twórcami gry.

## Status i kompatybilność

- **9815/9815** rekordów `Locale` ma polską wersję (redakcja **QA03**).
- Zaliczone testy instalacji i przywracania oryginału na kopii rzeczywistego pliku `resources.assets`; wstępny test gry na Linux Mint/Steam zakończył się pomyślnie.
- Obsługiwany rozpoznany format: **Unity SerializedFile v20** oraz zasób `Locale` o 9815 rekordach. Nie gwarantujemy zgodności z innymi wydaniami gry.
- Polska wersja **zastępuje drugą pozycję językową `Русский`**. Nie dodaje osobnego wyboru języka polskiego.
- Pełna korekta wszystkich ścieżek fabularnych i testy na Windows nie zostały jeszcze ukończone.

Repozytorium zawiera autorskie narzędzia i polskie tłumaczenie, **nie zawiera oryginalnych plików gry**. Wymaga Pythona 3; zewnętrzne paczki Pythona nie są wymagane.

## Jak znaleźć katalog gry

Otwórz **Steam → Biblioteka → Anvil Saga → Właściwości → Zainstalowane pliki → Przeglądaj**. Skopiuj ścieżkę otwartego katalogu **Anvil Saga** (tego, który zawiera `Anvil Saga_Data`). Gra może być zainstalowana w dowolnej bibliotece Steam.

Pobrane repozytorium można umieścić w **dowolnym katalogu**. Nie musi znajdować się obok gry.

## Instalacja — Linux

Zamknij grę i upewnij się, że Steam nie aktualizuje jej plików. Otwórz terminal w katalogu pobranego repozytorium i uruchom najpierw podgląd:

```bash
./install.sh --game-dir "/ścieżka/do/Anvil Saga"
```

Jeżeli wynik poprawnie identyfikuje zasób i wskazuje pełne dopasowanie, wykonaj instalację:

```bash
./install.sh --game-dir "/ścieżka/do/Anvil Saga" --apply
```

`/ścieżka/do/Anvil Saga` jest **symbolem zastępczym** — wstaw rzeczywistą lokalizację wskazaną przez Steam. Nie używaj `sudo`.

Możesz również jednorazowo ustawić zmienną środowiskową (działa we wszystkich poleceniach narzędzia):

```bash
export ANVIL_SAGA_GAME_DIR="/ścieżka/do/Anvil Saga"
./install.sh                 # podgląd
./install.sh --apply         # instalacja
```

Po instalacji uruchom grę i w ustawieniach języka wybierz **`Русский`** — w tym miejscu wyświetla się polskie tłumaczenie.

## Odinstalowanie — Linux

Po zamknięciu gry:

```bash
./uninstall.sh --game-dir "/ścieżka/do/Anvil Saga"           # podgląd
./uninstall.sh --game-dir "/ścieżka/do/Anvil Saga" --apply   # przywrócenie
```

Instalator zapisuje kopię i plik stanu **obok oryginalnego `resources.assets`**, a odinstalowanie weryfikuje sumy SHA-256. Nie usuwaj ich ręcznie. Przy konfliktach z innymi modami lub po aktualizacji gry nie próbuj wymuszać nadpisania pliku — sprawdź stan instalacji.

## Windows (wersja eksperymentalna)

Zainstaluj Python 3 z obsługą polecenia `py -3`, otwórz `cmd.exe` w katalogu repozytorium i podaj katalog gry w parametrze `--game-dir`:

```bat
install.cmd --game-dir "D:\SteamLibrary\steamapps\common\Anvil Saga"
install.cmd --game-dir "D:\SteamLibrary\steamapps\common\Anvil Saga" --apply
uninstall.cmd --game-dir "D:\SteamLibrary\steamapps\common\Anvil Saga" --apply
```

Pokazana lokalizacja jest **przykładowa**, nie wymagana. Na Windows wykonano tylko testy pośrednie; zalecamy ostrożność i ręczny backup przed pierwszym użyciem. Najpierw uruchom podgląd bez `--apply`.

## Narzędzia i testy

```bash
python3 -m unittest discover -s tests -v
python3 scripts/preflight_publication.py
```

Dla osób rozwijających tłumaczenie (wymaga własnej instalacji gry):

```bash
python3 tools/anvilsaga.py extract --game-dir "/ścieżka/do/Anvil Saga"
python3 -m tools.check_translations
```

`extract` zapisuje prywatny plik `work/source_english.tsv`. Nie włączaj go do Git. Kontrola `check_translations` wymaga tego źródła; w repozytorium publicznym na GitHub Actions wykonywane są testy syntetyczne i kontrola plików publicznych, które źródła nie wymagają.

Projektowa tabela `data/translation_pl.tsv` zawiera wyłącznie `line`, `key_sha256`, `pl`.

## Dokumentacja

[Stan prac](docs/STATUS.md) · [Glosariusz](docs/GLOSSARY.md) · [Zasady tłumaczenia](docs/TRANSLATION.md) · [QA02](docs/QA02.md) · [QA03](docs/QA03.md) · [Sprzątanie](docs/CLEANUP.md)

## Prawa i dystrybucja

Projekt nie jest oficjalnym tłumaczeniem. Francuski projekt `bret17/anvil-saga-fr` stanowił materiał porównawczy/techniczny; jego plików nie dołączamy. Repozytorium nie zawiera binariów ani angielskich plików gry. **Przed udostępnieniem publicznej wersji** należy potwierdzić możliwość dystrybucji przekładu oraz przyjąć świadomą decyzję o licencji na własny kod i teksty. Brak pliku `LICENSE` nie oznacza udzielenia domyślnej licencji open source.
