"""Konfiguracja projektu czytana z pliku .env.

Moduł zachowuje historyczne nazwy stałych (MODEL_NAME, NEO4J_URI, ...),
żeby starsze skrypty w katalogu głównym działały bez zmian, ale wszystkie
wartości pochodzą teraz ze zmiennych środowiskowych / pliku .env.

Żadnych sekretów w repozytorium — wzorzec: .env.example.
"""

from __future__ import annotations

import os
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent / ".env")
except ImportError:  # python-dotenv nie jest wymagane do działania app/
    pass


def _get(name: str, default: str | None = None) -> str | None:
    value = os.environ.get(name)
    if value is None or value == "":
        return default
    return value


def _get_int(name: str, default: int) -> int:
    raw = _get(name)
    if raw is None:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


# -- Model językowy ----------------------------------------------------------
MODEL_NAME = _get("MODEL_NAME", "speakleash/Bielik-1.5B-v3.0-Instruct")
MAX_TOKENS = _get_int("MAX_TOKENS", 200)

# -- Neo4j -------------------------------------------------------------------
NEO4J_URI = _get("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USERNAME = _get("NEO4J_USER", "neo4j")
NEO4J_USER = NEO4J_USERNAME  # alias — część kodu używa krótszej nazwy
NEO4J_PASSWORD = _get("NEO4J_PASSWORD", "")

# -- Metryki RAG -------------------------------------------------------------
JSON_PATH = _get("BERTSCORE_JSON_PATH", "rag_metrics/bertscore_results.json")

# -- Schematy ----------------------------------------------------------------
SCHEMATICS_MODEL_PATH = _get(
    "SCHEMATICS_MODEL_PATH",
    "schematics/block_detector/models/handwritten.pt",
)
SCHEMATICS_RESULTS_DIR = _get("SCHEMATICS_RESULTS_DIR", "schematy_results")

# -- Wykresy -----------------------------------------------------------------
CHARTS_RESULTS_DIR = _get("CHARTS_RESULTS_DIR", "wykresy_results")

# -- EAST --------------------------------------------------------------------
EAST_MODEL_PATH = _get("EAST_MODEL_PATH", "frozen_east_text_detection.pb")

# -- Aplikacja ---------------------------------------------------------------
PGVERSE_DATA = _get("PGVERSE_DATA", "")
