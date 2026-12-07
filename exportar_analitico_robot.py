"""SOLO LECTURA. Extrae ejes, sistemas locales, secciones y apoyos para Robot.

params:
    documento   titulo exacto del documento activo
    offset      primer miembro del lote, defecto 0
    limit       miembros por lote, defecto 50
"""

MM = 304.8
DOF = ("Fx", "Fy", "Fz", "Mx", "My", "Mz")
SUPPORT_DOF = ("X", "Y", "Z", "ROT_X", "ROT_Y", "ROT_Z")


def xyz(point, scale=1):
    return [round(value * scale, 8) for value in (point.X, point.Y, point.Z)]


def run(doc, params):
    if doc.Title != params["documento"]:
        raise ValueError("Documento activo inesperado: " + doc.Title)
    structure = DB.Structure
    members = sorted(DB.FilteredElementCollector(doc).OfClass(structure.AnalyticalMember),
                     key=lambda member: member.Id.Value)
    offset = int(params.get("offset", 0))
    limit = int(params.get("limit", 50))
    associations = structure.AnalyticalToPhysicalAssociationManager
    associations = associations.GetAnalyticalToPhysicalAssociationManager(doc)
    bars = []
    for member in members[offset:offset + limit]:
        curve = member.GetCurve()
        if not isinstance(curve, DB.Line):
            raise ValueError("Curva no lineal: " + str(member.Id.Value))
        section = doc.GetElement(member.SectionTypeId)
        physical = associations.GetAssociatedElementId(member.Id)
        transform = member.GetTransform()
        releases = {}
        for release in member.GetReleaseConditions():
            end = "start" if release.Start else "end"
            releases[end] = [bool(getattr(release, name)) for name in DOF]
        bars.append(dict(id=str(member.Id.Value), physical=str(physical.Value),
                         start=xyz(curve.GetEndPoint(0), MM), end=xyz(curve.GetEndPoint(1), MM),
                         basis_y=xyz(transform.BasisY), basis_z=xyz(transform.BasisZ),
                         rotation_rad=member.CrossSectionRotation, release=releases,
                         role=str(member.StructuralRole), section=DB.Element.Name.GetValue(section),
                         material=member.LookupParameter("Structural Material").AsValueString()))
    supports = []
    if offset == 0:
        for support in DB.FilteredElementCollector(doc).OfClass(structure.BoundaryConditions):
            conditions = [support.get_Parameter(getattr(DB.BuiltInParameter, "BOUNDARY_DIRECTION_" + d))
                          for d in SUPPORT_DOF]
            supports.append(dict(id=str(support.Id.Value), point=xyz(support.Point, MM),
                                 restraint=[condition.AsInteger() for condition in conditions]))
    return dict(model=doc.Title, total=len(members), bars=bars, supports=supports,
                fixed=int(structure.TranslationRotationValue.Fixed),
                free=int(structure.TranslationRotationValue.Release))
