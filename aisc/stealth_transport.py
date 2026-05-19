"""
Stealth Quantum Sync (SQS) — Protocolo de Ruido Blanco
======================================================
Transporte sigiloso que hace que un vector cifrado sea indistinguible
de tráfico de red corrupto / ruido electromagnético.

Mejoras frente al snippet original:

    ❌ pickle           →  ✔ formato binario propio (no RCE).
    ❌ time.sleep fijo  →  ✔ jitter pseudo-aleatorio derivado de la pre-shared seed.
    ❌ sin ofuscación   →  ✔ XOR-stream + chaff packets (ruido relleno) + permutación.
    ❌ sin handshake    →  ✔ "silent handshake" basado en TOTP-like (HMAC-SHA256
                            sobre time-window + hardware_id).
    ❌ tamaño fijo 64 B →  ✔ tamaño variable Poisson-distribuido para mimetizar tráfico.
    ❌ sin auth         →  ✔ HMAC final sobre el payload reensamblado.

Formato de cada "frame" en el cable:
    [1 byte: tipo] [2 bytes BE: len] [len bytes: cuerpo XOR-streamed]
        tipo = 0x00 → CHAFF (ruido relleno, descartar)
        tipo = 0x01 → DATA  (fragmento de payload real)
        tipo = 0x02 → END   (cierre, contiene HMAC-SHA256)

⚠ Demo educativa. La esteganografía a nivel de red real requiere PT/UDP
   o protocolos de aplicación con cobertura plausible (HTTPS, DNS, QUIC).
"""
from __future__ import annotations

import argparse
import hashlib
import hmac
import os
import secrets
import socket
import socketserver
import struct
import threading
import time
from dataclasses import dataclass
from typing import Callable, Iterable, Optional

import numpy as np


# ============================================================
# 1) Silent Handshake — sin intercambio público de llaves
# ============================================================
@dataclass(frozen=True)
class StealthIdentity:
    """
    Identidad pre-compartida físicamente entre dos partes (USB, QR, sobre lacrado).
    NUNCA debe transmitirse por la red.
    """
    hardware_id: bytes   # 32 bytes — identificador único intercambiado offline
    psk: bytes           # 32 bytes — pre-shared key

    @classmethod
    def generate(cls) -> "StealthIdentity":
        return cls(hardware_id=secrets.token_bytes(32), psk=secrets.token_bytes(32))


def _time_window(window_sec: int = 30) -> int:
    return int(time.time()) // window_sec


def derive_session_key(identity: StealthIdentity, window: Optional[int] = None,
                       window_sec: int = 30) -> tuple[bytes, int]:
    """
    Llave de sesión silenciosa = HMAC(psk, hardware_id || window).
    Igual al concepto TOTP — ambas partes derivan la misma clave sin intercambio.
    """
    w = window if window is not None else _time_window(window_sec)
    msg = identity.hardware_id + struct.pack(">Q", w)
    key = hmac.new(identity.psk, msg, hashlib.sha256).digest()
    return key, w


def verify_window(identity: StealthIdentity, w: int, window_sec: int = 30,
                  drift: int = 1) -> bool:
    """Acepta la ventana actual ±drift para tolerar desfase de relojes."""
    now = _time_window(window_sec)
    return abs(now - w) <= drift


# ============================================================
# 2) XOR keystream determinista (no es AES — es ofuscación, ya hay PQC encima)
# ============================================================
def _keystream(key: bytes, nonce: bytes, n: int) -> bytes:
    """SHAKE-256 como generador de keystream. Reproducible con (key, nonce)."""
    shake = hashlib.shake_256()
    shake.update(key)
    shake.update(nonce)
    return shake.digest(n)


def _xor(data: bytes, ks: bytes) -> bytes:
    return bytes(a ^ b for a, b in zip(data, ks))


# ============================================================
# 3) Fragmentación + chaff + permutación
# ============================================================
TYPE_CHAFF = 0x00
TYPE_DATA  = 0x01
TYPE_END   = 0x02


def _frame(t: int, body: bytes) -> bytes:
    if len(body) > 0xFFFF:
        raise ValueError("frame demasiado grande")
    return bytes([t]) + struct.pack(">H", len(body)) + body


def _read_frame(sock: socket.socket) -> Optional[tuple[int, bytes]]:
    hdr = _recv_exact(sock, 3)
    if not hdr or len(hdr) < 3:
        return None
    t = hdr[0]
    (n,) = struct.unpack(">H", hdr[1:3])
    body = _recv_exact(sock, n) if n else b""
    return t, body


