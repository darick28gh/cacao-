"""Pruebas de la medición de tamaño y peso con escenas sintéticas (hoja A4 en perspectiva con granos elípticos de medidas conocidas)."""
import math

import numpy as np
import pytest
from PIL import Image, ImageDraw
from skimage.transform import ProjectiveTransform, warp

from app import tamano as T
from app.servicio import ErrorEntrada

PXMM = 5


def escena(n=24, semilla=5, quad=((180, 140), (1520, 95), (1560, 1100), (130, 1170)), lienzo=(1700, 1250), plana=False):
    rng = np.random.default_rng(semilla)
    w, h = 297 * PXMM, 210 * PXMM
    img = Image.new("RGB", (w, h), (246, 246, 244))
    d = ImageDraw.Draw(img)
    verdad, centros = [], []
    while len(verdad) < n:
        L, W = rng.uniform(18, 27), rng.uniform(10, 15.5)
        cx, cy = rng.uniform(25, 272), rng.uniform(25, 185)
        if any(math.hypot(cx - x, cy - y) < 32 for x, y in centros):
            continue
        a, t = rng.uniform(0, math.pi), np.linspace(0, 2 * math.pi, 120)
        px = cx + L / 2 * np.cos(t) * math.cos(a) - W / 2 * np.sin(t) * math.sin(a)
        py = cy + L / 2 * np.cos(t) * math.sin(a) + W / 2 * np.sin(t) * math.cos(a)
        d.polygon([(p * PXMM, q * PXMM) for p, q in zip(px, py)], fill=(85, 55, 40))
        centros.append((cx, cy)); verdad.append((L, W))
    if plana:                    # sin perspectiva ni hoja: la hoja llena toda la imagen (5 px por mm)
        return img, verdad
    tr = ProjectiveTransform()
    tr.estimate(np.array(quad, float), np.array([[0, 0], [w, 0], [w, h], [0, h]], float))
    sal = warp(np.asarray(img) / 255.0, tr, output_shape=(lienzo[1], lienzo[0]), order=1, cval=-1)
    out = np.where((sal[..., 0] >= 0)[..., None], np.clip(sal, 0, 1), np.array([125, 105, 92]) / 255.0)
    return Image.fromarray((out * 255).astype(np.uint8)), verdad


def test_mide_largo_ancho_y_cuenta_en_perspectiva():
    im, verdad = escena()
    r = T.medir(im)
    assert r["lote"]["n"] == len(verdad)
    assert abs(np.mean([g["largo_mm"] for g in r["granos"]]) - np.mean([v[0] for v in verdad])) < 0.8
    assert abs(np.mean([g["ancho_mm"] for g in r["granos"]]) - np.mean([v[1] for v in verdad])) < 0.8


def test_hoja_girada_90_grados_da_lo_mismo():
    im, _ = escena()
    a, b = T.medir(im), T.medir(im.rotate(90, expand=True))
    assert a["lote"]["n"] == b["lote"]["n"]
    assert abs(a["lote"]["peso_medio_g"] - b["lote"]["peso_medio_g"]) < 0.05


def test_calibracion_con_balanza_reproduce_el_peso():
    im, _ = escena()
    r = T.medir(im, peso_muestra_g=30.0)
    assert r["peso"]["calibrado"]
    assert r["lote"]["peso_medio_g"] == pytest.approx(30.0 / r["lote"]["n"], abs=0.01)


def test_clases_suman_el_total_y_respetan_los_cortes():
    im, _ = escena()
    r = T.medir(im, corte_pequeno=0.9, corte_grande=1.2)
    assert sum(c["cantidad"] for c in r["lote"]["por_clase"]) == r["lote"]["n"]
    for g in r["granos"]:
        if min(abs(g["peso_g"] - 0.9), abs(g["peso_g"] - 1.2)) < 0.011:   # el peso se redondea a 2 decimales
            continue
        esperado = "pequeno" if g["peso_g"] < 0.9 else "grande" if g["peso_g"] >= 1.2 else "mediano"
        assert g["clase"] == esperado


@pytest.mark.parametrize("im,codigo", [
    (Image.new("RGB", (800, 600), (90, 90, 90)), "sin_hoja"),
    (Image.new("RGB", (800, 600), (250, 250, 250)), "hoja_no_rectangular"),
])
def test_errores_claros_sin_hoja(im, codigo):
    with pytest.raises(ErrorEntrada) as e:
        T.medir(im)
    assert e.value.codigo == codigo


def test_parametros_invalidos():
    im, _ = escena(n=6)
    with pytest.raises(ErrorEntrada):
        T.medir(im, corte_pequeno=1.5, corte_grande=1.0)
    with pytest.raises(ErrorEntrada):
        T.medir(im, peso_muestra_g=-3)


