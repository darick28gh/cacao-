"""PDF del informe de un lote. La página arma un documento sencillo (JSON) y este módulo lo dibuja; así el PDF se descarga directo, sin diálogo de impresión.

Esquema del documento (todo texto):
  {titulo, subtitulo, ficha: [[etiqueta, valor]], kpis: [{valor, etiqueta, nota}], pie,
   secciones: [{titulo, bloques: [{tipo: "parrafo", texto} | {tipo: "lista", items: [..]} | {tipo: "tabla", cabeceras: [..], filas: [[..]]}
                                  | {tipo: "barras", titulo, items: [{etiqueta, texto, pct, color}]}]}]}
"""
from __future__ import annotations

import re

from fpdf import FPDF
from fpdf.enums import XPos, YPos

MAX_BYTES = 1_000_000
_REEMPLAZOS = {"≥": ">=", "≤": "<=", "≈": "~", "–": "-", "—": "-", "−": "-", "’": "'", "‘": "'", "“": '"', "”": '"', "…": "...", "→": "->", "×": "x", "·": "-", "✓": "", "±": "+/-", " ": " ", " ": " "}


def _t(x) -> str:
    """Las fuentes base del PDF solo traen Latin-1: se sustituyen los símbolos que no tiene (el español entero sí está)."""
    s = "" if x is None else str(x)
    for a, b in _REEMPLAZOS.items():
        s = s.replace(a, b)
    return s.encode("latin-1", "replace").decode("latin-1")


def _rgb(hexa: str, defecto=(120, 120, 128)):
    m = re.fullmatch(r"#?([0-9a-fA-F]{6})", str(hexa or ""))
    return tuple(int(m.group(1)[i:i + 2], 16) for i in (0, 2, 4)) if m else defecto


class _Informe(FPDF):
    def __init__(self, pie: str):
        super().__init__(format="A4", unit="mm")
        self.pie_texto = _t(pie)
        self.set_margins(16, 16, 16)
        self.set_auto_page_break(True, margin=18)

    def footer(self):
        self.set_y(-12)
        self.set_font("Helvetica", "", 8)
        self.set_text_color(130, 130, 136)
        self.cell(0, 5, self.pie_texto, align="L", new_x=XPos.LEFT, new_y=YPos.TOP)
        self.cell(0, 5, f"Página {self.page_no()} de {{nb}}", align="R")


