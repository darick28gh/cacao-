"use strict";

// Dirección del backend: ?api=http://host:puerto (prioridad) > window.CACAO_API de config.js
const API = (new URLSearchParams(location.search).get("api") || window.CACAO_API || "http://127.0.0.1:8800").replace(/\/$/, "");
const MAX_MB = 10;

const $ = (id) => document.getElementById(id);
const el = {
  estado: $("estado"), estadoTexto: $("estado-texto"), esc: $("escenario"), zona: $("zona"), inicio: $("zona-inicio"),
  elegir: $("elegir"), archivo: $("archivo"), nombre: $("nombre"), nueva: $("nueva"), resultado: $("resultado"),
  hoja: $("hoja"), peso: $("peso"), corteP: $("corte-p"), corteG: $("corte-g"), remedir: $("remedir"), ajustes: $("ajustes"),
};

const COLOR = { pequeno: "#ff9f0a", mediano: "#34c759", grande: "#0a84ff" };
const SIN_HOJA = new Set(["sin_hoja", "hoja_no_rectangular", "hoja_no_a4"]);
const ERRORES = {
  sin_hoja: "Ponga los granos sobre una hoja A4 blanca y fotografíela completa, sobre una mesa de otro color.",
  hoja_no_rectangular: "Muestre la hoja entera, con sus cuatro esquinas visibles y sin cubrirlas.",
  hoja_no_a4: "Use la hoja entera y tome la foto desde arriba, sin mucha inclinación.",
  hoja_invalida: "Elija el tamaño de la hoja: A4, A3 o carta.",
  sin_granos: "Separe los granos entre sí y manténgalos dentro de la foto, sin tocar el borde.",
  pocos_granos: "Sepárelos entre sí, sin tocarse, sobre un fondo liso.",
  granos_pegados: "Esparza los granos sobre la superficie, sin tocarse ni apilarse, y vuelva a fotografiar.",
  referencia_invalida: "Marque dos puntos separados y escriba la distancia real entre ellos.",
  demasiados_granos: "Use menos granos por foto; puede tomar varias fotos.",
  cortes_invalidos: "El corte de «pequeño» debe ser menor que el de «grande».",
  peso_invalido: "Escriba el peso en gramos, entre 1 y 5000.",
  formato_no_admitido: "Use una foto JPEG o PNG.",
  archivo_grande: `La foto supera ${MAX_MB} MB.`,
  imagen_ilegible: "No se pudo leer la foto.",
};

const nf = (d) => new Intl.NumberFormat("es", { minimumFractionDigits: d, maximumFractionDigits: d });
const num = (x, d = 2) => nf(d).format(x);
const pct = (x) => `${Math.round(x)} %`;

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
  const id = "tip-t-" + ++nAyudas, c = nodo("span", "ayuda"), b = nodo("button", "info");
  b.type = "button"; b.setAttribute("aria-describedby", id); b.setAttribute("aria-label", etiqueta); b.append(icono("i-info"));
  const t = nodo("span", "tip", texto); t.id = id; t.setAttribute("role", "tooltip");
  c.append(b, t);
  return c;
}
function ponerEstado(e, texto) { el.estado.dataset.estado = e; el.estadoTexto.textContent = texto; }

// ---------------------------------------------------------------- estado de la página
let archivo = null;     // foto elegida
let fotoURL = null;     // URL local de esa foto (para mostrarla)
let modo = {};          // cómo se mide: {} = hoja A4; {libre: true}; {ref: {...}}
let puntos = [];        // puntos marcados en la calibración (fracciones 0..1 de la foto)

