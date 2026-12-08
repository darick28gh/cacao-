"""Tamaño y peso de una muestra de granos enteros a partir de UNA foto, sin balanza ni equipo especial.

Los granos se colocan sobre una hoja A4 blanca (210 × 297 mm) y se fotografía desde arriba. La hoja es la regla:
se detectan sus cuatro esquinas, se corrige la perspectiva y se mide cada grano en milímetros.

El espesor no se ve desde arriba: se supone una fracción del ancho (RAZON_ESPESOR). El peso sale del volumen de un
elipsoide por un factor de densidad efectiva (DENSIDAD_EF, g/cm³). Ambas cifras son SUPUESTOS no validados con granos
pesados de este proyecto: sin balanza el peso es una estimación; con una pesada de referencia (`peso_muestra_g`) el
factor se calibra y queda ajustado a esa muestra.
"""
from __future__ import annotations

import base64
import io
import math
import re

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps
from scipy import ndimage as ndi
from scipy.stats import t as student_t
from skimage.color import rgb2lab
from skimage.filters import threshold_otsu
from skimage.measure import approximate_polygon, find_contours, label, regionprops
from skimage.morphology import convex_hull_image, disk, h_maxima
from skimage.segmentation import find_boundaries, watershed
from skimage.transform import ProjectiveTransform, warp

from .servicio import ErrorEntrada

HOJA_MM = (210.0, 297.0)          # A4
HOJAS = {"a5": (148.0, 210.0), "a4": (210.0, 297.0), "a3": (297.0, 420.0), "carta": (215.9, 279.4)}      # lado corto × lado largo, en mm


def dimensiones_hoja(hoja: str) -> tuple[float, float]:
    """Una hoja conocida (a5, a4, a3, carta) o medidas propias en mm con la forma «210x297» (50 a 1500 mm)."""
    if hoja in HOJAS:
        return HOJAS[hoja]
    m = re.fullmatch(r"(\d+(?:\.\d+)?)x(\d+(?:\.\d+)?)", hoja)
    if m:
        a, b = sorted((float(m.group(1)), float(m.group(2))))
        if 50 <= a and b <= 1500 and b / a <= 1.65:
            return a, b
    raise ErrorEntrada(422, "hoja_invalida", "Tamaño de hoja no admitido: use A5, A4, A3, carta o escriba las medidas de su hoja.")
ESC = 4.0                          # píxeles por mm en la hoja rectificada
LADO_DETECCION = 900               # tamaño de la copia con la que se busca la hoja
LADO_MAX = 2600                    # tamaño máximo con el que se rectifica
MARGEN_MM = 8.0                    # franja de la hoja que se ignora (sombras y bordes)
AREA_MIN_MM2, AREA_MAX_MM2 = 40.0, 700.0
CROMA_MIN = 16.0                   # croma CIELAB por encima del de la hoja para ser grano
L_OSCURO = 33.0                    # luminosidad L* por debajo de la cual todo se considera grano (granos casi negros)
# Contraste con 11 promedios publicados de granos secos fermentados (Dong Nai, Vietnam: 9 variedades; Venezuela; México):
#  - con el espesor medido, masa / volumen del elipsoide = 0,99 ± 0,12 g/cm³  → DENSIDAD_EF = 1,0
#  - espesor / ancho = 0,59 ± 0,06 (0,54 a 0,71)                              → RAZON_ESPESOR = 0,59
#  - con ambos supuestos el error por variedad fue de ~13 % (de −30 % a +25 %): el espesor es lo que más incertidumbre aporta.
RAZON_ESPESOR = 0.59               # espesor / ancho (promedio de la literatura)
DENSIDAD_EF = 1.0                  # g/cm³ efectivos del elipsoide (promedio de la literatura)
CORTE_PEQUENO_G, CORTE_GRANDE_G = 1.0, 1.3   # por defecto; ajustables según la norma o el comprador
MAX_GRANOS = 400
# Objetos que no tienen forma de grano. Medido en 190 granos de las fotos del proyecto: el más redondo tiene alargamiento 1,18
# (y ninguno de 230 mm² o más baja de 1,29) y ninguno llena más del 84 % de su rectángulo. Una elipse llena el 79 %, un cuadrado el 100 %.
ALARGAMIENTO_REDONDO = 1.15        # largo / ancho por debajo del cual un objeto grande es redondo (moneda, botón, tapa)
AREA_REDONDO_MM2 = 230.0           # unos 17 mm de diámetro: la moneda peruana más chica en uso mide 20,5 mm
LLENADO_CUADRADO = 0.90            # parte de su rectángulo mínimo que ocupa: por encima es un cuadrado o rectángulo
CLASES = ("pequeno", "mediano", "grande")
ETIQUETAS = {"pequeno": "Pequeño", "mediano": "Mediano", "grande": "Grande"}
COLORES = {"pequeno": (255, 159, 10), "mediano": (52, 199, 89), "grande": (10, 132, 255)}
ERROR_TIPICO_PESO_PCT = 18        # RMSE relativo del peso sin balanza: validación dejando uno fuera con 11 promedios publicados (MAPE 14,9 %, sesgo +2,7 %); es un error de PROMEDIOS, no de granos sueltos

