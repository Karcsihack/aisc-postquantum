/* ============================================================
   QSS · Quantum Semantic Sync — UI logic
   ============================================================ */

const $ = (sel) => document.querySelector(sel);

/* ============================================================
   i18n  ·  Español (España) + English
   ============================================================ */
const I18N = {
  es: {
    /* header */
    tagline: "post-cuántico · semántico · sigiloso",
    online:  "En línea",
    /* privacy */
    privacy_monitor: "Monitor de privacidad",
    on_device_ner:   "en local · NER",
    privacy_empty:   "Sin datos aún. Arrastra un archivo al vórtice.",
    /* quantum */
    quantum_status:  "Estado cuántico",
    active_secure:   "Activo y seguro",
    /* efficiency */
    efficiency_hub:    "Centro de eficiencia",
    original:          "Original",
    seed_sent:         "Semilla enviada",
    compression_ratio: "Tasa de compresión",
    /* center */
    semantic_vortex:   "Vórtice semántico",
    vortex_sub:        "Suelta cualquier documento — se disuelve en una semilla cuántica.",
    drop_file_here:    "suelta · archivo · aquí",
    choose_file:       "Elegir archivo",
    send_text:         "Enviar texto…",
    search_seeds:      "Buscar semillas",
    composer_label_ph: "Etiqueta (p. ej.: Contrato_Acero)",
    composer_text_ph:  "Pega aquí el texto del documento…",
    cancel:            "Cancelar",
    sync_into_vortex:  "Sincronizar al vórtice",
    search_ph:         "¿Qué acordamos sobre…?",
    /* feed */
    decision_thread: "Hilo de decisiones",
    ai_summarized:   "resumido por IA",
    feed_empty:      "Sin decisiones aún.",
    /* runtime */
    searching:        "Buscando…",
    no_results:       "Sin resultados.",
    error_prefix:     "Error: ",
    /* privacy chip labels */
    p_DNI_ES: "DNI/IDs protegidos",
    p_NIE_ES: "NIE protegidos",
    p_CARD:   "Tarjetas enmascaradas",
    p_IBAN:   "Cuentas bancarias enmascaradas",
    p_EMAIL:  "Correos enmascarados",
    p_PHONE:  "Teléfonos enmascarados",
    p_AMOUNT: "Importes ofuscados",
    p_NER_PER:    "Personas ofuscadas",
    p_NER_PERSON: "Personas ofuscadas",
    p_NER_ORG:    "Organizaciones ofuscadas",
    p_NER_LOC:    "Ubicaciones ofuscadas",
    p_NER_GPE:    "Entidades geo. ofuscadas",
    p_NER_MONEY:  "Cantidades ofuscadas",
    /* intents (lo que llega del servidor en EN) */
    "intent_Invoice / Payment":   "Factura / Pago",
    "intent_Contract draft":      "Borrador de contrato",
    "intent_Audit / Incident":    "Auditoría / Incidente",
    "intent_Investment proposal": "Propuesta de inversión",
    "intent_Internal memo":       "Memorándum interno",
    "intent_Generic message":     "Mensaje genérico",
    /* decision pills */
    "dec_Verified":               "Verificado",
    "dec_Awaiting authorization": "Pendiente de autorización",
    "dec_Action required":        "Acción requerida",
    "dec_Pending review":         "Pendiente de revisión",
    "dec_Acknowledged":           "Confirmado",
    "dec_Logged":                 "Registrado",
  },
  en: {
    tagline: "post-quantum · semantic · stealth",
    online:  "Online",
    privacy_monitor: "Privacy Monitor",
    on_device_ner:   "on-device · NER",
    privacy_empty:   "No data yet. Drop a file into the vortex.",
    quantum_status:  "Quantum status",
    active_secure:   "Active & Secure",
    efficiency_hub:    "Efficiency Hub",
    original:          "Original",
    seed_sent:         "Seed sent",
    compression_ratio: "Compression ratio",
    semantic_vortex:   "Semantic Vortex",
    vortex_sub:        "Drop any document — it dissolves into a quantum seed.",
    drop_file_here:    "drop · file · here",
    choose_file:       "Choose file",
    send_text:         "Send text…",
    search_seeds:      "Search seeds",
    composer_label_ph: "Label (e.g.: Steel_Contract)",
    composer_text_ph:  "Paste the document text here…",
    cancel:            "Cancel",
    sync_into_vortex:  "Sync into vortex",
    search_ph:         "What did we agree on…?",
    decision_thread: "Decision Thread",
    ai_summarized:   "AI-summarized",
    feed_empty:      "No decisions yet.",
    searching:        "Searching…",
    no_results:       "No results.",
    error_prefix:     "Error: ",
    p_DNI_ES: "DNI/IDs protected",
    p_NIE_ES: "NIE protected",
    p_CARD:   "Card numbers masked",
    p_IBAN:   "Bank accounts masked",
    p_EMAIL:  "Emails masked",
    p_PHONE:  "Phones masked",
    p_AMOUNT: "Contract values obfuscated",
    p_NER_PER:    "Persons obfuscated",
    p_NER_PERSON: "Persons obfuscated",
    p_NER_ORG:    "Organizations obfuscated",
    p_NER_LOC:    "Locations obfuscated",
    p_NER_GPE:    "Geo entities obfuscated",
    p_NER_MONEY:  "Money obfuscated",
    "intent_Invoice / Payment":   "Invoice / Payment",
    "intent_Contract draft":      "Contract draft",
    "intent_Audit / Incident":    "Audit / Incident",
    "intent_Investment proposal": "Investment proposal",
    "intent_Internal memo":       "Internal memo",
    "intent_Generic message":     "Generic message",
    "dec_Verified":               "Verified",
    "dec_Awaiting authorization": "Awaiting authorization",
    "dec_Action required":        "Action required",
    "dec_Pending review":         "Pending review",
    "dec_Acknowledged":           "Acknowledged",
    "dec_Logged":                 "Logged",
  },
};

