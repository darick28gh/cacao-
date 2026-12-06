"use strict";

// Dirección del backend: ?api=http://host:puerto (prioridad) > window.CACAO_API de config.js > valor por defecto
const API = (new URLSearchParams(location.search).get("api") || window.CACAO_API || "http://127.0.0.1:8800").replace(/\/$/, "");
const MAX_BYTES = 10 * 1024 * 1024;

const $ = (id) => document.getElementById(id);
const el = {
  estado: $("estado"), estadoTexto: $("estado-texto"), escenario: $("escenario"), zona: $("zona"), inicio: $("zona-inicio"),
  vista: Object.assign(document.createElement("img"), { id: "vista", alt: "Vista previa del grano", hidden: true }), archivo: $("archivo"), elegir: $("elegir"), nueva: $("nueva"), nombre: $("nombre"),
  resultado: $("resultado"), datos: $("modelo-datos"),
};

const CONSEJOS = {
  sin_fondo_negro: "Use una imagen de granos ya recortados sobre fondo negro. Las fotos con fondo necesitan la segmentación previa del Anexo 5.",
  fondo_no_liso: "Use un fondo liso (papel blanco o gris, sin sombras fuertes) o una foto del grano sobre fondo negro.",
  fondo_no_separable: "Use un fondo liso de un color distinto al del grano, o una foto sobre fondo negro.",
  grano_no_encontrado: "Use una imagen en la que los granos se distingan del fondo negro.",
  formato_no_admitido: "Use un archivo JPEG o PNG.",
  archivo_grande: "Reduzca el tamaño del archivo; el máximo es 10 MB.",
  imagen_grande: "Reduzca la resolución de la imagen.",
  imagen_ilegible: "Verifique que el archivo sea una imagen válida.",
  archivo_vacio: "El archivo no tiene contenido.",
  demasiados_granos: "Use una imagen con menos granos o divídala en varias.",
};
function avisoFondo() {
  const s = nodo("span", "sep", "fondo quitado");
  s.append(" ", ayuda("El fondo de la foto se quitó automáticamente y quedó en negro (umbral de color en CIELAB, como en el protocolo de Antunes dos Santos). El modelo se entrenó con imágenes de tinte verdoso: con fotos de color natural el resultado puede ser poco fiable.", "Qué significa fondo quitado"));
  return s;
}
const TITULOS = {
  fondo_no_liso: "El fondo no es liso",
  fondo_no_separable: "No se pudo separar el grano del fondo",
  sin_fondo_negro: "La imagen necesita fondo negro",
  grano_no_encontrado: "No se encontró ningún grano",
  demasiados_granos: "Hay demasiados granos",
  formato_no_admitido: "Formato no admitido",
  archivo_grande: "El archivo es demasiado grande",
  imagen_grande: "La imagen es demasiado grande",
  imagen_ilegible: "No se pudo leer la imagen",
  archivo_vacio: "El archivo está vacío",
};
const REPRESENTACION = { C: "Color", CT: "Color y textura", DP: "Características profundas" };

el.zona.prepend(el.vista); // la imagen se crea aquí para no dejar un <img> sin origen en el HTML

let urlVista = null;
let peticion = 0;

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

let contadorAyudas = 0;
function ayuda(texto, etiqueta) {
  const id = "tip-" + ++contadorAyudas;
  const caja = nodo("span", "ayuda");
  const b = nodo("button", "info");
  b.type = "button";
  b.setAttribute("aria-describedby", id);
  b.setAttribute("aria-label", etiqueta);
  b.append(icono("i-info"));
  const t = nodo("span", "tip", texto);
  t.id = id;
  t.setAttribute("role", "tooltip");
  caja.append(b, t);
  return caja;
}

function ponerEstado(estado, texto) {
  el.estado.dataset.estado = estado;
  el.estadoTexto.textContent = texto;
  el.estado.title = estado === "error" ? "Reintentar conexión" : "";
}

