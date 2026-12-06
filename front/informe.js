"use strict";

// Dirección del backend: ?api=http://host:puerto (prioridad) > window.CACAO_API de config.js
const API = (new URLSearchParams(location.search).get("api") || window.CACAO_API || "http://127.0.0.1:8800").replace(/\/$/, "");
const $ = (id) => document.getElementById(id);
const Z = 1.96;
// Cuantil t de Student (bilateral 95 %) para n − 1 grados de libertad: con pocos granos el margen es mayor que con 1,96
const T95 = [12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228, 2.201, 2.179, 2.160, 2.145, 2.131, 2.120, 2.110, 2.101, 2.093, 2.086, 2.080, 2.074, 2.069, 2.064, 2.060, 2.056, 2.052, 2.048, 2.045, 2.042];
function tCrit(gl) { if (gl < 1) return null; if (gl <= 30) return T95[gl - 1]; if (gl <= 40) return 2.021; if (gl <= 60) return 2.000; if (gl <= 120) return 1.980; return 1.960; }
const CATEGORIAS = [["marron", "Marrón"], ["parcialmente_purpura", "Parcialmente púrpura"], ["purpura", "Púrpura"], ["pizarroso", "Pizarroso"]];
const CLASES_TAM = [["pequeno", "Pequeño"], ["mediano", "Mediano"], ["grande", "Grande"]];

const num = (x, d = 1) => (x == null || Number.isNaN(x) ? "—" : Number(x).toLocaleString("es", { minimumFractionDigits: d, maximumFractionDigits: d }));
const pct = (x, d = 0) => (x == null ? "—" : `${num(x, d)} %`);
function nodo(tag, clase, texto) {
  const n = document.createElement(tag);
  if (clase) n.className = clase;
  if (texto !== undefined) n.textContent = texto;
  return n;
}

// ------------------------------------------------------------------ estadística
function wilson(k, n) {                    // intervalo de confianza de 95 % para una proporción
  if (!n) return [0, 0];
  const p = k / n, d = 1 + Z * Z / n, c = p + Z * Z / (2 * n), m = Z * Math.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n));
  return [Math.max(0, (c - m) / d), Math.min(1, (c + m) / d)];
}
function agruparTamano(lista) {
  const N = lista.reduce((a, r) => a + r.n, 0);
  if (!N) return null;
  const media = lista.reduce((a, r) => a + r.n * r.peso_medio_g, 0) / N;
  const ss = lista.reduce((a, r) => a + (r.n - 1) * r.peso_sd_g ** 2 + r.n * (r.peso_medio_g - media) ** 2, 0);
  const sd = N > 1 ? Math.sqrt(ss / (N - 1)) : 0;
  const clases = Object.fromEntries(CLASES_TAM.map(([k]) => [k, lista.reduce((a, r) => a + (r.por_clase?.[k] || 0), 0)]));
  const todosCalibrados = lista.every((r) => r.calibrado);
  return {
    fotos: lista.length, N, media, sd, ic: N > 1 ? tCrit(N - 1) * sd / Math.sqrt(N) : null,
    largo: lista.reduce((a, r) => a + r.n * r.largo_medio_mm, 0) / N, ancho: lista.reduce((a, r) => a + r.n * r.ancho_medio_mm, 0) / N,
    cv: media ? sd / media : 0, clases, todosCalibrados,
    error: todosCalibrados ? null : Math.max(...lista.map((r) => r.error_tipico_pct || 18)),
    noMedidos: lista.reduce((a, r) => a + (r.no_medidos || 0), 0), hojaRara: lista.some((r) => r.plausible === false),
  };
}
function agruparCorte(lista) {
  const conteo = Object.fromEntries(CATEGORIAS.map(([k]) => [k, lista.reduce((a, r) => a + (r.conteo?.[k] || 0), 0)]));
  const total = Object.values(conteo).reduce((a, b) => a + b, 0);
  return total ? { conteo, total, fotos: lista.length, fondoQuitado: lista.some((r) => r.fondo_removido) } : null;
}
function veredicto(tipo, intervalo, limite) {      // intervalo = [bajo, alto] en las mismas unidades que el límite
  const [lo, hi] = intervalo;
  if (tipo === "min") return lo >= limite ? "Cumple" : hi < limite ? "No cumple" : "No concluyente";
  return hi <= limite ? "Cumple" : lo > limite ? "No cumple" : "No concluyente";
}

