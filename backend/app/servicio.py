"""Servicio de clasificación: carga el modelo congelado y aplica el mismo preprocesamiento del entrenamiento."""
from __future__ import annotations

import io
import os
import time
from pathlib import Path

import joblib
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

from . import caracteristicas as F  # mismo código que el entrenamiento
from . import config as CE  # mismas constantes con las que se congeló el modelo
from . import conteo

RAIZ = Path(__file__).resolve().parents[1]
MODELO_ARCHIVO = Path(os.environ.get("CACAO_MODELO", RAIZ / "modelos" / "ct-svm-v1.0-semilla17.joblib"))
MAX_BYTES = int(os.environ.get("CACAO_MAX_MB", "10")) * 1024 * 1024
MAX_PIXELES = 40_000_000
MAX_GRANOS = int(os.environ.get("CACAO_MAX_GRANOS", "150"))
FORMATOS = {"JPEG", "PNG"}

ETIQUETAS = {"marron": "Marrón", "parcialmente_purpura": "Parcialmente púrpura", "purpura": "Púrpura", "pizarroso": "Pizarroso"}
AVISO = ("La categoría describe la apariencia interna del grano en la imagen. No mide fermentación bioquímica, calidad sensorial "
         "ni sirve para aceptar o rechazar lotes. Los puntajes son valores de decisión de la SVM, no probabilidades.")
AVISO_FONDO = (" El fondo de la foto se quitó automáticamente. El modelo se entrenó con imágenes de tinte verdoso: con fotos de color natural el "
               "resultado puede ser poco fiable.")
GUARDA_COLOR = os.environ.get("CACAO_GUARDA_COLOR", "1") != "0"
MSG_COLOR = ("El color de este grano es natural y el modelo se entrenó con imágenes de tinte verdoso, así que no puede dar una categoría confiable "
             "(a* medio {a:+.1f}; rango de entrenamiento {lo:.0f} a {hi:.0f}). Fotografíe el corte con la caja de fondo verde (Anexo 3) o pida la lectura de un experto.")
AVISO_CONTEO = (AVISO + " El modelo se entrenó con un grano por imagen: su desempeño con varios granos por imagen aún no se ha medido.")


def a_medio(rgb: np.ndarray, m: np.ndarray) -> float:
    """Canal a* medio (CIELAB) del grano: negativo = verdoso (como el entrenamiento), positivo = rojizo/púrpura (color natural)."""
    from skimage.color import rgb2lab
    return float(rgb2lab(rgb[m][None].astype(np.float64) / 255.0)[0, :, 1].mean())


def _exigir_dominio(valores: list[float]) -> None:
    if GUARDA_COLOR and valores and float(np.median(valores)) > CE.A_MAX_DOMINIO:
        raise ErrorEntrada(422, "color_fuera_de_dominio", MSG_COLOR.format(a=float(np.median(valores)), lo=-16.4, hi=-10.3))


class ErrorEntrada(Exception):
    def __init__(self, estado: int, codigo: str, mensaje: str):
        self.estado, self.codigo, self.mensaje = estado, codigo, mensaje


def _extractor(rep: str):
    if rep == "C":
        return lambda rgb, m: F.caracteristicas_c(rgb, m)
    if rep == "CT":
        return lambda rgb, m: F.caracteristicas_ct(rgb, m)
    if rep == "DP":
        return lambda rgb, m: F.caracteristicas_dp([rgb])[0][0]
    raise ValueError(f"representación desconocida: {rep}")


def _tiene_fondo_negro(imagen: Image.Image) -> bool:
    """Las imágenes de desarrollo vienen sin fondo (negro). Una foto cruda con fondo no es válida para este modelo."""
    g = np.asarray(imagen.convert("RGB").resize((120, 120), Image.BILINEAR)).max(axis=2)
    k = 8
    esquinas = [g[:k, :k], g[:k, -k:], g[-k:, :k], g[-k:, -k:]]
    return sum(bool((e <= CE.UMBRAL_FONDO + 6).mean() >= 0.9) for e in esquinas) >= 3