function fase(f) {
  el.esc.dataset.fase = f;
  el.resultado.hidden = f === "inicio";
}
function cargando() {
  document.getElementById("modo-imagen")?.remove();
  fase("cargando");
  const c = nodo("div", "cargando"); c.append(nodo("span", "giro"), nodo("span", "", "Midiendo los granos…"));
  el.resultado.replaceChildren(c);
}
function mostrarError(titulo, consejo) {
  fase("error");
  const e = nodo("div", "entra"); e.setAttribute("role", "alert");
  e.append(nodo("p", "error-titulo", titulo)); if (consejo) e.append(nodo("p", "error-texto", consejo));
  el.resultado.replaceChildren(e);
}
function ponerImagen(src, ancho, alto) {
  const img = nodo("img"); img.alt = "Foto con los granos";
  img.src = src;
  el.zona.classList.add("ancha");
  el.zona.style.aspectRatio = ancho && alto ? `${ancho} / ${alto}` : "";
  el.zona.replaceChildren(img);
  el.nombre.textContent = archivo ? archivo.name : "";
  el.nombre.hidden = false; el.nueva.hidden = false;
  return img;
}
function fotoOriginal() {
  const img = ponerImagen(fotoURL);
  img.addEventListener("load", () => { el.zona.style.aspectRatio = `${img.naturalWidth} / ${img.naturalHeight}`; });
  return img;
}

async function iniciar() {
  ponerEstado("espera", "Conectando…");
  try {
    const s = await (await fetch(API + "/salud", { cache: "no-store" })).json();
    if (s.estado !== "ok") throw new Error();
    ponerEstado("ok", "Listo");
  } catch { ponerEstado("error", "Sin conexión · Reintentar"); }
}

function elegirArchivo(f) {
  if (!f) return;
  if (!/^image\/(jpeg|png)$/.test(f.type)) { mostrarError("Formato no admitido", ERRORES.formato_no_admitido); return; }
  if (f.size > MAX_MB * 1024 * 1024) { mostrarError("La foto es muy pesada", ERRORES.archivo_grande); return; }
  if (fotoURL) URL.revokeObjectURL(fotoURL);
  archivo = f; fotoURL = URL.createObjectURL(f); modo = {}; puntos = [];
  medir();
}

async function medir() {
  if (!archivo) return;
  cargando();
  const form = new FormData();
  form.append("archivo", archivo);
  if (el.peso.value) form.append("peso_muestra_g", el.peso.value);
  form.append("corte_pequeno_g", el.corteP.value || "1.0");
  form.append("corte_grande_g", el.corteG.value || "1.3");
  if (el.hoja.value === "otra") {
    const l = parseFloat($("hoja-largo").value), c = parseFloat($("hoja-corto").value);
    if (!(l > 0 && c > 0)) { mostrarError("Faltan las medidas de la hoja", "Escriba el largo y el ancho de su hoja en centímetros."); return; }
    form.append("hoja", `${Math.round(l * 100) / 10}x${Math.round(c * 100) / 10}`);
  } else form.append("hoja", el.hoja.value);
  if (modo.libre) form.append("libre", "true");
  if (modo.ref) for (const [k, v] of Object.entries(modo.ref)) form.append(k, String(v));
  try {
    const resp = await fetch(API + "/tamano", { method: "POST", body: form });
    const j = await resp.json().catch(() => ({}));
    if (!resp.ok) {
      if (SIN_HOJA.has(j.error) && !modo.libre && !modo.ref) alternativas();
      else mostrarError(j.detalle || `Error ${resp.status}`, ERRORES[j.error]);
      return;
    }
    pintar(j);
  } catch {
    mostrarError("No se pudo conectar con el servicio", `Dirección: ${API}.`);
    ponerEstado("error", "Sin conexión · Reintentar");
  }
}

// ---------------------------------------------------------------- sin hoja A4
function alternativas() {
  fase("error");
  fotoOriginal();
  const e = nodo("div", "entra"); e.setAttribute("role", "alert");
  e.append(nodo("p", "error-titulo", "No veo la hoja A4"),
    nodo("p", "error-texto", "Sin la hoja necesito una medida conocida en la foto: una regla o una moneda de 1 sol (25,5 mm) junto a los granos."));
  const a = nodo("button", "pildora", "Marcar una medida conocida"); a.type = "button"; a.addEventListener("click", calibrar);
  const b = nodo("button", "enlace", "Ver solo tamaños relativos"); b.type = "button"; b.append(icono("i-der"));
  b.addEventListener("click", () => { modo = { libre: true }; medir(); });
  const fila = nodo("div", "acciones"); fila.append(a, b);
  e.append(fila);
  el.resultado.replaceChildren(e);
}

