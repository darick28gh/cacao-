# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users
Dos públicos, confirmados por el equipo: (1) un docente que evaluará el prototipo de tesis; (2) personas del rubro del cacao
(evaluadores de calidad, acopiadores, productores) que deben poder usarlo sin explicación técnica. La interfaz debe resultar
muy fácil para el segundo grupo; el docente la juzga también por su claridad y su honestidad sobre los límites.

## Product Purpose
Prototipo de la tesis «Representaciones visuales de imágenes de prueba de corte para la clasificación automatizada de categorías
visuales de fermentación del cacao» (FISI, UNSM, Tarapoto, 2026). Recibe la imagen de uno o varios granos de cacao cortados, sobre fondo negro,
y devuelve para cada grano una de cuatro categorías visuales (marrón, parcialmente púrpura, púrpura, pizarroso) con un puntaje por
categoría; con varios granos, además, cuántos hay de cada categoría.

## Positioning
Clasifica la apariencia interna del grano en una imagen con un modelo cuyo desempeño se valida contra una referencia externa de
San Martín, separando el desarrollo público de la evaluación local. No es una medición bioquímica.

## Operating Context
Backend FastAPI independiente (proyecto aparte; `/salud`, `/modelo`, `/contar`), cuya dirección se fija en `config.js`; el modelo congelado es `ct-svm-v1.0-semilla17` (color + textura con SVM).
Acepta JPEG o PNG de hasta 10 MB con los granos sobre fondo negro, como las imágenes del repositorio público, separados entre sí. Las fotos con fondo
requieren una segmentación previa (Anexo 5 de la tesis) que aún no está implementada.

## Capabilities and Constraints
- Salida: categoría estimada, puntajes por categoría (valores de decisión de la SVM, no probabilidades), margen con la segunda,
  tiempo de inferencia y versión del modelo. Con varios granos: total, cantidad y porcentaje por categoría (parte de los granos detectados, no porcentaje de fermentación) y cajas numeradas sobre la imagen.
- El modelo se entrenó con un grano por imagen; su desempeño con varios granos por imagen aún no se ha medido y la interfaz lo dice.
  Los granos que se superponen se cuentan como uno.
- Las imágenes de San Martín no intervienen en el entrenamiento; este prototipo se prueba solo con imágenes públicas.
- Decisión del equipo: la interfaz **no** muestra las métricas de la prueba pública; solo versión del modelo y aviso.
- Pila: HTML, CSS y JavaScript estáticos, sin framework ni paso de compilación.

## Brand Commitments
Nombre elegido por el usuario (7 dic 2026): **MuyuSmart** (muyu, «semilla» en kichwa). Desde el 7 dic 2026 la línea visual es moderna y limpia, a pedido del
usuario; reemplaza las dos anteriores. Sin copiar marcas, logotipos, textos ni imágenes de terceros. Ver DESIGN.md.

## Evidence on Hand
No hay logotipos, fotografías de producto ni testimonios. Las imágenes del repositorio público son de Bahía (Brasil) y no se
reproducen en la interfaz. No se inventan cifras ni afirmaciones comerciales.

## Product Principles
1. Un solo gesto: elegir una imagen y leer el resultado.
2. Honestidad sobre el alcance: describe apariencia, no fermentación bioquímica ni aceptación de lotes.
3. Los puntajes se muestran como puntajes, nunca como probabilidades ni porcentajes de fermentación.
4. Poco texto; las explicaciones viven en ayudas contextuales.
5. Cuando el modelo no puede evaluar una imagen, lo dice y explica qué hacer.

## Accessibility & Inclusion
Español. Uso en laptop y celular. Contraste y foco visibles, navegación por teclado, respeto de «reducir movimiento».
