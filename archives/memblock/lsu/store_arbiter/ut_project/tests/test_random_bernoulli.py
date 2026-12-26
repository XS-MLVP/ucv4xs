"""Constrained-random legal Bernoulli test for Arbiter3_StoreStageIO.

This node closes the remaining functional-coverage stimulus gap recorded by the
full run: the `stimulus_mode.random_bernoulli` bin of the formal
`arbiter.arbitration` group. Design spec section 6 requires continuous legal
evaluations under independent random Bernoulli excitation on both producers.

Legal stimulus: each iteration independently draws producer A valid level
with Bernoulli(p=0.5) and fills every declared payload field of both producers
with a legal full-width random value (valid=0 payloads are allowed to be
non-default don't-care values so leakage would be visible). Producer B obeys
the legal backpressure history: while io_in_1_valid && !io_in_1_ready, its
valid level and payload are held unchanged until a later evaluation accepts
the request. The DUT is purely combinational; every evaluation drives the
pins, waits for CombStable and samples one immutable snapshot.

Independent expected: `ut_project.env.expected_outputs_from_inputs` derives
the answer only from the sampled input snapshot and the documented candidate
rules; actual values are read from the same settled real DUT snapshot. Every
result is compared through the existing planned matrix IDs with the same
independent criterion as the directed scenario nodes, and functional coverage
is sampled from the snapshot before the comparison can fail.

Completion obligation: all scheduled evaluations are driven, settled, sampled
and compared; the realized sequence must contain all four valid combinations
and all three selection classes (in_0, in_1, bubble); `env.finish` confirms no
outstanding request tokens. Basis stays inferred/open per derive mode; this
node adds no confirmed-contract claim for the two open gaps.
"""

from __future__ import annotations

from random import Random

import pytest

from ut_project.env import (
    IN0_PAYLOAD_WIDTHS,
    IN1_PAYLOAD_WIDTHS,
    OUT_PAYLOAD_FIELDS,
)

RANDOM_EVALUATIONS = 64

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

PRIORITY_MATRIX = {
    0b00: "M-PRIORITY-00",
    0b01: "M-PRIORITY-01",
    0b10: "M-PRIORITY-10",
    0b11: "M-PRIORITY-11",
}

BUBBLE_NONZERO_FIELDS = (
    "accessType_instrType",
    "size",
    "mask",
)

CONTROL_PORTS = ("io_out_valid", "io_out_bits_entrance")


def _out(field: str) -> str:
    return "io_out_bits_" + field


def _random_request(rng: Random, widths: dict[str, int], valid: int) -> dict:
    request = {"valid": int(valid)}
    for field, width in widths.items():
        request[field] = rng.getrandbits(width)
    return request


def _expected_gated_value(evaluation, field: str, sources: tuple[str, ...]) -> int:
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


