# QSS · AISC — Roadmap de producto

> Estado actual (28-abr-2026): **TRL 3-4**. Prototipo funcional con UI bilingüe (ES/EN), pipeline AISC end-to-end (Privacy → Compresión → Integridad → KEM → AEAD → Almacén → Reconstructor), Decision Thread y búsqueda semántica operativos en `http://127.0.0.1:5050`.

---

## 0 · Punto de partida (lo que YA tienes — no rehacer)

- `aisc/privacy_engine.py` — NER on-device (spaCy `es_core_news_sm`) + regex para DNI/NIE/IBAN/CARD/EMAIL/PHONE/AMOUNT, con troceo automático para textos >1 M chars.
- `aisc/semantic_compressor.py` — embeddings `paraphrase-multilingual-MiniLM-L12-v2` (384-D float16).
- `aisc/integrity.py` — SHA-256 + envelope autenticado.
- `aisc/handshake.py` + `aisc/pqc_channel.py` — KEM tipo Kyber (LWE didáctico, fallback a Kyber768 real si `pqcrypto` está) + AES-256-GCM.
- `aisc/almacen.py` — vector DB SQLite (BLOB float32) con dedup SHA + cosine, cifrado en reposo opcional, thread-safe.
- `aisc/reconstructor.py` — kNN sobre 10 plantillas business → intent + decisión.
- `aisc/stealth_transport.py` — túnel SHAKE-256 + chaff + ventanas TOTP.
- `aisc/ui_server.py` + `ui/` — Flask + UI glassmorphism con vortex, Privacy Monitor, Decision Thread, Efficiency Hub, switch ES/EN.

---

## Estrategia general

Tres frentes en paralelo, cada uno alimenta al siguiente:

```
Landing pública gratis ──► App de escritorio (de pago) ──► SaaS Pro de equipo
   (validación)                (margen alto)                  (MRR + B2B)
```

---

## FASE 1 · VALIDACIÓN (semanas 1–2)

**Objetivo**: medir si hay demanda **antes** de construir más.

### 1.1 Landing pública `privshield.es` (o nombre que elijas)

- [ ] Página estática (HTML + Tailwind, reutilizando `ui/styles.css`).
- [ ] Demo en vivo del **PrivacyEngine**: textarea → botón "Anonimizar" → muestra texto saneado + chips de hallazgos.
- [ ] Procesamiento **en el cliente** (`@xenova/transformers` ONNX) — argumento "tu texto nunca sale de tu navegador".
- [ ] Formulario waitlist (Resend o Formspree gratis).
- [ ] CTA secundario: "Descarga la versión completa (beta)".
- [ ] Despliegue Cloudflare Pages (gratis).
- [ ] Dominio `.es` (~10 €/año).

### 1.2 Endpoint público `/api/scan`

- [ ] Aislar `PrivacyEngine` en un microservicio FastAPI.
- [ ] Rate-limit con `slowapi` (50 req/h por IP).
- [ ] CORS permisivo para la landing.
- [ ] Despliegue Fly.io free tier.

### 1.3 Ejecutable Windows v0 con PyInstaller

- [ ] `pyinstaller --onefile --windowed --add-data "ui;ui" --collect-all sentence_transformers --collect-all torch qss_panel.py`
- [ ] Modelo descargable en primer arranque (no embeber → exe pasa de 1 GB a ~80 MB).
- [ ] Botón único: arranca server + abre navegador.
- [ ] Subir `QSS-Setup.exe` a la landing como descarga gratuita.

### 1.4 Lanzamiento blando

- [ ] Show HN: _"Show HN: PrivShield — anonymize text on-device before pasting into ChatGPT"_.
- [ ] Post en r/SideProject, r/cybersecurity, r/Spain.
- [ ] LinkedIn ES + Twitter/X.
- [ ] Listing en Product Hunt para el lanzamiento de la fase 2.

**Métricas de éxito FASE 1** (sin gastar en ads):

- ≥500 visitas/semana.
- ≥200 saneos en la demo.
- ≥50 emails en waitlist.
- ≥20 descargas del exe.

> Si no se alcanzan, **NO seguir a fase 2**: pivotar mensaje/segmento.

---

## FASE 2 · APP DE ESCRITORIO (semanas 3–8)

**Objetivo**: producto vendible 49 € one-shot / 9 €/mes.

### 2.1 Migración a Tauri + Python sidecar (recomendado)

- [ ] Crear scaffold Tauri (`pnpm create tauri-app`).
- [ ] Embeber `ui/` actual como frontend.
- [ ] Backend Python empaquetado con PyInstaller como sidecar.
- [ ] `tauri.conf.json` con auto-update endpoint.
- [ ] Bundlers: `.msi` Windows, `.dmg` macOS, `.AppImage` Linux.

### 2.2 Code signing

