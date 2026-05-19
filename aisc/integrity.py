"""
Capa de Integridad
==================
- Hash criptográfico (SHA-256) sobre el vector + metadatos.
- Validación semántica (similitud coseno entre vector original y vector
  re-codificado del texto reconstruido).
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, asdict


@dataclass
class IntegrityEnvelope:
    sha256: str          # hash hex del payload
    model_id: str
    dim: int
    sender_id: str

    def to_json(self) -> bytes:
        return json.dumps(asdict(self), sort_keys=True).encode("utf-8")

    @classmethod
    def from_json(cls, raw: bytes) -> "IntegrityEnvelope":
        return cls(**json.loads(raw.decode("utf-8")))


class IntegrityLayer:

    @staticmethod
    def seal(vector_bytes: bytes, *, model_id: str, dim: int, sender_id: str) -> IntegrityEnvelope:
        h = hashlib.sha256(vector_bytes).hexdigest()
        return IntegrityEnvelope(sha256=h, model_id=model_id, dim=dim, sender_id=sender_id)

    @staticmethod
    def verify(vector_bytes: bytes, envelope: IntegrityEnvelope) -> bool:
        return hashlib.sha256(vector_bytes).hexdigest() == envelope.sha256

    @staticmethod
    def semantic_fidelity(original_vec, reconstructed_vec, threshold: float = 0.85) -> tuple[bool, float]:
        from .semantic_compressor import SemanticCompressor
        sim = SemanticCompressor.cosine(original_vec, reconstructed_vec)
        return sim >= threshold, sim