async function comprobarBackend() {
  ponerEstado("espera", "Conectando…");
  try {
    const r = await fetch(API + "/salud", { cache: "no-store" });
    const j = await r.json();
    if (!j.modelo_cargado) throw new Error("modelo no cargado");
    ponerEstado("ok", "Listo");
    mostrarModelo(await (await fetch(API + "/modelo")).json());
  } catch (e) {
    ponerEstado("error", "Sin conexión · Reintentar");
  }
}

function mostrarModelo(m) {
  const h = Object.entries(m.hiperparametros || {}).map(([k, v]) => `${k} = ${v}`).join(", ");
  const filas = [
    ["Versión", m.version],
    ["Representación", REPRESENTACION[m.representacion] || m.representacion],
    ["Clasificador", `SVM (${h})`],
    ["Entrenado con", m.entrenado_con],
    ["Estado", m.estado],
    ["Congelado", (m.fecha_congelamiento || "").replace("T", " ")],
  ];
  el.datos.replaceChildren();
  for (const [k, v] of filas) el.datos.append(nodo("dt", "", k), nodo("dd", "", String(v ?? "—")));
}

function fase(f) {
  el.escenario.dataset.fase = f;
  el.resultado.hidden = f === "inicio";
}

function cargando() {
  fase("cargando");
  const c = nodo("div", "cargando");
  c.append(nodo("span", "giro"), nodo("span", "", "Analizando…"));
  el.resultado.replaceChildren(c);
}

function mostrarError(titulo, consejo) {
  fase("error");
  const e = nodo("div", "entra");
  e.setAttribute("role", "alert");
  e.append(nodo("p", "error-titulo", titulo));
  if (consejo) e.append(nodo("p", "error-texto", consejo));
  el.resultado.replaceChildren(e);
}

function mostrarResultado(j) {
  fase("resultado");
  const raiz = nodo("div", "entra");

  const et = nodo("p", "etiqueta", "Categoría estimada");
  et.append(ayuda("Apariencia interna del grano en la imagen. No es un porcentaje de fermentación ni un dictamen comercial.", "Qué significa la categoría"));
  const cat = nodo("h2", "categoria");
  const marca = nodo("span", "marca");
  marca.style.setProperty("--c", `var(--${j.categoria})`);
  cat.append(marca, nodo("span", "", j.categoria_etiqueta));

  const etPuntajes = nodo("p", "etiqueta", "Puntaje por categoría");
  etPuntajes.style.marginTop = "32px";
  etPuntajes.append(ayuda("Valores de decisión de la SVM. Las barras los comparan entre sí; no son probabilidades.", "Qué son los puntajes"));

  const valores = j.puntajes.map((p) => p.puntaje);
  const lo = Math.min(...valores), hi = Math.max(...valores);
  const lista = nodo("ul", "puntajes");
  lista.style.marginTop = "10px";
  const rellenos = [];
  for (const p of j.puntajes) {
    const fila = nodo("li", "puntaje" + (p.categoria === j.categoria ? " top" : ""));
    const cab = nodo("div", "puntaje-cab");
    cab.append(nodo("span", "", p.etiqueta), nodo("span", "num", p.puntaje.toFixed(2)));
    const pista = nodo("div", "pista");
    const rel = nodo("div", "relleno");
    rel.style.setProperty("--c", `var(--${p.categoria})`);
    pista.append(rel);
    fila.append(cab, pista);
    lista.append(fila);
    rellenos.push([rel, Math.max(4, ((p.puntaje - lo) / (hi - lo || 1)) * 100)]);
  }

  const resumen = nodo("p", "resumen");
  const margen = nodo("span", "", `Margen ${j.margen_con_segunda.toFixed(2)}`);
  margen.append(" ", ayuda("Diferencia entre el puntaje más alto y el siguiente. Un margen pequeño indica un caso dudoso.", "Qué es el margen"));
  const t = nodo("span", "sep", `${Math.round(j.tiempo_inferencia_ms)} ms`);
  const v = nodo("span", "sep", `${j.modelo.version}`);
  resumen.append(margen, t, v);
  if (j.fondo_removido) resumen.append(avisoFondo());

  raiz.append(et, cat, etPuntajes, lista, resumen);
  el.resultado.replaceChildren(raiz);
  void el.resultado.offsetWidth; // fija el estado inicial para que la transición arranque
  rellenos.forEach(([r, w]) => { r.style.clipPath = `inset(0 ${100 - w}% 0 0 round 3px)`; });
  // En pantallas estrechas el resultado queda debajo de la imagen: se lleva a la vista
  if (el.resultado.getBoundingClientRect().top > innerHeight * 0.7) {
    const reducir = matchMedia("(prefers-reduced-motion: reduce)").matches;
    el.resultado.scrollIntoView({ behavior: reducir ? "auto" : "smooth", block: "start" });
  }
}

