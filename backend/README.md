# Backend: categorías visuales de fermentación del cacao

API FastAPI que clasifica granos de cacao cortados (sobre fondo negro) en una de cuatro categorías visuales:
marrón, parcialmente púrpura, púrpura y pizarroso. Acepta una imagen con un grano o con varios, y en ese caso cuenta cuántos hay
de cada categoría. Es un proyecto independiente: **no contiene datos de entrenamiento**, solo el
modelo ya congelado y el código de preprocesamiento que ese modelo necesita.

## Contenido

| Ruta | Para qué sirve |
|---|---|
| `app/main.py` | Endpoints `/salud`, `/modelo`, `/predecir` y CORS |
| `app/servicio.py` | Carga el modelo, valida la imagen, predice (`predecir`) y cuenta granos (`contar`) |
| `app/conteo.py` | Segmentación de varios granos sobre fondo negro (regiones conexas, separación de granos que se tocan) |
| `app/caracteristicas.py` | Preprocesamiento y características C / CT (copia del código de entrenamiento) |
| `app/config.py` | Constantes de preprocesamiento con las que se congeló el modelo |
| `modelos/` | `ct-svm-v1.0-semilla17.joblib` (SVM RBF, representación CT, 156 características) y su `.json` de metadatos |
| `tests/` | Pruebas autónomas; `tests/muestras/` trae 8 imágenes de validación pública y `esperado.json` |

No hacen falta el manifiesto, el dataset ni la caché de características: en producción solo se usan el `.joblib` y el código de
`app/`.

## Instalación y ejecución (Python 3.10)

```
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m uvicorn app.main:app --port 8800
```

Documentación interactiva: http://localhost:8800/docs. También se puede encender con doble clic en `iniciar.bat`. Las versiones de `requirements.txt` están fijadas a las del
entrenamiento (scikit-learn 1.7.2, numpy 2.2.6) porque el `.joblib` es un pickle de esa versión.

## Pruebas

```
.venv\Scripts\python.exe -m pytest tests -q
```

Comprueban que la predicción desde la imagen cruda coincide con la que da el modelo sobre las características de entrenamiento
(categoría y puntajes), que se rechazan archivos vacíos, ilegibles, muy grandes, fotos con fondo e imágenes negras, y que el
conteo funciona: un grano da lo mismo que `/predecir`, 8 granos separados, cadenas y bloques de granos que se tocan, ruido y
fragmentos, orientación EXIF y límite de granos. Las imágenes de varios granos se componen en la prueba con las muestras de
`tests/muestras/`.

## API

| Método y ruta | Respuesta |
|---|---|
| `GET /salud` | `{"estado": "ok", "modelo_cargado": true}` |
| `GET /modelo` | Metadatos del modelo (versión, representación, hiperparámetros, estado, aviso) |
| `POST /predecir` | Un grano por imagen. Campo de formulario `archivo` (JPEG o PNG, hasta 10 MB). Devuelve la categoría, los puntajes por categoría, el margen con la segunda, la versión del modelo y el tiempo de inferencia |
| `POST /contar` | Uno o varios granos por imagen. Mismo campo `archivo`. Devuelve `total`, `conteo` (cantidad y `porcentaje` por categoría, siempre las cuatro; el porcentaje es la parte de los granos detectados que cae en la categoría, con un decimal, p. ej. 5 de 10 granos = 50,0), `granos` (por cada uno: `id` en orden de lectura, categoría, puntajes, margen y `caja` en píxeles de la imagen), `fragmentos_ignorados`, `no_evaluados` y `imagen` (ancho y alto) |

Los puntajes son valores de decisión de la SVM, no probabilidades. Los errores devuelven `{"error": "<código>", "detalle": "..."}`
con 400 (vacío o ilegible), 413 (muy grande), 415 (formato no admitido) o 422 (sin fondo negro, grano no encontrado o, solo en
`/contar`, `demasiados_granos`).
Solo se aceptan imágenes con los granos sobre fondo negro; las fotos con fondo requieren la segmentación del Anexo 5, aún no implementada.

### Cómo cuenta `/contar`

Cada región conexa distinta del fondo (canal máximo > 12, el mismo criterio del preprocesamiento) es un grano y se clasifica por
separado con el mismo preprocesamiento y el mismo modelo que `/predecir`; con un solo grano da el mismo resultado. Si una región
es claramente cóncava (granos que se tocan) se divide con cuencas sobre la transformada de distancia. Las regiones de menos del
5 % del grano típico se descartan como ruido y las de menos del 20 % se informan como `fragmentos_ignorados`. La orientación EXIF
se aplica antes de medir, para que las cajas coincidan con lo que muestra el navegador.

Límites: **los granos que se superponen se cuentan como uno**; el modelo se entrenó con un grano por imagen, así que su
desempeño con varios granos por imagen no se ha medido (en las pruebas, con 8 muestras reducidas a una cuarta parte, 7 de 8
conservaron su categoría); y hay un máximo de granos por imagen (`CACAO_MAX_GRANOS`).

## Variables de entorno

| Variable | Valor por defecto | Uso |
|---|---|---|
| `CACAO_MODELO` | `modelos/ct-svm-v1.0-semilla17.joblib` | Otro modelo congelado |
| `CACAO_MAX_MB` | `10` | Tamaño máximo del archivo subido |
| `CACAO_MAX_GRANOS` | `150` | Máximo de granos por imagen en `/contar` |
| `CACAO_CORS` | `localhost` y `127.0.0.1` en el puerto 5800 | Orígenes del frontend permitidos, separados por comas |

