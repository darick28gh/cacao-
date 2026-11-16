"""Tiempo de inferencia en CPU de C, CT y DP (tesis 3.4.3): una imagen por lote, modelo cargado,
20 ejecuciones de calentamiento y 5 pasadas sobre las imágenes. Incluye preprocesamiento y predicción;
excluye la lectura del disco (las imágenes se decodifican antes de medir). No usa etiquetas."""
import json
import platform
import time

import joblib
import numpy as np
import pandas as pd
from PIL import Image

import caracteristicas as F
import config as C

VERSIONES = {"C": "c-svm-v1.0-semilla17", "CT": "ct-svm-v1.0-semilla17", "DP": "dp-svm-v1.0-semilla17"}
CALENTAMIENTO, PASADAS = 20, 5
EXTRACTORES = {"C": lambda r, m: F.caracteristicas_c(r, m), "CT": lambda r, m: F.caracteristicas_ct(r, m),
               "DP": lambda r, m: F.caracteristicas_dp([r])[0][0]}


def main():
    man = pd.read_csv(C.MANIFIESTO, encoding="utf-8-sig")
    te = man[(man["elegibilidad"] == "incluida") & (man["division"] == "prueba_publica")]
    imagenes = []
    for ruta in te["ruta_relativa"]:
        im = Image.open(C.RAIZ_IMAGENES / ruta)
        im.load()
        imagenes.append(im)
    out = {"equipo": f"{platform.processor()} ({platform.machine()})", "calentamiento": CALENTAMIENTO, "pasadas": PASADAS,
           "imagenes": len(imagenes), "modelos": {}}
    for rep, v in VERSIONES.items():
        modelo = joblib.load(C.MODELOS / f"{v}.joblib")["modelo"]
        ext = EXTRACTORES[rep]

        def una(im):
            rgb, m = F.preparar_grano(im)
            modelo.predict(ext(rgb, m)[None, :])

        for k in range(CALENTAMIENTO):
            una(imagenes[k % len(imagenes)])
        t = []
        for _ in range(PASADAS):
            for im in imagenes:
                t0 = time.perf_counter()
                una(im)
                t.append((time.perf_counter() - t0) * 1000)
        out["modelos"][rep] = {"mediana_ms": float(np.median(t)), "p95_ms": float(np.percentile(t, 95)), "n": len(t)}
        print(rep, out["modelos"][rep], flush=True)
    (C.REPORTES / "tiempos_inferencia.json").write_text(json.dumps(out, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
