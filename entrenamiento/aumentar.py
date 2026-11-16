"""Genera aumentos geométricos SOLO de las imágenes de entrenamiento y extrae sus representaciones.

Uso: python aumentar.py --semilla 17 [--ejemplos]
Salida: cache/aumentado_seed<semilla>.npz  (cada fila conserva el id de la imagen original y los parámetros usados).
"""
import argparse
import time

import numpy as np
import pandas as pd
from PIL import Image

import caracteristicas as F
import config as C


def transformar(im: Image.Image, angulo: float, reflejo_h: bool, reflejo_v: bool) -> Image.Image:
    im = im.convert("RGB").rotate(angulo, resample=Image.BILINEAR, expand=True, fillcolor=(0, 0, 0))
    if reflejo_h:
        im = im.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    if reflejo_v:
        im = im.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    return im


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--semilla", type=int, required=True)
    ap.add_argument("--ejemplos", action="store_true", help="guarda una rejilla de ejemplos en reportes/")
    a = ap.parse_args()

    man = pd.read_csv(C.MANIFIESTO, encoding="utf-8-sig")
    tr = man[(man["elegibilidad"] == "incluida") & (man["division"] == "entrenamiento")].sort_values("id_imagen").reset_index(drop=True)
    assert set(tr["division"]) == {"entrenamiento"}
    rng = np.random.default_rng(a.semilla)
    C.CACHE.mkdir(exist_ok=True)

    origen, params, c, ct, lote, dp1280, dp960, ejemplos = [], [], [], [], [], [], [], []
    t0 = time.time()

    def volcar():
        if lote:
            x, y = F.caracteristicas_dp(lote)
            dp1280.extend(x)
            dp960.extend(y)
            lote.clear()

    for k, fila in tr.iterrows():
        im = Image.open(C.RAIZ_IMAGENES / fila["ruta_relativa"])
        for j in range(C.AUMENTOS_POR_IMAGEN):
            ang = float(rng.uniform(-C.ANGULO_MAX_GRADOS, C.ANGULO_MAX_GRADOS))
            rh, rv = bool(rng.random() < C.PROB_REFLEJO), bool(rng.random() < C.PROB_REFLEJO)
            rgb, m = F.preparar_grano(transformar(im, ang, rh, rv))
            origen.append(fila["id_imagen"])
            params.append((ang, rh, rv))
            c.append(F.caracteristicas_c(rgb, m))
            ct.append(np.concatenate([c[-1], F.caracteristicas_glcm(rgb, m)]))
            lote.append(rgb)
            if a.ejemplos and k < 4 and j < 3:
                ejemplos.append(rgb)
            if len(lote) == 32:
                volcar()
        if (k + 1) % 100 == 0:
            print(f"semilla {a.semilla}: {k + 1}/{len(tr)}  {time.time() - t0:.0f} s", flush=True)
    volcar()

    sel = tr.set_index("id_imagen").loc[origen]
    np.savez_compressed(
        C.CACHE / f"aumentado_seed{a.semilla}.npz",
        id_origen=np.array(origen), angulo=np.array([p[0] for p in params]), reflejo_h=np.array([p[1] for p in params]),
        reflejo_v=np.array([p[2] for p in params]), C=np.array(c), CT=np.array(ct), DP=np.array(dp1280), DP960=np.array(dp960),
        clase=sel["etiqueta_final"].to_numpy(), familia=sel["id_familia"].to_numpy(),
    )
    print(f"semilla {a.semilla}: {len(origen)} aumentos de {len(tr)} imágenes en {time.time() - t0:.0f} s")
    if a.ejemplos:
        C.REPORTES.mkdir(exist_ok=True)
        W = 150
        lienzo = Image.new("RGB", (W * 3, W * 4))
        for i, rgb in enumerate(ejemplos):
            t = Image.fromarray(rgb)
            t.thumbnail((W, W))
            lienzo.paste(t, ((i % 3) * W, (i // 3) * W))
        lienzo.save(C.REPORTES / f"ejemplos_aumentos_seed{a.semilla}.png")


if __name__ == "__main__":
    main()
