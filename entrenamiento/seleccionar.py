"""Selección formal del candidato (tesis 3.3.4 y 3.4.2). La prueba pública NO se abre aquí.

Regla fijada antes de ejecutar:
  1. Para cada representación y cada configuración de la rejilla, se entrena con entrenamiento + aumentos de cada
     semilla (17, 29, 43), con el escalador ajustado solo con ese conjunto, y se mide macro-F1 en validación.
  2. La media de las tres ejecuciones resume cada configuración; la mejor configuración por media representa a la
     representación (C queda como referencia).
  3. El candidato es CT o DP, según la mayor media. Con empate hasta la tercera cifra decimal, el de menor tiempo
     de CPU por imagen en validación.
Como sensibilidad se reporta también el mejor resultado de cada ejecución por separado.
"""
import itertools
import json
import time
import warnings
import datetime as dt

import numpy as np
import pandas as pd
from PIL import Image
from sklearn.metrics import accuracy_score, f1_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

import caracteristicas as F
import config as C

warnings.filterwarnings("ignore")
REPS = ["C", "CT", "DP"]


def rejilla():
    for c in C.VALORES_C:
        yield {"kernel": "linear", "C": c, "gamma": "-"}
    for c, g in itertools.product(C.VALORES_C, C.VALORES_GAMMA):
        yield {"kernel": "rbf", "C": c, "gamma": g}


def modelo(p):
    kw = {"kernel": p["kernel"], "C": float(p["C"])}
    if p["kernel"] == "rbf":
        kw["gamma"] = p["gamma"] if p["gamma"] == "scale" else float(p["gamma"])
    return make_pipeline(StandardScaler(), SVC(**kw))


def tiempo_cpu_ms(rep, ids_val, man, modelo_ajustado, n=20):
    """Mediana de preprocesamiento + extracción + predicción por imagen (desempate)."""
    ext = {"C": lambda r, m: F.caracteristicas_c(r, m), "CT": lambda r, m: F.caracteristicas_ct(r, m),
           "DP": lambda r, m: F.caracteristicas_dp([r])[0][0]}[rep]
    filas = man[man["id_imagen"].isin(ids_val)].head(n)
    t = []
    for _, f in filas.iterrows():
        im = Image.open(C.RAIZ_IMAGENES / f["ruta_relativa"])
        t0 = time.perf_counter()
        rgb, m = F.preparar_grano(im)
        modelo_ajustado.predict(ext(rgb, m)[None, :])
        t.append((time.perf_counter() - t0) * 1000)
    return float(np.median(t))


