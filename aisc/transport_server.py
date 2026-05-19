"""
Protocolo de Transporte AISC
============================
Servidor TCP minimalista (sin frameworks externos) que escucha
WirePackets cifrados, los descifra y persiste el vector en el AlmacénCuántico.

Protocolo (binary, length-prefixed):
    [4 bytes BE: payload_len][payload_json_utf8]

Cada `payload_json` contiene los campos del WirePacket en base64.
Se ejecuta así:
    python -m aisc.transport_server --host 127.0.0.1 --port 8765
y desde el emisor se usa `transport_client.send_packet(...)`.

⚠ Demo educativa: en producción usar TLS 1.3 sobre la capa de aplicación
   (defensa en profundidad — el contenido ya es PQC, pero el TLS oculta
   metadatos de red).
"""
from __future__ import annotations

import argparse
import base64
import json
import socket
import socketserver
import struct
import threading
from dataclasses import asdict
from typing import Optional

from .agent import ReceiverAgent, WirePacket
from .almacen import AlmacenCuantico


# ----- codec ----------------------------------------------------------
def _encode_pkt(pkt: WirePacket) -> bytes:
    obj = {k: base64.b64encode(v).decode("ascii") for k, v in asdict(pkt).items()}
    body = json.dumps(obj).encode("utf-8")
    return struct.pack(">I", len(body)) + body


def _decode_pkt(stream: socket.socket) -> Optional[WirePacket]:
    hdr = _recv_exact(stream, 4)
    if not hdr:
        return None
    (n,) = struct.unpack(">I", hdr)
    if n <= 0 or n > 16 * 1024 * 1024:
        raise ValueError(f"payload demasiado grande: {n}")
    body = _recv_exact(stream, n)
    obj = json.loads(body.decode("utf-8"))
    return WirePacket(**{k: base64.b64decode(v) for k, v in obj.items()})


def _recv_exact(s: socket.socket, n: int) -> bytes:
    buf = b""
    while len(buf) < n:
        chunk = s.recv(n - len(buf))
        if not chunk:
            return buf
        buf += chunk
    return buf


# ----- handler --------------------------------------------------------
class _AISCHandler(socketserver.StreamRequestHandler):

    receiver: ReceiverAgent
    almacen: AlmacenCuantico
    pk_bytes: bytes

    def handle(self) -> None:  # noqa: D401
        peer = f"{self.client_address[0]}:{self.client_address[1]}"
        try:
            # 1) HELLO: enviar pk del receptor
            self._send_json({"type": "HELLO_ACK", "pk_b64": base64.b64encode(self.pk_bytes).decode()})

            # 2) Recibir paquete
            pkt = _decode_pkt(self.request)
            if pkt is None:
                return

            recon, report = self.receiver.receive(pkt)

            # 3) Persistir en el almacén
            etiqueta = recon.matched_template[:60] or "mensaje_recibido"
            from .integrity import IntegrityEnvelope
            env = IntegrityEnvelope.from_json(pkt.envelope_json)
            from .semantic_compressor import IntentVector
            iv = IntentVector.from_bytes(
                self.receiver.compressor.encode(recon.summary).to_bytes(),
                dim=env.dim, model_id=env.model_id,
            )
            new_id, dedup = self.almacen.guardar_semilla(
                etiqueta,
                iv.vector.astype("float32"),
                tags=["recibido", "pqc"],
                metadata={
                    "sender_id": env.sender_id,
                    "model_id": env.model_id,
                    "similitud": report["semantic_similarity"],
                    "wire_bytes": report["wire_bytes"],
                    "peer": peer,
                },
            )

            self._send_json({
                "type": "SESSION_READY",
                "almacen_id": new_id,
                "deduplicado": dedup,
                "resumen": recon.summary,
                "similitud": report["semantic_similarity"],
            })
            print(f"[server] ← {peer}  id={new_id}  dedup={dedup}  "
                  f"sim={report['semantic_similarity']:.3f}")
        except Exception as e:
            print(f"[server] error con {peer}: {e}")
            try:
                self._send_json({"type": "ERROR", "msg": str(e)})
            except Exception:
                pass

    def _send_json(self, obj: dict) -> None:
        body = json.dumps(obj).encode("utf-8")
        self.request.sendall(struct.pack(">I", len(body)) + body)


class _ThreadedTCPServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    daemon_threads = True
    allow_reuse_address = True


# ----- API pública ----------------------------------------------------
def run_server(host: str = "127.0.0.1", port: int = 8765,
               db_path: str = "memoria_ia.db") -> None:
    receiver = ReceiverAgent()
    pk = receiver.publish_public_key()
    almacen = AlmacenCuantico(db_path)

    _AISCHandler.receiver = receiver
    _AISCHandler.almacen = almacen
    _AISCHandler.pk_bytes = pk

    print(f"[server] AISC Listener escuchando en {host}:{port}")
    print(f"[server] DB={db_path}  KEM={receiver.handshake.kem.name}")
    print(f"[server] pk publicada ({len(pk)} bytes)")
    with _ThreadedTCPServer((host, port), _AISCHandler) as srv:
        srv.serve_forever()


# ----- cliente helper -------------------------------------------------
def send_packet(host: str, port: int, sender, text: str) -> dict:
    """Cliente compacto: hace HELLO, envía un texto y devuelve la respuesta."""
    with socket.create_connection((host, port), timeout=10) as s:
        # 1) leer HELLO_ACK
        hdr = _recv_exact(s, 4)
        (n,) = struct.unpack(">I", hdr)
        ack = json.loads(_recv_exact(s, n).decode("utf-8"))
        pk = base64.b64decode(ack["pk_b64"])

        # 2) emisor construye y envía paquete
        pkt, _, _ = sender.send(text, pk)
        s.sendall(_encode_pkt(pkt))

        # 3) leer respuesta
        hdr = _recv_exact(s, 4)
        (n,) = struct.unpack(">I", hdr)
        return json.loads(_recv_exact(s, n).decode("utf-8"))


# ----- CLI ------------------------------------------------------------
def _main() -> None:
    p = argparse.ArgumentParser(description="AISC transport listener")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--db", default="memoria_ia.db")
    args = p.parse_args()
    run_server(args.host, args.port, args.db)


if __name__ == "__main__":
    _main()
