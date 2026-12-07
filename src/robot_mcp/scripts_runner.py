"""Scripts de modelado con nombre.

No se acepta código fuente por la herramienta: solo un nombre de archivo en
`scripts/`. Si el script falla después de crear un proyecto, se cierra sin guardar.
"""

from __future__ import annotations

import importlib.util
import logging
import re
from pathlib import Path

from robot_mcp.model import RobotModel, connect
from robot_mcp.session import run_on_robot_thread

logger = logging.getLogger("robot_mcp")

SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "scripts"
_NAME = re.compile(r"[a-z][a-z0-9_]*")


def _description(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    if not text.startswith('"""'):
        return ""
    end = text.find('"""', 3)
    if end < 0:
        return ""
    return " ".join(text[3:end].split())


def list_scripts() -> dict:
    items = []
    if SCRIPTS_DIR.is_dir():
        for path in sorted(SCRIPTS_DIR.glob("*.py")):
            if path.name.startswith("_"):
                continue
            items.append(
                {
                    "name": path.stem,
                    "size_bytes": path.stat().st_size,
                    "description": _description(path),
                }
            )
    return {"scripts_dir": str(SCRIPTS_DIR), "scripts": items}


def _load(name: str):
    if not _NAME.fullmatch(name):
        raise ValueError(
            "El nombre del script solo admite minúsculas, números y _. "
            "Sin ruta ni '..'. Lista los scripts antes de ejecutarlo."
        )
    path = (SCRIPTS_DIR / f"{name}.py").resolve()
    if path.parent != SCRIPTS_DIR.resolve() or not path.is_file():
        raise FileNotFoundError(
            f"No existe el script {name}. Usa robot_list_scripts para ver los nombres."
        )
    spec = importlib.util.spec_from_file_location(f"robot_script_{name}", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"No se pudo cargar el script {name}.")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if not callable(getattr(module, "run", None)):
        raise TypeError(f"El script {name} debe definir run(model, params).")
    return module


def _execute(module, params: dict, allow_new_project: bool) -> dict:
    robot = connect()
    model = RobotModel(robot, allow_new_project=allow_new_project)
    try:
        result = module.run(model, params)
        return {
            "ok": True,
            "result": result,
            "robot": model.state(),
        }
    except Exception:
        if model.created_project:
            try:
                robot.Project.Close()  # type: ignore[attr-defined]
            except Exception:  # noqa: BLE001
                logger.exception("No se pudo cerrar el proyecto a medias")
        raise
    finally:
        try:
            robot.Interactive = True  # type: ignore[attr-defined]
        except Exception:  # noqa: BLE001
            logger.exception("No se pudo restaurar Interactive")


def run_script(name: str, params: dict | None, *, allow_new_project: bool, dry_run: bool) -> dict:
    try:
        module = _load(name)
    except (ValueError, FileNotFoundError, TypeError, RuntimeError) as exc:
        return {"ok": False, "script": name, "error": str(exc), "next_step": "Revisa el nombre con robot_list_scripts."}

    if dry_run:
        return {
            "ok": True,
            "script": name,
            "dry_run": True,
            "description": (module.__doc__ or "").strip(),
            "entrypoint": "run(model, params)",
        }

    if not allow_new_project:
        return {
            "ok": False,
            "script": name,
            "dry_run": False,
            "next_step": (
                "Un script puede llamar a Project.New y sustituir el proyecto abierto. "
                "Vuelve a llamar con allow_new_project=true solo si ese reemplazo es aceptable."
            ),
        }

    try:
        payload = run_on_robot_thread(lambda: _execute(module, params or {}, allow_new_project))
    except Exception as exc:  # noqa: BLE001
        logger.exception("Fallo el script %s", name)
        message = str(exc)
        excepinfo = getattr(exc, "excepinfo", None)
        if excepinfo and len(excepinfo) > 2 and excepinfo[2]:
            message = str(excepinfo[2])
        return {
            "ok": False,
            "script": name,
            "error": message,
            "next_step": "Comprueba que Robot 2026 abre en esta máquina y tiene licencia.",
        }
    payload["script"] = name
    payload["dry_run"] = False
    return payload
