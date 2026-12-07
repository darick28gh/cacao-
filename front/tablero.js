"use strict";

// Tablero: reúne lo guardado en los lotes (localStorage) y lo muestra en cifras, un histograma, la mezcla del corte y el historial.
// Solo muestra datos guardados: sin ellos, cada bloque queda vacío e indica qué hacer para llenarlo.
(() => {
  const $ = (id) => document.getElementById(id);
  const num = (x, d = 1) => (x == null || Number.isNaN(x) ? "—" : Number(x).toLocaleString("es", { minimumFractionDigits: d, maximumFractionDigits: d }));
  const CLAVES = Barra.CATEGORIAS.map(([k]) => k);
  const SVG = "http://www.w3.org/2000/svg";
  const TODOS = "__todos__";

  function nodo(tag, clase, texto) {
    const n = document.createElement(tag);
    if (clase) n.className = clase;
    if (texto !== undefined) n.textContent = texto;
    return n;
  }
  function svg(tag, attrs, texto) {
    const n = document.createElementNS(SVG, tag);
    for (const [k, v] of Object.entries(attrs || {})) n.setAttribute(k, v);
    if (texto !== undefined) n.textContent = texto;
    return n;
  }
  let contador = 0;
  function ayuda(texto, etiqueta) {
    const id = "tbtip-" + ++contador, caja = nodo("span", "ayuda"), b = nodo("button", "info");
    b.type = "button"; b.setAttribute("aria-describedby", id); b.setAttribute("aria-label", etiqueta);
    const s = svg("svg", { "aria-hidden": "true" }); s.append(svg("use", { href: "#i-info" })); b.append(s);
    const t = nodo("span", "tip", texto); t.id = id; t.setAttribute("role", "tooltip");
    caja.append(b, t);
    return caja;
  }

  // ---------------------------------------------------------------- datos
  let dias = 0, elegido = null;

  function dentro(r) {
    if (!dias) return true;
    const t = Date.parse(r.t); return Number.isNaN(t) || Date.now() - t <= dias * 864e5;
  }
  function resumenLote(l) {
    const tam = (l.resultados.tamano || []).filter(dentro), cor = (l.resultados.corte || []).filter(dentro);
    return { lote: l, tam, cor, ...agruparTamano(tam), corte: agruparCorte(cor) };
  }
  function agruparTamano(lista) {
    const N = lista.reduce((a, r) => a + (r.n || 0), 0);
    if (!N) return { N: 0, fotos: 0, granos: [] };
    const media = lista.reduce((a, r) => a + r.n * r.peso_medio_g, 0) / N;
    const ss = lista.reduce((a, r) => a + (r.n - 1) * (r.peso_sd_g || 0) ** 2 + r.n * (r.peso_medio_g - media) ** 2, 0);
    const calibrado = lista.every((r) => r.calibrado);
    return {
      N, fotos: lista.length, media, sd: N > 1 ? Math.sqrt(ss / (N - 1)) : 0,
      largo: lista.reduce((a, r) => a + r.n * r.largo_medio_mm, 0) / N, ancho: lista.reduce((a, r) => a + r.n * r.ancho_medio_mm, 0) / N,
      calibrado, error: calibrado ? null : Math.max(...lista.map((r) => r.error_tipico_pct || 18)),
      granos: lista.flatMap((r) => (r.granos || []).map((g) => g[2])).filter((x) => Number.isFinite(x)),
    };
  }
  function agruparCorte(lista) {
    const conteo = Object.fromEntries(CLAVES.map((k) => [k, lista.reduce((a, r) => a + ((r.conteo && r.conteo[k]) || 0), 0)]));
    const total = Object.values(conteo).reduce((a, b) => a + b, 0);
    return total ? { conteo, total, fotos: lista.length } : null;
  }
  function juntar(resumenes) {
    const tam = resumenes.flatMap((r) => r.tam), cor = resumenes.flatMap((r) => r.cor);
    return { tam, cor, ...agruparTamano(tam), corte: agruparCorte(cor) };
  }

  // ---------------------------------------------------------------- piezas
  function vacio(texto, cta) {
    const v = nodo("div", "tb-vacio", texto);
    if (cta) { const a = nodo("a", "pildora sec", cta[0]); a.href = cta[1]; v.append(a); }
    return v;
  }
  function pintarMezcla(g) {
    const c = $("tb-mezcla"); c.replaceChildren();
    if (!g.corte) { c.append(vacio("Aún no hay granos cortados clasificados.", ["Clasificar granos cortados", "index.html"])); return; }
    c.append(Barra.crear(g.corte.conteo));
    const pie = nodo("p", "tb-pie"), s = nodo("span", "", "Lectura visual del grano cortado ");
    s.append(ayuda("Categoría de fermentación según la apariencia interna de cada grano. No es un porcentaje de fermentación ni un dictamen.", "Cómo leer la mezcla"));
    pie.append(s); c.append(pie);
  }
  function tarjeta(et, valor, unidad, nota, tip) {
    const d = nodo("div", "kpi-t"), e = nodo("p", "et", et);
    if (tip) e.append(ayuda(tip[0], tip[1]));
    const v = nodo("p", "val", valor); if (unidad) v.append(nodo("small", "", unidad));
    d.append(e, v, nodo("p", "nota", nota));
    return d;
  }
  function pintarCifras(g) {
    const fotos = (n) => `en ${n} ${n === 1 ? "foto" : "fotos"}`;
    $("tb-kpis").replaceChildren(
      tarjeta("Granos medidos", g.N ? num(g.N, 0) : "—", "", g.N ? fotos(g.fotos) : "sin mediciones"),
      tarjeta("Peso medio", g.N ? num(g.media, 2) : "—", g.N ? "g" : "", !g.N ? "sin mediciones" : g.calibrado ? "calibrado con balanza" : `estimado, ±${g.error} %`,
        g.N && !g.calibrado ? ["Estimado a partir de las medidas, sin balanza. Con una pesada de referencia queda calibrado.", "Cómo se obtuvo el peso"] : null),
      tarjeta("Largo medio", g.N ? num(g.largo, 1) : "—", g.N ? "mm" : "", g.N ? `ancho ${num(g.ancho, 1)} mm` : "sin mediciones"),
      tarjeta("Granos cortados", g.corte ? num(g.corte.total, 0) : "—", "", g.corte ? fotos(g.corte.fotos) : "sin clasificar"),
    );
  }
  function pintarHisto(g) {
    const c = $("tb-histo"); c.replaceChildren();
    const w = g.granos || [];
    if (w.length < 5) { c.append(vacio(w.length ? "Con menos de 5 granos el histograma no dice nada: mida más granos." : "Aún no hay pesos por grano.", ["Medir tamaño y peso", "tamano.html"])); return; }
    const lo = Math.min(...w), hi = Math.max(...w), k = Math.min(14, Math.max(6, Math.round(Math.sqrt(w.length) * 1.6))), paso = (hi - lo) / k || 1;
    const cub = new Array(k).fill(0); for (const x of w) cub[Math.min(k - 1, Math.floor((x - lo) / paso))]++;
    const caja = nodo("div", "grafico"), globo = nodo("div", "globo"); globo.hidden = true;
    const W = Math.max(280, Math.min(720, c.clientWidth || 640)), H = 240, ml = 28, mr = 6, mt = 26, mb = 24, aw = W - ml - mr, ah = H - mt - mb;
    const tope = Math.ceil(Math.max(...cub) / 5) * 5, bw = aw / k;
    const s = svg("svg", { class: "histo", viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": `Histograma de ${w.length} pesos entre ${num(lo, 2)} y ${num(hi, 2)} gramos, media ${num(g.media, 2)} gramos` });
    for (const v of [0, tope / 2, tope]) {
      const y = mt + ah - (v / tope) * ah;
      s.append(svg("line", { class: "rej", x1: ml, x2: ml + aw, y1: y, y2: y }));
      if (Number.isInteger(v)) s.append(svg("text", { x: ml - 7, y: y + 4, "text-anchor": "end" }, String(v)));
    }
    cub.forEach((n, i) => {
      const h = (n / tope) * ah, x = ml + i * bw + 1, an = Math.max(1, bw - 2), y = mt + ah - h, r = Math.min(4, h, an / 2);
      const grupo = svg("g", {});
      grupo.append(svg("rect", { class: "zona-col", x: ml + i * bw, y: mt, width: bw, height: ah }));
      if (n) grupo.append(svg("path", { class: "col", d: `M${x} ${mt + ah}V${y + r}q0 ${-r} ${r} ${-r}h${an - 2 * r}q${r} 0 ${r} ${r}V${mt + ah}z` }));
      grupo.addEventListener("pointerenter", () => {
        globo.textContent = `${num(lo + i * paso, 2)} a ${num(lo + (i + 1) * paso, 2)} g · ${n} ${n === 1 ? "grano" : "granos"}`;
        const f = s.getBoundingClientRect().width / W;
        globo.style.left = `${Math.min(Math.max((x + an / 2) * f, 80), W * f - 80)}px`; globo.style.top = `${y * f - 6}px`;
        globo.hidden = false;
      });
      grupo.addEventListener("pointerleave", () => { globo.hidden = true; });
      s.append(grupo);
    });
    for (const [v, a] of [[lo, "start"], [(lo + hi) / 2, "middle"], [hi, "end"]]) s.append(svg("text", { x: ml + ((v - lo) / (hi - lo || 1)) * aw, y: H - 5, "text-anchor": a }, num(v, 2) + " g"));
    if (g.media >= lo && g.media <= hi) {
      const x = ml + ((g.media - lo) / (hi - lo || 1)) * aw;
      s.append(svg("line", { class: "media", x1: x, x2: x, y1: 16, y2: mt + ah }), svg("text", { class: "t-media", x, y: 11, "text-anchor": x > W - 100 ? "end" : x < 100 ? "start" : "middle" }, `media ${num(g.media, 2)} g`));
    }
    caja.append(s, globo);
    const pie = nodo("p", "tb-pie"), disp = nodo("span", "", `Dispersión ± ${num(g.sd, 2)} g `);
    disp.append(ayuda("Desviación estándar entre granos. Más baja significa un lote más parejo.", "Qué es la dispersión"));
    pie.append(disp, nodo("span", "", `${num(100 / g.media, 0)} granos por 100 g`));
    c.append(caja, pie);
  }
  function mini(corte) {
    if (!corte) return "—";
    const m = nodo("span", "mini"); m.title = Barra.CATEGORIAS.map(([k, t]) => `${t}: ${corte.conteo[k]}`).join(" · ");
    for (const k of CLAVES) { const i = nodo("i"); i.style.setProperty("--c", `var(--${k})`); i.style.setProperty("--n", String(corte.conteo[k] || 0)); m.append(i); }
    return m;
  }
  function pintarHistorial(res) {
    const c = $("tb-hist"); c.replaceChildren();
    const filas = res.filter((r) => !dias || r.tam.length || r.cor.length);
    if (!filas.length) { c.append(res.length ? vacio("Ningún lote tiene resultados en este periodo.") : vacio("Aún no hay lotes guardados.", ["Medir el primer lote", "tamano.html"])); return; }
    const t = nodo("table", "tb-tabla"), cab = nodo("tr");
    for (const h of ["Lote", "Fecha", "Origen", "Granos medidos", "Peso medio", "Mezcla del corte", "Fotos"]) cab.append(nodo("th", "", h));
    const th = nodo("thead"); th.append(cab); t.append(th);
    const tb = nodo("tbody");
    for (const r of filas) {
      const tr = nodo("tr"); tr.tabIndex = 0;
      tr.setAttribute("aria-selected", String(elegido === r.lote.id));
      const ir = () => { elegido = r.lote.id; $("tb-lote").value = elegido; pintar(); };
      tr.addEventListener("click", ir);
      tr.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); ir(); } });
      const td = (v) => { const x = nodo("td"); if (v instanceof Node) x.append(v); else x.textContent = v; return x; };
      tr.append(td(r.lote.codigo), td(r.lote.fecha || "—"), td(r.lote.origen || "—"), td(r.N ? num(r.N, 0) : "—"), td(r.N ? num(r.media, 2) + " g" : "—"), td(mini(r.corte)), td(String((r.tam.length || 0) + (r.cor.length || 0))));
      tb.append(tr);
    }
    t.append(tb); c.append(t);
  }

  // ---------------------------------------------------------------- orquestación
  function llenarSelector(lotes) {
    const sel = $("tb-lote"); sel.replaceChildren();
    sel.append(new Option("Todos los lotes", TODOS));
    for (const l of lotes) sel.append(new Option(`${l.codigo} · ${l.fecha || ""}`, l.id));
    sel.value = elegido && lotes.some((l) => l.id === elegido) ? elegido : TODOS;
    elegido = sel.value === TODOS ? null : sel.value;
  }
  function pintar() {
    const lotes = Lotes.listar();
    llenarSelector(lotes);
    $("tb-lote").disabled = !lotes.length;
    const res = lotes.map(resumenLote);
    const sel = elegido ? res.filter((r) => r.lote.id === elegido) : res;
    const g = juntar(sel);
    pintarCifras(g); pintarHisto(g); pintarMezcla(g); pintarHistorial(res);
  }

  $("tb-lote").addEventListener("change", (e) => { elegido = e.target.value === TODOS ? null : e.target.value; pintar(); });
  for (const b of document.querySelectorAll(".periodo button")) {
    b.addEventListener("click", () => {
      dias = Number(b.dataset.dias);
      for (const o of document.querySelectorAll(".periodo button")) o.setAttribute("aria-pressed", String(o === b));
      pintar();
    });
  }
  window.addEventListener("lote-cambiado", pintar);
  window.addEventListener("storage", pintar);
  let temporizador, ancho = innerWidth;
  window.addEventListener("resize", () => { clearTimeout(temporizador); temporizador = setTimeout(() => { if (innerWidth !== ancho) { ancho = innerWidth; pintar(); } }, 200); });
  const a = Lotes.actual(); if (a) elegido = a.id;
  pintar();
})();
