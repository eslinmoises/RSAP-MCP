"""Añade cartelas de sección cortada a los extremos, sin dividir los dinteles.

Parámetros: source (JSON reconciliado), positions (extremos por unión),
base (RTD de trabajo), output (archivo nuevo), dimensions (m por tipo).
"""

import json
from math import isclose, isfinite
from pathlib import Path

from robot_mcp.enums import I_BEBDV_HEIGHT, I_BEBDV_LENGTH, I_BEBT_SECTION, I_LT_BAREND_BRACKET, I_LT_BAR_SECTION
from robot_mcp.revit_transfer import build_frame, intermediate_contacts


def _read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def _check_connections(structure, frame):
    for number, expected in intermediate_contacts(frame).items():
        members = structure.Bars.Get(number).Elements
        calculated_nodes = set()
        for i in range(1, members.Count + 1):
            element = members.Get(i)
            if element.IsCalc:
                calculated_nodes.update((element.StartNode, element.EndNode))
        if not set(expected).issubset(calculated_nodes):
            raise RuntimeError(f"Se perdió un encuentro intermedio en la barra {number}.")


def run(model, params):
    source = _read(params["source"])
    positions = _read(params["positions"])
    if source["model"] != positions["document"] or positions["bracket_shape"] != "same_section":
        raise ValueError("La lista de cartelas no corresponde a esta extracción.")
    base = Path(params["base"]).resolve(strict=True)
    output = Path(params["output"]).resolve()
    if output.suffix.lower() != ".rtd" or output.exists():
        raise ValueError(f"Se necesita una ruta RTD de destino nueva: {output}")
    frame = build_frame(source)
    project = model.robot.Project
    active = Path(project.FileName).resolve() if project.FileName else None
    if active != base:
        counts = [getattr(project.Structure, key).GetAll().Count for key in ("Nodes", "Bars", "Objects", "Cases")]
        if any(counts):
            raise RuntimeError(f"Robot tiene otro archivo activo: {project.FileName}")
        project.Open(str(base))
    structure = project.Structure
    if structure.Bars.GetAll().Count != len(frame.bars):
        raise RuntimeError("Robot tiene una cantidad de barras distinta a la importación.")

    planned = {}
    dimensions = {}
    occupied_length = {}
    for target in positions["ends"]:
        number, side, category = target["robot_bar"], target["end"], target["type"]
        if category not in params["dimensions"]:
            continue
        if number < 1 or number > len(frame.bars) or side not in ("start", "end") or (number, side) in planned:
            raise ValueError(f"Extremo inválido o duplicado: {target}.")
        segment = frame.bars[number - 1]
        bar = structure.Bars.Get(number)
        if (segment.source_id != target["revit_analytical_member"] or
                (bar.StartNode, bar.EndNode) != (segment.start, segment.end) or
                bar.GetLabelName(I_LT_BAR_SECTION) != target["section"]):
            raise ValueError(f"La barra {number} no coincide con la unión Revit {target['revit_connection']}.")
        end = bar.Start if side == "start" else bar.End
        if end.HasLabel(I_LT_BAREND_BRACKET):
            raise ValueError(f"La barra {number} ya tiene una cartela en {side}.")
        data = params["dimensions"][category]
        length, height = float(data["length_m"]), float(data["height_m"])
        if not all(isfinite(x) and x > 0 for x in (length, height)):
            raise ValueError(f"Dimensiones inválidas para la cartela {category}.")
        occupied_length[number] = occupied_length.get(number, 0) + length
        if occupied_length[number] >= bar.Length:
            raise ValueError(f"Las cartelas ocuparían toda la barra {number}.")
        dimensions[category] = length, height
        planned[number, side] = category
    if not planned:
        raise ValueError("No hay extremos con cartelas definidas.")

    labels = structure.Labels
    assignments = {}
    try:
        for category, (length, height) in dimensions.items():
            name = f"REV_HAUNCH_{category}_{length:g}x{height:g}m"
            label = labels.Create(I_LT_BAREND_BRACKET, name)
            data = label.Data
            data.Type = I_BEBT_SECTION
            data.SetValue(I_BEBDV_LENGTH, length, False)
            data.SetValue(I_BEBDV_HEIGHT, height, False)
            labels.Store(label)
            assignments[category] = name
        applied = []
        for (number, side), category in planned.items():
            bar = structure.Bars.Get(number)
            end = bar.Start if side == "start" else bar.End
            name = assignments[category]
            end.SetLabel(I_LT_BAREND_BRACKET, name)
            applied.append((number, side))
            stored = end.GetLabel(I_LT_BAREND_BRACKET).Data
            length, height = dimensions[category]
            if (stored.Type != I_BEBT_SECTION or stored.IsValueRelative(I_BEBDV_LENGTH)
                    or stored.IsValueRelative(I_BEBDV_HEIGHT)
                    or not isclose(stored.GetValue(I_BEBDV_LENGTH), length, abs_tol=1e-8)
                    or not isclose(stored.GetValue(I_BEBDV_HEIGHT), height, abs_tol=1e-8)):
                raise RuntimeError(f"La cartela no se conservó correctamente en barra {number}, {side}.")
        engine = project.CalcEngine
        engine.UseStatusWindow = False
        engine.GenerateModel()
        if not structure.IsCalcModelGenerated or structure.Bars.GetAll().Count != len(frame.bars):
            raise RuntimeError("El modelo de cálculo no conserva los miembros continuos.")
        _check_connections(structure, frame)
        if not engine.Calculate():
            raise RuntimeError("Robot no pudo calcular los casos de gravedad con las cartelas.")
        reactions = structure.Results.Nodes.Reactions
        totals = {case: sum(reactions.Value(node, case).FZ for node in frame.supports) / 1000 for case in (1, 2)}
        project.SaveAs(str(output))
        if not output.is_file() or output.stat().st_size == 0:
            raise RuntimeError(f"No se guardó {output}.")
    except Exception:
        for number, side in locals().get("applied", []):
            bar = structure.Bars.Get(number)
            end = bar.Start if side == "start" else bar.End
            end.RemoveLabel(I_LT_BAREND_BRACKET)
        raise
    return {
        "output": str(output), "bar_count": len(frame.bars), "cartelas": len(planned),
        "dimensions_m": dimensions, "labels": assignments, "reaction_fz_kN": totals,
        "ends": [{"bar": n, "end": side, "type": category} for (n, side), category in planned.items()],
    }
