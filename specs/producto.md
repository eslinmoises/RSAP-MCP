# Producto — MCP de Robot Structural Analysis

Estado: **borrador**. Describe este repositorio. No autoriza implementación.

## Problema

El cálculo estructural en acero se hace en Robot. El ingeniero necesita dirigirlo desde un agente de IA: definir geometría por script, asignar cargas, calcular y leer resultados. Este repositorio es ese servidor MCP.

## Lugar en el flujo

El objetivo de trabajo sigue siendo la integración entre cálculo, modelo constructivo, uniones y detallado de taller. Revit, Tekla, Advance Steel e IDEA StatiCa se desarrollarán como otros proyectos MCP. Este repositorio les deja un modelo calculado en Robot y sus resultados. No habla con esos programas.

## Usuario

Ingeniero estructural que proyecta en acero y dirige Robot desde un agente en esta máquina.

## Clientes

El mismo servidor atiende, con las mismas operaciones:

- Claude Code
- Codex
- Cursor
- Google Antigravity

## Qué hace este MCP

1. Recibe un script paramétrico con la geometría y las cargas.
2. Construye ese modelo en Robot por la API (`robotom.tlb`).
3. Lanza el cálculo.
4. Devuelve resultados de barras, nudos y el estado del cálculo.
5. Más adelante, y solo con un spec aceptado, puede generar la memoria a partir de esos resultados de Robot.

## Qué queda en otros proyectos

| Complemento | Proyecto |
| --- | --- |
| Modelo de Revit | Otro MCP |
| Modelo constructivo y taller en Tekla o Advance Steel | Otro MCP |
| Verificación de uniones en IDEA StatiCa | Otro MCP |
| Orquestación entre esos MCP | Fuera de este repositorio |

## Viabilidad de Robot

La guía `SDK\Getting Started Guide Robot API.pdf` declara la API para automatizar tareas, modelar estructuras, importar datos, integrar otros programas, interpretar resultados y crear informes. El modelo de objetos cubre geometría, cargas, cálculo y resultados. El diseño de acero tiene `SDK\Robot API SteelDesign.pdf`.

Dynamo para Robot 2026 (paquete «Structural Analysis for Dynamo» 3.4.2) configura un grafo, lo envía a Robot y lee resultados. Es un cliente del mismo cálculo. Este servidor usa la API, que es el modelo de objetos completo documentado en `SDK\Robot API.pdf`.

La evidencia leída está en `specs/000-api-robot-2026.md`. El primer incremento es `specs/001-acceso-api-robot/spec.md`.

## Fuera de este producto

- Llamadas a Revit, Tekla, Advance Steel o IDEA StatiCa.
- Estructuras cuya disciplina principal sea el hormigón, hasta que un spec de Robot lo pida.
- Un cliente de IA distinto de los cuatro nombrados, hasta que un spec lo añada.
- Sustituir el motor de cálculo de Robot por un cálculo escrito en la suite.

## Preguntas abiertas

1. ¿La versión de trabajo es Robot 2026? En esta PC también están 2025 y 2027.
2. ¿El script paramétrico es el origen de la geometría y de las cargas que recibe Robot?
3. ¿La memoria de cálculo entra en este repositorio o en otro proyecto?
