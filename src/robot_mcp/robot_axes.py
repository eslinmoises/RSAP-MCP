"""Orientación verificada de los ejes locales de una barra de Robot."""

from math import atan2, degrees, hypot


def _dot(a, b):
    return sum(u * v for u, v in zip(a, b))


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def orient_bar(bar, desired_z):
    """Gira desde la matriz actual, incluida la orientación de catálogo."""
    local = bar.GetLocalMtx()
    local_x, local_z = local[:3], local[6:9]
    correction = degrees(atan2(_dot(local_x, _cross(local_z, desired_z)), _dot(local_z, desired_z)))
    bar.Gamma = (bar.Gamma + correction) % 360
    local_z = bar.GetLocalMtx()[6:9]
    alignment = _dot(local_z, desired_z) / hypot(*desired_z)
    if alignment < 1 - 1e-8:
        raise RuntimeError(f"El eje Z de la barra Robot {bar.Number} no coincide: {alignment:.9f}.")
    return alignment
