"""
Capa 2: Semantic Compressor
===========================
Convierte texto en un 'Vector de Intención' (embedding denso).

- Backend principal: sentence-transformers (multilingüe).
- Fallback determinista: hashing-trick → vector reproducible (sólo demo).

El vector se serializa en float16 para reducir el tamaño a ~25% de float32
sin pérdida significativa de similitud coseno.
"""
from __future__ import annotations

import hashlib
import struct
from dataclasses import dataclass
from typing import Optional

import numpy as np

try:
    from sentence_transformers import SentenceTransformer
    _HAS_ST = True
except ImportError:
    _HAS_ST = False


@dataclass
class IntentVector:
    vector: np.ndarray   # float16
    dim: int
    model_id: str

    def to_bytes(self) -> bytes:
        return self.vector.astype(np.float16).tobytes()

    @classmethod
    def from_bytes(cls, raw: bytes, dim: int, model_id: str) -> "IntentVector":
        v = np.frombuffer(raw, dtype=np.float16).reshape(dim)
        return cls(vector=v, dim=dim, model_id=model_id)


class SemanticCompressor:
    """Codifica texto → vector denso normalizado."""

    DEFAULT_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"

    def __init__(self, model_name: Optional[str] = None, fallback_dim: int = 384):
        self.model_name = model_name or self.DEFAULT_MODEL
        self.fallback_dim = fallback_dim
        self._model = None
        if _HAS_ST:
            try:
                self._model = SentenceTransformer(self.model_name)
            except Exception as e:
                print(f"[SemanticCompressor] No se pudo cargar {self.model_name}: {e}")
                self._model = None

    @property
    def dim(self) -> int:
        if self._model is not None:
            return int(self._model.get_sentence_embedding_dimension())
        return self.fallback_dim

    @property
    def model_id(self) -> str:
        return self.model_name if self._model is not None else f"hashing-{self.fallback_dim}"

    # ------------------------------------------------------------------
    def encode(self, text: str) -> IntentVector:
        if self._model is not None:
            v = self._model.encode(text, normalize_embeddings=True)
            v = np.asarray(v, dtype=np.float16)
        else:
            v = self._hashing_embed(text, self.fallback_dim)
        return IntentVector(vector=v, dim=v.shape[0], model_id=self.model_id)

    # ------------------------------------------------------------------
    @staticmethod
    def _hashing_embed(text: str, dim: int) -> np.ndarray:
        """Embedding determinista con hashing trick (solo fallback)."""
        v = np.zeros(dim, dtype=np.float32)
        tokens = text.lower().split()
        for tok in tokens:
            h = hashlib.blake2b(tok.encode("utf-8"), digest_size=8).digest()
            idx = struct.unpack("<Q", h)[0] % dim
            sign = 1.0 if (idx & 1) else -1.0
            v[idx] += sign
        n = np.linalg.norm(v)
        if n > 0:
            v = v / n
        return v.astype(np.float16)

    # ------------------------------------------------------------------
    @staticmethod
    def cosine(a: np.ndarray, b: np.ndarray) -> float:
        a = a.astype(np.float32)
        b = b.astype(np.float32)
        na, nb = np.linalg.norm(a), np.linalg.norm(b)
        if na == 0 or nb == 0:
            return 0.0
        return float(np.dot(a, b) / (na * nb))