def main():
    C.REPORTES.mkdir(exist_ok=True)
    d = np.load(C.CACHE / "caracteristicas.npz", allow_pickle=True)
    div, ids, y_all = d["division"], d["ids"], d["clase"]
    tr, va = div == "entrenamiento", div == "validacion"
    ids_tr = set(ids[tr])
    aug = {s: np.load(C.CACHE / f"aumentado_seed{s}.npz", allow_pickle=True) for s in C.SEMILLAS}
    for s, a in aug.items():
        assert set(a["id_origen"]) <= ids_tr, "hay aumentos de imágenes que no son de entrenamiento"
        assert len(a["id_origen"]) == C.AUMENTOS_POR_IMAGEN * int(tr.sum())
    print(f"entrenamiento={tr.sum()} (+{len(aug[17]['id_origen'])} aumentos por semilla)  validación={va.sum()}  prueba pública no utilizada")

    filas = []
    for rep in REPS:
        for s in C.SEMILLAS:
            X = np.vstack([d[rep][tr], aug[s][rep]])
            y = np.concatenate([y_all[tr], aug[s]["clase"]])
            for p in rejilla():
                pred = modelo(p).fit(X, y).predict(d[rep][va])
                filas.append({"representacion": rep, "semilla": s, **p,
                              "macro_f1_val": f1_score(y_all[va], pred, average="macro", labels=C.CLASES),
                              "exactitud_val": accuracy_score(y_all[va], pred)})
        print(rep, "listo", flush=True)
    df = pd.DataFrame(filas)
    df.to_csv(C.REPORTES / "seleccion_formal_detalle.csv", index=False, encoding="utf-8-sig")

    clave = ["representacion", "kernel", "C", "gamma"]
    agg = df.groupby(clave, sort=False).agg(media=("macro_f1_val", "mean"), desv=("macro_f1_val", "std"),
                                            minimo=("macro_f1_val", "min"), maximo=("macro_f1_val", "max")).reset_index()
    mejores = {r: agg[agg.representacion == r].sort_values("media", ascending=False).iloc[0] for r in REPS}
    por_semilla = {r: [float(df[(df.representacion == r) & (df.kernel == m.kernel) & (df.C == m.C) & (df.gamma.astype(str) == str(m.gamma)) & (df.semilla == s)]["macro_f1_val"].iloc[0])
                       for s in C.SEMILLAS] for r, m in mejores.items()}
    mejor_por_corrida = {r: [float(df[(df.representacion == r) & (df.semilla == s)]["macro_f1_val"].max()) for s in C.SEMILLAS] for r in REPS}

    # --- decisión entre CT y DP ---
    ct, dp = float(mejores["CT"]["media"]), float(mejores["DP"]["media"])
    criterio = "mayor media de macro-F1 de validación (3 semillas)"
    if round(ct, 3) == round(dp, 3):
        man = pd.read_csv(C.MANIFIESTO, encoding="utf-8-sig")
        t = {}
        for r in ("CT", "DP"):
            m = mejores[r]
            p = {"kernel": m.kernel, "C": m.C, "gamma": m.gamma}
            X = np.vstack([d[r][tr], aug[17][r]])
            ajustado = modelo(p).fit(X, np.concatenate([y_all[tr], aug[17]["clase"]]))
            t[r] = tiempo_cpu_ms(r, set(ids[va]), man, ajustado)
        candidato = min(t, key=t.get)
        criterio = f"empate a tres decimales; menor tiempo de CPU: {t}"
    else:
        candidato = "CT" if ct > dp else "DP"
    m = mejores[candidato]

    # --- referencia sin aumentos (exploración previa) ---
    ref = pd.read_csv(C.REPORTES / "exploracion_validacion.csv", encoding="utf-8-sig")
    sin_aug = {r: float(ref[ref.representacion == r]["macro_f1_val"].max()) for r in REPS}

    res = {
        "fecha": dt.datetime.now().isoformat(timespec="seconds"), "criterio": criterio, "candidato": candidato,
        "hiperparametros": {"kernel": m.kernel, "C": float(m.C), "gamma": str(m.gamma)},
        "media_macro_f1_val": float(m.media), "por_semilla": dict(zip(map(str, C.SEMILLAS), por_semilla[candidato])),
        "medias_por_representacion": {r: float(mejores[r].media) for r in REPS},
        "aumentos": {"por_imagen": C.AUMENTOS_POR_IMAGEN, "angulo_max": C.ANGULO_MAX_GRADOS, "prob_reflejo": C.PROB_REFLEJO},
        "prueba_publica_abierta": False,
    }
    (C.REPORTES / "candidato.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")

    L = ["# Selección formal del candidato", "",
         f"Entrenamiento con aumentos por semilla ({C.AUMENTOS_POR_IMAGEN} copias por imagen; giros ≤ {C.ANGULO_MAX_GRADOS}°, reflejos con p = {C.PROB_REFLEJO}). "
         "Validación sin aumentos. La prueba pública no se abrió.", "",
         "| Representación | Configuración | Media macro-F1 val | Desv. | S17 | S29 | S43 | Mejor de cada corrida (media) | Sin aumentos |",
         "|---|---|---:|---:|---:|---:|---:|---:|---:|"]
    for r in REPS:
        mm = mejores[r]
        cfg = f"{mm.kernel}, C={mm.C}" + (f", gamma={mm.gamma}" if mm.kernel == "rbf" else "")
        s17, s29, s43 = por_semilla[r]
        L.append(f"| {r}{' (referencia)' if r == 'C' else ''} | {cfg} | **{mm.media:.3f}** | {mm.desv:.3f} | {s17:.3f} | {s29:.3f} | {s43:.3f} | "
                 f"{np.mean(mejor_por_corrida[r]):.3f} | {sin_aug[r]:.3f} |")
    dif = np.array(por_semilla["CT"]) - np.array(por_semilla["DP"])
    L += ["", f"**Candidato: {candidato}** — criterio: {criterio}.",
          f"Diferencia CT − DP por semilla: {', '.join(f'{x:+.3f}' for x in dif)}.",
          f"Diferencia CT − C (media): {float(mejores['CT'].media - mejores['C'].media):+.3f}.", "",
          "Notas: la desviación entre semillas refleja solo la variación de los aumentos, no la de granos ni lotes. "
          "Con 120 imágenes de validación, diferencias menores de unos 0,05 no son concluyentes."]
    (C.REPORTES / "seleccion_formal.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
