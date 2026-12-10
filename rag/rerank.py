"""Lokalny reranker cross-encoder. Jeden model na proces, bez wywołań sieciowych."""

from __future__ import annotations

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from config import RERANK_MODEL_NAME


class LocalReranker:
    _instance: "LocalReranker | None" = None

    def __init__(self) -> None:
        self.device = "cuda:0" if torch.cuda.is_available() else "cpu"
        self.tokenizer = AutoTokenizer.from_pretrained(RERANK_MODEL_NAME)
        self.model = AutoModelForSequenceClassification.from_pretrained(RERANK_MODEL_NAME)
        self.model.to(self.device)
        self.model.eval()

    @classmethod
    def get_instance(cls) -> "LocalReranker":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def score(self, query: str, passages: list[str]) -> list[float]:
        if not passages:
            return []
        pairs = [[query, text[:1500]] for text in passages]
        inputs = self.tokenizer(
            pairs,
            padding=True,
            truncation=True,
            max_length=256,
            return_tensors="pt",
        )
        inputs = {key: value.to(self.device) for key, value in inputs.items()}
        with torch.no_grad():
            logits = self.model(**inputs).logits.squeeze(-1)
        return [float(value) for value in logits.detach().cpu().tolist()]


def rerank(query: str, hits: list[dict], limit: int) -> list[dict]:
    """Porządkuje trafienia fulltext modelem lokalnym. Przy błędzie zostawia kolejność z bazy."""
    if len(hits) <= 1:
        return hits[:limit]
    try:
        scores = LocalReranker.get_instance().score(
            query,
            [hit.get("body") or "" for hit in hits],
        )
    except Exception:
        return hits[:limit]
    ordered = sorted(zip(hits, scores), key=lambda item: item[1], reverse=True)
    result = []
    for hit, score in ordered[:limit]:
        ranked = dict(hit)
        ranked["rank"] = score
        result.append(ranked)
    return result
