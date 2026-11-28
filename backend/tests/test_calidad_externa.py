"""Pruebas de la calidad externa del grano entero (modelo bueno/malo entrenado con CocoaBeansQCV)."""
import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw

from app.calidad_externa import CalidadExterna
from app.servicio import ErrorEntrada

MUESTRAS = Path(__file__).parent / "muestras_ce"


@pytest.fixture(scope="module")
def ce():
    return CalidadExterna()


def test_muestras_reales_se_clasifican_bien(ce):
    esperado = json.load(open(MUESTRAS / "esperado.json", encoding="utf-8"))
    aciertos = 0
    for nombre, clase in esperado.items():
        r = ce.evaluar(Image.open(MUESTRAS / f"{nombre}.jpg"))
        assert 0.0 <= r["probabilidad_bueno"] <= 1.0
        assert r["clase"] in ("bueno", "malo")
        aciertos += r["clase"] == clase
    assert aciertos >= len(esperado) - 1      # el modelo no es perfecto: se tolera un fallo en 6


def test_foto_sin_grano_da_error_claro(ce):
    with pytest.raises(ErrorEntrada) as e:
        ce.evaluar(Image.new("RGB", (800, 560), (220, 220, 220)))
    assert e.value.codigo == "grano_no_encontrado"


def test_varios_granos_se_rechazan(ce):
    im = Image.new("RGB", (800, 560), (220, 220, 220))
    d = ImageDraw.Draw(im)
    d.ellipse((150, 200, 260, 330), fill=(110, 70, 40))
    d.ellipse((450, 200, 560, 330), fill=(100, 60, 35))
    with pytest.raises(ErrorEntrada) as e:
        ce.evaluar(im)
    assert e.value.codigo == "grano_no_encontrado"


def test_la_misma_foto_da_el_mismo_resultado(ce):
    im = Image.open(next(MUESTRAS.glob("*.jpg")))
    assert ce.evaluar(im)["probabilidad_bueno"] == ce.evaluar(im)["probabilidad_bueno"]
