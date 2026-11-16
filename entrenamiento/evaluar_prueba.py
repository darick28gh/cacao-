"""Abre la prueba pública UNA SOLA VEZ con los modelos congelados (C, CT y DP; semilla 17).

Uso: python evaluar_prueba.py
- Crea reportes/PRUEBA_ABIERTA.lock antes de predecir; si el archivo existe, se niega a ejecutar.
- Solo guarda las predicciones crudas (reportes/predicciones_prueba_publica.csv). Las métricas y gráficos se calculan
  después con reporte_prueba.py, que puede repetirse sin volver a abrir la prueba.
"""
import datetime as dt
import hashlib
import json
import sys

import joblib
import numpy as np
import pandas as pd

import config as C

LOCK = C.REPORTES / "PRUEBA_ABIERTA.lock"
VERSIONES = {"C": "c-svm-v1.0-semilla17", "CT": "ct-svm-v1.0-semilla17", "DP": "dp-svm-v1.0-semilla17"}


def sha256(ruta):
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main():
    if LOCK.exists():
        sys.exit("La prueba pública ya fue abierta (ver " + str(LOCK) + "). No se repite; use reporte_prueba.py sobre las predicciones guardadas.")

    # 1) cargar y verificar los modelos congelados (sin tocar la prueba)
    modelos, hashes = {}, {}
    for rep, v in VERSIONES.items():
        meta = json.loads((C.MODELOS / f"{v}.json").read_text(encoding="utf-8"))
        assert sha256(C.MODELOS / f"{v}.joblib") == meta["modelo_sha256"], f"el archivo de {v} cambió tras congelarse"
        assert meta["prueba_publica_abierta"] is False and meta["semilla"] == 17
        modelos[rep] = joblib.load(C.MODELOS / f"{v}.joblib")["modelo"]
        hashes[v] = meta["modelo_sha256"]

    d = np.load(C.CACHE / "caracteristicas.npz", allow_pickle=True)
    te = d["division"] == "prueba_publica"
    assert int(te.sum()) == 119, f"se esperaban 119 imágenes de prueba y hay {int(te.sum())}"

    # 2) candado y apertura
    LOCK.write_text(json.dumps({"abierta": dt.datetime.now().isoformat(timespec="seconds"), "modelos_sha256": hashes,
                                "imagenes_prueba": int(te.sum())}, indent=2), encoding="utf-8")
    filas = pd.DataFrame({"id_imagen": d["ids"][te], "clase_real": d["clase"][te], "estructura": d["estructura"][te]})
    for rep, m in modelos.items():
        X = d[rep][te]
        filas[f"pred_{rep}"] = m.predict(X)
        puntajes = m.decision_function(X)
        for j, c in enumerate(m.classes_):
            filas[f"puntaje_{rep}_{c}"] = puntajes[:, j]
    filas.to_csv(C.REPORTES / "predicciones_prueba_publica.csv", index=False, encoding="utf-8-sig")
    print("prueba pública abierta una vez:", len(filas), "imágenes; predicciones guardadas")


if __name__ == "__main__":
    main()
