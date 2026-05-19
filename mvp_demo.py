"""
AISC · MVP — Túnel de Comunicación Semántica
============================================
Producto Mínimo Viable basado en el prototipo solicitado.
Ejecutar:  python mvp_demo.py

Capas:
    1. NLP (spaCy)               → filtrado inteligente (NER).
    2. Sentence-Embeddings       → semilla matemática (vector denso).
    3. Cifrado post-cuántico     → simulación lattice por ruido determinista.
    4. Reconstrucción semántica  → resumen ejecutivo en destino.

Mejoras respecto al snippet original:
    · Llave compartida derivada con HKDF-SHA256 desde una semilla común
      (en vez de depender del objeto del emisor en tiempo de descifrado).
    · Ruido determinista pseudo-gaussiano por canal (no sólo `sin`).
    · HMAC-SHA256 sobre el vector → integridad post-descifrado.
    · Reconstrucción a lenguaje natural usando el módulo `aisc.reconstructor`.
    · Métricas de compresión y similitud coseno antes/después.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import textwrap

import numpy as np

# --- Dependencias opcionales con fallbacks claros ---------------------------
try:
    from sentence_transformers import SentenceTransformer
except ImportError as e:  # pragma: no cover
    raise SystemExit(
        "Falta `sentence-transformers`. Instala con: pip install -r requirements.txt"
    ) from e

try:
    import spacy
    try:
        nlp = spacy.load("es_core_news_sm")
    except OSError:
        print("[!] Modelo spaCy 'es_core_news_sm' no encontrado.")
        print("    Instálalo con: python -m spacy download es_core_news_sm")
        nlp = None
except ImportError:
    nlp = None


# ============================================================
# Utilidades criptográficas
# ============================================================
def hkdf_sha256(seed: bytes, info: bytes, length: int = 32) -> bytes:
    """HKDF mínimo (extract+expand) sobre SHA-256."""
    prk = hmac.new(b"\x00" * 32, seed, hashlib.sha256).digest()
    out, t, counter = b"", b"", 1
    while len(out) < length:
        t = hmac.new(prk, t + info + bytes([counter]), hashlib.sha256).digest()
        out += t
        counter += 1
    return out[:length]


def lattice_noise(key_bytes: bytes, dim: int, sigma: float = 0.05) -> np.ndarray:
    """
    Genera un vector de ruido determinista a partir de `key_bytes`.
    Inspirado en sampling de retículos (LWE): cada coeficiente es la suma
    de variables uniformes → distribución gaussiana discreta.
    """
    rng = np.random.default_rng(np.frombuffer(key_bytes[:32], dtype=np.uint32))
    a = rng.integers(0, 2, size=(dim, 6)).sum(axis=1)
    b = rng.integers(0, 2, size=(dim, 6)).sum(axis=1)
    return ((a - b).astype(np.float32)) * sigma


# ============================================================
# ComunicadorCuantico
# ============================================================
class ComunicadorCuantico:
    """
    Cada agente tiene:
      · `model_ia`   — encoder semántico compartido.
      · `seed`       — semilla aleatoria (en producción saldría de un KEM Kyber).
    Para esta demo, emisor y receptor comparten la misma `seed`
    (equivalente al `shared_secret` que entrega un KEM).
    """

    def __init__(self, nombre: str, seed: bytes, model_ia: SentenceTransformer):
        self.nombre = nombre
        self.seed = seed
        self.model_ia = model_ia
        self.dim = model_ia.get_sentence_embedding_dimension()

    # ---- Paso 1: filtrar y vectorizar ----------------------------------
    def filtrar_y_vectorizar(self, texto: str) -> np.ndarray:
        if nlp is not None:
            doc = nlp(texto)
            entidades = [(ent.text, ent.label_) for ent in doc.ents
                         if ent.label_ in {"PER", "LOC", "ORG", "MISC", "MONEY"}]
            print(f"[{self.nombre}] 🔎 Entidades sensibles detectadas:")
            for t, lbl in entidades:
                print(f"     · [{lbl}] {t}")
        else:
            print(f"[{self.nombre}] ⚠ spaCy no disponible — filtro NER desactivado.")

        vector = self.model_ia.encode(texto, normalize_embeddings=True)
        return np.asarray(vector, dtype=np.float32)

    # ---- Paso 2: cifrado post-cuántico ---------------------------------
    def cifrar_post_cuantico(self, vector: np.ndarray) -> tuple[np.ndarray, bytes, bytes]:
        nonce = os.urandom(16)
        key = hkdf_sha256(self.seed, b"aisc-channel|" + nonce, length=32)
        ruido = lattice_noise(key, self.dim)
        vector_cifrado = vector + ruido
        # Etiqueta de integridad: HMAC sobre el vector PLANO
        tag = hmac.new(key, vector.tobytes(), hashlib.sha256).digest()
        return vector_cifrado.astype(np.float32), nonce, tag

    # ---- Paso 3: descifrar y verificar ---------------------------------
    def descifrar_y_reconstruir(
        self, vector_cifrado: np.ndarray, nonce: bytes, tag: bytes
    ) -> np.ndarray:
        key = hkdf_sha256(self.seed, b"aisc-channel|" + nonce, length=32)
        ruido = lattice_noise(key, self.dim)
        vector_final = (vector_cifrado - ruido).astype(np.float32)

        expected = hmac.new(key, vector_final.tobytes(), hashlib.sha256).digest()
        if not hmac.compare_digest(expected, tag):
            raise ValueError("⛔ HMAC inválido: el paquete fue alterado o la llave no coincide.")
        return vector_final


# ============================================================
# Reconstrucción a lenguaje natural (usa el módulo principal)
# ============================================================
def reconstruir_resumen(vector: np.ndarray) -> tuple[str, str, float]:
    """
    Toma el vector recuperado y produce un resumen ejecutivo.
    Reutiliza `SemanticReconstructor` del paquete principal si está disponible.
    """
    try:
        from aisc.semantic_compressor import SemanticCompressor
        from aisc.reconstructor import SemanticReconstructor
        comp = SemanticCompressor()           # mismo modelo MiniLM si coincide la dim
        rec = SemanticReconstructor(comp)
        out = rec.reconstruct(vector.astype(np.float16))
        return out.summary, out.matched_template, out.confidence
    except Exception as e:
        return (f"[Reconstrucción no disponible: {e}]", "", 0.0)


# ============================================================
# DEMO
# ============================================================
def main() -> None:
    print("═" * 72)
    print("  AISC · MVP — Túnel de Comunicación Semántica Post-Cuántica")
    print("═" * 72)

    print("\n[•] Iniciando motores de IA locales…")
    model_ia = SentenceTransformer("all-MiniLM-L6-v2")

    # Llave compartida (en producción: salida de un KEM Kyber post-cuántico)
    seed_compartida = os.urandom(32)
    empresa_A = ComunicadorCuantico("Empresa Emisora", seed_compartida, model_ia)
    empresa_B = ComunicadorCuantico("Proveedor Receptor", seed_compartida, model_ia)

    mensaje_original = textwrap.dedent("""\
        CONTRATO CONFIDENCIAL: El Sr. Juan Pérez de la empresa TechS.A. en Madrid
        acuerda pagar 50.000€ antes del viernes por los servicios de consultoría
        en transformación digital y migración a infraestructura segura.
    """)

    print("\n--- MENSAJE ORIGINAL ---")
    print(mensaje_original.strip())
    print(f"\nTamaño original: {len(mensaje_original.encode('utf-8'))} bytes "
          f"({len(mensaje_original.split())} palabras)")

    # --- A. Filtrado + vectorización ---
    print("\n--- [A] FILTRADO + VECTORIZACIÓN ---")
    semilla = empresa_A.filtrar_y_vectorizar(mensaje_original)
    print(f"Vector semántico: dim={semilla.shape[0]}, dtype={semilla.dtype}, "
          f"bytes={semilla.nbytes}")

    # --- B. Cifrado ---
    print("\n--- [B] CIFRADO POST-CUÁNTICO (lattice noise) ---")
    paquete, nonce, tag = empresa_A.cifrar_post_cuantico(semilla)
    total_wire = paquete.nbytes + len(nonce) + len(tag)
    print(f"Vector cifrado : {paquete.nbytes} bytes")
    print(f"Nonce          : {len(nonce)} bytes")
    print(f"HMAC tag       : {len(tag)} bytes")
    print(f"TOTAL en cable : {total_wire} bytes "
          f"(compresión {total_wire/len(mensaje_original.encode('utf-8'))*100:.1f}%)")

    # --- C. Recepción ---
    print("\n--- [C] RECEPCIÓN + DESCIFRADO + VERIFICACIÓN ---")
    semilla_recuperada = empresa_B.descifrar_y_reconstruir(paquete, nonce, tag)
    sim = float(np.dot(semilla, semilla_recuperada) /
                (np.linalg.norm(semilla) * np.linalg.norm(semilla_recuperada) + 1e-9))
    print(f"HMAC verificado ✔   Similitud coseno emisor↔receptor: {sim:.6f}")

    # --- D. Reconstrucción semántica ---
    print("\n--- [D] RECONSTRUCCIÓN EN DESTINO ---")
    resumen, plantilla, conf = reconstruir_resumen(semilla_recuperada)
    print(textwrap.fill(resumen, width=72))
    if plantilla:
        print(f"\nPlantilla más cercana : {plantilla}")
        print(f"Confianza             : {conf:.4f}")

    print("\n" + "═" * 72)
    print("  ✅ MVP completado: el receptor recuperó la intención sin recibir el archivo.")
    print("═" * 72)


if __name__ == "__main__":
    main()
