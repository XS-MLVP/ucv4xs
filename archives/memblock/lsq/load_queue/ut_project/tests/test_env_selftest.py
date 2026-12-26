"""Environment self-checks with paired positive and negative controls.

These cases validate only the LoadQueue environment interaction, sampling,
comparison, coverage and completion chain.  They are marked selftest and
envcheck and do not count as DUT functional scenario coverage.
"""

from __future__ import annotations

from collections.abc import Mapping

import pytest
from toffee import ScoreboardMismatch

from ut_project.coverage import (
    VLQ_ALLOC,
    check_selftest_group,
    make_selftest_group,
)
from ut_project.env import (
    CompletionError,
    OwnershipError,
    TransactionLedger,
    TransactionValidationError,
    bind_loadqueue,
)


def _rar_request():
    return {
        "req_valid": 1,
        "req_bits_robIdx_flag": 0,
        "req_bits_robIdx_value": 0,
        "req_bits_robIdx_isFormer": 0,
        "req_bits_paddr": 0x1000,
        "req_bits_lqIdx_flag": 0,
        "req_bits_lqIdx_value": 0,
        "req_bits_dataValid": 0,
        "req_bits_nc": 0,
        "revokeLastCycle": 0,
        "revokeLastLastCycle": 0,
    }


class _DecodedView(Mapping):
    def __init__(self, data):
        self._data = dict(data)

    def __getitem__(self, key):
        return self._data[key]

    def __iter__(self):
        return iter(self._data)

    def __len__(self):
        return len(self._data)

    def as_dict(self):
        return dict(self._data)


