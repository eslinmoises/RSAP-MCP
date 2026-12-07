from robot_mcp.scripts_runner import list_scripts, run_script


def test_list_includes_guide_beam():
    payload = list_scripts()
    names = [item["name"] for item in payload["scripts"]]
    assert "guide_beam" in names


def test_dry_run_does_not_require_robot():
    payload = run_script("guide_beam", {}, allow_new_project=False, dry_run=True)
    assert payload["ok"] is True
    assert payload["dry_run"] is True
    assert payload["entrypoint"] == "run(model, params)"


def test_path_is_rejected():
    payload = run_script("../guide_beam", {}, allow_new_project=True, dry_run=True)
    assert payload["ok"] is False


def test_run_without_permission_does_not_open_robot():
    payload = run_script("guide_beam", {}, allow_new_project=False, dry_run=False)
    assert payload["ok"] is False
    assert "allow_new_project" in payload["next_step"]
