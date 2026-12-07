"""Crea un RTD nuevo a partir de la extracción analítica y verifica la escritura.

Parámetros: source (JSON de Revit), output (RTD nuevo), tolerance_mm (0.1).
Requiere que Robot esté vacío. Agrega únicamente el caso de peso propio.
"""

from __future__ import annotations

import json
from math import dist, isclose
from pathlib import Path

from robot_mcp.enums import (
    I_BERV_STD,
    I_BERV_NONE,
    I_LT_BAR_MATERIAL,
    I_LT_BAR_RELEASE,
    I_LT_BAR_SECTION,
    I_LT_SUPPORT,
    I_MT_STEEL,
)
from robot_mcp.revit_transfer import build_frame
from robot_mcp.robot_axes import orient_bar

SECTIONS = {
    "W310X79": "W12X53",
    "W610X92": "W24X62",
    "W610X101": "W24X68",
    "W610X551": "W24X370",
    "W360X196": "W14X132",
    "W200X46.1": "W8X31",
    "L102X102X9.5": "L4X4X3/8",
    "2L102X102X9.5": "2L4X4X3/8",
}
SUPPORT_DOF = ("UX", "UY", "UZ", "RX", "RY", "RZ")
MATERIAL = "ASTM A992 - Galpon"


def _material(labels):
    label = labels.Create(I_LT_BAR_MATERIAL, MATERIAL)
    data = label.Data
    data.Type = I_MT_STEEL
    data.E = 2_100_000 * 98_066.5  # kgf/cm² en Pa, memoria del proyecto
    data.NU = 0.30
    data.LX = 12e-6
    data.RO = 7850.0 * 9.80665  # Robot lee peso específico en N/m³.
    data.RE = 3450 * 98_066.5
    data.RT = 4570 * 98_066.5
    labels.Store(label)


def _sections(labels, source_sections):
    for name in sorted(source_sections):
        label = labels.Create(I_LT_BAR_SECTION, name)
        data = label.Data
        if not data.LoadFromDBase2(SECTIONS[name], "AISC") or data.GetValue(0) <= 0:
            raise RuntimeError(f"No se pudo cargar la sección AISC {SECTIONS[name]} ({name}).")
        data.MaterialName = MATERIAL
        labels.Store(label)


def _release(labels, releases, names):
    if not any(releases):
        return None
    if releases not in names:
        name = "REV_R_" + "".join(str(int(value)) for value in releases)
        label = labels.Create(I_LT_BAR_RELEASE, name)
        data = label.Data
        for end_data, mask in ((data.StartNode, releases[:6]), (data.EndNode, releases[6:])):
            for dof, released in zip(SUPPORT_DOF, mask):
                setattr(end_data, dof, I_BERV_STD if released else I_BERV_NONE)
        labels.Store(label)
        names[releases] = name
    return names[releases]


def _supports(structure, frame):
    names = {}
    for number, restraint in frame.supports.items():
        if restraint not in names:
            name = "REV_A_" + "".join(str(int(value)) for value in restraint)
            label = structure.Labels.Create(I_LT_SUPPORT, name)
            data = label.Data
            for dof, fixed in zip(SUPPORT_DOF, restraint):
                setattr(data, dof, int(fixed))
            structure.Labels.Store(label)
            names[restraint] = name
        structure.Nodes.Get(number).SetLabel(I_LT_SUPPORT, names[restraint])
    return names


