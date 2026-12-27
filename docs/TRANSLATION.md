# Zasady tłumaczenia i wydania

- Język źródłowy: angielski z legalnie posiadanej kopii gry. Francuski projekt jest wyłącznie pomocą kontekstową, bez kopiowania jego plików.
- Publiczna tabela: `data/translation_pl.tsv` z kolumnami `line`, `key_sha256`, `pl` (obecna wersja **QA03**).
- Prywatny eksport EN: `work/source_english.tsv`; nigdy nie publikować.
- Nie zmieniaj `line` i `key_sha256`; zachowuj znaczniki formatowania, zmienne i dosłowne sekwencje `\n`.
- Powtórzone angielskie teksty porównuj, ale warianty zależne od osoby, płci i przedmiotu mogą wymagać różnych polskich form.
- Wszystkie korekty rejestruj z numerem wiersza w dokumentacji QA.
- Przed instalacją wykonaj kontrolę `python3 -m tools.check_translations` (jeśli masz źródło EN) i podgląd `./install-linux.sh --game-dir "<KATALOG_GRY>" --non-interactive`.
- Skrypty systemowe automatycznie wykrywają grę przez biblioteki Steam, a lokalizację można wskazać przez `--game-dir` lub `ANVIL_SAGA_GAME_DIR`. Katalog projektu jest wyznaczany automatycznie.
- Nie usuwaj kopii oryginału gry przy sprzątaniu katalogu projektu. Backup stanu instalatora jest w katalogu gry, nie w repozytorium.
- Nie ogłaszaj pełnej zgodności z Windows ani z innymi wersjami Unity bez testów.
