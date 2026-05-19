"""
Almacén Cuántico — Vector Database para "ADN de Información"
=============================================================
Guarda los vectores semánticos generados por el sistema AISC en lugar de
archivos planos. Permite:

    · Almacenamiento compacto (BLOB float32 → ~1.5 KB por vector de 384d).
    · Deduplicación semántica (umbral coseno configurable).
    · Búsqueda por cercanía (k-NN) en milisegundos.
    · Cifrado en reposo opcional (AES-256-GCM con clave maestra).
    · Trazabilidad: cada semilla guarda metadatos + hash de origen.

Backends:
    1. SQLite (por defecto) — sin dependencias extra.
    2. ChromaDB             — si está instalado, lo usa para escalar.

Uso rápido:
    almacen = AlmacenCuantico("memoria_ia.db")
    almacen.guardar_semilla("Contrato_Proveedor_01", vector, tags=["legal"])
    hits = almacen.buscar_similar(vector_consulta, k=3)
"""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import threading
import time
from dataclasses import dataclass, asdict
from typing import Iterable, Optional, Sequence

import numpy as np

try:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    _HAS_AES = True
except ImportError:  # pragma: no cover
    _HAS_AES = False


# ============================================================
@dataclass
class SemillaRecord:
    id: int
    etiqueta: str
    dim: int
    sha256: str
    tags: list[str]
    metadata: dict
    created_at: float
    vector: Optional[np.ndarray] = None  # cargado bajo demanda

    def as_dict(self) -> dict:
        d = asdict(self)
        d.pop("vector", None)
        return d


@dataclass
class SearchHit:
    record: SemillaRecord
    similarity: float