# ------------------------------------------------------------------ sin hoja A4
def test_con_referencia_mide_mm_sin_hoja():
    im, verdad = escena(n=20, plana=True)       # la hoja ocupa toda la foto: no se ve ninguna esquina
    # referencia: 100 mm en horizontal = 500 px de 1485 de ancho
    r = T.medir_libre(im.crop((10, 10, 1475, 1040)), (0.1, 0.5, 0.1 + 500 / 1465, 0.5, 100.0))
    assert r["modo"] == "medido" and r["escala"]["origen"] == "referencia_manual" and r["escala"]["plausible"]
    L = np.mean([g["largo_mm"] for g in r["granos"]])
    W = np.mean([g["ancho_mm"] for g in r["granos"]])
    assert r["lote"]["n"] >= 15
    assert abs(L - np.mean([v[0] for v in verdad])) < 1.0 and abs(W - np.mean([v[1] for v in verdad])) < 0.8


def test_sin_referencia_solo_da_tamano_relativo():
    im, _ = escena(n=20, plana=True)
    r = T.medir_libre(im.crop((10, 10, 1475, 1040)))
    assert r["modo"] == "relativo" and "granos_por_100_g" not in r["lote"] and "peso_g" not in r["granos"][0]
    assert sum(c["cantidad"] for c in r["lote"]["por_clase"]) == r["lote"]["n"]


def test_referencia_absurda_se_advierte():
    im, _ = escena(n=20, plana=True)
    r = T.medir_libre(im.crop((10, 10, 1475, 1040)), (0.1, 0.5, 0.2, 0.5, 400.0))     # 146 px = 400 mm: granos de 100 mm
    assert r["escala"]["plausible"] is False and "advertencia" in r["escala"]


def test_granos_amontonados_se_rechazan_con_claridad():
    im = Image.new("RGB", (800, 600), (235, 235, 235))
    d = ImageDraw.Draw(im)
    for i in range(5):                                      # un montón: elipses que se solapan en una masa
        for j in range(4):
            d.ellipse((250 + i * 35, 180 + j * 40, 330 + i * 35, 250 + j * 40), fill=(100, 60, 40))
    with pytest.raises(ErrorEntrada) as e:
        T.medir_libre(im)
    assert e.value.codigo in ("granos_pegados", "pocos_granos")


def test_referencia_invalida():
    im, _ = escena(n=10, plana=True)
    with pytest.raises(ErrorEntrada) as e:
        T.medir_libre(im.crop((10, 10, 1475, 1040)), (0.3, 0.3, 0.3, 0.3, 25.5))        # los dos puntos coinciden
    assert e.value.codigo == "referencia_invalida"


def test_hoja_alineada_con_el_borde_de_la_foto_se_reconoce():
    """Hoja casi recta (sin perspectiva): el contorno puede empezar a mitad de un lado; no debe contarse como una esquina más."""
    im, verdad = escena(n=20, quad=((180, 140), (1520, 140), (1520, 1090), (180, 1090)))
    r = T.medir(im)
    assert r["lote"]["n"] == len(verdad)
    assert abs(np.mean([g["largo_mm"] for g in r["granos"]]) - np.mean([v[0] for v in verdad])) < 0.8


def test_la_sombra_no_se_suma_al_grano():
    """Sombra gris suave bajo cada grano: el largo medido no debe crecer por la sombra."""
    from scipy import ndimage as ndi
    im, verdad = escena(n=16, plana=True)
    a = np.asarray(im).astype(float)
    oscuro = (a.max(axis=2) < 150).astype(float)
    sombra = ndi.gaussian_filter(np.roll(oscuro, (25, 18), axis=(0, 1)), 14) * 0.45
    a = a * (1 - sombra[..., None] * (a.min(axis=2, keepdims=True) > 200))
    r = T.medir_libre(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).crop((10, 10, 1475, 1040)), (0.1, 0.5, 0.1 + 500 / 1465, 0.5, 100.0))
    assert abs(np.mean([g["largo_mm"] for g in r["granos"]]) - np.mean([v[0] for v in verdad])) < 3.0


def test_tamano_de_hoja_escala_las_medidas():
    im, _ = escena(n=16, quad=((180, 140), (1520, 140), (1520, 1090), (180, 1090)))
    a4 = T.medir(im, hoja="a4")
    a3 = T.medir(im, hoja="a3")
    assert a3["escala"]["hoja"] == "a3"
    razon = a3["lote"]["largo_medio_mm"] / a4["lote"]["largo_medio_mm"]
    assert abs(razon - 420 / 297) < 0.03                       # una hoja A3 es 1,414 veces más larga que una A4
    with pytest.raises(ErrorEntrada) as e:
        T.medir(im, hoja="oficio")
    assert e.value.codigo == "hoja_invalida"


