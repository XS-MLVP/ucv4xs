"""Scenario tests for Arbiter3_StoreStageIO.

Each test implements one active scenario from
docs/spec/verification/Arbiter3_StoreStageIO.md on the real compiled DUT.
Expected values come from the independent combinational model in
ut_project.env (derived only from the sampled input snapshot and the
documented specification rules); actual values are always read from the
same settled DUT snapshot. Basis remains inferred/open per the design
specification (document_mode=derive, no confirmed independent document).

Legal stimulus rules used here:
* All 4 valid combinations are legal; valid=0 payload is driven to a
  deterministic non-default value to expose leakage.
* Producer A has no ready pin; producer B is accepted only when
  io_in_1_valid && io_in_1_ready.
* Payload fields are always present, in range and bit-width legal.
"""

from __future__ import annotations

import pytest

from ut_project.coverage import sample_stateless_sequence, sample_unselected_flip
from ut_project.env import (
    IN0_PAYLOAD_FIELDS,
    IN0_PAYLOAD_WIDTHS,
    IN1_PAYLOAD_FIELDS,
    IN1_PAYLOAD_WIDTHS,
    OUT_PAYLOAD_FIELDS,
)

CONTROL_OUT_FIELDS = (
    "io_in_1_ready",
    "io_out_valid",
    "io_out_bits_entrance",
)
ALL_OUTPUT_PORTS = CONTROL_OUT_FIELDS + tuple(
    "io_out_bits_" + field for field in OUT_PAYLOAD_FIELDS
)

GATED_FIELDS = (
    ("accessType_isCbo", ("in0", "in1")),
    ("accessType_isCboNoZero", ("in0", "in1")),
    ("uop_isRVC", ("in0", "in1")),
    ("uop_ftqPtr_flag", ("in0", "in1")),
    ("uop_robIdx_flag", ("in0", "in1")),
    ("uop_robIdx_isFormer", ("in0", "in1")),
    ("uop_sqIdx_first_flag", ("in0", "in1")),
    ("uop_sqIdx_second_flag", ("in0", "in1")),
    ("uop_exceptionVec_19", ("in0",)),
    ("ssid", ("in1",)),
    ("storeSetHit", ("in1",)),
)
GATED_MATRIX = {
    "accessType_isCbo": "M-ISOL-GATED-ISCBO",
    "accessType_isCboNoZero": "M-ISOL-GATED-ISCBONZ",
    "uop_isRVC": "M-ISOL-GATED-ISRVC",
    "uop_ftqPtr_flag": "M-ISOL-GATED-FTQFLAG",
    "uop_robIdx_flag": "M-ISOL-GATED-ROBFLAG",
    "uop_robIdx_isFormer": "M-ISOL-GATED-ROBFORMER",
    "uop_sqIdx_first_flag": "M-ISOL-GATED-SQFIRST",
    "uop_sqIdx_second_flag": "M-ISOL-GATED-SQSECD",
    "uop_exceptionVec_19": "M-ISOL-GATED-EXCV19",
    "ssid": "M-ISOL-GATED-SSID",
    "storeSetHit": "M-ISOL-GATED-SET",
}


def _out(field: str) -> str:
    return "io_out_bits_" + field


def _pattern_value(pattern: str, width: int, index: int, seed: int) -> int:
    """Deterministic legal field value for one requested pattern."""
    mask = (1 << width) - 1
    if pattern == "zeros":
        return 0
    if pattern == "ones":
        return mask
    if pattern == "alternating":
        return (0x5555555555555555 >> (seed & 1)) & mask
    if pattern == "single_bit":
        return 1 << (index % width)
    if pattern in ("distinct", "flip"):
        raw = (
            ((seed + 1) * 0x9E3779B1) ^ ((index + 1) * 0x85EBCA6B)
        ) & 0xFFFFFFFFFFFFFFFF
        value = raw & mask
        if value == 0:
            value = 1 if mask else 0
        if pattern == "flip":
            value ^= mask
        return value
    raise ValueError("unknown payload pattern: " + repr(pattern))


def _build_request(widths, valid, pattern, seed, overrides):
    request = {"valid": int(valid)}
    for index, (field, width) in enumerate(widths.items()):
        request[field] = _pattern_value(pattern, width, index, seed)
    request.update(overrides)
    return request