function pintarPuntos() {
  for (const n of [...el.zona.querySelectorAll(".punto-ref, .linea-ref")]) n.remove();
  puntos.forEach((p, i) => {
    const d = nodo("span", "punto-ref"); d.style.left = `${p.x * 100}%`; d.style.top = `${p.y * 100}%`; d.textContent = String(i + 1);
    el.zona.append(d);
  });
  if (puntos.length === 2) {
    const s = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    s.setAttribute("class", "linea-ref"); s.setAttribute("viewBox", "0 0 100 100"); s.setAttribute("preserveAspectRatio", "none");
    const l = document.createElementNS("http://www.w3.org/2000/svg", "line");
    l.setAttribute("x1", puntos[0].x * 100); l.setAttribute("y1", puntos[0].y * 100); l.setAttribute("x2", puntos[1].x * 100); l.setAttribute("y2", puntos[1].y * 100);
    l.setAttribute("vector-effect", "non-scaling-stroke");
    s.append(l); el.zona.append(s);
  }
  const ok = $("ref-medir"); if (ok) ok.disabled = puntos.length < 2 || !($("ref-mm").value > 0);
}

function calibrar() {
  fase("calibrando");
  puntos = [];
  fotoOriginal();
  const raiz = nodo("div", "entra");
  raiz.append(nodo("p", "etiqueta", "Marque una medida conocida"));
  raiz.append(nodo("p", "error-texto", "Toque en la foto los dos extremos de una regla o de una moneda, y diga cuánto miden en la realidad."));
  const fila = nodo("div", "acciones");
  const moneda = nodo("button", "enlace", "Moneda de 1 sol · 25,5 mm"); moneda.type = "button";
  const campo = nodo("label", "campo"); campo.append(nodo("span", "", "Distancia real entre los dos puntos (mm)"));
  const entrada = nodo("input"); entrada.id = "ref-mm"; entrada.type = "number"; entrada.min = "1"; entrada.max = "500"; entrada.step = "0.1"; entrada.inputMode = "decimal"; entrada.placeholder = "25,5";
  campo.append(entrada);
  moneda.addEventListener("click", () => { entrada.value = "25.5"; pintarPuntos(); });
  entrada.addEventListener("input", pintarPuntos);
  const medirBtn = nodo("button", "pildora", "Medir con esta referencia"); medirBtn.type = "button"; medirBtn.id = "ref-medir"; medirBtn.disabled = true;
  medirBtn.addEventListener("click", () => {
    modo = { ref: { ref_x1: puntos[0].x, ref_y1: puntos[0].y, ref_x2: puntos[1].x, ref_y2: puntos[1].y, ref_mm: entrada.value } };
    medir();
  });
  const borrar = nodo("button", "enlace", "Borrar los puntos"); borrar.type = "button"; borrar.addEventListener("click", () => { puntos = []; pintarPuntos(); });
  fila.append(medirBtn, borrar);
  raiz.append(campo, moneda, fila);
  raiz.append(nodo("p", "error-texto", "La foto debe estar tomada desde arriba: sin hoja no se corrige la perspectiva."));
  el.resultado.replaceChildren(raiz);
}

el.zona.addEventListener("click", (e) => {
  if (el.esc.dataset.fase === "inicio") { el.archivo.click(); return; }
  if (el.esc.dataset.fase !== "calibrando") return;
  if (puntos.length >= 2) puntos = [];
  const r = el.zona.getBoundingClientRect();
  puntos.push({ x: Math.min(1, Math.max(0, (e.clientX - r.left) / r.width)), y: Math.min(1, Math.max(0, (e.clientY - r.top) / r.height)) });
  pintarPuntos();
});

