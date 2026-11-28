"""Segmentación de UN grano entero sobre fondo claro (CocoaBeansQCV) y recorte para extraer características.

Sin fondo negro ni verde: el fondo se estima con el borde de la foto y el grano es lo que difiere de él en color (CIELAB).
Devuelve (rgb, máscara) del grano recortado con el fondo en negro, igual que `app/caracteristicas.py` espera.
Se copia tal cual al backend (`app/calidad_externa.py`) para que la consulta reciba el mismo tratamiento que el entrenamiento.
"""
from __future__ import annotations

import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from skimage.color import rgb2lab

LADO_ANALISIS = 640     # se trabaja con el lado mayor a este tamaño
UMBRAL_DIF = 16.0       # distancia CIELAB mínima al fondo para ser grano
LADO_RECORTE = 256
EROSION_PX = 2
AREA_MIN = 0.004        # el grano debe ocupar al menos el 0,4 % de la foto


class GranoNoEncontrado(ValueError):
    pass


def segmentar(imagen: Image.Image):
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
        raise GranoNoEncontrado("no se distingue ningún grano del fondo")
    tam = ndi.sum(m, et, index=np.arange(1, n + 1))
    m = ndi.binary_fill_holes(et == (int(np.argmax(tam)) + 1))
    if m.mean() < AREA_MIN:
        raise GranoNoEncontrado("el grano se ve demasiado pequeño en la foto")
    if m.mean() > 0.6:
        raise GranoNoEncontrado("el grano ocupa casi toda la foto; use un fondo liso y más espacio")
    ys, xs = np.where(m)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    rgb, m = np.where(m[..., None], a, 0).astype(np.uint8)[y0:y1, x0:x1], m[y0:y1, x0:x1]
    esc = LADO_RECORTE / max(m.shape)
    nuevo = (max(1, round(m.shape[1] * esc)), max(1, round(m.shape[0] * esc)))
    rgb = np.asarray(Image.fromarray(rgb).resize(nuevo, Image.LANCZOS))
    m = np.asarray(Image.fromarray(m.astype(np.uint8) * 255).resize(nuevo, Image.NEAREST)) > 0
    m = ndi.binary_erosion(m, iterations=EROSION_PX)
    if m.sum() < 100:
        raise GranoNoEncontrado("la región del grano es demasiado pequeña")
    return np.where(m[..., None], rgb, 0).astype(np.uint8), m
