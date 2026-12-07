"""Añade correas PFC continuas de los faldones principales del IFC.

Parámetros: source (JSON analítico), ifc_purlins (extracción IFC),
base (RTD de trabajo), output (nuevo RTD).
"""

import json
from math import dist, isclose
from pathlib import Path

from robot_mcp.enums import I_LT_BAR_MATERIAL, I_LT_BAR_SECTION
from robot_mcp.purlin_supports import plan_main_purlins
from robot_mcp.revit_transfer import build_frame
from robot_mcp.robot_axes import orient_bar

PFC = "PFC 200x75x23"
STEEL = "ASTM A992 - Galpon"
LINK = "IFC_APOYO_CORREA_UX_UY_UZ"
I_LT_NODE_RIGID_LINK = 15


def _read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def _section(labels):
    section = labels.Create(I_LT_BAR_SECTION, PFC)
    data = section.Data
    for catalogue, name in (("NZL", "PFC 200x75"), ("AUS", "200 PFC")):
        if data.LoadFromDBase2(name, catalogue):
            break
    else:
        # Perfil nominal PFC 200x75, registro 2458 del catálogo local NZL.
        data.Type, data.ShapeType = 0, 37
        for index, value in {
            0: 0.00292, 1: 0.0018, 2: 0.0012, 3: 1.01e-7, 4: 1.91e-5, 5: 1.65e-6,
            6: 0.0506, 7: 0.0244, 8: 0.100, 9: 0.100, 10: 0.6776991, 11: 23 * 9.80665,
            12: 0.200, 13: 0.075, 14: 0.006, 15: 0.012, 16: 0.012,
            19: 2.21e-4, 20: 5.89e-5, 22: 1.91e-4, 23: 1.65e-6 / 0.0506, 25: 1.06e-8,
        }.items():
            data.SetValue(index, value)
    properties = tuple(data.GetValue(i) for i in (0, 4, 5, 3))
    expected = (0.00292, 1.91e-5, 1.65e-6, 1.01e-7)
    if any(not isclose(a, b, rel_tol=0.005) for a, b in zip(properties, expected)):
        raise RuntimeError(f"El perfil PFC recuperado tiene propiedades distintas: {properties}.")
    data.MaterialName = STEEL
    labels.Store(section)
    return properties


def _ensure_node(model, structure, nodes, xyz, created):
    for number, old in nodes.items():
        if dist(old, xyz) <= 0.1:
            return number
    number = structure.Nodes.FreeNumber
    model.node(number, *(value / 1000 for value in xyz))
    nodes[number] = xyz
    created.append(number)
    return number


