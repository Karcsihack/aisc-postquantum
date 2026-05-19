# Protocolo de Handshake AISC/1.0

Define cómo dos agentes acuerdan los parámetros antes de transmitir vectores semánticos.

## Mensajes

| #   | Origen   | Destino  | Contenido                                     |
| --- | -------- | -------- | --------------------------------------------- |
| 1   | Sender   | Receiver | `HELLO` (versión protocolo, capacidades)      |
| 2   | Receiver | Sender   | `HELLO_ACK` + `pk_pqc` (clave pública Kyber)  |
| 3   | Sender   | Receiver | `SESSION_OPEN` = (`kem_ct`, `params`, `HMAC`) |
| 4   | Receiver | Sender   | `SESSION_READY` (opcional, ack)               |

## Parámetros negociados (`SessionParams`)

```json
{
  "protocol": "AISC/1.0",
  "model_id": "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
  "dim": 384,
  "kem_name": "Kyber768 (pqcrypto)",
  "aead": "AES-256-GCM",
  "nonce_handshake": "<hex 32 chars>"
}
```

## Derivación de claves

```
ss        = KEM.decapsulate(kem_ct, sk)        # 32 bytes
auth_tag  = HMAC-SHA256(ss, params_json)
aead_key  = ss[:32]                             # se usa como AES-256-GCM key
```

## Reglas de seguridad

1. `model_id` y `dim` deben coincidir exactamente; si no, abortar.
2. `nonce_handshake` no debe repetirse — se valida en una caché LRU.
3. El `auth_tag` se verifica con `hmac.compare_digest` (tiempo constante).
4. Cualquier fallo en la verificación HMAC ⇒ se descarta la sesión y se loguea
   con el `sender_id` para detección de tampering.

## Rotación

- La sesión es **efímera por mensaje** en este prototipo (KEM por envío).
- Para alto volumen: usar el `ss` como semilla de un KDF (HKDF-SHA256) y
  derivar sub-claves por mensaje, rotando cada N envíos o T segundos.
