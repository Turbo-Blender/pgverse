"""Embedding wzoru matematycznego.

Zwykły tekst CLIP nie widzi struktury wyrażenia. Tutaj LaTeX jest parsowany
do drzewa, węzły wymieniają się informacją po krawędziach, a wynik jest
składany z embeddingiem CLIP tego samego wzoru. Wektor ma wymiar CLIP (768).
"""

from __future__ import annotations

import hashlib
import re

import numpy as np
import torch

from rag.embeddings import CLIP_DIM, CLIPEmbedder

_TOKEN = re.compile(r"\\[a-zA-Z]+|[A-Za-z]|[0-9]+|[+\-*/=^_{}()\[\]]")


class _FormulaGraph(torch.nn.Module):
    def __init__(self) -> None:
        super().__init__()
        self.embed = torch.nn.Embedding(256, CLIP_DIM)
        self.message = torch.nn.Linear(CLIP_DIM, CLIP_DIM, bias=False)
        torch.nn.init.xavier_uniform_(self.message.weight)
        self.eval()

    def forward(self, token_ids: torch.Tensor, edges: torch.Tensor) -> torch.Tensor:
        hidden = self.embed(token_ids)
        if edges.numel():
            src, dst = edges[0], edges[1]
            for _ in range(2):
                mail = torch.zeros_like(hidden)
                mail.index_add_(0, dst, self.message(hidden[src]))
                hidden = torch.relu(hidden + mail)
        return hidden.mean(dim=0)


_GRAPH = _FormulaGraph()
_FUSE = torch.nn.Linear(CLIP_DIM * 2, CLIP_DIM, bias=False)
torch.nn.init.xavier_uniform_(_FUSE.weight)
_FUSE.eval()


def _token_id(token: str) -> int:
    digest = hashlib.sha256(token.encode("utf-8")).digest()
    return int.from_bytes(digest[:2], "big") % 255 + 1


def _tree(latex: str) -> tuple[list[int], list[tuple[int, int]]]:
    tokens = _TOKEN.findall(latex) or ["?"]
    try:
        import sympy as sp
        from sympy.parsing.latex import parse_latex

        expr = parse_latex(latex)
    except Exception:
        expr = None

    if expr is None or not hasattr(expr, "args"):
        return [_token_id(token) for token in tokens], []

    ids: list[int] = []
    edges: list[tuple[int, int]] = []

    def walk(node) -> int:
        name = type(node).__name__
        ids.append(_token_id(name))
        index = len(ids) - 1
        for child in getattr(node, "args", ()) or ():
            child_index = walk(child)
            edges.append((index, child_index))
            edges.append((child_index, index))
        return index

    walk(expr)
    return ids, edges


def embed_formula(latex: str) -> np.ndarray | None:
    """Zwraca znormalizowany wektor 768: graf wzoru złożony z tekstem CLIP."""
    cleaned = latex.strip()
    if cleaned.startswith("$$") and cleaned.endswith("$$"):
        cleaned = cleaned[2:-2].strip()
    cleaned = re.sub(r"\\tag\{[^}]*\}", "", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if not cleaned:
        return None

    token_ids, edges = _tree(cleaned)
    tokens = torch.tensor(token_ids, dtype=torch.long)
    edge_index = (
        torch.tensor(edges, dtype=torch.long).t().contiguous()
        if edges
        else torch.empty((2, 0), dtype=torch.long)
    )
    with torch.no_grad():
        structural = _GRAPH(tokens, edge_index)

    text = CLIPEmbedder.get_instance().get_text_embedding(cleaned)
    if text is None:
        text_vec = torch.zeros(CLIP_DIM)
    else:
        text_vec = torch.from_numpy(np.asarray(text, dtype=np.float32)).flatten()
        if text_vec.numel() != CLIP_DIM:
            text_vec = text_vec[:CLIP_DIM]
            if text_vec.numel() < CLIP_DIM:
                text_vec = torch.nn.functional.pad(text_vec, (0, CLIP_DIM - text_vec.numel()))

    with torch.no_grad():
        fused = _FUSE(torch.cat([text_vec, structural]).unsqueeze(0)).squeeze(0)
        fused = fused / (fused.norm() + 1e-8)
    return fused.numpy()
