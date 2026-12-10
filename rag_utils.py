"""Pipeline RAG oparty o lokalny CLIPEmbedder.

Historycznie moduł używał API Cohere (embeddingi + rerank). Teraz całość
działa lokalnie: embeddingi liczy ``CLIPEmbedder``, podobieństwo jest
cosinusowe, a kolejność końcowa to po prostu malejące podobieństwo
embeddingu zapytania do embeddingów fragmentów.
"""

from __future__ import annotations

from typing import List

import numpy as np
from neo4j import GraphDatabase
from transformers import TextStreamer

from rag_codes.rag_functions.embeddings import CLIPEmbedder
from rag_metrics.BERTscore import compute_and_save_bertscore


def _cosine(a: np.ndarray, b: np.ndarray) -> float:
    na = np.linalg.norm(a)
    nb = np.linalg.norm(b)
    if na == 0 or nb == 0:
        return 0.0
    return float(np.dot(a, b) / (na * nb))


def generate_embeddings(chunks: List[str], api_key: str | None = None):
    """Liczy embeddingi tekstowe dla listy fragmentów (CLIP, lokalnie)."""
    embedder = CLIPEmbedder.get_instance()
    embeddings = []
    for chunk in chunks:
        emb = embedder.get_text_embedding(chunk)
        if emb is None:
            emb = np.zeros(768, dtype=np.float32)
        embeddings.append(emb)
    return embeddings


def similarity_search(
    query_text: str,
    api_key: str | None,
    neo4j_uri: str,
    neo4j_username: str,
    neo4j_password: str,
    top_k: int = 5,
):
    """Wyszukuje fragmenty w Neo4j używając lokalnie policzonego embeddingu."""
    embedder = CLIPEmbedder.get_instance()
    query_embedding = embedder.get_text_embedding(query_text)
    if query_embedding is None:
        return []

    driver = GraphDatabase.driver(neo4j_uri, auth=(neo4j_username, neo4j_password))
    try:
        with driver.session() as session:
            result = session.run(
                """
                MATCH (t:TextNode)
                WITH t, vector.similarity.cosine(t.embedding, $query_embedding) AS score
                WHERE score > 0.5
                RETURN t.id AS id, t.text AS text, score
                ORDER BY score DESC LIMIT $top_k
                """,
                query_embedding=list(map(float, query_embedding)),
                top_k=top_k,
            )
            return [
                {"id": record["id"], "text": record["text"], "score": record["score"]}
                for record in result
            ]
    finally:
        driver.close()


def rerank_results(query: str, retrieved_chunks, api_key: str | None = None):
    """Lokalny rerank: cosinusowe podobieństwo embeddingów CLIP."""
    if not retrieved_chunks:
        return []
    embedder = CLIPEmbedder.get_instance()
    q_emb = embedder.get_text_embedding(query)
    if q_emb is None:
        return retrieved_chunks

    scored = []
    for chunk in retrieved_chunks:
        c_emb = embedder.get_text_embedding(chunk["text"])
        score = _cosine(q_emb, c_emb) if c_emb is not None else 0.0
        scored.append(
            {"id": chunk.get("id"), "text": chunk["text"], "score": score}
        )
    scored.sort(key=lambda item: item["score"], reverse=True)
    return scored


def process_query(
    query: str,
    cohere_api_key: str | None,
    neo4j_uri: str,
    neo4j_username: str,
    neo4j_password: str,
    tokenizer,
    model,
):
    """Pobiera kontekst, rerankuje lokalnie i generuje odpowiedź modelem HF."""
    retrieved = similarity_search(
        query, None, neo4j_uri, neo4j_username, neo4j_password, top_k=10
    )
    reranked = rerank_results(query, retrieved)
    top_chunks = reranked[:3]

    documents_list = [{"snippet": chunk["text"]} for chunk in top_chunks]
    system_prompt = (
        f"Odpowiedz krótko na pytanie:{query}\n\n "
        f"używając tylko informacji z podanego kontekstu.\n\n"
        f"Kontekst:\n{documents_list}\n\n"
    )

    streamer = TextStreamer(tokenizer)
    inputs = tokenizer(system_prompt, return_tensors="pt").to(model.device)
    prompt_len = inputs["input_ids"].shape[1]

    output_ids = model.generate(
        input_ids=inputs["input_ids"],
        max_new_tokens=512,
        do_sample=True,
        temperature=0.7,
        pad_token_id=tokenizer.eos_token_id,
        streamer=streamer,
    )
    generated_ids = output_ids[0, prompt_len:]
    response = tokenizer.decode(generated_ids, skip_special_tokens=True).strip()
    if response.lower().startswith("odpowiedź:"):
        response = response[len("Odpowiedź:"):].strip()

    references = [c["text"] for c in top_chunks]
    compute_and_save_bertscore(query, response, references)
    return response
