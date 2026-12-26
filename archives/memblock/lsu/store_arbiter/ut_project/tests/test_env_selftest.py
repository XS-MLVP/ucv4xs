"""Environment self-checks with known correct and single-error samples.

These tests validate the sampling, independent expected model, comparison path,
width handling and completion semantics of the environment itself. They are
marked selftest/envcheck and do not count as DUT functional coverage.
"""

from __future__ import annotations

import pytest
from toffee import Bin, CoverGroupDef, CoverPointDef, ScoreboardMismatch

from ut_project.env import (
    IN0_PAYLOAD_WIDTHS,
    IN1_PAYLOAD_WIDTHS,
    OUT_PAYLOAD_WIDTHS,
    Acceptance,
    EnvironmentError_,
    Evaluation,
    RequestToken,
    bind_checked_widths,
    compare_outputs,
    check_outputs,
)


def _out(field: str) -> str:
    return "io_out_bits_" + field


def make_in0(**overrides) -> dict:
    """Deterministic legal in_0 request with all 19 fields present."""
    values = {field: 0 for field in IN0_PAYLOAD_WIDTHS}
    values.update(
        {
            "accessType_instrType": 0x5,
            "accessType_isCbo": 1,
            "accessType_isCboNoZero": 1,
            "uop_exceptionVec_19": 1,
            "uop_isRVC": 1,
            "uop_ftqPtr_flag": 1,
            "uop_ftqPtr_value": 0x2A,
            "uop_ftqOffset": 0x15,
            "uop_fuOpType": 0xABC,
            "uop_robIdx_flag": 1,
            "uop_robIdx_value": 0x5A,
            "uop_robIdx_isFormer": 1,
            "uop_sqIdx_first_flag": 1,
            "uop_sqIdx_second_flag": 1,
            "uop_sqIdx_value": 0x33,
            "vaddr": 0x123456789AB,
            "fullva": 0xFEDCBA9876543210,
            "size": 0x5,
            "mask": 0xA5A5,
        }
    )
    values.update(overrides)
    return {"valid": 1, **values}


def make_in1(**overrides) -> dict:
    """Deterministic legal in_1 request with all 19 fields present."""
    values = {field: 0 for field in IN1_PAYLOAD_WIDTHS}
    values.update(
        {
            "accessType_isCbo": 0,
            "accessType_isCboNoZero": 1,
            "uop_isRVC": 0,
            "uop_ftqPtr_flag": 1,
            "uop_ftqPtr_value": 0x15,
            "uop_ftqOffset": 0x0A,
            "uop_fuOpType": 0x321,
            "uop_robIdx_flag": 0,
            "uop_robIdx_value": 0xA5,
            "uop_robIdx_isFormer": 0,
            "uop_sqIdx_first_flag": 1,
            "uop_sqIdx_second_flag": 0,
            "uop_sqIdx_value": 0x2B,
            "vaddr": 0x3ABCDEF0123,
            "fullva": 0x7EDCBA9876543210,
            "size": 0x2,
            "mask": 0x5A5A,
            "ssid": 0x2D,
            "storeSetHit": 1,
        }
    )
    values.update(overrides)
    return {"valid": 1, **values}


def idle_in0(**overrides) -> dict:
    request = make_in0(**overrides)
    request["valid"] = 0
    return request


def idle_in1(**overrides) -> dict:
    request = make_in1(**overrides)
    request["valid"] = 0
    return request


def hand_expected_in0(in0: dict) -> dict:
    """Hand-derived independent expectation for in_0 selected."""
    expected = {
        "io_in_1_ready": 0,
        "io_out_valid": 1,
        "io_out_bits_entrance": 0x1,
    }
    for field in OUT_PAYLOAD_WIDTHS:
        if field in IN0_PAYLOAD_WIDTHS:
            expected[_out(field)] = in0[field]
        else:
            expected[_out(field)] = 0
    return expected


