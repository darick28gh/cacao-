"""Calidad externa del grano ENTERO (bueno / malo) con CocoaBeansQCV (Mendeley, CC BY 4.0, doi 10.17632/sr279sf4hs.1).

Pasos: (1) segmenta cada foto (segmentar.py); (2) extrae C (color, 108) y CT (color + textura GLCM, 156) con el mismo código del
backend; (3) agrupa casi-duplicados con un hash de imagen para que no crucen entre entrenamiento y prueba; (4) elige C o CT y los
hiperparámetros de la SVM con validación cruzada por grupos solo en entrenamiento; (5) calibra la salida a probabilidad con las
predicciones fuera de muestra; (6) mide en una prueba por grupos que no se tocó y (7) en las 30 fotos apartadas para el usuario.
Las 30 fotos apartadas (reservado_calidad_externa/) NO participan en nada de esto salvo la medición final.
Uso:  backend\.venv\Scripts\python.exe entrenamiento_calidad_externa\entrenar.py
"""
import json
import os
import sys
import time
from pathlib import Path

import joblib
import numpy as np
from PIL import Image
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, f1_score
from sklearn.model_selection import GridSearchCV, GroupKFold, StratifiedGroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

AQUI = Path(__file__).resolve().parent
PROYECTO = AQUI.parent
sys.path.insert(0, str(PROYECTO / "backend"))
sys.path.insert(0, str(AQUI))
from app.caracteristicas import caracteristicas_c, caracteristicas_ct  # noqa: E402
from segmentar import GranoNoEncontrado, segmentar  # noqa: E402

RAIZ_DATOS = Path(r"D:\Descargas D\kike mbappe\datasets_cacao\CocoaBeansQCV_Mendeley\datos\CocoaBeansQCV\1. Raw Extracted Cocoa Beans Image")
CARPETAS = {"malo": RAIZ_DATOS / "1.0-Poor Quality Beans_Raw", "bueno": RAIZ_DATOS / "1.1-Good Quality Beans_Raw"}
RESERVA = PROYECTO / "reservado_calidad_externa"
SEMILLA = 2026
CACHE = AQUI / "cache_caracteristicas.npz"


def hash_grano(rgb):
    """dHash 8×8 del recorte del grano en gris, mínimo entre las 8 simetrías (giros y reflejos)."""
    g = np.asarray(Image.fromarray(rgb).convert("L").resize((9, 9), Image.BILINEAR), dtype=np.float32)
    mejor = None
    for k in range(4):
        for esp in (False, True):
            x = np.rot90(g, k)
            x = x[:, ::-1] if esp else x
            h = (x[:, 1:] > x[:, :-1]).flatten()
            if mejor is None or h.tobytes() < mejor.tobytes():
                mejor = h
    return mejor


def extraer(lista):
    X, hashes, usadas, fallos = [], [], [], []
    for clase, ruta in lista:
        try:
            rgb, m = segmentar(Image.open(ruta))
        except GranoNoEncontrado as e:
            fallos.append((ruta.name, str(e)))
            continue
        X.append(np.concatenate([caracteristicas_c(rgb, m), caracteristicas_ct(rgb, m)[108:]]))   # C (108) + GLCM (48)
        hashes.append(hash_grano(rgb))
        usadas.append((clase, ruta.name))
    return np.array(X), np.array(hashes), usadas, fallos


def grupos_por_hash(H, umbral=8):
    n = len(H)
    padre = list(range(n))

    def raiz(i):
        while padre[i] != i:
            padre[i] = padre[padre[i]]
            i = padre[i]
        return i

    for i in range(n):
        d = (H[i] != H[i + 1:]).sum(axis=1)
        for j in np.where(d <= umbral)[0]:
            padre[raiz(i)] = raiz(i + 1 + j)
    return np.array([raiz(i) for i in range(n)])


def ic_bootstrap(y, p, f, n=2000, seed=0):
    rng = np.random.default_rng(seed)
    v = [f(y[i], p[i]) for i in (rng.integers(0, len(y), len(y)) for _ in range(n))]
    return float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))