// ---------------------------------------------------------------- resultado
function barra(clase, etiqueta, cantidad, porcentaje, filtro) {
  const fila = nodo("li", "puntaje"), cab = nodo("div", "puntaje-cab"), izq = nodo("span", "nom-cat"), punto = nodo("span", "punto-cat");
  punto.style.background = COLOR[clase];
  izq.append(punto, etiqueta);
  cab.append(izq, nodo("span", "num", `${cantidad} · ${pct(porcentaje)}`));
  const pista = nodo("div", "pista"), rel = nodo("div", "relleno");
  rel.style.setProperty("--c", COLOR[clase]);
  rel.style.clipPath = `inset(0 ${100 - porcentaje}% 0 0 round 3px)`;
  rel.style.transition = "none";
  pista.append(rel);
  fila.append(cab, pista);
  if (filtro) {                                   // al pasar el puntero (o enfocar / tocar) se resaltan en la foto los granos de esta fila
    fila.classList.add("resaltable"); fila.tabIndex = 0;
    fila.setAttribute("aria-label", `${etiqueta}: ${cantidad} granos. Resaltar en la foto`);
    fila.addEventListener("mouseenter", () => resaltar(filtro)); fila.addEventListener("mouseleave", () => resaltar(null));
    fila.addEventListener("focus", () => resaltar(filtro)); fila.addEventListener("blur", () => resaltar(null));
    fila.addEventListener("click", () => resaltar(fila.classList.toggle("fijada") ? filtro : null));
  }
  return fila;
}
function tablaDe(cabeceras, filas, titulo, ids) {
  const plan = nodo("details", "plan");
  plan.append(nodo("summary", "", titulo));
  const tabla = nodo("table", "tabla-granos"), cab = nodo("tr");
  for (const x of cabeceras) cab.append(nodo("th", "", x));
  tabla.append(cab);
  filas.forEach((fila, i) => {
    const f = nodo("tr"); for (const v of fila) f.append(nodo("td", "", v));
    if (ids) { f.classList.add("resaltable"); f.addEventListener("mouseenter", () => resaltar((g) => g.id === ids[i])); f.addEventListener("mouseleave", () => resaltar(null)); }
    tabla.append(f);
  });
  const caja = nodo("div", "tabla-caja"); caja.append(tabla); plan.append(caja);
  return plan;
}
let ultimoR = null, capaSvg = null;
function agregarCapa(r) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("class", "resalte"); svg.setAttribute("viewBox", `0 0 ${r.imagen.ancho_px} ${r.imagen.alto_px}`);
  svg.setAttribute("preserveAspectRatio", "none"); svg.setAttribute("aria-hidden", "true");
  el.zona.append(svg); capaSvg = svg;
}
function resaltar(filtro) {   // oscurece la foto salvo los granos que cumplen el filtro y los rodea con un borde blanco
  const svg = capaSvg, r = ultimoR;
  if (!svg || !r) return;
  svg.replaceChildren();
  const sel = filtro ? r.granos.filter((g) => g.contorno && g.contorno.length > 2 && filtro(g)) : [];
  if (!sel.length) return;
  const ns = "http://www.w3.org/2000/svg", W = r.imagen.ancho_px, H = r.imagen.alto_px, pts = (g) => g.contorno.map((p) => p.join(",")).join(" ");
  const crear = (t, a) => { const n = document.createElementNS(ns, t); for (const [k, v] of Object.entries(a)) n.setAttribute(k, v); return n; };
  const defs = crear("defs", {}), mask = crear("mask", { id: "mascara-resalte", maskUnits: "userSpaceOnUse", x: 0, y: 0, width: W, height: H });
  mask.append(crear("rect", { x: 0, y: 0, width: W, height: H, fill: "#fff" }));
  for (const g of sel) mask.append(crear("polygon", { points: pts(g), fill: "#000" }));
  defs.append(mask); svg.append(defs, crear("rect", { x: 0, y: 0, width: W, height: H, fill: "rgba(0,0,0,.62)", mask: "url(#mascara-resalte)" }));
  for (const g of sel) svg.append(crear("polygon", { points: pts(g), fill: "none", stroke: "#fff", "stroke-width": 2.5, "vector-effect": "non-scaling-stroke", "stroke-linejoin": "round" }));
}
function mostrarResultadoImagen(r) {
  ultimoR = r;
  const poner = (b64, alt) => { const img = ponerImagen("data:image/jpeg;base64," + b64, r.imagen.ancho_px, r.imagen.alto_px); img.alt = alt; agregarCapa(r); };
  poner(r.imagen_jpg_base64, "Granos medidos, numerados y coloreados por tamaño");
  document.getElementById("modo-imagen")?.remove();
}
function noMedidos(ign) {
  const n = (ign.en_borde || 0) + (ign.muy_pequeno || 0) + (ign.muy_grande || 0) + (ign.agrupados || 0) + (ign.fragmentos || 0);
  return n;
}

