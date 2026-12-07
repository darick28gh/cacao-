"""Constantes de preprocesamiento y extracción de características.

Son las mismas de `entrenamiento/config.py` con las que se congeló el modelo (ver el campo `preprocesamiento` del
`.json` de `modelos/`). No cambiarlas sin reentrenar: el modelo espera exactamente este preprocesamiento.
"""

CLASES = ["marron", "parcialmente_purpura", "purpura", "pizarroso"]

UMBRAL_FONDO = 12      # píxel con canal máximo <= 12 se considera fondo negro
LADO_RECORTE = 256     # el lado mayor del recorte del grano se lleva a 256 px (conserva relación de aspecto)
EROSION_PX = 2         # se erosiona la máscara para no mezclar el borde con el fondo negro
LADO_DP = 224          # entrada de MobileNetV3-Large (solo para modelos con representación DP)

# --- Representación C ---
BINS = 16
RANGOS = {  # rangos fijos de los histogramas
    "H": (0.0, 1.0), "S": (0.0, 1.0), "V": (0.0, 1.0),
    "L": (0.0, 100.0), "a": (-50.0, 50.0), "b": (-20.0, 80.0),
}

# --- Representación CT: GLCM sobre gris de 32 niveles (nivel 0 reservado al fondo) ---
GLCM_NIVELES = 32
GLCM_DISTANCIAS = [1, 2, 4]
GLCM_ANGULOS_GRADOS = [0, 45, 90, 135]

# --- Guarda de dominio de color (no forma parte del modelo congelado) ---
# Las 797 imágenes de desarrollo (Antunes, 2019) tienen el grano verdoso: el a* medio de cada grano va de -16,4 a -10,3
# (percentiles 5-95). Una foto de color natural da a* positivo (p. ej. +17) y el modelo no la conoce: la manda a una sola
# clase. Si el a* medio del grano supera este valor, no se da categoría. Se puede desactivar con CACAO_GUARDA_COLOR=0.
A_MAX_DOMINIO = -5.0
