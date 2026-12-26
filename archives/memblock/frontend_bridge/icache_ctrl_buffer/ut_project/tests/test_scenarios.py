"""Per-scenario test case templates and traceability registry for ICacheCtrlBuffer.

Every active scenario from ut_project/docs/spec/verification/ICacheCtrlBuffer.md
already has a concrete, DUT-driving test entry in test_api_functional.py.  This
module records the template view of each active scenario (legal stimulus,
independent expected result, completion obligation and registered entry point)
instead of duplicating or rewriting the existing tests.

Deferred/gap scenarios are intentionally excluded and must not be presented as
active templates or functional evidence.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass
from pathlib import Path

import pytest
import yaml


@dataclass(frozen=True)
class ScenarioTemplate:
    """Template description bound to a real registered test entry."""

    scenario_id: str
    requirement: str
    stimulus: str
    expected: str
    completion: str
    entry_point: str


SCENARIO_TEMPLATES = (
    # ------------------------------------------------------------------
    # A channel
    # ------------------------------------------------------------------
    ScenarioTemplate(
        scenario_id="S-A-ORDER-BASIC",
        requirement="REQ-A-ORDER",
        stimulus="Reset release, submit one then several distinct A requests via auto_in_a_*; hold valid/payload until handshake; keep auto_out_a_ready=1 and drain.",
        expected="Accepted A requests are delivered exactly once in acceptance order from auto_out_a, first output no earlier than 2 clock cycles after acceptance.",
        completion="All accepted A entries settled one-to-one; at least 4 idle clock cycles after last delivery with auto_out_a_valid=0 and no extra output; D channel unaffected.",
        entry_point="tests.test_api_functional::test_api_a_order_basic",
    ),
    ScenarioTemplate(
        scenario_id="S-A-ORDER-BACKPRESSURE",
        requirement="REQ-A-ORDER",
        stimulus="Submit several distinct A requests with legal valid/payload hold and apply multi-segment non-periodic backpressure on auto_out_a_ready before draining.",
        expected="Every accepted request is delivered exactly once in acceptance order; backpressure only delays delivery, minimum latency stays >= 2 clock cycles.",
        completion="All accepted entries settled with no loss/duplicate/reorder; finite drain window shows auto_out_a_valid=0; D channel unaffected.",
        entry_point="tests.test_api_functional::test_api_a_order_backpressure",
    ),
    ScenarioTemplate(
        scenario_id="S-A-POINTER-WRAP",
        requirement="REQ-A-ORDER",
        stimulus="Submit at least 8 distinct A requests through auto_in_a_* with single- and multi-cycle auto_out_a_ready=0 segments forcing repeated pointer wrap; hold valid/payload until handshake.",
        expected="Across pointer wrap, every request is delivered exactly once in acceptance order with no stale replay, overwrite, duplicate or loss.",
        completion="At least 8 accepted entries settled; at least 4 idle clock cycles after drain with no extra output and no residual entry.",
        entry_point="tests.test_api_functional::test_api_a_pointer_wrap",
    ),
    ScenarioTemplate(
        scenario_id="S-A-CAPACITY-FULL",
        requirement="REQ-A-CAPACITY",
        stimulus="Hold auto_out_a_ready=0, submit distinct A payloads until auto_in_a_ready=0, keep attempting the fifth item for at least 2 cycles, then release and drain.",
        expected="Empty state has auto_in_a_ready=1 and auto_out_a_valid=0; exactly 4 backpressured items are accepted before auto_in_a_ready=0; fifth item is not accepted until capacity frees; drain restores empty levels.",
        completion="4 accepted entries match 4 delivered entries by identity with no overwrite; fifth item blocked before release; finite idle window after drain.",
        entry_point="tests.test_api_functional::test_api_a_capacity_full",
    ),
    ScenarioTemplate(
        scenario_id="S-A-CAPACITY-EMPTY",
        requirement="REQ-A-CAPACITY",
        stimulus="Observe empty levels for several cycles with auto_in_a_valid=0, submit one item via auto_in_a_* and drain with auto_out_a_ready=1, then observe empty levels again.",
        expected="In empty state auto_in_a_ready=1 and auto_out_a_valid=0 each cycle; a single accepted item is delivered no earlier than the 2nd clock rising edge; empty levels return after drain with no spurious valid.",
        completion="Empty observation window stable; single item settled by identity; finite idle window shows no extra output.",
        entry_point="tests.test_api_functional::test_api_a_capacity_empty",
    ),
    ScenarioTemplate(
        scenario_id="S-A-BACKPRESSURE-HOLD",
        requirement="REQ-A-BACKPRESSURE",
        stimulus="Accept at least one A item, hold auto_out_a_ready=0 for multiple cycles while new legal A requests may arrive, sample auto_out_a_valid and all visible bits every cycle, then release.",
        expected="During backpressure auto_out_a_valid stays 1 and opcode/size/source/address/mask/data remain bit-stable; unconsumed head is not overwritten; delivery resumes in order after release.",
        completion="Per-cycle hold samples complete; all accepted entries settled; no overwrite/loss/duplicate/extra output.",
        entry_point="tests.test_api_functional::test_api_a_backpressure_hold",
    ),
    ScenarioTemplate(
        scenario_id="S-A-BACKPRESSURE-LIMIT",
        requirement="REQ-A-BACKPRESSURE",
        stimulus="Hold auto_out_a_ready=0 and fill A occupancy through levels 1, 2, 3, 4, recording accepted count and auto_in_a_ready at each level and attempting further legal injection, then drain.",
        expected="Accepted count never exceeds free capacity and never exceeds 4; auto_in_a_ready=0 when full; all accepted entries deliver in order after release without overwrite.",
        completion="Per-occupancy acceptance counts within capacity; identity ledger settled; finite idle window after drain with no extra output or residual.",
        entry_point="tests.test_api_functional::test_api_a_backpressure_limit",
    ),
    ScenarioTemplate(
        scenario_id="S-A-FIELDS-PATTERNS",
        requirement="REQ-A-FIELDS",
        stimulus="Inject A requests covering all-zero, all-ones, walking-one, alternating 0xAAAA/0x5555 and unique payloads across opcode[3:0]/size[1:0]/source[4:0]/address[29:0]/mask[7:0]/data[63:0].",
        expected="Each delivered A payload matches the corresponding input handshake field bit-for-bit with no cross-field shift or loss, delivered once in acceptance order.",
        completion="All pattern samples compared field-by-field and settled by identity; finite idle window after drain with no extra output.",
        entry_point="tests.test_api_functional::test_api_a_fields_patterns",
    ),
    ScenarioTemplate(
        scenario_id="S-A-NO-BYPASS-EMPTY",
        requirement="REQ-A-NO-BYPASS",
        stimulus="In empty state with auto_out_a_ready=1, drive a single auto_in_a_valid=1 item before a clock edge, sample input and output valid at that edge, then keep input idle and observe.",
        expected="At the enqueue edge auto_out_a_valid must be 0 (no combinational bypass); the item is delivered no earlier than the 2nd rising edge after acceptance; output valid does not depend combinationally on same-cycle auto_out_a_ready.",
        completion="Enqueue-edge and subsequent phase observations complete; item delivered once; finite idle window after drain.",
        entry_point="tests.test_api_functional::test_api_a_no_bypass_empty",
    ),
    ScenarioTemplate(
        scenario_id="S-A-NO-BYPASS-FULL",
        requirement="REQ-A-NO-BYPASS",
        stimulus="Fill A to 4 items with auto_out_a_ready=0, then drive auto_out_a_ready=1 and auto_in_a_valid=1 (fifth item) before one clock edge and sample both ends; continue observing capacity release.",
        expected="In the full state, even with same-cycle auto_out_a_ready=1, auto_in_a_ready stays 0 at that edge and the fifth item is not accepted same-cycle; only the oldest item is delivered and capacity releases next cycle.",
        completion="Same-cycle boundary sample recorded; fifth item accepted only on a later cycle and eventually delivered; all entries settled; finite idle window.",
        entry_point="tests.test_api_functional::test_api_a_no_bypass_full",
    ),
    ScenarioTemplate(
        scenario_id="S-A-SIMUL-STEADY",
        requirement="REQ-A-SIMUL",
        stimulus="Prefill A to a non-full state with output stage non-empty, keep auto_out_a_ready=1 and continuously submit distinct A requests for multiple cycles, then stop and drain.",
        expected="Whenever non-full with output non-empty, acceptance and delivery can occur in the same clock edge with no extra bubble; occupancy stays stable, order is preserved with no loss/duplicate/overwrite.",
        completion="Consecutive same-cycle events recorded and checked for stable occupancy/order; all accepted entries settled; finite idle window.",
        entry_point="tests.test_api_functional::test_api_a_simul_steady",
    ),
    # ------------------------------------------------------------------
    # D channel
    # ------------------------------------------------------------------
    ScenarioTemplate(
        scenario_id="S-D-ORDER-BASIC",
        requirement="REQ-D-ORDER",
        stimulus="Reset release, submit one then several distinct D responses via auto_out_d_*; hold valid/payload until handshake; keep auto_in_d_ready=1 and drain.",
        expected="Accepted D responses are delivered exactly once in acceptance order from auto_in_d, first output no earlier than 2 clock cycles after acceptance.",
        completion="All accepted D entries settled one-to-one; at least 4 idle clock cycles after last delivery with auto_in_d_valid=0 and no extra output; A channel unaffected.",
        entry_point="tests.test_api_functional::test_api_d_order_basic",
    ),
    ScenarioTemplate(
        scenario_id="S-D-ORDER-BACKPRESSURE",
        requirement="REQ-D-ORDER",
        stimulus="Submit several distinct D responses with legal valid/payload hold and apply multi-segment non-periodic backpressure on auto_in_d_ready before draining.",
        expected="Every accepted response is delivered exactly once in acceptance order; backpressure only delays delivery, minimum latency stays >= 2 clock cycles.",
        completion="All accepted entries settled with no loss/duplicate/reorder; finite drain window shows auto_in_d_valid=0; A channel unaffected.",
        entry_point="tests.test_api_functional::test_api_d_order_backpressure",
    ),
    ScenarioTemplate(
        scenario_id="S-D-POINTER-WRAP",
        requirement="REQ-D-ORDER",
        stimulus="Submit at least 8 distinct D responses through auto_out_d_* with single- and multi-cycle auto_in_d_ready=0 segments forcing repeated pointer wrap; hold valid/payload until handshake.",
        expected="Across pointer wrap, every response is delivered exactly once in acceptance order with no stale replay, overwrite, duplicate or loss.",
        completion="At least 8 accepted entries settled; at least 4 idle clock cycles after drain with no extra output and no residual entry.",
        entry_point="tests.test_api_functional::test_api_d_pointer_wrap",
    ),
    ScenarioTemplate(
        scenario_id="S-D-CAPACITY-FULL",
        requirement="REQ-D-CAPACITY",
        stimulus="Hold auto_in_d_ready=0, submit distinct D payloads until auto_out_d_ready=0, keep attempting the fifth item for at least 2 cycles, then release and drain.",
        expected="Empty state has auto_out_d_ready=1 and auto_in_d_valid=0; exactly 4 backpressured items are accepted before auto_out_d_ready=0; fifth item is not accepted until capacity frees; drain restores empty levels.",
        completion="4 accepted entries match 4 delivered entries by identity with no overwrite; fifth item blocked before release; finite idle window after drain.",
        entry_point="tests.test_api_functional::test_api_d_capacity_full",
    ),
    ScenarioTemplate(
        scenario_id="S-D-CAPACITY-EMPTY",
        requirement="REQ-D-CAPACITY",
        stimulus="Observe empty levels for several cycles with auto_out_d_valid=0, submit one item via auto_out_d_* and drain with auto_in_d_ready=1, then observe empty levels again.",
        expected="In empty state auto_out_d_ready=1 and auto_in_d_valid=0 each cycle; a single accepted item is delivered no earlier than the 2nd clock rising edge; empty levels return after drain with no spurious valid.",
        completion="Empty observation window stable; single item settled by identity; finite idle window shows no extra output.",
        entry_point="tests.test_api_functional::test_api_d_capacity_empty",
    ),
    ScenarioTemplate(
        scenario_id="S-D-BACKPRESSURE-HOLD",
        requirement="REQ-D-BACKPRESSURE",
        stimulus="Accept at least one D item, hold auto_in_d_ready=0 for multiple cycles while new legal D responses may arrive, sample auto_in_d_valid and all visible bits every cycle, then release.",
        expected="During backpressure auto_in_d_valid stays 1 and opcode/size/source/data remain bit-stable; unconsumed head is not overwritten; delivery resumes in order after release.",
        completion="Per-cycle hold samples complete; all accepted entries settled; no overwrite/loss/duplicate/extra output.",
        entry_point="tests.test_api_functional::test_api_d_backpressure_hold",
    ),
    ScenarioTemplate(
        scenario_id="S-D-BACKPRESSURE-LIMIT",
        requirement="REQ-D-BACKPRESSURE",
        stimulus="Hold auto_in_d_ready=0 and fill D occupancy through levels 1, 2, 3, 4, recording accepted count and auto_out_d_ready at each level and attempting further legal injection, then drain.",
        expected="Accepted count never exceeds free capacity and never exceeds 4; auto_out_d_ready=0 when full; all accepted entries deliver in order after release without overwrite.",
        completion="Per-occupancy acceptance counts within capacity; identity ledger settled; finite idle window after drain with no extra output or residual.",
        entry_point="tests.test_api_functional::test_api_d_backpressure_limit",
    ),
    ScenarioTemplate(
        scenario_id="S-D-FIELDS-PATTERNS",
        requirement="REQ-D-FIELDS",
        stimulus="Inject D responses covering all-zero, all-ones, walking-one, alternating 0xAAAA/0x5555 and unique payloads across opcode[3:0]/size[1:0]/source[4:0]/data[63:0].",
        expected="Each delivered D payload matches the corresponding input handshake field bit-for-bit with no cross-field shift or loss, delivered once in acceptance order.",
        completion="All pattern samples compared field-by-field and settled by identity; finite idle window after drain with no extra output.",
        entry_point="tests.test_api_functional::test_api_d_fields_patterns",
    ),
    ScenarioTemplate(
        scenario_id="S-D-NO-BYPASS-EMPTY",
        requirement="REQ-D-NO-BYPASS",
        stimulus="In empty state with auto_in_d_ready=1, drive a single auto_out_d_valid=1 item before a clock edge, sample both ends at that edge, then keep input idle and observe.",
        expected="At the enqueue edge auto_in_d_valid must be 0 (no combinational bypass); the item is delivered no earlier than the 2nd rising edge after acceptance; output valid does not depend combinationally on same-cycle auto_in_d_ready.",
        completion="Enqueue-edge and subsequent phase observations complete; item delivered once; finite idle window after drain.",
        entry_point="tests.test_api_functional::test_api_d_no_bypass_empty",
    ),
    ScenarioTemplate(
        scenario_id="S-D-NO-BYPASS-FULL",
        requirement="REQ-D-NO-BYPASS",
        stimulus="Fill D to 4 items with auto_in_d_ready=0, then drive auto_in_d_ready=1 and auto_out_d_valid=1 (fifth response) before one clock edge and sample both ends; continue observing capacity release.",
        expected="In the full state, even with same-cycle auto_in_d_ready=1, auto_out_d_ready stays 0 at that edge and the fifth response is not accepted same-cycle; only the oldest item is delivered and capacity releases next cycle.",
        completion="Same-cycle boundary sample recorded; fifth response accepted only on a later cycle and eventually delivered; all entries settled; finite idle window.",
        entry_point="tests.test_api_functional::test_api_d_no_bypass_full",
    ),
    ScenarioTemplate(
        scenario_id="S-D-SIMUL-STEADY",
        requirement="REQ-D-SIMUL",
        stimulus="Prefill D to a non-full state with output stage non-empty, keep auto_in_d_ready=1 and continuously submit distinct D responses for multiple cycles, then stop and drain.",
        expected="Whenever non-full with output non-empty, acceptance and delivery can occur in the same clock edge with no extra bubble; occupancy stays stable, order is preserved with no loss/duplicate/overwrite.",
        completion="Consecutive same-cycle events recorded and checked for stable occupancy/order; all accepted entries settled; finite idle window.",
        entry_point="tests.test_api_functional::test_api_d_simul_steady",
    ),
    # ------------------------------------------------------------------
    # Cross-channel independence
    # ------------------------------------------------------------------
    ScenarioTemplate(
        scenario_id="S-INDEP-A-STALL-D-FLOW",
        requirement="REQ-INDEPENDENCE",
        stimulus="Hold auto_out_a_ready=0 and fill the A queue under backpressure while independently submitting and accepting several distinct D responses with auto_in_d_ready=1, then release A and drain.",
        expected="While A is stalled/full, D acceptance and delivery progress per an independent FIFO with unaffected order and latency; A entries drain in order after release with no cross-channel overwrite or extra response.",
        completion="All entries on both channels settled by identity; D shows no extra blocking/loss during A stall; finite idle window after drain.",
        entry_point="tests.test_api_functional::test_api_indep_a_stall_d_flow",
    ),
    ScenarioTemplate(
        scenario_id="S-INDEP-D-STALL-A-FLOW",
        requirement="REQ-INDEPENDENCE",
        stimulus="Hold auto_in_d_ready=0 and fill the D queue under backpressure while independently submitting and accepting several distinct A requests with auto_out_a_ready=1, then release D and drain.",
        expected="While D is stalled/full, A acceptance and delivery progress per an independent FIFO with unaffected order and latency; D entries drain in order after release with no cross-channel overwrite or extra response.",
        completion="All entries on both channels settled by identity; A shows no extra blocking/loss during D stall; finite idle window after drain.",
        entry_point="tests.test_api_functional::test_api_indep_d_stall_a_flow",
    ),
)


def _project_root() -> Path:
    return Path(__file__).resolve().parents[1]


def _scenario_specs() -> dict:
    text = (
        _project_root()
        / "docs"
        / "spec"
        / "verification"
        / "ICacheCtrlBuffer.md"
    ).read_text(encoding="utf-8")
    marker = "```yaml"
    start = 0
    while True:
        begin = text.find(marker, start)
        if begin < 0:
            break
        body_start = text.find("\n", begin) + 1
        end = text.find("```", body_start)
        if end < 0:
            break
        data = yaml.safe_load(text[body_start:end])
        if isinstance(data, dict) and data.get("kind") == "verification":
            return data
        start = end + 3
    raise AssertionError("no kind: verification block in verification spec")


def _registered_entries():
    source = (
        _project_root() / "tests" / "test_api_functional.py"
    ).read_text(encoding="utf-8")
    tree = ast.parse(source)
    entries = {}
    for node in tree.body:
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if not node.name.startswith("test_"):
            continue
        scenario_ids = []
        for decorator in node.decorator_list:
            if isinstance(decorator, ast.Call):
                func = decorator.func
                if (
                    isinstance(func, ast.Attribute)
                    and func.attr == "scenario"
                    and decorator.args
                    and isinstance(decorator.args[0], ast.Constant)
                    and isinstance(decorator.args[0].value, str)
                ):
                    scenario_ids.append(decorator.args[0].value)
        if scenario_ids:
            entries[node.name] = scenario_ids
    return entries


def template_for(scenario_id: str) -> ScenarioTemplate:
    for template in SCENARIO_TEMPLATES:
        if template.scenario_id == scenario_id:
            return template
    raise KeyError(scenario_id)


@pytest.mark.selftest
def test_active_scenarios_have_registered_template_entries():
    """Every active scenario has one template and one real test entry; gaps excluded."""
    spec = _scenario_specs()
    active = {
        row["id"]
        for row in spec.get("scenarios", [])
        if row.get("status") == "active"
    }
    template_ids = [template.scenario_id for template in SCENARIO_TEMPLATES]
    assert len(template_ids) == len(set(template_ids))
    assert set(template_ids) == active

    entries = _registered_entries()
    seen = {}
    for function_name, scenario_ids in entries.items():
        for scenario_id in scenario_ids:
            assert scenario_id not in seen, (scenario_id, seen.get(scenario_id), function_name)
            seen[scenario_id] = function_name
    assert set(seen) == active

    for template in SCENARIO_TEMPLATES:
        module_name, function_name = template.entry_point.split("::")
        assert module_name == "tests.test_api_functional"
        assert seen.get(template.scenario_id) == function_name
        spec_row = next(
            row for row in spec.get("scenarios", [])
            if row.get("id") == template.scenario_id
        )
        assert spec_row.get("requirement") == template.requirement
        assert template.stimulus.strip()
        assert template.expected.strip()
        assert template.completion.strip()

    deferred_or_gap = {
        row["id"]
        for row in spec.get("scenarios", [])
        if row.get("status") in {"deferred", "gap", "na"}
    }
    assert not (deferred_or_gap & set(template_ids))
