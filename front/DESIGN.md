---
name: Prueba de corte del cacao
description: Clasificador de una sola pantalla, con aire, tipografía del sistema y azul de acción, en la línea visual de apple.com/la.
colors:
  lienzo: "#ffffff"
  gris-escenario: "#f5f5f7"
  tinta: "#1d1d1f"
  tinta-suave: "#6e6e73"
  linea: "#d2d2d7"
  azul-accion: "#0071e3"
  azul-hover: "#0066cc"
  tile-negro: "#000000"
  ok: "#248a3d"
  error: "#d70015"
  marron: "#a0693f"
  parcialmente-purpura: "#b86fb0"
  purpura: "#6a3fa8"
  pizarroso: "#66788a"
typography:
  display:
    fontFamily: "SF Pro Display, SF Pro Text, -apple-system, BlinkMacSystemFont, Helvetica Neue, Segoe UI, Roboto, Helvetica, Arial, sans-serif"
    fontSize: "clamp(2.25rem, 6.4vw, 4rem)"
    fontWeight: 600
    lineHeight: 1.07
    letterSpacing: "-0.03em"
  body:
    fontFamily: "SF Pro Display, SF Pro Text, -apple-system, BlinkMacSystemFont, Helvetica Neue, Segoe UI, Roboto, Helvetica, Arial, sans-serif"
    fontSize: "17px"
    fontWeight: 400
    lineHeight: 1.47
    letterSpacing: "-0.022em"
  label:
    fontFamily: "SF Pro Display, SF Pro Text, -apple-system, BlinkMacSystemFont, Helvetica Neue, Segoe UI, Roboto, Helvetica, Arial, sans-serif"
    fontSize: "12px"
    fontWeight: 400
    lineHeight: 1.5
    letterSpacing: "-0.01em"
rounded:
  tile: "20px"
  escenario: "28px"
  pildora: "980px"
spacing:
  sm: "8px"
  md: "16px"
  lg: "36px"
  escenario: "clamp(18px, 4vw, 48px)"
components:
  button-pildora:
    backgroundColor: "{colors.azul-accion}"
    textColor: "{colors.lienzo}"
    rounded: "{rounded.pildora}"
    padding: "11px 22px"
  button-pildora-hover:
    backgroundColor: "{colors.azul-hover}"
  escenario:
    backgroundColor: "{colors.gris-escenario}"
    rounded: "{rounded.escenario}"
  tile-imagen:
    backgroundColor: "{colors.tile-negro}"
    rounded: "{rounded.tile}"
---

# Design System: Prueba de corte del cacao

## Overview

**Creative North Star: "El mostrador de laboratorio, en silencio"**

Una sola tarea ocupa la pantalla: elegir una imagen y leer la categoría. Todo lo demás se retira. La referencia pinneada por el equipo es
el lenguaje de apple.com/la (tipografía del sistema, titulares grandes de peso 600 con tracking cerrado, fondo blanco con un gris #f5f5f7
para el escenario, azul de acción y botones en píldora); se toma como estética, nunca sus marcas, textos ni imágenes.

La densidad es baja y el contraste alto. El color de marca es solo el azul de acción; los cuatro colores de categoría aparecen únicamente
dentro del resultado (punto junto al nombre y barras). El oscuro sigue las preferencias del sistema, con negro verdadero como lienzo.

**Key Characteristics:**
- Un titular, un escenario, un pie. Sin tarjetas anidadas ni secciones decorativas.
- La imagen vive en un recuadro negro (el fondo de las imágenes de desarrollo) y el resultado a su lado.
- Explicaciones en ayudas contextuales, no en párrafos.

## Colors

Neutros fríos de Apple más un solo azul; los cuatro tonos de categoría son terrosos y se separan por matiz, nunca por brillo solamente.

