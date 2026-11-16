"""Extrae y guarda en caché las representaciones C, CT y DP de las imágenes públicas incluidas.

Uso: python extraer.py
No abre ninguna imagen local ni etiqueta de San Martín. Lee la partición del manifiesto.
"""
import time

import numpy as np
import pandas as pd
from PIL import Image

import caracteristicas as F
import config as C


def main():
    C.CACHE.mkdir(exist_ok=True)
    man = pd.read_csv(C.MANIFIESTO, encoding="utf-8-sig")
    man = man[man["elegibilidad"] == "incluida"].reset_index(drop=True)
    ids, c, ct, dp1280, dp960, fallas = [], [], [], [], [], []
    lote, lote_ids = [], []
    t0 = time.time()

    def volcar():
        if not lote:
            return
        a, b = F.caracteristicas_dp(lote)
        dp1280.extend(a)
        dp960.extend(b)
        lote.clear()

    for k, fila in man.iterrows():
        try:
            rgb, m = F.preparar_grano(Image.open(C.RAIZ_IMAGENES / fila["ruta_relativa"]))
        except F.GranoNoEncontrado as e:
            fallas.append((fila["id_imagen"], str(e)))
            continue
        ids.append(fila["id_imagen"])
        c.append(F.caracteristicas_c(rgb, m))
        ct.append(np.concatenate([c[-1], F.caracteristicas_glcm(rgb, m)]))
        lote.append(rgb)
        if len(lote) == 32:
            volcar()
        if (k + 1) % 100 == 0:
            print(f"{k + 1}/{len(man)}  {time.time() - t0:.0f} s", flush=True)
    volcar()

    sel = man.set_index("id_imagen").loc[ids]
    np.savez_compressed(
        C.CACHE / "caracteristicas.npz",
        ids=np.array(ids), C=np.array(c), CT=np.array(ct), DP=np.array(dp1280), DP960=np.array(dp960),
        clase=sel["etiqueta_final"].to_numpy(), division=sel["division"].to_numpy(),
        familia=sel["id_familia"].to_numpy(), estructura=sel["estructura"].to_numpy(),
    )
    print("guardado:", len(ids), "imágenes; fallas de preprocesamiento:", len(fallas), fallas[:5])
    print("dimensiones: C", np.array(c).shape, "CT", np.array(ct).shape, "DP", np.array(dp1280).shape, "DP960", np.array(dp960).shape)
    print(f"tiempo total {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
