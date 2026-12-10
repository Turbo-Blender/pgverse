"""Lokalna baza wiedzy w Neo4j: graf dokumentów i wektorów CLIP.

Tekst szuka pełnotekstowy indeks Lucene. Obrazy i wzory szuka
`db.index.vector.queryNodes` z metryką cosine (wbudowaną w Neo4j).
"""

from __future__ import annotations

import os
import re
from pathlib import Path

from neo4j import GraphDatabase
from neo4j.exceptions import Neo4jError

from config import NEO4J_PASSWORD, NEO4J_URI, NEO4J_USER

TEXT_EXTENSIONS = {".txt", ".md", ".csv"}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
SKIP_DIR_NAMES = {".git", ".venv", "venv", "__pycache__", "node_modules"}
EMBEDDING_DIM = 768

_DRIVER = None


def data_dir() -> Path:
    raw = os.environ.get("PGVERSE_DATA")
    if raw:
        path = Path(raw)
    else:
        path = Path(__file__).resolve().parent.parent / "data"
    path.mkdir(parents=True, exist_ok=True)
    return path


def db_path() -> str:
    return NEO4J_URI


def connect():
    """Sterownik Neo4j. Schemat (ograniczenia, fulltext, vector cosine) powstaje przy pierwszym połączeniu."""
    global _DRIVER
    if _DRIVER is None:
        _DRIVER = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
        _DRIVER.verify_connectivity()
        _ensure_schema(_DRIVER)
    return _DRIVER


def _ensure_schema(driver) -> None:
    statements = [
        "CREATE CONSTRAINT document_path IF NOT EXISTS FOR (d:Document) REQUIRE d.path IS UNIQUE",
        "CREATE CONSTRAINT visual_path IF NOT EXISTS FOR (v:Visual) REQUIRE v.path IS UNIQUE",
        "CREATE CONSTRAINT folder_name IF NOT EXISTS FOR (f:Folder) REQUIRE f.name IS UNIQUE",
        "CREATE FULLTEXT INDEX document_text IF NOT EXISTS FOR (d:Document) ON EACH [d.title, d.body]",
        (
            "CREATE VECTOR INDEX visual_embedding IF NOT EXISTS "
            "FOR (v:Visual) ON (v.embedding) "
            "OPTIONS {indexConfig: {"
            " `vector.dimensions`: 768,"
            " `vector.similarity_function`: 'cosine'"
            "}}"
        ),
    ]
    with driver.session() as session:
        for statement in statements:
            session.run(statement).consume()


def _title_for(path: Path) -> str:
    parts = path.parts
    interesting = [p for p in parts if p not in {"rezultaty", "tekst", "subjects"}]
    stem = path.stem.replace("_", " ")
    if len(interesting) >= 2:
        return f"{interesting[-2].replace('_', ' ')} — {stem}"
    return stem


def _write(query: str, **params):
    driver = connect()
    with driver.session() as session:
        return session.execute_write(lambda tx: tx.run(query, **params).consume())


def _read(query: str, **params) -> list[dict]:
    driver = connect()
    with driver.session() as session:
        result = session.run(query, **params)
        return [record.data() for record in result]


def import_tree(root: Path, progress=None) -> tuple[int, int]:
    """Indeksuje pliki tekstowe jako węzły :Document połączone z :Folder. Zwraca (dodane, pominięte)."""
    root = root.resolve()
    if not root.exists():
        raise FileNotFoundError(str(root))

    added = 0
    skipped = 0
    existing = {
        row["path"]
        for row in _read("MATCH (d:Document) RETURN d.path AS path")
    }
    batch: list[dict] = []

    def flush() -> None:
        nonlocal added
        if not batch:
            return
        _write(
            """
            UNWIND $rows AS row
            MERGE (d:Document {path: row.path})
            SET d.title = row.title, d.body = row.body
            MERGE (f:Folder {name: row.folder})
            MERGE (d)-[:STORED_IN]->(f)
            """,
            rows=batch,
        )
        added += len(batch)
        batch.clear()
        if progress:
            progress(added, skipped)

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
            batch.append(
                {
                    "title": _title_for(path),
                    "body": text,
                    "path": key,
                    "folder": path.parent.name,
                }
            )
            existing.add(key)
            if len(batch) >= 200:
                flush()
    flush()
    return added, skipped


