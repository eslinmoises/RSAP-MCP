# API de Robot Structural Analysis Professional 2026

Nota de evidencia. Resume lo leído en la instalación local el 11 de octubre de 2026. No es un spec de producto.

## Dónde está

Raíz:

`C:\Program Files\Autodesk\Robot Structural Analysis Professional 2026`

| Pieza | Ruta |
| --- | --- |
| Índice del SDK | `SDK\ROBOTSDK.html` |
| Lista de contenido | `SDK\Read Me First.pdf` (2 páginas) |
| Guía de inicio | `SDK\Getting Started Guide Robot API.pdf` (40 páginas) |
| Modelo de objetos | `SDK\Robot API.pdf` (2415 páginas, 489 entradas de índice) y `SDK\Robot API.chm` |
| Diseño de acero | `SDK\Robot API SteelDesign.pdf` |
| Armadura requerida | `SDK\Required Reinforcement SDK\` (`rcuapi.tlb`, `rcuapi.chm`) |
| Biblioteca de tipos | `Exe\robotom.tlb` |
| Ejemplos | `SDK\Samples\` (Excel y proyectos), `SDK\Add-In\` (C# y VB.NET), `SDK\Tutorial\` |

La API se instala con el programa. No hay un instalador aparte.

## Tecnología

- COM. En un proyecto se referencia `robotom.tlb` (“Robot Open Standard (Object Model)”).
- El objeto de entrada de los ejemplos de la guía es `RobotApplication`.
- El acceso es de un solo hilo: todas las llamadas van en el hilo principal.
- Los ejemplos de la guía exigen una instalación legal y autorizada.

## Modelo de objetos

El índice de `Robot API.pdf` organiza `RobotOM` así:

- Servidor de datos: estructura (casos de carga, nudos, barras, paneles, apoyos, malla, grupos), resultados, selecciones, ediciones, plantas, mediciones
- Proyecto: preferencias, unidades, normativas, formatos externos, fondos
- Presentación: vistas, tablas, capturas, impresiones
- Aplicación: objeto principal (`IRobotLicenseEntitlement`, `IRobotCalculationsType`)
- Gestor de add-ins
- Motor de cálculo (`IRobotCalculationStatus`, `IRobotCalculationMode`, eventos del motor, Direct Analysis Method)
- Tipos geométricos globales
- Hormigón, acero y madera, secciones, uniones
- Parámetros externos, kernel, analizador de archivos STR, corrección de estructura

## Caso mínimo documentado

La guía abre así el primer programa (viga de un vano, biapoyada, peso propio, momento flector en el centro):

1. `RobotApplication` nuevo.
2. `Project.New` con tipo `I_PT_FRAME_2D`.
3. `Structure.Nodes.Create` y `Structure.Bars.Create`.
4. Etiquetas (`RobotLabelServer`): apoyo `I_LT_SUPPORT` y sección `I_LT_BAR_SECTION`.
5. Caso simple `Cases.CreateSimple` y registro de carga permanente `I_LRT_DEAD`.
6. `Project.CalcEngine.Calculate`.
7. Lectura `Structure.Results.Bars.Forces.Value(...).MY`.

La misma guía modela después pórticos 3D (`I_PT_SHELL`), preferencias de norma, malla (`RobotMeshParams`), materiales, paneles, huecos, apoyos, terreno, cargas y combinaciones, y resultados de barras, nudos y armadura de losa.

## Aún no leído en detalle

`Robot API.pdf` completo, `Robot API.chm`, `Robot API SteelDesign.pdf` y el Required Reinforcement SDK. Un spec que dependa de esos módulos espera a que se lean las páginas correspondientes en esta instalación.