def _in0(valid=1, pattern="distinct", seed=0, **overrides):
    return _build_request(
        IN0_PAYLOAD_WIDTHS, valid, pattern, seed, overrides
    )


def _in1(valid=1, pattern="distinct", seed=0, **overrides):
    return _build_request(
        IN1_PAYLOAD_WIDTHS, valid, pattern, seed, overrides
    )


def _check(ut_check, matrix_id, evaluation, ports):
    """Compare selected real output ports with the independent model."""
    expected = evaluation.expected_view(ports)
    actual = evaluation.actual_view(ports)
    ut_check(matrix_id, expected=expected, actual=actual)


def _expected_gated_value(evaluation, field, sources):
    """Independent gated-field rule: selected source value, else zero."""
    v0 = int(evaluation.inputs["io_in_0_valid"])
    v1 = int(evaluation.inputs["io_in_1_valid"])
    if v0:
        if "in0" in sources:
            return int(evaluation.inputs["io_in_0_bits_" + field])
        return 0
    if v1:
        if "in1" in sources:
            return int(evaluation.inputs["io_in_1_bits_" + field])
        return 0
    return 0


@pytest.mark.scenario("S-PRIORITY")
@pytest.mark.asyncio
async def test_scenario_priority(env, ut_check):
    """S-PRIORITY (R-PRIORITY, CK-PRIORITY): truth table on all 4 combos.

    Legal stimulus: the four legal valid combinations 00/01/10/11 with
    distinct deterministic payloads on both producers. Independent expected
    is the R-PRIORITY truth table (00 -> valid=0, entrance=4'h2;
    01 -> valid=1, entrance=4'h8; 10/11 -> valid=1, entrance=4'h1).
    Completion: each combo compared once after combinational settling.
    """
    await env.reset()
    truth = (
        (0, 0, "M-PRIORITY-00", 0, 0x2),
        (0, 1, "M-PRIORITY-01", 1, 0x8),
        (1, 0, "M-PRIORITY-10", 1, 0x1),
        (1, 1, "M-PRIORITY-11", 1, 0x1),
    )
    for idx, (v0, v1, matrix_id, out_valid, entrance) in enumerate(truth):
        in0 = _in0(v0, "distinct", seed=idx)
        in1 = _in1(v1, "distinct", seed=idx + 11)
        evaluation = await env.evaluate(in0, in1)
        expected = {
            "io_out_valid": out_valid,
            "io_out_bits_entrance": entrance,
        }
        actual = {port: evaluation.outputs[port] for port in expected}
        ut_check(matrix_id, expected=expected, actual=actual)
    await env.finish(timeout_cycles=1, observe_cycles=0)


@pytest.mark.scenario("S-READY")
@pytest.mark.asyncio
async def test_scenario_ready(env, ut_check):
    """S-READY (R-READY-BACKPRESSURE, CK-READY).

    Legal stimulus: producer B holds its request and payload while
    io_in_1_valid && !io_in_1_ready (combo 11) and submits once in combo 01
    where io_in_1_valid && io_in_1_ready. Producer A drives a valid request
    in combos 10/11 without any ready pin. All four legal valid combinations
    are evaluated after combinational settling through the transaction API.
    Independent expected: io_in_1_ready == ~io_in_0_valid regardless of
    io_in_1_valid; in_0_valid=1 always gives out_valid=1/entrance=4'h1 and
    is accepted; in_1 completes exactly one acceptance only at 01.
    Completion: ready/accept/handshake compared for all 4 combos, every
    in_0_valid=1 evaluation accepted, one handshake counted, bounded finish.
    """
    await env.reset()
    held_in1 = _in1(1, "distinct", seed=31)
    sequence = (
        ("00", _in0(0, "distinct", seed=1), _in1(0, "distinct", seed=2)),
        ("11", _in0(1, "distinct", seed=3), held_in1),
        ("01", _in0(0, "distinct", seed=4), held_in1),
        ("10", _in0(1, "distinct", seed=5), _in1(0, "distinct", seed=6)),
    )
    records = {}
    for label, in0, in1 in sequence:
        token = await env.send_request(in0, in1)
        acceptance = env.wait_accepted(token)
        evaluation = env.receive(token)
        records[label] = (evaluation, acceptance)

    for label in ("00", "01"):
        ev, _ = records[label]
        ut_check(
            "M-READY-IN0-LOW",
            expected={"io_in_1_ready": 1},
            actual={"io_in_1_ready": ev.outputs["io_in_1_ready"]},
        )
    for label in ("10", "11"):
        ev, _ = records[label]
        ut_check(
            "M-READY-IN0-HIGH",
            expected={"io_in_1_ready": 0},
            actual={"io_in_1_ready": ev.outputs["io_in_1_ready"]},
        )
    for label in ("10", "11"):
        ev, acceptance = records[label]
        expected = {
            "io_out_valid": 1,
            "io_out_bits_entrance": 1,
            "in_0_accepted": 1,
        }
        actual = {
            "io_out_valid": ev.outputs["io_out_valid"],
            "io_out_bits_entrance": ev.outputs["io_out_bits_entrance"],
            "in_0_accepted": int(acceptance.in_0_accepted),
        }
        ut_check("M-READY-IN0-ACCEPT", expected=expected, actual=actual)

    expected_handshake = {"00": 0, "11": 0, "01": 1, "10": 0}
    actual_handshake = {
        label: int(
            int(ev.inputs["io_in_1_valid"])
            and int(ev.outputs["io_in_1_ready"])
        )
        for label, (ev, _) in records.items()
    }
    ut_check(
        "M-READY-IN1-HANDSHAKE",
        expected=expected_handshake,
        actual=actual_handshake,
    )
    assert sum(actual_handshake.values()) == 1
    assert records["11"][1].in_1_accepted is False
    assert records["01"][1].in_1_accepted is True
    await env.finish(timeout_cycles=1, observe_cycles=0)