// Cajas numeradas sobre la imagen: un SVG con las medidas de la imagen original, que encaja igual que object-fit: contain
const SVG_NS = "http://www.w3.org/2000/svg";

function limpiarCajas() {
  el.zona.querySelector(".cajas")?.remove();
}

function dibujarCajas(j) {
  limpiarCajas();
  const { ancho, alto } = j.imagen;
  const fs = Math.max(ancho, alto) * 0.026; // ~11 px en pantalla
  const svg = document.createElementNS(SVG_NS, "svg");
  svg.setAttribute("class", "cajas");
  svg.setAttribute("viewBox", `0 0 ${ancho} ${alto}`);
  svg.setAttribute("aria-hidden", "true");
  for (const g of j.granos) {
    const grupo = document.createElementNS(SVG_NS, "g");
    grupo.setAttribute("class", "grano");
    grupo.dataset.c = g.categoria;
    grupo.style.setProperty("--c", `var(--${g.categoria})`);
    const caja = document.createElementNS(SVG_NS, "rect");
    for (const [k, v] of Object.entries({ class: "caja", x: g.caja.x, y: g.caja.y, width: g.caja.ancho, height: g.caja.alto, rx: fs * 0.3 })) caja.setAttribute(k, v);
    const cx = g.caja.x + fs * 0.9, cy = g.caja.y + fs * 0.9;
    const disco = document.createElementNS(SVG_NS, "circle");
    for (const [k, v] of Object.entries({ cx, cy, r: fs * 0.75 })) disco.setAttribute(k, v);
    const num = document.createElementNS(SVG_NS, "text");
    for (const [k, v] of Object.entries({ x: cx, y: cy, "font-size": fs })) num.setAttribute(k, v);
    num.textContent = g.id;
    grupo.append(caja, disco, num);
    svg.append(grupo);
  }
  el.zona.append(svg);
}

// Al pasar por una categoría de la lista, los granos de las demás se atenúan en la imagen
function resaltar(categoria) {
  for (const g of el.zona.querySelectorAll(".grano")) g.classList.toggle("tenue", categoria !== null && g.dataset.c !== categoria);
}

function marcaCategoria(categoria) {
  const m = nodo("span", "marca-chica");
  m.style.setProperty("--c", `var(--${categoria})`);
  return m;
}

