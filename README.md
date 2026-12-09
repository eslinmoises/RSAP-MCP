# robot_mcp

Servidor MCP local de Robot Structural Analysis Professional 2026. Transporte stdio. Lo arrancan Claude Code, Codex, Cursor y Google Antigravity con la misma configuración.

```json
{
  "mcpServers": {
    "robot": {
      "command": "python",
      "args": ["-m", "robot_mcp"]
    }
  }
}
```

Desde esta carpeta, con el paquete instalado en el mismo Python:

```powershell
pip install -e .
python -m robot_mcp
```

Herramientas: `robot_get_installation`, `robot_get_units`, `robot_get_structure`, `robot_create_bar`, `robot_list_scripts`, `robot_run_script` y `robot_create_guide_beam`. Crear una barra o leer la estructura exige Robot ya abierto. La viga de la guía sustituye el proyecto abierto y solo debe llamarse con `allow_new_project` verdadero.

## Transferir un modelo analítico de Revit

`exportar_analitico_robot.py` se ejecuta dentro de Revit (por ejemplo, con el ejecutor de scripts Python de un servidor MCP de Revit, pyRevit o RevitPythonShell) y devuelve los ejes, las secciones, los apoyos y las liberaciones en lotes. La extracción utiliza milímetros. En Robot, `robot_run_script` ejecuta `import_revit_frame` con `source` (extracción JSON consolidada) y `output` (ruta de un RTD nuevo). El script crea una barra de Robot por cada barra original y añade el caso de peso propio. Las secciones y los materiales admitidos se comprueban antes de importar.

`verify_continuous_mesh` recibe `source`, `base` y `output`. Genera el modelo de cálculo y comprueba que los nodos intermedios estén conectados a los miembros correspondientes, conservando las barras geométricas continuas.

`exportar_excentricidades_robot.py` lee los ejes locales, las justificaciones y los desfases físicos de vigas en Revit. `apply_revit_offsets` recibe `physical` (esa extracción), `source`, `base` y `output`. Aplica las excentricidades en Robot para perfiles W centrados cuyos ejes físicos y analíticos coinciden, y comprueba las coordenadas de los nudos.

## Requisitos

- Windows con Autodesk Robot Structural Analysis Professional 2026 instalado y con licencia válida.
- Python 3.10 o superior.

## Importar espectros de respuesta

Abre un RTD con un caso modal en Robot. Llama a `robot_run_script` con
`name: "import_response_spectra"`, `allow_new_project: true` y los parámetros
`base` (RTD activo), `output` (ruta de una nueva copia), `modal_case` (número del
caso modal) y `spectra`. Cada entrada de `spectra` contiene `number`, `name`,
`axis` (X, Y o Z) y `points_si` (pares de período en segundos y aceleración en
m/s²). El amortiguamiento opcional `damping` se expresa como fracción y vale
0,05 por defecto. El script guarda los casos. Ejecuta el análisis aparte en
Robot para comprobar las respuestas.

## Contribuir

Las aportaciones son bienvenidas: abre un issue o un pull request. Las specs de `specs/` describen el alcance y las decisiones del proyecto.

## Licencia

MIT. Ver [LICENSE](LICENSE).

Proyecto independiente, sin afiliación con Autodesk. Autodesk y Robot Structural Analysis son marcas registradas de Autodesk, Inc. Este repositorio no incluye ni redistribuye software ni documentación de Autodesk.