def _barras(pdf: _Informe, bloque: dict) -> None:
    if bloque.get("titulo"):
        pdf.set_font("Helvetica", "", 9); pdf.set_text_color(110, 110, 115)
        pdf.cell(0, 6, _t(bloque["titulo"]), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    ancho = pdf.w - pdf.l_margin - pdf.r_margin
    for it in bloque.get("items", []):
        if pdf.get_y() > pdf.h - 30:
            pdf.add_page()
        pdf.set_font("Helvetica", "", 10); pdf.set_text_color(25, 25, 28)
        pdf.cell(ancho * 0.45, 5.5, _t(it.get("etiqueta", "")), new_x=XPos.RIGHT, new_y=YPos.TOP)
        pdf.set_font("Helvetica", "B", 10)
        pdf.cell(ancho * 0.55, 5.5, _t(it.get("texto", "")), align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        y = pdf.get_y()
        pdf.set_fill_color(228, 228, 232); pdf.rect(pdf.l_margin, y, ancho, 2.2, style="F")
        p = max(0.0, min(100.0, float(it.get("pct") or 0)))
        if p > 0:
            pdf.set_fill_color(*_rgb(it.get("color"))); pdf.rect(pdf.l_margin, y, ancho * p / 100, 2.2, style="F")
        pdf.set_y(y + 5)


def _tabla(pdf: _Informe, bloque: dict) -> None:
    cab = [_t(c) for c in bloque.get("cabeceras", [])]
    filas = bloque.get("filas", [])
    if not cab:
        return
    pdf.set_font("Helvetica", "", 9); pdf.set_text_color(25, 25, 28)
    ancho = pdf.w - pdf.l_margin - pdf.r_margin
    # columnas proporcionales al texto más largo de cada una (con tope), para que los números no se aprieten
    largos = [max([len(cab[i])] + [min(len(_t(f[i])) if i < len(f) else 0, 60) for f in filas]) + 4 for i in range(len(cab))]
    tot = float(sum(largos))
    with pdf.table(col_widths=[round(ancho * l / tot, 2) for l in largos], text_align="LEFT", line_height=5.2, padding=1.4,
                   borders_layout="HORIZONTAL_LINES", first_row_as_headings=True, width=ancho) as t:
        fila = t.row()
        for c in cab:
            fila.cell(c, style=None)
        for f in filas:
            r = t.row()
            for i in range(len(cab)):
                r.cell(_t(f[i]) if i < len(f) else "")
    pdf.ln(2)


def generar_pdf(doc: dict) -> bytes:
    pdf = _Informe(doc.get("pie", ""))
    pdf.alias_nb_pages()
    pdf.add_page()
    ancho = pdf.w - pdf.l_margin - pdf.r_margin

    pdf.set_font("Helvetica", "B", 22); pdf.set_text_color(25, 25, 28)
    pdf.multi_cell(0, 9, _t(doc.get("titulo", "Informe del lote")), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    if doc.get("subtitulo"):
        pdf.set_font("Helvetica", "", 11); pdf.set_text_color(110, 110, 115)
        pdf.multi_cell(0, 6, _t(doc["subtitulo"]), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(3)

    ficha = [f for f in doc.get("ficha", []) if len(f) >= 2 and str(f[1]).strip()]
    for k, v in ficha:
        pdf.set_font("Helvetica", "B", 9.5); pdf.set_text_color(110, 110, 115)
        pdf.cell(42, 5.5, _t(k), new_x=XPos.RIGHT, new_y=YPos.TOP)
        pdf.set_font("Helvetica", "", 10); pdf.set_text_color(25, 25, 28)
        pdf.multi_cell(ancho - 42, 5.5, _t(v), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    if ficha:
        pdf.ln(3)

    kpis = doc.get("kpis", [])[:4]
    if kpis:
        w = (ancho - 3 * (len(kpis) - 1)) / len(kpis)
        y0 = pdf.get_y()
        for i, k in enumerate(kpis):
            x = pdf.l_margin + i * (w + 3)
            pdf.set_fill_color(243, 243, 245); pdf.rect(x, y0, w, 27, style="F", round_corners=True, corner_radius=2.5)
            pdf.set_xy(x + 3, y0 + 3)
            pdf.set_font("Helvetica", "B", 15); pdf.set_text_color(25, 25, 28)
            pdf.cell(w - 6, 8, _t(k.get("valor", "-")), new_x=XPos.LEFT, new_y=YPos.NEXT)
            pdf.set_x(x + 3); pdf.set_font("Helvetica", "", 8.5); pdf.set_text_color(70, 70, 76)
            pdf.multi_cell(w - 6, 4, _t(k.get("etiqueta", "")), new_x=XPos.LEFT, new_y=YPos.NEXT)
            if k.get("nota"):
                pdf.set_x(x + 3); pdf.set_font("Helvetica", "", 7.5); pdf.set_text_color(120, 120, 126)
                pdf.multi_cell(w - 6, 3.6, _t(k["nota"]), new_x=XPos.LEFT, new_y=YPos.NEXT)
        pdf.set_y(y0 + 31)

    for sec in doc.get("secciones", []):
        if pdf.get_y() > pdf.h - 45:
            pdf.add_page()
        pdf.ln(3)
        pdf.set_draw_color(207, 207, 212); pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y()); pdf.ln(3)
        pdf.set_font("Helvetica", "B", 14); pdf.set_text_color(25, 25, 28)
        pdf.cell(0, 8, _t(sec.get("titulo", "")), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        for b in sec.get("bloques", []):
            tipo = b.get("tipo")
            if tipo == "parrafo":
                pdf.set_font("Helvetica", "", 10); pdf.set_text_color(60, 60, 66)
                pdf.multi_cell(0, 5.2, _t(b.get("texto", "")), new_x=XPos.LMARGIN, new_y=YPos.NEXT); pdf.ln(1.5)
            elif tipo == "lista":
                pdf.set_font("Helvetica", "", 9.5); pdf.set_text_color(40, 40, 46)
                for it in b.get("items", []):
                    pdf.set_x(pdf.l_margin + 3)
                    pdf.multi_cell(ancho - 3, 5, "-  " + _t(it), new_x=XPos.LMARGIN, new_y=YPos.NEXT); pdf.ln(0.8)
            elif tipo == "tabla":
                _tabla(pdf, b)
            elif tipo == "barras":
                _barras(pdf, b)
    out = pdf.output()
    return bytes(out)
