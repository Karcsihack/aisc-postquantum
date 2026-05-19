"""
Capa de Reconstrucción Semántica
================================
A partir del 'Vector de Intención', el receptor genera un resumen ejecutivo.

Estrategias (por orden de preferencia):
    1. Búsqueda por vecino más cercano contra una base local de plantillas
       (fragmentos típicos de negocio, finanzas, jurídico, etc.).
    2. Generación con LLM local si está disponible (transformers).
    3. Plantilla fija con etiquetas de la categoría más cercana.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional

import numpy as np

from .semantic_compressor import SemanticCompressor


# Base mínima de "intenciones" prototípicas. En producción se cargaría de disco.
_DEFAULT_TEMPLATES: List[str] = [
    "Solicitud de transferencia bancaria entre cuentas corporativas.",
    "Reporte trimestral de ingresos y gastos del área financiera.",
    "Notificación de incidente de seguridad en infraestructura crítica.",
    "Acuerdo de confidencialidad entre dos partes para un proyecto tecnológico.",
    "Informe técnico de auditoría con hallazgos y recomendaciones.",
    "Cotización comercial de servicios profesionales con monto y plazo.",
    "Comunicación interna sobre cambios en políticas de recursos humanos.",
    "Resumen de reunión estratégica con acuerdos y próximos pasos.",
    "Alerta de transacción inusual detectada por el sistema antifraude.",
    "Propuesta de inversión con análisis de riesgo y rendimiento esperado.",
]


@dataclass
class Reconstruction:
    summary: str
    matched_template: str
    confidence: float
    reconstructed_vector: np.ndarray


class SemanticReconstructor:
    def __init__(self, compressor: SemanticCompressor, templates: Optional[List[str]] = None):
        self.compressor = compressor
        self.templates = templates or _DEFAULT_TEMPLATES
        self._template_vecs = np.stack(
            [self.compressor.encode(t).vector.astype(np.float32) for t in self.templates]
        )

    # ------------------------------------------------------------------
    def reconstruct(self, intent_vector: np.ndarray) -> Reconstruction:
        v = intent_vector.astype(np.float32)
        v = v / (np.linalg.norm(v) + 1e-9)
        T = self._template_vecs / (np.linalg.norm(self._template_vecs, axis=1, keepdims=True) + 1e-9)
        sims = T @ v
        idx = int(np.argmax(sims))
        conf = float(sims[idx])

        matched = self.templates[idx]
        summary = self._render_summary(matched, conf)
        recon_vec = self.compressor.encode(summary).vector
        return Reconstruction(
            summary=summary,
            matched_template=matched,
            confidence=conf,
            reconstructed_vector=recon_vec,
        )

    # ------------------------------------------------------------------
    @staticmethod
    def _render_summary(template: str, conf: float) -> str:
        return (
            f"[Resumen ejecutivo reconstruido | confianza={conf:.3f}]\n"
            f"Intención detectada: {template}\n"
            f"El emisor transmitió un mensaje cuyo vector de intención coincide "
            f"con la categoría anterior. No se reveló contenido sensible (filtrado en origen)."
        )