def _verify(structure, frame, gammas, supports):
    if structure.Bars.GetAll().Count != len(frame.bars):
        raise RuntimeError("Robot devolvió un número de barras distinto al generado.")
    if structure.Nodes.GetAll().Count != len(frame.nodes):
        raise RuntimeError("Robot devolvió un número de nudos distinto al generado.")
    for number, position in frame.nodes.items():
        node = structure.Nodes.Get(number)
        if dist(position, (node.X * 1000, node.Y * 1000, node.Z * 1000)) > 1e-5:
            raise RuntimeError(f"Coordenadas alteradas en nudo Robot {number}.")
        if number in frame.supports and node.GetLabelName(I_LT_SUPPORT) != supports[frame.supports[number]]:
            raise RuntimeError(f"Apoyo no asignado en nudo Robot {number}.")
    for number, segment in enumerate(frame.bars, 1):
        bar = structure.Bars.Get(number)
        if (bar.StartNode, bar.EndNode) != (segment.start, segment.end):
            raise RuntimeError(f"Conectividad alterada en barra Robot {number}.")
        if bar.GetLabelName(I_LT_BAR_SECTION) != segment.section:
            raise RuntimeError(f"Sección no asignada en barra Robot {number}.")
        if bar.GetLabelName(I_LT_BAR_MATERIAL) != MATERIAL:
            raise RuntimeError(f"Material no asignado en barra Robot {number}.")
        if not isclose(bar.Gamma, gammas[number], abs_tol=1e-7):
            raise RuntimeError(f"Giro incorrecto en barra Robot {number}.")
        if any(segment.releases):
            release = bar.GetLabel(I_LT_BAR_RELEASE).Data
            actual = tuple(
                getattr(end_data, dof) == I_BERV_STD
                for end_data in (release.StartNode, release.EndNode)
                for dof in SUPPORT_DOF
            )
            if actual != segment.releases:
                raise RuntimeError(f"Liberaciones incorrectas en barra Robot {number}: {actual}.")


def run(model, params):
    source_path = Path(params["source"]).resolve(strict=True)
    output = Path(params["output"]).resolve()
    if output.suffix.lower() != ".rtd" or output.exists():
        raise ValueError(f"El archivo Robot debe ser un RTD nuevo: {output}")
    source = json.loads(source_path.read_text(encoding="utf-8-sig"))
    frame = build_frame(source, float(params.get("tolerance_mm", 0.1)))
    source_sections = {bar.section for bar in frame.bars}
    if source_sections - SECTIONS.keys():
        raise ValueError(f"Secciones sin correspondencia: {source_sections - SECTIONS.keys()}.")
    if {bar.material for bar in frame.bars} != {"Steel ASTM A992"}:
        raise ValueError("El origen tiene materiales sin correspondencia.")

    project = model.robot.Project
    counts = {
        kind: getattr(project.Structure, kind).GetAll().Count
        for kind in ("Nodes", "Bars", "Objects", "Cases")
    }
    previous_path = params.get("previous_generated_RTD")
    current_name = project.FileName
    replace_known = previous_path and current_name and Path(current_name).resolve() == Path(previous_path).resolve()
    if any(counts.values()) and not replace_known:
        raise RuntimeError(f"El proyecto de Robot tiene contenido: {counts}.")
    model.new_frame_3d()
    structure = project.Structure
    _material(structure.Labels)
    _sections(structure.Labels, source_sections)
    for number, point in frame.nodes.items():
        model.node(number, *(value / 1000 for value in point))
    releases = {}
    gammas = {}
    mapping = {}
    for number, segment in enumerate(frame.bars, 1):
        model.bar(number, segment.start, segment.end)
        bar = structure.Bars.Get(number)
        bar.SetLabel(I_LT_BAR_SECTION, segment.section)
        bar.SetLabel(I_LT_BAR_MATERIAL, MATERIAL)
        orient_bar(bar, segment.local_z)
        gammas[number] = bar.Gamma
        release_name = _release(structure.Labels, segment.releases, releases)
        if release_name:
            bar.SetLabel(I_LT_BAR_RELEASE, release_name)
        mapping.setdefault(segment.source_id, []).append(number)
    supports = _supports(structure, frame)
    model.self_weight(1, "CP_PP")
    _verify(structure, frame, gammas, supports)
    project.SaveAs(str(output))
    if not output.is_file() or output.stat().st_size == 0:
        raise RuntimeError(f"El guardado de Robot no produjo el archivo {output}.")
    return {
        "output": str(output), "source": source["model"], "revit_bars": len(source["bars"]),
        "robot_bars": len(frame.bars), "robot_nodes": len(frame.nodes),
        "supports": len(frame.supports), "materials": [MATERIAL],
        "sections": {key: SECTIONS[key] for key in sorted(source_sections)},
        "cases": ["CP_PP"], "revit_to_robot": mapping,
    }
