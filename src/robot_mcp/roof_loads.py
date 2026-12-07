"""Reparte acciones de cubierta entre líneas longitudinales del modelo."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from math import isclose, isfinite

from robot_mcp.revit_transfer import Frame, Point


@dataclass(frozen=True)
class RoofZone:
    """Rectángulo en planta (m), con vector global por m² proyectado (N/m²)."""

    x_min: float
    x_max: float
    y_min: float
    y_max: float
    force_per_area: Point


@dataclass(frozen=True)
class RoofLineLoad:
    bar: int
    x1: float
    x2: float
    force_per_m: Point


def distribute_roof_zones(
    frame: Frame, zones: list[RoofZone], *, eave_y: float, ridge_z: float, fall: float,
    allowed_bars: set[int] | None = None, preferred_bars: set[int] = frozenset(),
) -> list[RoofLineLoad]:
    # Los ejes de sección del modelo incluyen desviaciones de unos micrómetros.
    points = {number: tuple(round(x / 1000, 5) for x in xyz) for number, xyz in frame.nodes.items()}
    lines = []
    for number, bar in enumerate(frame.bars, 1):
        if allowed_bars is not None and number not in allowed_bars:
            continue
        x1, y1, z1 = points[bar.start]
        x2, y2, z2 = points[bar.end]
        if x1 == x2 or y1 != y2 or abs(z1 - z2) > 0.0005:
            continue
        if abs(y1) <= eave_y and abs(z1 - (ridge_z - fall * abs(y1))) <= 0.0005:
            lines.append((min(x1, x2), max(x1, x2), y1, number))

    allocated = defaultdict(lambda: [0.0, 0.0, 0.0])
    for zone in zones:
        x0, x1, y0, y1 = zone.x_min, zone.x_max, zone.y_min, zone.y_max
        if not (x0 < x1 and -eave_y <= y0 < y1 <= eave_y):
            raise ValueError(f"Zona de cubierta inválida: {zone}.")
        if not all(map(isfinite, zone.force_per_area)):
            raise ValueError(f"Presión no finita en la zona: {zone}.")
        cuts = {x0, x1}
        cuts.update(x for left, right, _, _ in lines for x in (left, right) if x0 < x < x1)
        cuts = sorted(cuts)
        for left, right in zip(cuts, cuts[1:]):
            support_by_y = {}
            for a, b, y, number in lines:
                if a <= left and b >= right:
                    old = support_by_y.get(y)
                    if old is None or number in preferred_bars:
                        support_by_y[y] = number
            support = sorted(support_by_y.items())
            covered = 0.0
            transverse_moment = 0.0
            for (low, low_bar), (high, high_bar) in zip(support, support[1:]):
                u, v = max(y0, low), min(y1, high)
                if u >= v:
                    continue
                if low < 0 < high:
                    raise ValueError(f"La cubierta entre X={left} y X={right} no tiene línea de cumbrera.")
                width = v - u
                centroid = (u + v) / 2
                weight_high = width * (centroid - low) / (high - low)
                weight_low = width - weight_high
                for number, weight in ((low_bar, weight_low), (high_bar, weight_high)):
                    target = allocated[number, left, right]
                    for i, component in enumerate(zone.force_per_area):
                        target[i] += component * weight
                covered += width
                transverse_moment += low * weight_low + high * weight_high
            if not isclose(covered, y1 - y0, abs_tol=1e-8):
                raise ValueError(f"Zona sin líneas de reparto en X=[{left}, {right}], Y=[{y0}, {y1}].")
            if not isclose(transverse_moment, (y1**2 - y0**2) / 2, abs_tol=1e-8):
                raise ValueError(f"Momento tributario incoherente en la zona {zone}.")
    # x1 y x2 se mantienen en el sistema global; se adaptan al sentido de la
    # barra en el momento de escribir el registro COM.
    return [RoofLineLoad(bar, x1, x2, tuple(force)) for (bar, x1, x2), force in sorted(allocated.items())]
