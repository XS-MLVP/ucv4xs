"""Self-checks for the Slice environment and comparison chain."""

from __future__ import annotations

import pytest
from toffee import Bin, CoverGroupDef, CoverPointDef, ScoreboardMismatch

from suites.cache.l2.testbenches.slice0.env import (
    CHANNEL_SPECS,
    ARequest,
    DResponse,
    LedgerNotClosedError,
    ResponseIdentity,
    SliceChecker,
    SliceReferenceModel,
    UnexpectedResponseError,
    expected_response_identity,
    observed_response_identity,
)


_ENV_CONTROL_COVER = CoverGroupDef(
    "slice-env-control",
    (
        CoverPointDef(
            "decision",
            {
                "accept": Bin.values("accept"),
                "reject": Bin.values("reject"),
            },
            goal=100.0,
            description="Local envcheck-only coverage control; never DUT credit.",
        ),
    ),
).instantiate("slice-env-control.local", capture=False)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_slice_env_binds_all_ports_and_releases_reset(slice0_env):
    """The fixture supplies a live bound environment already returned to idle."""
    assert slice0_env.initialized
    assert slice0_env.ports.widths("a_input")["bits_address"] == 48
    assert slice0_env.ports.widths("d_output")["bits_data"] == 256
    assert slice0_env.ports.widths("status_output")["error_bits_address"] == 46
    assert len(slice0_env.ports.widths()) == 400
    for channel, specs in CHANNEL_SPECS.items():
        snapshot = slice0_env.ports.snapshot(channel)
        for field, spec in specs.items():
            assert snapshot[field].width == spec.width, (channel, field)
    assert slice0_env.last_cycle is not None
    assert slice0_env.ports.snapshot("status_output")["error_valid"].as_int() == 0
    assert slice0_env.model.status().offered == 0
    assert slice0_env.model.status().outstanding == 0


@pytest.mark.selftest
@pytest.mark.envcheck
def test_slice_checker_accepts_correct_and_rejects_wrong_identity():
    """Known-correct and single-field-negative controls use one comparator."""
    _ENV_CONTROL_COVER.reset()
    request = ARequest(uid="env-control", source=0x2A, address=0x40)
    model = SliceReferenceModel()
    uid = model.offer("a", request, tick=3)
    model.accept_next("a", 4)
    response = DResponse(
        tick=7,
        source=0x2A,
        sink=3,
        opcode=1,
        param=0,
        denied=0,
        corrupt=0,
    )
    completed = model.observe_d(response)

    expected = expected_response_identity(completed)
    actual = observed_response_identity(uid, response)
    checker = SliceChecker("M-ENV-COMPARE")
    checker.check_response(expected=expected, actual=actual)
    _ENV_CONTROL_COVER.sample({"decision": "accept"})
    assert _ENV_CONTROL_COVER.point_coverage("decision") > 0
    positive_report = repr(_ENV_CONTROL_COVER.report())
    assert "accept" in positive_report

    wrong = ResponseIdentity(uid=uid, source=0x2B)
    with pytest.raises(ScoreboardMismatch, match="M-ENV-COMPARE"):
        checker.check_response(expected=expected, actual=wrong)
    _ENV_CONTROL_COVER.sample({"decision": "reject"})
    assert _ENV_CONTROL_COVER.point_coverage("decision") == 100.0
    assert "reject" in repr(_ENV_CONTROL_COVER.report())


