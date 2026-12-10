"""Lokalna baza wiedzy: SQLite FTS5 zamiast Neo4j i embeddingów Cohere."""

from __future__ import annotations

import os
import re
import sqlite3
from pathlib import Path

TEXT_EXTENSIONS = {".txt", ".md", ".csv"}
SKIP_DIR_NAMES = {".git", ".venv", "venv", "__pycache__", "node_modules"}


def data_dir() -> Path:
    raw = os.environ.get("PGVERSE_DATA")
    if raw:
        path = Path(raw)
    else:
        path = Path(__file__).resolve().parent.parent / "data"
    path.mkdir(parents=True, exist_ok=True)
    return path


def db_path() -> Path:
    return data_dir() / "knowledge.sqlite"


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute(
        """
        CREATE VIRTUAL TABLE IF NOT EXISTS documents USING fts5(
            title,
            body,
            path UNINDEXED,
            tokenize = 'unicode61 remove_diacritics 2'
        )
        """
    )
    return conn


def _title_for(path: Path) -> str:
    parts = path.parts
    interesting = [p for p in parts if p not in {"rezultaty", "tekst", "subjects"}]
    stem = path.stem.replace("_", " ")
    if len(interesting) >= 2:
        return f"{interesting[-2].replace('_', ' ')} — {stem}"
    return stem


def import_tree(root: Path, progress=None) -> tuple[int, int]:
    """Indeksuje pliki tekstowe. Zwraca (dodane, pominięte)."""
    root = root.resolve()
    if not root.exists():
        raise FileNotFoundError(str(root))

    added = 0
    skipped = 0
    conn = connect()
    try:
        existing = {
            row[0]
            for row in conn.execute("SELECT path FROM documents")
        }
        batch: list[tuple[str, str, str]] = []
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIR_NAMES and not d.startswith(".")]
            for name in filenames:
                path = Path(dirpath) / name
                if path.suffix.lower() not in TEXT_EXTENSIONS:
                    continue
                key = str(path)
                if key in existing:
                    skipped += 1
                    continue
                try:
                    text = path.read_text(encoding="utf-8", errors="ignore")
                except OSError:
                    skipped += 1
                    continue
                text = re.sub(r"\s+", " ", text).strip()
                if len(text) < 40:
                    skipped += 1
                    continue
                if len(text) > 8000:
                    text = text[:8000]
                batch.append((_title_for(path), text, key))
                existing.add(key)
                if len(batch) >= 200:
                    conn.executemany(
                        "INSERT INTO documents(title, body, path) VALUES (?, ?, ?)",
                        batch,
                    )
                    conn.commit()
                    added += len(batch)
                    batch.clear()
                    if progress:
                        progress(added, skipped)
        if batch:
            conn.executemany(
                "INSERT INTO documents(title, body, path) VALUES (?, ?, ?)",
                batch,
            )
            conn.commit()
            added += len(batch)
            if progress:
                progress(added, skipped)
    finally:
        conn.close()
    return added, skipped


def stats() -> dict:
    conn = connect()
    try:
        count = conn.execute("SELECT count(*) FROM documents").fetchone()[0]
    finally:
        conn.close()
    return {"documents": count, "database": str(db_path())}


def search(query: str, limit: int = 5) -> list[dict]:
    tokens = re.findall(r"\w{3,}", query.lower(), flags=re.UNICODE)
    if not tokens:
        return []
    # FTS5: fraza OR tokenów, bez operatorów użytkownika.
    match = " OR ".join(tokens[:12])
    conn = connect()
    try:
        rows = conn.execute(
            """
            SELECT title, body, path, bm25(documents) AS rank
            FROM documents
            WHERE documents MATCH ?
            ORDER BY rank
            LIMIT ?
            """,
            (match, limit),
        ).fetchall()
    except sqlite3.OperationalError:
        return []
    finally:
        conn.close()
    return [
        {
            "title": row["title"],
            "body": row["body"],
            "path": row["path"],
            "rank": row["rank"],
        }
        for row in rows
    ]


def clear() -> None:
    conn = connect()
    try:
        conn.execute("DELETE FROM documents")
        conn.commit()
    finally:
        conn.close()


def answer(query: str, hits: list[dict]) -> str:
    """Lokalny generator odpowiedzi: składa fragmenty z bazy, nic nie pobiera."""
    if not hits:
        return (
            "W lokalnej bazie nie ma fragmentów pasujących do tego pytania.\n\n"
            "Zaimportuj katalog z materiałami (na przykład rag_codes) "
            "albo doprecyzuj zapytanie."
        )
    lines = [
        "Odpowiedź złożona z lokalnych materiałów (bez modelu w chmurze).",
        "",
        f"Pytanie: {query.strip()}",
        "",
    ]
    for index, hit in enumerate(hits, start=1):
        snippet = hit["body"]
        if len(snippet) > 700:
            snippet = snippet[:700].rsplit(" ", 1)[0] + "…"
        lines.append(f"{index}. {hit['title']}")
        lines.append(snippet)
        lines.append(f"Źródło: {hit['path']}")
        lines.append("")
    lines.append(
        "To zestawienie najbliższych fragmentów z SQLite FTS. "
        "Nie jest to odpowiedź modelu językowego pobranego z internetu."
    )
    return "\n".join(lines)