function descartados(ign) {          // monedas, tarjetas y otras piezas redondas o cuadradas que no se contaron
  const n = ign.no_es_grano || 0;
  if (!n) return null;
  const p = nodo("p", "resumen-sc");
  p.append(nodo("span", "", n === 1 ? "1 objeto descartado: no tiene forma de grano" : `${n} objetos descartados: no tienen forma de grano`), " ",
    ayuda("Lo redondo (como una moneda) o cuadrado no se cuenta ni entra en los promedios.", "Qué se descarta"));
  return p;
}

const NOMBRE_HOJA = { a5: "A5 (14,8 × 21 cm)", a4: "A4 (21 × 29,7 cm)", a3: "A3 (29,7 × 42 cm)", carta: "Carta (21,6 × 27,9 cm)" };
function avisoHoja(esc, L) {   // el largo medio no es de cacao: casi seguro la hoja no es del tamaño elegido
  const caja = nodo("div", "aviso-hoja"); caja.setAttribute("role", "alert");
  caja.append(nodo("p", "error-titulo", "Revise el tamaño de la hoja"), nodo("p", "error-texto", esc.advertencia));
  if (esc.sugerencia_hoja) {
    const s = esc.sugerencia_hoja, b = nodo("button", "pildora", `Medir como hoja ${NOMBRE_HOJA[s.hoja]}`); b.type = "button";
    b.addEventListener("click", () => { el.hoja.value = s.hoja; $("hoja-otra").hidden = true; medir(); });
    caja.append(nodo("p", "error-texto", `Con ${NOMBRE_HOJA[s.hoja]} el largo medio sería de ${num(s.largo_medio_mm, 1)} mm. Si su hoja es de otra medida, elíjala en «Ajustes» (o escriba sus medidas en «Otra medida»).`), b);
  } else caja.append(nodo("p", "error-texto", "Elija en «Ajustes» el tamaño real de su hoja (o escriba sus medidas en «Otra medida»)."));
  return caja;
}

function resumenTamano(r) {          // lo que se guarda en el lote: resumen y una fila por grano
  const L = r.lote;
  return {
    archivo: archivo ? archivo.name : "", n: L.n, peso_medio_g: L.peso_medio_g, peso_sd_g: L.peso_sd_g, calibrado: r.peso.calibrado, error_tipico_pct: r.peso.error_tipico_pct,
    largo_medio_mm: L.largo_medio_mm, ancho_medio_mm: L.ancho_medio_mm, hoja: (r.escala && (r.escala.hoja || r.escala.origen)) || "", plausible: !(r.escala && r.escala.plausible === false),
    por_clase: Object.fromEntries(L.por_clase.map((x) => [x.clase, x.cantidad])),
    no_medidos: noMedidos(r.ignorados),
    granos: r.granos.map((g) => [g.largo_mm, g.ancho_mm, g.peso_g, g.clase]),
  };
}

