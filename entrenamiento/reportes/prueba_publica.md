# Prueba pública (desempeño interno)

Imágenes: 119 (Marrón 30, Parc. púrpura 30, Púrpura 29, Pizarroso 30). Modelos congelados con semilla 17, entrenados con entrenamiento + aumentos; la prueba se abrió una sola vez. Intervalos: percentiles 2,5 y 97,5 de 2.000 remuestreos de imágenes.

## Resumen

| Resultado | C (color) | CT (color + textura) | DP (MobileNetV3) |
|---|---:|---:|---:|
| Macro-F1 | 0.780 | 0.823 | 0.700 |
| IC 95 % | [0.702; 0.844] | [0.755; 0.884] | [0.618; 0.774] |
| Exactitud | 0.782 | 0.824 | 0.706 |
| Tiempo mediano / P95 (ms) | 254 / 352 | 261 / 384 | 288 / 386 |

## Por categoría

| Categoría | Soporte | Prec. C | Sens. C | F1 C | Prec. CT | Sens. CT | F1 CT | Prec. DP | Sens. DP | F1 DP |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Marrón | 30 | 0.83 | 0.80 | 0.81 | 0.92 | 0.80 | 0.86 | 0.69 | 0.83 | 0.76 |
| Parc. púrpura | 30 | 0.63 | 0.63 | 0.63 | 0.68 | 0.70 | 0.69 | 0.50 | 0.40 | 0.44 |
| Púrpura | 29 | 0.75 | 0.72 | 0.74 | 0.77 | 0.79 | 0.78 | 0.65 | 0.69 | 0.67 |
| Pizarroso | 30 | 0.91 | 0.97 | 0.94 | 0.94 | 1.00 | 0.97 | 0.96 | 0.90 | 0.93 |

## Diferencias pareadas (descriptivas, mismos remuestreos)

| Diferencia de macro-F1 | Estimación | IC 95 % |
|---|---:|---|
| CT − C | +0.043 | [-0.002; +0.096] |
| CT − DP | +0.123 | [+0.029; +0.219] |
| C − DP | +0.080 | [-0.027; +0.181] |

## Matrices de confusión

Filas = categoría real; columnas = predicha. Orden: Marrón, Parc. púrpura, Púrpura, Pizarroso.

**C (color)**

```
[[24  5  0  1]
 [ 4 19  7  0]
 [ 0  6 21  2]
 [ 1  0  0 29]]
```

**CT (color + textura)**

```
[[24  5  0  1]
 [ 2 21  7  0]
 [ 0  5 23  1]
 [ 0  0  0 30]]
```

**DP (MobileNetV3)**

```
[[25  5  0  0]
 [ 7 12 11  0]
 [ 1  7 20  1]
 [ 3  0  0 27]]
```

![Matrices de confusión](matrices_confusion_prueba_publica.png)

## Lectura

- Imágenes mal clasificadas por al menos un modelo: 52 de 119 (`errores_prueba_publica.csv`).
- Exactitud de CT por estructura: compartimentada 0.84 (n = 62); plateada 0.81 (n = 57).
- Es un resultado interno del repositorio (Bahia). No equivale al desempeño en San Martín ni se combina con él.
- Con 29 a 30 imágenes por categoría, cada intervalo es amplio; las diferencias pequeñas entre modelos no son concluyentes.
- Tiempos: Intel64 Family 6 Model 140 Stepping 1, GenuineIntel (AMD64); CPU, una imagen por lote, 20 ejecuciones de calentamiento y 5 pasadas; incluye preprocesamiento y predicción, excluye lectura de disco.