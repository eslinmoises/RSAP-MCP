"""SOLO LECTURA. Mide los ejes y desfases de vigas fisicas para Robot.

params:
    documento   titulo exacto del documento activo
    ids         lista de ids de elementos fisicos
"""

MM = 304.8


def xyz(point, factor=1):
    return [round(v * factor, 8) for v in (point.X, point.Y, point.Z)]


def _read(instance, name, measurement=False):
    parameter = instance.LookupParameter(name)
    if parameter is None:
        return None
    return parameter.AsDouble() * MM if measurement else parameter.AsValueString()


def run(doc, params):
    if doc.Title != params["documento"]:
        raise ValueError("Documento activo inesperado: " + doc.Title)
    items = []
    skipped = []
    for identifier in params["ids"]:
        instance = doc.GetElement(DB.ElementId(Int64(identifier)))
        if not isinstance(instance, DB.FamilyInstance) or not isinstance(instance.Location, DB.LocationCurve):
            skipped.append(str(identifier))
            continue
        curve = instance.Location.Curve
        if not isinstance(curve, DB.Line):
            skipped.append(str(identifier))
            continue
        transform = instance.GetTransform()
        items.append(dict(
            id=str(identifier), section=DB.Element.Name.GetValue(instance.Symbol),
            comment=_read(instance, "Comments"),
            start=xyz(curve.GetEndPoint(0), MM), end=xyz(curve.GetEndPoint(1), MM),
            basis_x=xyz(transform.BasisX), basis_y=xyz(transform.BasisY), basis_z=xyz(transform.BasisZ),
            yz_justification=_read(instance, "yz Justification"),
            y_justification=_read(instance, "y Justification"),
            z_justification=_read(instance, "z Justification"),
            y_offset_mm=_read(instance, "y Offset Value", True),
            z_offset_mm=_read(instance, "z Offset Value", True),
        ))
    return dict(model=doc.Title, items=items, skipped=skipped)
