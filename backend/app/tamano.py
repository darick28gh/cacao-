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

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps
from scipy import ndimage as ndi
from skimage.color import rgb2lab
from skimage.filters import threshold_otsu
from skimage.measure import approximate_polygon, find_contours, label, regionprops
from skimage.morphology import convex_hull_image, h_maxima
from skimage.segmentation import find_boundaries, watershed
from skimage.transform import ProjectiveTransform, warp

from .servicio import ErrorEntrada

HOJA_MM = (210.0, 297.0)          # A4
ESC = 4.0                          # píxeles por mm en la hoja rectificada
LADO_DETECCION = 900               # tamaño de la copia con la que se busca la hoja
LADO_MAX = 2600                    # tamaño máximo con el que se rectifica
MARGEN_MM = 8.0                    # franja de la hoja que se ignora (sombras y bordes)
AREA_MIN_MM2, AREA_MAX_MM2 = 40.0, 700.0
# Contraste con 11 promedios publicados de granos secos fermentados (Dong Nai, Vietnam: 9 variedades; Venezuela; México):
#  - con el espesor medido, masa / volumen del elipsoide = 0,99 ± 0,12 g/cm³  → DENSIDAD_EF = 1,0
#  - espesor / ancho = 0,59 ± 0,06 (0,54 a 0,71)                              → RAZON_ESPESOR = 0,59
#  - con ambos supuestos el error por variedad fue de ~13 % (de −30 % a +25 %): el espesor es lo que más incertidumbre aporta.
RAZON_ESPESOR = 0.59               # espesor / ancho (promedio de la literatura)
DENSIDAD_EF = 1.0                  # g/cm³ efectivos del elipsoide (promedio de la literatura)
CORTE_PEQUENO_G, CORTE_GRANDE_G = 1.0, 1.3   # por defecto; ajustables según la norma o el comprador
MAX_GRANOS = 400
CLASES = ("pequeno", "mediano", "grande")
ETIQUETAS = {"pequeno": "Pequeño", "mediano": "Mediano", "grande": "Grande"}
COLORES = {"pequeno": (255, 159, 10), "mediano": (52, 199, 89), "grande": (10, 132, 255)}

AVISO = ("Medidas tomadas de una foto sobre hoja A4. El espesor y la densidad son supuestos: sin balanza, el peso es una "
         "estimación; con una pesada de referencia queda calibrado a esa muestra.")


def _gris(rgb: np.ndarray) -> np.ndarray:
    return rgb @ np.array([0.299, 0.587, 0.114])


def _hoja_esquinas(rgb: np.ndarray) -> np.ndarray:
    """Cuatro esquinas (x, y) de la hoja, en el sistema de la imagen recibida (alto × ancho × 3, 0..1)."""
    alto, ancho = rgb.shape[:2]
    f = min(1.0, LADO_DETECCION / max(alto, ancho))
    pq = np.asarray(Image.fromarray((rgb * 255).astype(np.uint8)).resize((max(8, int(ancho * f)), max(8, int(alto * f))), Image.BILINEAR)) / 255.0
    v, mn = pq.max(axis=2), pq.min(axis=2)
    s = (v - mn) / (v + 1e-6)
    m = (v >= max(0.40, 0.78 * np.percentile(v, 92))) & (s <= 0.28)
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
    tol, pts = 0.004 * diag, cont
    while tol < 0.25 * diag:
        pts = approximate_polygon(cont, tol)
        if len(pts) <= 5:
            break
        tol *= 1.35
    pts = pts[:-1] if len(pts) == 5 else pts
    if len(pts) != 4:
        raise ErrorEntrada(422, "hoja_no_rectangular", "No se pudieron distinguir las cuatro esquinas de la hoja. Muéstrela completa y sin cubrir.")
    xy = pts[:, ::-1] / f                       # (fila, col) → (x, y) a la escala recibida
    c = xy.mean(axis=0)
    xy = xy[np.argsort(np.arctan2(xy[:, 1] - c[1], xy[:, 0] - c[0]))]
    return xy


def _rectificar(rgb: np.ndarray, esq: np.ndarray) -> np.ndarray:
    lados = [np.linalg.norm(esq[(i + 1) % 4] - esq[i]) for i in range(4)]
    a, b = (lados[0] + lados[2]) / 2, (lados[1] + lados[3]) / 2
    razon = max(a, b) / max(1e-6, min(a, b))
    if not 1.2 <= razon <= 1.65:
        raise ErrorEntrada(422, "hoja_no_a4", "La hoja no tiene proporción de A4. Use una hoja A4 entera y tome la foto desde arriba.")
    ancho_mm, alto_mm = (HOJA_MM[1], HOJA_MM[0]) if a >= b else HOJA_MM
    w, h = int(round(ancho_mm * ESC)), int(round(alto_mm * ESC))
    destino = np.array([[0, 0], [w, 0], [w, h], [0, h]], float)
    t = ProjectiveTransform()
    t.estimate(destino, esq)
    return np.clip(warp(rgb, t, output_shape=(h, w), order=1, mode="edge"), 0, 1)


