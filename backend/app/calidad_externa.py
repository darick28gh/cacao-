"""Calidad externa del grano ENTERO (bueno / malo) a partir de una foto sobre fondo claro.

Modelo entrenado con CocoaBeansQCV (Mendeley Data, CC BY 4.0) en `entrenamiento_calidad_externa/`. El preprocesamiento (`segmentar`)
es el mismo del entrenamiento. Describe la apariencia externa; NO mide el nivel de fermentación interno (eso exige cortar el grano).
"""
from __future__ import annotations

import base64
import io
import os
from pathlib import Path

import joblib
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from skimage.color import rgb2lab

from . import caracteristicas as F
from .servicio import ErrorEntrada

RAIZ = Path(__file__).resolve().parents[1]
MODELO_ARCHIVO = Path(os.environ.get("CACAO_MODELO_CE", RAIZ / "modelos" / "calidad_externa_v1.joblib"))

LADO_ANALISIS = 640
UMBRAL_DIF = 16.0
LADO_RECORTE = 256
EROSION_PX = 2
AREA_MIN = 0.004
ETIQUETAS = {"bueno": "Buena calidad externa", "malo": "Mala calidad externa"}
DUDOSO = (0.35, 0.65)    # probabilidad de «bueno» entre estos valores = dudoso
AVISO = ("Describe la apariencia externa del grano entero (color y textura de la cáscara). No mide el nivel de fermentación interno, "
         "que solo se ve al cortar el grano. Entrenado con fotos de un solo dataset; con otra cámara o luz puede fallar.")


class GranoNoEncontrado(ValueError):
    pass


def segmentar(imagen: Image.Image, exigir_uno: bool = True):
    """Un grano sobre fondo claro y liso → (rgb recortado con fondo negro, máscara)."""
    im = imagen.convert("RGB")
    f = LADO_ANALISIS / max(im.size)
    if f < 1:
        im = im.resize((round(im.width * f), round(im.height * f)), Image.LANCZOS)
    a = np.asarray(im)
    lab = rgb2lab(a)
    k = max(6, min(a.shape[:2]) // 40)
    borde = np.concatenate([lab[:k].reshape(-1, 3), lab[-k:].reshape(-1, 3), lab[:, :k].reshape(-1, 3), lab[:, -k:].reshape(-1, 3)])
    fondo = np.median(borde, axis=0)
    dif = np.sqrt(((lab - fondo) ** 2).sum(axis=2))
    m = ndi.binary_opening(dif > UMBRAL_DIF, iterations=2)
    et, n = ndi.label(m)
    if n == 0:
        raise GranoNoEncontrado("No se distingue ningún grano del fondo. Use un fondo claro y liso.")
    tam = ndi.sum(m, et, index=np.arange(1, n + 1))
    if exigir_uno and (tam >= 0.3 * tam.max()).sum() > 1:
        raise GranoNoEncontrado("Hay más de un grano o un objeto grande en la foto. Suba una foto por grano, sobre fondo liso.")
    m = ndi.binary_fill_holes(et == (int(np.argmax(tam)) + 1))
    if m.mean() < AREA_MIN:
        raise GranoNoEncontrado("El grano se ve demasiado pequeño en la foto. Acérquese un poco.")
    if m.mean() > 0.6:
        raise GranoNoEncontrado("El grano ocupa casi toda la foto. Use un fondo liso y deje espacio alrededor.")
    ys, xs = np.where(m)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    rgb, m = np.where(m[..., None], a, 0).astype(np.uint8)[y0:y1, x0:x1], m[y0:y1, x0:x1]
    esc = LADO_RECORTE / max(m.shape)
    nuevo = (max(1, round(m.shape[1] * esc)), max(1, round(m.shape[0] * esc)))
    rgb = np.asarray(Image.fromarray(rgb).resize(nuevo, Image.LANCZOS))
    m = np.asarray(Image.fromarray(m.astype(np.uint8) * 255).resize(nuevo, Image.NEAREST)) > 0
    m = ndi.binary_erosion(m, iterations=EROSION_PX)
    if m.sum() < 100:
        raise GranoNoEncontrado("La región del grano es demasiado pequeña.")
    return np.where(m[..., None], rgb, 0).astype(np.uint8), m


class CalidadExterna:
    def __init__(self):
        p = joblib.load(MODELO_ARCHIVO)
        self.modelo, self.cal, self.meta = p["modelo"], p["calibrador"], p["meta"]
        self.cols = slice(*p["columnas"])

    def probabilidad_bueno(self, rgb: np.ndarray, m: np.ndarray) -> float:
        # igual que en el entrenamiento: C (108) + GLCM (48); el modelo usa las columnas elegidas
        x = np.concatenate([F.caracteristicas_c(rgb, m), F.caracteristicas_ct(rgb, m)[108:]])[None, :]
        d = self.modelo.decision_function(x[:, self.cols])
        return float(self.cal.predict_proba(d.reshape(-1, 1))[0, 1])

    def evaluar(self, imagen: Image.Image) -> dict:
        try:
            rgb, m = segmentar(imagen)
        except GranoNoEncontrado as e:
            raise ErrorEntrada(422, "grano_no_encontrado", str(e))
        p = self.probabilidad_bueno(rgb, m)
        clase = "bueno" if p >= 0.5 else "malo"
        dudoso = DUDOSO[0] <= p <= DUDOSO[1]
        v = self.meta["prueba_por_grupos"]
        buf = io.BytesIO()
        Image.fromarray(rgb).save(buf, "JPEG", quality=88)
        return {
            "imagen_grano_jpg_base64": base64.b64encode(buf.getvalue()).decode(),   # el recorte que ve el modelo
            "clase": clase, "etiqueta": ETIQUETAS[clase], "dudoso": dudoso,
            "probabilidad_bueno": round(p, 3),
            "probabilidades": [{"clase": "bueno", "etiqueta": "Buena", "valor": round(p, 3)}, {"clase": "malo", "etiqueta": "Mala", "valor": round(1 - p, 3)}],
            "modelo": {"version": self.meta["version"], "macro_f1_prueba": v["macro_f1"], "ic95": v["ic95"], "fotos_prueba": v["fotos"], "azar_macro_f1": self.meta["azar_macro_f1"]},
            "aviso": AVISO,
        }
