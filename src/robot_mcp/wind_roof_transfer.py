"""Traduce las presiones de cubierta a cargas lineales sin escribir en Robot."""

from math import isclose

from robot_mcp.roof_loads import RoofZone, distribute_roof_zones


def plan_roof_wind(frame, schedule, *, eave_y, ridge_z, fall, allowed_bars=None, preferred_bars=frozenset()):
    results = []
    for case in schedule["cases"]:
        zones = []
        expected = [0.0, 0.0, 0.0]
        for surface in case["surfaces"]:
            if surface["kind"] != "roof":
                continue
            x, y, z = zip(*surface["vertices_m"])
            x0, x1, y0, y1 = min(x), max(x), min(y), max(y)
            area_xy = (x1 - x0) * (y1 - y0)
            if not area_xy or any(abs(zi - (ridge_z - fall * abs(yi))) > 0.0005 for yi, zi in zip(y, z)):
                raise ValueError(f"{surface['id']}: la geometría no corresponde al plano de la cubierta.")
            if set(zip(x, y)) != {(a, b) for a in (x0, x1) for b in (y0, y1)}:
                raise ValueError(f"{surface['id']}: se esperaba una zona rectangular en planta.")
            force = surface["resultant_kN"]
            for i, component in enumerate(force):
                expected[i] += component
            zones.append(RoofZone(x0, x1, y0, y1, tuple(component * 1000 / area_xy for component in force)))
        loads = distribute_roof_zones(
            frame, zones, eave_y=eave_y, ridge_z=ridge_z, fall=fall,
            allowed_bars=allowed_bars, preferred_bars=preferred_bars,
        )
        transferred = [
            sum(load.force_per_m[i] * (load.x2 - load.x1) for load in loads) / 1000
            for i in range(3)
        ]
        if any(not isclose(a, b, abs_tol=1e-7) for a, b in zip(expected, transferred)):
            raise ValueError(f"{case['id']}: el reparto de la cubierta no equilibra la presión de origen.")
        results.append({
            "id": case["id"], "expected_roof_kN": expected, "distributed_roof_kN": transferred,
            "loads": loads,
        })
    return results
