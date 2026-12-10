# Moduł OCR — rozkładanie skryptów naukowych na części

OCR w PGVerse nie jest „jednym wywołaniem Tesseractu na PDF”. To **wieloetapowy pipeline** zaprojektowany specjalnie pod polskie skrypty i książki akademickie, w których na jednej stronie współistnieją akapity tekstu, równania matematyczne, tabele, wykresy i rysunki — każdy wymagający innego traktowania.

## Idea

Gotowe silniki OCR zakładają jednorodną treść. Puszczone na stronę z całką albo wzorem stanu produkują szum — bo próbują opisywać wzór literami. PGVerse odwraca kolejność: **najpierw segmentacja strony na obszary semantyczne**, a dopiero potem dedykowany OCR dla każdego typu obszaru. Efekt końcowy to spójna struktura katalogów, w której wzory są wzorami (w LaTeX), tabele i figury pozostają obrazami (ale z embeddingiem CLIP, więc są wyszukiwalne), a tekst trafia w czystej formie do grafu wiedzy.

## Funkcjonalności

### 1. Segmentacja strony na obiekty

Każda strona PDF jest renderowana do obrazu i klasyfikowana na cztery typy obszarów:

- **tekst** — klasyczne akapity, nagłówki, opisy rysunków,
- **wzory** — bloki matematyczne (`\int`, `\sum`, ułamki, operatory),
- **tabele** — struktury z liniami i komórkami,
- **figury** — rysunki, schematy, wykresy, zdjęcia.

Segmentacja łączy heurystyki OpenCV (kontury, analiza projekcji, detekcja linii) z osobnym modelem rozpoznawania pisma odręcznego (dla notatek i materiałów ręcznie pisanych).

### 2. Wielosilnikowy OCR

Każdy typ obszaru dostaje dedykowany silnik — nie jeden uniwersalny, tylko najlepszy dla danego zadania:

- **Tesseract** z polską paczką językową (`pol.traineddata`) — podstawowy OCR tekstu.
- **EasyOCR** — równoległy odczyt tego samego obszaru dla porównania (redukcja błędów rzadkich wyrazów technicznych).
- **PaddleOCR** — mocniejszy przy niskiej jakości skanu i obróconych fragmentach.
- **EAST** (text detection) — lokalizacja drobnego tekstu przy osiach i etykietach, przed OCR drobnoczcionkowym.
- **Dedykowany OCR LaTeX** — dla obszarów rozpoznanych jako wzór; wyjście to gotowy string LaTeX.

Wyniki różnych silników są porównywane i scalane (strategia głosowania/konsensusu), co daje wyższą precyzję niż każdy z nich osobno.

### 3. Rozpoznawanie wzorów do LaTeX

Każdy wykryty wzór dostaje **swój własny OCR** zamieniający go na kod LaTeX. Wynik to słownik `nazwa_pliku → LaTeX`, zapisywany jako JSON i później wykorzystywany przez moduł RAG (embedding wzorów łączy LaTeX parsowany przez SymPy z wektorem CLIP).

### 4. Zachowanie tabel i figur jako obrazów

Tabele i figury **celowo nie są rekonstruowane do formatów strukturalnych** (CSV, Markdown). Zostają wyciętymi PNG, bo:

- rekonstrukcja tabel naukowych jest zawodna (łączone komórki, wielopoziomowe nagłówki),
- figury (schematy, zdjęcia aparatury) nie mają reprezentacji tekstowej, która miałaby sens,
- w grafie wiedzy i tak są wyszukiwalne — jako węzły `:Visual` z embeddingiem CLIP, porównywane cosine similarity.

Dzięki temu użytkownik zadający pytanie dostaje **oryginalny obraz** z książki, a nie zdeformowaną interpretację.

### 5. Klasyfikacja do przedmiotu

Każde uruchomienie OCR jest przypinane do **przedmiotu** (np. *mikrokontrolery*, *sterowanie analogowe*). Wyniki są organizowane w drzewo katalogów `<przedmiot>/<książka>/detekcje/{wzory,tabele,figury,tekst}/`, co ułatwia zarówno przegląd przez użytkownika, jak i selektywny import do grafu — można zdecydować, że z danej książki dodajemy tylko wzory, albo tylko tekst.

### 6. Batch processing z czystym startem

Orkiestrator OCR (`mozg_ocr_updated.py`) uruchamia kolejne etapy jako osobne procesy, co izoluje awarie (błąd w jednym module nie przerywa całości), a na końcu porządkuje artefakty do docelowego katalogu i kasuje pliki tymczasowe. Pipeline jest uruchamiany z CLI z argumentami `--input_pdf`, `--subject`, `--output_dir` albo wprost z poziomu GUI przez `QThread`.

### 7. Selektywny import do grafu wiedzy

Po zakończeniu OCR aplikacja pokazuje galerię: **wzory**, **tabele**, **zdjęcia**. Użytkownik zaznacza, co faktycznie ma trafić do bazy — można więc zbudować „czysty” graf bez przypadkowego szumu z nagłówków stron, logo uczelni czy pustych tabel.

## Technologie

| Rola | Narzędzie |
|---|---|
| Renderowanie PDF | `pdf2image` + Poppler |
| Operacje obrazowe | OpenCV, `scikit-image`, NumPy |
| OCR tekstu | Tesseract (`pol.traineddata`), EasyOCR, PaddleOCR |
| Detekcja tekstu | EAST (`frozen_east_text_detection.pb`) |
| OCR wzorów | dedykowane modele LaTeX |
| Analiza układu | `layoutparser`, własne detektory |
| Format wyjściowy | PNG (figury/tabele), TXT (tekst), JSON (mapa LaTeX) |

## Co to daje w praktyce

- **Materiał naukowy zamieniany na wyszukiwalną wiedzę** — wzór można znaleźć po treści równania, obraz schematu po podobieństwie wizualnym, akapit tekstu po słowach kluczowych.
- **Odporność na jakość skanu** — kilka silników OCR głosujących na finalny tekst.
- **Zachowanie oryginału** — tabele i figury nie są „interpretowane”, tylko udostępniane w oryginalnej formie wizualnej.
- **Pełna integracja z resztą systemu** — wyniki OCR trafiają bezpośrednio do grafu Neo4j, bez ręcznej konwersji.
