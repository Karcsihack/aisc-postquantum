"""
Demo SQS · Stealth Quantum Sync
===============================
Levanta un servidor SQS en un hilo y, desde el mismo proceso, envía un
WirePacket completo (cifrado PQC + AEAD) a través del túnel sigiloso.

El observador externo solo vería ráfagas de bytes de tamaño irregular
mezcladas con paquetes CHAFF: ruido estadístico indistinguible.

Ejecutar:  python sqs_demo.py
"""
from __future__ import annotations

import json
import threading
import time
from dataclasses import asdict

import base64

from aisc import SenderAgent, ReceiverAgent
from aisc.semantic_compressor import SemanticCompressor
from aisc.stealth_transport import StealthIdentity, TunelCuantico
from aisc.agent import WirePacket


def _pkt_to_bytes(pkt: WirePacket) -> bytes:
    obj = {k: base64.b64encode(v).decode() for k, v in asdict(pkt).items()}
    return json.dumps(obj).encode("utf-8")


def _bytes_to_pkt(b: bytes) -> WirePacket:
    obj = json.loads(b.decode("utf-8"))
    return WirePacket(**{k: base64.b64decode(v) for k, v in obj.items()})


def main() -> None:
    print("═" * 72)
    print("  AISC · SQS — Túnel sigiloso de Ruido Blanco")
    print("═" * 72)

    # 1) Identidad pre-compartida (en producción se intercambia OFFLINE)
    identity = StealthIdentity.generate()
    print(f"\n[•] Identidad pre-compartida generada (offline-only).")
    print(f"    hardware_id : {identity.hardware_id.hex()[:24]}…")
    print(f"    psk         : {identity.psk.hex()[:24]}…")

    # 2) Agentes AISC compartiendo el modelo
    comp = SemanticCompressor()
    sender = SenderAgent(compressor=comp)
    receiver = ReceiverAgent(compressor=comp)
    pk = receiver.publish_public_key()

    # 3) Levantar el listener SQS en un hilo
    received: dict = {}

    def on_payload(raw: bytes) -> None:
        pkt = _bytes_to_pkt(raw)
        recon, report = receiver.receive(pkt)
        received["resumen"]   = recon.summary
        received["template"]  = recon.matched_template
        received["sim"]       = report["semantic_similarity"]
        received["wire"]      = report["wire_bytes"]

    listener = TunelCuantico(identity, host="127.0.0.1", puerto=9999,
                             chaff_ratio=0.6, jitter_ms=(1, 6))
    th = threading.Thread(
        target=listener.servidor_escucha,
        kwargs={"on_payload": on_payload, "max_conexiones": 1},
        daemon=True,
    )
    th.start()
    time.sleep(0.5)  # darle tiempo a bind()

    # 4) Construir un mensaje, cifrarlo PQC y mandarlo por el túnel SQS
    mensaje = (
        "Notificación interna: la próxima ronda de inversión post-cuántica "
        "se cierra el viernes con un compromiso preliminar de 2,4 millones de "
        "euros del fondo InnovaQ; coordinar diligencia con el área legal."
    )
    pkt, priv_report, intent = sender.send(mensaje, pk)
    payload = _pkt_to_bytes(pkt)
    print(f"\n[•] Mensaje original   : {len(mensaje.encode('utf-8'))} B")
    print(f"[•] WirePacket PQC     : {len(payload)} B "
          f"(será fragmentado y mezclado con CHAFF)")

    sender_tunel = TunelCuantico(identity, host="127.0.0.1", puerto=9999,
                                 chaff_ratio=0.6, jitter_ms=(1, 6))
    sender_tunel.enviar_paquete_sigiloso(payload)

    th.join(timeout=10)

    # 5) Resultado
    print("\n" + "─" * 72)
    print("  RESULTADO EN DESTINO")
    print("─" * 72)
    if "resumen" in received:
        print(f"  ✔ HMAC SQS validado")
        print(f"  ✔ HMAC + SHA-256 PQC validados")
        print(f"  Similitud coseno   : {received['sim']:.4f}")
        print(f"  Plantilla más cerca: {received['template']}")
        print(f"\n  Resumen reconstruido:")
        for line in received["resumen"].splitlines():
            print(f"    {line}")
    else:
        print("  ⚠ No se recibió payload válido (ver logs SQS).")

    print("\n" + "═" * 72)
    print("  ✅ Demo SQS completada — el tráfico sólo se ve como ruido.")
    print("═" * 72)


if __name__ == "__main__":
    main()
