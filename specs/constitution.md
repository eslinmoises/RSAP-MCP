# Constitución — RSAP-MCP

Este repositorio es el servidor MCP de Autodesk Robot Structural Analysis. Cubre el modelado paramétrico, la asignación de cargas, el cálculo y la lectura de resultados en Robot. Revit, Tekla, Advance Steel, IDEA StatiCa y el resto de complementos MCP son otros proyectos. El objetivo de conjunto sigue siendo la integración del flujo de acero; este repositorio no los construye.

El producto está descrito en `specs/producto.md`.

El repositorio se construye por desarrollo dirigido por especificación. La especificación aceptada es la fuente de verdad. El código, los planes y las tareas se derivan de ella.

## Ciclo

Cada cambio de comportamiento sigue este orden:

1. **Especificar.** Qué debe ocurrir, para quién y cómo se comprueba. El archivo vive en `specs/<id>/spec.md`.
2. **Aceptar.** El spec permanece en borrador hasta que se acepta de forma explícita. Un borrador no autoriza implementación.
3. **Planificar.** Cómo se construye, en `plan.md`, citando el spec aceptado y la evidencia de la API instalada.
4. **Tareas.** Lista ordenada y comprobable en `tasks.md`. Cada tarea apunta a un criterio de aceptación.
5. **Implementar.** Solo el comportamiento descrito en las tareas de un spec aceptado.
6. **Verificar en esta máquina**, contra Robot Structural Analysis Professional 2026. Una prueba que no abre Robot no cierra un criterio que dependa del programa.

Si el comportamiento observado en Robot contradice el spec, se corrige el spec o se registra la desviación antes de cambiar el código para hacerlo pasar.

## Forma de un spec

Un spec describe comportamiento observable:

- problema y usuario
- alcance de ese corte
- historias con criterios de aceptación comprobables
- fuera de alcance
- restricciones
- preguntas abiertas

Un spec no contiene el diseño interno, nombres de clases del servidor ni pasos de implementación. Eso pertenece al plan.

## Hechos de la API

Las afirmaciones sobre Robot salen de la instalación local:

`C:\Program Files\Autodesk\Robot Structural Analysis Professional 2026`

La referencia vigente está en `specs/000-api-robot-2026.md`. Si hace falta un método, una propiedad o un valor que no esté leído ahí, se lee el SDK en esta PC y se actualiza esa nota antes de escribirlo en un spec o en código.

Los manuales de Autodesk no se copian al repositorio. Se cita la ruta y se resume el comportamiento necesario.

## Restricciones de entorno

- El servidor MCP de Robot es el mismo para Claude Code, Codex, Cursor y Google Antigravity.
- La integración se prueba en Windows, en esta máquina, con el agente local.
- Robot se usa por COM, en un solo hilo, con `Exe\robotom.tlb`.
- Robot debe estar licenciado para cerrar los criterios que calculan.
- Dynamo para Robot puede existir en la instalación. El camino de este servidor es la API.

## Qué queda fuera del código

El código espera a que su spec esté aceptado. Un complemento de Revit, Tekla, Advance Steel o IDEA StatiCa no se añade en este repositorio.
