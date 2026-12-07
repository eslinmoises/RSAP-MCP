"""Aplica excentricidades Revit verificadas sin cambiar los nudos de Robot.

Parámetros: source (JSON analítico), physical (JSON de ejes y desfases),
base (RTD de trabajo), output (archivo nuevo).
"""

import json
from math import dist
from pathlib import Path

from robot_mcp.enums import I_GCS_GLOBAL, I_LT_BAR_OFFSET
from robot_mcp.revit_offsets import matched_offsets
from robot_mcp.revit_transfer import build_frame


def _read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def run(model, params):
    source = _read(params["source"])
    physical = _read(params["physical"])
    if source["model"] != physical["model"]:
        raise ValueError("Los ejes y los offsets provienen de documentos Revit distintos.")
    offsets, skipped = matched_offsets(source["bars"], physical["items"])
    if not offsets:
        raise ValueError("No hay ejes compatibles para asignar excentricidades.")
    base = Path(params["base"]).resolve(strict=True)
    output = Path(params["output"]).resolve()
    if output.suffix.lower() != ".rtd" or output.exists():
        raise ValueError(f"Se necesita una ruta RTD de destino nueva: {output}")
    frame = build_frame(source)
    project = model.robot.Project
    if not project.FileName or Path(project.FileName).resolve() != base:
        counts = [getattr(project.Structure, key).GetAll().Count for key in ("Nodes", "Bars", "Objects", "Cases")]
        if any(counts):
            raise RuntimeError(f"Robot tiene otro archivo activo: {project.FileName}")
        project.Open(str(base))
    structure = project.Structure
    if structure.Bars.GetAll().Count != len(frame.bars):
        raise RuntimeError("Robot tiene una cantidad de barras distinta a la importación.")
    assigned = {}
    named_offsets = {}
    try:
        for number, segment in enumerate(frame.bars, 1):
            if segment.source_id not in offsets:
                continue
            bar = structure.Bars.Get(number)
            if (bar.StartNode, bar.EndNode) != (segment.start, segment.end) or bar.HasLabel(I_LT_BAR_OFFSET):
                raise RuntimeError(f"La barra {number} no coincide con el estado inicial de Robot.")
            shift = tuple(round(v / 1000, 9) for v in offsets[segment.source_id])
            if shift not in named_offsets:
                name = f"REV_ECC_{len(named_offsets)+1:02}"
                label = structure.Labels.Create(I_LT_BAR_OFFSET, name)
                data = label.Data
                data.CoordinateSystem = I_GCS_GLOBAL
                for end in (data.Start, data.End):
                    end.UX, end.UY, end.UZ = shift
                structure.Labels.Store(label)
                named_offsets[shift] = name
            bar.SetOffset(named_offsets[shift], False)
            assigned[number] = shift
            data = bar.GetLabel(I_LT_BAR_OFFSET).Data
            if data.CoordinateSystem != I_GCS_GLOBAL or any(
                dist(shift, (end.UX, end.UY, end.UZ)) > 1e-8 for end in (data.Start, data.End)
            ):
                raise RuntimeError(f"Robot devolvió un offset distinto en barra {number}.")
        for number, point in frame.nodes.items():
            node = structure.Nodes.Get(number)
            if dist(point, (node.X * 1000, node.Y * 1000, node.Z * 1000)) > 1e-5:
                raise RuntimeError(f"La asignación de offsets movió el nudo {number}.")
        project.SaveAs(str(output))
        if not output.is_file() or output.stat().st_size == 0:
            raise RuntimeError(f"No se guardó {output}.")
    except Exception:
        for number in assigned:
            structure.Bars.Get(number).RemoveLabel(I_LT_BAR_OFFSET)
        raise
    linked = {bar["physical"] for bar in source["bars"]}
    return {
        "output": str(output), "revit_axes": len(offsets), "robot_bars_with_offsets": len(assigned),
        "global_offsets_m": {name: shift for shift, name in named_offsets.items()}, "skipped": skipped,
        "unassociated_revit_physical": [item["id"] for item in physical["items"] if item["id"] not in linked],
    }