class Servicio:
    def __init__(self):
        paquete = joblib.load(MODELO_ARCHIVO)
        self.modelo = paquete["modelo"]
        self.meta = paquete["meta"]
        self.clases = list(self.modelo.classes_)
        self._extraer = _extractor(self.meta["representacion"])

    def abrir(self, datos: bytes) -> Image.Image:
        if len(datos) == 0:
            raise ErrorEntrada(400, "archivo_vacio", "El archivo está vacío.")
        if len(datos) > MAX_BYTES:
            raise ErrorEntrada(413, "archivo_grande", f"El archivo supera {MAX_BYTES // (1024 * 1024)} MB.")
        try:
            im = Image.open(io.BytesIO(datos))
            if im.format not in FORMATOS:
                raise ErrorEntrada(415, "formato_no_admitido", "Solo se admiten imágenes JPEG o PNG.")
            if im.size[0] * im.size[1] > MAX_PIXELES:
                raise ErrorEntrada(413, "imagen_grande", "La imagen supera los 40 megapíxeles.")
            im.load()
        except ErrorEntrada:
            raise
        except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
            raise ErrorEntrada(400, "imagen_ilegible", "No se pudo leer la imagen.")
        return im

    def predecir(self, datos: bytes) -> dict:
        im = self.abrir(datos)
        t0 = time.perf_counter()
        im, fondo_removido = self._fondo_negro(im)
        try:
            rgb, m = F.preparar_grano(im)
        except F.GranoNoEncontrado as e:
            raise ErrorEntrada(422, "grano_no_encontrado", str(e))
        _exigir_dominio([a_medio(rgb, m)])
        x = self._extraer(rgb, m)[None, :]
        puntajes = self.modelo.decision_function(x)[0]
        ms = (time.perf_counter() - t0) * 1000
        orden = np.argsort(puntajes)[::-1]
        mejor = self.clases[int(orden[0])]
        por_clase = {c: float(p) for c, p in zip(self.clases, puntajes)}
        return {
            "categoria": mejor,
            "categoria_etiqueta": ETIQUETAS.get(mejor, mejor),
            "puntajes": [{"categoria": c, "etiqueta": ETIQUETAS.get(c, c), "puntaje": round(por_clase[c], 4)} for c in CE.CLASES],
            "margen_con_segunda": round(float(puntajes[orden[0]] - puntajes[orden[1]]), 4),
            "modelo": {"version": self.meta["version"], "representacion": self.meta["representacion"], "estado": self.meta["estado"]},
            "tiempo_inferencia_ms": round(ms, 1),
            "fondo_removido": fondo_removido,
            "aviso": AVISO + (AVISO_FONDO if fondo_removido else ""),
        }

    def _fondo_negro(self, im: Image.Image) -> tuple[Image.Image, bool]:
        """Si la foto no viene sobre fondo negro, se quita el fondo (app/fondo.py) y se deja en negro."""
        if _tiene_fondo_negro(im):
            return im, False
        from .fondo import quitar_fondo      # import tardío: fondo.py usa ErrorEntrada de este módulo
        return quitar_fondo(im), True

    def contar(self, datos: bytes) -> dict:
        """Clasifica cada grano de una imagen sobre fondo negro y cuenta cuántos hay de cada categoría."""
        im = ImageOps.exif_transpose(self.abrir(datos))  # las cajas deben coincidir con lo que muestra el navegador
        t0 = time.perf_counter()
        im, fondo_removido = self._fondo_negro(im)
        rgb = np.asarray(im.convert("RGB"))
        granos, fragmentos = conteo.segmentar(rgb)
        if not granos:
            raise ErrorEntrada(422, "grano_no_encontrado", "La imagen no contiene granos distintos del fondo.")
        if len(granos) > MAX_GRANOS:
            raise ErrorEntrada(422, "demasiados_granos", f"La imagen tiene más de {MAX_GRANOS} granos.")

        vectores, evaluados, no_evaluados, a_granos = [], [], 0, []
        for g in granos:
            x, y, ancho, alto = g.caja
            solo_grano = np.where(g.mascara[..., None], rgb[y:y + alto, x:x + ancho], 0).astype(np.uint8)
            try:
                r, m = F.preparar_grano(Image.fromarray(solo_grano))
            except F.GranoNoEncontrado:
                no_evaluados += 1
                continue
            vectores.append(self._extraer(r, m))
            evaluados.append(g)
            a_granos.append(a_medio(r, m))
        if not vectores:
            raise ErrorEntrada(422, "grano_no_encontrado", "Ninguna región de la imagen se pudo evaluar como grano.")

        _exigir_dominio(a_granos)
        puntajes = self.modelo.decision_function(np.stack(vectores))
        ms = (time.perf_counter() - t0) * 1000
        detectados, cuenta = [], {c: 0 for c in CE.CLASES}
        for i, (g, fila) in enumerate(zip(evaluados, puntajes), start=1):
            orden = np.argsort(fila)[::-1]
            mejor = self.clases[int(orden[0])]
            por_clase = {c: float(p) for c, p in zip(self.clases, fila)}
            cuenta[mejor] += 1
            detectados.append({
                "id": i,
                "categoria": mejor,
                "categoria_etiqueta": ETIQUETAS.get(mejor, mejor),
                "puntajes": [{"categoria": c, "etiqueta": ETIQUETAS.get(c, c), "puntaje": round(por_clase[c], 4)} for c in CE.CLASES],
                "margen_con_segunda": round(float(fila[orden[0]] - fila[orden[1]]), 4),
                "caja": dict(zip(("x", "y", "ancho", "alto"), g.caja)),
            })
        return {
            "total": len(detectados),
            "conteo": [{"categoria": c, "etiqueta": ETIQUETAS.get(c, c), "cantidad": cuenta[c],
                        "porcentaje": round(100 * cuenta[c] / len(detectados), 1)} for c in CE.CLASES],
            "granos": detectados,
            "fragmentos_ignorados": fragmentos,
            "no_evaluados": no_evaluados,
            "imagen": {"ancho": im.size[0], "alto": im.size[1]},
            "modelo": {"version": self.meta["version"], "representacion": self.meta["representacion"], "estado": self.meta["estado"]},
            "tiempo_inferencia_ms": round(ms, 1),
            "fondo_removido": fondo_removido,
            "aviso": AVISO_CONTEO + (AVISO_FONDO if fondo_removido else ""),
        }
