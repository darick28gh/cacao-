"use strict";

// Dirección del backend: ?api=http://host:puerto (prioridad) > window.CACAO_API de config.js
const API = (new URLSearchParams(location.search).get("api") || window.CACAO_API || "http://127.0.0.1:8800").replace(/\/$/, "");
const MAX_MB = 10;

const $ = (id) => document.getElementById(id);
const el = {
  estado: $("estado"), estadoTexto: $("estado-texto"), esc: $("escenario"), zona: $("zona"), elegir: $("elegir"),
  archivos: $("archivos"), progreso: $("progreso"), resultado: $("resultado"), rejilla: $("rejilla"), datos: $("modelo-datos"),
  nombre: $("nombre"), nueva: $("nueva"),
};
let sel = 0;            // índice de la foto que se muestra en el cuadro grande

const CLASES = ["bueno", "malo"];
const NOMBRE = { bueno: "Buena calidad externa", malo: "Mala calidad externa" };
const CORTA = { bueno: "Buena", malo: "Mala" };
const COLOR = { bueno: "#34c759", malo: "#ff453a" };
const ERRORES = {
  grano_no_encontrado: "Use un grano entero por foto, sobre un fondo claro y liso, con espacio alrededor.",
  formato_no_admitido: "Use fotos JPEG o PNG.",
  archivo_grande: `La foto supera ${MAX_MB} MB.`,
  imagen_ilegible: "No se pudo leer la foto.",
};

let modelo = null;      // metadatos del modelo (GET /calidad-externa/modelo)
let items = [];         // { nombre, url, j | error }
let etiquetas = null;   // { prueba_01: {clase: "bueno"}, ... }

const num = (x, d = 2) => Number(x).toLocaleString("es", { minimumFractionDigits: d, maximumFractionDigits: d });
const pct = (x) => `${Math.round(x * 100)} %`;

function nodo(tag, clase, texto) {
  const n = document.createElement(tag);
  if (clase) n.className = clase;
  if (texto !== undefined) n.textContent = texto;
  return n;
}
function icono(id) {
  const s = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  s.setAttribute("aria-hidden", "true");
  const u = document.createElementNS("http://www.w3.org/2000/svg", "use");
  u.setAttribute("href", "#" + id);
  s.append(u);
  return s;
}
let nAyudas = 0;
function ayuda(texto, etiqueta) {
  const id = "tip-q-" + ++nAyudas, c = nodo("span", "ayuda"), b = nodo("button", "info");
  b.type = "button"; b.setAttribute("aria-describedby", id); b.setAttribute("aria-label", etiqueta); b.append(icono("i-info"));
  const t = nodo("span", "tip", texto); t.id = id; t.setAttribute("role", "tooltip");
  c.append(b, t);
  return c;
}
function ponerEstado(e, texto) { el.estado.dataset.estado = e; el.estadoTexto.textContent = texto; }

// ---------------------------------------------------------------- conexión
async function iniciar() {
  ponerEstado("espera", "Conectando…");
  try {
    const s = await (await fetch(API + "/salud", { cache: "no-store" })).json();
    if (s.estado !== "ok") throw new Error();
    modelo = await (await fetch(API + "/calidad-externa/modelo")).json();
    ponerEstado("ok", "Listo");
    mostrarModelo();
  } catch { ponerEstado("error", "Sin conexión · Reintentar"); }
}
function mostrarModelo() {
  const p = modelo.prueba_por_grupos, a = modelo.fotos_apartadas;
  const filas = [
    ["Versión", modelo.version], ["Datos", modelo.dataset],
    ["Desarrollo", `${modelo.fotos_desarrollo} fotos, ${modelo.grupos} grupos de casi-duplicados`],
    ["Prueba por grupos", `${p.fotos} fotos: macro-F1 ${num(p.macro_f1)} [${num(p.ic95[0])}; ${num(p.ic95[1])}] (azar ${num(modelo.azar_macro_f1)})`],
    ["Fotos apartadas", `${a.aciertos} de ${a.fotos} acertadas`],
  ];
  el.datos.replaceChildren();
  for (const [k, x] of filas) el.datos.append(nodo("dt", "", k), nodo("dd", "", String(x)));
}

