"""Reescribe liberaciones de una importación previa y guarda una copia RTD nueva.

Parámetros: source (JSON Revit), base (RTD activo), output (archivo nuevo).
"""

import json
from pathlib import Path

from robot_mcp.enums import I_BERV_NONE, I_BERV_STD, I_LT_BAR_RELEASE
from robot_mcp.revit_transfer import build_frame

DOF = ("UX", "UY", "UZ", "RX", "RY", "RZ")


def _read(label):
    data = label.Data
    return tuple(getattr(end, dof) for end in (data.StartNode, data.EndNode) for dof in DOF)


def _write(labels, label, values):
    data = label.Data
    for end, mask in ((data.StartNode, values[:6]), (data.EndNode, values[6:])):
        for dof, value in zip(DOF, mask):
            setattr(end, dof, value)
    labels.Store(label)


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
        raise RuntimeError("El RTD tiene una cantidad de barras distinta a la importación.")
    labels = structure.Labels
    expected = {}
    assignments = {}
    for number, segment in enumerate(frame.bars, 1):
        bar = structure.Bars.Get(number)
        if (bar.StartNode, bar.EndNode) != (segment.start, segment.end):
            raise RuntimeError(f"Conectividad distinta en barra {number}.")
        name = "REV_R_" + "".join(str(int(value)) for value in segment.releases)
        if any(segment.releases):
            if bar.GetLabelName(I_LT_BAR_RELEASE) != name:
                raise RuntimeError(f"Liberación distinta a la importación en barra {number}.")
            assignments[number] = name
            expected[name] = tuple(I_BERV_STD if free else I_BERV_NONE for free in segment.releases)
        elif bar.HasLabel(I_LT_BAR_RELEASE):
            raise RuntimeError(f"Etiqueta de liberación inesperada en barra {number}.")
    if not expected:
        raise RuntimeError("La importación no contiene etiquetas de liberación.")
    previous = {name: _read(labels.Get(I_LT_BAR_RELEASE, name)) for name in expected}
    try:
        for name, mask in expected.items():
            _write(labels, labels.Get(I_LT_BAR_RELEASE, name), mask)
        for number, name in assignments.items():
            actual = _read(structure.Bars.Get(number).GetLabel(I_LT_BAR_RELEASE))
            if actual != expected[name]:
                raise RuntimeError(f"Liberación incorrecta al releer la barra {number}: {actual}")
        project.SaveAs(str(output))
        if not output.is_file() or output.stat().st_size == 0:
            raise RuntimeError(f"No se guardó {output}.")
    except Exception:
        for name, values in previous.items():
            _write(labels, labels.Get(I_LT_BAR_RELEASE, name), values)
        raise
    return {
        "output": str(output), "bars_checked": len(frame.bars),
        "bars_with_releases": len(assignments), "label_masks": expected,
        "cases": [structure.Cases.Get(i).Name for i in (1, 2)],
    }