def stats() -> dict:
    rows = _read(
        """
        CALL { MATCH (d:Document) RETURN count(d) AS documents }
        CALL { MATCH (v:Visual) RETURN count(v) AS images }
        RETURN documents, images
        """
    )
    if not rows:
        documents, images = 0, 0
    else:
        documents = rows[0]["documents"]
        images = rows[0]["images"]
    return {"documents": documents, "images": images, "database": NEO4J_URI}


def search(query: str, limit: int = 5) -> list[dict]:
    tokens = re.findall(r"\w{3,}", query.lower(), flags=re.UNICODE)
    if not tokens:
        return []
    lucene = " OR ".join(tokens[:12])
    try:
        rows = _read(
            """
            CALL db.index.fulltext.queryNodes('document_text', $q)
            YIELD node, score
            RETURN node.title AS title, node.body AS body, node.path AS path, score AS rank
            ORDER BY score DESC
            LIMIT $limit
            """,
            q=lucene,
            limit=max(limit * 8, limit),
        )
    except Neo4jError:
        return []
    from rag.rerank import rerank

    return rerank(query, rows, limit)


def clear() -> None:
    _write("MATCH (n) DETACH DELETE n")


def add_document(title: str, body: str, path: str) -> bool:
    """Dopisuje jeden tekst jako :Document, jeśli tej ścieżki jeszcze nie ma."""
    text = " ".join(body.split())
    if len(text) < 10:
        return False
    rows = _read(
        """
        OPTIONAL MATCH (d:Document {path: $path})
        RETURN d IS NOT NULL AS exists
        """,
        path=path,
    )
    if rows and rows[0]["exists"]:
        return False
    folder = Path(path).parent.name
    _write(
        """
        MERGE (d:Document {path: $path})
        SET d.title = $title, d.body = $body
        MERGE (f:Folder {name: $folder})
        MERGE (d)-[:STORED_IN]->(f)
        WITH d
        OPTIONAL MATCH (v:Visual {path: $image})
        FOREACH (_ IN CASE WHEN v IS NULL THEN [] ELSE [1] END |
            MERGE (v)-[:DESCRIBED_BY]->(d)
        )
        """,
        path=path,
        title=title,
        body=text[:8000],
        folder=folder,
        image=path[: -len(".latex")] if path.endswith(".latex") else path,
    )
    return True


def save_embedding(path: str, vector, kind: str = "formula") -> bool:
    """Zapisuje gotowy wektor (na przykład wzoru) jako :Visual i podpina cosine index."""
    values = [float(x) for x in vector]
    if len(values) != EMBEDDING_DIM:
        return False
    _write(
        """
        MERGE (v:Visual {path: $path})
        SET v.embedding = $embedding, v.kind = $kind
        WITH v
        OPTIONAL MATCH (d:Document {path: $latex})
        FOREACH (_ IN CASE WHEN d IS NULL THEN [] ELSE [1] END |
            MERGE (v)-[:DESCRIBED_BY]->(d)
        )
        """,
        path=path,
        embedding=values,
        kind=kind,
        latex=path + ".latex",
    )
    return True


