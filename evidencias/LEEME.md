# Evidencias del informe final y del proyecto (5-6 dic 2026)

- `peso_promedios_publicados/`: script `analisis_peso.py` y resultados (`peso_11.json`) de la validación dejando uno fuera con los 11 promedios
  publicados (9 variedades de Vietnam, 1 de Venezuela, 1 de México): error por iteración, sesgo, MAPE, RMSE, dejar una fuente fuera, correlación entre densidad y T/W.
- `fotos_reales/`: resultados del sistema (`*.json`, `*_medido.jpg`) con las cuatro fotos de granos sobre hoja bond A4 del equipo (cacao1, cacao2, cacao3, cacao4)
  y la prueba de repetibilidad (`repetibilidad.json`). No hay pesada ni calibre: no son una validación de exactitud.
- `informe_lote/`: informe por lote de prueba (PDF, CSV, JSON del documento y copia del lote) generado con la propia aplicación a partir de tres de esas fotos.
- La partición de las 797 imágenes está en `../particion/` y los reportes del clasificador en `../entrenamiento/reportes/`.
