"use strict";

// Mezcla por categoría de fermentación: una barra apilada al 100 % y su leyenda con cantidad y porcentaje.
// Se usa en el conteo del corte (app.js) y en el tablero (tablero.js).
window.Barra = (() => {
  const CATEGORIAS = [["marron", "Marrón"], ["parcialmente_purpura", "Parcialmente púrpura"], ["purpura", "Púrpura"], ["pizarroso", "Pizarroso"]];
  const nombre = Object.fromEntries(CATEGORIAS);
  const el = (tag, clase, texto) => {
    const n = document.createElement(tag);
    if (clase) n.className = clase;
    if (texto !== undefined) n.textContent = texto;
    return n;
  };

  // conteo: { marron: n, ... }; opciones: { animar, alEntrar(categoria|null) }
  function crear(conteo, opciones = {}) {
    const total = CATEGORIAS.reduce((a, [k]) => a + (conteo[k] || 0), 0);
    const caja = el("div", "barra" + (opciones.animar === false ? "" : " partir"));
    const apilada = el("div", "apilada");
    apilada.setAttribute("aria-hidden", "true"); // la leyenda dice lo mismo en texto
    const leyenda = el("ul", "leyenda");
    const tramos = {};

    const resaltar = (k) => {
      for (const [c, t] of Object.entries(tramos)) t.style.opacity = k && c !== k ? ".25" : "";
      if (opciones.alEntrar) opciones.alEntrar(k);
    };

    for (const [k, texto] of CATEGORIAS) {
      const n = conteo[k] || 0;
      const pc = total ? `${(100 * n / total).toLocaleString("es", { maximumFractionDigits: 1 })} %` : "—";
      if (n) {
        const t = el("i");
        t.style.setProperty("--c", `var(--${k})`);
        t.style.setProperty("--n", String(n));
        t.title = `${texto}: ${n} (${pc})`;
        t.addEventListener("pointerenter", () => resaltar(k));
        t.addEventListener("pointerleave", () => resaltar(null));
        tramos[k] = t;
        apilada.append(t);
      }
      const li = el("li");
      li.tabIndex = 0;
      const marca = el("span", "cl");
      marca.style.setProperty("--c", `var(--${k})`);
      li.append(marca, el("span", "", texto), el("b", "", String(n)), el("span", "pc", pc));
      li.addEventListener("pointerenter", () => resaltar(k));
      li.addEventListener("focus", () => resaltar(k));
      for (const ev of ["pointerleave", "blur"]) li.addEventListener(ev, () => resaltar(null));
      leyenda.append(li);
    }
    caja.append(apilada, leyenda);
    return caja;
  }

  return { crear, CATEGORIAS, nombre };
})();
