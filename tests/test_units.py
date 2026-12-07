from robot_mcp.units import mm_per_project_unit, mm_to_project, project_to_mm


def test_meters_and_millimeters():
    assert mm_to_project(3000, "m") == 3
    assert mm_to_project(3000, "Metros") == 3
    assert project_to_mm(3, "m") == 3000
    assert mm_to_project(500, "mm") == 500


def test_unknown_unit_is_refused():
    assert mm_per_project_unit("codos") is None
