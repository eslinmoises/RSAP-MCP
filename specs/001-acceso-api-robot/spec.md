# Spec 001 — Primer incremento de la vía de cálculo

Estado: **aceptado para este corte**. El plan está en `plan.md` y el servidor es `robot_mcp`.

Este corte es el primer incremento de `specs/producto.md`. Comprueba que el MCP de Robot puede crear un modelo mínimo, calcularlo y leer un resultado.

## Problema

Hay que demostrar la API contra Robot Structural Analysis Professional 2026 instalado en esta máquina, antes de abrir el modelado paramétrico de un proyecto real.

## Usuario

El ingeniero, desde Claude Code, Codex, Cursor o Google Antigravity, pide la comprobación de la vía de cálculo.

## Alcance de este corte

Un único camino, el de la guía de inicio: viga de un vano, apoyos articulados, peso propio, cálculo lineal y momento flector en el centro de la barra.

El servidor expone esa operación al agente y devuelve el valor leído de Robot, junto con el estado del cálculo.

## Historias

### 1. Comprobar la instalación

Dado el PC donde está instalado Robot 2026, cuando el agente pide el estado de la API, entonces recibe la ruta de `Exe\robotom.tlb` y si el archivo existe.

### 2. Calcular la viga de la guía

Dado Robot licenciado en esta máquina, cuando el agente pide el caso mínimo de la guía, entonces el sistema:

- crea un `RobotApplication`
- abre un proyecto `I_PT_FRAME_2D`
- define dos nudos, una barra, apoyos articulados en ambos nudos, una sección rectangular de hormigón 0,50 m × 0,50 m y un caso de peso propio sobre toda la estructura
- ejecuta `CalcEngine.Calculate`
- lee `Results.Bars.Forces` en el punto medio de la barra
- devuelve si el cálculo terminó y el valor de `MY`

Los números de nudo, barra y caso, y el punto de lectura, son los del ejemplo de la guía (nudos 1 y 2, barra 1, caso 1, abscisa 0,5).

### 3. Dejar Robot utilizable al terminar

Cuando la operación termina, bien o mal, el proyecto creado para la prueba no queda como único estado oculto del proceso: el resultado incluye si Robot sigue abierto y si el proyecto de prueba sigue cargado.

## Fuera de alcance

- Modelos 3D, paneles, losas, viento, sismo y combinaciones
- Diseño de acero, hormigón, uniones y armadura
- Add-ins dentro del menú de Robot
- Lectura de un archivo `.rtd` existente
- Varias llamadas a Robot en paralelo

## Restricciones

- Las llamadas COM ocurren en un solo hilo.
- La operación se verifica en esta instalación, con licencia. Si no hay licencia, el criterio 2 queda bloqueado y el informe lo dice; no se sustituye el resultado por un valor escrito a mano.
- El comportamiento de la viga se toma de `SDK\Getting Started Guide Robot API.pdf`, resumido en `specs/000-api-robot-2026.md`.

## Operaciones

- `robot_get_installation` lee `Exe\robotom.tlb` y el ProgID. No abre Robot.
- `robot_create_guide_beam` ejecuta el caso de la guía. `allow_new_project` tiene que ser verdadero porque `Project.New` sustituye el proyecto abierto.

## Decisiones de este corte

- Robot queda visible.
- `Robot.Application` se engancha a la instancia abierta o arranca una.
- Al terminar no se cierra Robot. `Interactive` vuelve a verdadero.
- La versión de trabajo es 2026.