@pytest.mark.scenario("S-IN0-PASS")
@pytest.mark.asyncio
async def test_scenario_in0_pass(env, ut_check):
    """S-IN0-PASS (R-PASSTHROUGH-IN0, CK-IN0-PASS).

    Legal stimulus: producer A drives io_in_0_valid=1 with deterministic
    legal payloads including all-ones, alternating, single-bit and flipped
    patterns for both io_in_1_valid=0 and =1; producer B drives distinct
    non-default payloads. Independent expected: out_valid=1,
    entrance=4'h1, the 19 in_0-sourced fields equal A's current inputs,
    ssid=6'h0 and storeSetHit=1'b0; outputs do not vary with B.
    Completion: all patterns under both in_1_valid conditions compared on
    the 21 output fields; same-input repeat consistent; bounded finish.
    """
    await env.reset()
    payload_ports = tuple(_out(field) for field in IN0_PAYLOAD_FIELDS)
    field_ports = ("io_out_valid", "io_out_bits_entrance") + payload_ports
    patterns = ("distinct", "flip", "ones", "alternating", "single_bit")
    actual_by_pattern = {}
    for v1 in (0, 1):
        for idx, pattern in enumerate(patterns):
            in0 = _in0(1, pattern, seed=idx)
            in1 = _in1(
                v1,
                "flip" if idx % 2 else "distinct",
                seed=idx + 7,
            )
            evaluation = await env.evaluate(in0, in1)
            _check(ut_check, "M-IN0-PASS-FIELDS", evaluation, field_ports)
            _check(
                ut_check,
                "M-IN0-PASS-SYNTH-SSID",
                evaluation,
                ("io_out_bits_ssid",),
            )
            _check(
                ut_check,
                "M-IN0-PASS-SYNTH-SET",
                evaluation,
                ("io_out_bits_storeSetHit",),
            )
            if pattern in ("ones", "alternating", "single_bit"):
                _check(
                    ut_check,
                    "M-IN0-PASS-BOUNDARY",
                    evaluation,
                    payload_ports,
                )
            actual_by_pattern[(pattern, v1)] = evaluation.actual_view(
                ALL_OUTPUT_PORTS
            )

    for pattern in patterns:
        assert (
            actual_by_pattern[(pattern, 0)]
            == actual_by_pattern[(pattern, 1)]
        ), "in_0-selected outputs changed with producer B state"

    repeat_in0 = _in0(1, "distinct", seed=3)
    repeat_in1 = _in1(0, "distinct", seed=8)
    first = await env.evaluate(repeat_in0, repeat_in1)
    second = await env.evaluate(repeat_in0, repeat_in1)
    assert first.actual_view(ALL_OUTPUT_PORTS) == second.actual_view(
        ALL_OUTPUT_PORTS
    )
    _check(ut_check, "M-IN0-PASS-FIELDS", second, field_ports)
    await env.finish(timeout_cycles=1, observe_cycles=0)


