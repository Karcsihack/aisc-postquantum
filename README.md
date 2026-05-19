# AISC — AI Semantic Communication (Post-Quantum)

Prototipo de comunicación entre dos agentes de IA (Emisor / Receptor) que **reemplaza el envío de archivos tradicionales** por **Sincronización Semántica** cifrada con criptografía post-cuántica (Kyber-like, basada en retículos).

> ⚠️ **Aviso**: Este proyecto es un **prototipo educativo**. La implementación de Kyber incluida es una _simulación didáctica de LWE/Module-LWE_ hecha en Python puro. **NO usar en producción.** Para uso real emplear `liboqs` / `pyoqs` o `pqcrypto`.

---

## 🧠 Arquitectura

```
┌──────────────────────────────────────────────────────────────────┐
│                          AGENTE EMISOR                           │
│                                                                  │
│  Texto ──► [1] PrivacyEngine (NER: DNI, tarjetas, montos)        │
│                    │                                             │
│                    ▼                                             │
│            Texto sanitizado                                      │
│                    │                                             │
│                    ▼                                             │
│         [2] SemanticCompressor (Sentence-Transformers)           │
│                    │                                             │
│                    ▼                                             │
│           Vector de Intención (float32[D])                       │
│                    │                                             │
│                    ▼                                             │
│         [3] IntegrityLayer  ──► SHA-256 hash                     │
│                    │                                             │
│                    ▼                                             │
│         [4] PQCChannel (Kyber-like KEM + AES-GCM)                │
│                    │                                             │
└────────────────────┼─────────────────────────────────────────────┘
                     │  (ciphertext + KEM ct + nonce + hash)
                     ▼
┌──────────────────────────────────────────────────────────────────┐
│                          AGENTE RECEPTOR                         │
│                                                                  │
│  [4'] PQCChannel.decapsulate ──► clave compartida                │
│                    │                                             │
│                    ▼                                             │
│  [3'] IntegrityLayer.verify (SHA-256)                            │
│                    │                                             │
│                    ▼                                             │
│  [5] SemanticReconstructor (vecino más cercano + LLM/plantilla)  │
│                    │                                             │
│                    ▼                                             │
│              Resumen ejecutivo                                   │
└──────────────────────────────────────────────────────────────────┘
```

## 📁 Estructura

```
AISC_PostQuantum_SemanticComm/
├── README.md
├── requirements.txt
├── main.py                      # Demo end-to-end
├── docs/
│   └── handshake_protocol.md    # Protocolo de apretón de manos
├── aisc/
│   ├── __init__.py
│   ├── privacy_engine.py        # Capa 1: filtrado NER
│   ├── semantic_compressor.py   # Capa 2: vector de intención
│   ├── pqc_channel.py           # Capa 3: KEM Kyber-like + AES-GCM
│   ├── integrity.py             # Validación con SHA-256 + firma
│   ├── reconstructor.py         # Capa 4: reconstrucción semántica
│   ├── handshake.py             # Protocolo de handshake entre agentes
│   └── agent.py                 # Clases Emisor / Receptor
└── tests/
    └── test_pipeline.py
```

## 🚀 Uso

```bash
pip install -r requirements.txt
python main.py
```

## 🔐 Criptografía

Se incluye **dos backends**:

1. **`pqc_channel.KyberLikeKEM`** — Implementación Module-LWE didáctica en NumPy (no segura, pero ilustra el principio).
2. **`pqc_channel.HybridKEM`** — Si `pqcrypto` está instalado, usa Kyber768 real; de lo contrario cae al backend didáctico.

El secreto compartido alimenta **AES-256-GCM** para cifrar el vector de intención.

## ✋ Handshake

Ver [`docs/handshake_protocol.md`](docs/handshake_protocol.md): negociación del modelo de embeddings, dimensión del vector, parámetros Kyber y firma del hash.

## ✅ Integridad

Cada mensaje incluye `SHA-256(vector_bytes || metadata)` cifrado junto al payload. El receptor reconstruye → recalcula hash del _roundtrip_ → compara similitud coseno entre el vector original recibido y el vector del texto reconstruido (umbral configurable, p.ej. ≥ 0.92).
