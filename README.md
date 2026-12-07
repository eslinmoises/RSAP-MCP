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