def import_image_files(paths: list[Path], progress=None) -> tuple[int, int]:
    """Embeddingi wyłącznie dla wskazanych plików."""
    from rag.embeddings import CLIPEmbedder

    embedder = CLIPEmbedder.get_instance()
    added = 0
    skipped = 0
    existing = {row["path"] for row in _read("MATCH (v:Visual) RETURN v.path AS path")}
    for path in paths:
        key = str(path)
        if path.suffix.lower() not in IMAGE_EXTENSIONS or key in existing:
            skipped += 1
            continue
        vector = embedder.get_image_embedding(key)
        if vector is None:
            skipped += 1
            continue
        values = [float(x) for x in vector]
        if len(values) != EMBEDDING_DIM:
            skipped += 1
            continue
        _write(
            """
            MERGE (v:Visual {path: $path})
            SET v.embedding = $embedding, v.kind = 'image'
            MERGE (f:Folder {name: $folder})
            MERGE (v)-[:STORED_IN]->(f)
            """,
            path=key,
            embedding=values,
            folder=path.parent.name,
        )
        existing.add(key)
        added += 1
        if progress:
            progress(added, skipped)
    return added, skipped


def import_images(root: Path, progress=None) -> tuple[int, int]:
    """Liczy embedding CLIP dla obrazów i zapisuje go w Neo4j. Bez podpisów."""
    from rag.embeddings import CLIPEmbedder

    root = root.resolve()
    if not root.exists():
        raise FileNotFoundError(str(root))

    embedder = CLIPEmbedder.get_instance()
    added = 0
    skipped = 0
    existing = {row["path"] for row in _read("MATCH (v:Visual) RETURN v.path AS path")}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIR_NAMES and not d.startswith(".")]
        for name in filenames:
            path = Path(dirpath) / name
            if path.suffix.lower() not in IMAGE_EXTENSIONS:
                continue
            key = str(path)
            if key in existing:
                skipped += 1
                continue
            vector = embedder.get_image_embedding(key)
            if vector is None:
                skipped += 1
                continue
            values = [float(x) for x in vector]
            if len(values) != EMBEDDING_DIM:
                skipped += 1
                continue
            _write(
                """
                MERGE (v:Visual {path: $path})
                SET v.embedding = $embedding, v.kind = 'image'
                MERGE (f:Folder {name: $folder})
                MERGE (v)-[:STORED_IN]->(f)
                """,
                path=key,
                embedding=values,
                folder=path.parent.name,
            )
            existing.add(key)
            added += 1
            if added % 10 == 0 and progress:
                progress(added, skipped)
    if progress:
        progress(added, skipped)
    return added, skipped


def similar_images(query_path: Path, limit: int = 5) -> list[dict]:
    """Podobieństwo cosine przez wbudowany indeks wektorowy Neo4j."""
    from rag.embeddings import CLIPEmbedder

    embedder = CLIPEmbedder.get_instance()
    query = embedder.get_image_embedding(str(query_path))
    if query is None:
        return []
    query_vec = [float(x) for x in query]
    if len(query_vec) != EMBEDDING_DIM:
        return []
    try:
        rows = _read(
            """
            CALL db.index.vector.queryNodes('visual_embedding', $k, $embedding)
            YIELD node, score
            WHERE node.path <> $path
            RETURN node.path AS path, score
            ORDER BY score DESC
            LIMIT $limit
            """,
            k=limit + 1,
            embedding=query_vec,
            path=str(query_path.resolve()),
            limit=limit,
        )
    except Neo4jError:
        return []
    return rows


def answer(query: str, hits: list[dict]) -> str:
    """Lokalny generator odpowiedzi: składa fragmenty z grafu, nic nie pobiera."""
    if not hits:
        return (
            "W lokalnej bazie nie ma fragmentów pasujących do tego pytania.\n\n"
            "Zaimportuj katalog z materiałami (na przykład corpus) "
            "albo doprecyzuj zapytanie."
        )
    lines = [
        "Odpowiedź złożona z lokalnego grafu Neo4j (bez modelu w chmurze).",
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
        "To zestawienie najbliższych węzłów :Document z indeksu pełnotekstowego Neo4j. "
        "Obrazy i wzory porównywane są funkcją cosine w indeksie wektorowym."
    )
    return "\n".join(lines)
