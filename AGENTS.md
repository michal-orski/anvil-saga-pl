# Zasady projektu — Anvil Saga PL

## Cel

Nieoficjalne polskie tłumaczenie gry **Anvil Saga**. Projekt ma być przenośny: nie wolno zakładać nazwy konta użytkownika, katalogu domowego, położenia biblioteki Steam ani miejsca, w którym sklonowano repozytorium.

## Pliki i ścieżki

- Katalog projektu ustalaj względem lokalizacji bieżącego skryptu (`__file__` w Pythonie, katalog skryptu w Bash/CMD).
- W skryptach systemowych wykrywaj grę z bibliotek Steam i manifestu 1587540. Użytkownik może zawsze poprawić ścieżkę lub podać `--game-dir` / `ANVIL_SAGA_GAME_DIR`. Nie zakładaj konkretnej ścieżki instalacji Steam.
- `data/translation_pl.tsv` jest publiczną tabelą tłumaczenia; `work/source_english.tsv` jest prywatnym eksportem oryginalnego tekstu gry.
- **Nie publikuj** `work/`, angielskich źródeł, `resources.assets`, kopii zapasowych, plików stanu, tokenów i prywatnych konfiguracji.
- Do repozytorium nie dołączaj oryginalnych plików francuskiego projektu `bret17/anvil-saga-fr`; to wyłącznie materiał pomocniczy, którego warunki użycia należy szanować.

## Zasady tłumaczenia

- Tłumacz wyłącznie kolumnę `pl`; zachowuj `line` i `key_sha256`.
- Zachowuj znaczniki, zmienne i sterowanie (np. `{0}`, `#name`, `<color=...>`, `\n`).
- Sprawdzaj kontekst, odmianę, rodzaj i różne warianty wypowiedzi.
- Wątpliwości zapisuj do QA; nie zastępuj masowo niejednoznacznych terminów bez kontekstu.
- Wersja tekstów w repozytorium: **QA03** (9815/9815 pól wypełnionych). Nadal trwają testy kontekstowe.

## Weryfikacja

```bash
python3 -m unittest discover -s tests -v
python3 -m tools.check_translations  # wymaga prywatnego źródła work/source_english.tsv
python3 scripts/preflight_publication.py
```

- Niskopoziomowy patcher bez `--apply` zawsze działa w trybie podglądu. Skrypty systemowe pokazują podgląd, a w sesji interaktywnej pytają o potwierdzenie; `--non-interactive` zachowuje tryb podglądu bez `--apply`.
- `--apply` uruchamiaj dopiero po zamknięciu gry i po sprawdzeniu ścieżki oraz kopii zapasowej.
- Patcher obsługuje tylko zweryfikowany format Unity SerializedFile v20. Nie obchodzić zabezpieczeń przy niezgodnej wersji gry.
- Testuj w grze polskie znaki, menu, dialogi i dłuższe etykiety. Windows nie został jeszcze praktycznie zweryfikowany.
- Czyszczenie katalogu projektu: `python3 scripts/cleanup_project.py` (podgląd), potem ewentualnie `--apply` (kwarantanna, bez bezpośredniego kasowania).
- Przed publiczną publikacją przejrzyj `git diff --cached`, kwestie licencyjne i prawa do udostępniania tłumaczenia.
