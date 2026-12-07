"""Comprueba encuentros de los miembros continuos en el modelo de cálculo.

Parámetros: source (JSON reconciliado), base (RTD de trabajo),
output (RTD nuevo para guardar el modelo de cálculo comprobado).
"""

import json
from pathlib import Path

from robot_mcp.revit_transfer import build_frame, intermediate_contacts


def run(model, params):
    source = json.loads(Path(params["source"]).read_text(encoding="utf-8-sig"))
    frame = build_frame(source)
    expected = intermediate_contacts(frame)
    output = Path(params["output"]).resolve()
    if output.suffix.lower() != ".rtd" or output.exists():
        raise ValueError(f"Se necesita una ruta RTD de destino nueva: {output}")
    base = Path(params["base"]).resolve(strict=True)
    project = model.robot.Project
    if not project.FileName or Path(project.FileName).resolve() != base:
        counts = [getattr(project.Structure, key).GetAll().Count for key in ("Nodes", "Bars", "Objects", "Cases")]
        if any(counts):
            raise RuntimeError(f"Robot tiene otro archivo activo: {project.FileName}")
        project.Open(str(base))
    structure = project.Structure
    if structure.Bars.GetAll().Count != len(frame.bars):
        raise RuntimeError("Robot tiene una cantidad de barras distinta a la importación.")
    engine = project.CalcEngine
    engine.UseStatusWindow = False
    generation = engine.GenerationParams
    generation.ToleranceAutomatic = False
    generation.ToleranceValue = 0.0001
    generation.GenerateNodes_DiagonalBars = False
    generation.GenerateNodes_VertHorizBars = True
    engine.GenerateModel()
    if not structure.IsCalcModelGenerated:
        raise RuntimeError("Robot no generó el modelo de cálculo.")
    absent = {}
    checked = 0
    for number, bar in enumerate(frame.bars, 1):
        native = structure.Bars.Get(number)
        if (native.StartNode, native.EndNode) != (bar.start, bar.end):
            raise RuntimeError(f"La barra continua {number} cambió sus extremos.")
        if number not in expected:
            continue
        elements = native.Elements
        connected = set()
        for i in range(1, elements.Count + 1):
            element = elements.Get(i)
            if element.IsCalc:
                connected.update([element.StartNode, element.EndNode])
        missing = sorted(set(expected[number]) - connected)
        if missing:
            absent[number] = missing
        checked += len(expected[number]) - len(missing)
    if absent:
        return {"saved": False, "geometric_bars": len(frame.bars), "contacts_verified": checked,
                "contacts_unconnected": absent}
    project.SaveAs(str(output))
    if not output.is_file() or output.stat().st_size == 0:
        raise RuntimeError(f"No se guardó {output}.")
    return {"saved": True, "output": str(output), "geometric_bars": len(frame.bars),
            "contacts_verified": checked, "members_with_contacts": len(expected)}
