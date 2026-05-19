"""
QSS · Quantum Semantic Sync — Servidor UI
=========================================
Backend Flask que sirve el panel de control y expone los endpoints
para el "Vórtice Semántico":

    POST /api/ingest      → recibe un archivo, lo procesa por toda la pila
                            AISC y devuelve métricas + decisión reconstruida.
    GET  /api/feed        → últimas decisiones recibidas.
    GET  /api/state       → estado global (PQC activo, modelo, dim, almacén).
    GET  /                → la SPA.

Ejecutar:
    pip install flask
    python -m aisc.ui_server
"""
from __future__ import annotations

import os
import threading
import time
from collections import deque
from datetime import datetime
from typing import Optional

try:
    from flask import Flask, jsonify, request, send_from_directory
except ImportError as e:  # pragma: no cover
    raise SystemExit("Falta Flask. Instala con: pip install flask") from e

from .agent import SenderAgent, ReceiverAgent
from .semantic_compressor import SemanticCompressor
from .almacen import AlmacenCuantico
from .privacy_engine import PrivacyEngine


# ============================================================
# Estado en memoria
# ============================================================
class _State:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        print("[QSS] Cargando modelos…")
        self.compressor = SemanticCompressor()
        self.privacy = PrivacyEngine()
        self.sender = SenderAgent(compressor=self.compressor, privacy=self.privacy)
        self.receiver = ReceiverAgent(compressor=self.compressor)
        self.pk = self.receiver.publish_public_key()
        self.almacen = AlmacenCuantico("memoria_ia.db", dedup_threshold=0.97)
        self.feed: deque[dict] = deque(maxlen=50)
        self.privacy_counters: dict[str, int] = {}
        self.total_original_bytes = 0
        self.total_seed_bytes = 0
        print("[QSS] Listo. Modelo:", self.compressor.model_id)


STATE: Optional[_State] = None


def get_state() -> _State:
    global STATE
    if STATE is None:
        STATE = _State()
    return STATE


# ============================================================
# Lógica de procesamiento
# ============================================================
def _process_text(label: str, text: str) -> dict:
    s = get_state()
    with s.lock:
        # 1) Pipeline AISC end-to-end
        pkt, priv_report, intent = s.sender.send(text, s.pk)
        recon, recv_report = s.receiver.receive(pkt)

        # 2) Persistir en almacén
        new_id, dedup = s.almacen.guardar_semilla(
            label,
            intent.vector.astype("float32"),
            tags=["ingesta-ui"],
            metadata={
                "model_id": intent.model_id,
                "similitud": recv_report["semantic_similarity"],
                "wire_bytes": recv_report["wire_bytes"],
                "original_bytes": len(text.encode("utf-8")),
                "ts": datetime.utcnow().isoformat(timespec="seconds") + "Z",
            },
        )

        # 3) Contadores agregados
        original_bytes = len(text.encode("utf-8"))
        seed_bytes = recv_report["wire_bytes"]
        s.total_original_bytes += original_bytes
        s.total_seed_bytes += seed_bytes
        for f in priv_report.findings:
            s.privacy_counters[f.kind] = s.privacy_counters.get(f.kind, 0) + 1

        # 4) Generar línea para el "Hilo de Decisiones"
        intent_label, decision_state = _classify(recon.matched_template)
        item = {
            "id": new_id,
            "label": label,
            "intent": intent_label,
            "summary": _short_summary(recon.matched_template),
            "decision": decision_state,
            "similarity": round(recv_report["semantic_similarity"], 3),
            "original_bytes": original_bytes,
            "seed_bytes": seed_bytes,
            "saving_pct": round((1 - seed_bytes / max(1, original_bytes)) * 100, 2),
            "dedup": dedup,
            "findings": [
                {"kind": f.kind, "preview": f.text[:24]}
                for f in priv_report.findings[:8]
            ],
            "ts": datetime.utcnow().isoformat(timespec="seconds") + "Z",
        }
        s.feed.appendleft(item)
        return item


