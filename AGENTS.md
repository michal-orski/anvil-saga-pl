# Zasady projektu — Anvil Saga PL

## Cel

Nieoficjalne polskie tłumaczenie gry **Anvil Saga**. Projekt musi być przenośny: żadnych osobistych ścieżek do gry ani repozytorium.

## Użytkownik końcowy — zero zależności

- Instalacja i odinstalowanie używają wyłącznie natywnego programu `bin/anvil-saga-pl` (Linux) lub `bin/anvil-saga-pl.exe` (Windows) uruchamianego skryptami systemowymi.
- **Nie wymagać od gracza zainstalowanego Pythona, Go, Unity Editor ani Unity Hub.** Gra dostarcza własne zasoby Unity.
- Binarne programy są kompilowane z Go (stdlib), dystrybuowane w oddzielnych paczkach Release dla Linux x64 i Windows x64.
- Wykrywać bibliotekę Steam i manifest 1587540; zawsze pozwalać na `--game-dir` albo interaktywne podanie lokalizacji.
- Przed jakąkolwiek modyfikacją wykonać podgląd, zachować oryginalny `resources.assets` i metadane SHA-256, nie nadpisywać kolidujących modów.
- Zachować kompatybilność z istniejącymi kopiami i plikami stanu `.anvil-saga-pl.*` po starym patcherze Python.

## Dane

- `data/translation_pl.tsv`: publiczny komplet 9815 rekordów tłumaczenia (QA03), tylko `line`, `key_sha256`, `pl`.
- `work/source_english.tsv`: prywatny eksport, nigdy nie trafia do Git i ZIP dla graczy.
- Nie publikować `resources.assets`, kopii bezpieczeństwa, stanu instalacji, osobistych ścieżek i tokenów.
- Francuski projekt tylko jako pomoc techniczna/kontekstowa, bez kopiowania jego plików.

## Rozwój / testy

```bash
go test ./...
bash scripts/build-release.sh
python3 -m unittest discover -s tests -v  # opcjonalne, wyłącznie dla programistów
python3 scripts/preflight_publication.py  # opcjonalne, przed publikacją
```

- Do testów stosować zasoby syntetyczne. Rzeczywista gra to Unity SerializedFile v20; nie podejmować modyfikacji w razie niezgodności.
- Wszystkie teksty, znaczniki `{0}`, `<...>`, `\\n` itp. zachować i walidować.
- Testy Windows natywne pozostają otwarte. Go cross-compilation nie zastępuje sprawdzenia działania Windows.
- Przed publikacją repozytorium i paczek uzyskać odpowiednie zgody dot. przekładu oraz sprawdzić licencje.
