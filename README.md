# Anvil Saga PL — nieoficjalne spolszczenie (beta)

Polska lokalizacja gry **Anvil Saga**: interfejs, opisy, samouczek i dialogi. Projekt społecznościowy, niepowiązany oficjalnie z twórcami gry.

## Najważniejsze informacje

- **9815/9815** rekordów `Locale` ma polskie tłumaczenie (**QA03**).
- Obsługiwany rozpoznany format: **Unity SerializedFile v20** i zasób `Locale` o 9815 rekordach.
- Polska wersja zastępuje język `Русский` w ustawieniach gry. Nie dodaje osobnego wyboru `Polski`.
- Test instalacji w grze na Linux/Steam — pozytywny. Windows x64 wymaga jeszcze rzeczywistego testu.
- **Do instalacji i odinstalowania NIE trzeba instalować Pythona, Go, Unity Editor ani Unity Hub.** Wystarczy zainstalowana gra oraz pliki z odpowiedniego wydania ZIP. Steam nie musi być uruchomiony.

## Instalacja — wybierz wydanie odpowiednie dla systemu

Pobierz odpowiedni **gotowy pakiet** z sekcji [Releases](https://github.com/michal-orski/anvil-saga-pl/releases). **Nie używaj przycisku „Code → Download ZIP” do instalacji**, ponieważ archiwum źródeł nie zawiera skompilowanych programów `bin/`.

| System | Pakiet ZIP | Instalacja | Odinstalowanie |
|---|---|---|---|
| Linux x86-64 | `anvil-saga-pl-linux-x64.zip` | `install-linux.sh` | `uninstall-linux.sh` |
| Windows x64 | `anvil-saga-pl-windows-x64.zip` | `install-windows.cmd` | `uninstall-windows.cmd` |

**Przed wykonaniem operacji zamknij grę** i poczekaj na zakończenie aktualizacji Steam. Nie używaj `sudo`.

### Linux

Rozpakuj ZIP do dowolnego folderu, a następnie uruchom w nim:

```bash
./install-linux.sh
```

Aby cofnąć spolszczenie:

```bash
./uninstall-linux.sh
```

### Windows

Rozpakuj ZIP, następnie dwukrotnie kliknij `install-windows.cmd`. Aby przywrócić oryginalną wersję, kliknij `uninstall-windows.cmd`. Windows może wyświetlić ostrzeżenie dla niepodpisanego programu; pliki nie zawierają Pythona ani środowiska Unity.

### Automatyczne wykrywanie i własna ścieżka

Instalatory wyszukują Anvil Saga w domyślnych i dodatkowych bibliotekach Steam zapisanych w `libraryfolders.vdf` oraz w manifeście gry **1587540**. Na Windows sprawdzają także typowe lokalizacje i rejestr Steam; na Linux instalacje natywne, Flatpak i Snap.

Po uruchomieniu możesz wybrać znalezioną instalację albo opcję **M — własna ścieżka**. Potwierdź wybraną lokalizację przed zapisem. Narzędzia najpierw sprawdzają zasób bez modyfikacji i dopiero potem pytają o wykonanie zmian.

Możesz również użyć poleceń bez interaktywnego menu:

```bash
# Linux — pokaż znalezione instalacje
./install-linux.sh --list

# Linux — tylko podgląd, bez zapisu
./install-linux.sh --game-dir "/ścieżka/do/Anvil Saga" --non-interactive

# Linux — wykonanie instalacji
./install-linux.sh --game-dir "/ścieżka/do/Anvil Saga" --apply

# Linux — cofnięcie instalacji
./uninstall-linux.sh --game-dir "/ścieżka/do/Anvil Saga" --apply
```

```bat
:: Windows — wskaż własny katalog
install-windows.cmd --game-dir "D:\SteamLibrary\steamapps\common\Anvil Saga" --apply

:: Windows — przywróć oryginał
uninstall-windows.cmd --game-dir "D:\SteamLibrary\steamapps\common\Anvil Saga" --apply
```

Obsługiwane są `--list`, `--game-dir`, `--non-interactive`, `--apply`, `ANVIL_SAGA_GAME_DIR`, `STEAM_PATH`, `STEAM_DIR` i `STEAMROOT`. `--apply` jest wymagane do automatycznego zapisu bez potwierdzania; samo uruchomienie nieinteraktywne domyślnie wykonuje tylko podgląd. Jeśli wybrano kilka instalacji i nie ma terminala interaktywnego, należy wskazać katalog parametrem. `STEAM_PATH` ogranicza wykrywanie do wskazanej instalacji Steam i jej bibliotek.

## Bezpieczeństwo i odinstalowanie

- Instalator odczytuje własny `data/translation_pl.tsv` i modyfikuje **lokalny** plik gry `Anvil Saga_Data/resources.assets`. Nie zawiera ani nie pobiera plików Unity z internetu.
- Wykorzystuje istniejący zasób lokalizacji — **nie wymaga Unity Editor ani zainstalowanego Unity**.
- Przed pierwszą instalacją tworzy kopię `resources.assets.anvil-saga-pl.original.bak` i stan `resources.assets.anvil-saga-pl.state.json` w katalogu gry.
- Nie nadpisuje nieznanej kopii zapasowej, nie usuwa cudzych modyfikacji i odmawia odinstalowania, jeśli gra została zmieniona po instalacji.
- Pliki kopii i stanu są zgodne z wcześniejszym instalatorem Python (schema 1). Nie usuwaj ich ręcznie.
- Po instalacji w ustawieniach gry wybierz **Русский**, aby zobaczyć polskie tłumaczenie.

## Dla programistów

Źródła samodzielnego instalatora znajdują się w `cmd/` i `internal/` (Go, tylko biblioteka standardowa). **Go jest potrzebne wyłącznie do kompilacji, nie użytkownikom.** Skrypt `scripts/build-release.sh` kompiluje programy dla Linux amd64 i Windows amd64 i tworzy dwa ZIP-y gotowe do udostępnienia. GitHub Actions buduje je automatycznie jako artefakty CI; publiczne wydanie GitHub Release należy utworzyć świadomie.

```bash
go test ./...
bash scripts/build-release.sh
```

Opcjonalne narzędzia dla opiekunów projektu nadal są napisane w Pythonie 3, ale **nie są używane przez instalatory**: `tools/anvilsaga.py`, `tools/check_translations.py`, `scripts/preflight_publication.py` i testy w `tests/`. Pomagają analizować źródła i prowadzić QA. Nie są dołączane do paczek dla użytkowników.

## Dokumentacja

[Stan prac](docs/STATUS.md) · [Glosariusz](docs/GLOSSARY.md) · [Zasady tłumaczenia](docs/TRANSLATION.md) · [QA02](docs/QA02.md) · [QA03](docs/QA03.md)

## Prawa i dystrybucja

Projekt nie jest oficjalnym tłumaczeniem. Repozytorium i pakiety instalacyjne nie zawierają zasobów ani binariów oryginalnej gry. Projekt francuski `bret17/anvil-saga-fr` stanowił materiał pomocniczy; jego plików nie dołączamy. Możliwość dystrybucji przekładu oraz licencja autorskiego kodu wymagają odrębnego rozstrzygnięcia z właścicielami praw. Brak pliku `LICENSE` nie stanowi zgody na wykorzystanie kodu lub tłumaczenia.
