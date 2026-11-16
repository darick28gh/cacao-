"""Paso 3: verificación independiente del manifiesto (no reutiliza la lógica del paso 2)."""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C  # noqa: E402

m = pd.read_csv(C.DATOS / "manifiesto_publico.csv", encoding="utf-8-sig")
inc = m[m["elegibilidad"] == "incluida"]
fallos = []


def comprobar(cond, msg):
    print(("OK    " if cond else "FALLA ") + msg)
    if not cond:
        fallos.append(msg)


comprobar(len(m) == 1400 and m["id_imagen"].is_unique, "1400 filas con id_imagen único")
comprobar(set(m["etiqueta_fuente"]) >= set(C.CARPETAS_ELEGIBLES), "las 8 carpetas elegibles están presentes")
comprobar((inc["division"].isin(C.PROPORCIONES)).all(), "toda imagen incluida tiene división")
comprobar((m.loc[m["elegibilidad"] != "incluida", "division"] == "no_aplica").all(), "las excluidas no tienen división")
comprobar(not inc["etiqueta_final"].eq("").any(), "toda incluida tiene etiqueta final")
comprobar(inc["id_imagen"].str.contains("|".join(["Brown", "Purple", "Slaty", "PB_", "PP_"]), case=False).sum() == 0,
          "los identificadores no revelan la etiqueta")

# sin fuga: ninguna familia ni hash en más de una división
fam_div = inc.groupby("id_familia")["division"].nunique()
comprobar((fam_div == 1).all(), "ninguna familia está en más de una división")
sha_div = inc.groupby("sha256")["division"].nunique()
comprobar((sha_div == 1).all(), "ningún SHA-256 está en más de una división")
comprobar(inc.groupby("id_familia")["etiqueta_final"].nunique().max() == 1, "cada familia tiene una sola clase")

# duplicados con etiqueta distinta no deben quedar incluidos
conf = m.groupby("sha256")["etiqueta_destino"].apply(lambda s: s.fillna("").nunique())
comprobar(not set(inc["sha256"]) & set(conf[conf > 1].index), "ningún hash con etiquetas en conflicto quedó incluido")

# proporciones aproximadas por clase
for clase in C.CLASES:
    s = inc[inc["etiqueta_final"] == clase]
    r = s["division"].value_counts(normalize=True)
    ok = abs(r.get("entrenamiento", 0) - 0.70) < 0.02 and abs(r.get("validacion", 0) - 0.15) < 0.02 and abs(r.get("prueba_publica", 0) - 0.15) < 0.02
    comprobar(ok, f"{clase}: {len(s)} imágenes, proporciones " + ", ".join(f"{k}={v:.3f}" for k, v in r.items()))

# existencia de archivos
raiz = C.DATASET_RAIZ.parent.parent
faltan = [r for r in inc["ruta_relativa"] if not (raiz / r).exists()]
comprobar(not faltan, "todos los archivos incluidos existen en disco")

print("\nRESULTADO:", "sin fallos" if not fallos else f"{len(fallos)} fallo(s)")
sys.exit(1 if fallos else 0)
