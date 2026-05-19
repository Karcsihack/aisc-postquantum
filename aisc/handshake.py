"""
Protocolo de Handshake AISC
===========================
Negocia, antes del primer mensaje, los parámetros que ambas IAs deben
compartir para entenderse:

    1. Identificador del modelo de embeddings (model_id).
    2. Dimensión del vector de intención (dim).
    3. Algoritmo KEM PQC (name).
    4. Algoritmo AEAD (fijo: AES-256-GCM).
    5. Versión del protocolo.

Flujo:
    EMISOR                                     RECEPTOR
    ──────                                     ────────
    HELLO  ─────────────────────────────────►
                  ◄──────────── HELLO_ACK (+ pk_pqc)
    KEM.encapsulate(pk_pqc) ──► (ct, ss)
    AUTH_TAG = HMAC(ss, params)
    SESSION_OPEN(ct, params, AUTH_TAG) ──►
                                    receptor: ss = decapsulate(ct, sk)
                                    verify HMAC → OK
                  ◄──────────── SESSION_READY
"""
from __future__ import annotations

import hmac
import hashlib
import json
import secrets
from dataclasses import dataclass, asdict
from typing import Tuple

from .pqc_channel import HybridKEM


PROTOCOL_VERSION = "AISC/1.0"


@dataclass
class SessionParams:
    protocol: str
    model_id: str
    dim: int
    kem_name: str
    aead: str = "AES-256-GCM"
    nonce_handshake: str = ""

    def to_bytes(self) -> bytes:
        return json.dumps(asdict(self), sort_keys=True).encode("utf-8")


class HandshakeProtocol:
    """Coordina el intercambio de parámetros y claves entre dos agentes."""

    def __init__(self, kem: HybridKEM | None = None):
        self.kem = kem or HybridKEM()

    # ------------------------------------------------------------------
    def receiver_hello(self) -> Tuple[bytes, bytes]:
        """El receptor genera su par (pk, sk) y envía pk al emisor."""
        pk, sk = self.kem.keygen()
        return pk, sk

    # ------------------------------------------------------------------
    def sender_open(self, pk: bytes, model_id: str, dim: int) -> Tuple[bytes, bytes, SessionParams, bytes]:
        """
        El emisor encapsula un secreto contra pk y produce:
            - ct (ciphertext del KEM)
            - shared_secret
            - params negociados
            - auth_tag (HMAC sobre params con el shared_secret)
        """
        ct, ss = self.kem.encapsulate(pk)
        params = SessionParams(
            protocol=PROTOCOL_VERSION,
            model_id=model_id,
            dim=dim,
            kem_name=self.kem.name,
            nonce_handshake=secrets.token_hex(16),
        )
        auth_tag = hmac.new(ss, params.to_bytes(), hashlib.sha256).digest()
        return ct, ss, params, auth_tag

    # ------------------------------------------------------------------
    def receiver_finalize(
        self, ct: bytes, sk: bytes, params: SessionParams, auth_tag: bytes
    ) -> bytes:
        """El receptor recupera ss y valida la autenticidad de los parámetros."""
        ss = self.kem.decapsulate(ct, sk)
        expected = hmac.new(ss, params.to_bytes(), hashlib.sha256).digest()
        if not hmac.compare_digest(expected, auth_tag):
            raise ValueError("Handshake inválido: HMAC no coincide.")
        return ss