// ---------------------------------------------------------------- subida
el.elegir.addEventListener("click", (e) => { e.stopPropagation(); el.archivos.click(); });
el.zona.addEventListener("click", () => { if (el.esc.dataset.fase === "inicio") el.archivos.click(); });
el.nueva.addEventListener("click", () => el.archivos.click());
el.archivos.addEventListener("change", () => { procesar([...el.archivos.files]); el.archivos.value = ""; });
for (const ev of ["dragenter", "dragover"]) el.zona.addEventListener(ev, (e) => { e.preventDefault(); el.zona.classList.add("arrastrando"); });
for (const ev of ["dragleave", "drop"]) el.zona.addEventListener(ev, (e) => { e.preventDefault(); el.zona.classList.remove("arrastrando"); });
el.zona.addEventListener("drop", (e) => procesar([...e.dataTransfer.files]));
for (const ev of ["dragover", "drop"]) window.addEventListener(ev, (e) => e.preventDefault());
el.estado.addEventListener("click", () => { if (el.estado.dataset.estado === "error") iniciar(); });

async function procesar(archivos) {
  archivos = archivos.filter((f) => /^image\/(jpeg|png)$/.test(f.type)).sort((a, b) => a.name.localeCompare(b.name, "es", { numeric: true }));
  el.progreso.hidden = false;
  if (!archivos.length) { el.progreso.textContent = "Elija fotos JPEG o PNG."; return; }
  items.forEach((i) => i.url && URL.revokeObjectURL(i.url));
  items = []; etiquetas = null; sel = 0;
  el.resultado.hidden = true; el.rejilla.hidden = true;
  el.esc.dataset.fase = "cargando";
  for (let i = 0; i < archivos.length; i++) {
    const f = archivos[i], nombre = f.name.replace(/\.[^.]+$/, "");
    el.progreso.textContent = `Analizando ${i + 1} de ${archivos.length}…`;
    const url = URL.createObjectURL(f);       // foto original, para mostrarla en el cuadro grande
    if (f.size > MAX_MB * 1024 * 1024) { items.push({ nombre, url, error: ERRORES.archivo_grande }); continue; }
    const form = new FormData(); form.append("archivo", f);
    try {
      const resp = await fetch(API + "/calidad-externa", { method: "POST", body: form });
      const j = await resp.json().catch(() => ({}));
      items.push(resp.ok ? { nombre, url, j } : { nombre, url, error: ERRORES[j.error] || j.detalle || `Error ${resp.status}`, detalle: j.detalle });
    } catch {
      items.push({ nombre, url, error: "No se pudo conectar con el servicio." });
      ponerEstado("error", "Sin conexión · Reintentar");
      break;
    }
  }
  el.progreso.hidden = true;
  el.esc.dataset.fase = "resultado";
  pintar();
}

// ---------------------------------------------------------------- resultado
function barra(clase, derecha, fraccion) {
  const fila = nodo("li", "puntaje"), cab = nodo("div", "puntaje-cab"), izq = nodo("span", "nom-cat"), punto = nodo("span", "punto-cat");
  punto.style.background = COLOR[clase];
  izq.append(punto, NOMBRE[clase]);
  cab.append(izq, nodo("span", "num", derecha));
  const pista = nodo("div", "pista"), rel = nodo("div", "relleno");
  rel.style.setProperty("--c", COLOR[clase]);
  rel.style.clipPath = `inset(0 ${100 - fraccion * 100}% 0 0 round 3px)`;
  rel.style.transition = "none";
  pista.append(rel);
  fila.append(cab, pista);
  return fila;
}

function insignia() {
  const p = modelo.prueba_por_grupos, s = nodo("span", "insignia");
  s.append("Apariencia externa · no mide fermentación ", ayuda(
    `Clasifica el color y la textura de la cáscara del grano entero (buena o mala calidad externa). La fermentación interna solo se ve al cortar el grano (etapa 3). En una prueba con ${p.fotos} fotos que el modelo no vio acertó ${pct(p.exactitud)} (macro-F1 ${num(p.macro_f1)}; el azar da ${num(modelo.azar_macro_f1)}), con fotos de un solo dataset: con otra cámara o luz puede fallar.`,
    "Qué mide esta etapa"));
  return s;
}

