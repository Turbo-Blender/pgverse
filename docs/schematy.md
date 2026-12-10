# Moduł Schematy — od zdjęcia obwodu do kodu CircuiTikZ

Najbardziej ambitny komponent systemu: **analizator schematów elektrycznych i diagramów blokowych**, który przyjmuje zdjęcie (nawet odręczne, nawet z kartki papieru) i zwraca **kod źródłowy LaTeX** gotowy do wstawienia w pracę dyplomową, sprawozdanie lub artykuł.

## Idea

Student analizujący obwód z książki albo odręczną notatkę z wykładu musi go najpierw przerysować w LaTeX-u (CircuiTikZ / TikZ), żeby dalej z nim pracować. To zajmuje kwadranse i jest podatne na błędy. PGVerse automatyzuje całą tę pracę: zdjęcie wchodzi, kod wychodzi, a dodatkowo wszystkie półprodukty (bloki, połączenia, etykiety) trafiają do grafu wiedzy, więc tym samym schematem można później szukać podobnych rozwiązań.

## Funkcjonalności

### 1. Dwie ścieżki analizy — obwód vs diagram blokowy

Moduł rozpoznaje, czy patrzy na **układ elektroniczny** (rezystory, kondensatory, tranzystory, źródła), czy na **diagram blokowy** (kaskada bloków z automatyki/teorii sterowania), i wybiera inny generator kodu:

- **obwód** → **CircuiTikZ** (`\draw (0,0) to[R=$R_1$] (2,0) …`) ze standardowymi symbolami elementów,
- **diagram blokowy** → **TikZ** z blokami i strzałkami sygnałów.

Decyzja jest podejmowana automatycznie po detekcji bloków.

### 2. Detekcja elementów (YOLO, własne wagi)

Serce modułu to detektor obiektów wytrenowany na **odręcznych i drukowanych symbolach elektronicznych**: rezystory, kondensatory, cewki, diody, tranzystory, źródła napięcia/prądu, bramki logiczne, węzły. Model YOLO (Ultralytics) używa autorskich wag (`handwritten.pt`), co pozwala obsłużyć zarówno wyraźny podręcznik, jak i zdjęcie kartki z wykładu.

### 3. Detekcja połączeń (netlista)

Osobny detektor znajduje **nety** łączące elementy:

- skeletonizacja linii schematu,
- śledzenie ścieżek między terminalami bloków,
- wykrywanie **kropek połączeniowych** (rozróżnienie „linie się krzyżują” vs „linie są połączone”),
- rozpoznawanie rozgałęzień i węzłów wspólnych.

Wynikiem jest graf połączeń — podstawa do zrekonstruowania topologii obwodu.

### 4. OCR etykiet komponentów

Każdy wykryty element dostaje **tekstowy opis**: nazwę (`R1`, `C2`, `T_1`), wartość (`10 kΩ`, `100 μF`), sygnał (`Uwe`, `Uwy`). OCR działa na przyciętych regionach wokół bloków, z dedykowaną paczką polską i heurystykami filtrującymi artefakty tła. Zaetykietowane komponenty trafiają do kodu LaTeX z zachowaniem oznaczeń z oryginału.

### 5. Preprocessing pod odręczne schematy

Zanim detektor zobaczy obraz, przechodzi on przez pipeline przygotowawczy:

- usuwanie tła (ręka, cień kartki, linie zeszytu w kratkę),
- binaryzacja adaptacyjna,
- prostowanie (deskew) na podstawie linii głównych,
- redukcja szumu z aparatu telefonu.

Dzięki temu ta sama ścieżka działa na skanie z książki i na zdjęciu z telefonu.

### 6. Rekonstrukcja topologii i generacja kodu

Po połączeniu wyników (bloki + nety + etykiety) moduł buduje **graf obwodu** (BFS/DFS po węzłach) i zamienia go na kod LaTeX. Układa współrzędne tak, żeby diagram był czytelny (uwzględniając wysokość obrazu wejściowego i proporcje). Finalny `.tex` jest zapisywany na dysku **i od razu trafia do grafu wiedzy** jako cytowalne źródło.

### 7. Wizualizacje diagnostyczne

W każdym kroku pipeline zapisuje obrazek z zaznaczonymi wynikami: wykryte bloki, wykryte połączenia, przypisany tekst. Pozwala to zweryfikować wynik „na oko” i szybko znaleźć miejsce, w którym detektor popełnił błąd — przydatne zarówno dla użytkownika, jak i przy dalszym rozwoju modelu.

### 8. Integracja z RAG

Każda analiza produkuje:

- plik `.tex` z kodem CircuiTikZ/TikZ → węzeł `:Document` w grafie,
- miniaturę schematu i wycięte bloki → węzły `:Visual` z embeddingiem CLIP.

Można więc zadać pytanie „pokaż schematy z inwerterem CMOS” i dostać podobne obwody z wcześniej przeanalizowanych zdjęć, razem z gotowym kodem LaTeX.

## Technologie

| Rola | Narzędzie |
|---|---|
| Detekcja symboli | **Ultralytics YOLO** + autorski zestaw wag dla pisma odręcznego |
| Detekcja nettów | OpenCV (skeletonizacja, śledzenie linii), własne algorytmy węzłów |
| OCR etykiet | Tesseract + `pol.traineddata`, dedykowany pipeline cięcia regionów |
| Preprocessing | OpenCV (binaryzacja adaptacyjna, deskew, filtry) |
| Generacja kodu | **CircuiTikZ** (obwody), **TikZ** (diagramy blokowe) |
| Format wyjściowy | `.tex` (LaTeX), PNG diagnostyczne |

## Co to daje w praktyce

- **Zdjęcie → kompilowalny LaTeX** w sekundy, bez ręcznego przerysowywania.
- **Działa na odręcznych schematach** — osobny trening pod pismo odręczne.
- **Dwa tryby** — obwody elektroniczne i diagramy blokowe automatyki.
- **Weryfikowalność** — na każdym etapie powstaje wizualizacja, więc widać, co detektor „zobaczył”.
- **Wyszukiwanie wizualne** — każdy przeanalizowany schemat zasila graf wiedzy, więc podobne obwody można znaleźć semantycznie przez CLIP.
