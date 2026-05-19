"""
AISC — Demo end-to-end
======================
Ejecuta:  python main.py

1. Genera un documento de ~1000 palabras con datos sensibles.
2. El emisor lo filtra, comprime semánticamente, cifra y envía.
3. El receptor descifra, valida integridad y reconstruye un resumen.
4. Imprime métricas de compresión y fidelidad semántica.
"""
from __future__ import annotations

import textwrap
import time

from aisc import SenderAgent, ReceiverAgent
from aisc.semantic_compressor import SemanticCompressor


SAMPLE_DOC = (
    "Estimado equipo financiero, en el marco del cierre trimestral, se comunica "
    "que se ha autorizado una transferencia bancaria por valor de 152.430,75 EUR "
    "desde la cuenta corporativa principal hacia el proveedor estratégico. "
    "El responsable de operación es Juan Pérez (DNI 12345678Z, email juan.perez@empresa.com), "
    "y la operación queda registrada con el número de referencia INV-2026-0044. "
    "Asimismo, se notifica que la tarjeta corporativa 4539 1488 0343 6467 ha sido "
    "renovada y que el IBAN ES9121000418450200051332 sigue siendo el oficial. "
    "Adicionalmente, el comité de auditoría ha revisado los hallazgos del último "
    "informe técnico, identificando tres riesgos críticos relacionados con: "
    "(1) controles de acceso insuficientes en el sistema ERP, "
    "(2) ausencia de cifrado en reposo para la base de datos secundaria, y "
    "(3) registros de actividad incompletos en el módulo de tesorería. "
    "Se recomienda implementar un programa de remediación con plazo máximo de 90 días, "
    "asignar un responsable por cada hallazgo y reportar avances quincenales al CISO. "
    "Por otra parte, la dirección estratégica ha aprobado la propuesta de inversión "
    "presentada por el área de innovación, que contempla un desembolso inicial de "
    "USD 480.000 y un retorno esperado del 18% anual durante cinco años. El proyecto "
    "incluye la modernización de la plataforma de comunicaciones internas mediante "
    "un sistema de mensajería cifrada de extremo a extremo y la adopción de "
    "criptografía post-cuántica para proteger las comunicaciones sensibles. "
    "Se solicita coordinar con el equipo de TI y con el proveedor seleccionado para "
    "iniciar la fase de pruebas piloto antes del próximo trimestre. "
    "Por último, se recuerda al personal la obligación de mantener la confidencialidad "
    "de toda la información contenida en este comunicado, conforme al acuerdo de "
    "confidencialidad firmado y a las políticas internas vigentes. "
) * 3  # ~1000 palabras


def banner(title: str):
    print("\n" + "═" * 72)
    print(f"  {title}")
    print("═" * 72)


def main():
    banner("AISC · Sistema de Comunicación Semántica Post-Cuántica")
    original_size = len(SAMPLE_DOC.encode("utf-8"))
    word_count = len(SAMPLE_DOC.split())
    print(f"Documento original: {word_count} palabras · {original_size} bytes")

    # --- Inicializar agentes (comparten el mismo compresor para esta demo) ---
    print("\n[•] Inicializando agentes…")
    t0 = time.time()
    compressor = SemanticCompressor()
    sender = SenderAgent(compressor=compressor)
    receiver = ReceiverAgent(compressor=compressor)
    print(f"    Modelo de embeddings : {compressor.model_id}")
    print(f"    Dimensión del vector : {compressor.dim}")
    print(f"    Inicialización en    : {time.time()-t0:.2f}s")

    # --- Handshake: receptor publica su clave pública PQC ---
    banner("1) Handshake post-cuántico")
    pk = receiver.publish_public_key()
    print(f"Clave pública del receptor: {len(pk)} bytes")
    print(f"KEM negociado            : {sender.handshake.kem.name}")

    # --- Envío ---
    banner("2) Emisor → Filtrado · Compresión · Cifrado")
    t0 = time.time()
    pkt, report, intent = sender.send(SAMPLE_DOC, pk)
    t_send = time.time() - t0

    print(f"Datos sensibles detectados: {report.count}")
    for f in report.findings[:8]:
        print(f"   · {f.kind:12s}  →  {f.text!r}")
    if report.count > 8:
        print(f"   … (+{report.count-8} más)")

    wire_size = (
        len(pkt.kem_ct) + len(pkt.aead_ct) + len(pkt.aead_nonce)
        + len(pkt.envelope_json) + len(pkt.params_json) + len(pkt.auth_tag)
    )
    payload_only = len(pkt.aead_ct)  # vector cifrado puro
    print(f"\nVector de intención (plano) : {len(intent.to_bytes())} bytes (float16 × {intent.dim})")
    print(f"Vector cifrado AES-GCM      : {payload_only} bytes")
    print(f"Paquete total en el cable   : {wire_size} bytes")
    print(f"   ├─ KEM ciphertext        : {len(pkt.kem_ct)} bytes")
    print(f"   ├─ AEAD nonce + ct       : {len(pkt.aead_nonce)+len(pkt.aead_ct)} bytes")
    print(f"   ├─ Envelope (hash + meta): {len(pkt.envelope_json)} bytes")
    print(f"   ├─ Params handshake      : {len(pkt.params_json)} bytes")
    print(f"   └─ HMAC auth tag         : {len(pkt.auth_tag)} bytes")

    ratio_payload = payload_only / original_size * 100
    ratio_total   = wire_size    / original_size * 100
    print(f"\nCompresión vector ↔ original  : {ratio_payload:.3f}%   (objetivo < 1%)")
    print(f"Compresión paquete ↔ original : {ratio_total:.3f}%")
    print(f"Tiempo de envío               : {t_send:.2f}s")

    # --- Recepción ---
    banner("3) Receptor → Descifrado · Verificación · Reconstrucción")
    t0 = time.time()
    recon, recv_report = receiver.receive(pkt)
    t_recv = time.time() - t0

    print(f"SHA-256 íntegro          : ✔")
    print(f"Fidelidad semántica      : {recv_report['semantic_similarity']:.4f}  "
          f"({'OK' if recv_report['semantic_fidelity_ok'] else 'BAJA'})")
    print(f"Tiempo de recepción      : {t_recv:.2f}s")

    banner("4) Resumen ejecutivo reconstruido")
    print(textwrap.fill(recon.summary, width=72))
    print(f"\nPlantilla más cercana    : {recon.matched_template}")
    print(f"Confianza coseno         : {recon.confidence:.4f}")

    banner("Fin de la simulación")


if __name__ == "__main__":
    main()
