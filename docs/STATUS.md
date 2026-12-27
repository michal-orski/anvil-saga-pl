# Stan Anvil Saga PL — 2026-12-27

| Obszar | Status |
|---|---|
| Eksport oryginalnego `Locale` | 9815 wpisów; Unity SerializedFile v20 |
| Teksty PL | 9815/9815 (100% pól wypełnionych), **QA03** |
| Kontrola identyfikatorów i znaczników | 0 wykrytych błędów na QA03 |
| Testy kodu | 37 testów automatycznych na Linux, w tym wykrywanie Steam, wybór ścieżki i testy instalatora (Windows: testy symulowane) |
| Test na kopii rzeczywistego `resources.assets` | instalacja, odinstalowanie, porównanie binarne: PASS |
| Test gry na Linux Mint / Steam | pierwsze uruchomienie z polskim tekstem: PASS |
| Pełna korekta fabuły i rozgałęzień | w toku |
| Windows | wykrywanie bibliotek Steam w testach syntetycznych; praktyczne uruchomienie instalatora `.cmd` do zweryfikowania |
| GitHub | repozytorium i wydanie beta w przygotowaniu |

## Obsługiwany zasób

- SHA-256 tekstu bazowego `Locale`: `ef1e03c7979bfd7e9714c4cff6f2ad7d64013f1d369588325a599e6c61ae8879`.
- SHA-256 oryginalnego `resources.assets` użytego w testach: `1562c621ee5c2efc6dc179b4aaa7060ba261e75bc2e7210803721bbdcad2070c`.
- Występuje pięć powtórzonych kluczy technicznych; nie można dopasowywać przekładów jedynie na podstawie samego klucza.

Te hasze opisują **przetestowaną wersję gry**, nie lokalizację ani tożsamość osoby testującej. Pliki gry użytkowników mogą się różnić po aktualizacji. Patcher ma zatrzymać działanie przy niezgodnej strukturze.

## Otwarte punkty

1. Korekta kontekstowa nazw przedmiotów, zaimków i niejednoznacznych dialogów.
2. Kontrola najdłuższych etykiet UI oraz obsługi zapisu gry w różnych rozdziałach.
3. Testy Windows i innych konfiguracji Steam.
4. Weryfikacja licencji i praw do publicznego wydania.

**100% uzupełnionych pól nie oznacza 100% ręcznie skorygowanych dialogów.**