let LANG = (() => {
  const saved = localStorage.getItem("qss_lang");
  if (saved === "es" || saved === "en") return saved;
  return (navigator.language || "es").toLowerCase().startsWith("en") ? "en" : "es";
})();

const t = (key) => (I18N[LANG] && I18N[LANG][key]) || (I18N.en && I18N.en[key]) || key;

function applyI18n() {
  document.documentElement.lang = (LANG === "es") ? "es-ES" : "en";
  document.querySelectorAll("[data-i18n]").forEach(el => {
    const k = el.getAttribute("data-i18n");
    el.textContent = t(k);
  });
  document.querySelectorAll("[data-i18n-placeholder]").forEach(el => {
    const k = el.getAttribute("data-i18n-placeholder");
    el.setAttribute("placeholder", t(k));
  });
  document.querySelectorAll(".lang-btn").forEach(b => {
    b.classList.toggle("active", b.getAttribute("data-lang") === LANG);
  });
}

function setLang(lang) {
  if (lang !== "es" && lang !== "en") return;
  LANG = lang;
  localStorage.setItem("qss_lang", lang);
  applyI18n();
  // refrescar partes dinámicas con el idioma nuevo
  refreshState();
  refreshFeed();
}


/* ---------- helpers ---------- */
const fmtBytes = (b) => {
  if (b < 1024) return `${b} B`;
  if (b < 1024 * 1024) return `${(b / 1024).toFixed(2)} KB`;
  return `${(b / 1048576).toFixed(2)} MB`;
};

const PILL = {
  "Verified":              "pill-verified",
  "Awaiting authorization":"pill-pending",
  "Action required":       "pill-action",
  "Pending review":        "pill-pending",
  "Acknowledged":          "pill-ack",
  "Logged":                "pill-ack",
};
const tDecision = (d) => t("dec_" + d);
const tIntent   = (i) => t("intent_" + i);

/* ---------- starfield background ---------- */
(function stars() {
  const c = $("#bg-stars");
  const ctx = c.getContext("2d");
  const resize = () => { c.width = innerWidth; c.height = innerHeight; };
  resize(); addEventListener("resize", resize);
  const stars = Array.from({length: 90}, () => ({
    x: Math.random()*innerWidth, y: Math.random()*innerHeight,
    r: Math.random()*1.4 + .2, a: Math.random(), va: Math.random()*0.02 + 0.005,
  }));
  (function tick() {
    ctx.clearRect(0,0,c.width,c.height);
    for (const s of stars) {
      s.a += s.va;
      const a = Math.abs(Math.sin(s.a));
      ctx.fillStyle = `rgba(180, 220, 255, ${0.15 + a*0.5})`;
      ctx.beginPath(); ctx.arc(s.x, s.y, s.r, 0, Math.PI*2); ctx.fill();
    }
    requestAnimationFrame(tick);
  })();
})();

