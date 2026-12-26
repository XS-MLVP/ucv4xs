"""Batch 3 scenario: feedbackSlow two-stage delay and reset clearing."""

import pytest

from ut_project.env import (
    AMO_OPCODE_ADD,
    SIZE_W,
    encode_fu_op_type,
    logic_int,
)
from ut_project.tests.scenario_helpers import (
    Trace,
    run_checks,
)


@pytest.mark.asyncio
@pytest.mark.scenario("S-WB-FEEDBACK-VALID")
async def test_scenario_wb_feedback_valid(env, ut_check):
    """S-WB-FEEDBACK-VALID (DELAY, RESET)."""

    # (reset, in_valid) per cycle; a single legal sta pulse is offered when
    # in_valid is high.  The first valid pulse is accepted (ready=1) and
    # leaves the FSM busy; subsequent valid pulses overlap ready=0.
    schedule = [
        (1, 0),  # 1
        (1, 0),  # 2
        (0, 0),  # 3
        (0, 1),  # 4 single pulse in idle
        (0, 0),  # 5
        (0, 0),  # 6
        (0, 1),  # 7 busy valid
        (0, 1),  # 8 consecutive high
        (0, 1),  # 9 consecutive high
        (0, 0),  # 10
        (0, 1),  # 11 busy pulse
        (0, 0),  # 12
        (0, 0),  # 13
        (0, 0),  # 14
        (0, 1),  # 15 pulse just before reset
        (1, 0),  # 16 reset assert
        (1, 0),  # 17 reset hold (would-be feedback blocked)
        (0, 0),  # 18 release
        (0, 1),  # 19 single pulse after release
        (0, 0),  # 20
        (0, 0),  # 21
        (0, 1),  # 22 busy pulse
        (0, 0),  # 23
        (0, 0),  # 24
        (0, 0),  # 25
    ]
    sta_fields = {
        "in_fuOpType": encode_fu_op_type(AMO_OPCODE_ADD, SIZE_W),
        "in_src0": 0x58040,
        "in_robIdx_flag": 1,
        "in_robIdx_value": 0x5A,
        "in_robIdx_isFormer": 0,
        "in_pdest": 0xBA,
    }
    trace = Trace(env)
    for reset, valid in schedule:
        upd = {"reset": reset, "in_valid": valid}
        if valid:
            upd.update(sta_fields)
        await trace.step(**upd)

    # Independent two-stage pipeline and idle/busy ready model.
    exp_cycles = []
    exp_feedback_by_cycle = {}
    r1 = 0
    r2 = 0
    idle = True
    for cyc, (reset, valid) in enumerate(schedule, start=1):
        exp_fb = r2
        exp_ready = 1 if idle else 0
        exp_feedback_by_cycle[cyc] = exp_fb
        exp_cycles.append({
            "cycle": cyc,
            "reset": reset,
            "in_valid": valid,
            "in_ready": exp_ready,
            "feedback_valid": exp_fb,
        })
        if reset:
            r1_next, r2_next, idle_next = 0, 0, True
        else:
            r1_next, r2_next = valid, r1
            idle_next = idle and not (valid == 1)
        r1, r2, idle = r1_next, r2_next, idle_next

    act_cycles = []
    act_feedback_by_cycle = {}
    for idx, rec in enumerate(trace.records, start=1):
        snap = rec.outputs
        inp = rec.inputs
        fb = logic_int(snap["feedback_slow_valid"], "feedback_slow_valid")
        act_feedback_by_cycle[idx] = fb
        act_cycles.append({
            "cycle": idx,
            "reset": inp.get("reset", 0),
            "in_valid": inp.get("in_valid", 0),
            "in_ready": logic_int(snap["in_ready"], "in_ready"),
            "feedback_valid": fb,
        })

    exp_delay = {
        "cycles": exp_cycles,
        "fire_cycles": [
            c for c, (r, v) in enumerate(schedule, start=1)
            if v == 1 and exp_cycles[c - 1]["in_ready"] == 1
        ],
        "valid_while_not_ready_cycles": [
            c for c, (r, v) in enumerate(schedule, start=1)
            if v == 1 and exp_cycles[c - 1]["in_ready"] == 0
        ],
    }
    act_delay = {
        "cycles": act_cycles,
        "fire_cycles": [
            row["cycle"] for row in act_cycles
            if row["in_valid"] == 1 and row["in_ready"] == 1
        ],
        "valid_while_not_ready_cycles": [
            row["cycle"] for row in act_cycles
            if row["in_valid"] == 1 and row["in_ready"] == 0
        ],
    }

    reset_slice = range(15, 23)
    exp_reset = {
        "cycles": [
            exp_cycles[c - 1] for c in reset_slice
        ],
        "cleared_pending_pulse": exp_feedback_by_cycle[17] == 0
        and schedule[14][1] == 1,
        "post_release_feedback_cycles": [
            c for c in range(18, len(schedule) + 1)
            if exp_feedback_by_cycle[c] == 1
        ],
    }
    act_reset = {
        "cycles": [
            act_cycles[c - 1] for c in reset_slice
        ],
        "cleared_pending_pulse": act_feedback_by_cycle[17] == 0
        and schedule[14][1] == 1,
        "post_release_feedback_cycles": [
            c for c in range(18, len(schedule) + 1)
            if act_feedback_by_cycle[c] == 1
        ],
    }
    run_checks(ut_check, [
        ("M-WB-FEEDBACK-DELAY", exp_delay, act_delay),
        ("M-WB-FEEDBACK-RESET", exp_reset, act_reset),
    ])
