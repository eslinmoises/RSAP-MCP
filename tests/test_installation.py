from robot_mcp.installation import TLB_PATH, installation_status


def test_type_library_exists():
    status = installation_status()
    assert status["type_library_exists"] is True
    assert status["type_library"] == str(TLB_PATH)
    assert status["progid"] == "Robot.Application"
    assert status["progid_registered"] is True
    assert 2026 in status["installed_years"]
    names = {item["name"]: item["exists"] for item in status["sdk_files"]}
    assert names["Getting Started Guide Robot API.pdf"] is True
    assert names["Robot API.chm"] is True
