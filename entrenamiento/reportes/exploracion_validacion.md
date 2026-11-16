# Exploración en validación pública

Entrenamiento: 558 imágenes; validación: 120. La prueba pública no se abrió.

| Representación | Kernel | C | gamma | Macro-F1 val | IC 95 % (bootstrap) | Exactitud val | CV entrenamiento (macro-F1) |
|---|---|---:|---|---:|---|---:|---|
| C | rbf | 10.0 | 0.01 | 0.834 | [0.768; 0.894] | 0.833 | 0.759 ± 0.034 |
| CT | rbf | 1.0 | scale | 0.826 | [0.759; 0.883] | 0.825 | 0.795 ± 0.015 |
| DP | linear | 0.1 | - | 0.756 | [0.677; 0.823] | 0.758 | 0.725 ± 0.054 |
| DP960 (exploratoria) | rbf | 10.0 | 0.001 | 0.717 | [0.639; 0.785] | 0.717 | 0.753 ± 0.038 |

Matrices de confusión de validación (filas = real, columnas = predicho; orden: marron, parcialmente_purpura, purpura, pizarroso):

**C**

```
[[23  6  1  0]
 [ 3 25  2  0]
 [ 1  6 22  1]
 [ 0  0  0 30]]
```

**CT**

```
[[24  5  1  0]
 [ 0 25  5  0]
 [ 1  8 20  1]
 [ 0  0  0 30]]
```

**DP**

```
[[24  6  0  0]
 [ 3 18  8  1]
 [ 4  5 20  1]
 [ 1  0  0 29]]
```

**DP960 (exploratoria)**

```
[[21  9  0  0]
 [ 3 16 10  1]
 [ 1  7 20  2]
 [ 1  0  0 29]]
```