/* ---------- vortex particle canvas ---------- */
const vortexEl = $("#vortex");
const pCanvas = $("#particles");
const pCtx = pCanvas.getContext("2d");
function resizeParticles() {
  const r = vortexEl.getBoundingClientRect();
  pCanvas.width = r.width; pCanvas.height = r.height;
}
resizeParticles(); addEventListener("resize", resizeParticles);

const particles = [];
function emitParticles(n=120) {
  const r = pCanvas.width / 2;
  for (let i=0; i<n; i++) {
    const ang = Math.random() * Math.PI * 2;
    const dist = r * (0.85 + Math.random()*0.15);
    particles.push({
      x: r + Math.cos(ang)*dist, y: r + Math.sin(ang)*dist,
      tx: r, ty: r,
      life: 60 + Math.random()*40,
      glyph: Math.random() < 0.5
        ? (Math.random()<.5 ? "0":"1")
        : "▮▯◇◆∇∞⟨⟩".charAt(Math.floor(Math.random()*8)),
      hue: 180 + Math.random()*60,
    });
  }
}
(function pTick() {
  pCtx.clearRect(0,0,pCanvas.width,pCanvas.height);
  for (let i=particles.length-1; i>=0; i--) {
    const p = particles[i];
    p.x += (p.tx - p.x) * 0.06;
    p.y += (p.ty - p.y) * 0.06;
    p.life--;
    pCtx.fillStyle = `hsla(${p.hue},90%,70%,${Math.max(0,p.life/100)})`;
    pCtx.font = "12px 'JetBrains Mono', monospace";
    pCtx.fillText(p.glyph, p.x, p.y);
    if (p.life <= 0) particles.splice(i,1);
  }
  requestAnimationFrame(pTick);
})();

/* ---------- shred animation ---------- */
function spawnShred(name) {
  const r = vortexEl.getBoundingClientRect();
  const el = document.createElement("div");
  el.className = "shred";
  el.textContent = name.length > 14 ? name.slice(0,14)+"…" : name;
  el.style.left = (r.left + r.width/2 - 100) + "px";
  el.style.top  = (r.top  + r.height/2 - 120) + "px";
  document.body.appendChild(el);
  setTimeout(()=> el.remove(), 1200);
  emitParticles(180);
}

/* ---------- API ---------- */
async function api(path, opts={}) {
  const r = await fetch(path, opts);
  if (!r.ok) throw new Error((await r.json().catch(()=>({}))).error || r.statusText);
  return r.json();
}

async function refreshState() {
  try {
    const s = await api("/api/state");
    $("#hdr-model").textContent = "model: " + (s.model.id || "?").split("/").pop();
    $("#hdr-kem").textContent   = "kem: "   + (s.pqc.kem || "?");
    $("#kpi-original").textContent = fmtBytes(s.totals.original_bytes);
    $("#kpi-seed").textContent     = fmtBytes(s.totals.seed_bytes);
    $("#kpi-ratio").textContent    = (s.totals.ratio_pct || 0).toFixed(2) + " %";
    renderPrivacy(s.privacy_counters);
  } catch(e) { console.warn(e); }
}

function renderPrivacy(counters) {
  const ul = $("#privacy-list"); ul.innerHTML = "";
  const entries = Object.entries(counters);
  if (!entries.length) {
    ul.innerHTML = `<li class="text-slate-500 text-xs italic">${escapeHtml(t("privacy_empty"))}</li>`;
    return;
  }
  for (const [k,v] of entries.sort((a,b)=>b[1]-a[1])) {
    const li = document.createElement("li");
    li.className = "priv-chip";
    const label = t("p_" + k);
    li.innerHTML = `<span class="dot"></span><span>${v} · ${escapeHtml(label === ("p_"+k) ? k : label)}</span>`;
    ul.appendChild(li);
  }
}

async function refreshFeed() {
  try {
    const items = await api("/api/feed");
    const ul = $("#feed"); ul.innerHTML = "";
    if (!items.length) {
      ul.innerHTML = `<li class="text-slate-500 text-xs italic">${escapeHtml(t("feed_empty"))}</li>`;
      return;
    }
    for (const it of items) {
      const li = document.createElement("li");
      li.className = "feed-item";
      const pill = PILL[it.decision] || "pill-ack";
      li.innerHTML = `
        <div class="flex items-start justify-between gap-2">
          <p class="text-sm font-semibold truncate">${escapeHtml(it.label)}</p>
          <span class="pill ${pill}">${escapeHtml(tDecision(it.decision))}</span>
        </div>
        <p class="text-xs text-slate-300 mt-1">${escapeHtml(tIntent(it.intent))} · sim ${it.similarity}</p>
        <p class="text-[11px] text-slate-400 mt-1 line-clamp-2">${escapeHtml(it.summary)}</p>
        <p class="text-[10px] text-slate-500 mt-2 font-mono">
          ${fmtBytes(it.original_bytes)} → ${fmtBytes(it.seed_bytes)}
          · −${it.saving_pct}% ${it.dedup ? "· DEDUP" : ""}
        </p>`;
      ul.appendChild(li);
    }
  } catch(e) { console.warn(e); }
}

