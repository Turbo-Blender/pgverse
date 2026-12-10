# Moduł Wykresy — od zdjęcia krzywej do wzoru funkcji

Moduł odwraca typowy przepływ pracy inżyniera: zamiast rysować wykres z funkcji, **wyciąga funkcję z wykresu**. Wejściem jest zdjęcie albo skan wykresu (nawet z książki), wyjściem — symboliczny wzór matematyczny opisujący narysowaną krzywą, razem z gotowym dokumentem LaTeX.

## Idea

Materiały dydaktyczne z automatyki i elektroniki są pełne wykresów charakterystyk (napięcie–prąd, częstotliwość–wzmocnienie, odpowiedź skokowa), których dane źródłowe są niedostępne. Odczyt ręczny jest pracochłonny i niedokładny. PGVerse robi to automatycznie: wykrywa osie i ich skale, ekstrahuje punkty krzywej, dopasowuje wzór metodą regresji symbolicznej i eksportuje gotowy kod `pgfplots` do Overleaf.

## Funkcjonalności

### 1. Detekcja osi i interpretacja skali

- Znajdowanie osi X i Y (poziomej, pionowej, ewentualnie wielu osi).
- Detekcja znaczników (ticków) na osiach i ich etykiet.
- OCR drobnych etykiet z dedykowanym preprocessingiem (osobna ścieżka, bo drobny tekst przy osiach wymaga innego przygotowania niż treść główna).
- Rozpoznawanie, czy oś jest **liniowa czy logarytmiczna**, oraz wykrywanie podstawy logarytmu — kluczowe dla poprawnego mapowania piksel → wartość danych.

### 2. Ekstrakcja punktów krzywej

Po ustaleniu układu współrzędnych moduł śledzi krzywą na obrazie (analiza konturów, filtrowanie szumu siatki) i zamienia piksele na pary `(x, y)` w rzeczywistych jednostkach z wykresu. Obsługuje osie zarówno liniowe, jak i logarytmiczne.

### 3. Regresja symboliczna (PySR)

Zamiast dopasowywać stały model (np. wielomian stopnia N), moduł używa **regresji symbolicznej** przez PySR: przeszukuje przestrzeń wyrażeń matematycznych w poszukiwaniu formuły minimalizującej błąd. Wynik to **analityczny wzór** (np. `y = a·e^{-bx} + c`), a nie tylko tablica współczynników. Dla danych pochodzących z realnych zjawisk fizycznych daje to wzory **interpretowalne** — zgodne z intuicją inżynierską.

### 4. Metryki dopasowania

Dla każdego dopasowanego wzoru raportowane są standardowe metryki regresji, tak żeby użytkownik wiedział, czy znaleziona formuła naprawdę odpowiada krzywej, czy to tylko przybliżenie.

### 5. Eksport do Overleaf (pgfplots)

Wynik regresji jest zapisywany jako **gotowy, kompilowalny dokument LaTeX** z:

- preambułą `pgfplots`,
- osiami skonfigurowanymi na podstawie zakresu wejściowego,
- wykreślonym wzorem (`\addplot [domain=…, samples=…]`),
- legendą z wyświetlonym wzorem w notacji LaTeX,
- miejscem na oryginalne punkty danych.

Użytkownik otwiera plik w Overleaf i ma gotową figurę do wklejenia do pracy.

### 6. Weryfikacja względem danych wzorcowych

W repozytorium leżą pary „wykres + CSV z prawdziwymi danymi” dla kilkunastu przykładów testowych. Dzięki temu można zmierzyć jakość całego pipeline’u (detekcja osi → ekstrakcja punktów → regresja) na realnych wykresach, a nie tylko na syntetycznych.

### 7. Integracja z RAG

Każdy odczytany wykres zasila graf wiedzy:

- wzór w LaTeX → węzeł `:Document` przeszukiwalny fulltextem,
- obraz wykresu → węzeł `:Visual` z embeddingiem CLIP,
- relacja pozwala później znaleźć podobne charakterystyki semantycznie, nie po słowach.

## Technologie

| Rola | Narzędzie |
|---|---|
| Preprocessing i detekcja osi | OpenCV, własne heurystyki |
| OCR etykiet | Tesseract + EAST (drobny tekst) |
| Śledzenie krzywej | OpenCV (kontury, filtrowanie siatki) |
| Regresja symboliczna | **PySR** (ewolucyjne wyszukiwanie wyrażeń) |
| Wyjście | **LaTeX + pgfplots** gotowe do Overleaf |

## Co to daje w praktyce

- **Odczytany wykres z książki** staje się danymi liczbowymi, które można dalej analizować.
- **Symboliczny wzór** zamiast współczynników — od razu wiadomo, jaka funkcja opisuje krzywą.
- **Gotowa figura do pracy dyplomowej** — bez ręcznego przepisywania do `pgfplots`.
- **Obsługa osi logarytmicznych** — kluczowa dla charakterystyk Bode’go i wszystkiego, co „z dekad”.
