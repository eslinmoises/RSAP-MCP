"""Divide las presiones de fachada en acero y cerramiento bajo los pedestales."""

from math import isclose


def _clip(vertices, level, upper):
    if not vertices:
        return []
    out = []
    a = vertices[-1]
    keep_a = a[2] >= level if upper else a[2] <= level
    for b in vertices:
        keep_b = b[2] >= level if upper else b[2] <= level
        if keep_a != keep_b:
            p = (level - a[2]) / (b[2] - a[2])
            out.append((a[0] + p * (b[0] - a[0]), a[1] + p * (b[1] - a[1]), level))
        if keep_b:
            out.append(tuple(b))
        a, keep_a = b, keep_b
    return out


def wall_resultant(vertices, normal, pressure):
    if len(vertices) < 3:
        return 0.0, [0.0] * 6
    wall_axis = 0 if normal[0] else 1
    tangent = 1 - wall_axis
    edges = list(zip(vertices, vertices[1:] + vertices[:1]))
    cross = [a[tangent]*b[2] - b[tangent]*a[2] for a, b in edges]
    double_area = sum(cross)
    if abs(double_area) < 1e-10:
        return 0.0, [0.0] * 6
    centroid = [0.0] * 3
    centroid[wall_axis] = vertices[0][wall_axis]
    for axis in (tangent, 2):
        centroid[axis] = sum((a[axis]+b[axis])*k for (a, b), k in zip(edges, cross)) / (3*double_area)
    area = abs(double_area) / 2
    fx, fy, fz = (-pressure * area * direction for direction in normal)
    x, y, z = centroid
    return area, [fx, fy, fz, y*fz-z*fy, z*fx-x*fz, x*fy-y*fx]


def split_wall_cases(schedule, pedestal_elevation_m):
    cases = []
    for case in schedule["cases"]:
        steel = []
        below_steel = [0.0] * 6
        soil_force = []
        for surface in case["surfaces"]:
            if surface["kind"] != "wall":
                continue
            vertices, normal, p = (surface[key] for key in ("vertices_m", "normal_out", "pressure_kN_m2"))
            total, result = wall_resultant(vertices, normal, p)
            upper = _clip(vertices, pedestal_elevation_m, True)
            lower = _clip(vertices, pedestal_elevation_m, False)
            a, fa = wall_resultant(upper, normal, p)
            b, fb = wall_resultant(lower, normal, p)
            if (not isclose(total, a+b, abs_tol=1e-8)
                    or any(not isclose(v, va+vb, abs_tol=1e-8) for v, va, vb in zip(result, fa, fb))):
                raise ValueError(f"{surface['id']}: la fachada recortada perdió área o resultante.")
            if a:
                steel.append({**surface, "vertices_m": upper, "area_m2": a,
                              "resultant_kN": fa[:3], "moment_origin_kNm": fa[3:]})
            if b:
                soil_force.append({"source_id": surface["id"], "area_m2": b, "force_moment": fb, "vertices_m": lower})
            below_steel = [old + value for old, value in zip(below_steel, fb)]
        cases.append({
            "id": case["id"], "steel_wall_surfaces": steel, "lower_wall_surfaces": soil_force,
            "lower_wall_force_moment": below_steel,
        })
    return {"pedestal_elevation_m": pedestal_elevation_m, "reference_origin_m": [0, 0, 0], "cases": cases}