def main():
    t0 = time.time()
    sellada = json.load(open(RESERVA / "etiquetas_selladas.json", encoding="utf-8"))
    excluidas = {v["origen"] for v in sellada.values()}
    lista = [(c, f) for c, d in CARPETAS.items() for f in sorted(d.iterdir()) if f.suffix.lower() == ".jpg" and f.name not in excluidas]
    lista = [(c, f) for c, f in lista]
    print(f"{len(lista)} fotos de desarrollo (excluidas las {len(excluidas)} apartadas)")
    X, H, usadas, fallos = extraer([(c, CARPETAS[c] / f.name) for c, f in lista])
    y = np.array([1 if c == "bueno" else 0 for c, _ in usadas])
    print(f"segmentadas {len(y)} (fallos: {len(fallos)}); buenos {y.sum()}, malos {(1 - y).sum()}; {time.time() - t0:.0f} s")
    g = grupos_por_hash(H)
    tam = np.bincount(np.unique(g, return_inverse=True)[1])
    print(f"grupos de casi-duplicados: {len(tam)} (el mayor tiene {tam.max()} fotos; grupos con más de 1: {(tam > 1).sum()})")

    # prueba por grupos (~15 %) que no se toca hasta el final
    sgkf = StratifiedGroupKFold(n_splits=7, shuffle=True, random_state=SEMILLA)
    ent, prueba = next(sgkf.split(X, y, g))
    print(f"entrenamiento {len(ent)} · prueba {len(prueba)} (grupos separados)")

    columnas = {"C": slice(0, 108), "CT": slice(0, 156)}
    resultados, mejor = {}, None
    cv = GroupKFold(n_splits=5)
    for nombre, cols in columnas.items():
        pipe = make_pipeline(StandardScaler(), SVC(kernel="rbf", class_weight="balanced"))
        grid = GridSearchCV(pipe, {"svc__C": [1, 3, 10, 30, 100], "svc__gamma": ["scale", 0.003, 0.01]}, scoring="f1_macro", cv=cv, n_jobs=-1)
        grid.fit(X[ent][:, cols], y[ent], groups=g[ent])
        resultados[nombre] = (grid.best_score_, grid.best_params_)
        print(f"{nombre}: F1 macro de validación {grid.best_score_:.3f} con {grid.best_params_}")
        if mejor is None or grid.best_score_ > mejor[1]:
            mejor = (nombre, grid.best_score_, grid.best_params_)
    nombre, val, params = mejor
    cols = columnas[nombre]
    print(f"Elegido: {nombre}")

    def nuevo():
        return make_pipeline(StandardScaler(), SVC(kernel="rbf", class_weight="balanced", C=params["svc__C"], gamma=params["svc__gamma"]))

    # calibración con valores de decisión fuera de muestra (por grupos)
    oof = np.zeros(len(ent))
    for a, b in cv.split(X[ent], y[ent], g[ent]):
        oof[b] = nuevo().fit(X[ent][a][:, cols], y[ent][a]).decision_function(X[ent][b][:, cols])
    cal = LogisticRegression().fit(oof.reshape(-1, 1), y[ent])
    modelo = nuevo().fit(X[ent][:, cols], y[ent])

    def prob(M):
        return cal.predict_proba(modelo.decision_function(M[:, cols]).reshape(-1, 1))[:, 1]

    # (6) prueba por grupos
    p = prob(X[prueba])
    pred = (p >= 0.5).astype(int)
    f1 = f1_score(y[prueba], pred, average="macro")
    lo, hi = ic_bootstrap(y[prueba], pred, lambda a, b: f1_score(a, b, average="macro"))
    acc = float((pred == y[prueba]).mean())
    cm = confusion_matrix(y[prueba], pred, labels=[0, 1])
    print(f"PRUEBA por grupos ({len(prueba)}): macro-F1 {f1:.3f} [{lo:.3f}; {hi:.3f}], exactitud {acc:.3f}; matriz [malo, bueno]:\n{cm}")

    # (7) las 30 fotos apartadas
    nombres30 = sorted(sellada)
    X30, _, usadas30, _ = extraer([(sellada[k]["clase"], CARPETAS[sellada[k]["clase"]] / sellada[k]["origen"]) for k in nombres30])
    y30 = np.array([1 if sellada[k]["clase"] == "bueno" else 0 for k in nombres30])
    pred30 = (prob(X30) >= 0.5).astype(int)
    f130 = f1_score(y30, pred30, average="macro")
    print(f"30 FOTOS APARTADAS: acertó {(pred30 == y30).sum()} de {len(y30)}; macro-F1 {f130:.3f}; matriz [malo, bueno]:\n{confusion_matrix(y30, pred30, labels=[0, 1])}")

    # modelo final: reentrenar con TODO el desarrollo (entrenamiento + prueba) con los mismos hiperparámetros
    final = nuevo().fit(X[:, cols], y)
    oof_all = np.zeros(len(y))
    for a, b in cv.split(X, y, g):
        oof_all[b] = nuevo().fit(X[a][:, cols], y[a]).decision_function(X[b][:, cols])
    cal_final = LogisticRegression().fit(oof_all.reshape(-1, 1), y)
    meta = {
        "version": "calidad-externa-v1.0", "dataset": "CocoaBeansQCV (Mendeley Data, doi 10.17632/sr279sf4hs.1, CC BY 4.0)",
        "representacion": nombre, "hiperparametros": {"C": params["svc__C"], "gamma": str(params["svc__gamma"])},
        "clases": ["malo", "bueno"], "fotos_desarrollo": int(len(y)), "grupos": int(len(tam)), "semilla": SEMILLA,
        "validacion_cruzada_f1_macro": {k: round(v[0], 3) for k, v in resultados.items()},
        "prueba_por_grupos": {"fotos": int(len(prueba)), "macro_f1": round(f1, 3), "ic95": [round(lo, 3), round(hi, 3)], "exactitud": round(acc, 3),
                              "matriz_malo_bueno": cm.tolist()},
        "fotos_apartadas": {"fotos": int(len(y30)), "aciertos": int((pred30 == y30).sum()), "macro_f1": round(f130, 3)},
        "azar_macro_f1": 0.5,
        "fecha": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }
    paquete = {"modelo": final, "calibrador": cal_final, "columnas": [cols.start, cols.stop], "meta": meta}
    joblib.dump(paquete, AQUI / "calidad_externa_v1.joblib")
    json.dump(meta, open(AQUI / "calidad_externa_v1.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("guardado calidad_externa_v1.joblib/.json;", f"{time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
