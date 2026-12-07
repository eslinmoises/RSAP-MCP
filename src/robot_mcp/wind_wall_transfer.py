"""Reparte presiones de fachada entre columnas mediante franjas tributarias."""

from dataclasses import dataclass
from math import ceil, isclose

GAUSS_5 = (
    (-0.906179845938664, 0.236926885056189),
    (-0.538469310105683, 0.478628670499366),
    (0.0, 0.568888888888889),
    (0.538469310105683, 0.478628670499366),
    (0.906179845938664, 0.236926885056189),
)


@dataclass(frozen=True)
class WallLineLoad:
    bar: int
    relative_start: float
    relative_end: float
    peak_start_N_m: tuple[float, float, float]
    peak_end_N_m: tuple[float, float, float]


def _panels(frame, wall_axis, position, bottom, u0, u1):
    tangent = 1 - wall_axis
    columns = []
    for i, member in enumerate(frame.bars, 1):
        if member.role != "StructuralRoleColumn":
            continue
        a = tuple(x/1000 for x in frame.nodes[member.start])
        b = tuple(x/1000 for x in frame.nodes[member.end])
        if max(abs(a[wall_axis]-position), abs(b[wall_axis]-position)) > 0.001:
            continue
        if abs(a[tangent] - b[tangent]) > 0.001 or abs(a[2] - bottom) > 0.001 or b[2] <= a[2]:
            raise ValueError(f"La columna {i} no coincide con la base y dirección del paño.")
        if u0-0.001 <= a[tangent] <= u1+0.001:
            columns.append((a[tangent], b[2]-a[2], i))
    columns.sort()
    if not columns or abs(columns[0][0]-u0) > 0.001 or abs(columns[-1][0]-u1) > 0.001:
        raise ValueError(f"No hay columnas de borde en la fachada {wall_axis}/{position}.")
    return list(zip(columns, columns[1:]))


def _transverse_ordinate(t, h0, h1, a, b, side):
    # z = pedestal + t h(s), con h(s) lineal entre ambos postes.
    dh = h1-h0
    if abs(dh) < 1e-10:
        return h0 / 2 if a <= t*h0 <= b else 0.0
    limits = sorted(((a/t-h0)/dh, (b/t-h0)/dh))
    lo, hi = max(0.0, limits[0]), min(1.0, limits[1])
    if hi <= lo:
        return 0.0
    # Integra h(s)(1-s) o h(s)s, las reacciones por metro de altura.
    s1, s2, s3 = hi-lo, (hi**2-lo**2)/2, (hi**3-lo**3)/3
    return h0*s1 + (dh-h0)*s2 - dh*s3 if side == 0 else h0*s2 + dh*s3


def _relative_cells(h0, h1, lower, upper):
    cuts = sorted({max(0.0, min(1.0, z/h)) for h in (h0, h1) for z in (lower, upper)})
    for a, b in zip(cuts, cuts[1:]):
        count = max(1, ceil((b-a)*max(h0, h1)))
        for i in range(count):
            yield a + (b-a)*i/count, a + (b-a)*(i+1)/count


def _local_diagram(h0, h1, lower, upper, side):
    for a, b in _relative_cells(h0, h1, lower, upper):
        half = (b-a) / 2
        mid = a + half
        result = moment = 0.0
        for abscissa, weight in GAUSS_5:
            t = mid + half*abscissa
            q = half*weight*_transverse_ordinate(t, h0, h1, lower, upper, side)
            result += q
            moment += q * (t-a)
        if result <= 1e-12:
            continue
        interval = b - a
        q0 = 4*result/interval - 6*moment/interval**2
        q1 = 6*moment/interval**2 - 2*result/interval
        if min(q0, q1) < 0:
            # Un rectángulo centrado en el centro de presión conserva
            # los dos momentos sin introducir presiones de signo opuesto.
            centroid = a + moment/result
            radius = min(centroid-a, b-centroid)
            yield centroid-radius, centroid+radius, result/(2*radius), result/(2*radius)
        else:
            yield a, b, q0, q1


def _add_resultant(case, f, u, z, position, axis, pressure):
    point = (position, u, z) if axis == 0 else (u, position, z)
    if axis == 0:
        vector = (f, 0, 0, 0, point[2]*f, -point[1]*f)
    else:
        vector = (0, f, 0, -point[2]*f, 0, point[0]*f)
    return [old + value for old, value in zip(case, vector)]


def plan_wall_wind(frame, schedule):
    bottom = schedule["pedestal_elevation_m"]
    cases = []
    for case in schedule["cases"]:
        loads = []
        total, theoretical = [0.0]*6, [0.0]*6
        for surface in case["steel_wall_surfaces"]:
            normal = surface["normal_out"]
            vertices = surface["vertices_m"]
            axis = 0 if normal[0] else 1
            tangent = 1 - axis
            projected = [p[tangent] for p in vertices]
            position = vertices[0][axis]
            lower = min(p[2] for p in vertices)-bottom
            upper = max(p[2] for p in vertices)-bottom
            pressure = -normal[axis]*surface["pressure_kN_m2"]
            local = [0.0]*6
            for left, right in _panels(frame, axis, position, bottom, min(projected), max(projected)):
                width = right[0]-left[0]
                if width <= 0.001:
                    raise ValueError("Hay columnas superpuestas en el ancho de la fachada.")
                for side, (u,h,number) in enumerate((left,right)):
                    for a,b,q0,q1 in _local_diagram(left[1], right[1], lower, upper, side):
                        # q0 y q1 son áreas tributarias por unidad de t y de ancho.
                        v0, v1 = q0*pressure*width/h, q1*pressure*width/h
                        n0 = tuple(1000*v0 if i == axis else 0.0 for i in range(3))
                        n1 = tuple(1000*v1 if i == axis else 0.0 for i in range(3))
                        loads.append(WallLineLoad(number,a,b,n0,n1))
                        f = (v0+v1)*(b-a)*h/2
                        t = a+(b-a)*(v0+2*v1)/(3*(v0+v1))
                        local = _add_resultant(local, f, u, bottom+t*h, position, axis, pressure)
            expected = surface["resultant_kN"] + surface["moment_origin_kNm"]
            if any(not isclose(a, b, rel_tol=0.001, abs_tol=0.02) for a,b in zip(local, expected)):
                raise ValueError(f"{surface['id']}: resultante de fachada {local} frente a {expected}.")
            total = [a+b for a,b in zip(total,local)]
            theoretical = [a+b for a,b in zip(theoretical,expected)]
        cases.append({
            "id": case["id"], "loads": loads, "wall_force_moment": total, "wall_target": theoretical,
            "lower_wall_force_moment": case["lower_wall_force_moment"],
        })
    return cases
