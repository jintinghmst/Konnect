"""The staged flow: the schematic is simulated and reviewed by the user before any layout,
and the board is verified again after layout."""
import json
import sys
from pathlib import Path

import pytest

SIM = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SIM))

from konnect_sim import design, tools  # noqa: E402

REQ = {"id": "R-01", "category": "Output ripple", "parameter": "Vout ripple", "condition": "Vin 24 V, Iout 1 A",
       "criterion": "<= 50 mVpp", "origin": "user"}
PART = {"role": "Output inductor", "part": "SRN6045TA-220M", "reasons": ["22 uH, Isat 3.3 A"], "requirements": ["R-01"]}


def _results(project: Path, n: int, statuses: dict, stage="schematic") -> Path:
    sch = next(project.glob("*.kicad_sch"))
    js = project / f"iteration{n}" / "sim" / "results" / design.RESULTS
    js.parent.mkdir(parents=True, exist_ok=True)
    checks = [{"name": name, "status": st, "result": f"{name} result", "to_complete": "",
               "assumptions": ["C1 ESL"] if st == "INCOMPLETE" else [], "layout": name.startswith("S-05")}
              for name, st in statuses.items()]
    js.write_text(json.dumps({"checks": checks, "notes": [], "suite": {
        "stage": stage, "schematic_sha256": design._sha(sch)}}), encoding="utf-8")
    return js


def _step(project) -> tuple[int, str]:
    s = tools.design_status(str(project))
    return s["stage"], s["next"]


def test_layout_waits_for_a_simulated_and_accepted_schematic(tmp_path):
    p = str(tmp_path)
    assert _step(tmp_path)[0] == 1
    tools.write_spec(p, "Buck", [REQ], documents=[])
    tools.approve_record(p, "specification", "user", "I accept", documents=[])
    assert _step(tmp_path) == (2, "select the parts (draft part selection) and draw the schematic (stage 2)")
    tools.write_part_selection(p, "Buck", [PART], documents=[])
    with pytest.raises(ValueError, match="draw the schematic"):
        tools.write_schematic_review(p, documents=[])
    sch = tmp_path / "buck.kicad_sch"
    sch.write_text("(kicad_sch v1)", encoding="utf-8")
    stage, nxt = _step(tmp_path)
    assert stage == 3 and "sim_verify" in nxt
    with pytest.raises(ValueError, match="simulate the schematic first"):
        tools.write_schematic_review(p, documents=[])

    # a FAIL in the schematic simulation blocks the review and the layout
    _results(tmp_path, 1, {"R-01 Output ripple": "PASS", "S-02 Inductor": "FAIL", "S-05 Layout": "INCOMPLETE"})
    stage, nxt = _step(tmp_path)
    assert stage == 3 and "FAILs S-02 Inductor" in nxt and "layout is blocked" in nxt
    rev = tools.write_schematic_review(p, documents=["md"])
    assert rev["fails"] == ["S-02 Inductor"] and rev["after_layout"] == ["S-05 Layout"]
    assert "must be fixed before layout" in Path(rev["markdown"]).read_text(encoding="utf-8")
    with pytest.raises(ValueError, match="FAIL checks: S-02 Inductor"):
        tools.approve_record(p, "schematic_review", "user", "go ahead", documents=[])

    # the parts are changed, the schematic redrawn and simulated again: no FAIL
    tools.write_part_selection(p, "Buck", [PART | {"part": "XAL6060-223"}], change="Isat 4 A inductor", documents=[])
    sch.write_text("(kicad_sch v2)", encoding="utf-8")
    assert "sim_verify" in _step(tmp_path)[1]                     # iteration 1 ran on the old schematic
    _results(tmp_path, 2, {"R-01 Output ripple": "PASS", "S-02 Inductor": "PASS", "R-07 Thermal": "INCOMPLETE",
                           "S-05 Layout": "INCOMPLETE"})
    assert "write the schematic review" in _step(tmp_path)[1]
    rev = tools.write_schematic_review(p, documents=[])
    assert rev["fails"] == [] and rev["open_items"] == 1 and rev["revision"] == 2
    assert "wait for the user to accept it" in _step(tmp_path)[1]
    out = tools.approve_record(p, "schematic_review", "user", "go ahead with the layout", documents=[])
    assert out["part_selection"] == "accepted" and design.load(p, design.PARTS)["status"] == "accepted"
    assert _step(tmp_path) == (4, "schematic review accepted: the layout may start (stage 4)")

    # layout: the board must be verified again with its parasitics
    (tmp_path / "buck.kicad_pcb").write_text('(kicad_pcb (footprint "L1"))', encoding="utf-8")
    stage, nxt = _step(tmp_path)
    assert stage == 5 and "post-layout verification" in nxt
    _results(tmp_path, 3, {"R-01 Output ripple": "FAIL", "S-02 Inductor": "PASS"}, stage="layout")
    assert "fix the layout (kicad-sim-optimize)" in _step(tmp_path)[1]
    _results(tmp_path, 4, {"R-01 Output ripple": "PASS", "S-02 Inductor": "PASS"}, stage="layout")
    assert _step(tmp_path)[0] == 6

    # a schematic change after acceptance reopens the review
    sch.write_text("(kicad_sch v3)", encoding="utf-8")
    stage, nxt = _step(tmp_path)
    assert stage == 3 and "sim_verify" in nxt
    with pytest.raises(ValueError, match="schematic changed"):
        tools.approve_record(p, "schematic_review", "user", "ok", documents=[])
