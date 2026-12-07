# Plan 001 — Servidor MCP de Robot

Estado: en ejecución. Alcance: el corte de `spec.md`. No crea servidores de Revit, Tekla, Advance Steel ni IDEA StatiCa.

## Decisión

Servidor local `robot_mcp` en Python, transporte stdio, SDK `mcp` 1.27 (FastMCP). Los cuatro clientes lo arrancan como subproceso. Robot se usa con el ProgID registrado `Robot.Application` y `Exe\robotom.tlb`. Todas las llamadas COM van en un solo hilo STA.

La salida JSON del caso guía usa el esquema `rsap.robot.guide_beam.v1`: números de nudo, barra y caso de Robot, coordenadas enviadas a `Nodes.Create` y el `MY` leído. Otro proyecto MCP podrá mapear esos identificadores. Este repositorio no habla con los otros programas.

## Herramientas

| Herramienta | Efecto |
| --- | --- |
| `robot_get_installation` | Lee la instalación. No abre Robot. |
| `robot_create_guide_beam` | Crea el proyecto 2D de la guía, calcula y devuelve `MY`. Sustituye el proyecto abierto solo si `allow_new_project` es verdadero. |

Valores de enum leídos de `robotom.tlb`: `I_PT_FRAME_2D=1`, `I_LT_SUPPORT=0`, `I_LT_BAR_SECTION=3`, `I_BSST_CONCR_BEAM_RECT=-3`, `I_BSCDV_BEAM_H=0`, `I_BSCDV_BEAM_B=1`, `I_CN_PERMANENT=0`, `I_CAT_STATIC_LINEAR=1`, `I_LRT_DEAD=7`, `I_DRV_Z=2`, `I_DRV_ENTIRE_STRUCTURE=15`.

## Comportamiento por defecto

- Si Robot ya está abierto, `Dispatch` se engancha a esa instancia.
- La ventana queda visible.
- `Interactive` pasa a falso durante la operación y vuelve a verdadero al terminar.
- No se llama a `Quit`.
- La versión de trabajo es la 2026.

## Verificación

1. `robot_get_installation` contra los archivos de esta PC.
2. `robot_create_guide_beam` con Robot licenciado. Si el cálculo no arranca, el resultado lo dice y no inventa `MY`.