def _classify(template: str) -> tuple[str, str]:
    t = template.lower()
    if "transferencia" in t or "factura" in t or "pago" in t:
        return ("Invoice / Payment", "Awaiting authorization")
    if "contrato" in t or "confidencialidad" in t or "acuerdo" in t:
        return ("Contract draft", "Verified")
    if "auditoría" in t or "incidente" in t or "alerta" in t:
        return ("Audit / Incident", "Action required")
    if "inversión" in t or "propuesta" in t:
        return ("Investment proposal", "Pending review")
    if "reunión" in t or "comunicación" in t or "política" in t:
        return ("Internal memo", "Acknowledged")
    return ("Generic message", "Logged")


def _short_summary(template: str) -> str:
    return template if len(template) <= 90 else template[:87] + "…"


# ============================================================
# Flask app
# ============================================================
def create_app() -> Flask:
    here = os.path.dirname(os.path.abspath(__file__))
    static_dir = os.path.join(os.path.dirname(here), "ui")
    app = Flask(__name__, static_folder=static_dir, static_url_path="")

    @app.get("/")
    def index():
        return send_from_directory(static_dir, "index.html")

    @app.get("/api/state")
    def api_state():
        s = get_state()
        stats = s.almacen.estadisticas()
        ratio = (s.total_seed_bytes / s.total_original_bytes * 100) \
            if s.total_original_bytes else 0.0
        return jsonify({
            "pqc": {
                "active": True,
                "kem": s.sender.handshake.kem.name,
                "aead": "AES-256-GCM",
            },
            "model": {
                "id": s.compressor.model_id,
                "dim": s.compressor.dim,
            },
            "almacen": stats,
            "privacy_counters": s.privacy_counters,
            "totals": {
                "original_bytes": s.total_original_bytes,
                "seed_bytes": s.total_seed_bytes,
                "ratio_pct": round(ratio, 3),
            },
        })

    @app.get("/api/feed")
    def api_feed():
        s = get_state()
        return jsonify(list(s.feed))

    @app.post("/api/ingest")
    def api_ingest():
        # Acepta archivo (multipart) o JSON {label, text}
        if "file" in request.files:
            f = request.files["file"]
            label = f.filename or "documento"
            try:
                text = f.read().decode("utf-8", errors="replace")
            except Exception as e:
                return jsonify({"error": f"no se pudo leer: {e}"}), 400
        else:
            data = request.get_json(silent=True) or {}
            label = (data.get("label") or "mensaje").strip()
            text = (data.get("text") or "").strip()
            if not text:
                return jsonify({"error": "text requerido"}), 400

        if len(text) > 5_000_000:
            return jsonify({"error": "documento demasiado grande (>5 MB)"}), 413

        try:
            item = _process_text(label, text)
            return jsonify(item)
        except Exception as e:
            return jsonify({"error": str(e)}), 500

    @app.post("/api/search")
    def api_search():
        s = get_state()
        data = request.get_json(silent=True) or {}
        q = (data.get("q") or "").strip()
        if not q:
            return jsonify([])
        v = s.compressor.encode(q).vector.astype("float32")
        hits = s.almacen.buscar_similar(v, k=5)
        return jsonify([
            {
                "id": h.record.id,
                "etiqueta": h.record.etiqueta,
                "similarity": round(h.similarity, 4),
                "tags": h.record.tags,
                "metadata": h.record.metadata,
            }
            for h in hits
        ])

    return app


def main() -> None:
    # Pre-carga de modelos para que la primera petición no se bloquee
    get_state()
    app = create_app()
    host = os.environ.get("QSS_HOST", "127.0.0.1")
    port = int(os.environ.get("QSS_PORT", "5050"))
    print(f"[QSS] UI disponible en http://{host}:{port}")
    app.run(host=host, port=port, debug=False, use_reloader=False)


if __name__ == "__main__":
    main()