def run(model, params):
    source = _read(params["source"])
    extracted = _read(params["ifc_purlins"])
    purlins = plan_main_purlins(source, extracted)
    frame = build_frame(source)
    base = Path(params["base"]).resolve(strict=True)
    output = Path(params["output"]).resolve()
    if output.suffix.lower() != ".rtd" or output.exists():
        raise ValueError(f"Se necesita una ruta RTD de destino nueva: {output}")
    project = model.robot.Project
    if not project.FileName or Path(project.FileName).resolve() != base:
        counts = [getattr(project.Structure, key).GetAll().Count for key in ("Nodes", "Bars", "Objects", "Cases")]
        if any(counts):
            raise RuntimeError(f"Robot tiene otro archivo activo: {project.FileName}")
        project.Open(str(base))
    structure = project.Structure
    if structure.Bars.GetAll().Count != len(frame.bars):
        raise RuntimeError("El RTD de trabajo no tiene el inventario original esperado.")
    for i, member in enumerate(frame.bars, 1):
        bar = structure.Bars.Get(i)
        if (bar.StartNode, bar.EndNode) != (member.start, member.end):
            raise RuntimeError(f"La barra {i} no coincide con los dinteles de origen.")
    labels = structure.Labels
    section = _section(labels)
    label = labels.Create(I_LT_NODE_RIGID_LINK, LINK)
    data = label.Data
    data.UX, data.UY, data.UZ = 1, 1, 1
    data.RX, data.RY, data.RZ = 0, 0, 0
    labels.Store(label)
    nodes = dict(frame.nodes)
    new_nodes, new_bars, linked_masters = [], [], []
    master_slaves, supports_by_bar, mapping = {}, {}, {}
    links = structure.Nodes.RigidLinks
    try:
        for purlin in purlins:
            # Crea primero las parejas de apoyo, incluidos los encuentros
            # en el interior de los dinteles principales continuos.
            mated = []
            for primary, secondary in purlin.supports_mm:
                master = _ensure_node(model, structure, nodes, primary, new_nodes)
                slave = _ensure_node(model, structure, nodes, secondary, new_nodes)
                if master == slave:
                    raise RuntimeError(f"Falta excentricidad en la correa IFC {purlin.guid}.")
                master_slaves.setdefault(master, set()).add(slave)
                mated.append(slave)
            a = _ensure_node(model, structure, nodes, purlin.start_mm, new_nodes)
            b = _ensure_node(model, structure, nodes, purlin.end_mm, new_nodes)
            number = structure.Bars.FreeNumber
            model.bar(number, a, b)
            new_bars.append(number)
            bar = structure.Bars.Get(number)
            bar.SetLabel(I_LT_BAR_SECTION, PFC)
            bar.SetLabel(I_LT_BAR_MATERIAL, STEEL)
            orient_bar(bar, purlin.local_z)
            supports_by_bar[number] = set(mated)
            mapping[purlin.guid] = number
        for master, slaves in master_slaves.items():
            if links.FindMaster(master) > 0:
                raise RuntimeError(f"El nudo maestro {master} ya tiene un vínculo definido.")
            if not links.Set(master, " ".join(map(str, sorted(slaves))), LINK):
                raise RuntimeError(f"Robot rechazó el vínculo de apoyo de la correa en el nudo {master}.")
            linked_masters.append(master)
        for master, slaves in master_slaves.items():
            index = links.FindMaster(master)
            if index <= 0 or any(links.FindSlave(slave) != index for slave in slaves):
                raise RuntimeError(f"Los vínculos de apoyo no se conservaron en el nudo {master}.")
            data = links.GetLabel(index).Data
            if tuple(bool(getattr(data, name)) for name in ("UX", "UY", "UZ", "RX", "RY", "RZ")) != (
                True, True, True, False, False, False
            ):
                raise RuntimeError(f"Las condiciones de apoyo del nudo {master} discrepan.")
        engine = project.CalcEngine
        engine.UseStatusWindow = False
        engine.GenerateModel()
        if not structure.IsCalcModelGenerated or structure.Bars.GetAll().Count != len(frame.bars) + len(purlins):
            raise RuntimeError("Robot no generó el modelo con el inventario continuo esperado.")
        for number, expected in supports_by_bar.items():
            bar = structure.Bars.Get(number)
            pieces = bar.Elements
            calculated = set()
            for i in range(1, pieces.Count + 1):
                piece = pieces.Get(i)
                if piece.IsCalc:
                    calculated.update((piece.StartNode, piece.EndNode))
            if not expected.issubset(calculated):
                raise RuntimeError(f"Robot no conectó todos los apoyos de la correa {number}: {expected - calculated}.")
        for i, member in enumerate(frame.bars, 1):
            bar = structure.Bars.Get(i)
            if (bar.StartNode, bar.EndNode) != (member.start, member.end):
                raise RuntimeError(f"Se modificó la continuidad de la barra {i}.")
        if not engine.Calculate():
            raise RuntimeError("Robot no pudo calcular la gravedad con las correas añadidas.")
        project.SaveAs(str(output))
        if not output.is_file() or output.stat().st_size == 0:
            raise RuntimeError(f"No se guardó {output}.")
    except Exception:
        for master in reversed(linked_masters):
            links.Remove(links.FindMaster(master))
        for number in reversed(new_bars):
            structure.Bars.Delete(number)
        for number in reversed(new_nodes):
            structure.Nodes.Delete(number)
        raise
    return {
        "output": str(output), "bar_count": structure.Bars.GetAll().Count,
        "purlins": len(purlins), "seat_links": sum(len(ids) for ids in master_slaves.values()),
        "section_A_Iy_Iz_J": section, "ifc_to_robot": mapping,
        "ifc_elevated_purlins_pending": sum(row["roof_layer"] != "faldones principales"
                                          for row in extracted["purlins"]),
    }
