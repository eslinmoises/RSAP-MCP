"""Corrige Gamma en una importación Revit y comprueba la matriz de cada barra.

Parámetros: source (JSON Revit), base (RTD de trabajo), output (RTD nuevo).
"""

import json
from math import acos, degrees
from pathlib import Path

from robot_mcp.revit_transfer import build_frame
from robot_mcp.robot_axes import orient_bar


def run(model, params):
    base = Path(params["base"]).resolve(strict=True)
    output = Path(params["output"]).resolve()
    if output.suffix.lower() != ".rtd" or output.exists():
        raise ValueError(f"Se necesita una ruta RTD de destino nueva: {output}")
    frame = build_frame(json.loads(Path(params["source"]).read_text(encoding="utf-8-sig")))
    project = model.robot.Project
    if not project.FileName or Path(project.FileName).resolve() != base:
        counts = [getattr(project.Structure, key).GetAll().Count for key in ("Nodes", "Bars", "Objects", "Cases")]
        if any(counts):
            raise RuntimeError(f"Robot tiene otro archivo activo: {project.FileName}")
        project.Open(str(base))
    structure = project.Structure
    if structure.Bars.GetAll().Count != len(frame.bars):
        raise RuntimeError("Robot tiene una cantidad de barras distinta a la importación.")
    previous = {}
    changed = 0
    min_dot = 1.0
    columns = {}
    try:
        for number, segment in enumerate(frame.bars, 1):
            bar = structure.Bars.Get(number)
            if (bar.StartNode, bar.EndNode) != (segment.start, segment.end):
                raise RuntimeError(f"Conectividad distinta en barra {number}.")
            previous[number] = bar.Gamma
            dot = orient_bar(bar, segment.local_z)
            min_dot = min(min_dot, dot)
            if abs(previous[number] - bar.Gamma) > 1e-8:
                changed += 1
            if segment.role == "StructuralRoleColumn":
                columns.setdefault(segment.source_id, []).append({
                    "bar": number, "old_degrees": previous[number], "new_degrees": bar.Gamma,
                    "axis_z": bar.GetLocalMtx()[6:9],
                })
        project.SaveAs(str(output))
        if not output.is_file() or output.stat().st_size == 0:
            raise RuntimeError(f"No se guardó {output}.")
    except Exception:
        for number, angle in previous.items():
            structure.Bars.Get(number).Gamma = angle
        raise
    return {
        "output": str(output), "bars_checked": len(frame.bars), "bars_adjusted": changed,
        "max_axis_error_deg": degrees(acos(max(-1, min(1, min_dot)))),
        "revit_columns": len(columns), "column_axes": columns,
        "cases": [structure.Cases.Get(i).Name for i in (1, 2)],
    }