AVISO = ("Medidas tomadas de una foto sobre hoja A4. El espesor y la densidad son supuestos: sin balanza, el peso es una "
         "estimación; con una pesada de referencia queda calibrado a esa muestra.")


def _gris(rgb: np.ndarray) -> np.ndarray:
    return rgb @ np.array([0.299, 0.587, 0.114])


def _area_poligono(p: np.ndarray) -> float:
    x, y = p[:, 1], p[:, 0]
    return abs(float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))) / 2


def _hoja_esquinas(rgb: np.ndarray) -> np.ndarray:
    """Cuatro esquinas (x, y) de la hoja, en el sistema de la imagen recibida (alto × ancho × 3, 0..1)."""
    alto, ancho = rgb.shape[:2]
    f = min(1.0, LADO_DETECCION / max(alto, ancho))
    pq = np.asarray(Image.fromarray((rgb * 255).astype(np.uint8)).resize((max(8, int(ancho * f)), max(8, int(alto * f))), Image.BILINEAR)) / 255.0
    v, mn = pq.max(axis=2), pq.min(axis=2)
    s = (v - mn) / (v + 1e-6)
    # 0,55 y no 0,78: la sombra de una esquina de la hoja la dejaba fuera de la máscara y la hoja salía de cinco lados (fotos reales de celular)
    m = (v >= max(0.40, 0.55 * np.percentile(v, 92))) & (s <= 0.28)
    m = ndi.binary_opening(m, iterations=2)
    lab, n = ndi.label(m)
    if n == 0:
        raise ErrorEntrada(422, "sin_hoja", "No se encontró la hoja blanca. Ponga los granos sobre una hoja A4 y fotografíela completa.")
    tam = ndi.sum(m, lab, range(1, n + 1))
    comp = lab == (1 + int(np.argmax(tam)))
    if comp.mean() < 0.12:
        raise ErrorEntrada(422, "sin_hoja", "La hoja se ve muy pequeña. Acérquese hasta que ocupe buena parte de la foto.")
    casco = convex_hull_image(ndi.binary_fill_holes(comp))
    cont = max(find_contours(casco.astype(float), 0.5), key=len)
    diag = math.hypot(*casco.shape)
    pts = approximate_polygon(cont, 0.004 * diag)[:-1]       # anillo abierto; el punto de partida del contorno puede caer a mitad de un lado
    while len(pts) > 4:                                      # se quita el vértice que menos área aporta hasta quedar en 4 esquinas
        n_v = len(pts)
        areas = [abs(np.cross(pts[(i + 1) % n_v] - pts[i - 1], pts[i] - pts[i - 1])) / 2 for i in range(n_v)]
        pts = np.delete(pts, int(np.argmin(areas)), axis=0)
    if len(pts) != 4 or _area_poligono(pts) < 0.92 * casco.sum():
        raise ErrorEntrada(422, "hoja_no_rectangular", "No se pudieron distinguir las cuatro esquinas de la hoja. Muéstrela completa y sin cubrir.")
    xy = pts[:, ::-1] / f                       # (fila, col) → (x, y) a la escala recibida
    c = xy.mean(axis=0)
    xy = xy[np.argsort(np.arctan2(xy[:, 1] - c[1], xy[:, 0] - c[0]))]
    return xy


