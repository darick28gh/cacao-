"""Configuración del entrenamiento (Tesis: representaciones C, CT y DP con SVM común)."""
from pathlib import Path

AQUI = Path(__file__).resolve().parent
CACHE = AQUI / "cache"
REPORTES = AQUI / "reportes"
MODELOS = AQUI / "modelos"

# Fuente única de verdad de la partición: carpeta `particion/` de este repositorio (pasos 1 a 3 de su README).
MANIFIESTO = AQUI.parent / "particion" / "data" / "manifiesto_publico.csv"
RAIZ_IMAGENES = Path(
    r"D:\Descargas D\kike mbappe\Image Datasets of Cocoa Beans for Taxonomy Nuances Evaluation"
    r"\Image Datasets of Cocoa Beans for Taxonomy Nuances Evaluation"
)

CLASES = ["marron", "parcialmente_purpura", "purpura", "pizarroso"]
SEMILLAS = [17, 29, 43]

# --- Preprocesamiento (decisiones de implementación; la tesis no fija estos valores) ---
UMBRAL_FONDO = 12      # píxel con canal máximo <= 12 se considera fondo negro
LADO_RECORTE = 256     # el lado mayor del recorte del grano se lleva a 256 px (conserva relación de aspecto)
EROSION_PX = 2         # se erosiona la máscara para no mezclar el borde con el fondo negro
LADO_DP = 224          # entrada de MobileNetV3-Large

# --- Representación C (tesis 3.4.2) ---
BINS = 16
RANGOS = {  # rangos fijos de los histogramas
    "H": (0.0, 1.0), "S": (0.0, 1.0), "V": (0.0, 1.0),
    "L": (0.0, 100.0), "a": (-50.0, 50.0), "b": (-20.0, 80.0),
}

# --- Representación CT: GLCM sobre gris de 32 niveles (nivel 0 reservado al fondo) ---
GLCM_NIVELES = 32
GLCM_DISTANCIAS = [1, 2, 4]
GLCM_ANGULOS_GRADOS = [0, 45, 90, 135]

# --- Aumentos geométricos (tesis 3.4.2). Fijados el 2026-10-26, ANTES de la selección formal del candidato. ---
# Solo se aplican a imágenes de entrenamiento; nunca a validación, prueba pública ni imágenes locales.
# Se generan a partir del archivo original (giro con fondo negro y reflejos) y pasan por el mismo preprocesamiento.
# Las traslaciones no se implementan: el recorte al rectángulo mínimo del grano las neutraliza por construcción.
AUMENTOS_POR_IMAGEN = 3
ANGULO_MAX_GRADOS = 15
PROB_REFLEJO = 0.5      # reflejo horizontal y vertical, cada uno con esta probabilidad

# --- Rejilla de la SVM (tesis 3.4.2) ---
VALORES_C = [0.1, 1, 10]
VALORES_GAMMA = [0.001, 0.01, "scale"]
