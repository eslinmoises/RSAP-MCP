"""Modela correas PFC simplemente apoyadas, por vano entre nudos IFC."""

import json
import runpy
from math import dist, isclose
from pathlib import Path

from robot_mcp.enums import I_BERV_NONE, I_BERV_STD, I_LT_BAR_MATERIAL, I_LT_BAR_RELEASE, I_LT_BAR_SECTION
from robot_mcp.purlin_supports import plan_main_purlins
from robot_mcp.revit_transfer import build_frame
from robot_mcp.robot_axes import orient_bar

PFC = "PFC 200x75x23"
STEEL = "ASTM A992 - Galpon"
RELEASE = "PFC simple My Mz"
LINK = "PFC asiento traslacional con retencion de vuelco"
I_LT_NODE_RIGID_LINK = 15
DOF = ("UX", "UY", "UZ", "RX", "RY", "RZ")
START_MASK = (False, False, False, False, True, True)
END_MASK = (False, False, False, True, True, True)


def _read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def _label_section(project):
    catalogues = project.Preferences.SectionsActive
    if catalogues.Find("AUS") <= 0:
        catalogues.Add("AUS")
    labels = project.Structure.Labels
    label = labels.Create(I_LT_BAR_SECTION, PFC)
    data = label.Data
    if not data.LoadFromDBase2("200 PFC", "AUS"):
        raise RuntimeError("Robot no pudo cargar el perfil geométrico del catálogo AUS.")
    if data.ShapeType != 37 or not isclose(data.GetValue(0), 0.00292, abs_tol=1e-8):
        raise RuntimeError(f"El perfil AUS cargado no coincide con PFC 200: {data.Name}.")
    catalogue_name = data.Name
    data.MaterialName = STEEL
    labels.Store(label)
    return catalogue_name


def _label_releases(labels):
    label = labels.Create(I_LT_BAR_RELEASE, RELEASE)
    for data, mask in ((label.Data.StartNode, START_MASK), (label.Data.EndNode, END_MASK)):
        for dof, released in zip(DOF, mask):
            setattr(data, dof, I_BERV_STD if released else I_BERV_NONE)
    labels.Store(label)


def _label_link(labels):
    label = labels.Create(I_LT_NODE_RIGID_LINK, LINK)
    data = label.Data
    data.UX, data.UY, data.UZ = 1, 1, 1
    # X es longitudinal y paralelo a las correas. Se retiene el vuelco en
    # el inicio de cada vano; la liberación RX del extremo mantiene el otro libre.
    data.RX, data.RY, data.RZ = 1, 0, 0
    labels.Store(label)


