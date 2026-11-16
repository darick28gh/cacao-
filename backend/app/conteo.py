"""Conteo de granos: separa cada grano de una imagen sobre fondo negro para clasificarlo por separado.

Usa el mismo criterio de fondo que el preprocesamiento (canal máximo <= UMBRAL_FONDO). Cada región conexa es un grano; si una
región es claramente cóncava (granos que se tocan) se divide con una transformada de distancia y cuencas (watershed).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from skimage.morphology import convex_hull_image, h_maxima
from skimage.segmentation import watershed

from . import config as CE

SOLIDEZ_MIN = 0.90       # área / casco convexo; por debajo, la región puede ser varios granos pegados (los granos sueltos rondan 0,97)
H_RELATIVA = 0.2         # el cuello entre dos granos debe ser al menos esta fracción del radio máximo para separarlos
LADO_DIVISION = 300      # la división se calcula sobre una versión reducida de la región
AREA_RUIDO = 0.05        # por debajo de esta fracción del grano típico (o de AREA_MIN_PX) es ruido y no se informa
AREA_MIN = 0.2           # por debajo de esta fracción del grano típico es un fragmento y no se cuenta
AREA_MIN_PX = 64


@dataclass
class Grano:
    caja: tuple[int, int, int, int]   # x, y, ancho, alto en píxeles de la imagen original
    area: int
    mascara: np.ndarray               # bool, del tamaño de la caja


def _dividir(mascara: np.ndarray) -> np.ndarray:
    """Etiqueta 1..k los granos que se tocan dentro de una región conexa (todo 1 si es un solo grano)."""
    alto, ancho = mascara.shape
    paso = max(1, -(-max(alto, ancho) // LADO_DIVISION))
    chica = mascara[::paso, ::paso]
    if chica.sum() < 25 or chica.sum() / convex_hull_image(chica).sum() >= SOLIDEZ_MIN:
        return mascara.astype(np.uint8)
    dist = ndi.gaussian_filter(ndi.distance_transform_edt(chica), 1.0)
    marcadores, k = ndi.label(h_maxima(dist, H_RELATIVA * dist.max()))
    if k <= 1 or k > 255:
        return mascara.astype(np.uint8)
    etiquetas = watershed(-dist, marcadores, mask=chica).astype(np.uint8)
    grande = np.asarray(Image.fromarray(etiquetas).resize((ancho, alto), Image.NEAREST))
    if (mascara & (grande == 0)).any():  # bordes que la versión reducida no cubre: toman la etiqueta más cercana
        grande = grande[tuple(ndi.distance_transform_edt(grande == 0, return_distances=False, return_indices=True))]
    return np.where(mascara, grande, 0)


def segmentar(rgb: np.ndarray) -> tuple[list[Grano], int]:
    """Devuelve (granos en orden de lectura, fragmentos ignorados) para una imagen RGB con los granos sobre fondo negro."""
    solido = ndi.binary_fill_holes(rgb.max(axis=2) > CE.UMBRAL_FONDO)
    etiquetas, _ = ndi.label(solido)
    regiones: list[Grano] = []
    for i, caja in enumerate(ndi.find_objects(etiquetas), start=1):
        partes = _dividir(etiquetas[caja] == i)
        for j, sub in enumerate(ndi.find_objects(partes), start=1):
            if sub is None:
                continue
            m = partes[sub] == j
            y0, x0 = caja[0].start + sub[0].start, caja[1].start + sub[1].start
            regiones.append(Grano((x0, y0, m.shape[1], m.shape[0]), int(m.sum()), m))
    if not regiones:
        return [], 0

    areas = np.array([g.area for g in regiones])
    tipico = float(np.median(areas[areas >= 0.25 * areas.max()]))
    granos = [g for g in regiones if g.area >= max(AREA_MIN_PX, AREA_MIN * tipico)]
    fragmentos = sum(1 for g in regiones if g.area < AREA_MIN * tipico and g.area >= max(AREA_MIN_PX, AREA_RUIDO * tipico))
    return _orden_de_lectura(granos), fragmentos


def _orden_de_lectura(granos: list[Grano]) -> list[Grano]:
    """De arriba abajo y de izquierda a derecha, agrupando en filas por la mitad de la altura típica."""
    if not granos:
        return granos
    alto = float(np.median([g.caja[3] for g in granos]))
    por_y = sorted(granos, key=lambda g: g.caja[1] + g.caja[3] / 2)
    filas, ancla = [], None
    for g in por_y:
        cy = g.caja[1] + g.caja[3] / 2
        if ancla is None or cy - ancla > 0.5 * alto:
            filas.append([])
            ancla = cy
        filas[-1].append(g)
    return [g for fila in filas for g in sorted(fila, key=lambda g: g.caja[0] + g.caja[2] / 2)]