function comparacion() {
  const m = { bueno: { bueno: 0, malo: 0 }, malo: { bueno: 0, malo: 0 } };
  let n = 0, ok = 0;
  for (const it of items) {
    const real = etiquetas[it.nombre]?.clase ?? etiquetas[it.nombre];
    if (!it.j || !CLASES.includes(real)) { it.real = null; continue; }
    it.real = real; it.acierta = it.j.clase === real;
    m[real][it.j.clase]++; n++; ok += it.acierta;
  }
  const sop = CLASES.map((c) => m[c].bueno + m[c].malo), rec = CLASES.map((c, i) => (sop[i] ? m[c][c] / sop[i] : null)).filter((x) => x !== null);
  return { m, n, ok, balanceada: rec.length ? rec.reduce((a, b) => a + b, 0) / rec.length : 0 };
}

function bloqueComparar() {
  const caja = nodo("div", "comparar");
  if (!etiquetas) {
    const et = nodo("p", "etiqueta sub", "Comprobar con las etiquetas");
    et.append(ayuda("Cargue reservado_calidad_externa/etiquetas_selladas.json. La comparación se hace en su navegador; el servidor no ve las etiquetas.", "Qué archivo cargar"));
    const b = nodo("button", "enlace", "Cargar etiquetas selladas"); b.type = "button"; b.append(icono("i-der"));
    const inp = nodo("input"); inp.type = "file"; inp.accept = ".json"; inp.hidden = true;
    inp.addEventListener("change", async () => {
      try { etiquetas = JSON.parse(await inp.files[0].text()); pintar(); } catch { b.textContent = "No se pudo leer ese JSON"; }
    });
    b.addEventListener("click", () => inp.click());
    caja.append(et, b, inp);
    return caja;
  }
  const c = comparacion();
  const h = nodo("h2", "categoria"); h.append(nodo("span", "", c.n ? `${c.ok} de ${c.n}` : "—"));
  const ref = nodo("p", "resumen-sc");
  ref.append(nodo("span", "", c.n ? pct(c.ok / c.n) : ""), nodo("span", "sep", "azar ≈ 50 %"), nodo("span", "sep", `balanceada ${num(c.balanceada)}`));
  const t = nodo("table", "matriz"), cab = nodo("tr");
  cab.append(nodo("th", "", "real \\ clasificado"));
  for (const p of CLASES) cab.append(nodo("th", "", CORTA[p]));
  t.append(cab);
  for (const r of CLASES) {
    const f = nodo("tr"); f.append(nodo("th", "", CORTA[r]));
    for (const p of CLASES) f.append(nodo("td", r === p ? "diag" : "", String(c.m[r][p])));
    t.append(f);
  }
  caja.append(nodo("p", "etiqueta sub", "Acierto frente a las etiquetas"), h, ref, t);
  return caja;
}

// Cuadro grande: la foto original elegida (con el nombre debajo); al tocar una tarjeta se cambia.
function mostrarEnZona() {
  const it = items[sel];
  if (!it) return;
  const img = nodo("img"); img.alt = `Foto subida: ${it.nombre}`; img.src = it.url;
  el.zona.classList.add("con-foto");
  el.zona.replaceChildren(img);
  el.nombre.textContent = items.length > 1 ? `${it.nombre} · ${sel + 1} de ${items.length}` : it.nombre;
  el.nombre.hidden = false; el.nueva.hidden = false;
  [...el.rejilla.children].forEach((t, i) => t.classList.toggle("sel", i === sel));
}

