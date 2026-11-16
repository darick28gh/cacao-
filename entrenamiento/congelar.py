"""Congela un modelo: ajusta escalador + SVM solo con entrenamiento público y lo guarda con sus metadatos.

Uso: python congelar.py --rep CT --version ct-svm-v0.1-provisional
Toma los hiperparámetros ganadores de reportes/exploracion_validacion.csv (selección por macro-F1 de validación).
No abre la prueba pública ni imágenes locales.
"""
import argparse
import datetime as dt
import hashlib
import json
import platform

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.metrics import f1_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

import config as C


def sha256(ruta):
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rep", default="CT", choices=["C", "CT", "DP"])
    ap.add_argument("--version", default="ct-svm-v0.1-provisional")
    ap.add_argument("--semilla", type=int, default=17)
    ap.add_argument("--con-aumentos", action="store_true", help="usa el candidato de reportes/candidato.json y los aumentos de --semilla")
    a = ap.parse_args()

    d = np.load(C.CACHE / "caracteristicas.npz", allow_pickle=True)
    tr, va = d["division"] == "entrenamiento", d["division"] == "validacion"
    X, y = d[a.rep], d["clase"]
    Xtr, ytr = X[tr], y[tr]
    if a.con_aumentos:
        # selección formal (seleccionar.py): mejor configuración de la representación por media de macro-F1 de validación
        # sobre las tres semillas, y entrenamiento + aumentos de la semilla elegida
        det = pd.read_csv(C.REPORTES / "seleccion_formal_detalle.csv", encoding="utf-8-sig")
        det = det[det["representacion"] == a.rep].copy()
        det["gamma"] = det["gamma"].astype(str)
        mejor = det.groupby(["kernel", "C", "gamma"])["macro_f1_val"].mean().sort_values(ascending=False).index[0]
        kw = {"kernel": mejor[0], "C": float(mejor[1])}
        if kw["kernel"] == "rbf":
            kw["gamma"] = mejor[2] if mejor[2] == "scale" else float(mejor[2])
        aug = np.load(C.CACHE / f"aumentado_seed{a.semilla}.npz", allow_pickle=True)
        Xtr, ytr = np.vstack([Xtr, aug[a.rep]]), np.concatenate([ytr, aug["clase"]])
        entrenado = f"{int(tr.sum())} imágenes públicas de entrenamiento + {len(aug['clase'])} aumentos (semilla {a.semilla})"
        estado = "congelado según el protocolo (selección formal con semillas 17, 29 y 43); la prueba pública aún no se ha abierto"
    else:
        expl = pd.read_csv(C.REPORTES / "exploracion_validacion.csv", encoding="utf-8-sig")
        mejor = expl[expl["representacion"] == a.rep].sort_values(["macro_f1_val", "exactitud_val"], ascending=False).iloc[0]
        kw = {"kernel": mejor["kernel"], "C": float(mejor["C"])}
        if kw["kernel"] == "rbf":
            g = mejor["gamma"]
            kw["gamma"] = g if g == "scale" else float(g)
        entrenado = f"{int(tr.sum())} imágenes públicas de entrenamiento"
        estado = "provisional: sin aumentos de datos ni repetición con las tres semillas"
    modelo = make_pipeline(StandardScaler(), SVC(random_state=a.semilla, **kw)).fit(Xtr, ytr)
    f1_val = f1_score(y[va], modelo.predict(X[va]), average="macro", labels=C.CLASES)

    C.MODELOS.mkdir(exist_ok=True)
    archivo = C.MODELOS / f"{a.version}.joblib"
    meta = {
        "version": a.version, "representacion": a.rep, "clasificador": "StandardScaler + SVC", "hiperparametros": {k: str(v) for k, v in kw.items()},
        "semilla": a.semilla, "clases": list(modelo.classes_), "n_caracteristicas": int(X.shape[1]),
        "entrenado_con": entrenado,
        "macro_f1_validacion_publica": round(float(f1_val), 4),
        "prueba_publica_abierta": False,
        "estado": estado,
        "fecha_congelamiento": dt.datetime.now().isoformat(timespec="seconds"),
        "manifiesto_sha256": sha256(C.MANIFIESTO),
        "preprocesamiento": {k: getattr(C, k) for k in ("UMBRAL_FONDO", "LADO_RECORTE", "EROSION_PX", "BINS", "GLCM_NIVELES")},
        "bibliotecas": {"python": platform.python_version(), "scikit-learn": sklearn.__version__, "numpy": np.__version__},
        "aviso": "Los puntajes son valores de decisión de la SVM; no son probabilidades calibradas ni porcentajes de fermentación.",
    }
    joblib.dump({"modelo": modelo, "meta": meta}, archivo)
    meta["modelo_sha256"] = sha256(archivo)
    (C.MODELOS / f"{a.version}.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(meta, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
