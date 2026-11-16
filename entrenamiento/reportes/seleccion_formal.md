# Selección formal del candidato

Entrenamiento con aumentos por semilla (3 copias por imagen; giros ≤ 15°, reflejos con p = 0.5). Validación sin aumentos. La prueba pública no se abrió.

| Representación | Configuración | Media macro-F1 val | Desv. | S17 | S29 | S43 | Mejor de cada corrida (media) | Sin aumentos |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| C (referencia) | rbf, C=10.0, gamma=0.01 | **0.849** | 0.005 | 0.852 | 0.852 | 0.843 | 0.849 | 0.834 |
| CT | rbf, C=10.0, gamma=scale | **0.848** | 0.009 | 0.843 | 0.859 | 0.843 | 0.848 | 0.826 |
| DP | linear, C=0.1 | **0.735** | 0.016 | 0.745 | 0.717 | 0.744 | 0.738 | 0.756 |

**Candidato: CT** — criterio: mayor media de macro-F1 de validación (3 semillas).
Diferencia CT − DP por semilla: +0.097, +0.142, +0.100.
Diferencia CT − C (media): -0.001.

Notas: la desviación entre semillas refleja solo la variación de los aumentos, no la de granos ni lotes. Con 120 imágenes de validación, diferencias menores de unos 0,05 no son concluyentes.