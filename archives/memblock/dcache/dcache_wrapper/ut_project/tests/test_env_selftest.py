"""Environment facility positive and single-error self-checks.

These tests validate the environment interaction and comparison chain only.
They are marked selftest and envcheck, and they do not grant DUT functional
scenario credit.
"""

import pytest
from toffee import ScoreboardMismatch

from env import SNAPSHOT_BUNDLE_NAMES
from env.api import MINIMAL_TRANSACTIONS, TransactionHandle
from env.bundle import PortOwnershipError
from transactions import (
    CmoRequest,
    LoadRequest,
    MissingFieldError,
    PrefetchRequest,
    UnknownFieldError,
    minimal_load_request,
    minimal_store_request,
)


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


@pytest.mark.asyncio
async def test_env_positive_reset_ready_valid_snapshot_and_checker(env):
    """Legal control: reset, accepted requests, monitor snapshots and check."""
    await env.reset(assert_cycles=2, release_cycles=1)
    await env.wait_cycles(2)
    assert env.dut.reset.value == 0

    prefetch = PrefetchRequest(paddr=0x1000, vaddr=0x2000, pf_source_value=3)
    prefetch_handle = await env.send_prefetch(prefetch)
    assert prefetch_handle.offered and prefetch_handle.accepted
    assert prefetch_handle.acceptance_event is not None
    assert prefetch_handle.state == "accepted"
    assert not prefetch_handle.responded and not prefetch_handle.completed
    observed = await env.recv("prefetch_req_monitor")
    assert observed.value == {
        "paddr": 0x1000,
        "vaddr": 0x2000,
        "pf_source_value": 3,
    }
    env.complete(prefetch_handle)
    assert prefetch_handle.completed and not prefetch_handle.outstanding
    assert env.checker.ledger("prefetch").counts() == {
        "offered": 1,
        "accepted": 1,
        "completed": 1,
        "cancelled": 0,
        "outstanding": 0,
    }

    cmo = CmoRequest(opcode=2, address=0x1234_5678)
    cmo_handle = await env.send_cmo_request(cmo)
    assert cmo_handle.accepted
    observed_cmo = await env.recv("cmo_req_monitor")
    assert observed_cmo.value == {"opcode": 2, "address": 0x1234_5678}
    env.cancel(
        cmo_handle,
        reason="env selftest does not exercise CMO response",
        allow_accepted=True,
    )
    assert cmo_handle.cancelled and not cmo_handle.completed
    assert env.checker.ledger("cmo_req").counts()["cancelled"] == 1

    snapshot = await env.snapshot()
    assert set(snapshot.value) == set(SNAPSHOT_BUNDLE_NAMES)
    assert snapshot.value["cmo_req_monitor"]["ready"] == 1
    assert snapshot.value["prefetch_monitor"]["ready"] == 1

    env.check(expected={"data": 0x5A}, actual={"data": 0x5A})
    assert env.checker.status.checked == 1
    assert env.checker.status.passed == 1
    assert env.checker.status.failed == 0

    ledger = env.checker.ledger("selftest")
    ledger.offer(7)
    ledger.accept(7)
    ledger.complete(7)
    assert ledger.counts() == {
        "offered": 1,
        "accepted": 1,
        "completed": 1,
        "cancelled": 0,
        "outstanding": 0,
    }
    status = await env.finish()
    assert status.failed == 0
    assert status.checked == 1


@pytest.mark.asyncio
async def test_env_single_error_checker_mismatch(env):
    """Wrong expected value is rejected at the Scoreboard comparison point."""
    with pytest.raises(ScoreboardMismatch) as excinfo:
        env.check(expected={"data": 0xAA}, actual={"data": 0xAB})
    assert "data" in str(excinfo.value)
    status = env.checker.status
    assert status.checked == 1
    assert status.failed == 1
    assert status.first_failure is not None

    # finish() must not hide or clear the already observed mismatch.
    final = await env.finish()
    assert final.failed == 1
    assert final.first_failure is not None


@pytest.mark.asyncio
async def test_env_single_error_identity_obligations(env):
    """Unpaid, duplicate and out-of-order identity transitions are rejected."""
    ledger = env.checker.ledger("unpaid")
    ledger.offer(42)
    with pytest.raises(AssertionError, match="accepted before being offered"):
        ledger.accept(99)
    with pytest.raises(AssertionError, match="completed without acceptance"):
        ledger.complete(42)
    ledger.accept(42)
    with pytest.raises(AssertionError, match="accepted more than once"):
        ledger.accept(42)

    # An accepted but incomplete identity blocks finish; finish never clears it.
    with pytest.raises(AssertionError, match="outstanding"):
        await env.finish()
    with pytest.raises(AssertionError, match="outstanding"):
        await env.finish()

    ledger.complete(42)
    with pytest.raises(AssertionError, match="completed more than once"):
        ledger.complete(42)
    status = await env.finish()
    assert ledger.counts()["outstanding"] == 0
    assert status.failed == 0