@pytest.mark.scenario("S-IN1-PASS")
@pytest.mark.asyncio
async def test_scenario_in1_pass(env, ut_check):
    """S-IN1-PASS (R-PASSTHROUGH-IN1, CK-IN1-PASS).

    Legal stimulus: producer A keeps io_in_0_valid=0 with changing
    non-default don't-care payloads; producer B drives io_in_1_valid=1 with
    deterministic legal payloads including all-ones, alternating,
    single-bit and flipped patterns. Independent expected: out_valid=1,
    entrance=4'h8, the 19 in_1-sourced fields (including ssid/storeSetHit)
    equal B's current inputs; instrType fixed 3'h1, exceptionVec_19 fixed
    1'b0. Completion: all patterns compared on the 21 output fields and
    synthetic constants; outputs independent of A's don't-care payload;
    same-input repeat consistent; bounded finish.
    """
    await env.reset()
    payload_ports = tuple(_out(field) for field in IN1_PAYLOAD_FIELDS)
    field_ports = ("io_out_valid", "io_out_bits_entrance") + payload_ports
    patterns = ("distinct", "flip", "ones", "alternating", "single_bit")
    for idx, pattern in enumerate(patterns):
        in0 = _in0(
            0,
            "flip" if idx % 2 else "distinct",
            seed=idx + 13,
        )
        in1 = _in1(1, pattern, seed=idx)
        evaluation = await env.evaluate(in0, in1)
        _check(ut_check, "M-IN1-PASS-FIELDS", evaluation, field_ports)
        _check(
            ut_check,
            "M-IN1-PASS-INSTRTYPE",
            evaluation,
            ("io_out_bits_accessType_instrType",),
        )
        _check(
            ut_check,
            "M-IN1-PASS-EXCV19",
            evaluation,
            ("io_out_bits_uop_exceptionVec_19",),
        )
        if pattern in ("ones", "alternating", "single_bit"):
            _check(
                ut_check,
                "M-IN1-PASS-BOUNDARY",
                evaluation,
                payload_ports,
            )

    stable_in1 = _in1(1, "ones", seed=0)
    a = await env.evaluate(_in0(0, "ones", seed=0), stable_in1)
    b = await env.evaluate(_in0(0, "zeros", seed=0), stable_in1)
    assert a.actual_view(ALL_OUTPUT_PORTS) == b.actual_view(
        ALL_OUTPUT_PORTS
    )
    c = await env.evaluate(_in0(0, "ones", seed=0), stable_in1)
    assert a.actual_view(ALL_OUTPUT_PORTS) == c.actual_view(
        ALL_OUTPUT_PORTS
    )
    _check(ut_check, "M-IN1-PASS-FIELDS", c, field_ports)
    await env.finish(timeout_cycles=1, observe_cycles=0)


