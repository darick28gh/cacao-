"""Pruebas del backend. Son autónomas: usan las 8 imágenes de VALIDACIÓN pública de `tests/muestras/` y los valores
esperados de `esperado.json` (calculados del lado de entrenamiento). No hay manifiesto, dataset ni caché de entrenamiento."""
import io
import json
import sys
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import servicio  # noqa: E402
from app.main import app  # noqa: E402

CE = servicio.CE
MUESTRAS = Path(__file__).resolve().parent / "muestras"
ESPERADO = json.loads((MUESTRAS / "esperado.json").read_text(encoding="utf-8"))["muestras"]


@pytest.fixture(scope="module")
def cliente():
    with TestClient(app) as c:
        yield c


def bytes_de(nombre):
    return (MUESTRAS / nombre).read_bytes()


def grano_a_alto(nombre, alto):
    im = Image.open(MUESTRAS / nombre).convert("RGB")
    return np.asarray(im.resize((round(im.width * alto / im.height), alto), Image.LANCZOS))


def lienzo(colocaciones, ancho, alto):
    """Fondo negro con granos de muestra reducidos a 500 px de alto, centrados en (cx, cy); [(archivo, cx, cy), ...]."""
    c = np.zeros((alto, ancho, 3), np.uint8)
    for nombre, cx, cy in colocaciones:
        g = grano_a_alto(nombre, 500)
        sub = c[cy - g.shape[0] // 2:cy - g.shape[0] // 2 + g.shape[0], cx - g.shape[1] // 2:cx - g.shape[1] // 2 + g.shape[1]]
        np.maximum(sub, g, out=sub)
    return c


def png(arreglo):
    buf = io.BytesIO()
    Image.fromarray(arreglo).save(buf, "PNG")
    return buf.getvalue()


def contar(cliente, arreglo):
    r = cliente.post("/contar", files={"archivo": ("g.png", png(arreglo), "image/png")})
    assert r.status_code == 200, r.text
    return r.json()


def test_salud(cliente):
    r = cliente.get("/salud")
    assert r.status_code == 200 and r.json()["modelo_cargado"] is True


def test_modelo_no_expone_manifiesto(cliente):
    m = cliente.get("/modelo").json()
    assert m["representacion"] in {"C", "CT", "DP"} and "manifiesto_sha256" not in m


def test_prediccion_estructura(cliente):
    r = cliente.post("/predecir", files={"archivo": ("g.jpg", bytes_de(ESPERADO[0]["archivo"]), "image/jpeg")})
    assert r.status_code == 200
    j = r.json()
    assert [p["categoria"] for p in j["puntajes"]] == CE.CLASES
    assert j["categoria"] in CE.CLASES and j["modelo"]["version"] and j["tiempo_inferencia_ms"] > 0
    assert "probabilidades" in j["aviso"]


@pytest.mark.parametrize("m", ESPERADO, ids=[m["archivo"] for m in ESPERADO])
def test_coincide_con_el_entrenamiento(cliente, m):
    """La predicción del backend (desde la imagen cruda) debe ser idéntica a la del modelo sobre las características de entrenamiento."""
    r = cliente.post("/predecir", files={"archivo": ("g.jpg", bytes_de(m["archivo"]), "image/jpeg")}).json()
    assert r["categoria"] == m["esperado"]
    for p in r["puntajes"]:
        assert p["puntaje"] == pytest.approx(m["puntajes"][p["categoria"]], abs=1e-3)


def test_el_backend_no_depende_del_entrenamiento():
    """El servicio carga solo su propio código y su propio modelo."""
    assert servicio.MODELO_ARCHIVO.is_file() and servicio.RAIZ in servicio.MODELO_ARCHIVO.parents
    assert servicio.F.__name__ == "app.caracteristicas" and CE.__name__ == "app.config"
    assert not {"config", "caracteristicas"} & set(sys.modules)


def test_rechaza_archivo_que_no_es_imagen(cliente):
    r = cliente.post("/predecir", files={"archivo": ("a.txt", b"hola", "text/plain")})
    assert r.status_code == 400 and r.json()["error"] == "imagen_ilegible"


def test_rechaza_vacio(cliente):
    assert cliente.post("/predecir", files={"archivo": ("a.jpg", b"", "image/jpeg")}).status_code == 400


def test_rechaza_foto_con_fondo_que_no_es_liso(cliente):
    ruido = (np.random.default_rng(0).random((300, 300, 3)) * 200 + 40).astype(np.uint8)
    buf = io.BytesIO()
    Image.fromarray(ruido).save(buf, "JPEG")
    r = cliente.post("/predecir", files={"archivo": ("f.jpg", buf.getvalue(), "image/jpeg")})
    assert r.status_code == 422 and r.json()["error"] == "fondo_no_liso"


def test_rechaza_imagen_negra(cliente):
    buf = io.BytesIO()
    Image.fromarray(np.zeros((200, 200, 3), np.uint8)).save(buf, "PNG")
    r = cliente.post("/predecir", files={"archivo": ("n.png", buf.getvalue(), "image/png")})
    assert r.status_code == 422 and r.json()["error"] == "grano_no_encontrado"


def test_rechaza_archivo_grande(cliente):
    r = cliente.post("/predecir", files={"archivo": ("g.jpg", b"\xff\xd8" + b"0" * (servicio.MAX_BYTES + 10), "image/jpeg")})
    assert r.status_code == 413


# ---------------------------------------------------------------- conteo de varios granos (/contar)

@pytest.mark.parametrize("m", ESPERADO, ids=[m["archivo"] for m in ESPERADO])
def test_contar_un_grano_da_lo_mismo_que_predecir(cliente, m):
    j = cliente.post("/contar", files={"archivo": ("g.jpg", bytes_de(m["archivo"]), "image/jpeg")}).json()
    p = cliente.post("/predecir", files={"archivo": ("g.jpg", bytes_de(m["archivo"]), "image/jpeg")}).json()
    assert j["total"] == 1 and j["granos"][0]["categoria"] == p["categoria"]
    for a, b in zip(j["granos"][0]["puntajes"], p["puntajes"]):
        assert a["puntaje"] == pytest.approx(b["puntaje"], abs=1e-3)
    fila = j["conteo"][[c["categoria"] for c in j["conteo"]].index(p["categoria"])]
    assert fila["cantidad"] == 1 and fila["porcentaje"] == 100.0
    assert sum(c["porcentaje"] for c in j["conteo"]) == 100.0


def test_contar_rejilla_de_8_granos(cliente):
    """8 granos separados (4 × 2) sobre fondo negro, a una cuarta parte del tamaño de las imágenes de desarrollo."""
    col = [(m["archivo"], 280 + 560 * (i % 4), 310 + 620 * (i // 4)) for i, m in enumerate(ESPERADO)]
    j = contar(cliente, lienzo(col, 2240, 1240))
    assert j["total"] == 8 and j["fragmentos_ignorados"] == 0 and j["no_evaluados"] == 0
    assert j["imagen"] == {"ancho": 2240, "alto": 1240}
    assert [c["categoria"] for c in j["conteo"]] == CE.CLASES
    assert sum(c["cantidad"] for c in j["conteo"]) == 8
    assert [c["porcentaje"] for c in j["conteo"]] == [c["cantidad"] * 12.5 for c in j["conteo"]]  # cada grano es el 12,5 %
    for g, (_, cx, cy) in zip(j["granos"], col):  # orden de lectura: cada grano cae en su casilla
        c = g["caja"]
        assert c["x"] < cx < c["x"] + c["ancho"] and c["y"] < cy < c["y"] + c["alto"]
    cuenta = {k: sum(g["categoria"] == k for g in j["granos"]) for k in CE.CLASES}
    assert {c["categoria"]: c["cantidad"] for c in j["conteo"]} == cuenta
    # A esta escala el modelo coincide con su predicción a tamaño completo en 7 de las 8 muestras (marron_1 cambia de categoría).
    assert sum(g["categoria"] == m["esperado"] for g, m in zip(j["granos"], ESPERADO)) >= 7


def test_contar_separa_granos_que_se_tocan(cliente):
    nombres = [m["archivo"] for m in ESPERADO]
    cadena = lienzo([(nombres[0], 300, 350), (nombres[2], 565, 350), (nombres[4], 830, 350)], 1200, 700)
    assert contar(cliente, cadena)["total"] == 3
    bloque = lienzo([(nombres[0], 300, 260), (nombres[2], 580, 260), (nombres[4], 300, 770), (nombres[6], 580, 770)], 900, 1030)
    j = contar(cliente, bloque)
    assert j["total"] == 4 and all(c["porcentaje"] == c["cantidad"] * 25.0 for c in j["conteo"])  # cada grano es el 25 %


def test_contar_ignora_motas_y_cuenta_fragmentos_aparte(cliente):
    nombres = [m["archivo"] for m in ESPERADO]
    c = lienzo([(nombres[0], 300, 350), (nombres[2], 800, 350), (nombres[4], 1300, 350)], 1600, 700)
    c[600:603, 40:43] = 255                                   # una mota de ruido
    yy, xx = np.ogrid[:700, :1600]
    c[((yy - 600) ** 2 + (xx - 1500) ** 2) <= 50 ** 2] = (120, 80, 50)  # un trozo pequeño (~8 % de un grano)
    j = contar(cliente, c)
    assert j["total"] == 3 and j["fragmentos_ignorados"] == 1


def test_contar_respeta_la_orientacion_exif(cliente):
    """Una foto horizontal con orientación EXIF 6 se muestra vertical: las cajas se informan en esa orientación."""
    nombres = [m["archivo"] for m in ESPERADO]
    horizontal = lienzo([(nombres[0], 300, 350), (nombres[2], 800, 350)], 1100, 700)
    exif = Image.Exif()
    exif[0x0112] = 6
    buf = io.BytesIO()
    Image.fromarray(horizontal).save(buf, "JPEG", quality=95, exif=exif)
    j = cliente.post("/contar", files={"archivo": ("g.jpg", buf.getvalue(), "image/jpeg")}).json()
    assert j["imagen"] == {"ancho": 700, "alto": 1100} and j["total"] == 2


def test_contar_rechaza_fondo_y_negro(cliente):
    ruido = (np.random.default_rng(0).random((300, 300, 3)) * 200 + 40).astype(np.uint8)
    r = cliente.post("/contar", files={"archivo": ("f.png", png(ruido), "image/png")})
    assert r.status_code == 422 and r.json()["error"] == "fondo_no_liso"
    r = cliente.post("/contar", files={"archivo": ("n.png", png(np.zeros((200, 200, 3), np.uint8)), "image/png")})
    assert r.status_code == 422 and r.json()["error"] == "grano_no_encontrado"
    assert cliente.post("/contar", files={"archivo": ("a.jpg", b"", "image/jpeg")}).status_code == 400


def test_contar_rechaza_demasiados_granos(cliente, monkeypatch):
    monkeypatch.setattr(servicio, "MAX_GRANOS", 3)
    col = [(m["archivo"], 280 + 560 * (i % 4), 310 + 620 * (i // 4)) for i, m in enumerate(ESPERADO)]
    r = cliente.post("/contar", files={"archivo": ("g.png", png(lienzo(col, 2240, 1240)), "image/png")})
    assert r.status_code == 422 and r.json()["error"] == "demasiados_granos"


# ---------------------------------------------------------------- guarda de color (fotos de color natural)

def a_color_natural(nombre):
    """El mismo grano de muestra, pero con un color natural (rojizo/púrpura) en lugar del tinte verdoso de entrenamiento."""
    g = grano_a_alto(nombre, 500).astype(np.float32)
    nat = np.clip(g * np.array([2.4, 0.9, 1.6], np.float32), 0, 255).astype(np.uint8)
    return np.where(g.max(axis=2, keepdims=True) > 12, np.maximum(nat, 14), 0).astype(np.uint8)


def test_las_muestras_verdosas_pasan_la_guarda_de_color(cliente):
    for m in ESPERADO:
        assert cliente.post("/predecir", files={"archivo": ("g.jpg", bytes_de(m["archivo"]), "image/jpeg")}).status_code == 200


def test_un_grano_de_color_natural_no_recibe_categoria(cliente):
    r = cliente.post("/predecir", files={"archivo": ("g.png", png(a_color_natural(ESPERADO[0]["archivo"])), "image/png")})
    assert r.status_code == 422 and r.json()["error"] == "color_fuera_de_dominio"
    assert "no puede dar una categoría" in r.json()["detalle"]


def test_contar_granos_de_color_natural_no_da_categorias(cliente):
    c = np.zeros((700, 1500, 3), np.uint8)
    for i, m in enumerate(ESPERADO[:3]):
        g = a_color_natural(m["archivo"])
        c[100:100 + g.shape[0], 100 + i * 450:100 + i * 450 + g.shape[1]] = np.maximum(c[100:100 + g.shape[0], 100 + i * 450:100 + i * 450 + g.shape[1]], g)
    r = cliente.post("/contar", files={"archivo": ("g.png", png(c), "image/png")})
    assert r.status_code == 422 and r.json()["error"] == "color_fuera_de_dominio"


def test_la_guarda_de_color_se_puede_desactivar(cliente, monkeypatch):
    monkeypatch.setattr(servicio, "GUARDA_COLOR", False)
    r = cliente.post("/predecir", files={"archivo": ("g.png", png(a_color_natural(ESPERADO[0]["archivo"])), "image/png")})
    assert r.status_code == 200
