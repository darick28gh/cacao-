"""Preprocesamiento del grano y extracción de las representaciones C, CT y DP.

Copia de entrenamiento/caracteristicas.py (el código es idéntico salvo el import de la configuración), de modo que la
imagen de consulta recibe exactamente las mismas transformaciones que las imágenes de desarrollo. Si se cambia allí,
hay que reentrenar y volver a copiar aquí junto con el modelo.
"""
from __future__ import annotations

import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from skimage.color import rgb2hsv, rgb2lab
from skimage.feature import graycomatrix, graycoprops

from . import config as C

NOMBRES_C = [f"{c}_bin{i:02d}" for c in "HSVLab" for i in range(C.BINS)] + \
            [f"{c}_{s}" for c in "HSVLab" for s in ("media", "desv")]
PROPS_GLCM = ["contrast", "homogeneity", "energy", "correlation"]


class GranoNoEncontrado(ValueError):
    pass


def preparar_grano(imagen: Image.Image) -> tuple[np.ndarray, np.ndarray]:
    """Devuelve (rgb, mascara) del grano recortado y reescalado; el fondo queda en negro.

    1) máscara = píxeles con canal máximo > UMBRAL_FONDO; 2) mayor componente conexo y relleno de huecos;
    3) recorte al rectángulo mínimo; 4) lado mayor a LADO_RECORTE conservando la relación de aspecto;
    5) erosión de la máscara para descartar el borde mezclado con el fondo.
    """
    a = np.asarray(imagen.convert("RGB"))
    m = a.max(axis=2) > C.UMBRAL_FONDO
    etiquetas, n = ndi.label(m)
    if n == 0:
        raise GranoNoEncontrado("la imagen no contiene píxeles distintos del fondo")
    tamanos = ndi.sum(m, etiquetas, index=np.arange(1, n + 1))
    m = ndi.binary_fill_holes(etiquetas == (int(np.argmax(tamanos)) + 1))
    ys, xs = np.where(m)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    rgb = np.where(m[..., None], a, 0).astype(np.uint8)[y0:y1, x0:x1]
    m = m[y0:y1, x0:x1]
    alto, ancho = m.shape
    esc = C.LADO_RECORTE / max(alto, ancho)
    nuevo = (max(1, round(ancho * esc)), max(1, round(alto * esc)))
    rgb = np.asarray(Image.fromarray(rgb).resize(nuevo, Image.LANCZOS))
    m = np.asarray(Image.fromarray(m.astype(np.uint8) * 255).resize(nuevo, Image.NEAREST)) > 0
    m = ndi.binary_erosion(m, iterations=C.EROSION_PX)
    if m.sum() < 100:
        raise GranoNoEncontrado("la región del grano es demasiado pequeña")
    rgb = np.where(m[..., None], rgb, 0).astype(np.uint8)
    return rgb, m


def _canales_color(rgb: np.ndarray) -> dict[str, np.ndarray]:
    hsv = rgb2hsv(rgb)
    lab = rgb2lab(rgb)
    return {"H": hsv[..., 0], "S": hsv[..., 1], "V": hsv[..., 2], "L": lab[..., 0], "a": lab[..., 1], "b": lab[..., 2]}


def caracteristicas_c(rgb: np.ndarray, m: np.ndarray) -> np.ndarray:
    """Histogramas de 16 intervalos por canal HSV y CIELAB, más media y desviación de los seis canales (108)."""
    canales = _canales_color(rgb)
    hist, est = [], []
    for nombre in "HSVLab":
        x = canales[nombre][m]
        h, _ = np.histogram(x, bins=C.BINS, range=C.RANGOS[nombre])
        hist.append(h / x.size)
    for nombre in "HSVLab":
        x = canales[nombre][m]
        est += [x.mean(), x.std()]
    return np.concatenate(hist + [np.array(est)]).astype(np.float32)


def caracteristicas_glcm(rgb: np.ndarray, m: np.ndarray) -> np.ndarray:
    """GLCM en gris de 32 niveles (0 = fondo, excluido), distancias 1/2/4 y 4 orientaciones (48)."""
    gris = rgb[..., 0] * 0.2989 + rgb[..., 1] * 0.5870 + rgb[..., 2] * 0.1140
    q = 1 + np.minimum((gris / 256.0 * (C.GLCM_NIVELES - 1)).astype(np.int32), C.GLCM_NIVELES - 2)
    q = np.where(m, q, 0).astype(np.uint8)
    angulos = [np.deg2rad(g) for g in C.GLCM_ANGULOS_GRADOS]
    g = graycomatrix(q, C.GLCM_DISTANCIAS, angulos, levels=C.GLCM_NIVELES, symmetric=True, normed=False).astype(np.float64)
    g[0, :, :, :] = 0
    g[:, 0, :, :] = 0
    suma = g.sum(axis=(0, 1), keepdims=True)
    g = np.divide(g, suma, out=np.zeros_like(g), where=suma > 0)
    out = [np.nan_to_num(graycoprops(g, p)).flatten() for p in PROPS_GLCM]
    return np.concatenate(out).astype(np.float32)


def caracteristicas_ct(rgb: np.ndarray, m: np.ndarray) -> np.ndarray:
    return np.concatenate([caracteristicas_c(rgb, m), caracteristicas_glcm(rgb, m)])


# ------------------------- DP: MobileNetV3-Large congelada -------------------------
_MODELO = None


def _modelo_dp():
    global _MODELO
    if _MODELO is None:
        import torch
        from torchvision.models import MobileNet_V3_Large_Weights, mobilenet_v3_large

        torch.set_num_threads(max(1, torch.get_num_threads()))
        mod = mobilenet_v3_large(weights=MobileNet_V3_Large_Weights.IMAGENET1K_V1).eval()
        for p in mod.parameters():
            p.requires_grad_(False)
        _MODELO = mod
    return _MODELO


def tensor_dp(rgb: np.ndarray) -> np.ndarray:
    """Lienzo negro de 224 × 224 con el grano centrado y sin deformarlo; normalización de ImageNet."""
    h, w = rgb.shape[:2]
    esc = C.LADO_DP / max(h, w)
    nuevo = (max(1, round(w * esc)), max(1, round(h * esc)))
    im = np.asarray(Image.fromarray(rgb).resize(nuevo, Image.BILINEAR))
    lienzo = np.zeros((C.LADO_DP, C.LADO_DP, 3), dtype=np.uint8)
    y0, x0 = (C.LADO_DP - nuevo[1]) // 2, (C.LADO_DP - nuevo[0]) // 2
    lienzo[y0:y0 + nuevo[1], x0:x0 + nuevo[0]] = im
    x = lienzo.astype(np.float32) / 255.0
    media = np.array([0.485, 0.456, 0.406], dtype=np.float32)
    desv = np.array([0.229, 0.224, 0.225], dtype=np.float32)
    return ((x - media) / desv).transpose(2, 0, 1)


def caracteristicas_dp(lote_rgb: list[np.ndarray]) -> tuple[np.ndarray, np.ndarray]:
    """Devuelve (vector de 1280 antes de la capa final, vector de 960 tras el pooling) para cada imagen."""
    import torch

    mod = _modelo_dp()
    x = torch.from_numpy(np.stack([tensor_dp(r) for r in lote_rgb]))
    with torch.no_grad():
        f = mod.avgpool(mod.features(x)).flatten(1)      # 960
        oculto = mod.classifier[:-1](f)                   # 1280 (Linear + Hardswish; el Dropout no actúa en eval)
    return oculto.numpy().astype(np.float32), f.numpy().astype(np.float32)