@pytest.mark.scenario("S-ISOLATION")
@pytest.mark.asyncio
async def test_scenario_isolation(env, ut_check):
    """S-ISOLATION (R-ISOLATION-GATED, CK-ISOLATION).

    Legal stimulus: select in_0 (valid 10/11), select in_1 (valid 01), and
    double-invalid (00), driving selected-zero, selected-nonzero and
    unselected all-ones payload conditions; paired flips toggle the
    unselected source valid/payload while holding the selected source.
    Independent expected: unselected payload flips leave all outputs
    unchanged; each of the 11 gated fields is 0 when its source is
    unselected/invalid and equals the selected source value when selected.
    Completion: each gated field compared in selected-zero/nonzero and
    unselected-zero states; paired flip invariance compared for in0_selected,
    in1_selected and bubble; bounded finish.
    """
    await env.reset()

    in0_ones = _in0(1, "ones", seed=0)
    in0_zeros = _in0(1, "zeros", seed=0)
    in0_idle_ones = _in0(0, "ones", seed=0)
    in1_ones_valid = _in1(1, "ones", seed=0)
    in1_zeros_valid = _in1(1, "zeros", seed=0)
    in1_ones_idle = _in1(0, "ones", seed=0)

    evals = {
        "A_in0_sel_nonzero": await env.evaluate(in0_ones, in1_ones_valid),
        "B_in0_sel_zero": await env.evaluate(in0_zeros, in1_ones_valid),
        "C_in1_sel_nonzero": await env.evaluate(
            in0_idle_ones, in1_ones_valid
        ),
        "D_in1_sel_zero": await env.evaluate(
            in0_idle_ones, in1_zeros_valid
        ),
        "E_bubble": await env.evaluate(in0_idle_ones, in1_ones_idle),
    }

    for field, sources in GATED_FIELDS:
        expected = {}
        actual = {}
        for label, evaluation in evals.items():
            expected[label] = _expected_gated_value(
                evaluation, field, sources
            )
            actual[label] = evaluation.outputs[_out(field)]
        ut_check(
            GATED_MATRIX[field],
            expected=expected,
            actual=actual,
        )

    # Paired flip: in_0 selected, in_1 valid and payload flipped.
    in0_selected = _in0(1, "distinct", seed=41)
    base = await env.evaluate(
        in0_selected, _in1(0, "distinct", seed=42)
    )
    flipped = await env.evaluate(
        in0_selected, _in1(1, "flip", seed=42)
    )
    base_view = base.actual_view(ALL_OUTPUT_PORTS)
    flip_view = flipped.actual_view(ALL_OUTPUT_PORTS)
    invariant = base_view == flip_view
    sample_unselected_flip("in0_selected", invariant)
    ut_check(
        "M-ISOL-FLIP-IN0SEL",
        expected=flipped.expected_view(ALL_OUTPUT_PORTS),
        actual=flip_view,
    )
    assert invariant, "in_1 flip leaked into in_0-selected outputs"

    # Paired flip: in_1 selected, in_0 payload flipped.
    in1_selected = _in1(1, "distinct", seed=51)
    base = await env.evaluate(
        _in0(0, "distinct", seed=52), in1_selected
    )
    flipped = await env.evaluate(
        _in0(0, "flip", seed=52), in1_selected
    )
    base_view = base.actual_view(ALL_OUTPUT_PORTS)
    flip_view = flipped.actual_view(ALL_OUTPUT_PORTS)
    invariant = base_view == flip_view
    sample_unselected_flip("in1_selected", invariant)
    ut_check(
        "M-ISOL-FLIP-IN1SEL",
        expected=flipped.expected_view(ALL_OUTPUT_PORTS),
        actual=flip_view,
    )
    assert invariant, "in_0 flip leaked into in_1-selected outputs"

    # Paired flip: bubble (00), both payloads flipped to all-ones/alt.
    base = await env.evaluate(
        _in0(0, "distinct", seed=61),
        _in1(0, "distinct", seed=62),
    )
    flipped = await env.evaluate(
        _in0(0, "ones", seed=61),
        _in1(0, "ones", seed=62),
    )
    base_view = base.actual_view(ALL_OUTPUT_PORTS)
    flip_view = flipped.actual_view(ALL_OUTPUT_PORTS)
    invariant = base_view == flip_view
    sample_unselected_flip("bubble", invariant)
    ut_check(
        "M-ISOL-FLIP-BUBBLE",
        expected=flipped.expected_view(ALL_OUTPUT_PORTS),
        actual=flip_view,
    )
    assert invariant, "bubble outputs changed with invalid-source payloads"
    await env.finish(timeout_cycles=1, observe_cycles=0)


