"""Environment self-checks for the StoreQueue Toffee testbench.

These tests verify the verification environment itself (interaction, sampling,
width-aware comparison and negative controls).  They are deliberately marked
selftest/envcheck: they are not DUT functional-scenario credit.
"""

import pytest
from toffee import ScoreboardMismatch

from ut_project.env import PortBindingError, StoreQueueSample


RESET_IDLE_RECORDS = {
    "status.sqEmpty": (1, 1),
    "status.sqFull": (1, 0),
    "toLsqEnqCtrl.sqRecoverStall": (1, 0),
    "toLsqEnqCtrl.sqDeq.valid": (1, 0),
    "toLsqEnqCtrl.sqRedirectPtr.valid": (1, 0),
    "writeToSbuffer.port0.req.valid": (1, 0),
    "writeToSbuffer.port1.req.valid": (1, 0),
    "toDCache.req.valid": (1, 0),
    "toUncacheBuffer.req.valid": (1, 0),
    "writeBack.valid": (1, 0),
    "exceptionInfo.valid": (1, 0),
    "forward.lane0.s2Resp.valid": (1, 0),
    "forward.lane1.s2Resp.valid": (1, 0),
    "forward.lane2.s2Resp.valid": (1, 0),
}

FORWARD_LANE = 0
FORWARD_VADDR = 0x1000
FORWARD_SQ_IDX = 0
FORWARD_SIZE = 2
FORWARD_PADDR = 0x1000


def _no_match_mask_records():
    """Independent no-match expectation: no byte of the load may be forwarded."""
    return {
        f"forward.lane{FORWARD_LANE}.s2Resp.bits.forwardMask.byte{byte}": (1, 0)
        for byte in range(16)
    }


async def _issue_reset_and_forward(env):
    reset = await env.reset(high_cycles=2, release_cycles=1)
    response = await env.forward_query(
        lane=FORWARD_LANE,
        vaddr=FORWARD_VADDR,
        sq_idx=FORWARD_SQ_IDX,
        size=FORWARD_SIZE,
        paddr=FORWARD_PADDR,
        s1_kill=0,
    )
    return reset, response


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_reset_and_forward_positive(env):
    """Known-correct sample: reset idle controls and fixed-latency no-hit."""
    reset, fwd = await _issue_reset_and_forward(env)

    # Reset releases to an empty queue with no active output valid.
    env.compare_field_records(
        "M-RESET-IDLE-CTRL", reset.after[-1], RESET_IDLE_RECORDS
    )

    # Fixed-latency pipeline: request sampled at edge 1, s2 valid at edge 2,
    # and no repeated response on the trailing edge.
    env.compare_field_records(
        "M-FWD-PIPE-PHASE",
        fwd.accepted_snapshot,
        {f"forward.lane{FORWARD_LANE}.s2Resp.valid": (1, 0)},
    )
    env.compare_field_records(
        "M-FWD-PIPE-PHASE",
        fwd.response_snapshot,
        {f"forward.lane{FORWARD_LANE}.s2Resp.valid": (1, 1)},
    )
    env.compare_field_records(
        "M-FWD-PIPE-PHASE",
        fwd.trailing_snapshot,
        {f"forward.lane{FORWARD_LANE}.s2Resp.valid": (1, 0)},
    )

    # Empty queue: no older store can match, so all forwarded mask bits are 0.
    actual_mask_records = env.compare_field_records(
        "M-FWD-MATCH-NOHIT",
        fwd.response_snapshot,
        _no_match_mask_records(),
    )
    assert all(width == 1 and value == 0 for _, width, value in actual_mask_records)
    assert not fwd.response_snapshot.width_mismatches


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_forward_negative_control_mask(env):
    """Negative control: copy the positive sample and flip one mask bit."""
    _, fwd = await _issue_reset_and_forward(env)
    expected = _no_match_mask_records()
    # Same input, same expected path, one constrained observation changed.
    expected[f"forward.lane{FORWARD_LANE}.s2Resp.bits.forwardMask.byte3"] = (1, 1)
    with pytest.raises(ScoreboardMismatch, match="M-FWD-MATCH-NOHIT"):
        env.compare_field_records(
            "M-FWD-MATCH-NOHIT", fwd.response_snapshot, expected
        )


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_forward_negative_control_phase(env):
    """Negative control: move the response one cycle in the same compare path."""
    _, fwd = await _issue_reset_and_forward(env)
    with pytest.raises(ScoreboardMismatch, match="M-FWD-PIPE-PHASE"):
        env.compare_field_records(
            "M-FWD-PIPE-PHASE",
            fwd.trailing_snapshot,
            {f"forward.lane{FORWARD_LANE}.s2Resp.valid": (1, 1)},
        )


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_input_contract_rejects_bad_fields(env):
    """Unknown fields and out-of-range values must fail before driving."""
    with pytest.raises(PortBindingError):
        await env.step({"enq.lane0.unknown_field": 1})
    with pytest.raises(PortBindingError):
        await env.step({"control.clock": 1})
    with pytest.raises(ValueError):
        await env.step({"forward.lane0.s0Req.bits.vaddr": 1 << 50})
    with pytest.raises(TypeError):
        await env.step({"enq.lane0.valid": True})

    # The public transaction API validates the same contract before driving.
    valid_request = {
        "lane": 0,
        "vaddr": 0x1000,
        "sq_idx": 0,
        "sq_first": 0,
        "sq_second": 0,
        "size": 2,
        "paddr": 0x1000,
        "load_wait_bit": 0,
        "load_wait_strict": 0,
        "wait_sq_idx": 0,
        "wait_first": 0,
        "wait_second": 0,
        "s1_kill": 0,
    }
    with pytest.raises(PortBindingError, match="unknown field"):
        await env.send_request("forward", {**valid_request, "unknown": 1})
    missing = dict(valid_request)
    del missing["paddr"]
    with pytest.raises(PortBindingError, match="missing required field"):
        await env.send_request("forward", missing)
    with pytest.raises(ValueError):
        await env.send_request("forward", {**valid_request, "vaddr": 1 << 50})
    with pytest.raises(TypeError):
        await env.send_request("forward", {**valid_request, "s1_kill": True})
    with pytest.raises(ValueError):
        await env.send_request("forward", {**valid_request, "lane": 3})
    with pytest.raises(PortBindingError):
        await env.send_request("unknown", valid_request)


