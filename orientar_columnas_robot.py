"""SOLO LECTURA. Mide la normal a las alas de las columnas I fisicas.

params:
    documento   titulo exacto del documento activo
    ids         ids fisicos de las columnas
"""


def _solids(geometry):
    for obj in geometry:
        if isinstance(obj, DB.Solid) and obj.Faces.Size:
            yield obj
        elif isinstance(obj, DB.GeometryInstance):
            for solid in _solids(obj.GetInstanceGeometry()):
                yield solid


def run(doc, params):
    if doc.Title != params["documento"]:
        raise ValueError("Documento activo inesperado: " + doc.Title)
    options = DB.Options()
    options.DetailLevel = DB.ViewDetailLevel.Fine
    items = []
    for identifier in params["ids"]:
        element = doc.GetElement(DB.ElementId(Int64(identifier)))
        all_faces = [face for solid in _solids(element.get_Geometry(options)) for face in solid.Faces]
        points = [point for face in all_faces for point in face.Triangulate().Vertices]
        faces = []
        for face in all_faces:
            if not isinstance(face, DB.PlanarFace) or abs(face.FaceNormal.Z) >= 0.001:
                continue
            normal = face.FaceNormal
            extreme = max(normal.DotProduct(point) for point in points)
            if abs(extreme - normal.DotProduct(face.Origin)) < 0.001:
                faces.append(face)
        if not faces:
            raise ValueError("Sin caras verticales en columna " + str(identifier))
        face = max(faces, key=lambda plane: plane.Area)
        normal = face.FaceNormal
        items.append(dict(physical=str(identifier), flange_normal=[normal.X, normal.Y, normal.Z],
                          face_area_m2=round(face.Area * 0.09290304, 8),
                          type=DB.Element.Name.GetValue(doc.GetElement(element.GetTypeId()))))
    return dict(model=doc.Title, columns=items)