def _recv_exact(s: socket.socket, n: int) -> bytes:
    buf = bytearray()
    while len(buf) < n:
        chunk = s.recv(n - len(buf))
        if not chunk:
            return bytes(buf)
        buf.extend(chunk)
    return bytes(buf)


def _split_variable(payload: bytes, rng: np.random.Generator,
                    mean_size: int = 48) -> list[bytes]:
    """Particiona el payload en chunks de tamaño Poisson(mean_size). Mimetiza MTU real."""
    out, i = [], 0
    while i < len(payload):
        size = max(8, int(rng.poisson(mean_size)))
        out.append(payload[i:i + size])
        i += size
    return out


# ============================================================
# 4) TúnelCuántico — emisor y receptor
# ============================================================
class TunelCuantico:
    """
    Transporte sigiloso entre dos peers que comparten una `StealthIdentity`.
    """

    def __init__(self,
                 identity: StealthIdentity,
                 host: str = "127.0.0.1",
                 puerto: int = 9999,
                 chaff_ratio: float = 0.6,
                 jitter_ms: tuple[int, int] = (1, 8),
                 window_sec: int = 30):
        self.identity = identity
        self.host = host
        self.puerto = puerto
        self.chaff_ratio = chaff_ratio
        self.jitter_ms = jitter_ms
        self.window_sec = window_sec

    # ----------------------------------------------------------
    # EMISOR
    # ----------------------------------------------------------
    def enviar_paquete_sigiloso(self, payload: bytes) -> None:
        if not isinstance(payload, (bytes, bytearray)):
            raise TypeError("payload debe ser bytes (no objetos pickled)")

        key, window = derive_session_key(self.identity, window_sec=self.window_sec)
        nonce = secrets.token_bytes(16)

        # rng determinista para la sesión (jitter, tamaños, posiciones de chaff)
        rng_seed = int.from_bytes(hashlib.sha256(key + nonce).digest()[:8], "big")
        rng = np.random.default_rng(rng_seed)

        # XOR-stream sobre el payload
        ks = _keystream(key, nonce, len(payload))
        cipher = _xor(payload, ks)

        # HMAC sobre el payload claro (prevención de tampering aun bajo XOR)
        tag = hmac.new(key, b"SQS|" + nonce + payload, hashlib.sha256).digest()

        # Fragmentar
        chunks = _split_variable(cipher, rng, mean_size=48)
        n_data = len(chunks)
        n_chaff = int(n_data * self.chaff_ratio / max(1e-6, 1 - self.chaff_ratio))

        # Construir frames mezclados
        frames: list[bytes] = []
        for c in chunks:
            frames.append(_frame(TYPE_DATA, c))
        for _ in range(n_chaff):
            size = max(8, int(rng.poisson(48)))
            frames.append(_frame(TYPE_CHAFF, secrets.token_bytes(size)))

        # Permutar el orden de DATA + CHAFF; el receptor reordenará los DATA
        # por su llegada (los DATA mantienen su orden interno).
        # Truco: marcamos cada DATA con un pseudo-índice cifrado dentro del cuerpo.
        data_idx = 0
        marked: list[bytes] = []
        for f in frames:
            t = f[0]
            if t == TYPE_DATA:
                body = f[3:]
                idx_be = struct.pack(">I", data_idx)
                idx_ks = _keystream(key, nonce + b"|idx", 4)
                marked_body = _xor(idx_be, idx_ks) + body
                marked.append(_frame(TYPE_DATA, marked_body))
                data_idx += 1
            else:
                marked.append(f)

        rng.shuffle(marked)

        # ENVÍO -----------------------------------------------------------
        with socket.create_connection((self.host, self.puerto), timeout=10) as s:
            # Cabecera-bandera invisible: ventana + nonce (no la PSK)
            hello = struct.pack(">Q", window) + nonce
            s.sendall(_frame(TYPE_DATA, hello))   # primer DATA = handshake metadata

            for fr in marked:
                s.sendall(fr)
                lo, hi = self.jitter_ms
                time.sleep(rng.uniform(lo, hi) / 1000.0)

            # END frame con HMAC
            s.sendall(_frame(TYPE_END, tag))

        print(f"[SQS] enviado · DATA={n_data} CHAFF={n_chaff} "
              f"window={window} bytes_payload={len(payload)}")

    # ----------------------------------------------------------
    # RECEPTOR (servidor)
    # ----------------------------------------------------------
    def servidor_escucha(self, on_payload: Callable[[bytes], None],
                         max_conexiones: int = 1) -> None:
        identity = self.identity
        window_sec = self.window_sec

        class _Handler(socketserver.BaseRequestHandler):
            def handle(self_inner) -> None:
                sock: socket.socket = self_inner.request
                # 1) primer DATA = (window, nonce)
                first = _read_frame(sock)
                if not first or first[0] != TYPE_DATA or len(first[1]) < 24:
                    print("[SQS] handshake inválido, descartando.")
                    return
                window = struct.unpack(">Q", first[1][:8])[0]
                nonce = first[1][8:24]

                if not verify_window(identity, window, window_sec=window_sec):
                    print(f"[SQS] ventana fuera de rango ({window}), posible replay.")
                    return

                key, _ = derive_session_key(identity, window=window,
                                             window_sec=window_sec)

                # 2) recolectar DATA frames con índice
                indexed: dict[int, bytes] = {}
                tag_recibido: Optional[bytes] = None
                n_chaff = 0

                idx_ks = _keystream(key, nonce + b"|idx", 4)
                while True:
                    fr = _read_frame(sock)
                    if fr is None:
                        break
                    t, body = fr
                    if t == TYPE_CHAFF:
                        n_chaff += 1
                        continue
                    if t == TYPE_END:
                        tag_recibido = body
                        break
                    if t == TYPE_DATA:
                        idx_be = _xor(body[:4], idx_ks)
                        idx = struct.unpack(">I", idx_be)[0]
                        indexed[idx] = body[4:]

                if tag_recibido is None:
                    print("[SQS] no llegó END frame.")
                    return

                # 3) Reensamblar payload cifrado en orden
                ordered = [indexed[i] for i in sorted(indexed)]
                cipher = b"".join(ordered)
                ks = _keystream(key, nonce, len(cipher))
                payload = _xor(cipher, ks)

                # 4) Verificar HMAC
                expected = hmac.new(key, b"SQS|" + nonce + payload,
                                    hashlib.sha256).digest()
                if not hmac.compare_digest(expected, tag_recibido):
                    print("[SQS] HMAC inválido — paquete descartado.")
                    return

                print(f"[SQS] recibido · DATA={len(indexed)} CHAFF={n_chaff} "
                      f"bytes_payload={len(payload)}")
                on_payload(payload)

        class _Srv(socketserver.ThreadingMixIn, socketserver.TCPServer):
            daemon_threads = True
            allow_reuse_address = True

        with _Srv((self.host, self.puerto), _Handler) as srv:
            print(f"[SQS] listener en {self.host}:{self.puerto}  "
                  f"(modo sigilo · window={self.window_sec}s)")
            try:
                count = 0
                while count < max_conexiones:
                    srv.handle_request()
                    count += 1
            except KeyboardInterrupt:
                print("\n[SQS] cerrando.")


