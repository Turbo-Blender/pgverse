"""Odczyt konfiguracji ze zmiennych środowiskowych i pliku .env."""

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


MODEL_NAME = _get("MODEL_NAME", "speakleash/Bielik-1.5B-v3.0-Instruct")
MAX_TOKENS = _get_int("MAX_TOKENS", 200)

SCHEMATICS_MODEL_PATH = _get(
    "SCHEMATICS_MODEL_PATH",
    "research/schematics/block_detector/models/handwritten.pt",
)
SCHEMATICS_RESULTS_DIR = _get("SCHEMATICS_RESULTS_DIR", "schematy_results")

CHARTS_RESULTS_DIR = _get("CHARTS_RESULTS_DIR", "wykresy_results")

EAST_MODEL_PATH = _get("EAST_MODEL_PATH", "frozen_east_text_detection.pb")

PGVERSE_DATA = _get("PGVERSE_DATA", "")

NEO4J_URI = _get("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = _get("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = _get("NEO4J_PASSWORD", "pgverse-local")

RERANK_MODEL_NAME = _get(
    "RERANK_MODEL_NAME",
    "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1",
)
