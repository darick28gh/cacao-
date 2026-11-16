"""Paso 2: familias de imágenes, exclusiones, partición 70/15/15 por familias y manifiesto público.

Entrada: data/inventario.csv y data/dhash.npz (paso 1).
Salida: data/manifiesto_publico.csv, data/registro_exclusiones.csv, data/config_congelada.json
        y docs/resumen_particion.md.
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C  # noqa: E402

POP = np.array([bin(i).count("1") for i in range(256)], dtype=np.uint8)
VARIANTE = "framed_and_centralized_-_version_3_-_method_b"
SUBCARPETA = "Enquadrado e Centralizado - Versão 3 - Método B"


def distancias_minimas(h):
    """Hamming mínimo entre la huella original de i y las 8 simetrías de j (matriz simétrica)."""
    hp = np.packbits(h, axis=2)  # (n, 8, 32)
    orig = hp[:, 0, :]
    n = len(h)
    d = np.full((n, n), 255, dtype=np.int16)
    for v in range(8):
        x = orig[:, None, :] ^ hp[None, :, v, :]
        d = np.minimum(d, POP[x].sum(axis=2).astype(np.int16))
    d = np.minimum(d, d.T)
    np.fill_diagonal(d, 999)
    return d


class UnionFind:
    def __init__(self, n):
        self.p = list(range(n))

    def find(self, a):
        while self.p[a] != a:
            self.p[a] = self.p[self.p[a]]
            a = self.p[a]
        return a

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[max(ra, rb)] = min(ra, rb)


def main():
    inv = pd.read_csv(C.DATOS / "inventario.csv", encoding="utf-8-sig")
    h = np.load(C.DATOS / "dhash.npz")["h"]
    n = len(inv)
    assert len(h) == n

    # --- etiquetas ---
    inv["elegible_carpeta"] = inv["carpeta"].isin(C.CARPETAS_ELEGIBLES)
    inv["clase"] = inv["carpeta"].map(lambda c: C.CARPETAS_ELEGIBLES.get(c, ("", ""))[0])
    inv["estructura"] = inv["carpeta"].map(lambda c: C.CARPETAS_ELEGIBLES.get(c, ("", ""))[1])
    # clave de etiqueta: la clase de destino si es elegible; si no, la carpeta de origen (fuera de alcance)
    inv["clave_etiqueta"] = np.where(inv["elegible_carpeta"], inv["clase"], inv["carpeta"])

    # --- distancias y distribución (solo imágenes legibles) ---
    d = distancias_minimas(h)
    ilegibles = ~inv["legible"].to_numpy()
    d[ilegibles, :] = 999
    d[:, ilegibles] = 999
    nn = d.min(axis=1)
    umbrales = [0, 8, 16, 24, 32, 48, 64, 80, 96]
    conteo = {u: int((np.triu(d <= u)).sum()) for u in umbrales}
    print("pares por umbral:", conteo)
    print("percentiles de la distancia al vecino más cercano (0/1/5/25/50):",
          [int(np.percentile(nn, q)) for q in (0, 1, 5, 25, 50)])

    # --- familias: componentes conexos con distancia <= umbral ---
    uf = UnionFind(n)
    for i, j in np.argwhere(np.triu(d <= C.UMBRAL_FAMILIA)):
        uf.union(int(i), int(j))
    inv["_raiz"] = [uf.find(i) for i in range(n)]
    orden_fam = {r: k + 1 for k, r in enumerate(sorted(inv["_raiz"].unique()))}
    inv["id_familia"] = inv["_raiz"].map(lambda r: f"FAM-{orden_fam[r]:04d}")

    # --- exclusiones (solo se evalúan para carpetas elegibles) ---
    inv["elegibilidad"] = np.where(inv["elegible_carpeta"], "incluida", "excluida")
    inv["exclusion"] = np.where(inv["elegible_carpeta"], "", "fuera_de_alcance: categoría no incluida en la tesis (Tabla 2)")
    inv["observacion"] = ""

    # a) archivo ilegible
    m = inv["elegible_carpeta"] & ~inv["legible"]
    inv.loc[m, ["elegibilidad", "exclusion"]] = ["excluida", "archivo_ilegible"]

    # b) familia con etiquetas en conflicto (incluye duplicados exactos con otra etiqueta)
    claves = inv.groupby("id_familia")["clave_etiqueta"].nunique()
    fam_conflicto = set(claves[claves > 1].index)
    m = inv["elegible_carpeta"] & inv["id_familia"].isin(fam_conflicto) & (inv["elegibilidad"] == "incluida")
    exacto = inv.duplicated("sha256", keep=False)
    inv.loc[m & exacto, ["elegibilidad", "exclusion"]] = ["excluida", "duplicado_exacto_con_etiqueta_en_conflicto"]
    inv.loc[m & ~exacto, ["elegibilidad", "exclusion"]] = ["excluida", "casi_duplicado_con_etiqueta_en_conflicto"]

    # c) copias exactas redundantes con la misma etiqueta: se conserva la primera
    inc = inv[(inv["elegibilidad"] == "incluida")]
    dup = inc.duplicated(["sha256", "clave_etiqueta"], keep="first")
    inv.loc[inc.index[dup], ["elegibilidad", "exclusion"]] = ["excluida", "copia_exacta_redundante"]

    # observaciones: familias con varias imágenes incluidas
    inc = inv[inv["elegibilidad"] == "incluida"]
    tam = inc.groupby("id_familia").size()
    for fam in tam[tam > 1].index:
        m = (inv["id_familia"] == fam) & (inv["elegibilidad"] == "incluida")
        inv.loc[m, "observacion"] = f"familia de {int(tam[fam])} imágenes: permanecen juntas en una partición"
    estr = inc.groupby("id_familia")["estructura"].nunique()
    for fam in estr[estr > 1].index:
        inv.loc[(inv["id_familia"] == fam) & (inv["elegibilidad"] == "incluida"), "observacion"] += "; estructura distinta entre miembros"

    # --- partición por familias, estratificada por clase ---
    rng = np.random.default_rng(C.SEMILLA_PARTICION)
    inv["division"] = np.where(inv["elegibilidad"] == "incluida", "", "no_aplica")
    nombres = list(C.PROPORCIONES)
    for clase in C.CLASES:
        sub = inv[(inv["elegibilidad"] == "incluida") & (inv["clase"] == clase)]
        fams = sub.groupby("id_familia").size()
        total = int(fams.sum())
        meta = {
            "entrenamiento": int(round(C.PROPORCIONES["entrenamiento"] * total)),
            "validacion": int(round(C.PROPORCIONES["validacion"] * total)),
        }
        meta["prueba_publica"] = total - meta["entrenamiento"] - meta["validacion"]
        actual = {k: 0 for k in nombres}
        ids = np.array(sorted(fams.index))
        rng.shuffle(ids)
        ids = sorted(ids, key=lambda f: -fams[f])  # estable: las familias grandes se ubican primero
        for f in ids:
            falta = {k: (meta[k] - actual[k]) / meta[k] for k in nombres}
            destino = max(nombres, key=lambda k: (falta[k], -nombres.index(k)))
            inv.loc[sub.index[sub["id_familia"] == f], "division"] = destino
            actual[destino] += int(fams[f])

    # --- identificadores y manifiesto ---
    inv["id_imagen"] = [
        "PUB-" + hashlib.sha1(f"{a}/{b}".encode("utf-8")).hexdigest()[:10] for a, b in zip(inv["carpeta"], inv["archivo"])
    ]
    assert inv["id_imagen"].is_unique
    inv["origen"] = "publico"
    inv["ruta_relativa"] = [f"{VARIANTE}/{SUBCARPETA}/{a}/{b}" for a, b in zip(inv["carpeta"], inv["archivo"])]
    inv["etiqueta_final"] = np.where(inv["elegibilidad"] == "incluida", inv["clase"], "")
    inv["id_lote"] = "no_disponible"
    inv["ubicacion"] = "Ilhéus (Bahía, Brasil), según Santos et al. (2019)"
    inv["captura"] = "Sony DSC-H55; caja con 3 LED; fondo verde (Santos, 2019)"
    inv["evaluadores"] = "especialistas del CIC; etiqueta heredada del repositorio"
    cols = [
        ("id_imagen", "id_imagen"), ("origen", "origen"), ("ruta_relativa", "ruta_relativa"),
        ("carpeta", "etiqueta_fuente"), ("clase", "etiqueta_destino"), ("estructura", "estructura"),
        ("id_lote", "id_lote"), ("ubicacion", "ubicacion"), ("captura", "captura"), ("evaluadores", "evaluadores"),
        ("etiqueta_final", "etiqueta_final"), ("ancho", "ancho"), ("alto", "alto"), ("sha256", "sha256"),
        ("id_familia", "id_familia"), ("elegibilidad", "elegibilidad"), ("exclusion", "exclusion"),
        ("division", "division"), ("observacion", "observacion"),
    ]
    man = inv[[a for a, _ in cols]].rename(columns=dict(cols))
    man = man.sort_values(["etiqueta_fuente", "ruta_relativa"]).reset_index(drop=True)
    man.to_csv(C.DATOS / "manifiesto_publico.csv", index=False, encoding="utf-8-sig")

    excl = inv[(inv["elegible_carpeta"]) & (inv["elegibilidad"] == "excluida")]
    # incluye el miembro fuera de alcance de cada conflicto, para trazabilidad
    conf = inv[inv["id_familia"].isin(set(excl["id_familia"])) & (inv["id_familia"].map(inv.groupby("id_familia").size()) > 1)]
    reg = conf[["id_familia", "carpeta", "archivo", "sha256", "elegibilidad", "exclusion"]].sort_values(["id_familia", "carpeta"])
    reg.to_csv(C.DATOS / "registro_exclusiones.csv", index=False, encoding="utf-8-sig")

    # --- huella del contenido y configuración congelada ---
    contenido = hashlib.sha256("\n".join(sorted(f"{a}/{b}:{c}" for a, b, c in zip(inv["carpeta"], inv["archivo"], inv["sha256"]))).encode()).hexdigest()
    inc = inv[inv["elegibilidad"] == "incluida"]
    cfg = {
        "variante": VARIANTE, "semilla_particion": C.SEMILLA_PARTICION, "proporciones": C.PROPORCIONES,
        "umbral_familia_bits_de_256": C.UMBRAL_FAMILIA, "imagenes_totales": int(n),
        "imagenes_incluidas": int(len(inc)), "hash_contenido_sha256": contenido,
        "familias_con_varias_imagenes": int((inc.groupby("id_familia").size() > 1).sum()),
    }
    json.dump(cfg, open(C.DATOS / "config_congelada.json", "w", encoding="utf-8"), indent=2, ensure_ascii=False)

    # --- resumen en Markdown ---
    L = ["# Resumen de la partición pública", "",
         f"Variante: `{VARIANTE}`. Semilla de partición: {C.SEMILLA_PARTICION}. Umbral de familia: {C.UMBRAL_FAMILIA} de 256 bits.",
         f"Hash de contenido (SHA-256 de las rutas y hashes de las {n} imágenes): `{contenido}`.", ""]
    L += ["## Flujo de inclusiones y exclusiones", "", "| Etapa | Imágenes |", "|---|---:|",
          f"| Imágenes del repositorio (14 carpetas) | {n} |",
          f"| Fuera de alcance (6 carpetas) | {int((~inv['elegible_carpeta']).sum())} |",
          f"| Elegibles por carpeta (8 carpetas) | {int(inv['elegible_carpeta'].sum())} |"]
    for mot, cnt in excl["exclusion"].value_counts().items():
        L.append(f"| Excluidas: {mot} | {int(cnt)} |")
    L += [f"| **Incluidas** | **{len(inc)}** |", ""]
    L += ["## Distribución por clase y partición (Tabla 3 con datos reales)", "",
          "| Clase | Total | Entrenamiento | Validación | Prueba pública |", "|---|---:|---:|---:|---:|"]
    tb = pd.crosstab(inc["clase"], inc["division"]).reindex(C.CLASES)
    for clase, r in tb.iterrows():
        L.append(f"| {clase} | {int(r.sum())} | {int(r['entrenamiento'])} | {int(r['validacion'])} | {int(r['prueba_publica'])} |")
    L.append(f"| **Total** | **{len(inc)}** | **{int(tb['entrenamiento'].sum())}** | **{int(tb['validacion'].sum())}** | **{int(tb['prueba_publica'].sum())}** |")
    L += ["", "## Estructura por partición", "", "| Estructura | Entrenamiento | Validación | Prueba pública |", "|---|---:|---:|---:|"]
    te = pd.crosstab(inc["estructura"], inc["division"])
    for est, r in te.iterrows():
        L.append(f"| {est} | {int(r['entrenamiento'])} | {int(r['validacion'])} | {int(r['prueba_publica'])} |")
    L += ["", "## Imágenes excluidas y sus familias", "", "| Familia | Carpeta | Archivo | Estado | Motivo |", "|---|---|---|---|---|"]
    for _, r in reg.iterrows():
        L.append(f"| {r['id_familia']} | {r['carpeta']} | {r['archivo']} | {r['elegibilidad']} | {r['exclusion']} |")
    L += ["", "## Familias con varias imágenes incluidas", "", "| Familia | Imágenes | Clase | División |", "|---|---:|---|---|"]
    for fam in tam[tam > 1].index if len(tam) else []:
        s = inc[inc["id_familia"] == fam]
        L.append(f"| {fam} | {len(s)} | {', '.join(sorted(set(s['clase'])))} | {', '.join(sorted(set(s['division'])))} |")
    L += ["", "## Sensibilidad al umbral de familia", "", "| Umbral (bits) | Pares con distancia ≤ umbral |", "|---:|---:|"]
    for u in umbrales:
        L.append(f"| {u} | {conteo[u]} |")
    L += ["", f"Distancia al vecino más cercano, percentiles 0/1/5/25/50: {[int(np.percentile(nn, q)) for q in (0, 1, 5, 25, 50)]}.",
          "La detección compara cada imagen con las 8 simetrías (giros de 90° y reflejos) de las demás. No detecta recortes muy distintos ni granos hermanos.",
          "Los metadatos públicos no incluyen lote ni identidad del grano; la independencia entre imágenes no puede confirmarse más allá de esta auditoría.", ""]
    (C.DOCS).mkdir(parents=True, exist_ok=True)
    (C.DOCS / "resumen_particion.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L[:40]))


if __name__ == "__main__":
    main()