function mostrarConteo(j) {
  fase("resultado");
  dibujarCajas(j);
  const raiz = nodo("div", "entra");

  const et = nodo("p", "etiqueta", "Granos detectados");
  et.append(ayuda("Cada región separada del fondo negro se cuenta como un grano y se clasifica por sí sola; los granos que se tocan se separan por su forma y los que se superponen cuentan como uno. El modelo se entrenó con un grano por imagen: con varios granos su desempeño aún no se ha medido.", "Cómo se cuentan los granos"));
  const total = nodo("h2", "categoria");
  total.append(nodo("span", "", String(j.total)), nodo("span", "unidad", "granos"));

  const etCuenta = nodo("p", "etiqueta", "Cantidad por categoría");
  etCuenta.append(ayuda("El porcentaje es la parte de los granos detectados que cae en cada categoría (por ejemplo, 5 de 10 granos es el 50 %). No es un porcentaje de fermentación.", "Qué significa el porcentaje"));
  etCuenta.style.marginTop = "32px";
  const lista = nodo("ul", "puntajes conteo");
  const mayor = Math.max(...j.conteo.map((c) => c.cantidad));
  const rellenos = [];
  for (const c of j.conteo) {
    const fila = nodo("li", "puntaje" + (c.cantidad === mayor ? " top" : ""));
    fila.tabIndex = 0;
    fila.addEventListener("pointerenter", () => resaltar(c.categoria));
    fila.addEventListener("focus", () => resaltar(c.categoria));
    for (const ev of ["pointerleave", "blur"]) fila.addEventListener(ev, () => resaltar(null));
    const cab = nodo("div", "puntaje-cab");
    const nombre = nodo("span", "nombre-cat");
    nombre.append(marcaCategoria(c.categoria), c.etiqueta);
    const valores = nodo("span", "cant");
    valores.append(nodo("span", "num", String(c.cantidad)), nodo("span", "pct", `${c.porcentaje.toLocaleString("es", { maximumFractionDigits: 1 })} %`));
    cab.append(nombre, valores);
    const pista = nodo("div", "pista");
    const rel = nodo("div", "relleno");
    rel.style.setProperty("--c", `var(--${c.categoria})`);
    pista.append(rel);
    fila.append(cab, pista);
    lista.append(fila);
    rellenos.push([rel, (c.cantidad / j.total) * 100]);
  }

  const detalle = nodo("details", "granos-lista");
  detalle.append(nodo("summary", "", "Ver cada grano"));
  const ol = nodo("ol");
  for (const g of j.granos) {
    const li = nodo("li");
    const nombre = nodo("span", "nombre-cat");
    nombre.append(marcaCategoria(g.categoria), g.categoria_etiqueta);
    li.append(nodo("span", "n", String(g.id)), nombre, nodo("span", "num", `Margen ${g.margen_con_segunda.toFixed(2)}`));
    ol.append(li);
  }
  detalle.append(ol);

  const resumen = nodo("p", "resumen");
  resumen.append(nodo("span", "", `${Math.round(j.tiempo_inferencia_ms)} ms`), nodo("span", "sep", j.modelo.version));
  if (j.fondo_removido) resumen.append(avisoFondo());
  const avisos = [
    [j.fragmentos_ignorados, "fragmento ignorado", "fragmentos ignorados", "Regiones demasiado pequeñas para ser un grano; no se cuentan.", "Qué son los fragmentos"],
    [j.no_evaluados, "región no evaluable", "regiones no evaluables", "Regiones que el preprocesamiento no pudo tratar como grano; no se cuentan.", "Qué son las regiones no evaluables"],
  ];
  for (const [n, uno, varios, tip, etiqueta] of avisos) {
    if (!n) continue;
    const s = nodo("span", "sep", `${n} ${n === 1 ? uno : varios}`);
    s.append(" ", ayuda(tip, etiqueta));
    resumen.append(s);
  }

  raiz.append(et, total, etCuenta, lista, detalle, resumen);
  el.resultado.replaceChildren(raiz);
  void el.resultado.offsetWidth; // fija el estado inicial para que la transición arranque
  rellenos.forEach(([r, w]) => { r.style.clipPath = `inset(0 ${100 - w}% 0 0 round 3px)`; });
  if (el.resultado.getBoundingClientRect().top > innerHeight * 0.7) {
    const reducir = matchMedia("(prefers-reduced-motion: reduce)").matches;
    el.resultado.scrollIntoView({ behavior: reducir ? "auto" : "smooth", block: "start" });
  }
}

