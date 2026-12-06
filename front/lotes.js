"use strict";

// Lotes de trabajo: guardan en el navegador (localStorage) los resultados de las tres etapas para armar el informe del lote.
// Los datos viven solo en este navegador: para llevarlos a otro equipo hay que descargar la copia de seguridad (JSON) en la página del informe.
window.Lotes = (() => {
  const CLAVE = "cacao.lotes.v1", ACTUAL = "cacao.lote.actual.v1";
  const hoy = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; };

  function nodo(tag, clase, texto) {
    const n = document.createElement(tag);
    if (clase) n.className = clase;
    if (texto !== undefined) n.textContent = texto;
    return n;
  }
  function leer() { try { return JSON.parse(localStorage.getItem(CLAVE)) || {}; } catch { return {}; } }
  function escribir(obj) {
    try { localStorage.setItem(CLAVE, JSON.stringify(obj)); return true; }
    catch { alert("No se pudo guardar en este navegador (almacenamiento lleno o bloqueado). Descargue una copia de seguridad desde el informe."); return false; }
  }
  const listar = () => Object.values(leer()).sort((a, b) => (b.creado || 0) - (a.creado || 0));
  const obtener = (id) => leer()[id] || null;
  function actual() { try { return obtener(localStorage.getItem(ACTUAL)); } catch { return null; } }
  function avisar() { window.dispatchEvent(new CustomEvent("lote-cambiado")); }
  function establecerActual(id) { try { localStorage.setItem(ACTUAL, id); } catch { /* sin almacenamiento */ } avisar(); }

  function crear(datos) {
    const todos = leer(), id = "l" + Date.now().toString(36) + Math.random().toString(36).slice(2, 5);
    todos[id] = {
      id, creado: Date.now(), codigo: (datos.codigo || "").trim() || `Lote ${Object.keys(todos).length + 1}`, fecha: datos.fecha || hoy(),
      origen: datos.origen || "", variedad: datos.variedad || "", notas: datos.notas || "", limites: {},
      resultados: { tamano: [], corte: [] },
    };
    if (escribir(todos)) { establecerActual(id); return todos[id]; }
    return null;
  }
  function actualizar(id, parcial) {
    const todos = leer(); if (!todos[id]) return;
    Object.assign(todos[id], parcial); escribir(todos); avisar();
  }
  function actualizarLimites(id, limites) {
    const todos = leer(); if (!todos[id]) return;
    todos[id].limites = limites; escribir(todos);
  }
  function eliminar(id) {
    const todos = leer(); delete todos[id]; escribir(todos);
    try { if (localStorage.getItem(ACTUAL) === id) localStorage.removeItem(ACTUAL); } catch { /* nada */ }
    avisar();
  }
  function agregar(etapa, resumen) {
    const l = actual(); if (!l) return null;
    const todos = leer(), r = { rid: "r" + Date.now().toString(36) + Math.random().toString(36).slice(2, 4), t: new Date().toISOString(), ...resumen };
    todos[l.id].resultados[etapa].push(r);
    return escribir(todos) ? todos[l.id] : null;
  }
  function quitarResultado(id, etapa, rid) {
    const todos = leer(); if (!todos[id]) return;
    todos[id].resultados[etapa] = todos[id].resultados[etapa].filter((r) => r.rid !== rid); escribir(todos);
  }
  const exportar = () => JSON.stringify({ version: 1, exportado: new Date().toISOString(), lotes: leer() }, null, 1);
  function importar(texto) {
    const j = JSON.parse(texto);
    if (!j || typeof j.lotes !== "object") throw new Error("No es una copia de seguridad válida.");
    const todos = leer(); let n = 0;
    for (const l of Object.values(j.lotes)) {
      if (!l || !l.id || !l.resultados) continue;
      todos[todos[l.id] ? l.id + "-i" + Date.now().toString(36) : l.id] = { ...l, id: todos[l.id] ? l.id + "-i" + Date.now().toString(36) : l.id }; n++;
    }
    escribir(todos); avisar(); return n;
  }

  // ------------------------------------------------------------ ventana para elegir o crear el lote de trabajo
  let dialogo = null, despues = null;
  function abrirDialogo(alElegir) {
    despues = alElegir || null;
    if (!dialogo) {
      dialogo = nodo("dialog", "dialogo-lote");
      dialogo.addEventListener("close", () => { if (despues && actual()) { const f = despues; despues = null; f(); } despues = null; });
      document.body.append(dialogo);
    }
    dialogo.replaceChildren();
    const h = nodo("h2", "", "Lote de trabajo");
    const p = nodo("p", "nota-inf", "Lo que añada al informe se guarda en el lote elegido. Cada lote es una compra o partida de cacao.");
    const form = nodo("form"); form.method = "dialog";
    const lotes = listar();
    if (lotes.length) {
      const c = nodo("label", "campo"); c.append(nodo("span", "", "Usar un lote guardado"));
      const sel = nodo("select"); sel.id = "lote-sel";
      for (const l of lotes) { const o = new Option(`${l.codigo} · ${l.fecha}`, l.id); if (actual() && actual().id === l.id) o.selected = true; sel.append(o); }
      const usar = nodo("button", "enlace", "Usar este lote"); usar.type = "button";
      usar.addEventListener("click", () => { establecerActual(sel.value); dialogo.close(); });
      c.append(sel); form.append(c, usar);
    }
    const t2 = nodo("h3", "", "Nuevo lote");
    const campos = [["codigo", "Código del lote *", "text", "Ej. SM-2026-014"], ["fecha", "Fecha", "date", ""], ["origen", "Zona o productor", "text", "Ej. Tocache, Cooperativa X"], ["variedad", "Variedad o clon", "text", "Ej. CCN-51"], ["notas", "Notas", "text", ""]];
    const inputs = {};
    for (const [k, et, tipo, ph] of campos) {
      const c = nodo("label", "campo"); c.append(nodo("span", "", et));
      const i = nodo("input"); i.type = tipo; i.placeholder = ph; if (k === "fecha") i.value = hoy();
      inputs[k] = i; c.append(i); form.append(c);
    }
    const crearBtn = nodo("button", "pildora", "Crear lote y usarlo"); crearBtn.type = "button";
    crearBtn.addEventListener("click", () => {
      if (!inputs.codigo.value.trim()) { inputs.codigo.focus(); inputs.codigo.setAttribute("aria-invalid", "true"); return; }
      const l = crear(Object.fromEntries(Object.entries(inputs).map(([k, i]) => [k, i.value])));
      if (l) dialogo.close();
    });
    const cerrar = nodo("button", "enlace", "Cancelar"); cerrar.type = "button";
    cerrar.addEventListener("click", () => { despues = null; dialogo.close(); });
    const fila = nodo("div", "acciones-inf"); fila.append(crearBtn, cerrar);
    form.prepend(t2); form.append(fila);
    dialogo.append(h, p, form);
    dialogo.showModal();
  }

  // ------------------------------------------------------------ botón en la barra superior
  function etiquetaBarra() {
    const b = document.getElementById("lote-barra"); if (!b) return;
    const l = actual();
    b.textContent = l ? `Lote: ${l.codigo}` : "Elegir lote";
    b.title = l ? "Cambiar de lote" : "Elegir o crear el lote de trabajo";
  }
  function iniciarBarra() {
    const nav = document.querySelector(".nav-in"); if (!nav || document.getElementById("lote-barra")) return;
    const b = nodo("button", "lote-btn"); b.id = "lote-barra"; b.type = "button";
    b.addEventListener("click", () => abrirDialogo());
    const estado = nav.querySelector(".estado");
    nav.insertBefore(b, estado || null);
    etiquetaBarra();
  }
  window.addEventListener("lote-cambiado", etiquetaBarra);
  window.addEventListener("storage", etiquetaBarra);
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", iniciarBarra); else iniciarBarra();

  // ------------------------------------------------------------ botón «Añadir al informe» para las páginas de cada etapa
  function botonAgregar(contenedor, etapa, resumen) {
    const caja = nodo("div", "acciones-inf");
    const b = nodo("button", "pildora sec", "Añadir al informe del lote"); b.type = "button";
    const nota = nodo("span", "nota-inf");
    const hacer = () => {
      const res = typeof resumen === "function" ? resumen() : resumen;
      // Aviso de duplicado: la misma foto añadida dos veces contaría doble en las medias y los intervalos
      const lote = actual(), previos = (lote && lote.resultados[etapa]) || [];
      if (previos.some((r) => r.archivo && r.archivo === res.archivo && (r.n === res.n || r.total === res.total) && (r.peso_medio_g === res.peso_medio_g)) &&
          !confirm("Esta foto parece estar ya en el lote (mismo archivo, mismos granos y mismo peso medio). Contarla dos veces sesga las medias y los intervalos. ¿Añadirla de todos modos?")) return;
      const l = agregar(etapa, res);
      if (!l) return;
      b.disabled = true; b.textContent = "Añadido al informe";
      const a = nodo("a", "enlace", "Ver el informe"); a.href = "informe.html";
      nota.replaceChildren(`Lote ${l.codigo} · `, a);
    };
    b.addEventListener("click", () => { if (actual()) hacer(); else abrirDialogo(hacer); });
    const pintarNota = () => { if (!b.disabled) { const l = actual(); nota.textContent = l ? `Se añadirá al lote ${l.codigo}` : "Elija o cree un lote para guardarlo"; } };
    window.addEventListener("lote-cambiado", pintarNota); pintarNota();
    caja.append(b, nota);
    contenedor.append(caja);
    return caja;
  }

  return { listar, obtener, actual, crear, actualizar, actualizarLimites, eliminar, agregar, quitarResultado, exportar, importar, establecerActual, abrirDialogo, botonAgregar, hoy };
})();