function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, c => ({
    "&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"
  })[c]);
}

/* ---------- ingest ---------- */
async function ingestFile(file) {
  spawnShred(file.name);
  const fd = new FormData();
  fd.append("file", file);
  try {
    await api("/api/ingest", { method: "POST", body: fd });
    await Promise.all([refreshFeed(), refreshState()]);
  } catch(e) { alert(t("error_prefix") + e.message); }
}

async function ingestText(label, text) {
  spawnShred(label || "text");
  try {
    await api("/api/ingest", {
      method: "POST",
      headers: {"Content-Type":"application/json"},
      body: JSON.stringify({label, text}),
    });
    await Promise.all([refreshFeed(), refreshState()]);
  } catch(e) { alert(t("error_prefix") + e.message); }
}

/* ---------- search ---------- */
async function doSearch(q) {
  if (!q.trim()) return;
  const ul = $("#search-results"); ul.innerHTML = `<li class="text-slate-500 text-xs">${escapeHtml(t("searching"))}</li>`;
  try {
    const hits = await api("/api/search", {
      method: "POST",
      headers: {"Content-Type":"application/json"},
      body: JSON.stringify({q}),
    });
    ul.innerHTML = "";
    if (!hits.length) {
      ul.innerHTML = `<li class="text-slate-500 text-xs">${escapeHtml(t("no_results"))}</li>`;
      return;
    }
    for (const h of hits) {
      const li = document.createElement("li");
      li.className = "feed-item";
      li.innerHTML = `
        <div class="flex justify-between items-center">
          <span class="font-semibold">${escapeHtml(h.etiqueta)}</span>
          <span class="text-cyanglow font-mono">${h.similarity}</span>
        </div>
        <p class="text-[11px] text-slate-400 mt-1">id #${h.id} · tags: ${h.tags.join(", ") || "—"}</p>`;
      ul.appendChild(li);
    }
  } catch(e) { ul.innerHTML = '<li class="text-red-300 text-xs">'+e.message+'</li>'; }
}

/* ---------- wiring ---------- */
const fileInput = $("#file-input");
$("#btn-pick").onclick = () => fileInput.click();
fileInput.onchange = (e) => { if (e.target.files[0]) ingestFile(e.target.files[0]); };

["dragenter","dragover"].forEach(ev =>
  vortexEl.addEventListener(ev, e => { e.preventDefault(); vortexEl.classList.add("dragover"); }));
["dragleave","drop"].forEach(ev =>
  vortexEl.addEventListener(ev, e => { e.preventDefault(); vortexEl.classList.remove("dragover"); }));
vortexEl.addEventListener("drop", e => {
  const f = e.dataTransfer.files[0];
  if (f) ingestFile(f);
});

$("#btn-text").onclick = () => {
  $("#composer").classList.toggle("hidden");
  $("#searchbox").classList.add("hidden");
};
$("#btn-search").onclick = () => {
  $("#searchbox").classList.toggle("hidden");
  $("#composer").classList.add("hidden");
};
$("#composer-cancel").onclick = () => $("#composer").classList.add("hidden");
$("#composer-send").onclick = () => {
  const label = $("#composer-label").value.trim() || "mensaje";
  const text  = $("#composer-text").value.trim();
  if (!text) return;
  ingestText(label, text);
  $("#composer-text").value = "";
  $("#composer").classList.add("hidden");
};
$("#search-q").addEventListener("keydown", e => {
  if (e.key === "Enter") doSearch(e.target.value);
});

/* language switch */
document.querySelectorAll(".lang-btn").forEach(b => {
  b.addEventListener("click", () => setLang(b.getAttribute("data-lang")));
});
applyI18n();

/* polling */
refreshState();
refreshFeed();
setInterval(refreshState, 4000);
setInterval(refreshFeed, 4000);

/* partículas ambientales suaves */
setInterval(() => emitParticles(8), 220);
