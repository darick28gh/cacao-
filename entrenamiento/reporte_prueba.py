"""Reporte de la prueba pública a partir de las predicciones guardadas (se puede repetir sin reabrir la prueba)."""
import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_recall_fscore_support

import config as C

REPS = ["C", "CT", "DP"]
NOMBRES = {"C": "C (color)", "CT": "CT (color + textura)", "DP": "DP (MobileNetV3)"}
LEGIBLE = {"marron": "Marrón", "parcialmente_purpura": "Parc. púrpura", "purpura": "Púrpura", "pizarroso": "Pizarroso"}


def main():
    p = pd.read_csv(C.REPORTES / "predicciones_prueba_publica.csv", encoding="utf-8-sig")
    y = p["clase_real"].to_numpy()
    n = len(y)
    soporte = {c: int((y == c).sum()) for c in C.CLASES}

    # bootstrap por imagen, con los mismos remuestreos para los tres modelos (permite diferencias pareadas)
    rng = np.random.default_rng(2026)
    idx = rng.integers(0, n, size=(2000, n))
    macro = {r: np.array([f1_score(y[i], p[f"pred_{r}"].to_numpy()[i], average="macro", labels=C.CLASES, zero_division=0) for i in idx]) for r in REPS}

    res, L = {}, []
    for r in REPS:
        pred = p[f"pred_{r}"].to_numpy()
        pr, rc, f1, _ = precision_recall_fscore_support(y, pred, labels=C.CLASES, zero_division=0)
        res[r] = {"macro_f1": f1_score(y, pred, average="macro", labels=C.CLASES), "exactitud": accuracy_score(y, pred),
                  "ic": np.percentile(macro[r], [2.5, 97.5]), "prec": pr, "rec": rc, "f1": f1,
                  "cm": confusion_matrix(y, pred, labels=C.CLASES)}

    L += ["# Prueba pública (desempeño interno)", "",
          f"Imágenes: {n} ({', '.join(f'{LEGIBLE[c]} {soporte[c]}' for c in C.CLASES)}). Modelos congelados con semilla 17, entrenados con "
          "entrenamiento + aumentos; la prueba se abrió una sola vez. Intervalos: percentiles 2,5 y 97,5 de 2.000 remuestreos de imágenes.", "",
          "## Resumen", "", "| Resultado | " + " | ".join(NOMBRES[r] for r in REPS) + " |", "|---|" + "---:|" * len(REPS),
          "| Macro-F1 | " + " | ".join(f"{res[r]['macro_f1']:.3f}" for r in REPS) + " |",
          "| IC 95 % | " + " | ".join(f"[{res[r]['ic'][0]:.3f}; {res[r]['ic'][1]:.3f}]" for r in REPS) + " |",
          "| Exactitud | " + " | ".join(f"{res[r]['exactitud']:.3f}" for r in REPS) + " |"]
    try:
        t = json.loads((C.REPORTES / "tiempos_inferencia.json").read_text(encoding="utf-8"))
        L.append("| Tiempo mediano / P95 (ms) | " + " | ".join(f"{t['modelos'][r]['mediana_ms']:.0f} / {t['modelos'][r]['p95_ms']:.0f}" for r in REPS) + " |")
        nota_t = f"Tiempos: {t['equipo']}; CPU, una imagen por lote, {t['calentamiento']} ejecuciones de calentamiento y {t['pasadas']} pasadas; incluye preprocesamiento y predicción, excluye lectura de disco."
    except FileNotFoundError:
        nota_t = "Tiempos de inferencia: pendientes (tiempos.py)."

    L += ["", "## Por categoría", "", "| Categoría | Soporte | " + " | ".join(f"Prec. {r} | Sens. {r} | F1 {r}" for r in REPS) + " |",
          "|---|---:|" + "---:|---:|---:|" * len(REPS)]
    for k, c in enumerate(C.CLASES):
        L.append(f"| {LEGIBLE[c]} | {soporte[c]} | " + " | ".join(f"{res[r]['prec'][k]:.2f} | {res[r]['rec'][k]:.2f} | {res[r]['f1'][k]:.2f}" for r in REPS) + " |")

    L += ["", "## Diferencias pareadas (descriptivas, mismos remuestreos)", "", "| Diferencia de macro-F1 | Estimación | IC 95 % |", "|---|---:|---|"]
    for a, b in [("CT", "C"), ("CT", "DP"), ("C", "DP")]:
        dif = macro[a] - macro[b]
        L.append(f"| {a} − {b} | {res[a]['macro_f1'] - res[b]['macro_f1']:+.3f} | [{np.percentile(dif, 2.5):+.3f}; {np.percentile(dif, 97.5):+.3f}] |")

    L += ["", "## Matrices de confusión", "", "Filas = categoría real; columnas = predicha. Orden: " + ", ".join(LEGIBLE[c] for c in C.CLASES) + ".", ""]
    fig, ejes = plt.subplots(1, 3, figsize=(15, 4.8))
    for ax, r in zip(ejes, REPS):
        cm = res[r]["cm"]
        prop = cm / cm.sum(axis=1, keepdims=True)
        ax.imshow(prop, cmap="Blues", vmin=0, vmax=1)
        for i in range(4):
            for j in range(4):
                ax.text(j, i, f"{cm[i, j]}\n{prop[i, j]:.0%}", ha="center", va="center", fontsize=10,
                        color="white" if prop[i, j] > 0.55 else "black")
        ax.set_xticks(range(4), [LEGIBLE[c] for c in C.CLASES], rotation=25, ha="right")
        ax.set_yticks(range(4), [LEGIBLE[c] for c in C.CLASES])
        ax.set_title(f"{NOMBRES[r]}\nmacro-F1 = {res[r]['macro_f1']:.3f}")
        ax.set_xlabel("Predicha")
        ax.set_ylabel("Real")
        L += [f"**{NOMBRES[r]}**", "", "```", str(cm), "```", ""]
    fig.tight_layout()
    fig.savefig(C.REPORTES / "matrices_confusion_prueba_publica.png", dpi=130)

    err = p[(p["pred_C"] != p["clase_real"]) | (p["pred_CT"] != p["clase_real"]) | (p["pred_DP"] != p["clase_real"])]
    err[["id_imagen", "clase_real", "estructura", "pred_C", "pred_CT", "pred_DP"]].to_csv(
        C.REPORTES / "errores_prueba_publica.csv", index=False, encoding="utf-8-sig")
    estr = p.assign(ok=p["pred_CT"] == p["clase_real"]).groupby("estructura")["ok"].agg(["mean", "size"])
    L += ["![Matrices de confusión](matrices_confusion_prueba_publica.png)", "", "## Lectura", "",
          f"- Imágenes mal clasificadas por al menos un modelo: {len(err)} de {n} (`errores_prueba_publica.csv`).",
          "- Exactitud de CT por estructura: " + "; ".join(f"{k} {v['mean']:.2f} (n = {int(v['size'])})" for k, v in estr.iterrows()) + ".",
          "- Es un resultado interno del repositorio (Bahia). No equivale al desempeño en San Martín ni se combina con él.",
          "- Con 29 a 30 imágenes por categoría, cada intervalo es amplio; las diferencias pequeñas entre modelos no son concluyentes.",
          f"- {nota_t}"]
    (C.REPORTES / "prueba_publica.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
