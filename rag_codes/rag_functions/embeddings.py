"""Lokalne embeddingi oparte o CLIP.

Projekt nie korzysta już z API Cohere. Zostawiono alias ``CohereEmbedder``
wskazujący na ``CLIPEmbedder``, żeby starsze importy w repozytorium działały
bez zmian. Model CLIP pobiera wagi z lokalnego cache Hugging Face — przy
pierwszym użyciu trzeba mieć dostęp do sieci, ale żadne zapytania do API
nie są wysyłane podczas pracy.
"""

from __future__ import annotations

import os
import warnings
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from sklearn.preprocessing import normalize
from transformers import CLIPModel, CLIPProcessor

warnings.filterwarnings("ignore", category=UserWarning)
warnings.filterwarnings("ignore", category=FutureWarning)


CLIP_MODEL_NAME = os.environ.get("CLIP_MODEL_NAME", "openai/clip-vit-large-patch14")


class CLIPEmbedder:
    """Singleton do embeddingów tekstu i obrazów (CLIP, 768 → 1024 wymiarów)."""

    _instance: "CLIPEmbedder | None" = None
    _initialized = False

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if self._initialized:
            return

        self._detect_device()

        print(f"📥 Ładowanie modelu {CLIP_MODEL_NAME}...")
        self.model = CLIPModel.from_pretrained(CLIP_MODEL_NAME)
        self.processor = CLIPProcessor.from_pretrained(CLIP_MODEL_NAME)
        self.model_name = CLIP_MODEL_NAME
        self.model = self.model.to(self.device)
        self.model.eval()

        self._init_dimension_converter()
        self.base_path = Path(__file__).resolve().parent.parent.parent

        CLIPEmbedder._initialized = True
        print(f"✅ CLIPEmbedder gotowy ({self.device})")

    # --- urządzenie -------------------------------------------------------

    def _detect_device(self) -> None:
        if torch.cuda.is_available():
            self.device = "cuda:0"
            torch.cuda.empty_cache()
        else:
            self.device = "cpu"

    # --- konwerter 768 → 1024 --------------------------------------------

    def _init_dimension_converter(self) -> None:
        self.dimension_converter = torch.nn.Linear(768, 1024, bias=False).to(self.device)
        torch.nn.init.xavier_uniform_(self.dimension_converter.weight)
        self.dimension_converter.eval()
        self.embedding_dim = 1024

    def _convert_to_1024_dims(self, embedding_768):
        try:
            if isinstance(embedding_768, np.ndarray):
                tensor_768 = torch.from_numpy(embedding_768).float().to(self.device)
            else:
                tensor_768 = embedding_768.float().to(self.device)

            if len(tensor_768.shape) == 1:
                tensor_768 = tensor_768.unsqueeze(0)

            with torch.no_grad():
                tensor_1024 = self.dimension_converter(tensor_768)
                tensor_1024 = tensor_1024 / tensor_1024.norm(p=2, dim=-1, keepdim=True)
                return tensor_1024.squeeze().detach().cpu().numpy()
        except Exception as exc:  # noqa: BLE001
            print(f"❌ Błąd konwersji wymiarów: {exc}")
            if isinstance(embedding_768, np.ndarray):
                padding = np.zeros(1024 - len(embedding_768), dtype=embedding_768.dtype)
                result = np.concatenate([embedding_768, padding])
                norm = np.linalg.norm(result)
                return result / norm if norm > 0 else result
            return None

    # --- API publiczne ----------------------------------------------------

    @classmethod
    def get_instance(cls, *_args, **_kwargs) -> "CLIPEmbedder":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    @classmethod
    def is_initialized(cls) -> bool:
        return cls._initialized

    def fix_image_path(self, image_path):
        try:
            path_obj = Path(image_path)
            if path_obj.is_absolute() and path_obj.exists():
                return str(path_obj)

            current = Path(__file__).resolve().parent.parent.parent
            path_str = str(path_obj)
            if path_str.startswith("pgverse"):
                path_str = path_str[7:].lstrip(r"\/")
                path_obj = Path(path_str)

            full = current / path_obj
            if full.exists():
                return str(full.resolve())

            parts = path_obj.parts
            if "rag_codes" in parts:
                idx = parts.index("rag_codes")
                full = current / Path(*parts[idx:])
                if full.exists():
                    return str(full.resolve())

            fallback = current / path_obj
            if fallback.exists():
                return str(fallback.resolve())
            return None
        except Exception as exc:  # noqa: BLE001
            print(f"Błąd fix_image_path: {exc}")
            return None

    def get_image_embedding(self, image_path):
        try:
            fixed = self.fix_image_path(image_path)
            if not fixed or not os.path.exists(fixed):
                print(f"Brak obrazu: {image_path}")
                return None

            image = Image.open(fixed)
            inputs = self.processor(images=image, return_tensors="pt")
            inputs = {k: v.to(self.device) if torch.is_tensor(v) else v for k, v in inputs.items()}

            with torch.no_grad():
                features = self.model.get_image_features(**inputs)
                features = features / features.norm(p=2, dim=-1, keepdim=True)
                embedding_768 = features.squeeze().detach().cpu().numpy()

            return self._convert_to_1024_dims(embedding_768)
        except Exception as exc:  # noqa: BLE001
            print(f"Błąd embeddingu obrazu {image_path}: {exc}")
            return None

    def get_text_embedding(self, text, *_, **__):
        """Embedding tekstu (CLIP). Dodatkowe argumenty są ignorowane dla
        zgodności z interfejsem starej klasy Cohere."""
        try:
            if not text or not str(text).strip():
                return None

            with torch.no_grad():
                inputs = self.processor(
                    text=[str(text)],
                    return_tensors="pt",
                    padding=True,
                    truncation=True,
                )
                inputs = {k: v.to(self.device) if torch.is_tensor(v) else v for k, v in inputs.items()}
                embedding = self.model.get_text_features(**inputs)
                embedding_768 = embedding.detach().cpu().numpy()[0]
                embedding_768 = normalize([embedding_768], norm="l2")[0]

            return embedding_768
        except Exception as exc:  # noqa: BLE001
            print(f"Błąd embeddingu tekstu: {exc}")
            return None

    def close(self):
        try:
            for attr in ("model", "processor", "dimension_converter"):
                if hasattr(self, attr):
                    delattr(self, attr)
            if str(self.device).startswith("cuda"):
                torch.cuda.empty_cache()
            CLIPEmbedder._instance = None
            CLIPEmbedder._initialized = False
        except Exception as exc:  # noqa: BLE001
            print(f"Błąd zamykania CLIPEmbedder: {exc}")


# ---------------------------------------------------------------------------
# Kompatybilność wsteczna: stare moduły importują CohereEmbedder.
# Alias wskazuje teraz na lokalny CLIPEmbedder — żadnych wywołań do Cohere.
# ---------------------------------------------------------------------------
CohereEmbedder = CLIPEmbedder
