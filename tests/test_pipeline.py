"""Tests mínimos del pipeline AISC."""
import pytest

from aisc import SenderAgent, ReceiverAgent
from aisc.semantic_compressor import SemanticCompressor
from aisc.privacy_engine import PrivacyEngine


SAMPLE = (
    "Transferencia urgente de 25.000 EUR a la cuenta IBAN ES9121000418450200051332. "
    "Responsable Juan Pérez DNI 12345678Z, tarjeta 4539148803436467, "
    "email juan@empresa.com. Confidencial."
)


@pytest.fixture(scope="module")
def agents():
    comp = SemanticCompressor()
    return SenderAgent(compressor=comp), ReceiverAgent(compressor=comp)


def test_privacy_detects_sensitive_data():
    pe = PrivacyEngine(use_ner=False)
    rep = pe.scan(SAMPLE)
    kinds = {f.kind for f in rep.findings}
    assert "DNI_ES" in kinds
    assert "IBAN" in kinds
    assert "CARD" in kinds
    assert "EMAIL" in kinds


def test_end_to_end_roundtrip(agents):
    sender, receiver = agents
    pk = receiver.publish_public_key()
    pkt, report, intent = sender.send(SAMPLE, pk)
    recon, recv_report = receiver.receive(pkt)
    assert recv_report["semantic_similarity"] > 0.0
    assert recon.summary
    assert recv_report["wire_bytes"] < len(SAMPLE.encode("utf-8")) * 5  # razonable


def test_integrity_tamper_detection(agents):
    sender, receiver = agents
    pk = receiver.publish_public_key()
    pkt, _, _ = sender.send(SAMPLE, pk)
    # Tamper: alterar 1 byte del ciphertext AEAD
    tampered = bytearray(pkt.aead_ct)
    tampered[0] ^= 0x01
    pkt.aead_ct = bytes(tampered)
    with pytest.raises(Exception):
        receiver.receive(pkt)