// ------------------------------------------------------------------ piezas de la página
function seccion(titulo, ...hijos) {
  const s = nodo("section", "inf-seccion"); s.append(nodo("h2", "", titulo), ...hijos);
  return s;
}
function tabla(cabeceras, filas, clase) {
  const t = nodo("table", "tabla-inf" + (clase ? " " + clase : "")), cab = nodo("tr");
  for (const c of cabeceras) cab.append(nodo("th", "", c));
  t.append(cab);
  for (const f of filas) { const tr = nodo("tr"); for (const v of f) { const td = nodo("td"); if (v instanceof Node) td.append(v); else td.textContent = String(v); tr.append(td); } t.append(tr); }
  const caja = nodo("div", "tabla-caja"); caja.append(t);
  return caja;
}
function textoBarra(k, n) { const p = n ? 100 * k / n : 0, [lo, hi] = wilson(k, n); return `${k} · ${pct(p)}  (${pct(100 * lo)}–${pct(100 * hi)})`; }
function itemBarra(etiqueta, k, n, color) { return { etiqueta, texto: textoBarra(k, n), pct: n ? 100 * k / n : 0, color }; }
function barra(etiqueta, k, n, color) {
  const p = n ? 100 * k / n : 0, [lo, hi] = wilson(k, n);
  const li = nodo("li", "puntaje"), cab = nodo("div", "puntaje-cab"), izq = nodo("span", "nom-cat"), punto = nodo("span", "punto-cat");
  punto.style.background = color; izq.append(punto, etiqueta);
  cab.append(izq, nodo("span", "num", `${k} · ${pct(p)}  (${pct(100 * lo)}–${pct(100 * hi)})`));
  const pista = nodo("div", "pista"), rel = nodo("div", "relleno");
  rel.style.setProperty("--c", color); rel.style.clipPath = `inset(0 ${100 - p}% 0 0 round 3px)`; rel.style.transition = "none";
  pista.append(rel); li.append(cab, pista);
  return li;
}
function kpi(valor, etiqueta, nota) {
  const k = nodo("div", "kpi"); k.append(nodo("p", "kpi-valor", valor), nodo("p", "kpi-et", etiqueta));
  if (nota) k.append(nodo("p", "kpi-nota", nota));
  return k;
}
function campoTexto(l, clave, etiqueta, tipo = "text") {
  const c = nodo("label", "campo"); c.append(nodo("span", "", etiqueta));
  const i = nodo("input"); i.type = tipo; i.value = l[clave] || "";
  i.addEventListener("change", () => { Lotes.actualizar(l.id, { [clave]: i.value }); pintarCabeceraImpresion(); });
  c.append(i);
  return c;
}
function descargar(nombre, texto, mime) {
  const url = URL.createObjectURL(new Blob([texto], { type: mime }));
  const a = nodo("a"); a.href = url; a.download = nombre; document.body.append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}
const nombreArchivo = (l) => `informe_${(l.codigo || "lote").replace(/[^\w.-]+/g, "_")}_${l.fecha || ""}`;

