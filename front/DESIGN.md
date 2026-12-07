---
name: MuyuSmart, lectura de lote
description: Moderno y limpio. Fondo neutro, superficies blancas con borde fino, tipografía del sistema y un solo color de acción.
colors:
  fondo: "#f6f6f8"
  superficie: "#ffffff"
  superficie-2: "#f1f0f4"
  tinta: "#1a141c"
  tinta-suave: "#655e6b"
  linea: "#e6e4ea"
  linea-2: "#d3d0da"
  accion: "#1c6b47"
  accion-hover: "#155537"
  accion-suave: "#e8f3ed"
  cacao: "#4a1f3c"
  tile: "#0f0d11"
  error: "#b3261e"
  aviso: "#8a5300"
  aviso-fondo: "#fff5e0"
  marron: "#a8590f"
  parcialmente-purpura: "#d06cb0"
  purpura: "#6d3fc4"
  pizarroso: "#2a7fb8"
typography:
  display:
    fontFamily: "Segoe UI Variable Display, Segoe UI, system-ui, -apple-system, Roboto, Helvetica Neue, Arial, sans-serif"
    fontSize: "clamp(1.6rem, 3.2vw, 2.1rem)"
    fontWeight: 650
    lineHeight: 1.2
    letterSpacing: "-0.018em"
  body:
    fontFamily: "Segoe UI Variable Text, Segoe UI, system-ui, -apple-system, Roboto, Helvetica Neue, Arial, sans-serif"
    fontSize: "15px"
    fontWeight: 400
    lineHeight: 1.5
  label:
    fontFamily: "Segoe UI Variable Text, Segoe UI, system-ui, sans-serif"
    fontSize: "13px"
    fontWeight: 500
    lineHeight: 1.4
rounded:
  control: "10px"
  tile: "12px"
  tarjeta: "16px"
  pestana: "999px"
spacing:
  sm: "8px"
  md: "16px"
  lg: "24px"
components:
  button-primario:
    backgroundColor: "{colors.accion}"
    textColor: "{colors.superficie}"
    rounded: "{rounded.control}"
    padding: "9px 18px"
  button-primario-hover:
    backgroundColor: "{colors.accion-hover}"
  tarjeta:
    backgroundColor: "{colors.superficie}"
    rounded: "{rounded.tarjeta}"
---

# Design System: MuyuSmart, lectura de lote

## Overview

**Creative North Star: "El panel que se lee solo"**

Pedido del usuario (7 dic 2026): un diseño moderno y limpio. Reemplaza a la línea «etiqueta de barra de origen» (grecas, titulares en
mayúsculas condensadas) y a la anterior inspirada en apple.com/la. La identidad de cacao queda en la marca (vaina sobre cuadro
cacao-violeta), el verde selva de las acciones y los cuatro colores de categoría. Sin adornos.

**Key Characteristics:**
- Cabecera blanca con pestañas en píldora; contenido en tarjetas blancas sobre fondo neutro.
- El tablero responde primero con cuatro cifras, luego histograma y mezcla, luego historial.
- Explicaciones en ayudas contextuales. Filtros de lote y periodo arriba.

## Colors

- **Acción** (#1c6b47): botones, enlaces, foco, pestaña activa y la única serie del histograma.
- **Cacao** (#4a1f3c): solo la marca.
- **Categorías:** Marrón #a8590f, Parcialmente púrpura #d06cb0, Púrpura #6d3fc4, Pizarroso #2a7fb8. Pasan el validador de paletas
  (luminosidad, saturación mínima, separación para daltonismo y contraste 3:1 sobre blanco). Siempre con su nombre.

**The Name-Beside-Color Rule.** Ningún color de categoría aparece sin su nombre.
**The One Action Rule.** El verde de acción no representa ninguna categoría.

## Typography

Tipografía del sistema (Segoe UI Variable en Windows 11); no se descargan fuentes. Titulares 650 con tracking apenas cerrado; cifras
tabulares en tablas y leyendas.

## Layout

Columna de 1180px. Tablero: encabezado con filtros a la derecha, cuatro tarjetas de cifras (2 × 2 en móvil), histograma (1,7) junto a
la mezcla (1) desde 960px, historial a todo el ancho. Corte y tamaño: una tarjeta con zona de carga; con resultado, dos columnas desde 860px.

## Elevation & Depth

Borde de 1px y una sombra muy suave con desplazamiento (`0 12px 32px -20px`). Las ayudas flotan con una sombra algo mayor.

## Shapes

10px en controles, 12px en la imagen, 16px en tarjetas, píldora en pestañas y etiquetas de estado.

## Components

- **Botones:** primario verde; secundario blanco con borde; enlace en texto verde.
- **Zona de carga:** clara y punteada al inicio; negra cuando hay una imagen (fondo de las imágenes de desarrollo).
- **Mezcla por categoría:** barra apilada al 100 % con 2px entre tramos y leyenda con cantidad y porcentaje; compartida por el corte y el tablero (`barra.js`).
- **Histograma:** columnas con extremo redondeado, rejilla tenue, línea de la media y globo al pasar el cursor.
- **Tablero sin datos:** cifras en «—» y, en cada bloque, un mensaje con el botón para llenarlo. Nunca datos de muestra.

## Do's and Don'ts

### Do:
- **Do** mantener una sola acción principal por vista.
- **Do** mostrar el aviso de alcance y presentar los puntajes como puntajes, nunca como probabilidades.
- **Do** respetar `prefers-reduced-motion`.

### Don't:
- **Don't** añadir adornos, grecas ni titulares en mayúsculas.
- **Don't** añadir métricas de la prueba pública a la interfaz (decisión del equipo).
- **Don't** mostrar cifras inventadas ni de ejemplo en el tablero (pedido del usuario).
