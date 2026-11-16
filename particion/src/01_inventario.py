"""Paso 1: inventario del repositorio público (SHA-256, dimensiones y huellas perceptuales).

Salida: data/inventario.csv y data/dhash.npz (huellas de las 8 simetrías de cada imagen).
No modifica el repositorio.
"""
import hashlib
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C  # noqa: E402

TRANSFORMACIONES = [
    None,
    Image.Transpose.FLIP_LEFT_RIGHT,
    Image.Transpose.FLIP_TOP_BOTTOM,
    Image.Transpose.ROTATE_180,
    Image.Transpose.ROTATE_90,
    Image.Transpose.ROTATE_270,
    Image.Transpose.TRANSPOSE,
    Image.Transpose.TRANSVERSE,
]


def sha256(ruta):
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def dhash(gris):
    g = np.asarray(gris.resize((17, 16), Image.LANCZOS), dtype=np.int16)
    return (g[:, 1:] > g[:, :-1]).flatten()  # 256 bits


def main():
    C.DATOS.mkdir(parents=True, exist_ok=True)
    filas, huellas = [], []
    carpetas = sorted(d for d in C.DATASET_RAIZ.iterdir() if d.is_dir())
    for car in carpetas:
        for ruta in sorted(car.glob("*.[jJ][pP][gG]")):
            fila = {"carpeta": car.name, "archivo": ruta.name, "bytes": ruta.stat().st_size, "sha256": sha256(ruta)}
            try:
                with Image.open(ruta) as im:
                    fila["ancho"], fila["alto"] = im.size
                    fila["modo"] = im.mode
                    im.draft("L", (256, 256))
                    g = im.convert("L")
                    g.thumbnail((256, 256))
                huellas.append(np.stack([dhash(g if t is None else g.transpose(t)) for t in TRANSFORMACIONES]))
                fila["legible"] = True
            except Exception as e:  # imagen corrupta: se registra, no se oculta
                fila["legible"] = False
                fila["error"] = str(e)
                huellas.append(np.zeros((8, 256), dtype=bool))
            filas.append(fila)
        print(car.name, "ok", flush=True)
    pd.DataFrame(filas).to_csv(C.DATOS / "inventario.csv", index=False, encoding="utf-8-sig")
    np.savez_compressed(C.DATOS / "dhash.npz", h=np.array(huellas))
    print("imágenes:", len(filas))


if __name__ == "__main__":
    main()