class _ControlledSnapshot(Mapping):
    """Immutable mapping view supplying one decoded output view for checks."""

    def __init__(self, view, data):
        self._view = view
        self._data = _DecodedView(data)

    def __getitem__(self, key):
        if key != self._view:
            raise KeyError(key)
        return self._data

    def __iter__(self):
        return iter((self._view,))

    def __len__(self):
        return 1


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_sampling_comparison_timing_and_completion(env, ut_check):
    """Validate sampling phase, full-view comparison, mutation and completion."""
    await env.reset()
    assert env.checker.width_report() == ()
    expected = {"req_ready": 1, "resp_valid": 1, "resp_bits_nuke": 0}

    # Positive control: one legal query on an empty RAR yields one response
    # with no nuke on the following sampled edge.
    await env.step({"rarNukeQuery_req_0": _rar_request()})
    snap_response = await env.step({})
    actual = env.check_output_view(
        ut_check, "M-RAR-MISS-NONUKE", "rarNukeQuery_resp_0", expected, snap_response
    )
    assert actual == expected

    # Negative control from the same positive snapshot: change one field only.
    mutated = dict(actual)
    mutated["resp_bits_nuke"] = 1
    with pytest.raises(ScoreboardMismatch, match="M-RAR-MISS-NONUKE"):
        env.check_output_view(
            ut_check,
            "M-RAR-MISS-NONUKE",
            "rarNukeQuery_resp_0",
            expected,
            _ControlledSnapshot("rarNukeQuery_resp_0", mutated),
        )

    # Negative control by timing only: the request-edge snapshot has the same
    # expected payload but no response yet, so the first-response check rejects it.
    fresh = await env.reset()
    await env.step({"rarNukeQuery_req_0": _rar_request()})
    request_edge = await env.step({})
    early = env.checker.decode_output_view(fresh, "rarNukeQuery_resp_0")
    assert early["resp_valid"] == 0
    with pytest.raises(ScoreboardMismatch, match="M-RAR-MISS-NONUKE"):
        env.check_output_view(
            ut_check, "M-RAR-MISS-NONUKE", "rarNukeQuery_resp_0", expected, fresh
        )

    # No duplicate response after the first completion.
    assert env.checker.decode_output_view(request_edge, "rarNukeQuery_resp_0")[
        "resp_valid"
    ] == 1
    after = await env.step({})
    assert env.checker.decode_output_view(after, "rarNukeQuery_resp_0")[
        "resp_valid"
    ] == 0

    # Positive completion path with the ledger settled.
    env.ledger.offer("rar-0")
    env.ledger.accept("rar-0")
    env.ledger.complete("rar-0")
    summary = await env.finish(timeout_cycles=2, observe_cycles=1)
    assert summary.completed == 1
    assert summary.outstanding == ()

    # Negative completion path: an accepted request without response fails the
    # bounded finish at the completion check, not at a value comparison.
    env.ledger.offer("rar-missing")
    env.ledger.accept("rar-missing")
    with pytest.raises(CompletionError, match="outstanding"):
        await env.finish(timeout_cycles=2, observe_cycles=0)
    env.ledger.cancel("rar-missing")
    assert env.ledger.assert_settled().outstanding == ()


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_completion_ledger_and_coverage_local_controls(env, ut_check):
    """Check identity accounting and coverage sampling paths locally."""
    ledger = TransactionLedger()
    ledger.offer(1)
    ledger.offer(2)
    ledger.accept(1)
    ledger.accept(2)
    ledger.complete(1)
    ledger.cancel(2)
    summary = ledger.assert_settled()
    assert (summary.offered, summary.accepted, summary.completed, summary.cancelled) == (
        2,
        2,
        1,
        1,
    )

    with pytest.raises(CompletionError, match="already offered"):
        ledger.offer(1)
    with pytest.raises(CompletionError, match="cannot complete"):
        ledger.complete(2)
    ledger.offer(3)
    with pytest.raises(CompletionError, match="outstanding"):
        ledger.assert_settled()

    aux = make_selftest_group()
    report = check_selftest_group(aux)
    assert aux.covered
    assert report is not None

    # Formal coverage schema accepts a full legal record locally with
    # capture=False and rejects a missing field before any DUT credit.
    formal = VLQ_ALLOC.instantiate("selftest.vlq_alloc", capture=False)
    for record in (
        {
            "enq_batch": 1,
            "deq_outcome": "single_complete",
            "lqidx_relation": "contiguous",
        },
        {
            "enq_batch": 2,
            "deq_outcome": "prefix_advance",
            "lqidx_relation": "gapped",
        },
        {
            "enq_batch": 8,
            "deq_outcome": "gap_stall",
            "lqidx_relation": "wrap_boundary",
        },
        {
            "enq_batch": 1,
            "deq_outcome": "no_ghost",
            "lqidx_relation": "contiguous",
        },
        {
            "enq_batch": 1,
            "deq_outcome": "wrap_conserved",
            "lqidx_relation": "gapped",
        },
    ):
        formal.sample(record)
    assert formal.covered

    # Comparison also uses the matrix checker for the local coverage sample.
    env.checker.check_value(ut_check, "M-VLQ-SINGLE-COMPLETE", expected=1, actual=1)
    with pytest.raises(ScoreboardMismatch, match="M-VLQ-SINGLE-COMPLETE"):
        env.checker.check_value(
            ut_check, "M-VLQ-SINGLE-COMPLETE", expected=1, actual=0
        )


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_width_controlled_restored_bit_counterexample(env, ut_check):
    """Controlled spec-width snapshot and restored-bit counterexample."""
    expected = {"valid": 0, "bits": 0}
    good = _ControlledSnapshot("lqDeq", expected)
    assert (
        env.check_output_view(
            ut_check, "M-VLQ-SINGLE-COMPLETE", "lqDeq", expected, good
        )
        == expected
    )
    flipped = _ControlledSnapshot("lqDeq", {"valid": 0, "bits": 1 << 3})
    with pytest.raises(ScoreboardMismatch, match="M-VLQ-SINGLE-COMPLETE"):
        env.check_output_view(
            ut_check, "M-VLQ-SINGLE-COMPLETE", "lqDeq", expected, flipped
        )
    # This does not assert any gap in the real DUT; it only checks the same
    # comparison path detects a single flipped restored bit.
    assert env.checker.width_report() == ()


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_binding_direction_and_ownership_controls(env):
    """Binding rejects wrong-direction and conflicting-owner claims."""
    ports = bind_loadqueue(env.dut)
    ports.claim_channel_inputs("owner-a", "reset")
    with pytest.raises(OwnershipError):
        ports.claim_channel_inputs("owner-b", "reset")
    with pytest.raises(OwnershipError):
        ports.claim_channel_inputs("owner-a", "lqDeq")
    ports.release_owner("owner-a")
    ports.claim_channel_inputs("owner-b", "reset")

    with pytest.raises(ValueError):
        env.driver._prepare({"reset": {}})
    with pytest.raises(KeyError):
        env.driver._prepare({"lqDeq": {"valid": 0, "bits": 0}})
    with pytest.raises(ValueError):
        env.driver._prepare({"reset": {"reset": 2}})


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_public_transaction_api_admission_controls(env):
    """Reject unknown/missing/out-of-range fields and wrong channels/lanes."""
    good = _rar_request()
    request = env.validate_request("rarNukeQuery_req", good, lane=0)
    assert request.view == "rarNukeQuery_req_0"
    assert request.payload["req_bits_paddr"] == 0x1000
    assert request.spec_widths["req_bits_lqIdx_value"] == 7

    missing = dict(good)
    missing.pop("req_bits_paddr")
    unknown = dict(good)
    unknown["unknown_field"] = 1
    out_of_range = dict(good)
    out_of_range["req_bits_lqIdx_value"] = 1 << 7
    negative = dict(good)
    negative["req_bits_robIdx_value"] = -1
    non_int = dict(good)
    non_int["req_valid"] = True

    for payload in (missing, unknown, out_of_range, negative, non_int):
        with pytest.raises(TransactionValidationError):
            env.validate_request("rarNukeQuery_req", payload, lane=0)
    with pytest.raises(TransactionValidationError):
        env.validate_request("unknown_channel", good, lane=0)
    with pytest.raises(TransactionValidationError):
        env.validate_request("rarNukeQuery_resp", good, lane=0)
    with pytest.raises(TransactionValidationError):
        env.validate_request("rarNukeQuery_req", good, lane=3)
    with pytest.raises(TransactionValidationError):
        env.validate_request("rarNukeQuery_req", good)

    # valid=0 is a legal field value but not a transaction; it must be rejected
    # before an edge is emitted.
    await env.reset()
    before_tick = env.tick
    idle = dict(good)
    idle["req_valid"] = 0
    with pytest.raises(TransactionValidationError):
        await env.issue_request("rarNukeQuery_req", idle, lane=0)
    assert env.tick == before_tick