@pytest.mark.selftest
@pytest.mark.envcheck
def test_slice_ledger_rejects_duplicate_response():
    """A second D response with the same identity is not silently completed."""
    request = ARequest(uid="env-duplicate", source=0x35)
    model = SliceReferenceModel()
    model.offer("a", request)
    model.accept_next("a", 1)
    response = DResponse(2, 0x35, 0, 1, 0, 0, 0)
    model.observe_d(response)
    with pytest.raises(UnexpectedResponseError, match="M-ENV-D"):
        model.observe_d(response)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_slice_comparison_rejects_identity_swap_with_same_total():
    """Two correct responses pass; swapping ownership fails with count unchanged."""
    model = SliceReferenceModel()
    first_request = ARequest(uid="env-first", source=0x21)
    second_request = ARequest(uid="env-second", source=0x22)
    first_uid = model.offer("a", first_request)
    second_uid = model.offer("a", second_request)
    model.accept_next("a", 1)
    model.accept_next("a", 2)
    first_response = DResponse(4, 0x21, 0, 1, 0, 0, 0)
    second_response = DResponse(5, 0x22, 1, 1, 0, 0, 0)
    first_record = model.observe_d(first_response)
    second_record = model.observe_d(second_response)
    assert model.require_closed().outstanding == 0

    expected = [
        expected_response_identity(first_record),
        expected_response_identity(second_record),
    ]
    ordered = [
        observed_response_identity(first_uid, first_response),
        observed_response_identity(second_uid, second_response),
    ]
    swapped = [ordered[1], ordered[0]]
    checker = SliceChecker("M-ENV-IDENTITY-SWAP")
    checker.check(expected=expected, actual=ordered)
    with pytest.raises(ScoreboardMismatch, match="M-ENV-IDENTITY-SWAP"):
        checker.check(expected=expected, actual=swapped)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_slice_ledger_rejects_unfinished_obligation():
    """require_closed fails instead of silently flushing an accepted request."""
    model = SliceReferenceModel()
    model.offer("a", ARequest(uid="env-open", source=0x41))
    model.accept_next("a", 1)
    with pytest.raises(LedgerNotClosedError, match="M-ENV-LEDGER"):
        model.require_closed()


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_slice_env_drives_a_request_on_real_dut(slice0_env):
    """Drive one width-valid candidate request and observe real acceptance."""
    request = ARequest(
        uid="env-real-a",
        opcode=4,
        param=0,
        size=5,
        source=0x2A,
        address=0x40,
    )
    accepted = await slice0_env.send_a(request)
    assert accepted.uid == "env-real-a"
    assert accepted.record.accepted_tick is not None
    assert slice0_env.model.status().accepted == 1
    assert slice0_env.last_cycle is not None
    assert "a" in slice0_env.last_cycle.fires
    observed = slice0_env.last_cycle.channel("a_input")
    assert observed.valid.as_int() == 1
    assert slice0_env.last_cycle.channel("a_ready").value.as_int() == 1
    assert observed.bits_opcode.as_int() == 4
    assert observed.bits_size.as_int() == 5
    assert observed.bits_source.as_int() == 0x2A
    assert observed.bits_address.as_int() == 0x40
    assert len(slice0_env.last_cycle.snapshots) == len(slice0_env.ports.names())
    with pytest.raises(LedgerNotClosedError, match="M-ENV-LEDGER"):
        await slice0_env.finish(timeout_cycles=1, observe_cycles=0)

    slice0_env.release_inputs()
    assert slice0_env.released
    assert slice0_env.ports.pin("io_in_a_valid").U() == 0
    assert slice0_env.ports.pin("reset").U() == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_slice_env_exception_cleanup_preserves_outstanding_obligation(slice0_env):
    """Cleanup idles pins on failure without fabricating a completed response."""
    with pytest.raises(RuntimeError, match="body failure"):
        try:
            slice0_env.set_ready("d", True)
            await slice0_env.send_a(
                ARequest(
                    uid="env-cleanup-failure",
                    source=0x33,
                    address=0x80,
                )
            )
            raise RuntimeError("body failure")
        finally:
            await slice0_env.shutdown()
            slice0_env.release_inputs()

    assert slice0_env.released
    assert slice0_env.ports.pin("io_in_a_valid").U() == 0
    assert slice0_env.ports.pin("io_in_d_ready").U() == 0
    status = slice0_env.model.status()
    assert status.accepted == 1
    assert status.outstanding == 1