### Primary
- **Azul de acción** (#0071e3; #2997ff en oscuro): botón en píldora, enlaces y foco. Nada más lleva este color.

### Neutral
- **Lienzo** (#ffffff; #000000 en oscuro) y **Gris del escenario** (#f5f5f7; #1d1d1f): el escenario y el pie sobre el lienzo.
- **Tinta** (#1d1d1f; #f5f5f7) y **Tinta suave** (#6e6e73; #a1a1a6): texto principal y secundario (≥ 4,5:1 sobre ambos fondos).
- **Línea** (#d2d2d7; #424245): pistas de las barras y bordes finos.

### Categorías (solo dentro del resultado)
- **Marrón** (#a0693f), **Parcialmente púrpura** (#b86fb0), **Púrpura** (#6a3fa8), **Pizarroso** (#66788a). Siempre acompañados de su nombre en texto.

### Named Rules
**The One Blue Rule.** El azul de acción es la única señal de que algo se puede pulsar; las categorías nunca lo usan.
**The Name-Beside-Color Rule.** Ningún color de categoría aparece sin su nombre al lado.

## Typography

**Display y cuerpo:** pila del sistema (SF Pro si existe; en Windows cae a Segoe UI). No se cargan fuentes externas.

**Character:** grande y ligera de ritmo, con tracking cerrado en los titulares y 17px de lectura en el cuerpo.

### Hierarchy
- **Display** (600, clamp(2.25rem, 6.4vw, 4rem), 1.07): titular de la portada.
- **Headline** (600, clamp(2.25rem, 5.4vw, 3.5rem), 1.07): nombre de la categoría estimada.
- **Title** (600, 1.5rem, 1.25): título del recuadro y de los errores.
- **Body** (400, 17px, 1.47): bajada y controles.
- **Label** (400, 12–15px): nombres de puntaje, notas, pie y ayudas.

### Named Rules
**The Tight Display Rule.** El tracking de los titulares no baja de −0,03em y el interlineado de un titular no sube de 1,1.

## Layout

Columna central de 1024px con gutter de 22px (16px de margen en móvil). La portada va centrada; el escenario es un solo contenedor de
28px de radio con dos columnas (imagen y lectura) desde 860px y una columna debajo. Al inicio el recuadro de imagen está solo y centrado
(máx. 560px); al llegar el resultado el escenario se abre en dos columnas. Ritmo vertical: 36px entre grupos, 14px dentro de ellos.

## Elevation & Depth

Plano. La profundidad la dan el gris del escenario sobre el lienzo y el recuadro negro sobre el gris. La única sombra es la de las ayudas
(`0 8px 24px rgba(0,0,0,.22)`), que sube sobre el contenido. La barra superior es translúcida con desenfoque porque es sticky y debe
dejar ver el contenido que pasa por debajo.

## Shapes

Esquinas grandes y continuas: 28px el escenario, 20px el recuadro de imagen, píldora completa (980px) para los botones, 3px para las barras
de puntaje. Sin bordes salvo la línea fina bajo la barra superior.

## Components

### Buttons
- **Shape:** píldora (980px). **Primary:** fondo azul de acción, texto blanco, 11px 22px.
- **Hover / Focus:** hover a #0066cc; foco con anillo de 2px azul y separación de 3px; pulsación a escala .98.
- **Enlace:** texto azul con chevron, subrayado al pasar el cursor.

### Image tile
Recuadro negro de 20px; vacío muestra icono de carga, instrucción y botón; con imagen la muestra completa (`contain`). Al arrastrar, anillo azul de 3px.

### Score row
Nombre a la izquierda, valor tabular a la derecha y barra de 6px debajo; la categoría estimada va en 600 y las demás en tinta suave.
La barra se revela con un `clip-path` animado (0,9s, ease-out exponencial).

### Count (varios granos)
Con más de un grano el resultado cambia de lectura: titular con el total («8 granos»), una fila por categoría con la cantidad en 600, su porcentaje en tinta suave a la derecha y la
barra de proporción, y «Ver cada grano» como detalle desplegable. Sobre la imagen, un SVG con las medidas de la imagen original dibuja
una caja por grano en el color de su categoría y un disco numerado (11 px en pantalla). Pasar el cursor o enfocar una fila atenúa los
granos de las demás categorías (opacidad .15). Con un solo grano se mantiene la lectura detallada (categoría y puntajes) y no hay cajas.

### Navigation
Barra de 48px translúcida: título a la izquierda y estado del servicio a la derecha (punto verde «Listo» o rojo «Sin conexión · Reintentar», que reintenta al pulsar).

### Help tooltip
Icono «i» dibujado en SVG; la burbuja oscura aparece al pasar el cursor o enfocar y respeta el teclado.

## Do's and Don'ts

### Do:
- **Do** mantener un solo gesto principal: elegir imagen. Todo texto largo va en ayudas o en el pie.
- **Do** mostrar siempre el aviso de alcance y presentar los puntajes como puntajes, nunca como probabilidades.
- **Do** respetar `prefers-reduced-motion` y el modo oscuro del sistema.

### Don't:
- **Don't** copiar marcas, logotipos, textos ni imágenes de apple.com.
- **Don't** añadir métricas de la prueba pública a la interfaz (decisión del equipo).
- **Don't** usar color de categoría sin su nombre, ni el azul de acción para nada que no sea interactivo.