function pintar(r) {
  if (r.modo === "relativo") return pintarRelativo(r);
  fase("resultado");
  const L = r.lote, raiz = nodo("div", "entra");
  const manual = r.escala && r.escala.origen === "referencia_manual";

  const ins = nodo("span", "insignia" + (r.peso.calibrado ? " ok" : ""));
  ins.append(r.peso.calibrado ? "Peso calibrado con su balanza " : "Peso estimado, sin balanza ", ayuda(
    r.peso.calibrado
      ? "El factor de peso se ajustó para que la suma de la muestra coincida con el peso que usted indicó. Vale para estos granos; otro lote o otra humedad puede variar."
      : `El peso sale del volumen de un elipsoide con el espesor supuesto en ${num(r.peso.razon_espesor_supuesta * 100, 0)} % del ancho y una densidad de ${num(r.peso.densidad_efectiva_g_cm3, 1)} g/cm³. Son supuestos tomados de la literatura; contrastados con 11 promedios publicados, el error típico es de ~${r.peso.error_tipico_pct} %. No están validados con granos pesados de este proyecto. Pese una muestra para calibrar.`,
    "Cómo se calcula el peso"));
  raiz.append(ins);
  if (r.escala && r.escala.plausible === false && !manual) raiz.append(avisoHoja(r.escala, r.lote));
  if (manual) {
    const s = nodo("span", "insignia"); s.append(`Escala: su referencia de ${num(r.escala.referencia_mm, 1)} mm · perspectiva sin corregir `, ayuda(
      "Con una referencia marcada a mano la medida es menos exacta que con la hoja A4: la foto debe estar tomada desde arriba y la referencia debe estar a la misma altura que los granos.", "Qué cambia sin la hoja"));
    raiz.append(s);
    if (r.escala.advertencia) raiz.append(nodo("p", "error-texto", r.escala.advertencia));
  }

  const et = nodo("p", "etiqueta", `Peso medio por grano · promedio de los ${L.n} granos medidos`);
  const h = nodo("h2", "categoria"); h.append(nodo("span", "", `${num(L.peso_medio_g)} g`));
  const sub = nodo("p", "resumen-sc");
  sub.append(nodo("span", "", `${num(L.granos_por_100_g, 0)} granos por 100 g`));
  if (r.peso.error_tipico_pct) sub.append(nodo("span", "sep", `error típico ±${r.peso.error_tipico_pct} %`));
  if (L.peso_medio_ic95_g) sub.append(nodo("span", "sep", `entre ${num(L.peso_medio_ic95_g[0])} y ${num(L.peso_medio_ic95_g[1])} g`));
  sub.append(" ", ayuda("«Granos por 100 g» es el índice que usan las normas de cacao (cuenta de granos). El intervalo es el del promedio con 95 % de confianza para esta muestra.", "Qué es granos por 100 g"));

  const et2 = nodo("p", "etiqueta sub", "Tamaño");
  const lista = nodo("ul", "puntajes"); lista.style.marginTop = "10px";
  for (const c of L.por_clase) lista.append(barra(c.clase, c.etiqueta, c.cantidad, c.porcentaje, (g) => g.clase === c.clase));

  const med = nodo("p", "resumen-sc");
  med.append(nodo("span", "", `${L.n} granos medidos`), nodo("span", "sep", `${num(L.largo_medio_mm, 1)} × ${num(L.ancho_medio_mm, 1)} mm`), nodo("span", "sep", `≈ ${num(L.peso_medio_g * L.n, 1)} g en total`));
  const nm = noMedidos(r.ignorados);
  if (nm) med.append(nodo("span", "sep", `${nm} no medidos`), " ", ayuda("Objetos que tocan el borde, fragmentos muy pequeños o granos pegados entre sí. Sepárelos y vuelva a medir.", "Por qué no se midieron"));

  raiz.append(et, h, sub, et2, lista, med);
  const aviso = descartados(r.ignorados);
  if (aviso) raiz.append(aviso);

  if (window.Lotes) Lotes.botonAgregar(raiz, "tamano", () => resumenTamano(r));
  const cta = nodo("a", "pildora cta", "Continuar con la prueba de corte"); cta.href = "index.html";
  raiz.append(cta);

  const mas = nodo("details", "fiab");
  mas.append(nodo("summary", "", "Cuántos granos medir"));
  const t = nodo("ul", "lista-fiab");
  t.append(
    nodo("li", "", `Los pesos de esta muestra varían un ${pct(L.cv * 100)} entre granos.`),
    nodo("li", "", `Para conocer el peso medio con un error de ±5 % harían falta unos ${L.granos_para_mas_menos_5_pct} granos; con ${L.n} el intervalo es el de arriba.`),
    nodo("li", "", "El promedio solo vale para el lote si los granos se eligieron al azar de todo el lote (cuarteo)."),
  );
  mas.append(t);
  raiz.append(mas);

  const etiq = Object.fromEntries(L.por_clase.map((c) => [c.clase, c.etiqueta]));
  raiz.append(tablaDe(["N.º", "Largo (mm)", "Ancho (mm)", "Peso (g)", "Tamaño"],
    r.granos.map((g) => [String(g.id), num(g.largo_mm, 1), num(g.ancho_mm, 1), num(g.peso_g), etiq[g.clase]]), "Medidas por grano", r.granos.map((g) => g.id)));

  el.resultado.replaceChildren(raiz);
  mostrarResultadoImagen(r);
  el.remedir.hidden = false;
}

