"""Quitar el fondo y dejar el grano sobre negro (app/fondo.py) y su uso en /predecir y /contar."""
import io
import json
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.fondo import quitar_fondo
from app.main import app
from app.servicio import ErrorEntrada

MUESTRAS = Path(__file__).parent / "muestras"
ESPERADO = json.load(open(MUESTRAS / "esperado.json", encoding="utf-8"))["muestras"]
pytestmark = pytest.mark.skipif(not (MUESTRAS / ESPERADO[0]["archivo"]).exists(), reason="faltan las imágenes de muestra (licencia por confirmar)")


def sobre_fondo(nombre, color=(226, 226, 224), ancho=900, alto=800):
    """El grano de una muestra (sobre negro) puesto en el centro de un fondo liso del color dado."""
    im0 = Image.open(MUESTRAS / nombre).convert("RGB")
    im0 = im0.resize((round(im0.width * 600 / max(im0.size)), round(im0.height * 600 / max(im0.size))), Image.LANCZOS)
    g = np.asarray(im0)
    m = g.max(axis=2) > 12
    lienzo = np.zeros((alto, ancho, 3), np.uint8) + np.array(color, np.uint8)
    y0, x0 = (alto - g.shape[0]) // 2, (ancho - g.shape[1]) // 2
    sub = lienzo[y0:y0 + g.shape[0], x0:x0 + g.shape[1]]
    sub[m] = g[m]
    return Image.fromarray(lienzo), m


@pytest.mark.parametrize("color", [(226, 226, 224), (150, 150, 150), (250, 250, 250)])
def test_quita_el_fondo_y_conserva_el_grano(color):
    im, m = sobre_fondo(ESPERADO[0]["archivo"], color)
    sal = np.asarray(quitar_fondo(im))
    alto, ancho = sal.shape[:2]
    y0, x0 = (alto - m.shape[0]) // 2, (ancho - m.shape[1]) // 2
    mascara_sal = sal.max(axis=2) > 12
    real = np.zeros_like(mascara_sal)
    real[y0:y0 + m.shape[0], x0:x0 + m.shape[1]] = m
    iou = (mascara_sal & real).sum() / (mascara_sal | real).sum()
    assert iou > 0.93
    assert sal[~(mascara_sal | real)].max(initial=0) <= 12          # fuera del grano, negro


def test_el_modelo_da_la_misma_categoria_con_fondo_claro_que_sobre_negro():
    with TestClient(app) as c:
        iguales = 0
        for m in ESPERADO:
            im, _ = sobre_fondo(m["archivo"])
            buf = io.BytesIO(); im.save(buf, "PNG")
            j = c.post("/predecir", files={"archivo": ("f.png", buf.getvalue(), "image/png")}).json()
            assert j["fondo_removido"] is True and "se quitó" in j["aviso"]
            iguales += j["categoria"] == m["esperado"]
    assert iguales >= len(ESPERADO) - 1       # el recorte no es idéntico al original: se tolera una diferencia


def test_contar_con_fondo_claro_cuenta_los_granos():
    with TestClient(app) as c:
        lienzo = Image.new("RGB", (2000, 1300), (226, 226, 224))
        for i, m in enumerate(ESPERADO[:4]):
            g0 = Image.open(MUESTRAS / m["archivo"]).convert("RGB")
            a = np.asarray(g0.resize((g0.width // 4, g0.height // 4), Image.LANCZOS)); mm = a.max(axis=2) > 12
            tmp = np.asarray(lienzo).copy()
            y0, x0 = 300, 100 + i * 480
            reg = tmp[y0:y0 + a.shape[0], x0:x0 + a.shape[1]]
            reg[mm] = a[mm]
            lienzo = Image.fromarray(tmp)
        buf = io.BytesIO(); lienzo.save(buf, "PNG")
        j = c.post("/contar", files={"archivo": ("f.png", buf.getvalue(), "image/png")}).json()
    assert j["fondo_removido"] is True and j["total"] == 4


def test_fondo_del_mismo_color_que_el_grano_se_rechaza():
    im = Image.new("RGB", (600, 400), (120, 80, 60))
    with pytest.raises(ErrorEntrada) as e:
        quitar_fondo(im)
    assert e.value.codigo == "fondo_no_separable"
