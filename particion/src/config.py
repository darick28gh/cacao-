"""Configuración común del prototipo (rutas y reglas congeladas del protocolo)."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DATOS = RAIZ / "data"
DOCS = RAIZ / "docs"

# Repositorio público (Antunes, 2019; Mendeley Data v4), variante 3: framed_and_centralized_-_version_3_-_method_b
DATASET_RAIZ = Path(
    r"D:\Descargas D\kike mbappe\Image Datasets of Cocoa Beans for Taxonomy Nuances Evaluation"
    r"\Image Datasets of Cocoa Beans for Taxonomy Nuances Evaluation"
    r"\framed_and_centralized_-_version_3_-_method_b\Enquadrado e Centralizado - Versão 3 - Método B"
)

# Tabla 2 de la tesis: carpeta original -> (categoría de destino, estructura)
CARPETAS_ELEGIBLES = {
    "Compartmentalized_Brown": ("marron", "compartimentada"),
    "Plated_Brown": ("marron", "plateada"),
    "Compartmentalized_PartiallyPurple": ("parcialmente_purpura", "compartimentada"),
    "Plated_PartiallyPurple": ("parcialmente_purpura", "plateada"),
    "Compartmentalized_Purple": ("purpura", "compartimentada"),
    "Plated_Purple": ("purpura", "plateada"),
    "Compartmentalized_Slaty": ("pizarroso", "compartimentada"),
    "Plated_Slaty": ("pizarroso", "plateada"),
}
CLASES = ["marron", "parcialmente_purpura", "purpura", "pizarroso"]

SEMILLA_PARTICION = 2026
PROPORCIONES = {"entrenamiento": 0.70, "validacion": 0.15, "prueba_publica": 0.15}

# Casi duplicados: distancia de Hamming (de 256 bits) entre dHash de 17x16, mínima sobre las 8 simetrías
# del cuadrado (giros de 90° y reflejos). Se fija tras inspeccionar la distribución (docs/resumen_particion.md).
UMBRAL_FAMILIA = 32