@pytest.mark.random
@pytest.mark.scenario(
    "S-PRIORITY",
    "S-READY",
    "S-IN0-PASS",
    "S-IN1-PASS",
    "S-ISOLATION",
    "S-BUBBLE",
    "S-COMB",
)
@pytest.mark.asyncio
async def test_random_bernoulli_legal_evaluations(env, ut_check, request):
    """Continuous legal independent Bernoulli evaluations with full comparison."""
    await env.reset()
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)

    records = []
    seen_combos = set()
    seen_selected = set()
    held_in1 = None
    for index in range(RANDOM_EVALUATIONS):
        v0 = 1 if rng.random() < 0.5 else 0
        in0 = _random_request(rng, IN0_PAYLOAD_WIDTHS, v0)
        if held_in1 is not None:
            # Producer B was backpressured (valid && !ready) on the previous
            # evaluation: keep its request and payload unchanged until accepted.
            in1 = dict(held_in1)
        else:
            v1 = 1 if rng.random() < 0.5 else 0
            in1 = _random_request(rng, IN1_PAYLOAD_WIDTHS, v1)
        v1 = int(in1["valid"])
        evaluation = await env.evaluate(
            in0, in1, stimulus_mode="random_bernoulli"
        )
        seen_combos.add((v0 << 1) | v1)
        seen_selected.add(evaluation.selected)
        records.append((index, evaluation))
        # Expected ready is ~in_0_valid; hold producer B while backpressured.
        held_in1 = in1 if (v1 and v0) else None

    expected_by_matrix: dict[str, dict[str, int]] = {}
    actual_by_matrix: dict[str, dict[str, int]] = {}

    def record(mid: str, key: str, expected_value, actual_value) -> None:
        expected_by_matrix.setdefault(mid, {})[key] = int(expected_value)
        actual_by_matrix.setdefault(mid, {})[key] = int(actual_value)

    in0_pass_ports = CONTROL_PORTS + tuple(
        _out(field) for field in IN0_PAYLOAD_WIDTHS
    )
    in1_pass_ports = CONTROL_PORTS + tuple(
        _out(field) for field in IN1_PAYLOAD_WIDTHS
    )
    bubble_zero_ports = tuple(
        _out(field)
        for field in OUT_PAYLOAD_FIELDS
        if field not in BUBBLE_NONZERO_FIELDS
    )

    for index, evaluation in records:
        tag = f"e{index}"
        v0 = int(evaluation.inputs["io_in_0_valid"])
        v1 = int(evaluation.inputs["io_in_1_valid"])
        expected = evaluation.expected
        actual = evaluation.outputs

        record(
            PRIORITY_MATRIX[(v0 << 1) | v1],
            tag + ":io_out_valid",
            expected["io_out_valid"],
            actual["io_out_valid"],
        )
        record(
            PRIORITY_MATRIX[(v0 << 1) | v1],
            tag + ":io_out_bits_entrance",
            expected["io_out_bits_entrance"],
            actual["io_out_bits_entrance"],
        )

        ready_mid = "M-READY-IN0-LOW" if v0 == 0 else "M-READY-IN0-HIGH"
        record(
            ready_mid,
            tag + ":io_in_1_ready",
            1 - v0,
            actual["io_in_1_ready"],
        )
        if v0:
            record(
                "M-READY-IN0-ACCEPT",
                tag + ":io_out_valid",
                1,
                actual["io_out_valid"],
            )
            record(
                "M-READY-IN0-ACCEPT",
                tag + ":io_out_bits_entrance",
                1,
                actual["io_out_bits_entrance"],
            )
            record(
                "M-READY-IN0-ACCEPT",
                tag + ":in_0_accepted",
                1,
                int(evaluation.accepted_in0),
            )
        record(
            "M-READY-IN1-HANDSHAKE",
            tag + ":in_1_accepted",
            int(bool(v1 and not v0)),
            int(evaluation.accepted_in1),
        )

        if v0:
            for port in in0_pass_ports:
                record(
                    "M-IN0-PASS-FIELDS",
                    tag + ":" + port,
                    expected[port],
                    actual[port],
                )
            record(
                "M-IN0-PASS-SYNTH-SSID",
                tag + ":io_out_bits_ssid",
                expected["io_out_bits_ssid"],
                actual["io_out_bits_ssid"],
            )
            record(
                "M-IN0-PASS-SYNTH-SET",
                tag + ":io_out_bits_storeSetHit",
                expected["io_out_bits_storeSetHit"],
                actual["io_out_bits_storeSetHit"],
            )
        elif v1:
            for port in in1_pass_ports:
                record(
                    "M-IN1-PASS-FIELDS",
                    tag + ":" + port,
                    expected[port],
                    actual[port],
                )
            record(
                "M-IN1-PASS-INSTRTYPE",
                tag + ":io_out_bits_accessType_instrType",
                expected["io_out_bits_accessType_instrType"],
                actual["io_out_bits_accessType_instrType"],
            )
            record(
                "M-IN1-PASS-EXCV19",
                tag + ":io_out_bits_uop_exceptionVec_19",
                expected["io_out_bits_uop_exceptionVec_19"],
                actual["io_out_bits_uop_exceptionVec_19"],
            )
        else:
            record(
                "M-BUBBLE-CTRL",
                tag + ":io_out_valid",
                expected["io_out_valid"],
                actual["io_out_valid"],
            )
            record(
                "M-BUBBLE-CTRL",
                tag + ":io_in_1_ready",
                expected["io_in_1_ready"],
                actual["io_in_1_ready"],
            )
            record(
                "M-BUBBLE-ENTRANCE",
                tag + ":io_out_bits_entrance",
                expected["io_out_bits_entrance"],
                actual["io_out_bits_entrance"],
            )
            for field in BUBBLE_NONZERO_FIELDS:
                port = _out(field)
                record(
                    "M-BUBBLE-CONST-NONZERO",
                    tag + ":" + port,
                    expected[port],
                    actual[port],
                )
            for port in bubble_zero_ports:
                record(
                    "M-BUBBLE-CONST-ZERO",
                    tag + ":" + port,
                    expected[port],
                    actual[port],
                )

        for field, sources in GATED_FIELDS:
            port = _out(field)
            record(
                GATED_MATRIX[field],
                tag,
                _expected_gated_value(evaluation, field, sources),
                actual[port],
            )

    assert seen_combos == {0b00, 0b01, 0b10, 0b11}, (
        f"seed {seed} random evaluations missed valid combos: {seen_combos}"
    )
    assert seen_selected == {"in0", "in1", "bubble"}, (
        f"seed {seed} random evaluations missed selection classes: "
        f"{seen_selected}"
    )

    for matrix_id in sorted(expected_by_matrix):
        ut_check(
            matrix_id,
            expected=expected_by_matrix[matrix_id],
            actual=actual_by_matrix[matrix_id],
        )

    await env.finish(timeout_cycles=1, observe_cycles=0)
