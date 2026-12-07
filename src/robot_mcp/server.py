"""Servidor MCP local de Autodesk Robot Structural Analysis."""

from __future__ import annotations

import json
import logging
import sys
from enum import Enum
from typing import Any

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field

from robot_mcp.guide_beam import create_guide_beam
from robot_mcp.installation import installation_status
from robot_mcp.scripts_runner import list_scripts, run_script
from robot_mcp.structure import create_bar, read_structure, read_units

logging.basicConfig(level=logging.INFO, stream=sys.stderr, format="%(name)s %(levelname)s %(message)s")

mcp = FastMCP("robot_mcp")


class ResponseFormat(str, Enum):
    MARKDOWN = "markdown"
    JSON = "json"


class InstallationInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    response_format: ResponseFormat = Field(
        default=ResponseFormat.MARKDOWN,
        description="markdown para leer el estado, json para procesarlo",
    )


class EmptyInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    response_format: ResponseFormat = Field(
        default=ResponseFormat.MARKDOWN,
        description="markdown para leer el listado, json para procesarlo",
    )


class RunScriptInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(
        ...,
        description="Nombre del script, sin ruta ni '..'. Ejemplo: 'guide_beam'. Lista antes con robot_list_scripts.",
    )
    params: dict[str, Any] = Field(
        default_factory=dict,
        description="Argumentos que recibe run(model, params). Ejemplo: {}",
    )
    allow_new_project: bool = Field(
        ...,
        description="true permite Project.New y sustituye el proyecto abierto en Robot. Ejemplo: true",
    )
    dry_run: bool = Field(
        default=False,
        description="true solo comprueba que el script define run(model, params) y no abre Robot",
    )
    response_format: ResponseFormat = Field(
        default=ResponseFormat.MARKDOWN,
        description="markdown para leer el resultado, json para procesarlo",
    )


class Point3D(BaseModel):
    model_config = ConfigDict(extra="forbid")

    x: float = Field(..., description="Coordenada X en milímetros")
    y: float = Field(..., description="Coordenada Y en milímetros")
    z: float = Field(..., description="Coordenada Z en milímetros")


class StructureInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    limit: int = Field(default=20, ge=1, le=100, description="Máximo de nudos y de barras a devolver")
    offset: int = Field(default=0, ge=0, description="Cuántos elementos saltar")
    response_format: ResponseFormat = Field(
        default=ResponseFormat.MARKDOWN,
        description="markdown para leer el modelo, json para procesarlo",
    )


class CreateBarInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    start: Point3D = Field(..., description="Extremo inicial de la barra, en milímetros")
    end: Point3D = Field(..., description="Extremo final de la barra, en milímetros")
    section_name: str | None = Field(
        default=None,
        description="Nombre de una sección ya guardada en el proyecto. Ejemplo: 'HEA 340'",
    )
    response_format: ResponseFormat = Field(
        default=ResponseFormat.MARKDOWN,
        description="markdown para leer la barra creada, json para procesarla",
    )


class GuideBeamInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    allow_new_project: bool = Field(
        ...,
        description=(
            "true crea un proyecto nuevo I_PT_FRAME_2D y sustituye el que esté abierto en Robot. "
            "Ejemplo: true"
        ),
    )
    response_format: ResponseFormat = Field(
        default=ResponseFormat.MARKDOWN,
        description="markdown para leer el resultado, json para procesarlo",
    )


def _render(payload: dict, response_format: ResponseFormat, title: str) -> str:
    if response_format == ResponseFormat.JSON:
        return json.dumps(payload, ensure_ascii=False, indent=2)
    lines = [f"# {title}", ""]
    for key, value in payload.items():
        if isinstance(value, (dict, list)):
            rendered = json.dumps(value, ensure_ascii=False)
        else:
            rendered = str(value)
        lines.append(f"- **{key}:** {rendered}")
    return "\n".join(lines)


