"""Traduce los casos principales del motor COSA a superficies y unidades SI."""

from __future__ import annotations

import argparse
import json
from itertools import product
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


def _minimum_roof_surfaces(case, data, floor_z):
    if case["dir"] != "Y":
        return []
    half_length, half_width = data["LX"] / 2, data["LY"] / 2
    sign = 1 if case["sign"] == "+" else -1
    y0, y1 = sorted((0, -sign * half_width))
    rise = data["hr"] - data["he"]
    # La silueta vertical completa del motor se representa sobre el faldón a barlovento.
    vertices = [(x, y, floor_z + data["hr"] - rise * abs(y) / half_width)
                for x, y in ((-half_length, y0), (half_length, y0), (half_length, y1), (-half_length, y1))]
    return [_surface("roof", vertices, (0, -sign, 0), case["p_vals"]["r1"], data["LX"] * rise)]


def _combined_roof(x_case, y_case, data, floor_z):
    fall = (data["hr"] - data["he"]) / (data["LY"] / 2)
    scale = hypot(1, fall)
    x_zones = _roof_surfaces(x_case, data, floor_z, "asce")
    y_zones = _roof_surfaces(y_case, data, floor_z, "asce")
    combined = []
    for x_zone, y_zone in product(x_zones, y_zones):
        x1, y1, _ = zip(*x_zone["vertices_m"])
        x2, y2, _ = zip(*y_zone["vertices_m"])
        a, b = max(min(x1), min(x2)), min(max(x1), max(x2))
        c, d = max(min(y1), min(y2)), min(max(y1), max(y2))
        if a >= b or c >= d:
            continue
        vertices = [(x, y, floor_z + data["hr"] - fall * abs(y))
                    for x, y in ((a, c), (b, c), (b, d), (a, d))]
        governing = max((x_zone, y_zone), key=lambda zone: abs(zone["pressure_kN_m2"]))
        combined.append(_surface("roof", vertices, governing["normal_out"],
                                 governing["pressure_kN_m2"] / KGF_TO_KN, (b-a) * (d-c) * scale))
    for zones in (x_zones, y_zones):
        if not isclose(sum(z["area_m2"] for z in zones), sum(z["area_m2"] for z in combined), abs_tol=1e-8):
            raise ValueError("La cubierta ASCE combinada no conserva el área de los casos direccionales.")
    return combined


def _combined_cases(asce, data, floor_z):
    cases = {case["id"]: case for case in asce["casos"]}
    for summary in asce["caso3"].values():
        cond, ip = summary["cond"], summary["ip"]
        for sx, sy, variant in product("+-", "+-", "za"):
            x_case = cases[f"WX{sx}IP{ip}{cond}-{variant}"]
            y_case = cases[f"WY{sy}IP{ip}{cond}-{variant}"]
            dx, dy = (1 if sign == "+" else -1 for sign in (sx, sy))
            he, hr = data["he"], data["hr"]
            walls = []
            for axis, sign in (("x", dx), ("y", dy)):
                bands = [(0, 4.5, summary[f"w{axis}1"]), (4.5, 6.5, summary[f"w{axis}2"]),
                         (6.5, he, summary[f"w{axis}3"])]
                lee = [(0, he, summary[f"l{axis}"])]
                if axis == "x":
                    bands.append((he, hr, summary["wx4"]))
                    lee.append((he, hr, summary["lx"]))
                walls.extend(_wall((axis.upper(), -sign), data, floor_z, bands))
                walls.extend(_wall((axis.upper(), sign), data, floor_z, lee))
            roof = _combined_roof(x_case, y_case, data, floor_z)
            surfaces = walls + roof
            number = f"ASCE_C3_X{sx}Y{sy}IP{ip}{cond}-{variant}"
            for i, surface in enumerate(surfaces, 1):
                surface["id"] = f"{number}_{i:02}"
            resultant = [sum(s["resultant_kN"][i] for s in surfaces) for i in range(3)]
            yield {
                "id": number, "source_id": f"C3_X{sx}Y{sy}IP{ip}{cond}-{variant}", "standard": "asce",
                "direction": f"X{sx}Y{sy}", "door": cond, "internal_pressure_sign": ip,
                "roof_variant": variant, "surfaces": surfaces, "resultant_kN": resultant,
                "source_resultant_kN": resultant, "source_method": "ASCE 7-22 Fig. 27.3-8, Caso 3",
            }


def _covenin_minimum_cases(minimum):
    p = minimum["p_min"]
    for axis, sign in product("YX", "+-"):
        force = minimum["X"]["Fmin"] if axis == "X" else minimum["Y"]["Fmin_sin_lint"]
        direction = 1 if sign == "+" else -1
        yield {
            "id": f"WMIN-{axis}{sign}", "dir": axis, "sign": sign, "cond": "MIN", "ip": "0",
            "roof_var": "min",
            "p_vals": dict(w1=p, w2=p, w3=p, w4=p, l=0, s=0, r1=p),
            "res": dict(Fx=direction*force if axis == "X" else 0,
                        Fy=direction*force if axis == "Y" else 0, Fz=0, dFy_lint=0),
        }


def export_cases(source, floor_z, *, include_combined=False):
    data = source["datos"]
    exported = []
    groups = [(standard, source[standard]["casos"]) for standard in ("covenin", "asce")]
    if "minimos" in source["covenin"]:
        groups.append(("covenin", _covenin_minimum_cases(source["covenin"]["minimos"])))
    for standard, cases in groups:
        for case in cases:
            number = f"{standard.upper()}_{case['id']}"
            roof = (_minimum_roof_surfaces(case, data, floor_z) if case["cond"] == "MIN"
                    else _roof_surfaces(case, data, floor_z, standard))
            surfaces = _wall_surfaces(case, data, floor_z) + roof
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
    if include_combined:
        exported.extend(_combined_cases(source["asce"], data, floor_z))
    return {
        "schema_version": 1, "floor_z_m": floor_z, "pressure_sign": "positive_inward",
        "cases": exported, "pending_minimum_cases": [],
        "source_asce_case_3": source["asce"].get("caso3"),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--floor-z", type=float, required=True, help="Cota del piso terminado, en metros en Revit.")
    parser.add_argument("--include-combined", action="store_true", help="Incluye el Caso 3 de ASCE.")
    args = parser.parse_args()
    data = export_cases(json.loads(args.source.read_text(encoding="utf-8-sig")), args.floor_z,
                        include_combined=args.include_combined)
    with args.output.open("x", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)
    print(f"{len(data['cases'])} casos con superficies.")


if __name__ == "__main__":
    main()
