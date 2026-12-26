"""Environment fixture positive and single-error controls (envcheck).

Each negative control injects one controlled error at a documented layer and
asserts that the failure is observed at the promised checkpoint (checker field
comparison, ledger completion, finish obligation check, ownership/port binding),
not as a setup error.  Every test catches the expected error so the selftest
suite itself reports PASS while proving the check path is active.
"""

from dataclasses import replace

import pytest

from checker import CheckerIncomplete, CheckerMismatch
from env.bundle import (
    OWNER_TAG_EVICT,
    MissingPortError,
    OwnershipConflictError,
    declared_ownership,
    validate_against_dut,
)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_envcheck_positive_probe_and_evict_flow(env):
    """Legal probe + tag/data evict flows complete through the real checker."""
    await env.pipe_ready(1)
    await env.offer_probe(param=1, address=0x40, data=0b110)
    await env.wait_cycles(4)
    await env.respond(0, 0)
    await env.wait_cycles(1)
    await env.offer_evict(
        "tag", addr=0x80, vaddr=0x100, way_en=0xF, clean_only=1, probe=0, probe_id=3
    )
    await env.wait_cycles(4)
    await env.evict_done(1)
    await env.wait_cycles(1)
    await env.offer_evict(
        "data", addr=0x100, vaddr=0x200, way_en=0x3, clean_only=0, probe=0, probe_id=5
    )
    await env.wait_cycles(4)
    await env.evict_done(0)
    status = await env.finish(timeout_cycles=30, observe_cycles=2)
    assert status.completed == 3
    assert status.accepted == 3
    assert status.cancelled == 0
    assert status.outstanding == 0
    assert env.checker.processed == len(env.monitor.captured_ticks)
    report = env.coverage_report()
    assert set(report) == set(env.checker.coverage.groups)
    assert "accept_slot" in repr(report["probe_queue.accept_alloc"])


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_envcheck_positive_probe_replay_retry(env):
    """A replay=1 response retries the probe and does not complete it."""
    await env.pipe_ready(1)
    uid = await env.offer_probe(param=2, address=0x80, data=0b001)
    await env.wait_cycles(4)
    await env.respond(0, 1)
    await env.wait_cycles(4)
    await env.respond(0, 0)
    status = await env.finish(timeout_cycles=30, observe_cycles=2)
    assert status.completed == 1
    assert status.retried == 1
    assert status.outstanding == 0
    assert status.outstanding_uids == ()


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_envcheck_positive_reset_cancels_inflight(env):
    """Reset cancels an accepted probe and the ledger records the cancellation."""
    await env.pipe_ready(0)
    await env.offer_probe(param=0, address=0x40, data=0)
    await env.wait_cycles(1)
    await env.reset()
    status = await env.finish(timeout_cycles=10, observe_cycles=1)
    assert status.accepted == 1
    assert status.cancelled == 1
    assert status.completed == 0
    assert status.outstanding == 0


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_envcheck_negative_wrong_field_detected(env):
    """A corrupted expected probe_param must fail at the payload comparison."""
    original_step = env.checker.model.step

    def corrupt_step(snapshot):
        result = original_step(snapshot)
        if result.expected_outputs.get("io_pipe_req_valid") == 1:
            result.expected_pipe_bits = replace(
                result.expected_pipe_bits,
                probe_param=(result.expected_pipe_bits.probe_param + 1) % 3,
            )
        return result

    env.checker.model.step = corrupt_step
    await env.pipe_ready(1)
    await env.offer_probe(param=1, address=0x40, data=0b110)
    with pytest.raises(CheckerMismatch) as excinfo:
        await env.wait_cycles(4)
    message = str(excinfo.value)
    assert "io_pipe_req_bits_probe_param" in message
    assert "valid=1" in message


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_envcheck_negative_wrong_identity_response_not_completed(env):
    """A response with the wrong id must not complete the accepted probe."""
    await env.pipe_ready(1)
    uid = await env.offer_probe(param=1, address=0x40, data=0b110)
    await env.wait_cycles(4)
    await env.respond(1, 0)
    with pytest.raises(CheckerIncomplete) as excinfo:
        await env.finish(timeout_cycles=3, observe_cycles=0)
    message = str(excinfo.value)
    assert "outstanding=1" in message
    assert str(uid) in message


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_envcheck_negative_missing_response_times_out(env):
    """An accepted probe without a response must fail the bounded finish."""
    await env.pipe_ready(1)
    uid = await env.offer_probe(param=1, address=0x40, data=0b110)
    await env.wait_cycles(4)
    with pytest.raises(CheckerIncomplete) as excinfo:
        await env.finish(timeout_cycles=3, observe_cycles=0)
    message = str(excinfo.value)
    assert "outstanding=1" in message
    assert str(uid) in message


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_envcheck_negative_duplicate_response_single_completion(env):
    """A second response for an already completed id must not double-complete."""
    await env.pipe_ready(1)
    await env.offer_probe(param=1, address=0x40, data=0b110)
    await env.wait_cycles(4)
    await env.respond(0, 0)
    await env.wait_cycles(1)
    await env.respond(0, 0)
    status = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert status.accepted == 1
    assert status.completed == 1
    assert status.retried == 0
    assert status.outstanding == 0


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_envcheck_negative_zero_accept_pending_offer(env):
    """An offered but never accepted identity must keep finish unsettled."""
    env.checker.note_offer("ghost-probe", "probe")
    with pytest.raises(CheckerIncomplete) as excinfo:
        await env.finish(timeout_cycles=1, observe_cycles=0)
    message = str(excinfo.value)
    assert "pending_offer=1" in message
    assert "ghost-probe" in message


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_envcheck_negative_duplicate_owner_claim(env):
    """A second owner claiming an already-owned port must be rejected."""
    registry = declared_ownership()
    with pytest.raises(OwnershipConflictError):
        registry.claim(OWNER_TAG_EVICT, ["io_mem_probe_valid"])


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_envcheck_negative_missing_port_binding(env):
    """A DUT missing one declared leaf must fail the port binding check."""
    class HidingProxy:
        def __init__(self, inner, hidden):
            self.__dict__["_inner"] = inner
            self.__dict__["_hidden"] = hidden

        def __dir__(self):
            return [name for name in dir(self._inner) if name != self._hidden]

        def __getattr__(self, name):
            return getattr(self._inner, name)

    proxy = HidingProxy(env.dut, "io_mem_probe_ready")
    with pytest.raises(MissingPortError):
        validate_against_dut(proxy)
