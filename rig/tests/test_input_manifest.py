import json
from pathlib import Path

INPUT = Path(__file__).resolve().parent.parent / "pupilrig" / "input"


def _load(name):
    return json.loads((INPUT / name).read_text())


def test_actions_manifest():
    m = _load("actions.json")
    assert {a["name"]: a["type"] for a in m["actions"]} == {
        "/actions/rig/in/mind_wander": "boolean", "/actions/rig/in/stop": "boolean",
        "/actions/rig/out/haptic": "vibration"}
    assert m["action_sets"] == [{"name": "/actions/rig", "usage": "leftright"}]
    (binding,) = m["default_bindings"]
    assert binding["controller_type"] == "knuckles"
    assert (INPUT / binding["binding_url"]).is_file()


def test_knuckles_bindings():
    rig = _load("bindings_knuckles.json")["bindings"]["/actions/rig"]
    bound = {s["path"]: s["inputs"]["click"]["output"] for s in rig["sources"]}
    assert bound == {
        "/user/hand/left/input/a": "/actions/rig/in/mind_wander",
        "/user/hand/right/input/a": "/actions/rig/in/mind_wander",
        "/user/hand/left/input/b": "/actions/rig/in/stop",
        "/user/hand/right/input/b": "/actions/rig/in/stop"}
    assert all(s["mode"] == "button" for s in rig["sources"])
    assert {(h["path"], h["output"]) for h in rig["haptics"]} == {
        ("/user/hand/left/output/haptic", "/actions/rig/out/haptic"),
        ("/user/hand/right/output/haptic", "/actions/rig/out/haptic")}
    assert not any("grip" in p or "trigger" in p for p in bound)
