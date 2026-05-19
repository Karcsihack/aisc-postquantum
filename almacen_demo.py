"""
Demo del Almacén Cuántico
=========================
Ejecutar:  python almacen_demo.py

Muestra:
  1. Cómo el receptor guarda 'semillas' en lugar de archivos.
  2. Deduplicación: el mismo contrato enviado por 10 personas → 1 sola fila.
  3. Búsqueda semántica: "¿qué acordamos sobre el precio del acero?".
  4. Estadísticas de ahorro de espacio.
  5. Cifrado en reposo opcional (AES-256-GCM con clave maestra).
"""
from __future__ import annotations

import os
from aisc import SenderAgent, ReceiverAgent
from aisc.semantic_compressor import SemanticCompressor
from aisc.almacen import AlmacenCuantico


DOCUMENTOS = {
    "Contrato_Acero_2026":
        "Acuerdo con el proveedor SiderTech para el suministro de 500 toneladas "
        "de acero laminado al precio fijado de 850 EUR por tonelada, entrega "
        "en el primer trimestre de 2026.",
    "Contrato_Acero_DUP":   # duplicado semántico → debería deduplicarse
        "Acuerdo con SiderTech, suministro de 500 t de acero laminado a 850€/t, "
        "entrega Q1 2026.",
    "RRHH_Politicas":
        "Actualización de la política de teletrabajo: hasta 3 días remotos por "
        "semana, registro de jornada obligatorio y reembolso de equipamiento.",
    "Reporte_Auditoria":
        "Auditoría externa identificó tres riesgos: controles de acceso ERP, "
        "cifrado en reposo, registros incompletos en tesorería. Plan a 90 días.",
    "Inversion_PQC":
        "Propuesta de inversión 480.000 USD para implementar criptografía "
        "post-cuántica en el sistema de mensajería corporativa.",
}

CONSULTAS = [
    "¿Qué acordamos con el proveedor sobre el precio del acero?",
    "Dame el resumen de hallazgos de la última auditoría.",
    "¿Cuánto se aprobó para criptografía cuántica?",
]


def banner(t: str):
    print("\n" + "═" * 72 + f"\n  {t}\n" + "═" * 72)


def main() -> None:
    banner("AISC · Almacén Cuántico — demo de Vector Database")

    # --- 1. Inicializar (compresor compartido) ---------------------------
    comp = SemanticCompressor()
    sender = SenderAgent(compressor=comp)
    receiver = ReceiverAgent(compressor=comp)
    pk = receiver.publish_public_key()

    # Cifrado en reposo opcional: si AISC_MASTER_KEY existe, se usa.
    master_key = os.environ.get("AISC_MASTER_KEY", "").encode("utf-8") or None
    almacen = AlmacenCuantico("memoria_ia.db",
                              master_key=master_key,
                              dedup_threshold=0.97)

    # --- 2. Recibir y guardar varios documentos --------------------------
    banner("1) Ingesta de documentos vía túnel PQC")
    for etiqueta, texto in DOCUMENTOS.items():
        pkt, _, intent = sender.send(texto, pk)
        recon, report = receiver.receive(pkt)
        # Persistimos el vector original (recibido). En sistema real:
        # vector reconstruido en destino tras descifrar.
        new_id, dedup = almacen.guardar_semilla(
            etiqueta,
            intent.vector.astype("float32"),
            tags=["ingesta-pqc"],
            metadata={
                "model_id": intent.model_id,
                "similitud": report["semantic_similarity"],
                "wire_bytes": report["wire_bytes"],
                "len_original": len(texto.encode("utf-8")),
            },
        )
        marca = "♻ DEDUP" if dedup else "✚ NEW   "
        print(f"  {marca}  id={new_id:<3}  '{etiqueta}'  "
              f"({len(texto.encode('utf-8'))} B → vector {intent.vector.nbytes} B)")

    # Simular redundancia: 10 empleados envían el mismo contrato
    banner("2) Redundancia masiva — 10 empleados, mismo contrato")
    duplicado = DOCUMENTOS["Contrato_Acero_2026"]
    ids_dup = []
    for i in range(10):
        pkt, _, intent = sender.send(duplicado, pk)
        recon, report = receiver.receive(pkt)
        nid, dedup = almacen.guardar_semilla(
            f"Empleado_{i:02d}_Contrato_Acero",
            intent.vector.astype("float32"),
            tags=["empleado", "contrato"],
        )
        ids_dup.append((nid, dedup))
    unique = len({i for i, _ in ids_dup})
    print(f"  → 10 envíos resultaron en {unique} fila(s) única(s) "
          f"(deduplicación semántica con umbral {almacen.dedup_threshold}).")

    # --- 3. Búsqueda semántica --------------------------------------------
    banner("3) Búsqueda semántica (cercanía matemática, no keywords)")
    for q in CONSULTAS:
        v_q = comp.encode(q).vector.astype("float32")
        hits = almacen.buscar_similar(v_q, k=2)
        print(f"\n  ❓ {q}")
        for h in hits:
            print(f"     · sim={h.similarity:.4f}  [{h.record.id}] {h.record.etiqueta}")

    # --- 4. Estadísticas --------------------------------------------------
    banner("4) Estadísticas del Almacén")
    stats = almacen.estadisticas()
    for k, v in stats.items():
        print(f"  {k:>22} : {v}")

    # Comparación de ahorro de espacio
    total_orig = sum(len(t.encode("utf-8")) for t in DOCUMENTOS.values()) + \
                 len(DOCUMENTOS["Contrato_Acero_2026"].encode("utf-8")) * 10
    print(f"\n  Tamaño original total (texto)  : {total_orig} B "
          f"({total_orig/1024:.2f} KB)")
    print(f"  Tamaño en almacén (vectores)   : {stats['bytes_vectores']} B "
          f"({stats['kb_vectores']} KB)")
    if stats["bytes_vectores"]:
        ratio = stats['bytes_vectores'] / total_orig * 100
        print(f"  Ratio almacén / original       : {ratio:.2f}%")

    almacen.close()
    print("\n✅ Demo completada. Base de datos: memoria_ia.db")


if __name__ == "__main__":
    main()