function pintarRelativo(r) {
  fase("resultado");
  const L = r.lote, raiz = nodo("div", "entra");
  const ins = nodo("span", "insignia");
  ins.append("Solo tamaño relativo · sin mm ni gramos ", ayuda(r.aviso, "Por qué no hay milímetros"));
  const et = nodo("p", "etiqueta", "Reparto de tamaños");
  et.append(ayuda("Cada grano se compara con la mediana del grupo (largo × ancho²). Pequeño: menos de 0,8 veces la mediana; grande: desde 1,25 veces.", "Cómo se clasifica"));
  const h = nodo("h2", "categoria"); h.append(nodo("span", "", `${L.n} granos`));
  const sub = nodo("p", "resumen-sc");
  sub.append(nodo("span", "", `el 80 % central va de ${num(L.tamano_rel_p10)}× a ${num(L.tamano_rel_p90)}× la mediana`));
  const lista = nodo("ul", "puntajes"); lista.style.marginTop = "10px";
  for (const c of L.por_clase) lista.append(barra(c.clase, c.etiqueta, c.cantidad, c.porcentaje, (g) => g.clase === c.clase));
  raiz.append(ins, et, h, sub, lista);
  const aviso = descartados(r.ignorados);
  if (aviso) raiz.append(aviso);

  const nm = noMedidos(r.ignorados);
  if (nm) {
    const p = nodo("p", "resumen-sc");
    p.append(nodo("span", "", `${nm} objetos no medidos`), " ", ayuda("Granos pegados entre sí, fragmentos o granos que tocan el borde de la foto.", "Por qué no se midieron"));
    raiz.append(p);
  }
  const a = nodo("button", "pildora", "Marcar una medida conocida"); a.type = "button"; a.addEventListener("click", calibrar);
  const fila = nodo("div", "acciones"); fila.append(a);
  raiz.append(nodo("p", "etiqueta sub", "Para obtener mm y gramos"), fila);
  raiz.append(tablaDe(["N.º", "Largo ×", "Ancho ×", "Tamaño ×", "Clase"],
    r.granos.map((g) => [String(g.id), num(g.largo_rel), num(g.ancho_rel), num(g.tamano_rel), L.por_clase.find((c) => c.clase === g.clase).etiqueta]), "Tamaño por grano (frente a la mediana)", r.granos.map((g) => g.id)));
  el.resultado.replaceChildren(raiz);
  mostrarResultadoImagen(r);
  el.remedir.hidden = false;
}

// ---------------------------------------------------------------- eventos
el.elegir.addEventListener("click", (e) => { e.stopPropagation(); el.archivo.click(); });
el.archivo.addEventListener("change", () => { elegirArchivo(el.archivo.files[0]); el.archivo.value = ""; });
el.nueva.addEventListener("click", () => el.archivo.click());
el.hoja.addEventListener("change", () => { $("hoja-otra").hidden = el.hoja.value !== "otra"; });
el.remedir.addEventListener("click", medir);
for (const ev of ["dragenter", "dragover"]) el.zona.addEventListener(ev, (e) => { e.preventDefault(); el.zona.classList.add("arrastrando"); });
for (const ev of ["dragleave", "drop"]) el.zona.addEventListener(ev, (e) => { e.preventDefault(); el.zona.classList.remove("arrastrando"); });
el.zona.addEventListener("drop", (e) => elegirArchivo(e.dataTransfer.files[0]));
for (const ev of ["dragover", "drop"]) window.addEventListener(ev, (e) => e.preventDefault());
el.estado.addEventListener("click", () => { if (el.estado.dataset.estado === "error") iniciar(); });
iniciar();