function reiniciar() {
  limpiarCajas();
  peticion++;
  if (urlVista) URL.revokeObjectURL(urlVista);
  urlVista = null;
  el.vista.hidden = true;
  el.vista.removeAttribute("src");
  el.inicio.hidden = false;
  el.nueva.hidden = true;
  el.nombre.hidden = true;
  el.nombre.textContent = "";
  el.archivo.value = "";
  el.resultado.replaceChildren();
  fase("inicio");
}

async function clasificar(archivo) {
  if (!archivo) return;
  if (archivo.type !== "image/jpeg" && archivo.type !== "image/png") {
    mostrarVistaError("Formato no admitido", CONSEJOS.formato_no_admitido);
    return;
  }
  if (archivo.size > MAX_BYTES) {
    mostrarVistaError("Archivo demasiado grande", CONSEJOS.archivo_grande);
    return;
  }

  if (urlVista) URL.revokeObjectURL(urlVista);
  urlVista = URL.createObjectURL(archivo);
  el.vista.src = urlVista;
  el.vista.hidden = false;
  el.inicio.hidden = true;
  el.nueva.hidden = false;
  el.nombre.textContent = archivo.name;
  el.nombre.hidden = false;
  limpiarCajas();
  cargando();

  const mia = ++peticion;
  const datos = new FormData();
  datos.append("archivo", archivo);
  try {
    const r = await fetch(API + "/contar", { method: "POST", body: datos });
    const j = await r.json().catch(() => ({}));
    if (mia !== peticion) return; // llegó otra imagen mientras tanto
    if (!r.ok) { mostrarError(TITULOS[j.error] || j.detalle || `Error ${r.status}`, CONSEJOS[j.error]); return; }
    // Un solo grano: lectura detallada con sus puntajes; varios: conteo por categoría y cajas sobre la imagen
    if (j.total === 1) mostrarResultado({ ...j.granos[0], tiempo_inferencia_ms: j.tiempo_inferencia_ms, modelo: j.modelo, fondo_removido: j.fondo_removido });
    else mostrarConteo(j);
    if (window.Lotes && el.resultado.firstElementChild) {
      Lotes.botonAgregar(el.resultado.firstElementChild, "corte", () => ({
        archivo: archivo.name, total: j.total, conteo: Object.fromEntries(j.conteo.map((c) => [c.categoria, c.cantidad])), fondo_removido: !!j.fondo_removido,
      }));
    }
  } catch (e) {
    if (mia !== peticion) return;
    mostrarError("No se pudo conectar con el servicio", `Dirección: ${API}. Inicie el backend y vuelva a intentar.`);
    ponerEstado("error", "Sin conexión · Reintentar");
  }
}

// Errores antes de enviar: se muestran en el escenario sin cambiar la imagen actual
function mostrarVistaError(titulo, consejo) {
  fase("error");
  el.nueva.hidden = el.vista.hidden;
  mostrarError(titulo, consejo);
}

el.elegir.addEventListener("click", (e) => { e.stopPropagation(); el.archivo.click(); });
el.zona.addEventListener("click", () => { if (el.vista.hidden) el.archivo.click(); });
el.nueva.addEventListener("click", () => el.archivo.click());
el.archivo.addEventListener("change", () => { if (el.archivo.files[0]) clasificar(el.archivo.files[0]); });
el.estado.addEventListener("click", () => { if (el.estado.dataset.estado === "error") comprobarBackend(); });
for (const ev of ["dragenter", "dragover"]) el.zona.addEventListener(ev, (e) => { e.preventDefault(); el.zona.classList.add("arrastrando"); });
for (const ev of ["dragleave", "drop"]) el.zona.addEventListener(ev, (e) => { e.preventDefault(); el.zona.classList.remove("arrastrando"); });
el.zona.addEventListener("drop", (e) => clasificar(e.dataTransfer.files[0]));
// Soltar fuera de la zona no debe abrir la imagen en el navegador
for (const ev of ["dragover", "drop"]) window.addEventListener(ev, (e) => e.preventDefault());

comprobarBackend();
