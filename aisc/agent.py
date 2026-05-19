"""
Agentes Emisor y Receptor
=========================
Orquestan todas las capas: privacidad → compresión → integridad → PQC → reconstrucción.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, asdict
from typing import Optional

import numpy as np

from .privacy_engine import PrivacyEngine, PrivacyReport
from .semantic_compressor import SemanticCompressor, IntentVector
from .pqc_channel import HybridKEM, AEADCipher
from .integrity import IntegrityLayer, IntegrityEnvelope
from .reconstructor import SemanticReconstructor, Reconstruction
from .handshake import HandshakeProtocol, SessionParams


@dataclass
class WirePacket:
    """Lo que viaja por la red."""
    kem_ct: bytes
    aead_nonce: bytes
    aead_ct: bytes
    envelope_json: bytes
    params_json: bytes
    auth_tag: bytes


# ============================================================
class ReceiverAgent:
    def __init__(self, agent_id: str = "receiver-001",
                 compressor: Optional[SemanticCompressor] = None):
        self.agent_id = agent_id
        self.compressor = compressor or SemanticCompressor()
        self.reconstructor = SemanticReconstructor(self.compressor)
        self.handshake = HandshakeProtocol()
        self._sk: Optional[bytes] = None
        self._pk: Optional[bytes] = None

    # ------------------- handshake -------------------
    def publish_public_key(self) -> bytes:
        self._pk, self._sk = self.handshake.receiver_hello()
        return self._pk

    # ------------------- recepción -------------------
    def receive(self, pkt: WirePacket) -> tuple[Reconstruction, dict]:
        params = SessionParams(**json.loads(pkt.params_json.decode("utf-8")))
        ss = self.handshake.receiver_finalize(pkt.kem_ct, self._sk, params, pkt.auth_tag)

        aead = AEADCipher(ss)
        plaintext = aead.decrypt(pkt.aead_nonce, pkt.aead_ct, aad=pkt.envelope_json)

        envelope = IntegrityEnvelope.from_json(pkt.envelope_json)
        if not IntegrityLayer.verify(plaintext, envelope):
            raise ValueError("Hash SHA-256 inválido: payload corrupto.")

        intent = IntentVector.from_bytes(plaintext, dim=envelope.dim, model_id=envelope.model_id)
        recon = self.reconstructor.reconstruct(intent.vector)

        ok, sim = IntegrityLayer.semantic_fidelity(intent.vector, recon.reconstructed_vector, threshold=0.5)
        report = {
            "envelope": asdict(envelope),
            "params": asdict(params),
            "semantic_fidelity_ok": ok,
            "semantic_similarity": sim,
            "wire_bytes": len(pkt.kem_ct) + len(pkt.aead_ct) + len(pkt.aead_nonce)
                          + len(pkt.envelope_json) + len(pkt.params_json) + len(pkt.auth_tag),
        }
        return recon, report


# ============================================================
class SenderAgent:
    def __init__(self, agent_id: str = "sender-001",
                 compressor: Optional[SemanticCompressor] = None,
                 privacy: Optional[PrivacyEngine] = None):
        self.agent_id = agent_id
        self.compressor = compressor or SemanticCompressor()
        self.privacy = privacy or PrivacyEngine()
        self.handshake = HandshakeProtocol()

    # ------------------- envío -------------------
    def send(self, text: str, receiver_pk: bytes) -> tuple[WirePacket, PrivacyReport, IntentVector]:
        # 1. Filtrado
        report = self.privacy.scan(text)

        # 2. Compresión semántica
        intent = self.compressor.encode(report.sanitized_text)

        # 3. Integridad
        payload = intent.to_bytes()
        envelope = IntegrityLayer.seal(
            payload, model_id=intent.model_id, dim=intent.dim, sender_id=self.agent_id
        )
        envelope_json = envelope.to_json()

        # 4. Handshake + KEM
        ct_kem, ss, params, auth_tag = self.handshake.sender_open(
            receiver_pk, model_id=intent.model_id, dim=intent.dim
        )

        # 5. AEAD
        aead = AEADCipher(ss)
        nonce, aead_ct = aead.encrypt(payload, aad=envelope_json)

        pkt = WirePacket(
            kem_ct=ct_kem,
            aead_nonce=nonce,
            aead_ct=aead_ct,
            envelope_json=envelope_json,
            params_json=params.to_bytes(),
            auth_tag=auth_tag,
        )
        return pkt, report, intent
