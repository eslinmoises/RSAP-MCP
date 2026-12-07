"""Convierte la extracción analítica de Revit en un pórtico conectado."""

from __future__ import annotations

from dataclasses import dataclass
from math import dist, isfinite

Point = tuple[float, float, float]
FIXED_END = (False,) * 6


@dataclass(frozen=True)
class Segment:
    source_id: str
    start: int
    end: int
    section: str
    material: str
    role: str
    local_z: Point
    releases: tuple[bool, ...]


@dataclass(frozen=True)
class Frame:
    nodes: dict[int, Point]
    bars: list[Segment]
    supports: dict[int, tuple[bool, ...]]


def _point(values: list[float]) -> Point:
    x, y, z = map(float, values)
    if not all(map(isfinite, (x, y, z))):
        raise ValueError(f"Coordenadas no finitas: {values}")
    return x, y, z


def _interior_nodes(
    nodes: dict[int, Point], start: int, end: int, tol: float,
) -> list[int]:
    a, b = nodes[start], nodes[end]
    direction = tuple(v - u for u, v in zip(a, b))
    length_squared = dist(a, b) ** 2
    contacts = []
    for number, p in nodes.items():
        if number in (start, end):
            continue
        parameter = sum((v - u) * d for v, u, d in zip(p, a, direction)) / length_squared
        if 0 < parameter < 1:
            projection = tuple(u + parameter * d for u, d in zip(a, direction))
            if dist(p, projection) <= tol:
                contacts.append((parameter, number))
    return [number for _, number in sorted(contacts)]


def intermediate_contacts(frame: Frame, tolerance_mm: float = 0.1) -> dict[int, list[int]]:
    contacts = {}
    for number, bar in enumerate(frame.bars, 1):
        interior = _interior_nodes(frame.nodes, bar.start, bar.end, tolerance_mm)
        if interior:
            contacts[number] = interior
    return contacts


def _release(values: list[bool]) -> tuple[bool, ...]:
    result = tuple(values)
    if len(result) != 6 or not all(isinstance(value, bool) for value in result):
        raise ValueError(f"Liberación inválida: {values}")
    return result


def build_frame(source: dict, tolerance_mm: float = 0.1) -> Frame:
    if not isfinite(tolerance_mm) or tolerance_mm <= 0:
        raise ValueError("La tolerancia debe ser positiva y finita.")
    if not source["bars"]:
        raise ValueError("El modelo de origen no contiene barras.")
    nodes: dict[int, Point] = {}
    member_ends = {}
    for member in source["bars"]:
        source_id = member["id"]
        if source_id in member_ends:
            raise ValueError(f"Identificador Revit duplicado: {source_id}")
        ends = []
        for side in ("start", "end"):
            p = _point(member[side])
            matches = [number for number, other in nodes.items() if dist(p, other) <= tolerance_mm]
            if len(matches) > 1:
                raise ValueError(f"Nudo ambiguo en barra {source_id}, extremo {side}.")
            if not matches:
                number = len(nodes) + 1
                nodes[number] = p
                matches = [number]
            ends.append(matches[0])
        if ends[0] == ends[1]:
            raise ValueError(f"Barra degenerada: {source_id}")
        member_ends[source_id] = ends

    segments = []
    occupied = {}
    for member in source["bars"]:
        source_id = member["id"]
        start, end = member_ends[source_id]
        releases = member["release"]
        start_release, end_release = _release(releases["start"]), _release(releases["end"])
        key = tuple(sorted((start, end)))
        if key in occupied:
            raise ValueError(f"Barras superpuestas: {occupied[key]} y {source_id}.")
        occupied[key] = source_id
        segments.append(Segment(
            source_id, start, end, member["section"], member["material"],
            member["role"], _point(member["basis_z"]), start_release + end_release,
        ))

    supports = {}
    for support in source["supports"]:
        p = _point(support["point"])
        matches = [number for number, node in nodes.items() if dist(p, node) <= tolerance_mm]
        if len(matches) != 1:
            raise ValueError(f"Apoyo {support['id']} con {len(matches)} nudos candidatos.")
        values = support["restraint"]
        fixed, free = source["fixed"], source["free"]
        if len(values) != 6 or any(value not in (fixed, free) for value in values):
            raise ValueError(f"Apoyo {support['id']} tiene una condición sin equivalencia.")
        mask = tuple(value == fixed for value in values)
        number = matches[0]
        if number in supports and supports[number] != mask:
            raise ValueError(f"Apoyos incompatibles en el nudo {number}.")
        supports[number] = mask
    return Frame(nodes, segments, supports)
