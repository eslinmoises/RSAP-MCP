"""Añade ejes cartesianos y niveles Revit a un RTD nuevo.

Parámetros: source (JSON de ejes y niveles), base (archivo RTD), output (nuevo RTD).
"""

import json
from math import isclose
from pathlib import Path


def _read_navigation(source):
    axes = {"X": [], "Y": [], "Z": []}
    for grid in source["grids"]:
        a, b = grid["start_mm"], grid["end_mm"]
        fixed = [axis for axis in ("x", "y") if isclose(a[axis], b[axis], abs_tol=0.1)]
        if grid["is_curved"] or len(fixed) != 1:
            raise ValueError(f"No se puede representar el eje {grid['name']} en la rejilla cartesiana.")
        axis = fixed[0]
        axes[axis.upper()].append((a[axis] / 1000, grid["name"]))
    axes["Z"] = [(level["elevation_mm"] / 1000, level["name"]) for level in source["levels"]]
    for axis, items in axes.items():
        if len(items) < 2:
            raise ValueError(f"No hay suficientes datos para el eje {axis}.")
        items.sort()
        if len({pos for pos, _ in items}) != len(items):
            raise ValueError(f"El eje {axis} contiene posiciones duplicadas.")
    return axes


def run(model, params):
    source = json.loads(Path(params["source"]).read_text(encoding="utf-8-sig"))
    axes = _read_navigation(source)
    base = Path(params["base"]).resolve(strict=True)
    output = Path(params["output"]).resolve()
    if output.suffix.lower() != ".rtd" or output.exists():
        raise ValueError(f"Se necesita una ruta RTD de destino nueva: {output}")
    project = model.robot.Project
    active = Path(project.FileName).resolve() if project.FileName else None
    if active != base:
        counts = [getattr(project.Structure, key).GetAll().Count for key in ("Nodes", "Bars", "Objects", "Cases")]
        if any(counts):
            raise RuntimeError(f"Robot tiene otro archivo activo: {project.FileName}")
        project.Open(str(base))
    structure = project.Structure
    points = {}
    for i in range(1, structure.Nodes.GetAll().Count + 1):
        node = structure.Nodes.GetAll().Get(i)
        points[node.Number] = (node.X, node.Y, node.Z)
    bars_before = structure.Bars.GetAll().Count
    cases_before = structure.Cases.GetAll().Count
    manager = project.AxisMngr
    grid_name = "Ejes y niveles Revit"
    if any(manager.Get(i).Name == grid_name for i in range(1, manager.Count + 1)):
        raise ValueError(f"La rejilla '{grid_name}' ya existe.")

    grid = manager.Create(1, grid_name)  # I_SAGT_CARTESIAN
    for axis, items in axes.items():
        sequence = getattr(grid, axis)
        sequence.StartPosition = items[0][0]
        for (start, _), (stop, _) in zip(items, items[1:]):
            sequence.AddSequence(stop - start, 1)
        if sequence.AxisCount != len(items):
            raise RuntimeError(f"Robot generó {sequence.AxisCount} líneas en {axis}, se esperaban {len(items)}.")
        sequence.SetLabelFormat(4, "", False)  # I_SALT_DEFINE
        for i, (_, name) in enumerate(items, 1):
            sequence.SetAxisLabel(i, name)
    grid.IncludeStoreysInZ = False
    grid.Save()
    index = manager.FindByName(grid_name)
    manager.Activate(index, True)
    saved = manager.Get(index)

    for axis, items in axes.items():
        sequence = getattr(saved, axis)
        for i, (coordinate, name) in enumerate(items, 1):
            values = sequence.GetAxis(i)
            label, position = values[-3:-1]
            if label != name or not isclose(position, coordinate, abs_tol=1e-8):
                raise RuntimeError(f"Robot devolvió para {axis}/{i} {values}, esperaba {name} en {coordinate}.")
    storeys = structure.Storeys
    if storeys.Count:
        raise RuntimeError("Robot ya tiene plantas definidas y requieren una reconciliación explícita.")
    storeys.BaseLevel = axes["Z"][0][0]
    for coordinate, name in axes["Z"][1:]:
        storeys.Create2(name, coordinate)
    if storeys.Count != len(axes["Z"]) - 1:
        raise RuntimeError("No se crearon todas las plantas de navegación.")
    for i, (coordinate, name) in enumerate(axes["Z"][1:], 1):
        storey = storeys.Get(i)
        if storey.Name != name or not isclose(storey.TopLevel, coordinate, abs_tol=1e-8):
            raise RuntimeError(f"Robot devolvió una planta distinta a {name} en {coordinate}.")
    for number, old in points.items():
        node = structure.Nodes.Get(number)
        if (node.X, node.Y, node.Z) != old:
            raise RuntimeError(f"Los niveles desplazaron el nudo {number}.")
    if structure.Bars.GetAll().Count != bars_before or structure.Cases.GetAll().Count != cases_before:
        raise RuntimeError("Cambió el inventario de barras o casos.")
    project.SaveAs(str(output))
    if not output.is_file() or output.stat().st_size == 0:
        raise RuntimeError(f"No se guardó {output}.")
    return {"output": str(output), "grid": grid_name, "axes_m": axes, "storeys": storeys.Count,
            "bars_unchanged": bars_before, "cases_unchanged": cases_before}
