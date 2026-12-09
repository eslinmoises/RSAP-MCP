"""Añade espectros a una copia RTD usando el caso modal activo.

Parámetros: base, output, modal_case y spectra. Cada espectro contiene number,
name, axis (X/Y/Z) y points_si con pares de período en s y aceleración en m/s².
El script guarda la definición. El cálculo se ejecuta por separado en Robot.
"""

from math import isclose, isfinite
from pathlib import Path

I_CN_SEISMIC = 6
I_CAT_DYNAMIC_MODAL = 11
I_CAT_DYNAMIC_SPECTRAL = 12
I_SAX_PERIOD = 0
I_SAY_ACCELERATION = 1
I_MCT_CQC = 1
STANDARD_GRAVITY = 9.80665


def _read_definitions(spectra, modal_number):
    numbers = set()
    definitions = []
    for spectrum in spectra:
        number = spectrum["number"]
        name = spectrum["name"].strip()
        axis = spectrum["axis"].upper()
        points = [(float(period), float(acceleration)) for period, acceleration in spectrum["points_si"]]
        if type(number) is not int or number <= modal_number or number in numbers:
            raise ValueError(f"Número de caso espectral inválido o repetido: {number}.")
        if not name or axis not in ("X", "Y", "Z"):
            raise ValueError(f"Indica un nombre y un eje X, Y o Z para el caso {number}.")
        if (len(points) < 2 or any(not isfinite(p) or p < 0 for pair in points for p in pair)
                or any(first[0] >= second[0] for first, second in zip(points, points[1:]))
                or not any(acceleration > 0 for _, acceleration in points)):
            raise ValueError(f"Ordenadas inválidas o períodos sin orden estricto en el caso {number}.")
        definitions.append((number, name, axis, points))
        numbers.add(number)
    if not definitions:
        raise ValueError("Indica al menos un espectro.")
    return definitions


def _set_spectrum(case, name, axis, points, damping):
    parameters = case.GetAnalysisParams()
    spectrum = parameters.Spectrum
    spectrum.Name = name
    spectrum.Damping = damping
    spectrum.AbscissaXAxis = I_SAX_PERIOD
    spectrum.OrdinateYAxis = I_SAY_ACCELERATION
    spectrum.AbscissaXAxisLogarithmicScale = False
    spectrum.OrdinateYAxisLogarithmicScale = False
    spectrum.Points.Clear()
    for period, acceleration_si in points:
        spectrum.Points.Add(period, acceleration_si / STANDARD_GRAVITY)
    excitation = parameters.ExcitationDir
    excitation.UseNormalized = False
    expected = tuple(STANDARD_GRAVITY if direction == axis else 0.0 for direction in "XYZ")
    excitation.X, excitation.Y, excitation.Z = expected
    excitation.CombType = I_MCT_CQC
    case.SetAnalysisParams(parameters)
    stored = case.GetAnalysisParams()
    direction = stored.ExcitationDir
    if (stored.Spectrum.Points.Count != len(points) or direction.CombType != I_MCT_CQC
            or any(not isclose(getattr(direction, component), value)
                   for component, value in zip("XYZ", expected))):
        raise RuntimeError(f"Robot no conservó la configuración espectral de {name}.")


def run(model, params):
    modal_number = params["modal_case"]
    if type(modal_number) is not int or modal_number < 1:
        raise ValueError("Indica el número positivo del caso modal.")
    definitions = _read_definitions(params["spectra"], modal_number)
    damping = float(params.get("damping", 0.05))
    if not 0 <= damping < 1:
        raise ValueError("Indica el amortiguamiento como fracción, por ejemplo 0.05.")
    base = Path(params["base"]).resolve(strict=True)
    output = Path(params["output"]).resolve()
    if output.suffix.lower() != ".rtd" or output.exists():
        raise ValueError(f"Se necesita una ruta RTD de destino nueva: {output}.")
    project = model.robot.Project
    if not project.FileName or Path(project.FileName).resolve() != base:
        raise RuntimeError("El RTD de origen debe estar activo en Robot.")
    cases = project.Structure.Cases
    if not cases.Exist(modal_number) or cases.Get(modal_number).AnalizeType != I_CAT_DYNAMIC_MODAL:
        raise RuntimeError("El caso indicado no es modal.")
    all_cases = cases.GetAll()
    for index in range(1, all_cases.Count + 1):
        case = all_cases.Get(index)
        if case.AnalizeType == I_CAT_DYNAMIC_MODAL and case.Number != modal_number:
            raise RuntimeError("El modelo debe tener un único caso modal para esta importación.")
    if any(cases.Exist(number) for number, *_ in definitions):
        raise RuntimeError("Algún número de caso espectral ya existe en Robot.")
    try:
        for number, name, axis, points in definitions:
            case = cases.CreateSimple(number, name, I_CN_SEISMIC, I_CAT_DYNAMIC_SPECTRAL)
            _set_spectrum(case, name, axis, points, damping)
        project.SaveAs(str(output))
        if not output.is_file() or output.stat().st_size == 0:
            raise RuntimeError(f"Robot no guardó {output}.")
    except Exception:
        for number, *_ in reversed(definitions):
            if cases.Exist(number):
                cases.Delete(number)
        raise
    return {"output": str(output), "calculated": False, "cases": [
        {"number": number, "name": name, "axis": axis, "points": len(points)}
        for number, name, axis, points in definitions
    ]}
