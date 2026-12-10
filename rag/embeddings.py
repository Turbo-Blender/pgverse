"""Lokalne embeddingi obrazów modelem CLIP.

Aplikacja zapisuje sam wektor obrazu i porównuje go z innymi obrazami.
Nie ma tu embeddingów tekstu, podpisów ani wywołań API.
"""

from __future__ import annotations

import os
from pathlib import Path

import torch
from PIL import Image
from transformers import CLIPModel, CLIPProcessor

CLIP_MODEL_NAME = os.environ.get("CLIP_MODEL_NAME", "openai/clip-vit-large-patch14")
CLIP_DIM = 768


class CLIPEmbedder:
    """Singleton: jeden model CLIP na proces, embedding obrazu 768 wymiarów."""

    _instance: "CLIPEmbedder | None" = None
    _initialized = False

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self) -> None:
        if self._initialized:
            return
        self.device = "cuda:0" if torch.cuda.is_available() else "cpu"
        self.model = CLIPModel.from_pretrained(CLIP_MODEL_NAME).to(self.device)
        self.processor = CLIPProcessor.from_pretrained(CLIP_MODEL_NAME)
        self.model.eval()
        CLIPEmbedder._initialized = True

    @classmethod
    def get_instance(cls) -> "CLIPEmbedder":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def get_image_embedding(self, image_path: str):
        path = Path(image_path)
        if not path.is_file():
            print(f"Brak obrazu: {image_path}")
            return None
        try:
            image = Image.open(path).convert("RGB")
            inputs = self.processor(images=image, return_tensors="pt")
            inputs = {k: v.to(self.device) if torch.is_tensor(v) else v for k, v in inputs.items()}
            with torch.no_grad():
                features = self.model.get_image_features(**inputs)
                features = features / features.norm(p=2, dim=-1, keepdim=True)
                return features.squeeze().detach().cpu().numpy()
        except Exception as exc:  # noqa: BLE001
            print(f"Błąd embeddingu obrazu {image_path}: {exc}")
            return None

    def get_text_embedding(self, text: str):
        """Embedding tekstu CLIP, ten sam wymiar co obraz (768)."""
        if not text or not str(text).strip():
            return None
        try:
            inputs = self.processor(
                text=[str(text)],
                return_tensors="pt",
                padding=True,
                truncation=True,
            )
            inputs = {k: v.to(self.device) if torch.is_tensor(v) else v for k, v in inputs.items()}
            with torch.no_grad():
                features = self.model.get_text_features(**inputs)
                features = features / features.norm(p=2, dim=-1, keepdim=True)
                return features.squeeze().detach().cpu().numpy()
        except Exception as exc:  # noqa: BLE001
            print(f"Błąd embeddingu tekstu: {exc}")
            return None
