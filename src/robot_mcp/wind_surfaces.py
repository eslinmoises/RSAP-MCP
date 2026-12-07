"""Traduce los casos principales del motor COSA a superficies y unidades SI."""

from __future__ import annotations

import argparse
import json
from math import hypot, isclose
from pathlib import Path

KGF_TO_KN = 0.00980665


def _surface(kind, vertices, normal, pressure, area):
    p = pressure * KGF_TO_KN
    return {
        "kind": kind, "vertices_m": vertices, "normal_out": normal, "pressure_kN_m2": p,
        "area_m2": area, "resultant_kN": [-p * area * direction for direction in normal],
    }


def _wall(side, data, floor_z, bands):
    axis, side_sign = side
    lx, ly, he, hr = (data[key] for key in ("LX", "LY", "he", "hr"))
    depth, width = (lx, ly) if axis == "X" else (ly, lx)
    position = side_sign * depth / 2
    normal = (side_sign, 0, 0) if axis == "X" else (0, side_sign, 0)

    def point(u, z):
        return (position, u, z + floor_z) if axis == "X" else (u, position, z + floor_z)

    lo, hi = -width / 2, width / 2
    surfaces = []
    for z_lo, z_hi, pressure in bands:
        if pressure == 0:
            continue
        if z_lo == he and z_hi == hr and axis == "X":
            vertices = [point(lo, he), point(hi, he), point(0, hr)]
            area = width * (hr - he) / 2
        else:
            vertices = [point(lo, z_lo), point(hi, z_lo), point(hi, z_hi), point(lo, z_hi)]
            area = width * (z_hi - z_lo)
        surfaces.append(_surface("wall", vertices, normal, pressure, area))
    return surfaces


def _wall_surfaces(case, data, floor_z):
    axis, sign = case["dir"], 1 if case["sign"] == "+" else -1
    lateral = "Y" if axis == "X" else "X"
    he, hr = data["he"], data["hr"]
    p = case["p_vals"]
    windward = [(0, 4.5, p["w1"]), (4.5, 6.5, p["w2"]), (6.5, he, p["w3"])]
    leeward = [(0, he, p["l"])]
    sides = [(0, he, p["s"])]
    if axis == "X":
        windward.append((he, hr, p["w4"]))
        leeward.append((he, hr, p["l"]))
    else:
        sides.append((he, hr, p["s"]))
    return (
        _wall((axis, -sign), data, floor_z, windward)
        + _wall((axis, sign), data, floor_z, leeward)
        + _wall((lateral, -1), data, floor_z, sides)
        + _wall((lateral, 1), data, floor_z, sides)
    )


def _without_hole(x0, x1, y0, y1, hole):
    left, right, low, high = hole
    a, b = max(x0, left), min(x1, right)
    c, d = max(y0, low), min(y1, high)
    if a >= b or c >= d:
        yield x0, x1, y0, y1
        return
    for region in ((x0, a, y0, y1), (b, x1, y0, y1), (a, b, y0, c), (a, b, d, y1)):
        if region[0] < region[1] and region[2] < region[3]:
            yield region


def _roof_surfaces(case, data, floor_z, standard):
    xh, yh = data["LX"] / 2, data["LY"] / 2
    he, hr = data["he"], data["hr"]
    fall = (hr - he) / yh
    scale = hypot(1, fall)
    hole = tuple(data[key] for key in ("hx0", "hx1", "hy0", "hy1"))
    sign = 1 if case["sign"] == "+" else -1
    axis = case["dir"]
    p = case["p_vals"]
    strips = [(-xh, xh, -yh, yh, p["r1"])]
    if standard == "covenin" and axis == "Y":
        pressures = (p["r1"], p["r2"]) if sign == 1 else (p["r2"], p["r1"])
        strips = [(-xh, xh, a, b, pressure)
                  for (a, b), pressure in zip(((-yh, 0), (0, yh)), pressures)]
    if standard == "asce" and case["roof_var"] == "z":
        edge = xh if axis == "X" else yh
        cuts = [-edge, -edge + he, -edge + 2 * he, edge]
        if sign < 0:
            cuts = [-v for v in reversed(cuts)]
        pressures = [p[f"r{i}"] for i in (1, 2, 3)]
        if sign < 0:
            pressures.reverse()
        strips = [
            (a, b, -yh, yh, pressure) if axis == "X" else (-xh, xh, a, b, pressure)
            for a, b, pressure in zip(cuts, cuts[1:], pressures)
        ]
    surfaces = []
    for x0, x1, y0, y1, pressure in strips:
        for low, high, side in ((y0, min(y1, 0), -1), (max(y0, 0), y1, 1)):
            if low >= high or pressure == 0:
                continue
            for a, b, c, d in _without_hole(x0, x1, low, high, hole):
                vertices = [(x, y, floor_z + hr - fall * abs(y))
                            for x, y in ((a, c), (b, c), (b, d), (a, d))]
                normal = (0, side * fall / scale, 1 / scale)
                area = scale * (b - a) * (d - c)
                surfaces.append(_surface("roof", vertices, normal, pressure, area))
    return surfaces


def export_cases(source, floor_z):
    data = source["datos"]
    exported = []
    pending = []
    for standard in ("covenin", "asce"):
        for case in source[standard]["casos"]:
            number = f"{standard.upper()}_{case['id']}"
            if case["cond"] == "MIN":
                pending.append({"id": number, "reason": "Requiere geometría de aplicación de la proyección vertical.",
                                "source": case})
                continue
            surfaces = _wall_surfaces(case, data, floor_z) + _roof_surfaces(case, data, floor_z, standard)
            resultant = [sum(s["resultant_kN"][i] for s in surfaces) for i in range(3)]
            reference = [case["res"][key] * KGF_TO_KN for key in ("Fx", "Fy", "Fz")]
            if any(not isclose(a, b, abs_tol=1e-7) for a, b in zip(resultant, reference)):
                raise ValueError(f"{number}: resultante geométrica {resultant} ≠ motor {reference}.")
            for i, surface in enumerate(surfaces, 1):
                surface["id"] = f"{number}_{i:02}"
            exported.append({
                "id": number, "source_id": case["id"], "standard": standard, "direction": case["dir"] + case["sign"],
                "door": case["cond"], "internal_pressure_sign": case["ip"], "roof_variant": case["roof_var"],
                "surfaces": surfaces, "resultant_kN": resultant, "source_resultant_kN": reference,
                "linternon_Fy_not_included_kN": case["res"]["dFy_lint"] * KGF_TO_KN,
            })
    return {
        "schema_version": 1, "floor_z_m": floor_z, "pressure_sign": "positive_inward",
        "cases": exported, "pending_minimum_cases": pending,
        "source_asce_case_3": source["asce"].get("caso3"),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--floor-z", type=float, required=True, help="Cota del piso terminado, en metros en Revit.")
    args = parser.parse_args()
    data = export_cases(json.loads(args.source.read_text(encoding="utf-8-sig")), args.floor_z)
    with args.output.open("x", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)
    print(f"{len(data['cases'])} casos con superficies; {len(data['pending_minimum_cases'])} mínimos pendientes.")


if __name__ == "__main__":
    main()
