"""Exploración de la SVM sobre entrenamiento y validación públicas (la prueba pública NO se abre aquí).

Uso: python explorar.py
Para cada representación (C, CT, DP) recorre la rejilla de la tesis (lineal con C en {0,1; 1; 10} y RBF con
C x gamma en {0,001; 0,01; scale}), ajusta el escalador y la SVM solo con entrenamiento y mide macro-F1 en validación.
DP960 (vector tras el pooling) se reporta como análisis exploratorio y no compite por la selección.
Además calcula una validación cruzada agrupada por familia sobre entrenamiento, solo para dimensionar el ruido.
"""
import itertools
import warnings

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

import config as C

warnings.filterwarnings("ignore")
REPS = {"C": "C", "CT": "CT", "DP": "DP", "DP960 (exploratoria)": "DP960"}


def rejilla():
    for c in C.VALORES_C:
        yield {"kernel": "linear", "C": c, "gamma": "-"}
    for c, g in itertools.product(C.VALORES_C, C.VALORES_GAMMA):
        yield {"kernel": "rbf", "C": c, "gamma": g}


def modelo(p):
    kw = {"kernel": p["kernel"], "C": p["C"]}
    if p["kernel"] == "rbf":
        kw["gamma"] = p["gamma"]
    return make_pipeline(StandardScaler(), SVC(**kw))


def ic_bootstrap(y, pred, n=2000, semilla=2026):
    rng = np.random.default_rng(semilla)
    v = [f1_score(y[i], pred[i], average="macro", labels=C.CLASES) for i in (rng.integers(0, len(y), len(y)) for _ in range(n))]
    return np.percentile(v, [2.5, 97.5])


def main():
    C.REPORTES.mkdir(exist_ok=True)
    d = np.load(C.CACHE / "caracteristicas.npz", allow_pickle=True)
    div = d["division"]
    y = d["clase"]
    tr, va = div == "entrenamiento", div == "validacion"
    assert not (tr & va).any()
    print(f"entrenamiento={tr.sum()}  validación={va.sum()}  (prueba pública no utilizada: {(div == 'prueba_publica').sum()} imágenes)")

    filas, mejores = [], {}
    cv = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=2026)
    for nombre, clave in REPS.items():
        X = d[clave]
        for p in rejilla():
            m = modelo(p).fit(X[tr], y[tr])
            pred = m.predict(X[va])
            filas.append({"representacion": nombre, **p, "macro_f1_val": f1_score(y[va], pred, average="macro", labels=C.CLASES),
                          "exactitud_val": accuracy_score(y[va], pred)})
        sub = pd.DataFrame([f for f in filas if f["representacion"] == nombre]).sort_values(
            ["macro_f1_val", "exactitud_val"], ascending=False)
        mejor = sub.iloc[0].to_dict()
        p = {k: mejor[k] for k in ("kernel", "C", "gamma")}
        m = modelo(p).fit(X[tr], y[tr])
        pred = m.predict(X[va])
        lo, hi = ic_bootstrap(y[va], pred)
        # CV agrupada solo con entrenamiento (informativa)
        f1cv = []
        for a, b in cv.split(X[tr], y[tr], groups=d["familia"][tr]):
            mm = modelo(p).fit(X[tr][a], y[tr][a])
            f1cv.append(f1_score(y[tr][b], mm.predict(X[tr][b]), average="macro", labels=C.CLASES))
        mejores[nombre] = {**mejor, "ic95_val_inf": lo, "ic95_val_sup": hi, "cv_entrenamiento_media": float(np.mean(f1cv)),
                           "cv_entrenamiento_desv": float(np.std(f1cv)), "pred": pred}
        print(f"{nombre:22s} mejor: {p}  macro-F1 val={mejor['macro_f1_val']:.3f}  IC95%[{lo:.3f}; {hi:.3f}]  "
              f"CV-entrenamiento={np.mean(f1cv):.3f}±{np.std(f1cv):.3f}", flush=True)

    todo = pd.DataFrame(filas)
    todo.to_csv(C.REPORTES / "exploracion_validacion.csv", index=False, encoding="utf-8-sig")

    L = ["# Exploración en validación pública", "",
         f"Entrenamiento: {int(tr.sum())} imágenes; validación: {int(va.sum())}. La prueba pública no se abrió.", "",
         "| Representación | Kernel | C | gamma | Macro-F1 val | IC 95 % (bootstrap) | Exactitud val | CV entrenamiento (macro-F1) |",
         "|---|---|---:|---|---:|---|---:|---|"]
    for nombre, r in mejores.items():
        L.append(f"| {nombre} | {r['kernel']} | {r['C']} | {r['gamma']} | {r['macro_f1_val']:.3f} | [{r['ic95_val_inf']:.3f}; {r['ic95_val_sup']:.3f}] "
                 f"| {r['exactitud_val']:.3f} | {r['cv_entrenamiento_media']:.3f} ± {r['cv_entrenamiento_desv']:.3f} |")
    L += ["", "Matrices de confusión de validación (filas = real, columnas = predicho; orden: " + ", ".join(C.CLASES) + "):", ""]
    from sklearn.metrics import confusion_matrix
    for nombre, r in mejores.items():
        L += [f"**{nombre}**", "", "```", str(confusion_matrix(y[va], r["pred"], labels=C.CLASES)), "```", ""]
    (C.REPORTES / "exploracion_validacion.md").write_text("\n".join(L), encoding="utf-8")
    print("reportes guardados en", C.REPORTES)


if __name__ == "__main__":
    main()