@pytest.mark.scenario("S-BUBBLE")
@pytest.mark.asyncio
async def test_scenario_bubble(env, ut_check):
    """S-BUBBLE (R-BUBBLE, CK-BUBBLE) - constants are open-basis.

    Legal stimulus: both producers valid=0 while driving all payload fields
    to non-default all-ones and alternating patterns. Independent expected:
    out_valid=0, io_in_1_ready=1, entrance=4'h2; instrType=3'h4, size=3'h4,
    mask=16'hFFFF, the other 18 payload fields 0. R-BUBBLE is open, so the
    constant table is a candidate generated-implementation characterization,
    not a confirmed architecture obligation. Completion: full-field
    comparison under both valid=0 with non-default payloads and a
    payload-flip invariance control; bounded finish.
    """
    await env.reset()
    evaluations = (
        await env.evaluate(
            _in0(0, "ones", seed=0), _in1(0, "ones", seed=0)
        ),
        await env.evaluate(
            _in0(0, "alternating", seed=0),
            _in1(0, "alternating", seed=0),
        ),
    )
    non_default = (
        "io_out_bits_accessType_instrType",
        "io_out_bits_size",
        "io_out_bits_mask",
    )
    expected_const = {
        "io_out_bits_accessType_instrType": 0x4,
        "io_out_bits_size": 0x4,
        "io_out_bits_mask": 0xFFFF,
    }
    zero_ports = tuple(
        _out(field)
        for field in OUT_PAYLOAD_FIELDS
        if _out(field) not in non_default
    )
    for evaluation in evaluations:
        ut_check(
            "M-BUBBLE-CTRL",
            expected={"io_out_valid": 0, "io_in_1_ready": 1},
            actual={
                "io_out_valid": evaluation.outputs["io_out_valid"],
                "io_in_1_ready": evaluation.outputs["io_in_1_ready"],
            },
        )
        ut_check(
            "M-BUBBLE-ENTRANCE",
            expected={"io_out_bits_entrance": 0x2},
            actual={
                "io_out_bits_entrance": evaluation.outputs[
                    "io_out_bits_entrance"
                ]
            },
        )
        ut_check(
            "M-BUBBLE-CONST-NONZERO",
            expected=expected_const,
            actual={
                port: evaluation.outputs[port] for port in expected_const
            },
        )
        ut_check(
            "M-BUBBLE-CONST-ZERO",
            expected={port: 0 for port in zero_ports},
            actual={
                port: evaluation.outputs[port] for port in zero_ports
            },
        )
    first_view = evaluations[0].actual_view(ALL_OUTPUT_PORTS)
    second_view = evaluations[1].actual_view(ALL_OUTPUT_PORTS)
    invariant = first_view == second_view
    sample_unselected_flip("bubble", invariant)
    assert invariant, "bubble outputs changed with invalid-source payloads"
    await env.finish(timeout_cycles=1, observe_cycles=0)


@pytest.mark.scenario("S-COMB")
@pytest.mark.asyncio
async def test_scenario_comb(env, ut_check):
    """S-COMB (R-COMB-NO-STATE, CK-COMB).

    Legal stimulus: consecutive combinational evaluations with no clock,
    reset or wait cycles: identical repeat, alternating four valid
    combinations, and payload change under fixed valid. Independent
    expected: each evaluation's outputs equal the current-input combination
    model; repeated identical inputs give identical outputs; changed inputs
    immediately follow the new snapshot with no residual history.
    Completion: repeat_identical, alternate_valid and payload_change
    sequences all compared; bounded finish.
    """
    await env.reset()

    repeat_in0 = _in0(1, "distinct", seed=0)
    repeat_in1 = _in1(1, "distinct", seed=9)
    first = await env.evaluate(repeat_in0, repeat_in1)
    second = await env.evaluate(repeat_in0, repeat_in1)
    repeat_view_1 = first.actual_view(ALL_OUTPUT_PORTS)
    repeat_view_2 = second.actual_view(ALL_OUTPUT_PORTS)
    held_repeat = repeat_view_1 == repeat_view_2
    sample_stateless_sequence("repeat_identical", held_repeat)
    ut_check(
        "M-COMB-REPEAT",
        expected=second.expected_view(ALL_OUTPUT_PORTS),
        actual=repeat_view_2,
    )
    assert held_repeat, "repeated identical input gave different outputs"

    combos = ((0, 0), (0, 1), (1, 0), (1, 1), (0, 0), (1, 1))
    alt_evals = []
    for idx, (v0, v1) in enumerate(combos):
        in0 = _in0(v0, "distinct", seed=idx)
        in1 = _in1(v1, "distinct", seed=idx + 20)
        alt_evals.append(await env.evaluate(in0, in1))
    held_alt = all(
        evaluation.actual_view(ALL_OUTPUT_PORTS)
        == evaluation.expected_view(ALL_OUTPUT_PORTS)
        for evaluation in alt_evals
    )
    sample_stateless_sequence("alternate_valid", held_alt)
    for evaluation in alt_evals:
        ut_check(
            "M-COMB-ALTERNATE",
            expected=evaluation.expected_view(ALL_OUTPUT_PORTS),
            actual=evaluation.actual_view(ALL_OUTPUT_PORTS),
        )
    assert held_alt, "alternating valid sequence deviated from model"

    in0_a = _in0(1, "distinct", seed=1)
    in1_a = _in1(1, "distinct", seed=2)
    in0_b = _in0(1, "flip", seed=1)
    in1_b = _in1(1, "flip", seed=2)
    eval_a = await env.evaluate(in0_a, in1_a)
    eval_b = await env.evaluate(in0_b, in1_b)
    view_a = eval_a.actual_view(ALL_OUTPUT_PORTS)
    view_b = eval_b.actual_view(ALL_OUTPUT_PORTS)
    held_payload = (
        view_a == eval_a.expected_view(ALL_OUTPUT_PORTS)
        and view_b == eval_b.expected_view(ALL_OUTPUT_PORTS)
        and view_a != view_b
    )
    sample_stateless_sequence("payload_change", held_payload)
    ut_check(
        "M-COMB-PAYLOAD-CHANGE",
        expected=eval_a.expected_view(ALL_OUTPUT_PORTS),
        actual=view_a,
    )
    ut_check(
        "M-COMB-PAYLOAD-CHANGE",
        expected=eval_b.expected_view(ALL_OUTPUT_PORTS),
        actual=view_b,
    )
    assert held_payload, "payload change did not follow the new snapshot"
    await env.finish(timeout_cycles=1, observe_cycles=0)