@mcp.tool(
    name="robot_get_installation",
    annotations=ToolAnnotations(
        title="Estado de la instalación de Robot",
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
def robot_get_installation(params: InstallationInput) -> str:
    """Comprueba robotom.tlb, el ProgID Robot.Application y los documentos del SDK 2026.

    No abre Robot. La ruta de trabajo es Robot Structural Analysis Professional 2026.
    """
    return _render(installation_status(), params.response_format, "Instalación de Robot")


@mcp.tool(
    name="robot_list_scripts",
    annotations=ToolAnnotations(
        title="Listar scripts de modelado",
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
def robot_list_scripts(params: EmptyInput) -> str:
    """Lista los scripts de `scripts/`. Cada uno define run(model, params).

    No abre Robot. El nombre que devuelve es el que acepta robot_run_script.
    """
    return _render(list_scripts(), params.response_format, "Scripts de Robot")


@mcp.tool(
    name="robot_run_script",
    annotations=ToolAnnotations(
        title="Ejecutar script de modelado",
        readOnlyHint=False,
        destructiveHint=True,
        idempotentHint=False,
        openWorldHint=True,
    ),
)
def robot_run_script(params: RunScriptInput) -> str:
    """Ejecuta un script de modelado ya guardado en `scripts/`.

    No acepta código fuente. Con dry_run solo comprueba el punto de entrada.
    Si el script falla después de crear un proyecto, ese proyecto se cierra.
    """
    payload = run_script(
        params.name,
        params.params,
        allow_new_project=params.allow_new_project,
        dry_run=params.dry_run,
    )
    return _render(payload, params.response_format, f"Script {params.name}")


@mcp.tool(
    name="robot_get_units",
    annotations=ToolAnnotations(
        title="Unidad de longitud del proyecto",
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=True,
    ),
)
def robot_get_units(params: InstallationInput) -> str:
    """Lee la unidad de longitud del proyecto abierto en Robot.

    No arranca Robot. Si la unidad no está reconocida, las altas en milímetros se rechazan.
    """
    return _render(read_units(), params.response_format, "Unidades de Robot")


@mcp.tool(
    name="robot_get_structure",
    annotations=ToolAnnotations(
        title="Leer nudos y barras",
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=True,
    ),
)
def robot_get_structure(params: StructureInput) -> str:
    """Devuelve nudos y barras del proyecto abierto, en milímetros.

    Es el paso de comprobación después de modelar. No arranca Robot.
    """
    payload = read_structure(params.limit, params.offset)
    return _render(payload, params.response_format, "Estructura de Robot")


@mcp.tool(
    name="robot_create_bar",
    annotations=ToolAnnotations(
        title="Crear una barra",
        readOnlyHint=False,
        destructiveHint=False,
        idempotentHint=False,
        openWorldHint=True,
    ),
)
def robot_create_bar(params: CreateBarInput) -> str:
    """Crea una barra entre dos puntos en milímetros, en el proyecto ya abierto.

    Reutiliza un nudo que ya esté en ese punto. No arranca Robot ni crea un proyecto nuevo.
    Varias barras acopladas van en un script, no en una ráfaga de esta herramienta.
    """
    payload = create_bar(
        (params.start.x, params.start.y, params.start.z),
        (params.end.x, params.end.y, params.end.z),
        params.section_name,
    )
    return _render(payload, params.response_format, "Barra creada")


@mcp.tool(
    name="robot_create_guide_beam",
    annotations=ToolAnnotations(
        title="Viga de la guía de la API",
        readOnlyHint=False,
        destructiveHint=True,
        idempotentHint=False,
        openWorldHint=True,
    ),
)
def robot_create_guide_beam(params: GuideBeamInput) -> str:
    """Crea la viga biapoyada de la guía, aplica peso propio, calcula y lee MY.

    Usa el proyecto I_PT_FRAME_2D, nudos 1 y 2, barra 1, caso 1 y la posición 0,5.
    Deja Robot visible y no lo cierra. Hace falta allow_new_project=true porque
    Project.New sustituye el proyecto abierto.
    """
    payload = create_guide_beam(allow_new_project=params.allow_new_project)
    return _render(payload, params.response_format, "Viga de la guía")


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
