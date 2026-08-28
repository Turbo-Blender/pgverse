# PGVerse

PGVerse to prototyp inteligentnego korepetytora dla studentów kierunku
Automatyka, Cybernetyka i Robotyka. Projekt łączy lokalny model językowy,
mechanizm RAG oraz narzędzia do analizy materiałów technicznych w jednej
aplikacji desktopowej napisanej w Pythonie.


## Możliwości

- czat z polskim modelem
  [Bielik-1.5B-v3.0-Instruct](https://huggingface.co/speakleash/Bielik-1.5B-v3.0-Instruct);
- generowanie odpowiedzi na podstawie materiałów zapisanych w grafowej bazie
  wiedzy (RAG);
- semantyczne wyszukiwanie obrazów z użyciem embeddingów Cohere i Neo4j;
- import oraz OCR dokumentów PDF i obrazów;
- wykrywanie osi wykresów, odczyt punktów i dopasowywanie wzorów metodą
  regresji symbolicznej;
- wykrywanie bloków, połączeń i tekstu na schematach technicznych;
- ocena odpowiedzi systemu RAG za pomocą BERTScore;
- graficzny interfejs Tkinter spinający najważniejsze moduły.

## Architektura

```text
pgverse/
├── main_window.py          # główne menu aplikacji
├── bielik_app.py           # samodzielny czat z modelem Bielik
├── integrated_rag_app.py   # czat RAG i wyszukiwanie obrazów
├── DataBaseApp.py          # zasilanie bazy wiedzy
├── rag_utils.py            # funkcje pomocnicze warstwy RAG
├── charts/                 # analiza wykresów
├── schematics/             # analiza schematów technicznych
├── ocr/                    # potoki OCR
├── rag_codes/              # przetwarzanie i wyszukiwanie wiedzy
├── rag_metrics/            # metryki jakości odpowiedzi
└── docs/                   # dokumentacja MkDocs
```

Główny przepływ aplikacji wygląda następująco:

1. materiały użytkownika są przetwarzane przez OCR;
2. tekst i obrazy trafiają do bazy Neo4j;
3. Cohere tworzy embeddingi wykorzystywane podczas wyszukiwania;
4. moduł RAG pobiera pasujące fragmenty wiedzy;
5. Bielik przygotowuje odpowiedź i wyświetla źródła lub powiązane obrazy.

## Technologie

- Python 3.10–3.11 i Tkinter;
- PyTorch, Transformers i bitsandbytes;
- Neo4j oraz Cohere API;
- OpenCV, EasyOCR, PaddleOCR, Tesseract i Detectron2;
- Ultralytics/YOLO do detekcji elementów schematów;
- PySR do regresji symbolicznej;
- BERTScore do oceny odpowiedzi;
- MkDocs Material do generowania dokumentacji.

## Wymagania

Do próby uruchomienia pełnej aplikacji potrzebne są:

- Python 3.10 lub 3.11;
- Windows PowerShell albo zgodna powłoka na Linux/macOS;
- karta NVIDIA z obsługą CUDA (model jest ładowany w kwantyzacji 8-bitowej);
- działająca instancja Neo4j;
- klucz API Cohere;
- dostęp do modelu Bielik na Hugging Face;
- dużo wolnego miejsca na modele i zależności ML.

Niektóre narzędzia OCR mogą dodatkowo wymagać zainstalowanych programów
Tesseract, Poppler lub sterowników CUDA.

## Instalacja

### 1. Pobranie projektu i utworzenie środowiska

```powershell
git clone <adres-repozytorium>
cd pgverse
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
```

### 2. Instalacja PyTorch

Przykładowa konfiguracja używana podczas prac nad projektem:

```powershell
pip install torch==2.6.0 torchvision==0.21.0 torchaudio==2.6.0 --index-url https://download.pytorch.org/whl/cu121
```

Wersję PyTorch należy dopasować do sterownika i wersji CUDA zainstalowanej na
komputerze.

### 3. Instalacja pozostałych zależności

```powershell
pip install -r requirements.txt
pip install transformers python-dotenv pandas matplotlib mkdocs-material mkdocstrings
```

`requirements.txt` obejmuje kilka niezależnych potoków eksperymentalnych.
Instalacja całego pliku może zakończyć się konfliktem pakietów. W takim
przypadku należy instalować zależności tylko dla wybranego modułu. Szczególnie
problematyczne mogą być Detectron2 oraz jednoczesna obecność wariantów CPU i
GPU PaddlePaddle.

## Konfiguracja

W katalogu głównym utwórz plik `.env`:

```dotenv
COHERE_API_KEY=uzupelnij
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=uzupelnij
```

Nie dodawaj pliku `.env`, tokenów ani haseł do repozytorium. Część starszego
kodu korzysta również z `enviromental_variables.py`; przed użyciem należy
usunąć z niego dane dostępowe i ujednolicić nazwy zmiennych środowiskowych.

Przed pierwszym uruchomieniem zaakceptuj warunki modelu Bielik na Hugging Face
i zaloguj się lokalnie, jeżeli pobranie modelu tego wymaga:

```powershell
huggingface-cli login
```

## Uruchomienie

Główne menu:

```powershell
python main_window.py
```

Poszczególne komponenty można także uruchamiać osobno:

```powershell
python bielik_app.py
python integrated_rag_app.py
python DataBaseApp.py
python rag_metrics/bertscore_graph.py
```

Przykład modułu generującego dane i wykresy:

```powershell
python charts/data_analyzer/example_charts.py
```

Pipeline OCR udostępnia interfejs wiersza poleceń. Przykładowe wywołanie:

```powershell
python ocr/scalanie_ocr/mozg_ocr_updated.py `
  --input_pdf "materialy.pdf" `
  --subject "Automatyka" `
  --output_dir "wyniki"
```

Przy pierwszym starcie biblioteki mogą pobrać kilka dużych modeli. Operacja
może potrwać kilkadziesiąt minut.

## Dokumentacja

Dokumentację developerską można uruchomić z katalogu głównego:

```powershell
mkdocs serve
```

Po starcie będzie dostępna domyślnie pod adresem
`http://127.0.0.1:8000`. Statyczną wersję można zbudować poleceniem:

```powershell
mkdocs build
```

## Dane i modele

- [główny zbiór danych](https://drive.google.com/drive/folders/1uSVTQJ8DPujRlqcafulcLjPyRdlL-6nh?usp=sharing);
- [zbiór schematów](https://drive.google.com/file/d/16Vz_Me9QU74nwd_DHTBohh9kCzJHsRLg/view?usp=sharing);
- przykładowe wykresy: `charts/charts_examples/`;
- przykładowe dane CSV: `charts/dane/`;
- materiały używane przez RAG: `rag_codes/subjects/`.

Pobrane modele i dane należy umieścić w lokalizacjach oczekiwanych przez
konkretny moduł. Część ścieżek jest obecnie wpisana bezpośrednio w kodzie.

## Stan projektu i znane ograniczenia

- nie ma kompletnego zestawu testów automatycznych ani konfiguracji CI;
- lista zależności nie odtwarza jednego, sprawdzonego środowiska;
- koła Detectron2 wskazane w starszej dokumentacji nie są zgodne z opisaną
  wersją PyTorch/CUDA;
- część ścieżek w `main_window.py` nie odpowiada aktualnej strukturze repo;
- moduł metryk OCR nie został zaimplementowany;
- niektóre etapy pipeline'u OCR są wyłączone lub wymagają zasobów spoza repo;
- uruchomienie pełnego RAG wymaga skonfigurowanej bazy Neo4j i jej indeksów;
- skrypty oznaczone jako `test_*` są głównie demonstracjami, a nie testami
  uruchamianymi przez pytest.

Najłatwiej rozwijać i sprawdzać każdy moduł oddzielnie, zamiast od razu
uruchamiać pełne GUI.

## Współpraca

Przed rozpoczęciem pracy upewnij się, że zmiany powstają na właściwym branchu.
Wiadomość commita powinna być krótka i zawierać numer zadania, na przykład:

```text
(#15) Dodano wyświetlanie grafu wiedzy
```

- [tablica projektu](https://github.com/users/jadzon/projects/3);
- [założenia projektowe](https://docs.google.com/document/d/1i3drjF0mV2DfgWjKsoRxTGTKgzr8LRND3sqlLlPEfc4/edit?usp=sharing).
