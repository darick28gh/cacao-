"""PDF del informe: el endpoint recibe el documento y devuelve un PDF descargable."""
from fastapi.testclient import TestClient

from app.informe_pdf import generar_pdf
from app.main import app

DOC = {
    "titulo": "Informe del lote SM-2026-014", "subtitulo": "2026-11-30 · Tocache ≥ ± – “prueba”", "archivo": "informe SM/2026:014", "pie": "Prototipo",
    "ficha": [["Código", "SM-2026-014"], ["Zona", "Tocache"], ["Notas", ""]],
    "kpis": [{"valor": "0,95 g", "etiqueta": "Peso medio por grano", "nota": "estimado ±16 %"}, {"valor": "105", "etiqueta": "Granos por 100 g"}],
    "secciones": [
        {"titulo": "Tamaño y peso", "bloques": [
            {"tipo": "tabla", "cabeceras": ["Dato", "Valor"], "filas": [["Granos medidos", "25 (1 foto)"], ["Peso medio", "0,95 g (0,85 a 1,05 g)"]]},
            {"tipo": "barras", "titulo": "Reparto por tamaño", "items": [{"etiqueta": "Pequeño", "texto": "15 · 60 %", "pct": 60, "color": "#ff9f0a"}, {"etiqueta": "Grande", "texto": "2 · 8 %", "pct": 8, "color": "#0a84ff"}]},
            {"tipo": "parrafo", "texto": "Texto con acentos: calidad, fermentación, ñandú."},
            {"tipo": "lista", "items": ["Primer aviso", "Segundo aviso con un texto bastante más largo " * 4]},
        ]},
    ],
}


def test_generar_pdf_devuelve_un_pdf_valido():
    pdf = generar_pdf(DOC)
    assert pdf.startswith(b"%PDF") and len(pdf) > 2000


def test_endpoint_descarga_el_pdf():
    with TestClient(app) as c:
        r = c.post("/informe/pdf", json=DOC)
        assert r.status_code == 200 and r.headers["content-type"] == "application/pdf"
        assert r.headers["content-disposition"].startswith("attachment") and r.content.startswith(b"%PDF")
        assert c.post("/informe/pdf", content=b"no es json").status_code == 400
        assert c.post("/informe/pdf", json=[1, 2]).status_code == 400
