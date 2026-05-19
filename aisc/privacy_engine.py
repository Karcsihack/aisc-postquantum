"""
Capa 1: Privacy Engine
======================
Detecta y enmascara datos sensibles antes de la compresión semántica.

- NER opcional con spaCy (es_core_news_md / en_core_web_sm).
- Reglas regex robustas para DNI, NIE, tarjetas (Luhn), IBAN, emails,
  teléfonos, montos monetarios.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List, Tuple, Optional

try:
    import spacy
    _HAS_SPACY = True
except ImportError:  # pragma: no cover
    _HAS_SPACY = False


# --- Regex de datos sensibles ----------------------------------------------
_PATTERNS: dict[str, re.Pattern] = {
    "DNI_ES":   re.compile(r"\b\d{8}[A-HJ-NP-TV-Z]\b", re.IGNORECASE),
    "NIE_ES":   re.compile(r"\b[XYZ]\d{7}[A-HJ-NP-TV-Z]\b", re.IGNORECASE),
    "CARD":     re.compile(r"\b(?:\d[ -]*?){13,19}\b"),
    "IBAN":     re.compile(r"\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b"),
    "EMAIL":    re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b"),
    "PHONE":    re.compile(r"(?:\+?\d{1,3}[\s-]?)?(?:\(?\d{2,4}\)?[\s-]?){2,4}\d{2,4}"),
    "AMOUNT":   re.compile(
        r"(?:(?:USD|EUR|ARS|MXN|COP|CLP|PEN|\$|€|£)\s?)?"
        r"\d{1,3}(?:[.,]\d{3})*(?:[.,]\d{1,2})?"
        r"\s?(?:USD|EUR|ARS|MXN|COP|CLP|PEN|\$|€|£|pesos|dólares|euros)",
        re.IGNORECASE,
    ),
}


def _luhn_ok(num: str) -> bool:
    digits = [int(c) for c in re.sub(r"\D", "", num)]
    if len(digits) < 13:
        return False
    s, alt = 0, False
    for d in reversed(digits):
        if alt:
            d *= 2
            if d > 9:
                d -= 9
        s += d
        alt = not alt
    return s % 10 == 0


@dataclass
class Finding:
    kind: str
    text: str
    start: int
    end: int


@dataclass
class PrivacyReport:
    sanitized_text: str
    findings: List[Finding] = field(default_factory=list)

    @property
    def count(self) -> int:
        return len(self.findings)


class PrivacyEngine:
    """Detecta entidades sensibles y devuelve texto sanitizado."""

    # Tamaño máximo de texto que enviamos al pipeline NER de una vez.
    # Por encima de esto, troceamos en bloques solapados para no disparar
    # E088 (límite de spaCy) ni explotar la RAM (~1 GB por 100 k chars).
    _NER_CHUNK_CHARS = 200_000
    _NER_CHUNK_OVERLAP = 200  # caracteres solapados para no cortar entidades

    def __init__(self, spacy_model: Optional[str] = None, use_ner: bool = True):
        self.nlp = None
        candidates = [spacy_model] if spacy_model else ["es_core_news_md", "es_core_news_sm", "en_core_web_sm"]
        if use_ner and _HAS_SPACY:
            for name in candidates:
                if not name:
                    continue
                try:
                    self.nlp = spacy.load(name)
                    # Subir el límite duro por seguridad: aceptaremos hasta el
                    # tamaño de un chunk + un margen. Documentos mayores se
                    # trocean explícitamente más abajo.
                    self.nlp.max_length = max(
                        self.nlp.max_length,
                        self._NER_CHUNK_CHARS + 50_000,
                    )
                    break
                except Exception:
                    continue

    # ------------------------------------------------------------------
    def _ner_findings(self, text: str) -> List[Finding]:
        """Ejecuta NER troceando si hace falta y reproyectando offsets."""
        if self.nlp is None:
            return []
        out: List[Finding] = []
        n = len(text)
        if n <= self._NER_CHUNK_CHARS:
            doc = self.nlp(text)
            for ent in doc.ents:
                if ent.label_ in {"PER", "PERSON", "ORG", "LOC", "GPE", "MONEY"}:
                    out.append(Finding(f"NER_{ent.label_}", ent.text, ent.start_char, ent.end_char))
            return out

        step = self._NER_CHUNK_CHARS - self._NER_CHUNK_OVERLAP
        seen: set[Tuple[int, int, str]] = set()
        for start in range(0, n, step):
            end = min(n, start + self._NER_CHUNK_CHARS)
            chunk = text[start:end]
            try:
                doc = self.nlp(chunk)
            except Exception:
                continue
            for ent in doc.ents:
                if ent.label_ not in {"PER", "PERSON", "ORG", "LOC", "GPE", "MONEY"}:
                    continue
                abs_start = start + ent.start_char
                abs_end = start + ent.end_char
                key = (abs_start, abs_end, ent.label_)
                if key in seen:
                    continue
                seen.add(key)
                out.append(Finding(f"NER_{ent.label_}", ent.text, abs_start, abs_end))
            if end >= n:
                break
        return out

    # ------------------------------------------------------------------
    def scan(self, text: str) -> PrivacyReport:
        findings: List[Finding] = []

        # 1) Regex
        for kind, pat in _PATTERNS.items():
            for m in pat.finditer(text):
                value = m.group(0)
                if kind == "CARD" and not _luhn_ok(value):
                    continue
                findings.append(Finding(kind, value, m.start(), m.end()))

        # 2) NER (PER, ORG, LOC, MISC, MONEY) — con troceo si el texto es enorme
        findings.extend(self._ner_findings(text))

        # 3) Sanitización: reemplazar de derecha a izquierda
        findings_sorted = sorted(findings, key=lambda f: f.start, reverse=True)
        sanitized = text
        seen_spans: set[Tuple[int, int]] = set()
        for f in findings_sorted:
            if (f.start, f.end) in seen_spans:
                continue
            seen_spans.add((f.start, f.end))
            sanitized = sanitized[: f.start] + f"[{f.kind}]" + sanitized[f.end:]

        return PrivacyReport(sanitized_text=sanitized, findings=findings)
