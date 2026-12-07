# MuyuSmart: peso y tamaño del grano seco de cacao, con clasificación complementaria del corte

Prototipo web del Grupo 4 de Tecnologías Emergentes (FISI, UNSM, Tarapoto, 2026-II).

- **Función principal:** con una foto de granos secos sobre una hoja bond A4 estima el largo, el ancho, el peso por grano y los granos por 100 g, y arma un informe por lote.
- **Función complementaria:** clasifica la imagen de un grano cortado en cuatro categorías visuales (marrón, parcialmente púrpura, púrpura, pizarroso) y cuenta cuántos hay de cada una.

Es un prototipo experimental: **no mide fermentación bioquímica ni calidad sensorial, ni sirve por sí solo para aceptar o rechazar lotes.**
Con fotos de color natural el corte no entrega categoría, porque el modelo se entrenó con imágenes de tinte verdoso.

## Resultado en la prueba pública (119 imágenes del repositorio de Bahía)
| Modelo | Macro-F1 | IC 95 % |
|---|---:|---|
| **CT** (color + textura, SVM) | **0,823** | 0,755 a 0,884 |
| C (solo color, SVM) | 0,780 | 0,702 a 0,844 |
| DP (MobileNetV3 + SVM) | 0,700 | 0,618 a 0,774 |

Son resultados internos del repositorio público; **no equivalen al desempeño en San Martín**, cuya evaluación externa está pendiente.
Detalle y matrices de confusión: `entrenamiento/reportes/prueba_publica.md`.

## Contenido
| Carpeta | Contenido |
|---|---|
| `particion/` | Auditoría del dataset público, manifiesto y partición 70/15/15 por familias (797 imágenes: 558 / 120 / 119). Ver `particion/README.md` |
| `entrenamiento/` | Preprocesamiento, representaciones C / CT / DP, selección formal, congelamiento y evaluación. Datos derivados en `reportes/` y `modelos/` |
| `backend/` | API FastAPI (`/salud`, `/modelo`, `/predecir`, `/contar`) con el modelo congelado. Independiente y **sin datos** de entrenamiento. Ver `backend/README.md` |
| `front/` | Interfaz web estática que consume el backend. Ver `front/README.md` |

## Datos y licencias
Las imágenes **no se incluyen**: provienen de Antunes (2019), *Image datasets of cocoa beans for taxonomy nuances evaluation*, Mendeley Data,
v4, https://doi.org/10.17632/pcx7mj68yn.4 (se usa la variante `framed_and_centralized_-_version_3_-_method_b`). Descárguelas y ajuste
`RAIZ_IMAGENES` en `entrenamiento/config.py` y `DATASET_RAIZ` en `particion/src/config.py`. Atribución y licencias en `NOTICE.md`.
Las imágenes de San Martín (evaluación externa) no existen todavía y nunca intervienen en el entrenamiento.

## Orden de ejecución
Desde `particion/` (Python 3.10): `src/01_inventario.py`, `src/02_manifiesto_particion.py`, `src/03_verificar.py`.
Desde `entrenamiento/` (necesita numpy, pandas, scipy, scikit-learn, scikit-image, pillow, joblib, matplotlib y torch/torchvision CPU):
1. `extraer.py`: características C (108), CT (156) y DP (1280) en `cache/`.
2. `explorar.py`: rejilla de la SVM, entrenamiento → validación. **No abre la prueba pública.**
3. `aumentar.py --semilla 17|29|43`: aumentos geométricos (3 copias por imagen; giros ≤ 15°, reflejos) **solo de entrenamiento**.
4. `seleccionar.py`: selección formal (media de macro-F1 de validación con las tres semillas) → `reportes/seleccion_formal.md`.
5. `congelar.py --rep CT --con-aumentos --semilla 17 --version <nombre>`: modelo final en `modelos/`.
6. `evaluar_prueba.py`: abre la prueba pública **una sola vez** (crea `reportes/PRUEBA_ABIERTA.lock`; un segundo intento se niega).
7. `tiempos.py` y `reporte_prueba.py`: tiempos de CPU, métricas, intervalos y matrices → `reportes/prueba_publica.md`.

El campo `prueba_publica_abierta` de los `.json` de `entrenamiento/modelos/` quedó en `false` porque esos archivos se congelaron antes; el
registro válido es el candado. Los modelos `v0.1-provisional` se conservan solo por trazabilidad.

## Backend y frontend
```
cd backend
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m uvicorn app.main:app --port 8800     # http://localhost:8800/docs

cd front
python servidor.py 5800                                          # http://localhost:5800
```
El corte acepta imágenes JPEG/PNG; si el fondo es liso, el sistema lo quita solo. Las pruebas del backend (`pytest tests -q`) usan 8 imágenes de validación pública que no se incluyen en
este repositorio (licencia por confirmar), por lo que fallan hasta que se coloquen en `backend/tests/muestras/` (ver `esperado.json`).

## Límites
- El modelo se entrenó con un grano por imagen; su desempeño con varios granos por imagen no se ha medido.
- Los granos que se superponen se cuentan como uno.
- Las imágenes públicas tienen un tinte verdoso propio de su captura; con fotos tomadas en otras condiciones el desempeño puede caer.
- Los puntajes son valores de decisión de la SVM, no probabilidades.

## Dos etapas: tamaño y peso, corte
1. **Tamaño y peso** (`front/tamano.html`, `POST /tamano`, `backend/app/tamano.py`): una foto de granos enteros sobre una hoja bond A4 → largo, ancho, peso
   estimado, «granos por 100 g» y reparto pequeño / mediano / grande. La hoja hace de regla (se corrige la perspectiva); no hace falta balanza.
   El peso sale de supuestos (espesor 59 % del ancho, densidad 1,0 g/cm³; contrastados con 11 promedios publicados, error típico ~18 % (RMSE de la validación dejando uno fuera; MAPE 14,9 %)) **no validados con granos propios**; con una pesada de referencia queda calibrado.
   Fotos para probar en `fotos_prueba/` (granos reales sobre hoja A4 con escala supuesta, ver su LEEME).
2. **Corte** (`front/index.html`): el modelo CT clasifica las mitades cortadas por su nivel de fermentación (lectura visual: marrón, parcialmente púrpura, púrpura, pizarroso).

La estimación de fermentación sin cortar con cubos hiperespectrales se probó y **no superó al azar** con lotes nuevos; se retiró del sistema. El código y
los resultados están en `fermentacion-no-destructiva/` (carpeta `integracion_retirada/`).




## Calidad externa: retirada
La clasificación de calidad externa del grano entero (buena/mala) se **retiró por completo** del sistema (pestaña, endpoints y modelo). Los archivos están en `retirado_calidad_externa/` por si se necesitan; no forman parte del proyecto ni de los informes.
