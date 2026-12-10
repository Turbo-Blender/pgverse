<div align="center">

# PGVerse

**Lokalna baza wiedzy z dowolnego PDF-a.**
Wgrywasz dokument, aplikacja rozkłada go na tekst, wzory, tabele i rysunki, a potem pozwala pytać o własny materiał. Do tego analizator schematów elektrycznych i odczyt wykresów do wzorów symbolicznych. Wszystko działa na jednym komputerze, bez chmury, bez kont i bez kluczy API.

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![PySide6](https://img.shields.io/badge/UI-PySide6%2FQt6-41CD52?logo=qt&logoColor=white)](https://doc.qt.io/qtforpython-6/)
[![Neo4j](https://img.shields.io/badge/Graph-Neo4j%205.26-008CC1?logo=neo4j&logoColor=white)](https://neo4j.com/)
[![CLIP](https://img.shields.io/badge/Embeddings-CLIP%20ViT--L%2F14-ff6f00?logo=openai&logoColor=white)](https://huggingface.co/openai/clip-vit-large-patch14)
[![PyTorch](https://img.shields.io/badge/PyTorch-ee4c2c?logo=pytorch&logoColor=white)](https://pytorch.org/)
[![YOLO](https://img.shields.io/badge/Detection-YOLO%2FUltralytics-00ffff)](https://github.com/ultralytics/ultralytics)
[![OCR](https://img.shields.io/badge/OCR-Tesseract%20%2B%20EasyOCR%20%2B%20Paddle-6aa84f)](https://github.com/tesseract-ocr/tesseract)
[![Docker](https://img.shields.io/badge/Docker-ready-2496ED?logo=docker&logoColor=white)](https://www.docker.com/)
[![License](https://img.shields.io/badge/License-MIT-blue.svg)](#licencja)

</div>

---

## Spis treści

- [O projekcie](#o-projekcie)
- [Co ten projekt pokazuje w CV](#co-ten-projekt-pokazuje-w-cv)
- [Główne funkcjonalności](#główne-funkcjonalności)
- [Dokumentacja modułów](#dokumentacja-modułów)
- [Wyniki analizy schematów](#wyniki-analizy-schematów)
- [Architektura systemu](#architektura-systemu)
- [Stos technologiczny](#stos-technologiczny)
- [Decyzje projektowe — chmura → lokalnie](#decyzje-projektowe--chmura--lokalnie)
- [Szybki start](#szybki-start)
- [Docker](#docker)
- [Konfiguracja](#konfiguracja)
- [Struktura repozytorium](#struktura-repozytorium)
- [Licencja](#licencja)

---

## O projekcie

PGVerse to **uniwersalna, lokalna baza wiedzy**. Nie jest przywiązana do jednego przedmiotu ani kierunku: każdy, kto wgra PDF (skrypt, notatkę, artykuł, instrukcję), dostaje przeszukiwalny graf tego dokumentu. Na tym fundamencie stoi pełny system RAG i computer vision, który:

- indeksuje wgrane materiały w **lokalnym grafie wiedzy Neo4j**,
- rozkłada PDF na wyszukiwalne wzory, tabele, figury i tekst,
- zamienia zdjęcia schematów elektrycznych na gotowy kod **CircuiTikZ / TikZ**,
- odczytuje wykresy i dopasowuje do nich **symboliczne wzory matematyczne**.

Całość działa offline: embeddingi liczy lokalny CLIP ViT-L/14, cała pamięć aplikacji żyje w jednym kontenerze Neo4j obok okna, odpowiedzi składają się z **weryfikowalnych cytatów** z materiałów użytkownika, a nie z wygenerowanego tekstu LLM.

## Co ten projekt pokazuje w CV

- **Projektowanie i wdrożenie systemu RAG od zera** — graf wiedzy w Neo4j, fulltext Lucene, wektorowy indeks z cosine similarity i lokalny cross-encoder do rerankingu.
- **Computer vision na realnym problemie** — segmentacja stron PDF, detekcja obiektów (YOLO), detekcja połączeń, OCR wielosilnikowy, rozpoznawanie pisma odręcznego.
- **Łączenie ML klasycznego i uczenia głębokiego** — od algorytmów OpenCV (kontury, skeletonizacja, Hough) po modele transformerowe (CLIP, Tesseract LSTM) i grafowe sieci neuronowe (message passing na drzewach wzorów).
- **Myślenie produktowe** — świadoma wymiana usług chmurowych na lokalne odpowiedniki, decyzja o cytatach zamiast generowanych odpowiedzi, czysta separacja warstw aplikacji.
- **Praktyczne wdrożenie** — konteneryzacja Docker Compose z healthcheckami, osobny obraz GPU dla ciężkiego OCR, konfiguracja przez `.env`, działa jednym poleceniem.
- **Praca na polskich danych naukowych** — paczki językowe, obsługa diakrytyków, dedykowane heurystyki pod układ typowych skryptów akademickich.

## Główne funkcjonalności

| Funkcjonalność | Opis |
|---|---|
| **Lokalny czat z własną biblioteką** | Pytanie idzie do fulltext w Neo4j, a lokalny cross-encoder układa trafienia od najbardziej trafnych. Odpowiedź to cytaty ze źródłem. |
| **Wyszukiwanie semantyczne obrazów** | Każdy obraz (figura, schemat, wykres, wzór) ma embedding CLIP; podobne obrazy znajduje wbudowany indeks wektorowy Neo4j z metryką cosine similarity. |
| **Embeddingi wzorów matematycznych** | Autorski embedding łączący strukturę wzoru (parsowanie LaTeX → graf AST → message passing w PyTorch) z wektorem tekstowym CLIP. Pozwala odróżnić `a/(b+c)` od `a/b + c`. |
| **OCR skryptów naukowych** | Pipeline segmentuje stronę PDF na wzory / tabele / figury / tekst i puszcza każdy obszar przez dedykowany silnik (Tesseract z paczką polską + EasyOCR + PaddleOCR + EAST). Wzory są rozpoznawane do LaTeX. |
| **Analiza schematów → CircuiTikZ / TikZ** | Zdjęcie obwodu (również odręcznego) → detekcja komponentów (YOLO) → detekcja nettów → OCR etykiet → gotowy kod LaTeX do wklejenia w pracę dyplomową. |
| **Odczyt wykresu → wzór symboliczny** | Detekcja osi (lin/log), ekstrakcja punktów krzywej, regresja symboliczna (PySR), eksport jako `pgfplots` do Overleaf. |
| **Selektywny import do bazy wiedzy** | Po OCR użytkownik widzi galerię wzorów, tabel i figur i decyduje, co trafi do grafu — brak zanieczyszczania bazy. |
| **Praca w tle** | Długie operacje (OCR całej książki, analiza schematu) idą w osobne wątki Qt; UI się nie blokuje, pasek postępu działa w czasie rzeczywistym. |
| **Zero zależności chmurowych** | Brak kont, brak kluczy API, brak internetu. Model CLIP, OCR, YOLO i baza żyją na dysku użytkownika. |
| **Konteneryzacja** | Jedno polecenie `docker compose up` stawia graf Neo4j, okno aplikacji i opcjonalny obraz GPU dla OCR. |

## Wyniki analizy schematów

Zdjęcie obwodu przechodzi przez detekcję bloków, odczyt etykiet i rekonstrukcję połączeń. Kolorowe ramki i linie to wynik modelu, nie ręczna adnotacja.

| Detekcja elementów | Odczyt etykiet (ramka i pewność) |
|---|---|
| ![Wykryte bloki schematu](docs/images/bloki.png) | ![Wykryty tekst na schemacie](docs/images/etykiety.png) |

| Szkielet linii | Zrekonstruowane połączenia |
|---|---|
| ![Szkielet połączeń](docs/images/szkielet.png) | ![Połączenia i bloki](docs/images/polaczenia.png) |

Na ostatnim obrazie widać cały efekt: każdy element ma ramkę i etykietę (R1, Q1, C1, VAC), a kolory rozróżniają osobne sieci połączeń.

## Dokumentacja modułów

Każdy z głównych modułów ma osobny dokument opisujący **funkcjonalności i technologie**, bez wchodzenia w szczegóły implementacyjne:

- **[docs/rag.md](docs/rag.md)** — graf wiedzy w Neo4j, dwupoziomowe wyszukiwanie (fulltext + wektorowe), embeddingi obrazów i wzorów.
- **[docs/ocr.md](docs/ocr.md)** — wieloetapowy pipeline OCR dla PDF-ów naukowych, segmentacja strony, rozpoznawanie LaTeX, obsługa pisma odręcznego.
- **[docs/schematy.md](docs/schematy.md)** — analizator schematów elektrycznych i diagramów blokowych generujący kod CircuiTikZ / TikZ.
- **[docs/wykresy.md](docs/wykresy.md)** — odczyt wykresów do wzorów symbolicznych z eksportem do Overleaf.

## Architektura systemu

```mermaid
flowchart LR
    U([Użytkownik]) --> UI[Aplikacja desktopowa<br/>PySide6]

    UI -->|pytanie tekstowe| RAG[Moduł RAG]
    UI -->|import PDF| OCR[Moduł OCR]
    UI -->|zdjęcie schematu| SCH[Moduł Schematy]
    UI -->|zdjęcie wykresu| CH[Moduł Wykresy]

    OCR -->|tekst, wzory, obrazy| RAG
    SCH -->|kod LaTeX + miniatury| RAG
    CH -->|wzór symboliczny| RAG

    RAG -->|fulltext + cosine| DB[(Neo4j<br/>graf wiedzy)]
    DB --> UI
```

**Zasada separacji warstw:** warstwa prezentacji (okno PySide6) nie zna modeli ML. Komunikuje się wyłącznie z modułem RAG, który dalej orkiestruje dostęp do grafu i do pipeline’ów OCR / schematów / wykresów. Dzięki temu okno startuje natychmiast, a ciężkie biblioteki (`torch`, `transformers`, `paddle`) są ładowane dopiero, kiedy użytkownik realnie z nich korzysta.

## Stos technologiczny

| Warstwa | Technologia |
|---|---|
| Interfejs | **PySide6 / Qt 6** — natywne okno desktopowe z zadaniami w tle (`QThread`) |
| Baza wiedzy | **Neo4j 5.26 Community** — graf `:Document` / `:Visual` / `:Folder`, fulltext Lucene, indeks wektorowy z cosine similarity |
| Embeddingi | **CLIP ViT-L/14** (768 wymiarów) dla obrazu i tekstu, autorski embedding wzorów (SymPy + GNN w PyTorch) |
| Reranking | **cross-encoder mMiniLM** (mMARCO, wielojęzyczny) — lokalnie, na CPU albo GPU |
| OCR | **Tesseract** (`pol.traineddata`) + **EasyOCR** + **PaddleOCR** + **EAST** text detector + dedykowany OCR LaTeX |
| Detekcja obiektów | **Ultralytics YOLO** z autorskimi wagami pod pismo odręczne |
| Computer vision | OpenCV, scikit-image (binaryzacja, deskew, skeletonizacja, kontury) |
| Regresja symboliczna | **PySR** (ewolucyjne wyszukiwanie wyrażeń matematycznych) |
| Konteneryzacja | **Docker Compose** — serwis bazy, serwis aplikacji, opcjonalny serwis GPU dla OCR, healthchecki, trwałe wolumeny |
| Konfiguracja | `.env` + `python-dotenv` |

## Decyzje projektowe — chmura → lokalnie

| Element | Rozwiązanie chmurowe | Wybór w PGVerse |
|---|---|---|
| Baza wiedzy | Pinecone / Weaviate / Qdrant jako usługa | **Neo4j lokalnie w kontenerze** — fulltext i wektorowy indeks w jednym silniku |
| Embeddingi | zewnętrzne API embeddingów | **CLIP ViT-L/14 lokalnie** — ten sam wymiar dla obrazu i tekstu |
| Reranking | zewnętrzny reranker w chmurze | **lokalny cross-encoder** (mMARCO mMiniLM) na trafieniach z fulltext |
| Model językowy | zdalny model językowy | **odpowiedź z cytatów** — brak generatora, brak halucynacji |
| Materiały | Google Drive / Dropbox | **Dowolny katalog lokalny** + gotowy korpus w repo |
| Konfiguracja sekretów | Klucze API w `.env` | **Brak kluczy** — plik `.env` opisuje tylko lokalny deployment |

Efekt: aplikacja uruchamia się bez kont, bez kluczy i bez internetu — i to jest cała pointa projektu.

## Szybki start

> Wymagania: Python 3.10+, Docker Desktop (dla lokalnego Neo4j). GPU jest opcjonalne — wszystko zadziała też na CPU.

```powershell
# 1. Sklonuj repozytorium
git clone <adres-repozytorium>
cd pgverse

# 2. Uruchom lokalny graf wiedzy
docker compose -f docker/docker-compose.yml up -d neo4j

# 3. Przygotuj środowisko Pythona
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

# 4. Skopiuj konfigurację
Copy-Item .env.example .env

# 5. Uruchom aplikację
python -m app.main
```

Po starcie: **Baza wiedzy → Indeksuj korpus → Rozmowa.**
Dla OCR i schematów: **PDF i schematy → Wgraj z komputera → Uruchom OCR** albo **Analizuj obwód**.

Neo4j Browser dostępny pod `http://localhost:7474` (login `neo4j`, hasło `pgverse-local`).

## Docker

Pełny stos jednym poleceniem:

```powershell
docker compose -f docker/docker-compose.yml build
docker compose -f docker/docker-compose.yml up
```

Co się uruchamia:

- **`neo4j`** — graf wiedzy, obraz `neo4j:5.26-community`, trwały wolumen `neo4j-data`, porty `7474` (Browser) i `7687` (Bolt), healthcheck.
- **`pgverse`** — okno aplikacji, czeka aż baza przejdzie healthcheck, łączy się przez `bolt://neo4j:7687`.
- **`ocr`** (profil `ocr`) — osobny obraz GPU z całym stosem OCR i CV, uruchamiany na żądanie.

Pliki robocze aplikacji (bufor PDF, wyniki OCR, wyniki analizy schematów) żyją w wolumenie `pgverse-data`. Graf wiedzy w `neo4j-data`.

## Konfiguracja

Cała konfiguracja przez plik `.env` (szablon: `.env.example`). Najważniejsze zmienne:

| Zmienna | Rola |
|---|---|
| `NEO4J_URI` | Bolt do grafu wiedzy (`bolt://localhost:7687` lokalnie, `bolt://neo4j:7687` w Dockerze) |
| `NEO4J_USER` / `NEO4J_PASSWORD` | konto lokalnej bazy |
| `PGVERSE_DATA` | katalog plików roboczych (PDF, wyniki OCR) |
| `CLIP_MODEL_NAME` | model CLIP do embeddingów (domyślnie ViT-L/14) |
| `RERANK_MODEL_NAME` | lokalny cross-encoder do rerankingu tekstu |
| `MODEL_NAME` / `MAX_TOKENS` | opcjonalny lokalny LLM (wariant rozszerzony) |
| `SCHEMATICS_MODEL_PATH` | wagi detektora dla schematów |
| `SCHEMATICS_RESULTS_DIR` / `CHARTS_RESULTS_DIR` | katalogi wyników analizy |
| `EAST_MODEL_PATH` | wagi detektora tekstu EAST dla drobnych etykiet |

## Struktura repozytorium

```text
pgverse/
├── app/                           okno PySide6
│   ├── main.py                    MainWindow, 4 zakładki, QThread jobs
│   ├── store.py                   klient Neo4j: :Document, :Visual, cosine index
│   ├── __init__.py                __version__
│   └── __main__.py                python -m app
├── rag/
│   ├── embeddings.py              CLIPEmbedder (singleton ViT-L/14)
│   ├── formulas.py                embed_formula (SymPy graf + CLIP fuzja)
│   └── rerank.py                  lokalny cross-encoder (mMARCO)
├── corpus/                        lokalne PDF-y użytkownika (poza gitem)
├── data/                          bufor PDF + wyniki OCR/schematów (graf jest w Neo4j)
├── research/
│   ├── ocr/
│   │   ├── baza/                  surowe PDF-y testowe
│   │   └── scalanie_ocr/          pipeline OCR (detekcja + Tesseract + LaTeX)
│   ├── schematics/
│   │   ├── block_detector/        YOLO (handwritten.pt)
│   │   ├── net_detector/          detekcja połączeń
│   │   ├── text_extraction/       OCR etykiet (Tesseract + pol.traineddata)
│   │   ├── preprocessing/         przetworzone zbiory testowe
│   │   └── schematics.py          SchematicAnalyzer → CircuiTikZ/TikZ
│   └── charts/
│       ├── charts_axes_detect/    detekcja osi, siatki, log vs lin
│       ├── read_chart/            ekstrakcja punktów (x, y) z piksela
│       ├── data_analyzer/         symbolic_regressor (PySR)
│       ├── charts_examples/       16+10 wykresów testowych
│       ├── dane/                  ground truth .csv
│       └── charts.py              ChartAnalyzer + eksport Overleaf
├── docs/
│   ├── rag.md                     opis modułu RAG
│   ├── ocr.md                     opis modułu OCR
│   ├── schematy.md                opis modułu Schematy
│   └── wykresy.md                 opis modułu Wykresy
├── docker/
│   ├── Dockerfile                 obraz GUI
│   ├── ocr.Dockerfile             obraz GPU OCR
│   ├── docker-compose.yml         neo4j + pgverse + ocr (profil)
│   └── .dockerignore
├── config.py                      odczyt .env
├── .env.example                   szablon konfiguracji
└── requirements.txt
```

## Licencja

Projekt udostępniony na licencji **MIT** — swobodne użycie, w tym w portfolio i do prezentacji podczas rekrutacji.