# ============================================================
# CLI mínimo (útil para la demo)
# ============================================================
def _cli() -> None:
    p = argparse.ArgumentParser(description="Stealth Quantum Sync (SQS)")
    p.add_argument("mode", choices=["serve", "send"])
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=9999)
    p.add_argument("--id-file", default="sqs_identity.bin",
                   help="Archivo con la StealthIdentity (64 bytes)")
    p.add_argument("--data", default="hola mundo cuántico",
                   help="Texto a enviar (modo send)")
    args = p.parse_args()

    # Carga / genera identidad
    if os.path.exists(args.id_file):
        raw = open(args.id_file, "rb").read()
        identity = StealthIdentity(raw[:32], raw[32:64])
    else:
        identity = StealthIdentity.generate()
        open(args.id_file, "wb").write(identity.hardware_id + identity.psk)
        print(f"[SQS] generada nueva identidad → {args.id_file} "
              f"(intercambia este archivo OFFLINE con el peer).")

    tunel = TunelCuantico(identity, host=args.host, puerto=args.port)

    if args.mode == "serve":
        tunel.servidor_escucha(
            on_payload=lambda b: print(f"[app] payload recibido: {b!r}")
        )
    else:
        tunel.enviar_paquete_sigiloso(args.data.encode("utf-8"))


if __name__ == "__main__":
    _cli()
