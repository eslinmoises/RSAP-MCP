"""Conversión milímetro → unidad de longitud del proyecto de Robot.

Las herramientas reciben milímetros. El nombre de la unidad sale de Robot;
si no está reconocido, no se escribe geometría.
"""

from __future__ import annotations

_MM_PER_UNIT = {
    "m": 1000.0,
    "metro": 1000.0,
    "metros": 1000.0,
    "mm": 1.0,
    "milimetro": 1.0,
    "milimetros": 1.0,
    "cm": 10.0,
    "centimetro": 10.0,
    "centimetros": 10.0,
    "ft": 304.8,
    "in": 25.4,
}


def _key(unit_name: str) -> str:
    folded = unit_name.strip().lower()
    for source, target in (("á", "a"), ("é", "e"), ("í", "i"), ("ó", "o"), ("ú", "u")):
        folded = folded.replace(source, target)
    return folded


def mm_per_project_unit(unit_name: str) -> float | None:
    return _MM_PER_UNIT.get(_key(unit_name))


def mm_to_project(millimeters: float, unit_name: str) -> float:
    factor = mm_per_project_unit(unit_name)
    if factor is None:
        raise ValueError(
            f"La unidad de longitud del proyecto es {unit_name!r} y no hay conversión "
            "desde milímetros. No se crea geometría."
        )
    return millimeters / factor


def project_to_mm(value: float, unit_name: str) -> float:
    factor = mm_per_project_unit(unit_name)
    if factor is None:
        raise ValueError(f"Unidad de longitud no reconocida: {unit_name!r}.")
    return value * factor
