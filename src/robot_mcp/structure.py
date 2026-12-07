"""Lectura y alta de barras en el proyecto que Robot ya tiene abierto.

Coordenadas en milímetros, una operación COM
por alta, y la respuesta devuelve los números de objeto para la siguiente llamada.
"""

from __future__ import annotations

import logging

import win32com.client

from robot_mcp.enums import I_LT_BAR_SECTION, I_UT_STRUCTURE_DIMENSION
from robot_mcp.model import connected_robot
from robot_mcp.session import run_on_robot_thread
from robot_mcp.units import mm_per_project_unit, mm_to_project, project_to_mm

logger = logging.getLogger("robot_mcp")

_NOT_OPEN = "Robot no está abierto. Ábrelo con un proyecto antes de modelar."


def _com_text(exc: BaseException) -> str:
    excepinfo = getattr(exc, "excepinfo", None)
    if excepinfo and len(excepinfo) > 2 and excepinfo[2]:
        return str(excepinfo[2])
    return str(exc)


def _attach():
    robot = connected_robot()
    if robot is not None:
        try:
            robot.Project.IsActive
        except Exception:  # noqa: BLE001 - intentar ROT si la referencia caducó
            pass
        else:
            return robot
    try:
        return win32com.client.GetActiveObject("Robot.Application")
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(_NOT_OPEN) from exc


def _unit_name(robot: object) -> tuple[str, float | None]:
    units = robot.Project.Preferences.Units  # type: ignore[attr-defined]
    name = str(units.Get(I_UT_STRUCTURE_DIMENSION).Name)
    try:
        coeff = float(units.GetCoeff(I_UT_STRUCTURE_DIMENSION))
    except Exception:  # noqa: BLE001
        coeff = None
    return name, coeff


def _guard(function):
    try:
        return run_on_robot_thread(function)
    except Exception as exc:  # noqa: BLE001
        logger.exception("Fallo de estructura")
        message = _NOT_OPEN if _NOT_OPEN in str(exc) else _com_text(exc)
        return {
            "ok": False,
            "error": message,
            "next_step": _NOT_OPEN if "no está abierto" in message else "Revisa el proyecto abierto en Robot.",
        }


def read_units() -> dict:
    def work() -> dict:
        robot = _attach()
        name, coeff = _unit_name(robot)
        factor = mm_per_project_unit(name)
        return {
            "ok": True,
            "length_unit": name,
            "coefficient": coeff,
            "millimeters_per_unit": factor,
            "accepts_millimeters": factor is not None,
        }

    return _guard(work)


def _scan(server, limit: int, offset: int, read) -> dict:
    last = int(server.FreeNumber) - 1
    skipped = 0
    items = []
    total = 0
    for number in range(1, max(last, 0) + 1):
        if not server.Exist(number):
            continue
        total += 1
        if skipped < offset:
            skipped += 1
            continue
        if len(items) < limit:
            items.append(read(server.Get(number), number))
    return {
        "total": total,
        "count": len(items),
        "offset": offset,
        "has_more": offset + len(items) < total,
        "next_offset": offset + len(items) if offset + len(items) < total else None,
        "items": items,
    }


def read_structure(limit: int, offset: int) -> dict:
    def work() -> dict:
        robot = _attach()
        name, _coeff = _unit_name(robot)
        structure = robot.Project.Structure

        def node_row(node, number: int) -> dict:
            return {
                "id": number,
                "x_mm": project_to_mm(float(node.X), name),
                "y_mm": project_to_mm(float(node.Y), name),
                "z_mm": project_to_mm(float(node.Z), name),
            }

        def bar_row(bar, number: int) -> dict:
            return {
                "id": number,
                "start_node": int(bar.StartNode),
                "end_node": int(bar.EndNode),
                "length_mm": project_to_mm(float(bar.Length), name),
            }

        return {
            "ok": True,
            "length_unit": name,
            "nodes": _scan(structure.Nodes, limit, offset, node_row),
            "bars": _scan(structure.Bars, limit, offset, bar_row),
        }

    return _guard(work)


def create_bar(
    start: tuple[float, float, float],
    end: tuple[float, float, float],
    section_name: str | None,
) -> dict:
    def work() -> dict:
        robot = _attach()
        name, _coeff = _unit_name(robot)
        structure = robot.Project.Structure
        if section_name and not structure.Labels.Exist(I_LT_BAR_SECTION, section_name):
            return {
                "ok": False,
                "error": f"No existe la sección {section_name!r} en el proyecto.",
                "next_step": "Crea o elige una etiqueta I_LT_BAR_SECTION que ya esté guardada.",
            }
        sx, sy, sz = (mm_to_project(value, name) for value in start)
        ex, ey, ez = (mm_to_project(value, name) for value in end)
        structure.BeginMultiOperation()
        try:
            start_id = _node_at(structure, sx, sy, sz)
            end_id = _node_at(structure, ex, ey, ez)
            bar_id = int(structure.Bars.FreeNumber)
            structure.Bars.Create(bar_id, start_id, end_id)
            if section_name:
                structure.Bars.Get(bar_id).SetLabel(I_LT_BAR_SECTION, section_name)
        finally:
            structure.EndMultiOperation()
        bar = structure.Bars.Get(bar_id)
        return {
            "ok": True,
            "length_unit": name,
            "bar": {
                "id": bar_id,
                "start_node": int(bar.StartNode),
                "end_node": int(bar.EndNode),
                "length_mm": project_to_mm(float(bar.Length), name),
                "section": section_name,
            },
        }

    return _guard(work)


def _node_at(structure, x: float, y: float, z: float) -> int:
    nodes = structure.Nodes
    try:
        found = int(nodes.FindXYZ(x, y, z))
    except Exception:  # noqa: BLE001
        found = 0
    if found > 0 and nodes.Exist(found):
        return found
    number = int(nodes.FreeNumber)
    nodes.Create(number, x, y, z)
    return number
