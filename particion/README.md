# Cacao-Prototipo: manifiesto y partición pública

Auditoría del repositorio público (Antunes, 2019; variante 3, método B) y partición 70/15/15 por familias para la tesis
«Representaciones visuales de imágenes de prueba de corte…». No contiene imágenes locales de San Martín.

## Pasos (reproducibles, `python -I src\NN_*.py`)

| Paso | Script | Salida |
|---|---|---|
| 1 | `src/01_inventario.py` | `data/inventario.csv`, `data/dhash.npz` (SHA-256, dimensiones, huellas de 8 simetrías) |
| 2 | `src/02_manifiesto_particion.py` | `data/manifiesto_publico.csv`, `data/registro_exclusiones.csv`, `data/config_congelada.json`, `docs/resumen_particion.md` |
| 3 | `src/03_verificar.py` | comprobaciones independientes (sin fuga entre divisiones, proporciones, archivos existentes) |

## Reglas aplicadas
- 14 carpetas → 8 elegibles (Tabla 2) → 800 imágenes; se excluyeron 3 por ser **duplicados exactos con etiqueta en conflicto**
  (PPP_052, PP_008, PP_009; sus gemelas están en carpetas fuera de alcance). Quedan **797**.
- Familias: componentes conexos con distancia de Hamming ≤ 32 de 256 bits entre huellas dHash, probando giros y reflejos.
  Hueco claro: los pares reales llegan a 32 y los siguientes están en 56 o más. Única familia con dos imágenes incluidas: PPP_014 / PPP_015.
- Partición estratificada por clase, con familias completas en una sola división, semilla 2026.
- Los identificadores (`PUB-…`) no revelan la etiqueta; el manifiesto sigue los campos del Anexo 2 de la tesis.

## Límites
- Los metadatos públicos no traen lote ni identidad del grano; no se puede demostrar independencia más allá de esta auditoría.
- No se calculó el hash del `.rar` original (solo se dispone de las carpetas extraídas); `hash_contenido_sha256` resume rutas y hashes de las 1.400 imágenes.
- El entrenamiento está en `../entrenamiento` y lee este manifiesto.
