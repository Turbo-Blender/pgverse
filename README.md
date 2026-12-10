<div align="center">

# PGVerse

**Lokalny korepetytor dla kierunku Automatyka, Cybernetyka i Robotyka.**
Jedna aplikacja desktopowa, jedna baza na dysku, zero połączeń z chmurą.

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![PySide6](https://img.shields.io/badge/UI-PySide6-41CD52?logo=qt&logoColor=white)](https://doc.qt.io/qtforpython-6/)
[![SQLite FTS5](https://img.shields.io/badge/Store-SQLite%20FTS5-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/fts5.html)
[![Docker](https://img.shields.io/badge/Docker-ready-2496ED?logo=docker&logoColor=white)](https://www.docker.com/)
[![License](https://img.shields.io/badge/License-MIT-blue.svg)](#licencja)

</div>

---

## Spis treści

- [O projekcie](#o-projekcie)
- [Architektura](#architektura)
- [Stos technologiczny](#stos-technologiczny)
- [Szybki start](#szybki-start)
- [Docker](#docker)
- [Struktura repozytorium](#struktura-repozytorium)
- [Co zostało zrobione lokalnie zamiast przez chmurę](#co-zostało-zrobione-lokalnie-zamiast-przez-chmurę)
- [Starsze moduły badawcze](#starsze-moduły-badawcze)
- [Mapa drogowa](#mapa-drogowa)
- [Licencja](#licencja)

---

## O projekcie

PGVerse powstał jako prototyp asystenta do nauki przedmiotów technicznych.
Pierwsza wersja korzystała z Cohere i Neo4j.
Teraz embeddingi liczy lokalny CLIP, a baza wiedzy to plik SQLite. Ta wersja jest celowo prostsza:
cały korpus jest po stronie użytkownika, a aplikacja działa offline.

**Dlaczego to ciekawe w portfolio:**

- pełny cykl — od surowych materiałów PDF i OCR, przez indeks, po GUI;
- świadoma wymiana usług chmurowych na lokalne odpowiedniki;
- czysta separacja: okno (`app/`) zna tylko bazę, nie zna modeli ML;
- działa „z pudełka” jako `python -m app.main` albo kontener Docker.

## Architektura

```mermaid
flowchart LR
    U([Użytkownik]) --> UI[PySide6 QMainWindow]
    UI -->|pytanie| S[app/store.py]
    UI -->|import plików| S
    S -->|FTS5 MATCH + bm25| DB[(SQLite<br/>data/knowledge.sqlite)]
    S -->|fragmenty| UI
    subgraph Korpus na dysku
      R[rag_codes/]
      C[charts/]
      H[schematics/]
      O[ocr/]
    end
    R -.importuje.-> S
    C -.importuje.-> S
```

**Przepływ:**

1. użytkownik wskazuje katalog z materiałami (lub wczytuje domyślne `rag_codes/`);
2. `store.import_tree` zapisuje treści do wirtualnej tabeli FTS5;
3. zapytanie zamienia się na frazę `OR` tokenów i trafia do `MATCH`;
4. wyniki są sortowane funkcją `bm25()` i składane w odpowiedź z cytatami.

## Stos technologiczny

| Warstwa | Technologia |
|---|---|
| Interfejs | **PySide6 / Qt 6** (`QMainWindow`, `QTabWidget`, `QThread`) |
| Baza wiedzy | **SQLite FTS5**, tokenizer `unicode61` |
| Ranking | wbudowana funkcja `bm25()` |
| Import plików | `pathlib`, `os.walk`, filtr rozszerzeń |
| Konteneryzacja | **Docker** + **docker compose**, Python 3.11 na Debian Bookworm |
| Narzędzia badawcze | PyTorch, Transformers, EasyOCR, PaddleOCR, Tesseract, Ultralytics, PySR, BERTScore |

Pakiety ML są w `requirements.txt` do uruchamiania starszych modułów
(`ocr/`, `charts/`, `schematics/`). Samo okno ich nie importuje.

## Szybki start

> Wymagania: Python 3.10 lub nowszy.

```powershell
git clone <adres-repozytorium>
cd pgverse

python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

python -m app.main
```

Po starcie: **Baza wiedzy → Indeksuj rag_codes → Rozmowa.**

### Konfiguracja przez `.env`

Wszystkie zmienne, które starsze moduły (`bielik_app.py`, `integrated_rag_app.py`,
`DataBaseApp.py`, `main_window.py`, `rag_metrics/`) pobierają z systemu,
są teraz czytane z pliku `.env`. Skopiuj szablon:

```powershell
Copy-Item .env.example .env
```

Najważniejsze zmienne: `MODEL_NAME`, `MAX_TOKENS`, `NEO4J_URI`, `NEO4J_USER`,
`NEO4J_PASSWORD`, `CLIP_MODEL_NAME`, `BERTSCORE_JSON_PATH`,
`SCHEMATICS_MODEL_PATH`, `SCHEMATICS_RESULTS_DIR`, `CHARTS_RESULTS_DIR`,
`EAST_MODEL_PATH`, `PGVERSE_DATA`. Komplet z opisem jest w `.env.example`.

### Katalog danych aplikacji

Przeniesienie bazy SQLite w inne miejsce:

```powershell
$env:PGVERSE_DATA = "D:\pgverse-data"
python -m app.main
```

## Docker

```powershell
docker compose build
docker compose up
```

Obraz instaluje całe `requirements.txt`, Tesseract z polskim słownikiem
i Poppler, a bazę trzyma w wolumenie `pgverse-data` zamontowanym w `/data`.

Okno Qt rysuje się na serwerze X11. Na Linuxie odkomentuj w `docker-compose.yml`
`network_mode: host` oraz montowanie `/tmp/.X11-unix`.
Na Windowsie bez serwera X kontener wstanie, ale do codziennej pracy
najwygodniej jest użyć `python -m app.main` bezpośrednio na hoście.

## Struktura repozytorium

```text
pgverse/
├── app/                   aplikacja PySide6 (jedyny punkt wejścia)
│   ├── __main__.py
│   ├── main.py            okno, zakładki, zdarzenia
│   └── store.py           SQLite FTS5, import, składanie odpowiedzi
├── data/                  lokalna baza knowledge.sqlite
├── rag_codes/             korpus tekstów przedmiotów
├── charts/                skrypty i przykłady wykresów
├── schematics/            analiza schematów elektronicznych
├── ocr/                   potoki OCR (własne modele)
├── Dockerfile
├── docker-compose.yml
├── enviromental_variables.py  kompatybilny loader .env dla starszych skryptów
├── .env.example           szablon konfiguracji (klucze API, ścieżki modeli)
├── requirements.txt        zależności aplikacji i modułów ML
```

## Co zostało zrobione lokalnie zamiast przez chmurę

| Element | Poprzednio | W tej wersji |
|---|---|---|
| Baza wiedzy | Neo4j Aura (`neo4j+s://…`) | plik `data/knowledge.sqlite` |
| Embeddingi | API Cohere | lokalny `CLIPEmbedder` (`openai/clip-vit-large-patch14`) |
| Rerank | API Cohere Rerank | lokalne cosinusowe podobieństwo CLIP |
| Model językowy | Bielik z Hugging Face | odpowiedź złożona z fragmentów |
| Materiały | Dysk Google | katalogi w repozytorium + import z dysku |
| Konfiguracja sekretów | `.env` z kluczami | plik nie jest potrzebny |

Efekt: aplikacja uruchamia się bez kont, kluczy i połączenia z internetem.

## Starsze moduły badawcze

`charts/`, `schematics/`, `ocr/` i `rag_metrics/` zostały w repozytorium
jako skrypty badawcze. Ich zależności (PyTorch, Paddle, Detectron2, BERTScore)
są w `requirements.txt`. Uruchamiaj je osobno,
kiedy masz lokalnie potrzebne wagi modeli — nowe okno ich nie woła.

## Mapa drogowa

- [ ] podgląd źródła w prawym panelu rozmowy;
- [ ] ikona i pakowanie przez PyInstaller;
- [ ] opcjonalny lokalny model językowy (llama.cpp) za przełącznikiem w ustawieniach;
- [ ] testy jednostkowe `store.py` i prosty workflow CI.

## Licencja

Projekt udostępniony na licencji **MIT** — swobodne użycie, w tym w portfolio
i do prezentacji podczas rekrutacji.