Al publicar el frontend en otro servidor, agregue su origen a `CACAO_CORS`, por ejemplo
`CACAO_CORS=https://mi-frontend.example.com`.

## Cómo actualizar el modelo

El modelo se entrena en la carpeta `entrenamiento/` del proyecto original. Para cambiarlo:

1. Congelar el nuevo modelo allí (`congelar.py`).
2. Copiar su `.joblib` y su `.json` a `modelos/` y apuntar `CACAO_MODELO` a él.
3. Si cambió el preprocesamiento, copiar también `caracteristicas.py` a `app/` (cambiando solo el import de la configuración) y
   actualizar `app/config.py`. El campo `preprocesamiento` del `.json` indica los valores con los que se congeló.
4. Actualizar `tests/muestras/esperado.json` con los resultados del lado de entrenamiento y correr las pruebas.

Si el modelo nuevo usa la representación DP (MobileNetV3-Large), además hay que instalar `torch` y `torchvision` (ver el final
de `requirements.txt`).

## Tamaño y peso (`POST /tamano`)
Módulo `app/tamano.py`. Recibe una foto JPEG/PNG de granos enteros separados sobre una **hoja A4 blanca** (210 × 297 mm), tomada desde arriba. Detecta las
cuatro esquinas de la hoja, corrige la perspectiva (4 px/mm), segmenta los granos (parte los que se tocan) y mide largo y ancho en mm. Campos opcionales
del formulario: `peso_muestra_g` (peso real de esos granos: calibra el peso) y `corte_pequeno_g` / `corte_grande_g` (por defecto 1,0 y 1,3 g; ajustables).

Devuelve por grano largo, ancho, área, peso y tamaño; y del lote: peso medio con IC 95 %, desviación, CV, **granos por 100 g** (100 / peso medio),
reparto pequeño-mediano-grande y cuántos granos harían falta para ±5 %. Además, la hoja rectificada con los granos numerados (JPEG en base64).

**Supuestos (no validados con granos pesados):** el espesor no se ve desde arriba, así que se toma como 59 % del ancho; el peso es el volumen del elipsoide por 1,0 g/cm³ (promedios de 11 poblaciones publicadas, con un error típico de ~13 % por variedad). Sin `peso_muestra_g` el peso es una estimación; con él, la densidad se ajusta a esa muestra. Los cortes de tamaño por defecto son provisionales
(1,0 g ≈ 100 granos/100 g); deben confirmarse con la norma o el comprador (NTP-ISO 2451, sección de tamaño).

Pruebas: `tests/test_tamano.py` (escenas sintéticas con medidas conocidas: error de ~0,3 mm en largo y ancho; no hay prueba con granos reales).
Errores claros: `sin_hoja`, `hoja_no_rectangular`, `hoja_no_a4`, `sin_granos`, `demasiados_granos`, `cortes_invalidos`, `peso_invalido`.


## Calidad externa del grano entero (`POST /calidad-externa`)
Módulo `app/calidad_externa.py` + `modelos/calidad_externa_v1.joblib/.json`. Recibe UNA foto de un grano entero sobre fondo claro y liso (se segmenta por diferencia
de color con el borde de la foto) y devuelve buena/mala calidad externa con probabilidad calibrada (`dudoso` si la probabilidad de «bueno» está entre 0,35 y 0,65), el
recorte que ve el modelo y los datos de validación. `GET /calidad-externa/modelo` da los metadatos. Rechaza fotos con más de un grano o sin grano distinguible
(`grano_no_encontrado`). **No mide fermentación**: describe la cáscara. Pruebas: `tests/test_calidad_externa.py` con 6 fotos de `tests/muestras_ce/`.
Límites: un solo dataset (una cámara, un fondo); el fondo por sí solo separa las clases con 64 % de exactitud, lo que indica diferencias entre sesiones de foto.

### Tamaño y peso sin hoja A4
`POST /tamano` también acepta fotos sin hoja: con `libre=true` da solo el **tamaño relativo** de cada grano frente a la mediana del grupo (sin mm ni gramos); con una
referencia marcada (`ref_x1, ref_y1, ref_x2, ref_y2` como fracciones 0–1 de la foto y `ref_mm` con la distancia real, p. ej. una moneda de 1 sol = 25,5 mm) mide mm y
gramos **sin corregir la perspectiva** (la foto debe ser cenital). Avisa si el largo medio no es plausible (12–35 mm). Rechaza montones: si solo se pueden medir menos del 40 %
de los granos estimados responde `granos_pegados`. Una foto de granos amontonados (p. ej. un puñado) no se puede medir con ningún método basado en una sola foto cenital.

## Quitar el fondo en las fotos de corte (`app/fondo.py`)
`/predecir` y `/contar` aceptan ahora fotos con fondo liso y claro: si la foto no viene sobre negro, se quita el fondo siguiendo el protocolo de Antunes dos Santos (2019, Método A/B):
umbral de color en CIELAB contra el fondo (estimado con el borde de la foto) → binarizar → quitar polvo → rellenar huecos → aplicar la máscara y dejar el resto en negro.
La respuesta trae `fondo_removido: true` y un aviso. Falla con claridad (`fondo_no_liso`, `fondo_no_separable`) si el fondo tiene textura, sombras fuertes o el color del grano.
**Límite importante:** quitar el fondo no corrige el color: el modelo se entrenó con imágenes de tinte verdoso, así que con fotos de color natural el resultado puede ser poco fiable
(hace falta reentrenar con fotos de color natural). Pruebas: `tests/test_fondo.py` (granos de las muestras sobre fondos claros: IoU > 0,93 con la máscara real).
