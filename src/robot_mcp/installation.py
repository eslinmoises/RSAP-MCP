"""Estado de la instalación local de Robot. No abre el programa."""

from __future__ import annotations

import winreg
from pathlib import Path

AUTODESK = Path(r"C:\Program Files\Autodesk")
ROBOT_2026 = AUTODESK / "Robot Structural Analysis Professional 2026"
TLB_PATH = ROBOT_2026 / "Exe" / "robotom.tlb"
SDK_PATH = ROBOT_2026 / "SDK"
PROGID = "Robot.Application"

SDK_FILES = (
    "Read Me First.pdf",
    "Getting Started Guide Robot API.pdf",
    "Robot API.pdf",
    "Robot API.chm",
    "Robot API SteelDesign.pdf",
    "ROBOTSDK.html",
)


def _progid_registered(progid: str) -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, progid):
            return True
    except OSError:
        return False


def _installed_years() -> list[int]:
    years: list[int] = []
    if not AUTODESK.exists():
        return years
    for child in AUTODESK.iterdir():
        prefix = "Robot Structural Analysis Professional "
        if child.is_dir() and child.name.startswith(prefix):
            suffix = child.name.removeprefix(prefix)
            if suffix.isdigit():
                years.append(int(suffix))
    return sorted(years)


def installation_status() -> dict:
    sdk_files = [
        {"name": name, "exists": (SDK_PATH / name).is_file()}
        for name in SDK_FILES
    ]
    return {
        "ok": TLB_PATH.is_file(),
        "progid": PROGID,
        "progid_registered": _progid_registered(PROGID),
        "type_library": str(TLB_PATH),
        "type_library_exists": TLB_PATH.is_file(),
        "sdk_directory": str(SDK_PATH),
        "sdk_files": sdk_files,
        "installed_years": _installed_years(),
        "working_year": 2026,
    }