def _rectificar(rgb: np.ndarray, esq: np.ndarray, hoja_mm: tuple[float, float] = HOJA_MM) -> np.ndarray:
    lados = [np.linalg.norm(esq[(i + 1) % 4] - esq[i]) for i in range(4)]
    a, b = (lados[0] + lados[2]) / 2, (lados[1] + lados[3]) / 2
    razon = max(a, b) / max(1e-6, min(a, b))
    if not 1.2 <= razon <= 1.65:
        raise ErrorEntrada(422, "hoja_no_a4", "La hoja no tiene la proporción esperada. Use la hoja entera y tome la foto desde arriba.")
    ancho_mm, alto_mm = (hoja_mm[1], hoja_mm[0]) if a >= b else hoja_mm
    w, h = int(round(ancho_mm * ESC)), int(round(alto_mm * ESC))
    destino = np.array([[0, 0], [w, 0], [w, h], [0, h]], float)
    t = ProjectiveTransform()
    t.estimate(destino, esq)
    return np.clip(warp(rgb, t, output_shape=(h, w), order=1, mode="edge"), 0, 1)


def _llenado_rectangulo(r) -> float:
    """Área del objeto entre la del rectángulo más ajustado que lo contiene (se prueban giros de 0 a 87°)."""
    ys, xs = np.nonzero(r.image)
    pts = np.stack([xs, ys], axis=1).astype(float)
    menor = math.inf
    for a in np.radians(np.arange(0, 90, 3)):
        c, s = math.cos(a), math.sin(a)
        u, v = pts @ (c, s), pts @ (-s, c)
        menor = min(menor, (u.max() - u.min() + 1) * (v.max() - v.min() + 1))
    return r.area / menor


def _es_redondo(r) -> bool:
    return r.major_axis_length < ALARGAMIENTO_REDONDO * r.minor_axis_length


def _separar(mascara: np.ndarray) -> np.ndarray:
    """Etiqueta granos; los que se tocan se parten con cuencas sobre la distancia al fondo."""
    lab = label(mascara)
    sal = np.zeros_like(lab)
    k = 0
    props = regionprops(lab)
    compactos = [r.area for r in props if r.solidity >= 0.9 and r.area > AREA_MIN_MM2 * ESC ** 2]
    tipica = float(np.median(compactos)) if len(compactos) >= 3 else (float(np.median([r.area for r in props])) if props else 0.0)
    for r in props:
        sub = lab[r.slice] == r.label
        # solo se parte lo que tiene forma de dos granos pegados Y el área de más de uno (así un grano gris o con moho, de contorno irregular, no se corta en dos)
        if r.solidity < 0.88 and r.area > 1.6 * tipica and r.area > 2 * AREA_MIN_MM2 * ESC ** 2:
            dist = ndi.distance_transform_edt(np.pad(sub, 1))[1:-1, 1:-1]
            marc = label(h_maxima(ndi.gaussian_filter(dist, 1.5), 0.15 * dist.max()))
            if marc.max() > 1:
                sub_lab = watershed(-dist, marc, mask=sub)
                for j in range(1, sub_lab.max() + 1):
                    k += 1
                    sal[r.slice][sub_lab == j] = k
                continue
        k += 1
        sal[r.slice][sub] = k
    return sal


def _unir_fragmentos(lab: np.ndarray) -> np.ndarray:
    """Un grano con moho blanco o roto puede quedar en dos o tres trozos separados. Si dos trozos pequeños, juntos, forman un grano
    de tamaño normal (su envolvente convexa), se unen en uno. No se une nada a un grano que ya está completo."""
    props = regionprops(lab)
    if len(props) < 3:
        return lab
    areas = np.array([r.area for r in props], float)
    ref = float(np.median(areas[areas >= 0.6 * areas.max()]))          # área de un grano completo
    lab = lab.copy()
    for r in sorted(props, key=lambda p: p.area):
        if r.area >= 0.7 * ref or not (lab == r.label).any():
            continue
        dist = ndi.distance_transform_edt(lab != r.label)
        vecinos = [int(v) for v in np.unique(lab[(dist < 5 * ESC) & (lab > 0) & (lab != r.label)])]
        mejor = None
        for v in vecinos:
            av = float((lab == v).sum())
            if av >= 0.75 * ref:
                continue
            union = (lab == r.label) | (lab == v)
            ys, xs = np.where(union)
            hull = convex_hull_image(union[ys.min():ys.max() + 1, xs.min():xs.max() + 1])
            if 0.7 * ref <= hull.sum() <= 1.5 * ref and (mejor is None or hull.sum() < mejor[1]):
                mejor = (v, hull.sum(), (ys.min(), xs.min(), hull))
        if mejor:
            v, _, (y0, x0, hull) = mejor
            sub = lab[y0:y0 + hull.shape[0], x0:x0 + hull.shape[1]]
            sub[hull & ((sub == 0) | (sub == r.label))] = v
            lab[lab == r.label] = v
    return lab