@pytest.mark.scenario("S-OBS")
@pytest.mark.asyncio
async def test_scenario_obs(env, ut_check):
    """S-OBS (R-OBS-IN1-FIELDS, CK-OBS-FIELDS) - consumer contract open.

    Legal stimulus: select in_1 (01) while changing both payloads and read
    the synthesized instrType/exceptionVec_19; select in_0 (10/11) while
    driving in_1 ssid/storeSetHit and changing payloads and read ssid and
    storeSetHit; reconcile the four absent input ports against the real
    DUT port list. Expected: in_1-selected instrType=3'h1,
    exceptionVec_19=1'b0; in_0-selected ssid=6'h0, storeSetHit=1'b0. These
    observations stay open as consumer-contract evidence (no independent
    consumer contract), not a confirmed requirement PASS.
    """
    await env.reset()
    for idx, pattern in enumerate(("distinct", "flip", "ones")):
        in0 = _in0(0, "distinct", seed=idx + 40)
        in1 = _in1(1, pattern, seed=idx)
        evaluation = await env.evaluate(in0, in1)
        _check(
            ut_check,
            "M-OBS-IN1-INSTRTYPE",
            evaluation,
            ("io_out_bits_accessType_instrType",),
        )
        _check(
            ut_check,
            "M-OBS-IN1-EXCV19",
            evaluation,
            ("io_out_bits_uop_exceptionVec_19",),
        )
    assert "accessType_instrType" not in IN1_PAYLOAD_WIDTHS
    assert "uop_exceptionVec_19" not in IN1_PAYLOAD_WIDTHS
    assert getattr(env.dut, "io_in_1_bits_accessType_instrType", None) is None
    assert getattr(env.dut, "io_in_1_bits_uop_exceptionVec_19", None) is None

    for idx, v1 in enumerate((0, 1)):
        in0 = _in0(1, "distinct", seed=idx + 60)
        if idx == 0:
            in1 = _in1(
                v1,
                "distinct",
                seed=idx + 70,
                ssid=0x3F,
                storeSetHit=1,
            )
        else:
            in1 = _in1(
                v1,
                "distinct",
                seed=idx + 70,
                ssid=0x2A,
                storeSetHit=0,
            )
        evaluation = await env.evaluate(in0, in1)
        _check(
            ut_check,
            "M-OBS-IN0-SSID",
            evaluation,
            ("io_out_bits_ssid",),
        )
        _check(
            ut_check,
            "M-OBS-IN0-SET",
            evaluation,
            ("io_out_bits_storeSetHit",),
        )
    assert "ssid" not in IN0_PAYLOAD_WIDTHS
    assert "storeSetHit" not in IN0_PAYLOAD_WIDTHS
    assert getattr(env.dut, "io_in_0_bits_ssid", None) is None
    assert getattr(env.dut, "io_in_0_bits_storeSetHit", None) is None
    await env.finish(timeout_cycles=1, observe_cycles=0)