class _FakeLeaf:
    def __init__(self, width, value):
        self.width = width
        self._value = value

    def as_int(self):
        return self._value


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_coverage_sampling_reports_local_hit(env):
    """Auxiliary capture=False group records expected bin without formal credit."""
    group_id = "DIAG-UNOBSERVED-GAPS"
    point = "gap_boundary"
    group = env.coverage.groups[group_id]
    assert group.point_coverage(point) == 0.0
    env.sample_coverage(group_id, {point: "vecinactive_constant"})
    assert group.point_coverage(point) > 0.0
    uncovered = group.uncovered()
    assert all("vecinactive_constant" not in str(item) for item in uncovered)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_comparator_checks_width_together_with_value(env):
    """Controlled snapshot: equal value with wrong width must be rejected."""
    path = f"forward.lane{FORWARD_LANE}.s2Resp.bits.forwardMask.byte0"
    nested = {"forward": {f"lane{FORWARD_LANE}": {"s2Resp": {"bits": {
        "forwardMask": {"byte0": _FakeLeaf(2, 1)}
    }}}}}
    sample = StoreQueueSample(nested)
    with pytest.raises(ScoreboardMismatch, match="M-FWD-MATCH-NOHIT"):
        env.compare_field_records(
            "M-FWD-MATCH-NOHIT", sample, {path: (1, 1)}
        )
    # Exact-width controlled sample follows the same path and passes.
    nested_ok = {"forward": {f"lane{FORWARD_LANE}": {"s2Resp": {"bits": {
        "forwardMask": {"byte0": _FakeLeaf(1, 1)}
    }}}}}
    ok_sample = StoreQueueSample(nested_ok)
    env.compare_field_records(
        "M-FWD-MATCH-NOHIT", ok_sample, {path: (1, 1)}
    )
