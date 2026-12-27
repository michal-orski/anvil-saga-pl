# Anvil Saga PL — nieoficjalne spolszczenie (beta)

Polskie tłumaczenie gry **Anvil Saga**: interfejs, opisy, samouczek i dialogi. Projekt społecznościowy, niepowiązany oficjalnie z twórcami gry.

## Status i kompatybilność

- **9815/9815** rekordów `Locale` ma polską wersję (redakcja **QA03**).
- Zaliczone testy instalacji i przywracania oryginału na kopii rzeczywistego pliku `resources.assets`; wstępny test gry na Linux Mint/Steam zakończył się pomyślnie.
- Obsługiwany rozpoznany format: **Unity SerializedFile v20** oraz zasób `Locale` o 9815 rekordach. Nie gwarantujemy zgodności z innymi wydaniami gry.
- Polska wersja **zastępuje drugą pozycję językową `Русский`**. Nie dodaje osobnego wyboru języka polskiego.
- Pełna korekta wszystkich ścieżek fabularnych i testy na Windows nie zostały jeszcze ukończone.

Repozytorium zawiera autorskie narzędzia i polskie tłumaczenie, **nie zawiera oryginalnych plików gry**. Wymaga Pythona 3; zewnętrzne paczki Pythona nie są wymagane.

## Instalatory dla Linux i Windows

Projekt dostarcza cztery osobne skrypty:

| System | Instalacja | Odinstalowanie |
|---|---|---|
| Linux / Steam / Proton | `install-linux.sh` | `uninstall-linux.sh` |
| Windows / Steam | `install-windows.cmd` | `uninstall-windows.cmd` |

**Automatyczne wykrywanie:** instalatory sprawdzają katalog Steama, jego plik `libraryfolders.vdf` i manifest gry (`appmanifest_1587540.acf`), także w dodatkowych bibliotekach Steam. Na Linux obsługiwane są typowe instalacje Steam, Steam Flatpak i ścieżka używana przez Debiana/Ubuntu; na Windows instalacja Steam może zostać wykryta również przez rejestr systemowy. Wykrywane są tylko katalogi zawierające `Anvil Saga_Data/resources.assets`.

**Wybór lokalizacji:** gdy uruchomisz skrypt interaktywnie, zobaczysz znalezione katalogi i będziesz mógł wybrać jeden z nich **lub podać własny**. Również wówczas, gdy gra została znaleziona automatycznie. Lokalizacja repozytorium i gry może być dowolna.

**Zasady bezpieczeństwa:** najpierw wykonywany jest podgląd bez zapisu. Dopiero po potwierdzeniu (`t`) instalator zmienia plik gry. Gdy wywołasz skrypt w nieinteraktywnym terminalu / automatyzacji, samo wykonanie bez `--apply` nie zapisuje zmian. Nie używaj `sudo`.

### Linux — instalacja

Zamknij grę oraz upewnij się, że Steam nie aktualizuje jej plików. W terminalu w katalogu repozytorium uruchom:

```bash
./install-linux.sh
```

Wybierz wykrytą lub własną lokalizację, sprawdź komunikat podglądu i potwierdź instalację. Jeśli chcesz wskazać katalog od razu:

```bash
./install-linux.sh --game-dir "/ścieżka/do/Anvil Saga" --non-interactive  # tylko podgląd
./install-linux.sh --game-dir "/ścieżka/do/Anvil Saga" --apply
```

W **interaktywnym terminalu** pierwsze polecenie również może poprosić o zatwierdzenie po podglądzie. Jeśli chcesz mieć pewność, że polecenie wyłącznie pokazuje podgląd, dodaj `--non-interactive`.

### Linux — odinstalowanie

```bash
./uninstall-linux.sh
```

Albo z ręcznie wskazanym katalogiem gry:

```bash
./uninstall-linux.sh --game-dir "/ścieżka/do/Anvil Saga" --non-interactive  # podgląd
./uninstall-linux.sh --game-dir "/ścieżka/do/Anvil Saga" --apply
```

### Windows — instalacja

Zainstaluj **Python 3** (polecenie `py -3` albo `python`), a następnie uruchom skrypt dwuklikiem lub w `cmd.exe`:

```bat
install-windows.cmd
```

Zobaczysz znalezioną lokalizację gry i możliwość wpisania własnej ścieżki. Alternatywnie:

```bat
install-windows.cmd --game-dir "D:\SteamLibrary\steamapps\common\Anvil Saga" --apply
```

### Windows — odinstalowanie

```bat
uninstall-windows.cmd
```

Możesz również podać własną lokalizację:

```bat
uninstall-windows.cmd --game-dir "D:\SteamLibrary\steamapps\common\Anvil Saga" --apply
```

**Windows wymaga jeszcze rzeczywistych testów na komputerze z tym systemem.** Wykrywanie lokalizacji Windows i logika instalacji zostały przetestowane syntetycznie, ale samo wykonywanie plików `.cmd` nie było możliwe w środowisku testowym Linux.

### Opcje zaawansowane

`--list` pokazuje znalezione instalacje bez żadnych zmian. `--game-dir` wybiera katalog bez menu (można podać też katalog `Anvil Saga_Data` albo plik `resources.assets`). `--non-interactive` wyłącza pytania. `--apply` pozwala na zapis po udanym podglądzie; przy wielu wykrytych grach w trybie bez pytań trzeba jawnie podać `--game-dir`. Zmienna `ANVIL_SAGA_GAME_DIR` bezpośrednio wybiera wskazany katalog gry (pierwszeństwo ma parametr `--game-dir`). Zmienna `STEAM_PATH` pozwala wskazać katalog klienta Steam; gdy jest ustawiona, wyszukiwanie odbywa się tylko w tym katalogu i w bibliotekach wymienionych w jego `libraryfolders.vdf`, bez przeszukiwania innych domyślnych lokalizacji. Analogicznie działają `STEAM_DIR` i `STEAMROOT`.

Gdy automatyczne wykrywanie nie znajdzie gry, Steam umożliwia sprawdzenie jej lokalizacji: **Biblioteka → Anvil Saga → Właściwości → Zainstalowane pliki → Przeglądaj**. Wklej ścieżkę do instalatora.

Po instalacji uruchom grę i wybierz język **`Русский`**, który jest zastępowany polskim tłumaczeniem. Skrypt tworzy oryginalną kopię `resources.assets` i metadane odinstalowania obok pliku gry. Nie usuwaj ich ręcznie. Odinstalowanie weryfikuje sumy SHA-256 i odmawia nadpisania pliku w przypadku konfliktu z innym modem albo aktualizacją gry.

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