def run(model, params):
    frame = build_frame(_read(params["source"]))
    purlins = plan_main_purlins(_read(params["source"]), _read(params["ifc_purlins"]))
    base = Path(params["base"]).resolve(strict=True)
    predecessor = Path(params["previous_generated"]).resolve(strict=True)
    output = Path(params["output"]).resolve()
    if output.suffix.lower() != ".rtd" or output.exists():
        raise ValueError(f"Se necesita una ruta RTD de destino nueva: {output}")
    project = model.robot.Project
    active = Path(project.FileName).resolve() if project.FileName else None
    if active != base:
        if active != predecessor:
            raise RuntimeError(f"Robot tiene otro archivo activo: {project.FileName}")
        project.Open(str(base))
    structure = project.Structure
    if structure.Bars.GetAll().Count != len(frame.bars):
        raise RuntimeError("El RTD de partida ya incluye otras correas.")
    for i, member in enumerate(frame.bars, 1):
        bar = structure.Bars.Get(i)
        if (bar.StartNode, bar.EndNode) != (member.start, member.end):
            raise RuntimeError(f"La barra existente {i} no coincide con la base verificada.")

    section_name = _label_section(project)
    _label_releases(structure.Labels)
    _label_link(structure.Labels)
    ensure_node = runpy.run_path(str(Path(__file__).with_name("apply_ifc_purlins.py")))["_ensure_node"]
    nodes = dict(frame.nodes)
    created_nodes, created_bars, linked_masters = [], [], []
    master_slaves, sections, mapping = {}, {}, {}
    links = structure.Nodes.RigidLinks
    try:
        for purlin in purlins:
            seats = []
            reverse = purlin.end_mm[0] < purlin.start_mm[0]
            pairs = sorted(purlin.supports_mm, key=lambda pair: pair[0][0], reverse=reverse)
            for primary, secondary in pairs:
                master = ensure_node(model, structure, nodes, primary, created_nodes)
                slave = ensure_node(model, structure, nodes, secondary, created_nodes)
                if master == slave:
                    raise RuntimeError(f"Falta excentricidad en la correa IFC {purlin.guid}.")
                master_slaves.setdefault(master, set()).add(slave)
                seats.append(slave)
            for a, b in zip(seats, seats[1:]):
                number = structure.Bars.FreeNumber
                model.bar(number, a, b)
                created_bars.append(number)
                sections[number] = purlin.local_z
                mapping.setdefault(purlin.guid, []).append({
                    "bar": number, "start_x_m": nodes[a][0] / 1000, "end_x_m": nodes[b][0] / 1000,
                })
        for number, local_z in sections.items():
            bar = structure.Bars.Get(number)
            bar.SetLabel(I_LT_BAR_SECTION, PFC)
            bar.SetLabel(I_LT_BAR_MATERIAL, STEEL)
            bar.SetLabel(I_LT_BAR_RELEASE, RELEASE)
            orient_bar(bar, local_z)
        for master, slaves in master_slaves.items():
            selection = " ".join(map(str, sorted(slaves)))
            if links.FindMaster(master) > 0 or not links.Set(master, selection, LINK):
                raise RuntimeError(f"Robot no pudo asignar la excentricidad de apoyo en nudo {master}.")
            linked_masters.append(master)
        engine = project.CalcEngine
        engine.UseStatusWindow = False
        engine.GenerateModel()
        if not structure.IsCalcModelGenerated or structure.Bars.GetAll().Count != len(frame.bars) + len(created_bars):
            raise RuntimeError("No se generó el inventario correcto de barras.")
        for number in created_bars:
            bar = structure.Bars.Get(number)
            if links.FindSlave(bar.StartNode) <= 0 or links.FindSlave(bar.EndNode) <= 0:
                raise RuntimeError(f"La correa {number} no va de un apoyo al siguiente.")
            label = bar.GetLabel(I_LT_BAR_SECTION).Data
            if bar.GetLabelName(I_LT_BAR_SECTION) != PFC or label.ShapeType != 37:
                raise RuntimeError(f"La correa {number} perdió su sección geométrica.")
            release = bar.GetLabel(I_LT_BAR_RELEASE).Data
            for end, mask in ((release.StartNode, START_MASK), (release.EndNode, END_MASK)):
                if tuple(getattr(end, dof) == I_BERV_STD for dof in DOF) != mask:
                    raise RuntimeError(f"La correa {number} no conserva sus liberaciones.")
        if not engine.Calculate():
            raise RuntimeError("Robot no pudo calcular la gravedad con las correas por vano.")
        project.SaveAs(str(output))
        if not output.is_file() or output.stat().st_size == 0:
            raise RuntimeError(f"No se guardó {output}.")
    except Exception:
        for master in reversed(linked_masters):
            links.Remove(links.FindMaster(master))
        for number in reversed(created_bars):
            structure.Bars.Delete(number)
        for number in reversed(created_nodes):
            structure.Nodes.Delete(number)
        raise
    return {
        "output": str(output), "bar_count": structure.Bars.GetAll().Count,
        "purlin_lines": len(purlins), "purlin_spans": len(created_bars),
        "modelled_section": section_name, "verified_supports": len(master_slaves),
        "verified_rotations": len(sections), "ifc_to_robot": mapping,
    }
