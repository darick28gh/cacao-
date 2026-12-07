# Frontend: prueba de corte del cacao

Interfaz web estática (HTML + CSS + JavaScript, sin framework ni compilación) para el prototipo de clasificación de categorías
visuales de fermentación del cacao. Es un proyecto independiente: solo habla con el backend por HTTP, no comparte código ni
archivos con él.

## Contenido

| Archivo | Para qué sirve |
|---|---|
| `tablero.html`, `tablero.js` | Tablero de lotes: cifras del lote, histograma de pesos, mezcla del corte e historial, con filtro de periodo (página de inicio) |
| `index.html`, `app.js` | Etapa 2: corte (clasificación y conteo) |
| `tamano.html`, `tamano.js` | Etapa 1: tamaño y peso |
| `informe.html`, `informe.js`, `lotes.js` | Informe y lotes guardados en el navegador |
| `barra.js` | Barra apilada por categoría, compartida por el tablero y el corte |
| `styles.css` | Estilos (tipografía del sistema) |
| `config.js` | Dirección del backend (`window.CACAO_API`) |
| `PRODUCT.md`, `DESIGN.md` | Decisiones de producto y de diseño |

## Ejecución

Sirva la carpeta con cualquier servidor estático. Con Python:

```
python -m http.server 5800 --bind 127.0.0.1
```

(o haga doble clic en `iniciar.bat`, que usa `servidor.py` y redirige `/` al tablero) y abra http://localhost:5800. Con el backend encendido, el indicador de estado pasa a «Listo».

## Conexión con el backend

Por defecto usa `http://127.0.0.1:8800`. Para cambiarlo, edite `config.js`; para una prueba puntual agregue
`?api=http://host:puerto` a la dirección de la página (tiene prioridad sobre `config.js`).

El backend debe permitir el origen del frontend (variable `CACAO_CORS` del backend; por defecto admite `localhost` y `127.0.0.1`
en el puerto 5800). Endpoints que consume:

| Método y ruta | Uso |
|---|---|
| `GET /salud` | Indicador de estado |
| `GET /modelo` | Datos del modelo en el pie de página |
| `POST /contar` | Envía la imagen (campo `archivo`) y recibe los granos detectados con su categoría y el conteo por categoría |

## Qué muestra

- **Un grano:** la categoría estimada y el puntaje por categoría.
- **Varios granos:** el total, la cantidad de granos de cada categoría con su porcentaje (5 de 10 granos = 50 %), una caja numerada sobre cada grano en la imagen
  (del color de su categoría) y, bajo «Ver cada grano», la categoría y el margen de cada uno. Al pasar el cursor (o enfocar
  con el teclado) una categoría de la lista, los granos de las demás se atenúan en la imagen.

## Alcance

Acepta imágenes JPEG o PNG de hasta 10 MB con uno o varios granos cortados sobre fondo negro y separados entre sí (los que se
superponen se cuentan como uno). El modelo se entrenó con un grano por imagen, por lo que su desempeño con varios granos aún no
se ha medido; la interfaz lo advierte en la ayuda junto al total. No muestra las métricas de la prueba pública (decisión del
equipo).

## Tamaño y peso (`tamano.html`)
Pestañas «1 · Tamaño y peso» y «2 · Corte». Se sube una foto de granos sobre una hoja A4 y se ve primero el **peso medio por grano** y los «granos por 100 g»,
luego el reparto pequeño / mediano / grande, la hoja con los granos numerados y, plegado, cuántos granos medir y la tabla por grano. «Ajustes» permite indicar el
peso real de la muestra (calibra) y los cortes de tamaño. Consume `POST /tamano`. Fotos de prueba en `../fotos_prueba/`.

## Lotes e informe (`informe.html`, `lotes.js`, `informe.js`)
Un **lote** es una compra o partida de cacao. En la barra superior se elige o crea el lote de trabajo («Elegir lote»); en cada etapa, el botón «Añadir al informe del lote» guarda el resumen
(y una fila por grano en el tamaño y peso) en ese lote. Todo vive en el navegador (`localStorage`): para otro equipo hay que descargar la copia de seguridad (JSON).
La página **Informe** junta las dos etapas: peso medio con intervalo de confianza de 95 % (varias fotos se combinan con varianza ponderada), granos por 100 g con el error del método, reparto de
tamaños y niveles de fermentación del corte, cada porcentaje con su intervalo de Wilson de 95 %. Los **límites** de la norma o del comprador los escribe el usuario (no hay valores por
defecto) y cada indicador sale «Cumple», «No cumple» o «No concluyente» según su intervalo. Exporta a PDF (imprimir), CSV para Excel (separador «;» y coma decimal) y JSON.
