# Stealth Quantum Sync (SQS) — Protocolo de Ruido Blanco

> Transporte sigiloso para AISC. Hace que un mensaje cifrado PQC sea **indistinguible de tráfico de red basura** ante un observador pasivo.

## Objetivos

| Propiedad                      | Cómo se logra                                                                                                                                    |
| ------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------ |
| Indistinguibilidad estadística | XOR-keystream (SHAKE-256) sobre el payload + paquetes `CHAFF` aleatorios + tamaños Poisson + jitter pseudo-aleatorio.                            |
| Sin handshake público          | `Silent Handshake`: clave de sesión = `HMAC(psk, hardware_id ‖ time_window)`. La PSK se intercambia **fuera de banda** (USB, QR, sobre lacrado). |
| Anti-replay                    | Ventanas de tiempo (30 s) + nonce de 16 B por sesión, validadas con `±1` de drift.                                                               |
| Anti-tampering                 | `HMAC-SHA256` final sobre el payload claro (`END frame`).                                                                                        |
| Resistencia al reordenamiento  | Cada `DATA` frame lleva un índice cifrado de 4 B. Los `CHAFF` no llevan nada útil.                                                               |

## Tramas

```
[1B type][2B BE len][len B body]

type = 0x00 → CHAFF  (descartar)
type = 0x01 → DATA   (body = idx⊕ks_idx ‖ payload_chunk⊕ks)
type = 0x02 → END    (body = HMAC-SHA256(key, "SQS|" ‖ nonce ‖ payload))
```

El primer `DATA` de la sesión es **especial** y transporta:

```
[8B BE: time_window][16B: nonce]
```

Ningún byte de la PSK ni del `hardware_id` viaja jamás.

## Flujo

```
Emisor                                   Receptor
──────                                   ────────
key, w = HMAC(psk, hwid‖w)
nonce = random(16)

payload  = WirePacket PQC  (ya cifrado AES-GCM)
cipher   = payload ⊕ SHAKE256(key‖nonce)
chunks   = split_variable(cipher, Poisson(48))
chaff    = random_bytes_packets()
shuffle(chunks ∪ chaff)

DATA(window, nonce)  ───────────────►
DATA(idx⊕ks, c0)     ───────────────►
CHAFF(...)           ───────────────►   ignora
DATA(idx⊕ks, c2)     ───────────────►
DATA(idx⊕ks, c1)     ───────────────►   reordena por idx
…                                       payload = cipher ⊕ ks
END(HMAC)            ───────────────►   verifica HMAC → entrega
```

## Defensa en profundidad

SQS **no reemplaza** la criptografía PQC; la oculta. La pila completa queda:

```
┌────────────────────────────────────────────┐
│ Aplicación: WirePacket (Kyber + AES-GCM)   │  ← seguridad real
├────────────────────────────────────────────┤
│ Transporte SQS (XOR-stream + chaff)        │  ← ofuscación
├────────────────────────────────────────────┤
│ TCP/IP                                      │
└────────────────────────────────────────────┘
```

Si un atacante **descifrara** SQS (XOR no es seguro por sí solo), aún se enfrenta a Kyber + AES-256-GCM. SQS solo busca evitar **fingerprinting** y análisis de patrones.

## Limitaciones honestas

- TCP per se ya filtra el "ruido" — un atacante con visibilidad de red **sabe que hay una conversación**, solo no la entiende. Para verdadera ocultación de existencia hay que envolverlo en QUIC/HTTPS o "domain fronting".
- El `time_window` de 30 s requiere relojes razonablemente sincronizados (NTP).
- La PSK debe rotarse: si se compromete el `id-file`, todas las sesiones pasadas grabadas pueden re-derivarse.

## Uso

```powershell
# Servidor (terminal 1)
python -m aisc.stealth_transport serve --port 9999

# Cliente (terminal 2)  — usa el mismo sqs_identity.bin generado
python -m aisc.stealth_transport send --port 9999 --data "mensaje secreto"
```

Demo end-to-end (cliente + servidor + AISC PQC en un mismo proceso):

```powershell
python sqs_demo.py
```
