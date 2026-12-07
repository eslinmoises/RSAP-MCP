"""Calcula offsets de secciones W centradas con asociación BIM verificada."""

from math import dist


def matched_offsets(bars, physical, tolerance_mm=0.1):
    instances = {item["id"]: item for item in physical}
    offsets = {}
    skipped = {}
    for bar in bars:
        instance = instances.get(bar["physical"])
        if instance is None:
            continue
        number = bar["id"]
        if (bar["section"] != instance["section"] or not bar["section"].startswith("W")
                or instance["yz_justification"] != "Uniform"
                or any(instance[f"{axis}_justification"] != "Center" for axis in ("y", "z"))):
            skipped[number] = "La sección o la justificación no admite este cálculo de offset."
            continue
        common_axis = min(
            max(dist(bar["start"], instance[a]), dist(bar["end"], instance[b]))
            for a, b in (("start", "end"), ("end", "start"))
        )
        if common_axis > tolerance_mm:
            skipped[number] = f"La línea física no coincide con la analítica: {common_axis:.3f} mm."
            continue
        ey, ez = instance["y_offset_mm"], instance["z_offset_mm"]
        offsets[number] = tuple(ey*y + ez*z for y, z in zip(instance["basis_y"], instance["basis_z"]))
    return offsets, skipped
