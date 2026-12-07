"""Vincula las correas IFC a los dinteles de los faldones principales."""

from dataclasses import dataclass
from math import hypot, isclose


@dataclass(frozen=True)
class Purlin:
    guid: str
    start_mm: tuple[float, float, float]
    end_mm: tuple[float, float, float]
    local_z: tuple[float, float, float]
    supports_mm: list[tuple[tuple[float, float, float], tuple[float, float, float]]]


def _centroid_offset(row):
    a, b = row["revit_body_minus_axis_start_mm"], row["revit_body_minus_axis_end_mm"]
    center = row["revit_body_to_centroid_mm"]
    # El recorte longitudinal de montaje no desplaza el nudo analítico.
    if hypot(a[1] - b[1], a[2] - b[2]) > 0.1:
        raise ValueError(f"{row['ifc_guid']}: offset transversal variable.")
    return (0.0, (a[1] + b[1]) / 2 + center[1], (a[2] + b[2]) / 2 + center[2])


def _plan(row, rafters):
    a, b = row["revit_start_mm"], row["revit_end_mm"]
    dyz = hypot(a[1] - b[1], a[2] - b[2])
    if dyz > 0.1 or abs(a[0] - b[0]) <= 0.1:
        raise ValueError(f"{row['ifc_guid']}: eje fuera de la dirección longitudinal.")
    xlo, xhi = sorted((a[0], b[0]))
    y = (a[1] + b[1]) / 2
    pos = {}
    offset = _centroid_offset(row)
    if hypot(offset[1], offset[2]) < 0.1:
        raise ValueError(f"{row['ifc_guid']}: el centroide coincide con el eje de apoyo.")

    def translated(point):
        return tuple(v + d for v, d in zip(point, offset))

    for rafter in rafters:
        u, v = rafter["start"], rafter["end"]
        x = (u[0] + v[0]) / 2
        if abs(u[0] - v[0]) > 0.1 or not (xlo - 0.1 <= x <= xhi + 0.1):
            continue
        direction = v[1] - u[1]
        if abs(direction) < 0.1 or not (min(u[1], v[1]) - 0.1 <= y <= max(u[1], v[1]) + 0.1):
            continue
        z = u[2] + ((y - u[1]) / direction) * (v[2] - u[2])
        if not isclose(z, a[2], abs_tol=0.1):
            continue
        seat = (x, y, z)
        pos[round(x, 2)] = (seat, translated((x, y, (a[2] + b[2]) / 2)))
    if len(pos) < 2:
        raise ValueError(f"{row['ifc_guid']}: se hallaron {len(pos)} apoyos en dinteles.")

    # VY es mayor que VPY para el PFC, por lo que su lado corto positivo
    # corresponde a la espalda del alma. El Z de Robot se deduce de X × Y.
    web = tuple(-value for value in row["revit_open_channel_direction"])
    xsign = 1 if b[0] > a[0] else -1
    zdir = (0.0, -xsign * web[2], xsign * web[1])
    return Purlin(row["ifc_guid"], translated(a), translated(b), zdir, list(pos.values()))


def plan_main_purlins(source, extracted):
    rafters = [bar for bar in source["bars"] if bar["section"] in ("W610X101", "W310X79")]
    return [_plan(row, rafters) for row in extracted["purlins"] if row["roof_layer"] == "faldones principales"]
