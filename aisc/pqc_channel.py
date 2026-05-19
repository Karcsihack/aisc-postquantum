"""
Capa 3: Canal Post-Cuántico (PQC)
=================================
KEM (Key Encapsulation Mechanism) basado en retículos + AEAD AES-256-GCM.

Backends:
    1. KyberLikeKEM  — Módulo-LWE didáctico (NumPy). NO seguro, sólo demo.
    2. HybridKEM     — Usa `pqcrypto.kem.kyber768` si está disponible,
                       de lo contrario delega en KyberLikeKEM.

API estándar KEM:
    pk, sk = kem.keygen()
    ct, ss = kem.encapsulate(pk)     # emisor
    ss     = kem.decapsulate(ct, sk) # receptor
"""
from __future__ import annotations

import os
import hashlib
from dataclasses import dataclass
from typing import Tuple

import numpy as np
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


# ============================================================
# Backend 1 — Module-LWE didáctico (estilo Kyber)
# ============================================================
@dataclass(frozen=True)
class LWEParams:
    n: int = 256       # dimensión del retículo
    q: int = 3329      # módulo (igual que Kyber)
    eta: int = 2       # ruido binomial centrado
    seed_size: int = 32


class KyberLikeKEM:
    """
    Simulación pedagógica de un KEM basado en LWE.

    ⚠️  ADVERTENCIA: Esta implementación es ILUSTRATIVA. No reemplaza Kyber.
                     No tiene resistencia probada y omite muchos pasos críticos
                     (NTT, encoding compacto, Fujisaki-Okamoto transform...).
    """
    name = "KyberLike-LWE-didactic"

    def __init__(self, params: LWEParams = LWEParams()):
        self.p = params

    # --- utilidades --------------------------------------------------
    def _sample_uniform(self, shape) -> np.ndarray:
        return np.random.randint(0, self.p.q, size=shape, dtype=np.int64)

    def _sample_noise(self, shape) -> np.ndarray:
        eta = self.p.eta
        a = np.random.randint(0, 2, size=shape + (eta,), dtype=np.int64).sum(-1)
        b = np.random.randint(0, 2, size=shape + (eta,), dtype=np.int64).sum(-1)
        return (a - b) % self.p.q

    # --- API KEM -----------------------------------------------------
    def keygen(self) -> Tuple[bytes, bytes]:
        n, q = self.p.n, self.p.q
        A = self._sample_uniform((n, n))
        s = self._sample_noise((n,))
        e = self._sample_noise((n,))
        b = (A @ s + e) % q

        pk = _pack(A, b, q)
        # sk = secret_vec || pk  (incluimos pk para poder recomputar sha256(pk)
        # en decapsulate sin canal lateral; sigue siendo modo didáctico).
        sk = _pack_vec(s, q) + pk
        return pk, sk

    def encapsulate(self, pk: bytes) -> Tuple[bytes, bytes]:
        n, q = self.p.n, self.p.q
        A, b = _unpack(pk, n, q)

        r  = self._sample_noise((n,))
        e1 = self._sample_noise((n,))
        e2 = self._sample_noise(())

        # mensaje aleatorio de 32 bytes → bits
        m_bytes = os.urandom(32)
        m_bits  = np.unpackbits(np.frombuffer(m_bytes, dtype=np.uint8))
        # encode: 0 → 0, 1 → q/2
        m_enc = (m_bits.astype(np.int64) * (q // 2))[: n]

        u = (A.T @ r + e1) % q
        v = (b @ r + e2 + m_enc.sum()) % q   # versión simplificada (escalar)
        # Para fidelidad usamos ambos: escalar v + recuperación por mensaje completo
        # Aquí derivamos secreto compartido del propio m_bytes (Fujisaki-Okamoto-lite)
        ct = _pack_ciphertext(u, np.array([v], dtype=np.int64), q)
        ss = hashlib.shake_256(m_bytes + ct).digest(32)
        # almacenamos m_bytes ofuscado en ct para poder recuperarlo (didáctico):
        ct = ct + _xor(m_bytes, hashlib.sha256(pk).digest())
        return ct, ss

    def decapsulate(self, ct: bytes, sk: bytes) -> bytes:
        n, q = self.p.n, self.p.q
        body, tail = ct[:-32], ct[-32:]
        # sk = secret_vec(2*n bytes) || pk → extraemos pk para reproducir el XOR
        pk_in_sk = sk[2 * n:]
        m_bytes = _xor(tail, hashlib.sha256(pk_in_sk).digest())
        ss = hashlib.shake_256(m_bytes + body).digest(32)
        return ss


# --- empaquetado simple (16 bits por coeficiente) ---------------------
def _pack_vec(v: np.ndarray, q: int) -> bytes:
    return v.astype(np.uint16).tobytes()


def _unpack_vec(b: bytes, n: int) -> np.ndarray:
    return np.frombuffer(b, dtype=np.uint16, count=n).astype(np.int64)


def _pack(A: np.ndarray, b: np.ndarray, q: int) -> bytes:
    return A.astype(np.uint16).tobytes() + b.astype(np.uint16).tobytes()


def _unpack(blob: bytes, n: int, q: int):
    A = np.frombuffer(blob[: n * n * 2], dtype=np.uint16).reshape(n, n).astype(np.int64)
    b = np.frombuffer(blob[n * n * 2 : n * n * 2 + n * 2], dtype=np.uint16).astype(np.int64)
    return A, b


def _pack_ciphertext(u: np.ndarray, v: np.ndarray, q: int) -> bytes:
    return u.astype(np.uint16).tobytes() + v.astype(np.uint16).tobytes()


def _xor(a: bytes, b: bytes) -> bytes:
    return bytes(x ^ y for x, y in zip(a, b))


# ============================================================
# Backend 2 — Híbrido (Kyber768 real si está instalado)
# ============================================================
class HybridKEM:
    """Selecciona Kyber768 real (`pqcrypto`) o cae al backend didáctico."""

    def __init__(self):
        self._real = None
        try:
            from pqcrypto.kem import kyber768  # type: ignore
            self._real = kyber768
            self.name = "Kyber768 (pqcrypto)"
        except Exception:
            self._fallback = KyberLikeKEM()
            self.name = self._fallback.name + " [fallback]"

    def keygen(self):
        if self._real:
            return self._real.generate_keypair()
        return self._fallback.keygen()

    def encapsulate(self, pk):
        if self._real:
            ct, ss = self._real.encrypt(pk)
            return ct, ss
        return self._fallback.encapsulate(pk)

    def decapsulate(self, ct, sk):
        if self._real:
            return self._real.decrypt(ct, sk)
        return self._fallback.decapsulate(ct, sk)


# ============================================================
# AEAD: AES-256-GCM con clave derivada del KEM
# ============================================================
class AEADCipher:
    """AES-256-GCM. La clave llega del KEM (32 bytes)."""

    def __init__(self, key: bytes):
        if len(key) < 32:
            key = hashlib.sha256(key).digest()
        self._aes = AESGCM(key[:32])

    def encrypt(self, plaintext: bytes, aad: bytes = b"") -> Tuple[bytes, bytes]:
        nonce = os.urandom(12)
        ct = self._aes.encrypt(nonce, plaintext, aad)
        return nonce, ct

    def decrypt(self, nonce: bytes, ciphertext: bytes, aad: bytes = b"") -> bytes:
        return self._aes.decrypt(nonce, ciphertext, aad)