def hand_expected_in1(in1: dict) -> dict:
    """Hand-derived independent expectation for in_1 selected."""
    expected = {
        "io_in_1_ready": 1,
        "io_out_valid": 1,
        "io_out_bits_entrance": 0x8,
    }
    for field in OUT_PAYLOAD_WIDTHS:
        if field in IN1_PAYLOAD_WIDTHS:
            expected[_out(field)] = in1[field]
        else:
            expected[_out(field)] = 0
    expected[_out("accessType_instrType")] = 0x1
    expected[_out("uop_exceptionVec_19")] = 0
    return expected


def hand_expected_bubble() -> dict:
    """Hand-derived independent expectation for both sources idle."""
    expected = {
        "io_in_1_ready": 1,
        "io_out_valid": 0,
        "io_out_bits_entrance": 0x2,
    }
    for field in OUT_PAYLOAD_WIDTHS:
        expected[_out(field)] = 0
    expected[_out("accessType_instrType")] = 0x4
    expected[_out("size")] = 0x4
    expected[_out("mask")] = 0xFFFF
    return expected


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_known_correct_and_single_field_wrong(env, ut_check):
    """Positive sample passes hand oracle; one-field counterexample fails."""
    in0 = make_in0()
    in1 = idle_in1()
    evaluation = await env.evaluate(in0, in1, record_coverage=False)

    hand_expected = hand_expected_in0(in0)
    assert evaluation.expected == hand_expected
    expected_view, actual_view = compare_outputs(evaluation)
    assert expected_view == hand_expected
    # Independent known answer checked through the same matrix comparison path.
    ut_check("M-IN0-PASS-FIELDS", expected=hand_expected, actual=actual_view)

    # Copy the positive sample and change exactly one output field.
    wrong_outputs = dict(evaluation.outputs)
    wrong_outputs[_out("vaddr")] ^= 1
    wrong_evaluation = Evaluation(
        inputs=evaluation.inputs,
        outputs=wrong_outputs,
        expected=evaluation.expected,
        sampled_widths=evaluation.sampled_widths,
        selected=evaluation.selected,
        stimulus_mode=evaluation.stimulus_mode,
    )
    with pytest.raises(ScoreboardMismatch, match="M-IN0-PASS-FIELDS"):
        check_outputs(ut_check, "M-IN0-PASS-FIELDS", wrong_evaluation)

    # Contract-allowed variation: unselected source payload changes must not
    # change any output; the same compare path still passes.
    changed_in1 = idle_in1(**{f: (1 << w) - 1 for f, w in IN1_PAYLOAD_WIDTHS.items()})
    variation = await env.evaluate(in0, changed_in1, record_coverage=False)
    assert variation.actual_view() == evaluation.actual_view()
    env.check("M-IN0-PASS-FIELDS", variation)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_valid_combinations_and_bubble(env, ut_check):
    """All four valid combinations and bubble constants match hand answers."""
    in0 = make_in0()
    in1 = make_in1()
    cases = [
        ("M-PRIORITY-00", idle_in0(), idle_in1(), hand_expected_bubble()),
        ("M-PRIORITY-01", idle_in0(), in1, hand_expected_in1(in1)),
        ("M-PRIORITY-10", in0, idle_in1(), hand_expected_in0(in0)),
        ("M-PRIORITY-11", in0, in1, hand_expected_in0(in0)),
    ]
    for matrix_id, req0, req1, hand_expected in cases:
        evaluation = await env.evaluate(req0, req1, record_coverage=False)
        assert evaluation.expected == hand_expected
        expected_view, actual_view = compare_outputs(evaluation)
        assert expected_view == hand_expected
        # Control/entrance/ready matrix outcome uses the hand answer.
        ut_check(
            matrix_id,
            expected=(
                hand_expected["io_out_valid"],
                hand_expected["io_out_bits_entrance"],
                hand_expected["io_in_1_ready"],
            ),
            actual=(
                actual_view["io_out_valid"],
                actual_view["io_out_bits_entrance"],
                actual_view["io_in_1_ready"],
            ),
        )
        env.check(matrix_id, evaluation)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_width_controlled_snapshots(env, ut_check):
    """Width-aware compare accepts compliant widths and rejects restored bit error."""
    # Independent spec-width binding must accept the current compliant DUT.
    bind_checked_widths(env.dut)
    assert env.width_differences() == {}

    in0 = make_in0()
    base = await env.evaluate(in0, idle_in1(), record_coverage=False)
    full_width = env.output_widths[_out("fullva")]
    assert full_width == 64
    restored_bit = 1 << (full_width - 1)
    assert base.expected[_out("fullva")] & restored_bit

    # Controlled clipped snapshot: only 63 bits readable, high bit absent.
    clipped_widths = dict(base.sampled_widths)
    clipped_widths[_out("fullva")] = full_width - 1
    clipped_outputs = dict(base.outputs)
    clipped_outputs[_out("fullva")] = (
        base.expected[_out("fullva")] & ((1 << (full_width - 1)) - 1)
    )
    clipped = Evaluation(
        inputs=base.inputs,
        outputs=clipped_outputs,
        expected=base.expected,
        sampled_widths=clipped_widths,
        selected=base.selected,
        stimulus_mode=base.stimulus_mode,
    )
    expected_view, actual_view = compare_outputs(clipped)
    assert expected_view[_out("fullva")] == actual_view[_out("fullva")]
    assert clipped.width_failures(env.output_widths) == {
        _out("fullva"): (full_width, full_width - 1)
    }

    # Restored compliant snapshot: same compare path compares the full value.
    restored = Evaluation(
        inputs=base.inputs,
        outputs=dict(base.outputs),
        expected=base.expected,
        sampled_widths=dict(base.sampled_widths),
        selected=base.selected,
        stimulus_mode=base.stimulus_mode,
    )
    check_outputs(ut_check, "M-IN0-PASS-FIELDS", restored)

    # Flip only the restored high bit; the same field compare must fail.
    flipped_outputs = dict(base.outputs)
    flipped_outputs[_out("fullva")] ^= restored_bit
    flipped = Evaluation(
        inputs=base.inputs,
        outputs=flipped_outputs,
        expected=base.expected,
        sampled_widths=dict(base.sampled_widths),
        selected=base.selected,
        stimulus_mode=base.stimulus_mode,
    )
    with pytest.raises(ScoreboardMismatch, match="M-IN0-PASS-FIELDS"):
        check_outputs(ut_check, "M-IN0-PASS-FIELDS", flipped)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_validation_completion_and_coverage(env):
    """Reject illegal requests, keep stateless completion, confirm coverage hits."""
    in0 = make_in0()
    in1 = idle_in1()

    missing = dict(in0)
    del missing["mask"]
    with pytest.raises(ValueError, match="missing fields"):
        await env.evaluate(missing, in1, record_coverage=False)

    out_of_range = make_in0(fullva=1 << 64)
    with pytest.raises(ValueError, match="invalid in_0.fullva"):
        await env.evaluate(out_of_range, in1, record_coverage=False)

    unknown = make_in0(extra_field=1)
    with pytest.raises(ValueError, match="unknown fields"):
        await env.evaluate(unknown, in1, record_coverage=False)

    # No reset pin: reset drives idle inputs and returns bubble outputs.
    idle_outputs = await env.reset()
    assert idle_outputs["io_out_valid"] == 0
    assert idle_outputs["io_in_1_ready"] == 1
    assert idle_outputs["io_out_bits_entrance"] == 0x2

    # Finish does not add responses, reset state or mutate the next evaluation.
    first = await env.evaluate(in0, in1, record_coverage=False)
    await env.finish(timeout_cycles=1, observe_cycles=0)
    second = await env.evaluate(in0, in1, record_coverage=False)
    assert first.actual_view() == second.actual_view()

    # Local auxiliary coverage group (capture=False) confirms hit accounting
    # without polluting the formal DUT functional coverage groups.
    coverage = CoverGroupDef(
        "env_selftest_coverage",
        (
            CoverPointDef(
                "valid_combo",
                {
                    "00": Bin.values(0),
                    "01": Bin.values(1),
                    "10": Bin.values(2),
                    "11": Bin.values(3),
                },
            ),
            CoverPointDef(
                "entrance",
                {
                    "in0": Bin.values(1),
                    "in1": Bin.values(8),
                    "bubble": Bin.values(2),
                },
            ),
        ),
    ).instantiate("env_selftest_coverage", capture=False)

    samples = [
        (idle_in0(), idle_in1()),
        (idle_in0(), make_in1()),
        (make_in0(), idle_in1()),
        (make_in0(), make_in1()),
    ]
    for req0, req1 in samples:
        evaluation = await env.evaluate(req0, req1, record_coverage=False)
        snapshot = evaluation.snapshot
        coverage.sample(
            {
                "valid_combo": (snapshot["io_in_0_valid"] << 1)
                | snapshot["io_in_1_valid"],
                "entrance": snapshot["io_out_bits_entrance"],
            }
        )
    report = coverage.report()
    print("env selftest auxiliary coverage report:", report)
    assert coverage.covered
    assert not coverage.uncovered()


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_public_transaction_api_phases(env, ut_check):
    """Exercise the public transaction API phases on one minimal legal request.

    Handoff basis: active scenario S-PRIORITY / matrix M-PRIORITY-10
    (only producer A valid -> out_valid=1, entrance=4'h1, in_1_ready=0).
    This checks the interface contract only; it does not run the functional
    scenario templates owned by later stages.
    """
    await env.reset()
    in0 = make_in0()
    in1 = idle_in1()

    # Public validation rejects missing, unknown and out-of-range fields
    # before any DUT pin is driven.
    missing = dict(in0)
    del missing["vaddr"]
    with pytest.raises(ValueError, match="in_0 missing fields"):
        env.validate_request(missing, in1)
    unknown = make_in0(not_a_field=1)
    with pytest.raises(ValueError, match="unknown fields"):
        env.validate_request(unknown, in1)
    bad_range = make_in0(size=1 << IN0_PAYLOAD_WIDTHS["size"])
    with pytest.raises(ValueError, match="invalid in_0.size"):
        env.validate_request(bad_range, in1)
    bad_valid = make_in0(valid=2)
    with pytest.raises(ValueError, match="invalid in_0.valid"):
        env.validate_request(bad_valid, in1)

    # A rejected request leaves no outstanding obligation.
    with pytest.raises(ValueError):
        await env.send_request(bad_range, in1)
    await env.finish()

    # Phase 1: request sent (validated, driven, settled, held).
    token = await env.send_request(in0, in1)
    assert isinstance(token, RequestToken)
    assert not token.closed
    assert token.flat_inputs["io_in_0_valid"] == 1
    assert token.flat_inputs["io_in_1_valid"] == 0

    # Phase 2: accepted, derived from the same settled snapshot.
    acceptance = env.wait_accepted(token)
    assert isinstance(acceptance, Acceptance)
    assert acceptance.in_0_accepted is True
    assert acceptance.in_1_accepted is False
    assert acceptance.in_1_ready == 0
    assert acceptance.accepted_count == 1

    # finish must not silently drop a sent-but-unreceived request.
    with pytest.raises(EnvironmentError_, match="not completed"):
        await env.finish()

    # Phase 3: response returned with sampled widths and spec-precision expected.
    response = env.receive(token)
    assert isinstance(response, Evaluation)
    assert token.closed
    assert response.inputs["io_in_0_valid"] == 1
    assert response.inputs["io_in_1_valid"] == 0
    assert response.outputs["io_in_1_ready"] == 0
    assert response.outputs["io_out_valid"] == 1
    assert response.outputs["io_out_bits_entrance"] == 0x1
    assert response.sampled_widths["io_out_bits_fullva"] == 64
    assert response.sampled_widths["io_out_bits_mask"] == 16
    assert response.expected == hand_expected_in0(in0)
    assert response.accepted_in0 is True
    assert response.accepted_in1 is False
    env.check("M-PRIORITY-10", response)

    # Phase 4: finished after the obligation is closed; finish does not mutate.
    await env.finish(timeout_cycles=1, observe_cycles=0)
    repeat = await env.evaluate(in0, in1, record_coverage=False)
    assert repeat.actual_view() == response.actual_view()

    # A closed token cannot be reused to fabricate a second response.
    with pytest.raises(EnvironmentError_, match="already closed"):
        env.receive(token)
    with pytest.raises(EnvironmentError_, match="already closed"):
        env.wait_accepted(token)