@pytest.mark.asyncio
async def test_env_single_error_driver_and_ownership_boundaries(env):
    """Illegal field widths, wrong lane, wrong ready side and claim conflict raise."""
    with pytest.raises(ValueError, match="outside the 3-bit range"):
        CmoRequest(opcode=8, address=0)

    request = LoadRequest(
        lane=0,
        cmd=1,
        vaddr=0x40,
        vaddr_dup=0x40,
        mask=0xFF,
        instrtype=0,
        lqIdx_flag=1,
        lqIdx_value=3,
        is128Req=0,
        s1_kill=0,
        s2_kill=0,
        s1_paddr_dup_lsu=0,
        s1_paddr_dup_dcache=0,
    )
    with pytest.raises(ValueError, match="does not match send_load lane"):
        await env.send_load(1, request)

    with pytest.raises(ValueError, match="L2 ready channel"):
        env.set_l2_ready(0, "b", 1)
    with pytest.raises(ValueError, match="spec candidate index"):
        await env.set_spec_ready(3, 1)

    with pytest.raises(PortOwnershipError, match="already claimed"):
        env.bundles.claim_driver("intruder", "store_drive")

    status = await env.finish()
    assert status.failed == 0


@pytest.mark.asyncio
async def test_api_unknown_missing_and_legal_domain_rejected(env):
    """API rejects missing/unknown fields and all-zero masks before any pin write."""
    with pytest.raises(TypeError):
        PrefetchRequest(paddr=0x1000, vaddr=0x1000)  # missing pf_source_value
    with pytest.raises(TypeError):
        PrefetchRequest(
            paddr=0x1000, vaddr=0x1000, pf_source_value=0, extra=1
        )  # unknown field

    with pytest.raises(ValueError, match="outside the legal domain"):
        minimal_load_request(mask=0)
    with pytest.raises(ValueError, match="outside the legal domain"):
        minimal_store_request(mask=0)

    with pytest.raises(TypeError, match="requires PrefetchRequest"):
        await env.send_prefetch(
            {"paddr": 0x1000, "vaddr": 0x1000, "pf_source_value": 0}
        )

    with pytest.raises(MissingFieldError, match="missing fields"):
        await env.drivers["wfi_drive"].send({})
    with pytest.raises(UnknownFieldError, match="unknown fields"):
        await env.drivers["wfi_drive"].send({"wfiReq": 0, "bogus": 1})

    assert env.outstanding_handles() == ()
    status = await env.finish()
    assert status.failed == 0


@pytest.mark.asyncio
async def test_api_handle_states_and_finish_obligations(env):
    """Offered, accepted, responded and completed are distinct; finish rejects unpaid."""
    handle = TransactionHandle(uid=99, channel="prefetch", request={"x": 1})
    with pytest.raises(AssertionError, match="response before acceptance"):
        handle.mark_responded({"data": 0})
    with pytest.raises(AssertionError, match="cannot complete before acceptance"):
        handle.mark_completed()
    handle.mark_accepted("accepted-event")
    with pytest.raises(AssertionError, match="accepted more than once"):
        handle.mark_accepted("again")
    handle.mark_responded({"data": 1}, "unit_monitor")
    with pytest.raises(AssertionError, match="response recorded more than once"):
        handle.mark_responded({"data": 2}, "unit_monitor")
    handle.mark_completed()
    assert handle.state == "completed" and not handle.outstanding
    with pytest.raises(AssertionError, match="completed more than once"):
        handle.mark_completed()

    await env.reset(assert_cycles=2, release_cycles=1)
    request = MINIMAL_TRANSACTIONS["prefetch"]()
    prefetch_handle = await env.send_prefetch(request)
    assert prefetch_handle.offered and prefetch_handle.accepted
    with pytest.raises(AssertionError, match="unsettled transaction handles"):
        await env.finish()
    env.complete(prefetch_handle)
    assert not env.outstanding_handles()
    status = await env.finish()
    assert status.failed == 0

    second = await env.send_prefetch(MINIMAL_TRANSACTIONS["prefetch"]())
    with pytest.raises(AssertionError, match="refusing to cancel an accepted"):
        env.cancel(second, reason="must require explicit allow_accepted")
    env.cancel(
        second,
        reason="facility selftest abandons accepted prefetch explicitly",
        allow_accepted=True,
    )
    assert second.cancelled and second.cancel_reason
    status = await env.finish()
    assert status.failed == 0