- [ ] Certificado Sectigo o SSL.com (~200–400 €/año).
- [ ] Notarización Apple (99 €/año).
- [ ] Firma + timestamp en CI (GitHub Actions).

### 2.3 Funcionalidad pro

- [ ] Ingesta real de PDF (PyMuPDF), DOCX (python-docx), EML, MD.
- [ ] Carpeta vigilada: arrastra una carpeta y se indexa en background.
- [ ] Búsqueda híbrida: BM25 (texto plano) + cosine (vectores).
- [ ] Exportar bóveda cifrada a `.qss` portable.
- [ ] Mejorar NER: subir a `es_core_news_md` o `es_core_news_lg` + reglas para CIF, NSS, matrícula, número colegiado.

### 2.4 Licencias y pago

- [ ] Stripe + Lemonsqueezy (alternativa más fácil para indie / IVA EU automático).
- [ ] Server de licencias minimalista (Cloudflare Workers + KV).
- [ ] Activación offline con clave firmada Ed25519.
- [ ] Trial 14 días.

### 2.5 Distribución

- [ ] Sitio + descarga directa.
- [ ] Microsoft Store + Mac App Store (más confianza).
- [ ] Winget / Homebrew tap.
- [ ] Listing en AlternativeTo, Slant.

### 2.6 Lanzamiento Product Hunt

- [ ] Vídeo 60-90 s del vortex en acción.
- [ ] Hunter previo identificado.
- [ ] Día de lanzamiento: jueves.
- [ ] Cupón -30% primeras 100 ventas.

**Métricas de éxito FASE 2** (90 días tras lanzamiento):

- ≥30 ventas one-shot o ≥50 suscripciones activas.
- ≥4.0 ★ media en valoraciones.
- Churn mensual <8%.

---

## FASE 3 · SAAS PRO B2B (semanas 9–20)

**Objetivo**: MRR predecible 1–10 k €/mes con cuentas de equipo.

### 3.1 Stack productivo

- [ ] Migrar Flask → **FastAPI** + Uvicorn + Gunicorn workers.
- [ ] **Postgres + pgvector** en Supabase/Neon (sustituye SQLite).
- [ ] Redis (Upstash) para rate-limit, sesiones y cola.
- [ ] R2/S3 (Cloudflare) para ficheros cifrados por tenant key.
- [ ] Workers asíncronos (Arq o RQ) para ingesta pesada.

### 3.2 Multi-tenant + Auth

- [ ] `tenant_id` + `user_id` en todas las tablas.
- [ ] Supabase Auth o `fastapi-users` (email + password + magic link + OAuth Google/Microsoft).
- [ ] Roles: owner / admin / member / read-only.
- [ ] SSO SAML/OIDC para enterprise (más adelante).

### 3.3 Pagos y planes

- [ ] Stripe Checkout + Customer Portal + webhooks.
- [ ] Planes:
  - **Free** — 100 docs, 1 usuario.
  - **Pro** 19 €/mes — 10 k docs, 5 usuarios.
  - **Business** 99 €/mes — ilimitado, 25 usuarios, audit log, SSO.
  - **Enterprise** desde 2 500 €/año — on-prem, SLA, DPO support.
- [ ] Uso medido (docs ingeridos, búsquedas) con quotas duras.

### 3.4 Compliance

- [ ] Política de privacidad + términos + cookies (iubenda ~9 €/mes).
- [ ] Plantilla DPA firmable.
- [ ] Registro de actividades de tratamiento (GDPR Art. 30).
- [ ] Proveedor europeo (Hetzner / Scaleway > AWS US).
- [ ] Sentry self-hosted o europeo para no enviar PII fuera UE.

### 3.5 Observabilidad

- [ ] Sentry (errores).
- [ ] Plausible / Umami (analítica sin cookies).
- [ ] Logs estructurados → Grafana Loki o Better Stack.
- [ ] Healthchecks + uptime (Better Stack o uptime-kuma).

### 3.6 Diferenciación técnica

- [ ] **Embeddings on-device en navegador** con `@xenova/transformers` → el server solo recibe vectores anonimizados.
- [ ] Activar **Kyber768 real** (`pqcrypto`) en planes Business+.
- [ ] Audit log inmutable firmado (hash chain).
- [ ] Connectors: Gmail, Outlook, Drive, Notion, Slack (uno por trimestre).

**Métricas de éxito FASE 3** (a 6 meses post-lanzamiento):

- 100 cuentas de pago.
- 3 000 € MRR.
- Churn <5%/mes.
- NPS ≥40.

---

## FASE 4 · ESCALA Y B2B GRANDE (mes 6+)

**Objetivo**: tickets 5–50 k €/año, sector regulado.

### 4.1 Productización empresarial