def test_hoja_con_medidas_propias():
    im, _ = escena(n=12, quad=((180, 140), (1520, 140), (1520, 1090), (180, 1090)))
    a4 = T.medir(im, hoja="a4")
    propia = T.medir(im, hoja="297x210")
    assert abs(propia["lote"]["largo_medio_mm"] - a4["lote"]["largo_medio_mm"]) < 0.05
    a5 = T.medir(im, hoja="a5")
    assert abs(a5["lote"]["largo_medio_mm"] / a4["lote"]["largo_medio_mm"] - 210 / 297) < 0.03     # sheet más chica -> granos más chicos
    for malo in ("10x10", "9999x9999", "abc"):
        with pytest.raises(ErrorEntrada):
            T.medir(im, hoja=malo)


def test_la_sombra_en_una_esquina_no_hace_perder_la_hoja():
    """Foto real de celular: una esquina de la hoja quedó en sombra y la hoja salía de cinco lados («No veo la hoja A4»)."""
    im, _ = escena(n=14, quad=((180, 140), (1520, 140), (1520, 1090), (180, 1090)))
    a = np.asarray(im, dtype=np.float64).copy()
    h, w = a.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    sombra = ((xx - 180) + (1090 - yy) < 520) & (xx >= 180) & (yy <= 1090)          # triángulo oscuro en la esquina inferior izquierda de la hoja
    a[sombra] *= 0.6
    r = T.medir(Image.fromarray(a.clip(0, 255).astype(np.uint8)))
    assert r["escala"]["plausible"] and r["lote"]["n"] >= 10


def test_cada_grano_trae_su_contorno_para_resaltarlo():
    im, _ = escena(n=12, quad=((180, 140), (1520, 140), (1520, 1090), (180, 1090)))
    r = T.medir(im)
    ancho, alto = r["imagen"]["ancho_px"], r["imagen"]["alto_px"]
    for g in r["granos"]:
        assert len(g["contorno"]) >= 6
        assert all(0 <= x <= ancho and 0 <= y <= alto for x, y in g["contorno"])


def test_sugiere_otra_hoja_si_el_largo_no_es_de_cacao():
    im, _ = escena(n=14, quad=((180, 140), (1520, 140), (1520, 1090), (180, 1090)))        # granos de ~23 mm en una hoja A4
    ok = T.medir(im, hoja="a4")
    assert ok["escala"]["plausible"] and "sugerencia_hoja" not in ok["escala"]
    mal = T.medir(im, hoja="a3")                                                         # se elige A3: los granos salen de ~32 mm
    assert mal["escala"]["plausible"] is False and mal["escala"]["sugerencia_hoja"]["hoja"] == "a4"
    assert 21 < mal["escala"]["sugerencia_hoja"]["largo_medio_mm"] < 25


@pytest.mark.parametrize("forma", ["moneda", "cuadrado", "tarjeta"])
def test_lo_redondo_o_cuadrado_no_cuenta_como_grano(forma):
    """Una moneda de 1 sol, un cuadrado o un rectángulo en medio de la hoja se descartan y no cambian el peso de los granos."""
    im, verdad = escena(n=8, plana=True)
    a = np.asarray(im).copy()
    a[20 * PXMM:190 * PXMM, 110 * PXMM:190 * PXMM] = (246, 246, 244)            # se despeja el centro de la hoja
    base = Image.fromarray(a)
    con = base.copy()
    d = ImageDraw.Draw(con)
    cx, cy = 150 * PXMM, 105 * PXMM
    if forma == "moneda":
        d.ellipse((cx - 12.75 * PXMM, cy - 12.75 * PXMM, cx + 12.75 * PXMM, cy + 12.75 * PXMM), fill=(150, 120, 55))
    else:
        mx, my = (9, 9) if forma == "cuadrado" else (14, 8)
        d.rectangle((cx - mx * PXMM, cy - my * PXMM, cx + mx * PXMM, cy + my * PXMM), fill=(130, 80, 50))

    def en_mesa(hoja):
        mesa = Image.new("RGB", (hoja.width + 200, hoja.height + 200), (90, 60, 45))
        mesa.paste(hoja, (100, 100))
        return mesa

    sin, r = T.medir(en_mesa(base)), T.medir(en_mesa(con))
    assert r["ignorados"]["no_es_grano"] == 1 and sin["ignorados"]["no_es_grano"] == 0
    assert r["lote"]["n"] == sin["lote"]["n"] and r["lote"]["peso_medio_g"] == pytest.approx(sin["lote"]["peso_medio_g"], abs=0.01)