def _envolvente_convexa(lab: np.ndarray, area_max_px: float) -> np.ndarray:
    """Cada grano suelto se rellena con su envolvente convexa (un grano es convexo): recupera zonas oscuras que el color no captó.
    Solo donde no hay otro grano; los montones (área grande) no se tocan."""
    sal = lab.copy()
    for r in regionprops(lab):
        if r.area > area_max_px:
            continue
        hull = convex_hull_image(r.image)
        sub = sal[r.slice]
        sub[hull & (sub == 0)] = r.label
    return sal


def _contorno(lab: np.ndarray, etiqueta: int) -> list[list[int]]:
    """Contorno simplificado del grano (lista de [x, y] en píxeles de la imagen devuelta), para resaltarlo en la página."""
    m = lab == etiqueta
    ys, xs = np.where(m)
    if ys.size == 0:
        return []
    y0, x0 = ys.min(), xs.min()
    sub = np.pad(m[y0:ys.max() + 1, x0:xs.max() + 1], 1)
    c = approximate_polygon(max(find_contours(sub.astype(float), 0.5), key=len), 1.2)
    return [[int(x0 + p[1] - 1), int(y0 + p[0] - 1)] for p in c]


def _imagen_resultado(rect: np.ndarray, lab: np.ndarray, granos: list[dict], fuente_px: int = 26) -> str:
    im = (rect * 255).astype(np.uint8).copy()
    por_id = {g["id"]: g for g in granos}
    for gid, g in por_id.items():
        borde = find_boundaries(lab == g["_etiqueta"], mode="outer")
        borde = ndi.binary_dilation(borde, iterations=max(1, fuente_px // 22))
        im[borde] = COLORES[g["clase"]]
    pil = Image.fromarray(im)
    d = ImageDraw.Draw(pil)
    fuente = ImageFont.load_default(size=fuente_px)
    for g in granos:
        x, y = g["_centro"]
        d.text((x, y), str(g["id"]), fill=(255, 255, 255), font=fuente, anchor="mm", stroke_width=3, stroke_fill=(0, 0, 0))
    buf = io.BytesIO()
    pil.save(buf, "JPEG", quality=85)
    return base64.b64encode(buf.getvalue()).decode()


def medir(imagen: Image.Image, peso_muestra_g: float | None = None,
          corte_pequeno: float = CORTE_PEQUENO_G, corte_grande: float = CORTE_GRANDE_G, hoja: str = "a4") -> dict:
    hoja_mm = dimensiones_hoja(hoja)
    if not 0 < corte_pequeno < corte_grande:
        raise ErrorEntrada(422, "cortes_invalidos", "El corte de «pequeño» debe ser menor que el de «grande».")
    if peso_muestra_g is not None and not 0 < peso_muestra_g < 5000:
        raise ErrorEntrada(422, "peso_invalido", "El peso de la muestra debe estar entre 0 y 5000 g.")
    im = ImageOps.exif_transpose(imagen).convert("RGB")
    f = min(1.0, LADO_MAX / max(im.size))
    if f < 1:
        im = im.resize((int(im.width * f), int(im.height * f)), Image.LANCZOS)
    rgb = np.asarray(im, dtype=np.float64) / 255.0

    rect = _rectificar(rgb, _hoja_esquinas(rgb), hoja_mm)
    gris = _gris(rect)
    m = int(MARGEN_MM * ESC)
    interior = np.zeros(gris.shape, bool)
    interior[m:-m, m:-m] = True
    # El grano es cromático (marrón) o muy oscuro; la sombra sobre la hoja es gris neutra. Por eso se segmenta por color (croma en CIELAB)
    # y no por brillo: así la sombra no se suma al grano y los granos claros no se pierden.
    lab_r = rgb2lab(rect)
    croma = np.hypot(lab_r[..., 1], lab_r[..., 2])
    base = float(np.median(croma[interior]))
    masc = ((croma - base > CROMA_MIN) | (lab_r[..., 0] < L_OSCURO)) & interior
    masc = ndi.binary_opening(masc, iterations=2)
    masc = ndi.binary_fill_holes(ndi.binary_closing(masc, structure=disk(int(2.5 * ESC))))     # une los trozos de un mismo grano oscuro
    masc = ndi.binary_dilation(masc) & interior       # el umbral de croma recorta ~1 px (0,25 mm) del borde: se devuelve
    lab = _envolvente_convexa(_unir_fragmentos(_separar(masc)), AREA_MAX_MM2 * ESC ** 2)

    granos, ignorados = [], {"muy_pequeno": 0, "muy_grande": 0, "en_borde": 0, "no_es_grano": 0}
    for r in regionprops(lab):
        area = r.area / ESC ** 2
        y0, x0, y1, x1 = r.bbox
        if y0 <= m + 1 or x0 <= m + 1 or y1 >= gris.shape[0] - m - 1 or x1 >= gris.shape[1] - m - 1:
            ignorados["en_borde"] += 1
        elif area < AREA_MIN_MM2:
            ignorados["muy_pequeno"] += 1
        elif area > AREA_MAX_MM2:
            ignorados["muy_grande"] += 1
        elif (area >= AREA_REDONDO_MM2 and _es_redondo(r)) or _llenado_rectangulo(r) >= LLENADO_CUADRADO:
            ignorados["no_es_grano"] += 1
        else:
            largo, ancho = r.major_axis_length / ESC, r.minor_axis_length / ESC
            granos.append({"_etiqueta": r.label, "_centro": (r.centroid[1], r.centroid[0]), "largo_mm": largo, "ancho_mm": ancho,
                           "area_mm2": area, "_volumen_mm3": math.pi / 6 * largo * ancho * (RAZON_ESPESOR * ancho)})
    if not granos:
        raise ErrorEntrada(422, "sin_granos", "No se detectó ningún grano entero sobre la hoja. Sepárelos entre sí y manténgalos dentro de la hoja.")
    if len(granos) > MAX_GRANOS:
        raise ErrorEntrada(422, "demasiados_granos", f"Hay más de {MAX_GRANOS} granos en la foto.")

    res = _cerrar(granos, rect, lab, peso_muestra_g, corte_pequeno, corte_grande, ignorados, ESC, 26,
                  {"origen": "hoja_" + hoja, "hoja": hoja, "hoja_mm": list(hoja_mm), "perspectiva_corregida": True})
    _revisar_escala(res, hoja_mm)
    return res


LARGO_TIPICO_MM = (17.0, 30.0)     # rango en el que cae el largo medio de un lote de cacao seco; fuera de él casi seguro la hoja no es la elegida
LARGO_REFERENCIA_MM = 23.0         # largo medio habitual, para sugerir qué hoja es


def _revisar_escala(res: dict, hoja_mm: tuple[float, float]) -> None:
    """Si el largo medio no es de cacao, probablemente la hoja no es del tamaño elegido: lo avisa y sugiere la hoja que daría un largo habitual."""
    largo = res["lote"]["largo_medio_mm"]
    res["escala"]["plausible"] = LARGO_TIPICO_MM[0] <= largo <= LARGO_TIPICO_MM[1]
    if res["escala"]["plausible"]:
        return
    cand = []
    for nombre, dim in HOJAS.items():
        if dim == hoja_mm:
            continue
        l = largo * dim[1] / hoja_mm[1]                       # el largo medido crece con el lado de la hoja
        if LARGO_TIPICO_MM[0] <= l <= LARGO_TIPICO_MM[1]:
            cand.append((abs(l - LARGO_REFERENCIA_MM), nombre, l))
    res["escala"]["advertencia"] = (f"Con esta hoja, el largo medio sale {largo} mm, fuera de lo habitual en cacao seco ({LARGO_TIPICO_MM[0]:.0f} a {LARGO_TIPICO_MM[1]:.0f} mm). "
                                    "Lo más probable es que su hoja no sea del tamaño elegido.")
    if cand:
        _, nombre, l = min(cand)
        res["escala"]["sugerencia_hoja"] = {"hoja": nombre, "largo_medio_mm": round(l, 1)}


def _n_para_5_pct(cv: float) -> int:
    """Granos para estimar el peso medio con ±5 % de precisión relativa: n = (t·CV/0,05)², con t de n − 1 grados de libertad (iterado)."""
    n = max(2, math.ceil((1.96 * cv / 0.05) ** 2))
    for _ in range(8):
        n = max(2, math.ceil((float(student_t.ppf(0.975, n - 1)) * cv / 0.05) ** 2))
    return n


def _cerrar(granos, rect, lab, peso_muestra_g, corte_pequeno, corte_grande, ignorados, px_por_mm, fuente_px, escala) -> dict:
    """Peso, clases y estadísticas del lote a partir de granos con largo_mm, ancho_mm, area_mm2 y _volumen_mm3."""
    granos.sort(key=lambda g: (round(g["_centro"][1] / (6 * px_por_mm)), g["_centro"][0]))   # orden de lectura
    vol_total_cm3 = sum(g["_volumen_mm3"] for g in granos) / 1000.0
    calibrado = peso_muestra_g is not None
    densidad = (peso_muestra_g / vol_total_cm3) if calibrado else DENSIDAD_EF
    pesos = []
    for i, g in enumerate(granos, 1):
        g["id"] = i
        g["peso_g"] = densidad * g["_volumen_mm3"] / 1000.0
        g["clase"] = "pequeno" if g["peso_g"] < corte_pequeno else "grande" if g["peso_g"] >= corte_grande else "mediano"
        pesos.append(g["peso_g"])
    p = np.array(pesos)
    n = len(p)
    media, sd = float(p.mean()), float(p.std(ddof=1)) if n > 1 else 0.0
    cv = sd / media if media else 0.0
    ic = float(student_t.ppf(0.975, n - 1)) * sd / math.sqrt(n) if n > 1 else float("nan")      # margen de error (t de Student): media ± margen
    n_5 = _n_para_5_pct(cv) if cv else n
    cuentas = {c: sum(1 for g in granos if g["clase"] == c) for c in CLASES}
    return {
        "modo": "medido",
        "granos": [{"id": g["id"], "largo_mm": round(g["largo_mm"], 1), "ancho_mm": round(g["ancho_mm"], 1),
                    "area_mm2": round(g["area_mm2"], 0), "peso_g": round(g["peso_g"], 2), "clase": g["clase"],
                    "centro_mm": [round(g["_centro"][0] / px_por_mm, 1), round(g["_centro"][1] / px_por_mm, 1)],
                    "contorno": _contorno(lab, g["_etiqueta"])} for g in granos],
        "lote": {
            "n": n,
            "peso_medio_g": round(media, 2), "peso_sd_g": round(sd, 2), "cv": round(cv, 3),
            "peso_medio_ic95_g": [round(media - ic, 2), round(media + ic, 2)] if n > 1 else None,
            "granos_por_100_g": round(100.0 / media, 0),
            "largo_medio_mm": round(float(np.mean([g["largo_mm"] for g in granos])), 1),
            "ancho_medio_mm": round(float(np.mean([g["ancho_mm"] for g in granos])), 1),
            "por_clase": [{"clase": c, "etiqueta": ETIQUETAS[c], "cantidad": cuentas[c], "porcentaje": round(100.0 * cuentas[c] / n, 1)} for c in CLASES],
            "granos_para_mas_menos_5_pct": n_5,
        },
        "peso": {"calibrado": calibrado, "densidad_efectiva_g_cm3": round(densidad, 3), "razon_espesor_supuesta": RAZON_ESPESOR,
                 "error_tipico_pct": None if calibrado else ERROR_TIPICO_PESO_PCT},
        "cortes_g": {"pequeno_menor_que": corte_pequeno, "grande_desde": corte_grande},
        "ignorados": ignorados,
        "imagen_jpg_base64": _imagen_resultado(rect, lab, granos, fuente_px),
        "imagen": {"ancho_px": rect.shape[1], "alto_px": rect.shape[0], "px_por_mm": round(px_por_mm, 2)},
        "escala": escala,
        "aviso": AVISO,
    }


# ------------------------------------------------------------------ sin hoja A4
UMBRAL_LIBRE = 20.0            # distancia CIELAB mínima al fondo para ser grano
LADO_LIBRE = 1800
AVISO_RELATIVO = ("Sin una medida de referencia en la foto no se pueden dar milímetros ni gramos: solo el tamaño de cada grano frente a la mediana del grupo. "
                  "Ponga una moneda de 1 sol (25,5 mm) o una regla junto a los granos, o use una hoja A4.")
CORTE_REL_PEQUENO, CORTE_REL_GRANDE = 0.8, 1.25   # índice de tamaño (largo × ancho²) frente a la mediana


def _segmentar_libre(rgb: np.ndarray) -> np.ndarray:
    lab = rgb2lab(rgb)
    alto, ancho = rgb.shape[:2]
    k = max(6, min(alto, ancho) // 40)
    borde = np.concatenate([lab[:k].reshape(-1, 3), lab[-k:].reshape(-1, 3), lab[:, :k].reshape(-1, 3), lab[:, -k:].reshape(-1, 3)])
    dif = np.sqrt(((lab - np.median(borde, axis=0)) ** 2).sum(axis=2))
    m = ndi.binary_opening(dif > UMBRAL_LIBRE, iterations=2)
    return ndi.binary_fill_holes(m)


def _separar_libre(masc: np.ndarray) -> np.ndarray:
    """Parte los granos pegados con cuencas; el tamaño típico se toma de los componentes compactos (sin escala conocida)."""
    lab = label(masc)
    props = regionprops(lab)
    if not props:
        return lab
    areas = np.array([r.area for r in props])
    compactos = areas[np.array([r.solidity for r in props]) >= 0.92]
    ref = float(np.median(compactos)) if len(compactos) >= 3 else float(np.median(areas))
    sal, k = np.zeros_like(lab), 0
    for r in props:
        sub = lab[r.slice] == r.label
        if (r.solidity < 0.9 or r.area > 1.6 * ref) and r.area > 1.2 * ref:
            dist = ndi.distance_transform_edt(np.pad(sub, 1))[1:-1, 1:-1]
            marc = label(h_maxima(ndi.gaussian_filter(dist, max(1.0, math.sqrt(ref) / 10)), 0.12 * dist.max()))
            if marc.max() > 1:
                sub_lab = watershed(-dist, marc, mask=sub)
                for j in range(1, sub_lab.max() + 1):
                    k += 1
                    sal[r.slice][sub_lab == j] = k
                continue
        k += 1
        sal[r.slice][sub] = k
    return sal


def _granos_libres(rgb: np.ndarray):
    lab = _separar_libre(_segmentar_libre(rgb))
    props = regionprops(lab)
    if not props:
        raise ErrorEntrada(422, "sin_granos", "No se distingue ningún grano del fondo. Use un fondo claro y liso, con los granos separados.")
    alto, ancho = rgb.shape[:2]
    areas = np.array([r.area for r in props])
    compactos = areas[np.array([r.solidity for r in props]) >= 0.92]
    ref = float(np.median(compactos)) if len(compactos) >= 3 else float(np.median(areas))
    granos, ign = [], {"agrupados": 0, "fragmentos": 0, "en_borde": 0, "no_es_grano": 0}
    for r in props:
        y0, x0, y1, x1 = r.bbox
        if y0 <= 2 or x0 <= 2 or y1 >= alto - 2 or x1 >= ancho - 2:
            ign["en_borde"] += 1
        elif r.area < 0.35 * ref:
            ign["fragmentos"] += 1
        elif (r.area > 1.2 * ref and _es_redondo(r)) or _llenado_rectangulo(r) >= LLENADO_CUADRADO:   # sin escala: redondo y mayor que un grano
            ign["no_es_grano"] += 1
        elif r.area > 2.2 * ref or r.solidity < 0.82:
            ign["agrupados"] += 1
        else:
            granos.append({"_etiqueta": r.label, "_centro": (r.centroid[1], r.centroid[0]), "_largo_px": r.major_axis_length,
                           "_ancho_px": r.minor_axis_length, "_area_px": float(r.area)})
    estimados = float(areas.sum() / ref)                      # granos que caben en el área ocupada (si estuvieran sueltos)
    if len(granos) < 0.4 * estimados:
        raise ErrorEntrada(422, "granos_pegados", f"Los granos están pegados o amontonados: solo se pueden medir {len(granos)} de unos {round(estimados)}. "
                           "Sepárelos sobre la superficie, sin tocarse, y vuelva a fotografiar.")
    if len(granos) < 3:
        raise ErrorEntrada(422, "pocos_granos", "Se distinguen menos de 3 granos sueltos. Sepárelos entre sí (sin tocarse) y fotografíelos sobre un fondo liso.")
    ign["estimados_en_foto"] = round(estimados)
    if len(granos) > MAX_GRANOS:
        raise ErrorEntrada(422, "demasiados_granos", f"Hay más de {MAX_GRANOS} granos en la foto.")
    return lab, granos, ign


def medir_libre(imagen: Image.Image, referencia: tuple | None = None, peso_muestra_g: float | None = None,
                corte_pequeno: float = CORTE_PEQUENO_G, corte_grande: float = CORTE_GRANDE_G) -> dict:
    """Foto sin hoja A4. Con `referencia` = (x1, y1, x2, y2, mm) (puntos como fracciones 0..1 de la foto y la distancia real entre ellos)
    se miden mm y gramos (sin corregir la perspectiva); sin referencia solo se da el tamaño relativo al grupo."""
    if not 0 < corte_pequeno < corte_grande:
        raise ErrorEntrada(422, "cortes_invalidos", "El corte de «pequeño» debe ser menor que el de «grande».")
    if peso_muestra_g is not None and not 0 < peso_muestra_g < 5000:
        raise ErrorEntrada(422, "peso_invalido", "El peso de la muestra debe estar entre 0 y 5000 g.")
    im = ImageOps.exif_transpose(imagen).convert("RGB")
    f = min(1.0, LADO_LIBRE / max(im.size))
    if f < 1:
        im = im.resize((int(im.width * f), int(im.height * f)), Image.LANCZOS)
    rgb = np.asarray(im, dtype=np.float64) / 255.0
    alto, ancho = rgb.shape[:2]
    lab, granos, ign = _granos_libres(rgb)
    fuente = max(14, min(alto, ancho) // 45)

    if referencia is not None:
        x1, y1, x2, y2, mm = referencia
        d = math.hypot((x2 - x1) * ancho, (y2 - y1) * alto)
        if not 1.0 <= mm <= 500.0 or d < 0.02 * max(alto, ancho):
            raise ErrorEntrada(422, "referencia_invalida", "Marque dos puntos separados y escriba la distancia real entre ellos (1 a 500 mm).")
        s = d / mm                                            # píxeles por mm
        for g in granos:
            g["largo_mm"], g["ancho_mm"], g["area_mm2"] = g["_largo_px"] / s, g["_ancho_px"] / s, g["_area_px"] / s ** 2
            g["_volumen_mm3"] = math.pi / 6 * g["largo_mm"] * g["ancho_mm"] * (RAZON_ESPESOR * g["ancho_mm"])
        res = _cerrar(granos, rgb, lab, peso_muestra_g, corte_pequeno, corte_grande, ign, s, fuente,
                      {"origen": "referencia_manual", "perspectiva_corregida": False, "referencia_mm": mm})
        largo = res["lote"]["largo_medio_mm"]
        res["escala"]["plausible"] = 12.0 <= largo <= 35.0
        if not res["escala"]["plausible"]:
            res["escala"]["advertencia"] = f"El largo medio sale {largo} mm, poco habitual en granos de cacao (20 a 26 mm). Revise la referencia que marcó."
        return res

    granos.sort(key=lambda g: (round(g["_centro"][1] / (0.06 * alto)), g["_centro"][0]))
    idx = np.array([g["_largo_px"] * g["_ancho_px"] ** 2 for g in granos])
    idx = idx / np.median(idx)
    largo_mediano, ancho_mediano = np.median([g["_largo_px"] for g in granos]), np.median([g["_ancho_px"] for g in granos])
    for i, (g, v) in enumerate(zip(granos, idx), 1):
        g["id"], g["indice"] = i, float(v)
        g["clase"] = "pequeno" if v < CORTE_REL_PEQUENO else "grande" if v >= CORTE_REL_GRANDE else "mediano"
    n = len(granos)
    cuentas = {c: sum(1 for g in granos if g["clase"] == c) for c in CLASES}
    return {
        "modo": "relativo",
        "granos": [{"id": g["id"], "largo_rel": round(g["_largo_px"] / largo_mediano, 2), "ancho_rel": round(g["_ancho_px"] / ancho_mediano, 2),
                    "tamano_rel": round(g["indice"], 2), "clase": g["clase"], "contorno": _contorno(lab, g["_etiqueta"])} for g in granos],
        "lote": {
            "n": n,
            "por_clase": [{"clase": c, "etiqueta": ETIQUETAS[c], "cantidad": cuentas[c], "porcentaje": round(100.0 * cuentas[c] / n, 1)} for c in CLASES],
            "tamano_rel_p10": round(float(np.percentile(idx, 10)), 2), "tamano_rel_p90": round(float(np.percentile(idx, 90)), 2),
            "cv_tamano": round(float(idx.std(ddof=1) / idx.mean()), 2),
        },
        "cortes_rel": {"pequeno_menor_que": CORTE_REL_PEQUENO, "grande_desde": CORTE_REL_GRANDE},
        "ignorados": ign,
        "imagen_jpg_base64": _imagen_resultado(rgb, lab, granos, fuente),
        "imagen": {"ancho_px": ancho, "alto_px": alto},
        "escala": {"origen": "ninguna"},
        "aviso": AVISO_RELATIVO,
    }
