# Tłumaczenie i warstwa techniczna

Oryginalny zasób `Locale` jest przechowywany w pliku Unity `Anvil Saga_Data/resources.assets` w instalacji gracza. Publiczne spolszczenie nie zawiera oryginału gry. `data/translation_pl.tsv` to 9815 numerowanych wierszy z `key_sha256` i polskim tekstem.

Instalator podmienia kolumnę językową rosyjską na polską; w grze należy wybrać `Русский`. Zachowuje klucze, oryginalny język angielski, tokeny i format Unity SerializedFile v20.

Wersja użytkownika końcowego (Go) nie wymaga żadnych dodatkowych środowisk uruchomieniowych. Python pozostaje opcjonalnym narzędziem deweloperskim do eksportu źródeł i audytu tekstów.

Do testowania dialogów należy zweryfikować polskie znaki, długie etykiety, odmianę nazw własnych, teksty wyborów i zgodność dialogów z wydarzeniami fabularnymi.
