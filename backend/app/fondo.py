"""Quitar el fondo de la foto y dejar el grano sobre negro, como las imágenes de desarrollo (protocolo de Antunes dos Santos, 2019, Método A/B).

Pasos: (1) umbral de color en CIELAB contra el fondo (estimado con el borde de la foto); (2) binarizar; (3) quitar objetos pequeños
(polvo, restos); (4) rellenar los huecos del interior del grano (la «recuperación de daños» del Método B); (5) aplicar la máscara a la
imagen original y dejar todo lo demás en negro. Funciona con fondo liso y de color distinto al del grano (papel blanco, gris, etc.);
no con fondos con textura o del mismo color que el grano.
"""
from __future__ import annotations

import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from skimage.color import rgb2lab

from .servicio import ErrorEntrada

LADO_ANALISIS = 1000
UMBRAL_DIF = 18.0          # distancia CIELAB mínima al fondo para ser grano
AREA_RUIDO = 0.0008        # los objetos de menos del 0,08 % de la foto son polvo
AREA_MIN, AREA_MAX = 0.002, 0.85


def quitar_fondo(imagen: Image.Image) -> Image.Image:
    """Devuelve la imagen RGB con el fondo en negro (mismo tamaño que la original)."""
    im = imagen.convert("RGB")
    f = min(1.0, LADO_ANALISIS / max(im.size))
    peq = im.resize((max(8, round(im.width * f)), max(8, round(im.height * f))), Image.LANCZOS) if f < 1 else im
    lab = rgb2lab(np.asarray(peq))
    alto, ancho = lab.shape[:2]
    k = max(6, min(alto, ancho) // 40)
    borde = np.concatenate([lab[:k].reshape(-1, 3), lab[-k:].reshape(-1, 3), lab[:, :k].reshape(-1, 3), lab[:, -k:].reshape(-1, 3)])
    dif = np.sqrt(((lab - np.median(borde, axis=0)) ** 2).sum(axis=2))
    # el borde debe ser homogéneo: si varía mucho, el fondo no es liso y la separación no es fiable
    if float(np.percentile(np.sqrt(((borde - np.median(borde, axis=0)) ** 2).sum(axis=1)), 90)) > 14.0:
        raise ErrorEntrada(422, "fondo_no_liso", "El fondo de la foto no es liso (tiene textura, sombras fuertes o varios colores). "
                           "Use un fondo liso, blanco o gris, o una foto del grano sobre fondo negro.")
    m = ndi.binary_opening(dif > UMBRAL_DIF, iterations=2)
    et, n = ndi.label(m)
    if n:
        tam = ndi.sum(m, et, index=np.arange(1, n + 1))
        m = np.isin(et, 1 + np.where(tam >= AREA_RUIDO * m.size)[0])
    m = ndi.binary_fill_holes(m)
    if not AREA_MIN <= m.mean() <= AREA_MAX:
        raise ErrorEntrada(422, "fondo_no_separable", "No se pudo separar el grano del fondo. Use un fondo liso de otro color que el grano.")
    if m.shape != (im.height, im.width):
        m = np.asarray(Image.fromarray(m.astype(np.uint8) * 255).resize(im.size, Image.NEAREST)) > 0
    return Image.fromarray(np.where(m[..., None], np.asarray(im), 0).astype(np.uint8))
