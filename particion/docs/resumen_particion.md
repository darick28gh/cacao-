# Resumen de la partición pública

Variante: `framed_and_centralized_-_version_3_-_method_b`. Semilla de partición: 2026. Umbral de familia: 32 de 256 bits.
Hash de contenido (SHA-256 de las rutas y hashes de las 1400 imágenes): `c59321fe5d7fad29151acc04474f68b405330a5b6d4dc1c29130f732c2a4344e`.

## Flujo de inclusiones y exclusiones

| Etapa | Imágenes |
|---|---:|
| Imágenes del repositorio (14 carpetas) | 1400 |
| Fuera de alcance (6 carpetas) | 600 |
| Elegibles por carpeta (8 carpetas) | 800 |
| Excluidas: duplicado_exacto_con_etiqueta_en_conflicto | 3 |
| **Incluidas** | **797** |

## Distribución por clase y partición (Tabla 3 con datos reales)

| Clase | Total | Entrenamiento | Validación | Prueba pública |
|---|---:|---:|---:|---:|
| marron | 200 | 140 | 30 | 30 |
| parcialmente_purpura | 199 | 139 | 30 | 30 |
| purpura | 198 | 139 | 30 | 29 |
| pizarroso | 200 | 140 | 30 | 30 |
| **Total** | **797** | **558** | **120** | **119** |

## Estructura por partición

| Estructura | Entrenamiento | Validación | Prueba pública |
|---|---:|---:|---:|
| compartimentada | 278 | 60 | 62 |
| plateada | 280 | 60 | 57 |

## Imágenes excluidas y sus familias

| Familia | Carpeta | Archivo | Estado | Motivo |
|---|---|---|---|---|
| FAM-0622 | Compartmentalized_White | CW_022_p7_v3.JPG | excluida | fuera_de_alcance: categoría no incluida en la tesis (Tabla 2) |
| FAM-0622 | Plated_PartiallyPurple | PPP_052_p7_v3.JPG | excluida | duplicado_exacto_con_etiqueta_en_conflicto |
| FAM-0804 | Moldered | M_004_p7_v3.JPG | excluida | fuera_de_alcance: categoría no incluida en la tesis (Tabla 2) |
| FAM-0804 | Plated_Purple | PP_008_p7_v3.JPG | excluida | duplicado_exacto_con_etiqueta_en_conflicto |
| FAM-0805 | Moldered | M_005_p7_v3.JPG | excluida | fuera_de_alcance: categoría no incluida en la tesis (Tabla 2) |
| FAM-0805 | Plated_Purple | PP_009_p7_v3.JPG | excluida | duplicado_exacto_con_etiqueta_en_conflicto |

## Familias con varias imágenes incluidas

| Familia | Imágenes | Clase | División |
|---|---:|---|---|
| FAM-1014 | 2 | parcialmente_purpura | entrenamiento |

## Sensibilidad al umbral de familia

| Umbral (bits) | Pares con distancia ≤ umbral |
|---:|---:|
| 0 | 3 |
| 8 | 4 |
| 16 | 4 |
| 24 | 4 |
| 32 | 5 |
| 48 | 5 |
| 64 | 19 |
| 80 | 3330 |
| 96 | 209265 |

Distancia al vecino más cercano, percentiles 0/1/5/25/50: [0, 59, 67, 73, 76].
La detección compara cada imagen con las 8 simetrías (giros de 90° y reflejos) de las demás. No detecta recortes muy distintos ni granos hermanos.
Los metadatos públicos no incluyen lote ni identidad del grano; la independencia entre imágenes no puede confirmarse más allá de esta auditoría.