// ------------------------------------------------------------------ CSV (Excel en español: separador «;» y coma decimal)
function csv(l, tam, corte) {
  const c = (v) => { const s = typeof v === "number" ? (Number.isInteger(v) ? String(v) : num(v, 2).replace(/\s/g, "")) : String(v ?? ""); return /[;"\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s; };
  const filas = [];
  const f = (...v) => filas.push(v.map(c).join(";"));
  f("Informe del lote"); f("Código", l.codigo); f("Fecha", l.fecha); f("Zona o productor", l.origen); f("Variedad o clon", l.variedad); f("Notas", l.notas); f();
  if (tam) {
    f("TAMAÑO Y PESO"); f("Granos medidos", tam.N); f("Fotos", tam.fotos); f("Peso medio por grano (g)", tam.media); f("Desviación estándar (g)", tam.sd);
    f("Margen de error 95 % del promedio, t de Student (g)", tam.ic != null ? `±${num(tam.ic, 2)} (de ${num(tam.media - tam.ic, 2)} a ${num(tam.media + tam.ic, 2)})` : "");
    f("Error típico del método sin balanza (%)", tam.error ?? "calibrado con balanza"); f("Granos por 100 g", 100 / tam.media);
    f("Largo medio (mm)", tam.largo); f("Ancho medio (mm)", tam.ancho);
    for (const [k, et] of CLASES_TAM) f(`Tamaño ${et.toLowerCase()} (granos)`, tam.clases[k]);
    f();
  }
  if (corte) { f("NIVEL DE FERMENTACIÓN (prueba de corte)"); f("Granos evaluados", corte.total); for (const [k, et] of CATEGORIAS) f(et, corte.conteo[k], 100 * corte.conteo[k] / corte.total); f(); }
  const granos = l.resultados.tamano.flatMap((r) => (r.granos || []).map((g, i) => [r.archivo, i + 1, ...g]));
  if (granos.length) { f("DETALLE POR GRANO (tamaño y peso)"); f("Foto", "N.º", "Largo (mm)", "Ancho (mm)", "Peso estimado (g)", "Tamaño"); for (const g of granos) f(...g); }
  return "﻿" + filas.join("\r\n");
}

// ------------------------------------------------------------------ informe
const LIMITES = [
  ["marron_min", "Marrón (bien fermentado): mínimo", "%", "min"], ["parcialmente_purpura_max", "Parcialmente púrpura: máximo", "%", "max"],
  ["purpura_max", "Púrpura: máximo", "%", "max"], ["pizarroso_max", "Pizarroso: máximo", "%", "max"],
  ["granos100_max", "Granos por 100 g: máximo", "granos", "max"],
];

function pintarCabeceraImpresion() {
  const l = Lotes.actual(); if (!l) return;
  const p = $("cab-impresion"); if (!p) return;
  p.textContent = `Lote ${l.codigo} · ${l.fecha}${l.origen ? " · " + l.origen : ""}${l.variedad ? " · " + l.variedad : ""}`;
}

let ultimo = {};
function pintar() {
  ultimo = {};
  const l = Lotes.actual(), cont = $("informe"), vacio = $("sin-lote");
  $("sub").textContent = l ? `${l.codigo} · ${l.fecha}` : "Elija o cree un lote para empezar.";
  if (!l) { cont.hidden = true; vacio.hidden = false; return; }
  vacio.hidden = true; cont.hidden = false;

  const tam = agruparTamano(l.resultados.tamano), corte = agruparCorte(l.resultados.corte);
  ultimo = { tam, corte };
  const raiz = nodo("div", "inf");
  const cab = nodo("p", "solo-impresion", ""); cab.id = "cab-impresion"; raiz.append(cab);

  // barra de acciones (no se imprime)
  const barraAcc = nodo("div", "inf-acciones no-imprimir");
  const bPdf = nodo("button", "pildora", "Descargar PDF"); bPdf.type = "button"; bPdf.addEventListener("click", () => descargarPDF(l, bPdf));
  const bCsv = nodo("button", "enlace", "Descargar CSV (Excel)"); bCsv.type = "button"; bCsv.addEventListener("click", () => descargar(nombreArchivo(l) + ".csv", csv(l, tam, corte), "text/csv;charset=utf-8"));
  const bJson = nodo("button", "enlace", "Copia de seguridad de este lote"); bJson.type = "button";
  bJson.addEventListener("click", () => descargar(nombreArchivo(l) + ".json", JSON.stringify({ version: 1, lotes: { [l.id]: l } }, null, 1), "application/json"));
  const bCambiar = nodo("button", "enlace", "Cambiar de lote"); bCambiar.type = "button"; bCambiar.addEventListener("click", () => Lotes.abrirDialogo());
  barraAcc.append(bPdf, bCsv, bJson, bCambiar);
  raiz.append(barraAcc);

  // ficha del lote
  const ficha = nodo("div", "inf-ficha no-imprimir");
  ficha.append(campoTexto(l, "codigo", "Código del lote"), campoTexto(l, "fecha", "Fecha", "date"), campoTexto(l, "origen", "Zona o productor"), campoTexto(l, "variedad", "Variedad o clon"), campoTexto(l, "notas", "Notas"));
  raiz.append(ficha);

  // resumen
  const resumen = nodo("div", "kpis");
  resumen.append(
    kpi(tam ? `${num(tam.media, 2)} g` : "—", "Peso medio por grano", tam ? (tam.error ? `estimado, error típico ±${tam.error} %` : "calibrado con balanza") : "falta la etapa 1"),
    kpi(tam ? num(100 / tam.media, 0) : "—", "Granos por 100 g", tam ? `${tam.N} granos medidos` : ""),
    kpi(corte ? pct(100 * corte.conteo.marron / corte.total) : "—", "Marrón en la prueba de corte", corte ? `${corte.total} granos cortados` : "falta la etapa 2"),
  );
  raiz.append(resumen);

  // tamaño y peso
  if (tam) {
    const lista = nodo("ul", "puntajes"); const col = { pequeno: "#ff9f0a", mediano: "#34c759", grande: "#0a84ff" };
    for (const [k, et] of CLASES_TAM) lista.append(barra(et, tam.clases[k], tam.N, col[k]));
    const filas = [
      ["Granos medidos", `${tam.N} (${tam.fotos} ${tam.fotos === 1 ? "foto" : "fotos"})${tam.noMedidos ? ` · ${tam.noMedidos} no medidos` : ""}`],
      ["Peso medio por grano", `${num(tam.media, 2)} ± ${tam.ic != null ? num(tam.ic, 2) : "—"} g (media ± margen, IC 95 % con t de Student)`],
      ["Variación entre granos", `desviación ${num(tam.sd, 2)} g · coeficiente de variación ${pct(100 * tam.cv)}`],
      ["Granos por 100 g", tam.error ? `${num(100 / tam.media, 0)} (rango de ±1 error típico: ${num(100 / (tam.media * (1 + tam.error / 100)), 0)} a ${num(100 / (tam.media * (1 - tam.error / 100)), 0)}; es aproximado, no un intervalo de confianza)` : num(100 / tam.media, 0)],
      ["Largo × ancho medio", `${num(tam.largo, 1)} × ${num(tam.ancho, 1)} mm`],
    ];
    ultimo.filasTam = filas;
    raiz.append(seccion("Tamaño y peso", tabla(["Dato", "Valor"], filas), nodo("p", "inf-sub", "Reparto por tamaño (porcentaje, con intervalo de 95 %)"), lista, listaFotos(l, "tamano", (r) => `${r.archivo || "foto"} · ${r.n} granos · ${num(r.peso_medio_g, 2)} g`)));
  }
  // fermentación
  if (corte) {
    const colores = { marron: "#a8693b", parcialmente_purpura: "#b86f9e", purpura: "#7b3fa0", pizarroso: "#6e6e73" };
    const lista = nodo("ul", "puntajes");
    for (const [k, et] of CATEGORIAS) lista.append(barra(et, corte.conteo[k], corte.total, colores[k]));
    const avance = nodo("p", "inf-nota", `Granos evaluados: ${corte.total} de 300 que recomienda la prueba de corte (ISO 1114)${corte.total < 300 ? ". Con menos granos el intervalo de confianza es más ancho." : "."}`);
    raiz.append(seccion("Nivel de fermentación (prueba de corte)", lista, avance, listaFotos(l, "corte", (r) => `${r.archivo || "foto"} · ${r.total} granos`)));
  }
  if (!tam && !corte) raiz.append(seccion("Sin resultados todavía", nodo("p", "inf-nota", "Mida o clasifique en las etapas 1 y 2 y use «Añadir al informe del lote».")));

  // límites y cumplimiento
  const lim = l.limites || {};
  const inputs = {}; const grid = nodo("div", "inf-ficha");
  for (const [k, et, unidad] of LIMITES) {
    const c = nodo("label", "campo"); c.append(nodo("span", "", `${et} (${unidad})`));
    const i = nodo("input"); i.type = "number"; i.step = "0.1"; i.min = "0"; i.value = lim[k] ?? ""; i.placeholder = "Sin límite";
    i.addEventListener("change", () => { const nuevo = { ...(Lotes.obtener(l.id).limites || {}) }; if (i.value === "") delete nuevo[k]; else nuevo[k] = parseFloat(i.value); Lotes.actualizarLimites(l.id, nuevo); pintarVeredictos(); });
    inputs[k] = i; c.append(i); grid.append(c);
  }
  const tablaV = nodo("div"); tablaV.id = "veredictos";
  raiz.append(seccion("Límites de su norma o comprador",
    nodo("p", "inf-nota no-imprimir", "Escriba los límites que le exige su comprador o su norma (el sistema no trae valores por defecto). Con el intervalo de confianza del 95 %, cada fila dice si cumple, no cumple o si la muestra aún no alcanza para concluir."),
    grid, tablaV));
  function pintarVeredictos() {
    const L = Lotes.obtener(l.id).limites || {}, filas = [];
    const poner = (k, et, valor, ic, unidad, tipo) => {
      if (L[k] == null) return;
      filas.push([et, valor == null ? "—" : `${unidad === "%" ? pct(valor) : num(valor, 0)}${ic ? ` (${unidad === "%" ? pct(ic[0]) + "–" + pct(ic[1]) : num(ic[0], 0) + "–" + num(ic[1], 0)})` : ""}`,
        `${tipo === "min" ? "≥" : "≤"} ${num(L[k], 1)} ${unidad}`, valor == null ? "Sin datos" : veredicto(tipo, ic || [valor, valor], L[k])]);
    };
    for (const [k, et] of CATEGORIAS) {
      const tipo = k === "marron" ? "min" : "max", cl = k + (tipo === "min" ? "_min" : "_max");
      const ic = corte ? wilson(corte.conteo[k], corte.total).map((x) => 100 * x) : null;
      poner(cl, et, corte ? 100 * corte.conteo[k] / corte.total : null, ic, "%", tipo);
    }
    if (tam) { const e = (tam.error || 0) / 100; poner("granos100_max", "Granos por 100 g", 100 / tam.media, [100 / (tam.media * (1 + e)), 100 / (tam.media * (1 - e))], "granos", "max"); }
    else poner("granos100_max", "Granos por 100 g", null, null, "granos", "max");
    ultimo.veredictos = filas;
    tablaV.replaceChildren(filas.length ? tabla(["Indicador", "Valor (intervalo 95 %)", "Límite", "Resultado (referencial)"], filas.map((f) => { const s = nodo("span", "veredicto " + (f[3] === "Cumple" ? "ok" : f[3] === "No cumple" ? "no" : "dud"), f[3]); return [f[0], f[1], f[2], s]; })) : nodo("p", "inf-nota", "Sin límites escritos."));
  }
  pintarVeredictos();

  // avisos
  const av = [];
  if (!tam) av.push("Falta el tamaño y peso del lote (etapa 1).");
  if (tam && tam.error) av.push(`El peso se estima sin balanza: error típico de ±${tam.error} %. Con una pesada de referencia queda calibrado.`);
  if (tam && tam.N < 30) av.push(`Solo ${tam.N} granos medidos; para el peso medio de un lote conviene medir de 30 a 100 granos elegidos al azar (cuarteo).`);
  if (tam && tam.hojaRara) av.push("En alguna foto el largo medio no es habitual en cacao seco: revise que el tamaño de hoja elegido sea el real.");
  if (corte) av.push("El modelo del corte se entrenó con imágenes de tinte verdoso; con fotos de color natural el resultado puede ser poco fiable y no se ha validado con granos de su zona." + (corte.fondoQuitado ? " En alguna foto se quitó el fondo automáticamente." : ""));
  if (corte && corte.total < 300) av.push(`La prueba de corte tiene ${corte.total} granos; la norma recomienda 300.`);
  av.push("Los veredictos Cumple / No cumple / No concluyente son referenciales: el sistema no está validado con lotes locales y no sustituye un dictamen comercial.");
  av.push("Las fotos de un mismo lote solo suman información si los granos son distintos y se tomaron al azar del lote; el error del modelo de peso es sistemático y no se reduce midiendo más granos.");
  av.push("El nivel de fermentación es una lectura visual del grano cortado, no un análisis bioquímico. El informe no mide humedad ni sabor y no sustituye una evaluación sensorial ni de laboratorio.");
  ultimo.avisos = av;
  const ul = nodo("ul", "inf-avisos"); for (const a of av) ul.append(nodo("li", "", a));
  raiz.append(seccion("Avisos y límites de este informe", ul));
  raiz.append(nodo("p", "inf-pie", `Generado el ${new Date().toLocaleString("es")} · Sistema de calidad del cacao (prototipo)`));

  cont.replaceChildren(raiz);
  pintarCabeceraImpresion();
}

function documentoPDF(l) {
  const { tam, corte } = ultimo, secs = [];
  const colTam = { pequeno: "#ff9f0a", mediano: "#34c759", grande: "#0a84ff" };
  const colCorte = { marron: "#a8693b", parcialmente_purpura: "#b86f9e", purpura: "#7b3fa0", pizarroso: "#6e6e73" };
  if (tam) secs.push({ titulo: "Tamaño y peso", bloques: [
    { tipo: "tabla", cabeceras: ["Dato", "Valor"], filas: ultimo.filasTam || [] },
    { tipo: "barras", titulo: "Reparto por tamaño (porcentaje, con intervalo de 95 %)", items: CLASES_TAM.map(([k, et]) => itemBarra(et, tam.clases[k], tam.N, colTam[k])) },
  ] });
  if (corte) secs.push({ titulo: "Nivel de fermentación (prueba de corte)", bloques: [
    { tipo: "barras", items: CATEGORIAS.map(([k, et]) => itemBarra(et, corte.conteo[k], corte.total, colCorte[k])) },
    { tipo: "parrafo", texto: `Granos evaluados: ${corte.total} de 300 que recomienda la prueba de corte (ISO 1114).` },
  ] });
  const ver = ultimo.veredictos || [];
  if (ver.length) secs.push({ titulo: "Límites de su norma o comprador", bloques: [{ tipo: "tabla", cabeceras: ["Indicador", "Valor (intervalo 95 %)", "Límite", "Resultado (referencial)"], filas: ver }] });
  secs.push({ titulo: "Avisos y límites de este informe", bloques: [{ tipo: "lista", items: ultimo.avisos || [] }] });
  return {
    archivo: nombreArchivo(l), titulo: `Informe del lote ${l.codigo}`, subtitulo: `${l.fecha}${l.origen ? " · " + l.origen : ""}${l.variedad ? " · " + l.variedad : ""}`,
    pie: `Lote ${l.codigo} · generado el ${new Date().toLocaleDateString("es")} · Calidad del cacao (prototipo)`,
    ficha: [["Código del lote", l.codigo], ["Fecha", l.fecha], ["Zona o productor", l.origen], ["Variedad o clon", l.variedad], ["Notas", l.notas]],
    kpis: [
      { valor: tam ? `${num(tam.media, 2)} g` : "—", etiqueta: "Peso medio por grano", nota: tam ? (tam.error ? `estimado, ±${tam.error} %` : "calibrado con balanza") : "" },
      { valor: tam ? num(100 / tam.media, 0) : "—", etiqueta: "Granos por 100 g", nota: tam ? `${tam.N} granos medidos` : "" },
      { valor: corte ? pct(100 * corte.conteo.marron / corte.total) : "—", etiqueta: "Marrón en el corte", nota: corte ? `${corte.total} granos` : "" },
    ],
    secciones: secs,
  };
}
async function descargarPDF(l, boton) {
  const texto = boton.textContent; boton.disabled = true; boton.textContent = "Generando PDF…";
  try {
    const r = await fetch(API + "/informe/pdf", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(documentoPDF(l)) });
    if (!r.ok) { const j = await r.json().catch(() => ({})); throw new Error(j.detalle || `Error ${r.status}`); }
    const url = URL.createObjectURL(await r.blob());
    const a = nodo("a"); a.href = url; a.download = nombreArchivo(l) + ".pdf"; document.body.append(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 3000);
  } catch (e) {
    alert(e instanceof TypeError ? `No se pudo conectar con el servicio (${API}). Inicie el backend y vuelva a intentar.` : "No se pudo generar el PDF: " + e.message);
  } finally { boton.disabled = false; boton.textContent = texto; }
}

function listaFotos(l, etapa, texto) {
  const lista = l.resultados[etapa];
  const d = nodo("details", "inf-fotos no-imprimir"); d.append(nodo("summary", "", `Resultados añadidos (${lista.length})`));
  const ul = nodo("ul");
  for (const r of lista) {
    const li = nodo("li"), b = nodo("button", "enlace", "Quitar"); b.type = "button";
    b.addEventListener("click", () => { Lotes.quitarResultado(l.id, etapa, r.rid); pintar(); });
    li.append(nodo("span", "", `${new Date(r.t).toLocaleString("es")} · ${texto(r)}`), " ", b); ul.append(li);
  }
  d.append(ul);
  return d;
}

// ------------------------------------------------------------------ historial
function pintarHistorial() {
  const lotes = Lotes.listar(), act = Lotes.actual(), cont = $("historial-tabla");
  if (!lotes.length) { cont.replaceChildren(nodo("p", "inf-nota", "Aún no hay lotes guardados.")); return; }
  const filas = lotes.map((l) => {
    const tam = agruparTamano(l.resultados.tamano), corte = agruparCorte(l.resultados.corte);
    const abrir = nodo("button", "enlace", l.id === act?.id ? "Abierto" : "Abrir"); abrir.type = "button"; abrir.disabled = l.id === act?.id;
    abrir.addEventListener("click", () => Lotes.establecerActual(l.id));
    const borrar = nodo("button", "enlace", "Eliminar"); borrar.type = "button";
    borrar.addEventListener("click", () => { if (confirm(`¿Eliminar el lote «${l.codigo}» y todos sus resultados? No se puede deshacer.`)) Lotes.eliminar(l.id); });
    const acc = nodo("span"); acc.append(abrir, " ", borrar);
    return [l.codigo, l.fecha, tam ? tam.N : "—", tam ? `${num(tam.media, 2)} g` : "—", corte ? `${pct(100 * corte.conteo.marron / corte.total)} (${corte.total})` : "—", acc];
  });
  cont.replaceChildren(tabla(["Lote", "Fecha", "Granos medidos", "Peso medio", "Marrón (cortados)", ""], filas));
}

$("importar-json").addEventListener("change", async (e) => {
  const f = e.target.files[0]; if (!f) return;
  try { const n = Lotes.importar(await f.text()); alert(`Se importaron ${n} lote(s).`); } catch (err) { alert("No se pudo importar: " + err.message); }
  e.target.value = "";
});
$("exportar-todo").addEventListener("click", () => descargar(`copia_lotes_${Lotes.hoy()}.json`, Lotes.exportar(), "application/json"));
$("elegir-lote").addEventListener("click", () => Lotes.abrirDialogo());
window.addEventListener("lote-cambiado", () => { pintar(); pintarHistorial(); });
pintar(); pintarHistorial();