# ============================================================
class AlmacenCuantico:
    """
    Vector store con SQLite + BLOB binario (float32).

    Diseño:
      · Tabla `conocimiento`: metadatos + vector (BLOB) + hash.
      · Vector serializado como bytes (`np.float32`) — compacto y rápido.
      · Si `master_key` se proporciona, cada vector se cifra con AES-256-GCM
        usando un nonce por fila (cifrado en reposo).
      · Deduplicación: antes de insertar, busca el vector más similar; si
        supera `dedup_threshold` (coseno), reusa el id existente.
    """

    def __init__(
        self,
        path: str = "memoria_ia.db",
        master_key: Optional[bytes] = None,
        dedup_threshold: float = 0.985,
    ):
        self.path = path
        self.dedup_threshold = dedup_threshold
        self._aes: Optional[AESGCM] = None
        if master_key is not None:
            if not _HAS_AES:
                raise RuntimeError("`cryptography` requerido para cifrado en reposo.")
            if len(master_key) < 32:
                master_key = hashlib.sha256(master_key).digest()
            self._aes = AESGCM(master_key[:32])

        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._lock = threading.RLock()
        self._init_schema()
        # Caché en RAM para acelerar k-NN (vector_id → np.ndarray normalizado)
        self._cache: dict[int, np.ndarray] = {}

    # ------------------------------------------------------------------
    def _init_schema(self) -> None:
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS conocimiento (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                etiqueta    TEXT NOT NULL,
                dim         INTEGER NOT NULL,
                sha256      TEXT NOT NULL UNIQUE,
                tags        TEXT NOT NULL DEFAULT '[]',
                metadata    TEXT NOT NULL DEFAULT '{}',
                vector_blob BLOB NOT NULL,
                nonce       BLOB,
                created_at  REAL NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_etiqueta ON conocimiento(etiqueta);
            CREATE INDEX IF NOT EXISTS idx_sha      ON conocimiento(sha256);
            """
        )
        self.conn.commit()

    # ------------------------------------------------------------------
    def _encode_vector(self, vector: np.ndarray) -> tuple[bytes, Optional[bytes]]:
        raw = np.asarray(vector, dtype=np.float32).tobytes()
        if self._aes is None:
            return raw, None
        nonce = os.urandom(12)
        return self._aes.encrypt(nonce, raw, None), nonce

    def _decode_vector(self, blob: bytes, nonce: Optional[bytes], dim: int) -> np.ndarray:
        if self._aes is not None and nonce is not None:
            blob = self._aes.decrypt(nonce, blob, None)
        return np.frombuffer(blob, dtype=np.float32, count=dim).copy()

    @staticmethod
    def _hash(vector: np.ndarray) -> str:
        return hashlib.sha256(np.asarray(vector, dtype=np.float32).tobytes()).hexdigest()

    @staticmethod
    def _normalize(v: np.ndarray) -> np.ndarray:
        n = np.linalg.norm(v)
        return v if n == 0 else v / n

    # ------------------------------------------------------------------
    def guardar_semilla(
        self,
        etiqueta: str,
        vector: np.ndarray,
        *,
        tags: Optional[Sequence[str]] = None,
        metadata: Optional[dict] = None,
    ) -> tuple[int, bool]:
        """
        Inserta o reutiliza una semilla.

        Returns:
            (id, dedup_hit)  — `dedup_hit=True` si ya existía vector similar.
        """
        vector = np.asarray(vector, dtype=np.float32)
        dim = int(vector.shape[0])
        digest = self._hash(vector)
        tags = list(tags or [])
        metadata = dict(metadata or {})

        # 1) Deduplicación exacta por hash
        with self._lock:
            row = self.conn.execute(
                "SELECT id FROM conocimiento WHERE sha256 = ?", (digest,)
            ).fetchone()
        if row is not None:
            return int(row["id"]), True

        # 2) Deduplicación semántica (coseno)
        if self.dedup_threshold < 1.0 and self._cache:
            v_norm = self._normalize(vector)
            best_id, best_sim = -1, -1.0
            for rid, vec in self._cache.items():
                sim = float(np.dot(v_norm, vec))
                if sim > best_sim:
                    best_sim, best_id = sim, rid
            if best_sim >= self.dedup_threshold:
                return best_id, True

        # 3) Inserción
        blob, nonce = self._encode_vector(vector)
        with self._lock:
            cur = self.conn.execute(
                """INSERT INTO conocimiento
                   (etiqueta, dim, sha256, tags, metadata, vector_blob, nonce, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (etiqueta, dim, digest, json.dumps(tags),
                 json.dumps(metadata), blob, nonce, time.time()),
            )
            self.conn.commit()
            new_id = int(cur.lastrowid)
        self._cache[new_id] = self._normalize(vector)

        plain_size = vector.nbytes
        print(f"[Almacén] '{etiqueta}' #{new_id} guardado · {plain_size} B "
              f"({plain_size/1024:.2f} KB) · sha256={digest[:12]}…")
        return new_id, False

    # ------------------------------------------------------------------
    def cargar(self, id_: int) -> SemillaRecord:
        with self._lock:
            row = self.conn.execute(
                "SELECT * FROM conocimiento WHERE id = ?", (id_,)
            ).fetchone()
        if row is None:
            raise KeyError(f"id {id_} no existe")
        return self._row_to_record(row, with_vector=True)

    def listar(self, etiqueta: Optional[str] = None) -> list[SemillaRecord]:
        with self._lock:
            if etiqueta:
                cur = self.conn.execute(
                    "SELECT * FROM conocimiento WHERE etiqueta LIKE ? ORDER BY id DESC",
                    (f"%{etiqueta}%",),
                )
            else:
                cur = self.conn.execute(
                    "SELECT * FROM conocimiento ORDER BY id DESC"
                )
            rows = cur.fetchall()
        return [self._row_to_record(r, with_vector=False) for r in rows]

    def _row_to_record(self, row: sqlite3.Row, *, with_vector: bool) -> SemillaRecord:
        vec = None
        if with_vector:
            vec = self._decode_vector(row["vector_blob"], row["nonce"], row["dim"])
        return SemillaRecord(
            id=int(row["id"]),
            etiqueta=row["etiqueta"],
            dim=int(row["dim"]),
            sha256=row["sha256"],
            tags=json.loads(row["tags"]),
            metadata=json.loads(row["metadata"]),
            created_at=float(row["created_at"]),
            vector=vec,
        )

    # ------------------------------------------------------------------
    def buscar_similar(
        self,
        vector_consulta: np.ndarray,
        k: int = 5,
        *,
        tag_filter: Optional[str] = None,
    ) -> list[SearchHit]:
        """k-NN por similitud coseno. Lineal — para >100k filas, migrar a FAISS/Chroma."""
        q = self._normalize(np.asarray(vector_consulta, dtype=np.float32))

        with self._lock:
            rows = self.conn.execute("SELECT * FROM conocimiento").fetchall()
        hits: list[SearchHit] = []
        for row in rows:
            rec = self._row_to_record(row, with_vector=True)
            if tag_filter and tag_filter not in rec.tags:
                continue
            v = self._normalize(rec.vector)
            sim = float(np.dot(q, v))
            hits.append(SearchHit(record=rec, similarity=sim))

        hits.sort(key=lambda h: h.similarity, reverse=True)
        return hits[:k]

    # ------------------------------------------------------------------
    def estadisticas(self) -> dict:
        with self._lock:
            cur = self.conn.execute(
                "SELECT COUNT(*) AS n, COALESCE(SUM(LENGTH(vector_blob)),0) AS bytes FROM conocimiento"
            ).fetchone()
        n = int(cur["n"])
        b = int(cur["bytes"])
        return {
            "registros": n,
            "bytes_vectores": b,
            "kb_vectores": round(b / 1024, 2),
            "encriptado_en_reposo": self._aes is not None,
            "path": os.path.abspath(self.path),
        }

    # ------------------------------------------------------------------
    def close(self) -> None:
        self.conn.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


# ============================================================
# Adaptador opcional ChromaDB (si está instalado)
# ============================================================
class ChromaBackend:  # pragma: no cover
    """Adaptador delgado para ChromaDB. API compatible con AlmacenCuantico mínima."""

    def __init__(self, collection: str = "aisc_semillas"):
        try:
            import chromadb
        except ImportError as e:
            raise RuntimeError("ChromaDB no instalado. `pip install chromadb`") from e
        self.client = chromadb.PersistentClient(path="./chroma_aisc")
        self.coll = self.client.get_or_create_collection(collection)

    def guardar_semilla(self, etiqueta: str, vector: np.ndarray, *, tags=None, metadata=None):
        meta = dict(metadata or {})
        meta["tags"] = ",".join(tags or [])
        meta["etiqueta"] = etiqueta
        sid = hashlib.sha256(vector.tobytes()).hexdigest()
        self.coll.upsert(ids=[sid], embeddings=[vector.tolist()], metadatas=[meta])
        return sid, False

    def buscar_similar(self, vector_consulta: np.ndarray, k: int = 5, **_):
        res = self.coll.query(query_embeddings=[vector_consulta.tolist()], n_results=k)
        return res
