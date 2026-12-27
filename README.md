# Anvil Saga — polskie tłumaczenie

Nieoficjalna polska lokalizacja gry **Anvil Saga**: 9 815 rekordów interfejsu, zadań i dialogów. Działa na lokalnej kopii gry — **repozytorium nie zawiera oryginalnego `resources.assets`**.

## Zrzuty ekranu

Poniżej przedstawiono przykładowe ekrany gry
Anvil Saga z zainstalowanym polskim tłumaczeniem.

![Polskie menu](screenshots/scr1.png)

![Polski interfejs](screenshots/scr2.png)

![Dialogi po polsku](screenshots/scr3.png)

![Zarządzanie kuźnią](screenshots/scr4.png)

![Polskie zadania](screenshots/scr5.png)

## Instalacja — bez plików `.exe`, Pythona, Go i Unity

Pobierz **cały** projekt (GitHub → **Code → Download ZIP**), rozpakuj, zamknij grę i uruchom skrypt właściwy dla systemu. Nie pobieraj samych plików `.cmd` lub `.sh`: potrzebują katalogów `scripts/` i `data/` obok siebie.

| System | Instalacja | Odinstalowanie | Wbudowany mechanizm |
|---|---|---|---|
| Windows 10/11 | `install-windows.cmd` (dwuklik) | `uninstall-windows.cmd` | Windows PowerShell 5.1 i .NET obecne w Windows |
| Linux | `./install-linux.sh` | `./uninstall-linux.sh` | Bash, Perl 5 i standardowe moduły Perla (`Digest::SHA`, `JSON::PP`, `Encode`) |

**Perl:** na Linux Mint i wielu dystrybucjach jest zwykle preinstalowany. Jeśli nie, skrypt wyświetli błąd; nie jest to instalator całkowicie niezależny od narzędzi systemowych. **Nie jest wymagany Python, Go ani Unity Editor/Hub.**

Skrypt automatycznie sprawdza standardowe biblioteki Steam i dodatkowe lokalizacje zapisane w `libraryfolders.vdf` oraz `appmanifest_1587540.acf`. Następnie pokazuje lokalizację i pozwala **zaakceptować ją lub wpisać własną ścieżkę**; ręczne wskazanie folderu działa także w przypadku braku automatycznego wykrycia.

### Linux — terminal

```bash
chmod +x install-linux.sh uninstall-linux.sh
./install-linux.sh
```

Aby tylko sprawdzić znalezione lokalizacje:

```bash
./install-linux.sh --list
```

Aby wskazać katalog gry bez dialogu i wykonać podgląd **bez zapisu**:

```bash
./install-linux.sh --game-dir '/ścieżka/do/Anvil Saga' --non-interactive
```

Dopiero po weryfikacji:

```bash
./install-linux.sh --game-dir '/ścieżka/do/Anvil Saga' --non-interactive --apply
```

### Windows — terminal (opcjonalnie)

Po rozpakowaniu można też użyć:

```bat
install-windows.cmd -List
install-windows.cmd -GameDir "D:\SteamLibrary\steamapps\common\Anvil Saga"
uninstall-windows.cmd -GameDir "D:\SteamLibrary\steamapps\common\Anvil Saga"
```

**Uruchomienie dwuklikiem domyślnie instaluje lub odinstalowuje spolszczenie** — po pokazaniu wykrytej ścieżki (lub wpisaniu własnej) i potwierdzeniu operacji. Po zaakceptowaniu lokalizacji wystarczy nacisnąć Enter przy pytaniu końcowym. Nie trzeba dopisywać `-Apply`.

Aby wyświetlić wyłącznie podgląd **bez zapisu**, użyj `-Preview`:

```bat
install-windows.cmd -Preview
uninstall-windows.cmd -Preview
```

W trybie automatycznym `-NonInteractive` zapis jest celowo wyłączony, dopóki jawnie nie podasz `-Apply`, np. `install-windows.cmd -GameDir "D:\SteamLibrary\steamapps\common\Anvil Saga" -NonInteractive -Apply`. `-List` zawsze tylko wyświetla lokalizacje. Nie ma potrzeby instalowania programu `.exe` ani zmieniania globalnych ustawień PowerShell.

