"""Operaciones del caso guía. Esas coordenadas van en la unidad del proyecto nuevo.

Las herramientas de estructura hablan en milímetros y convierten aparte.
"""

from __future__ import annotations

import win32com.client

from robot_mcp.enums import (
    I_BSCDV_BEAM_B,
    I_BSCDV_BEAM_H,
    I_BSST_CONCR_BEAM_RECT,
    I_CAT_STATIC_LINEAR,
    I_CN_PERMANENT,
    I_DRV_ENTIRE_STRUCTURE,
    I_DRV_Z,
    I_LRT_DEAD,
    I_LT_BAR_SECTION,
    I_LT_SUPPORT,
    I_PT_FRAME_2D,
    I_PT_FRAME_3D,
)


class RobotModel:
    def __init__(self, robot: object, *, allow_new_project: bool) -> None:
        self.robot = robot
        self.allow_new_project = allow_new_project
        self.created_project = False

    def new_frame_2d(self) -> None:
        self._new_project(I_PT_FRAME_2D)

    def new_frame_3d(self) -> None:
        self._new_project(I_PT_FRAME_3D)

    def _new_project(self, project_type: int) -> None:
        if not self.allow_new_project:
            raise RuntimeError(
                "Project.New sustituye el proyecto abierto. "
                "Repite la llamada con allow_new_project=true."
            )
        self.robot.Project.New(project_type)  # type: ignore[attr-defined]
        self.created_project = True

    def node(self, number: int, x: float, y: float, z: float) -> None:
        self.robot.Project.Structure.Nodes.Create(number, x, y, z)  # type: ignore[attr-defined]

    def bar(self, number: int, start: int, end: int) -> None:
        self.robot.Project.Structure.Bars.Create(number, start, end)  # type: ignore[attr-defined]

    def pinned_supports(self, name: str, node_ids: list[int]) -> None:
        structure = self.robot.Project.Structure  # type: ignore[attr-defined]
        label = structure.Labels.Create(I_LT_SUPPORT, name)
        data = label.Data
        data.UX = 1
        data.UY = 1
        data.UZ = 1
        data.RX = 0
        data.RY = 0
        data.RZ = 0
        structure.Labels.Store(label)
        for node_id in node_ids:
            structure.Nodes.Get(node_id).SetLabel(I_LT_SUPPORT, name)

    def concrete_rect_section(
        self, name: str, width: float, height: float, bar_ids: list[int]
    ) -> None:
        structure = self.robot.Project.Structure  # type: ignore[attr-defined]
        label = structure.Labels.Create(I_LT_BAR_SECTION, name)
        data = label.Data
        data.ShapeType = I_BSST_CONCR_BEAM_RECT
        concrete = data.Concrete
        concrete.SetValue(I_BSCDV_BEAM_B, width)
        concrete.SetValue(I_BSCDV_BEAM_H, height)
        data.CalcNonstdGeometry()
        structure.Labels.Store(label)
        for bar_id in bar_ids:
            structure.Bars.Get(bar_id).SetLabel(I_LT_BAR_SECTION, name)

    def self_weight(self, case_number: int, name: str = "SW") -> None:
        structure = self.robot.Project.Structure  # type: ignore[attr-defined]
        case = structure.Cases.CreateSimple(
            case_number, name, I_CN_PERMANENT, I_CAT_STATIC_LINEAR
        )
        case.Records.New(I_LRT_DEAD)
        record = case.Records.Get(1)
        record.SetValue(I_DRV_Z, -1)
        record.SetValue(I_DRV_ENTIRE_STRUCTURE, True)

    def calculate(self) -> bool:
        return bool(self.robot.Project.CalcEngine.Calculate())  # type: ignore[attr-defined]

    def bar_moment_y(self, bar_id: int, case_id: int, position: float) -> float:
        forces = self.robot.Project.Structure.Results.Bars.Forces  # type: ignore[attr-defined]
        return float(forces.Value(bar_id, case_id, position).MY)

    def state(self) -> dict:
        project = self.robot.Project  # type: ignore[attr-defined]
        version = ""
        for attribute in ("ProgramVersion", "Version"):
            try:
                value = getattr(self.robot, attribute)
            except Exception:  # noqa: BLE001
                continue
            if value:
                version = str(value)
                break
        return {
            "application_open": True,
            "visible": bool(self.robot.Visible),  # type: ignore[attr-defined]
            "interactive": bool(self.robot.Interactive),  # type: ignore[attr-defined]
            "project_is_active": bool(project.IsActive),
            "project_file_name": str(project.FileName or ""),
            "program_version": version,
        }


_robot = None


def connected_robot():
    """Referencia ya adquirida en el hilo STA, sin iniciar otra aplicación."""
    return _robot


def connect() -> object:
    global _robot
    robot = win32com.client.Dispatch("Robot.Application")
    robot.Visible = True
    robot.Interactive = False
    _robot = robot
    return robot