def _separar(mascara: np.ndarray) -> np.ndarray:
    """Etiqueta granos; los que se tocan se parten con cuencas sobre la distancia al fondo."""
    lab = label(mascara)
    sal = np.zeros_like(lab)
    k = 0
    for r in regionprops(lab):
        sub = lab[r.slice] == r.label
        if r.solidity < 0.88 and r.area > 2 * AREA_MIN_MM2 * ESC ** 2:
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
          corte_pequeno: float = CORTE_PEQUENO_G, corte_grande: float = CORTE_GRANDE_G) -> dict:
    if not 0 < corte_pequeno < corte_grande:
        raise ErrorEntrada(422, "cortes_invalidos", "El corte de «pequeño» debe ser menor que el de «grande».")
    if peso_muestra_g is not None and not 0 < peso_muestra_g < 5000:
        raise ErrorEntrada(422, "peso_invalido", "El peso de la muestra debe estar entre 0 y 5000 g.")
    im = ImageOps.exif_transpose(imagen).convert("RGB")
    f = min(1.0, LADO_MAX / max(im.size))
    if f < 1:
        im = im.resize((int(im.width * f), int(im.height * f)), Image.LANCZOS)
    rgb = np.asarray(im, dtype=np.float64) / 255.0

    rect = _rectificar(rgb, _hoja_esquinas(rgb))
    gris = _gris(rect)
    m = int(MARGEN_MM * ESC)
    interior = np.zeros(gris.shape, bool)
    interior[m:-m, m:-m] = True
    papel = float(np.median(gris[interior]))
    umbral = min(threshold_otsu(gris[interior]), 0.8 * papel)
    masc = (gris < umbral) & interior
    masc = ndi.binary_fill_holes(ndi.binary_opening(masc, iterations=2))
    lab = _separar(masc)

    granos, ignorados = [], {"muy_pequeno": 0, "muy_grande": 0, "en_borde": 0}
    for r in regionprops(lab):
        area = r.area / ESC ** 2
        y0, x0, y1, x1 = r.bbox
        if y0 <= m + 1 or x0 <= m + 1 or y1 >= gris.shape[0] - m - 1 or x1 >= gris.shape[1] - m - 1:
            ignorados["en_borde"] += 1
        elif area < AREA_MIN_MM2:
            ignorados["muy_pequeno"] += 1
        elif area > AREA_MAX_MM2:
            ignorados["muy_grande"] += 1
        else:
            largo, ancho = r.major_axis_length / ESC, r.minor_axis_length / ESC
            granos.append({"_etiqueta": r.label, "_centro": (r.centroid[1], r.centroid[0]), "largo_mm": largo, "ancho_mm": ancho,
                           "area_mm2": area, "_volumen_mm3": math.pi / 6 * largo * ancho * (RAZON_ESPESOR * ancho)})
    if not granos:
        raise ErrorEntrada(422, "sin_granos", "No se detectó ningún grano entero sobre la hoja. Sepárelos entre sí y manténgalos dentro de la hoja.")
    if len(granos) > MAX_GRANOS:
        raise ErrorEntrada(422, "demasiados_granos", f"Hay más de {MAX_GRANOS} granos en la foto.")

    return _cerrar(granos, rect, lab, peso_muestra_g, corte_pequeno, corte_grande, ignorados, ESC, 26,
                   {"origen": "hoja_a4", "perspectiva_corregida": True})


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
    ic = 1.96 * sd / math.sqrt(n) if n > 1 else float("nan")
    n_5 = math.ceil((1.96 * cv / 0.05) ** 2) if cv else n
    cuentas = {c: sum(1 for g in granos if g["clase"] == c) for c in CLASES}
    return {
        "modo": "medido",
        "granos": [{"id": g["id"], "largo_mm": round(g["largo_mm"], 1), "ancho_mm": round(g["ancho_mm"], 1),
                    "area_mm2": round(g["area_mm2"], 0), "peso_g": round(g["peso_g"], 2), "clase": g["clase"]} for g in granos],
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
        "peso": {"calibrado": calibrado, "densidad_efectiva_g_cm3": round(densidad, 3), "razon_espesor_supuesta": RAZON_ESPESOR},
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
    granos, ign = [], {"agrupados": 0, "fragmentos": 0, "en_borde": 0}
    for r in props:
        y0, x0, y1, x1 = r.bbox
        if y0 <= 2 or x0 <= 2 or y1 >= alto - 2 or x1 >= ancho - 2:
            ign["en_borde"] += 1
        elif r.area < 0.35 * ref:
            ign["fragmentos"] += 1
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
                    "tamano_rel": round(g["indice"], 2), "clase": g["clase"]} for g in granos],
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