### Włącz język polski

W grze wybierz **Settings → Language → Русский** (druga pozycja). Zastępujemy rosyjski slot, zachowując angielskie identyfikatory źródłowe.

## Zabezpieczenia

- Instalator odczytuje tylko lokalne `Anvil Saga_Data/resources.assets` i wymaga formatu Unity SerializedFile v20.
- Przed instalacją tworzy `resources.assets.anvil-saga-pl.original.bak` oraz `resources.assets.anvil-saga-pl.state.json` w katalogu gry.
- Weryfikuje sumy SHA-256 przed zmianą i przed odinstalowaniem. Odmówi pracy, jeżeli plik został zmieniony zewnętrznie lub wykryto potencjalnie kolidującą kopię innego moda.
- **Podgląd**: Linux bez `--apply`; Windows z `-Preview` (lub `-NonInteractive` bez `-Apply`) — bez zapisu. Zwykły dwuklik na Windows uruchamia instalację/deinstalację po potwierdzeniu.
- Odinstalowanie przywraca oryginał. Można też skorzystać ze Steam → Właściwości → Zainstalowane pliki → Sprawdź spójność plików gry.
- Przed operacją zamknij grę. Nie usuwaj ręcznie kopii `.bak` i pliku `.state.json`, dopóki spolszczenie jest zainstalowane.

## Gdy instalacja Windows przerwie się z błędem

Jeśli podgląd przechodzi, ale zapis kończy się błędem, **nie ponawiaj instalacji w ciemno**. W katalogu `Anvil Saga_Data` sprawdź obecność:

- `resources.assets` — aktualny plik gry;
- `resources.assets.anvil-saga-pl.original.bak` — kopia oryginału, jeśli została utworzona;
- `resources.assets.anvil-saga-pl.state.json` — stan ukończonej instalacji.

Nie usuwaj ani nie zmieniaj tych plików bez porównania sum SHA-256. W szczególności zachowaj kopię `.bak`, jeżeli istnieje. Po aktualizacji patchera zalecamy najpierw próbę instalacji i deinstalacji **na kopii pliku gry**, a dopiero później pracę na oryginalnym katalogu Steam.

W wersji Windows poprawiono atomową wymianę pliku (`File.Replace`): trzeci argument ma teraz poprawną, tymczasową ścieżkę zamiast wartości `null`. Test instalacji na rzeczywistym Windows wymaga ponownego potwierdzenia po tej zmianie.

## Struktura

```text
anvil-saga-pl/
├── install-linux.sh
├── uninstall-linux.sh
├── install-windows.cmd
├── uninstall-windows.cmd
├── scripts/
│   ├── linux/patcher.pl
│   └── windows/patcher.ps1
├── data/translation_pl.tsv
├── .gitignore
├── .gitattributes
└── README.md
```

Oryginalne zasoby, prywatne eksporty i kopie testowe nigdy nie trafiają do repozytorium.

## Status i ograniczenia

Tłumaczenie: **9 815 / 9 815**. Poprzednia wersja spolszczenia została sprawdzona w grze na Linux. Nowy **skrypt linuksowy** porównano bajt po bajcie z poprzednim patchem na syntetycznym zasobie 9 815 tekstów. **Instalator PowerShell na Windows przeszedł wykrywanie gry i podgląd; zapisywanie wymaga ponownego testu po poprawce atomowej podmiany pliku**, zanim wydamy wersję stabilną. Nie interpretuj samego pokrycia tekstów jako gwarancji kompletnej korekty językowej.

Narzędzia instalacyjne w tym repozytorium zostały opracowane niezależnie; francuski projekt `bret17/anvil-saga-fr` stanowił jedynie punkt odniesienia dla układu projektu. Prawa do gry i jej tekstów należą do ich właścicieli; publikacja przekładu może wymagać ich zgody.