- [ ] Versión **on-prem / air-gapped** (Docker Compose + Helm chart).
- [ ] Soporte AD/LDAP, SAML SSO, SCIM.
- [ ] Audit log exportable a SIEM (Splunk, Elastic).
- [ ] Política de retención y borrado seguro.
- [ ] Integración con HSM / KMS corporativo.

### 4.2 Certificaciones

- [ ] **ENS Medio** (España) — abre puerta a sector público.
- [ ] **ISO 27001** (~6-12 meses, ~10-30 k €).
- [ ] **SOC 2 Tipo II** (mercado anglo).
- [ ] CCN-STIC compliance para clientes con CCN-CERT.

### 4.3 Investigación / posicionamiento

- [ ] Paper en **JNIC 2026** (categoría demos) — tracción académica.
- [ ] Paper en **RECSI** sobre el módulo stealth transport.
- [ ] Colaboración con IMDEA Software o CSIC-ITEFI.
- [ ] Charla en **RootedCON** o **Mundo Hacker**.

### 4.4 Funding

- [ ] **CDTI Neotec** (hasta 250 k € a fondo perdido para deep-tech).
- [ ] **ENISA** préstamo participativo (75–300 k € sin equity).
- [ ] **EIC Accelerator** (UE, hasta 2.5 M € + equity).
- [ ] **Wayra Telefónica** (vehículo natural por el ángulo cuántico).
- [ ] **K Fund / JME / Seaya** seed deep-tech (después de CDTI).

### 4.5 Ventas B2B

- [ ] Pilotos pagados con: 1 banco, 1 telco, 1 bufete, 1 hospital privado.
- [ ] Comercial dedicado (mes 9+).
- [ ] Caso de éxito publicable por cliente.

---

## DEUDA TÉCNICA / CALIDAD (transversal)

- [ ] Tests unitarios cubriendo `privacy_engine`, `pqc_channel`, `almacen`, `handshake`.
- [ ] Tests E2E de la API con `httpx`.
- [ ] CI con GitHub Actions: lint (ruff) + tests + build.
- [ ] Pre-commit hooks (black, ruff, mypy).
- [ ] Documentación API auto-generada (FastAPI lo da gratis).
- [ ] Quitar marketing PQC del producto consumer (suena a humo); reservar para B2B regulado.
- [ ] Honestidad en README: KEM didáctico **no** apto para producción sin `pqcrypto`.
- [ ] Telemetría opt-in con métricas de uso anónimas.

---

## RIESGOS A VIGILAR

| Riesgo                                                   | Mitigación                                                            |
| -------------------------------------------------------- | --------------------------------------------------------------------- |
| Competencia consolidada (Private AI, Skyflow, Nightfall) | Diferenciar con on-device + precio + ES nativo                        |
| NER `_sm` poco preciso                                   | Subir a `_md`/`_lg` antes de cobrar; añadir reglas locales (CIF, NSS) |
| Coste GPU si crece volumen                               | Embeddings en navegador (WebGPU) por defecto                          |
| GDPR/RGPD                                                | Proveedor EU + DPA + DPO consultor por horas                          |
| Soporte come tiempo                                      | FAQ + bot de docs (RAG sobre tu propio almacén)                       |
| Falsa sensación de seguridad PQC                         | Kyber768 real (`pqcrypto`) en planes empresariales; disclaimer claro  |
| KEM didáctico publicado en abierto                       | Etiqueta `[didactic]` muy visible; auditoría externa antes de v1 prod |

---

## CHECKLIST INMEDIATO (próximos 7 días)

- [ ] Elegir nombre comercial y comprar dominio.
- [ ] Crear logo simple (Figma/Canva, ~2 h).
- [ ] Repositorio público en GitHub con README ES/EN + LICENSE (MIT o BSL).
- [ ] Vídeo de 60 s del panel actual (OBS Studio).
- [ ] Borrador del one-pager PDF (problema → arquitectura → demo → estado → pedida).
- [ ] Empaquetado PyInstaller del exe v0.
- [ ] Landing estática con waitlist desplegada.
- [ ] Show HN + post LinkedIn programado.

---

## DECISIONES PENDIENTES (las que tienes que tomar tú)

1. **Nombre comercial**: ¿QSS, PrivShield, VaultMind, AISC, otro?
2. **Modelo de monetización principal**: one-shot 49 €, suscripción 9 €/mes, freemium B2C, o B2B desde día 1.
3. **Posicionamiento**: ¿"anonimizador para usar IA seguro" (consumer) o "memoria post-cuántica para empresas" (enterprise)?
4. **Open source vs propietario**: BSL (open + comercial) suele ser el equilibrio para deep-tech indie.
5. **Solo o con co-fundador técnico/comercial**: SaaS B2B casi siempre necesita un perfil de ventas.

---

_Última actualización: 28-abr-2026_