function pintar() {
  const ok = items.filter((i) => i.j);
  if (!ok.length) {
    mostrarEnZona();
    const e = nodo("div", "entra"); e.setAttribute("role", "alert");
    e.append(nodo("p", "error-titulo", "No se pudo analizar"), nodo("p", "error-texto", items[0]?.error || ""));
    el.resultado.replaceChildren(e); el.resultado.hidden = false; el.rejilla.hidden = true;
    return;
  }
  const cuentas = { bueno: ok.filter((i) => i.j.clase === "bueno").length, malo: ok.filter((i) => i.j.clase === "malo").length };
  const n = ok.length, raiz = nodo("div", "entra");
  raiz.append(insignia());

  if (n === 1) {                       // una sola foto: el veredicto directo
    const j = ok[0].j;
    raiz.append(nodo("p", "etiqueta", "Resultado"));
    const h = nodo("h2", "categoria"); h.append(nodo("span", "", CORTA[j.clase]));
    const sub = nodo("p", "resumen-sc");
    sub.append(nodo("span", "", `${pct(j.clase === "bueno" ? j.probabilidad_bueno : 1 - j.probabilidad_bueno)} de seguridad`));
    if (j.dudoso) sub.append(nodo("span", "sep", "dudoso: revise el grano"));
    raiz.append(h, sub);
  } else {
    const et = nodo("p", "etiqueta", "Granos de buena calidad externa");
    et.append(ayuda("Porcentaje de granos que el modelo clasifica como buenos por su apariencia externa.", "Qué es este porcentaje"));
    const h = nodo("h2", "categoria"); h.append(nodo("span", "", pct(cuentas.bueno / n)));
    raiz.append(et, h, nodo("p", "etiqueta sub", "Clasificación"));
  }
  const lista = nodo("ul", "puntajes"); lista.style.marginTop = "10px";
  for (const c of CLASES) lista.append(barra(c, `${cuentas[c]} · ${pct(cuentas[c] / n)}`, cuentas[c] / n));
  const lin = nodo("p", "resumen-sc");
  lin.append(nodo("span", "", `${n} ${n === 1 ? "grano" : "granos"}`));
  const fallos = items.length - n;
  if (fallos) lin.append(nodo("span", "sep", `${fallos} sin analizar`));
  raiz.append(lista, lin);

  if (n > 1) raiz.append(bloqueComparar());
  const cta = nodo("a", "pildora cta", "Continuar con el corte"); cta.href = "index.html";
  raiz.append(cta);
  el.resultado.replaceChildren(raiz);
  el.resultado.hidden = false;

  el.rejilla.replaceChildren();
  items.forEach((it, idx) => {
    const t = nodo("article", "tarjeta");
    t.tabIndex = 0; t.setAttribute("role", "button"); t.setAttribute("aria-label", `Ver la foto ${it.nombre}`);
    const elegir = () => { sel = idx; mostrarEnZona(); el.zona.scrollIntoView({ block: "nearest", behavior: "smooth" }); };
    t.addEventListener("click", elegir);
    t.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); elegir(); } });
    if (!it.j) { const tx = nodo("div", "tarjeta-txt"); tx.append(nodo("strong", "", it.nombre), nodo("small", "nota-sc", it.error)); t.append(tx); el.rejilla.append(t); return; }
    const im = nodo("img"); im.alt = `Grano segmentado de ${it.nombre}`; im.src = "data:image/jpeg;base64," + it.j.imagen_grano_jpg_base64;
    const j = it.j, tx = nodo("div", "tarjeta-txt"), chip = nodo("span", "chip-cat"), punto = nodo("span", "punto-cat");
    punto.style.background = COLOR[j.clase];
    chip.append(punto, `${CORTA[j.clase]} · ${pct(j.clase === "bueno" ? j.probabilidad_bueno : 1 - j.probabilidad_bueno)}`);
    tx.append(nodo("strong", "", it.nombre), chip);
    if (j.dudoso) tx.append(nodo("small", "nota-sc", "Dudoso"));
    if (etiquetas && it.real) tx.append(nodo("span", "veredicto " + (it.acierta ? "ok" : "no"), it.acierta ? "Acierta" : `Falla · real: ${CORTA[it.real].toLowerCase()}`));
    t.append(im, tx);
    el.rejilla.append(t);
  });
  el.rejilla.hidden = false;
  mostrarEnZona();
}

iniciar();
