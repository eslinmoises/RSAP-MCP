"""El caso de la guía es el script `guide_beam`."""

from __future__ import annotations

from robot_mcp.scripts_runner import run_script

SCHEMA = "rsap.robot.guide_beam.v1"


def create_guide_beam(*, allow_new_project: bool) -> dict:
    payload = run_script(
        "guide_beam",
        {},
        allow_new_project=allow_new_project,
        dry_run=False,
    )
    payload.setdefault("schema", SCHEMA)
    return payload
