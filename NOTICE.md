# Atribución y licencias de terceros

## Imágenes del repositorio público
- Antunes, F. (2019). *Image datasets of cocoa beans for taxonomy nuances evaluation* (versión 4) [conjunto de datos]. Mendeley Data.
  https://doi.org/10.17632/pcx7mj68yn.4
- Santos, F. A., Palmeira, E. S., & Jesus, G. J. (2019). An image dataset of cut-test-classified cocoa beans. *Data in Brief, 24*, 103916.
  https://doi.org/10.1016/j.dib.2019.103916
- Santos, F. A. dos. (2019). *Modelagem de um sistema de visão computacional para a classificação de amêndoas de cacau na prova de corte*
  [Dissertação de mestrado, Universidade Estadual de Santa Cruz].

- Basri, Indrabayu, Achmad, A., & Areni, I. S. (2025). Cocoa bean quality identification using a computer vision-based color and texture feature extraction.
  *International Journal of Advances in Intelligent Informatics, 11*(1), 86-101. https://doi.org/10.26555/ijain.v11i1.1609
- Basri, B., Indrabayu, I., Achmad, A., Areni, I. S., & Ramadhani, F. *CocoaBeansQCV* (versión 1) [conjunto de datos]. Mendeley Data.
  https://doi.org/10.17632/sr279sf4hs.1 (CC BY 4.0). Con él se entrenó el modelo de calidad externa (`backend/modelos/calidad_externa_v1.joblib`).
- Contreras, K., Jouni, M., Dalla Mura, M., & Bacca, J. (2025). CoCoaSpec. *Scientific Data*. https://doi.org/10.1038/s41597-025-06314-9 (CC BY 4.0;
  solo se usó para explorar; no se incluye nada de él ni se entrega ningún modelo entrenado con él).

Este repositorio **no redistribuye las imágenes** del dataset de Antunes. Única excepción: `backend/tests/muestras_ce/` incluye 6 fotos sin modificar de CocoaBeansQCV (CC BY 4.0, atribución arriba) para las pruebas del módulo de calidad externa. La tesis declara que el conjunto de datos se publica con licencia CC BY 4.0, pero esa
licencia no fue confirmada al preparar este repositorio; verifíquela en la página de Mendeley Data antes de redistribuir cualquier imagen.
El artículo descriptivo se publica con licencia CC BY-NC-ND 4.0.

Los archivos de `particion/data/` contienen metadatos derivados (rutas, hashes SHA-256, dimensiones, familias y división), no imágenes.

## Código
No se ha definido una licencia para el código de este repositorio.
