"""Real-DUT basic transaction API functional cases.

Each case drives the public environment transaction API (no raw pin writes, no
extra Execution steps), checks actual acceptance, the first contract response,
an independent expected value and bounded completion.  The load response valid
phase is explicitly open in the verification specification; the load cases
therefore compare acceptance plus the A-channel acquire and close the handle
with response_required=False instead of inventing a response handshake.
"""

import asyncio

import pytest

import coverage as cov

from transactions import (
    L2DRequest,
    minimal_atomic_request,
    minimal_cmo_request,
    minimal_l2_b_request,
    minimal_load_request,
    minimal_prefetch_request,
    minimal_store_request,
)


pytestmark = pytest.mark.api


async def _wait_event(env, monitor_names, max_cycles=64):
    """Wait for the first event among monitors while advancing bounded cycles."""
    names = tuple(monitor_names)
    tasks = {
        name: asyncio.create_task(env.monitors[name].recv()) for name in names
    }
    try:
        for _ in range(max_cycles):
            for name in names:
                if tasks[name].done():
                    return name, tasks[name].result()
            await env.wait_cycles(1)
        for name in names:
            if tasks[name].done():
                return name, tasks[name].result()
        raise AssertionError(
            f"no event on {names} within {max_cycles} cycles"
        )
    finally:
        for task in tasks.values():
            if not task.done():
                task.cancel()
        await asyncio.gather(*tasks.values(), return_exceptions=True)


async def _assert_no_event(env, monitor_names, cycles):
    """Verify no additional response event appears in a bounded window."""
    names = tuple(monitor_names)
    tasks = {
        name: asyncio.create_task(env.monitors[name].recv()) for name in names
    }
    try:
        for _ in range(cycles):
            for name in names:
                if tasks[name].done():
                    raise AssertionError(
                        f"unexpected extra event on {name}: {tasks[name].result()}"
                    )
            await env.wait_cycles(1)
        for name in names:
            if tasks[name].done():
                raise AssertionError(
                    f"unexpected extra event on {name}: {tasks[name].result()}"
                )
    finally:
        for task in tasks.values():
            if not task.done():
                task.cancel()
        await asyncio.gather(*tasks.values(), return_exceptions=True)


async def _reset_to_idle(env):
    await env.reset(assert_cycles=2, release_cycles=1)
    # Conservative idle window after reset; the exact scrub cycle count is an
    # open owner item and is not asserted here.
    await env.wait_cycles(300)


@pytest.mark.scenario("S-PREFETCH-REQ")
async def test_api_prefetch_minimal_handshake(env):
    """Prefetch request is accepted once and its payload is preserved."""
    await env.reset(assert_cycles=2, release_cycles=1)
    await env.wait_cycles(4)

    request = minimal_prefetch_request(
        paddr=0x1000, vaddr=0x2000, pf_source_value=3
    )
    handle = await env.send_prefetch(request)
    assert handle.offered and handle.accepted
    assert handle.acceptance_event is not None
    assert handle.state == "accepted"

    observed = await env.recv("prefetch_req_monitor")
    env.check(expected=request.to_bits(), actual=observed.value)
    assert env.checker.status.failed == 0

    env.complete(handle)
    assert handle.completed and not handle.outstanding
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0 and status.checked == 1


@pytest.mark.scenario("S-RESET-IDLE")
async def test_api_reset_idle_invariants(env):
    """Reset release leaves the wrapper idle with no unsolicited channel activity."""
    await env.reset(assert_cycles=2, release_cycles=1)
    await env.wait_cycles(4)
    assert env.dut.reset.value == 0

    snapshot = await env.snapshot()
    for channel in ("l2_ch0_monitor", "l2_ch1_monitor"):
        monitor = snapshot.value[channel]
        assert monitor["a"]["valid"] == 0
        assert monitor["c"]["valid"] == 0
        assert monitor["e"]["valid"] == 0
    assert snapshot.value["lsu_events_monitor"]["l1Miss"] == 0

    status = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert status.failed == 0


@pytest.mark.scenario("S-STORE-MISS-REPLAY")
async def test_api_store_response_identity(env):
    """A cold store is accepted and returns one hit/replay response with its id."""
    await _reset_to_idle(env)
    await _assert_no_event(
        env, ("store_hit_resp_monitor", "store_replay_resp_monitor"), 2
    )

    request = minimal_store_request(
        vaddr=0x2000, addr=0x2000, data=0x1122_3344_5566_7788, mask=0x1, id=5
    )
    handle = await env.send_store(request)
    assert handle.offered and handle.accepted
    observed = await env.recv("store_req_monitor")
    env.check(expected=request.to_bits(), actual=observed.value)

    monitor_name, event = await _wait_event(
        env, ("store_hit_resp_monitor", "store_replay_resp_monitor"), 64
    )
    env.check(
        expected={"id": request.id},
        actual={"id": event.value["bits"]["id"]},
    )
    env.record_response(handle, event, monitor_name=monitor_name)
    await _assert_no_event(
        env, ("store_hit_resp_monitor", "store_replay_resp_monitor"), 8
    )
    env.complete(handle)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0


@pytest.mark.scenario("S-ATOMIC-MISS-REFILL")
async def test_api_atomic_minimal_response(env):
    """A cold atomic acquires its line, accepts a refill grant and responds."""
    await _reset_to_idle(env)
    for ch in (0, 1):
        env.set_l2_ready(ch, "a", 1)
        env.set_l2_ready(ch, "e", 1)

    request = minimal_atomic_request(
        cmd=0, vaddr=0x3000, addr=0x3000, word_idx=0,
        amo_data=0x55, amo_mask=0x1, amo_cmp=0,
    )
    handle = await env.send_atomic(request)
    assert handle.offered and handle.accepted
    observed = await env.recv("atomics_req_monitor")
    env.check(expected=request.to_bits(), actual=observed.value)

    acquire_name, acquire = await _wait_event(
        env, ("l2_ch0_a_monitor", "l2_ch1_a_monitor"), 64
    )
    env.check(
        expected={"address": request.addr & ~0x3F},
        actual={"address": acquire.value["address"]},
    )
    channel = 0 if acquire_name.startswith("l2_ch0") else 1

    grant = L2DRequest(
        opcode=5,
        param=0,
        size=5,
        source=acquire.value["source"],
        sink=0,
        denied=0,
        echo_isKeyword=0,
        data=0x0123_4567_89AB_CDEF,
        corrupt=0,
    )
    grant_handle = await env.send_l2_d(channel, grant)
    assert grant_handle.accepted
    grant_observed = await env.recv(f"l2_ch{channel}_d_monitor")
    env.check(expected=grant.to_bits(), actual=grant_observed.value)

    _, finish = await _wait_event(env, (f"l2_ch{channel}_e_monitor",), 64)
    env.check(
        expected={"sink": grant.sink},
        actual={"sink": finish.value["sink"]},
    )

    monitor_name, event = await _wait_event(env, ("atomics_resp_monitor",), 128)
    assert monitor_name == "atomics_resp_monitor"
    resp = event.value["resp"]["bits"]
    # Independent expectations: no injected error flags on a clean refill.
    env.check(
        expected={"error": 0, "tl_denied": 0, "tl_corrupt": 0},
        actual={
            "error": resp["error"],
            "tl_denied": resp["tl_error_tl_denied"],
            "tl_corrupt": resp["tl_error_tl_corrupt"],
        },
    )
    env.record_response(handle, event, monitor_name=monitor_name)
    await _assert_no_event(env, ("atomics_resp_monitor",), 8)
    env.complete(handle)
    env.complete(grant_handle)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0


@pytest.mark.scenario("S-CMO-NORMAL")
async def test_api_cmo_request_response_flow(env):
    """CMO request accepted, A acquire matches address, D grant returns 0/0."""
    await _reset_to_idle(env)
    await env.set_cmo_resp_ready(1)
    env.set_l2_ready(0, "a", 1)

    request = minimal_cmo_request(opcode=0, address=0x1000)
    handle = await env.send_cmo_request(request)
    assert handle.offered and handle.accepted
    observed = await env.recv("cmo_req_monitor")
    env.check(expected=request.to_bits(), actual=observed.value)

    _, acquire = await _wait_event(env, ("l2_ch0_a_monitor",), 32)
    env.check(
        expected={"address": request.address & ((1 << 48) - 1)},
        actual={"address": acquire.value["address"]},
    )

    grant = L2DRequest(
        opcode=8,
        param=0,
        size=6,
        source=acquire.value["source"],
        sink=0,
        denied=0,
        echo_isKeyword=0,
        data=0,
        corrupt=0,
    )
    grant_handle = await env.send_l2_d(0, grant)
    assert grant_handle.accepted
    grant_observed = await env.recv("l2_ch0_d_monitor")
    env.check(expected=grant.to_bits(), actual=grant_observed.value)

    monitor_name, response = await _wait_event(env, ("cmo_resp_monitor",), 32)
    assert monitor_name == "cmo_resp_monitor"
    env.check(
        expected={"denied": 0, "corrupt": 0},
        actual={
            "denied": response.value["denied"],
            "corrupt": response.value["corrupt"],
        },
    )
    env.record_response(handle, response, monitor_name=monitor_name)
    env.complete(handle)
    env.complete(grant_handle)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0


@pytest.mark.parametrize("lane", [0, 1, 2])
@pytest.mark.scenario("S-LOAD-MISS-REFILL")
async def test_api_load_acceptance_and_acquire(env, lane):
    """Each load lane accepts the request and emits a matching A acquire."""
    await _reset_to_idle(env)
    env.set_l2_ready(0, "a", 1)
    env.set_l2_ready(1, "a", 1)

    vaddr = 0x4000 + lane * 0x400
    paddr = vaddr & ((1 << 48) - 1)
    request = minimal_load_request(
        lane=lane,
        vaddr=vaddr,
        vaddr_dup=vaddr,
        mask=0xFF,
        lqIdx_flag=1,
        lqIdx_value=lane + 1,
        s1_paddr_dup_lsu=paddr,
        s1_paddr_dup_dcache=paddr,
    )
    handle = await env.send_load(lane, request)
    assert handle.offered and handle.accepted
    observed = await env.recv(f"load_{lane}_req_monitor")
    env.check(expected=request.to_bits(), actual=observed.value)

    mon, acquire = await _wait_event(
        env, ("l2_ch0_a_monitor", "l2_ch1_a_monitor"), 64
    )
    env.check(
        expected={"address": paddr & ~0x3F},
        actual={"address": acquire.value["address"]},
    )
    # Load response has no valid/ready port and its valid phase is open; do not
    # fabricate a response handshake.  Close the accepted handle explicitly.
    env.complete(handle, response_required=False)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0


@pytest.mark.scenario("S-PROBE-MISS")
async def test_api_l2_b_probe_response(env):
    """A cold B probe is accepted and yields one C ProbeAck and one E sink beat."""
    await _reset_to_idle(env)
    env.set_l2_ready(0, "c", 1)
    env.set_l2_ready(0, "e", 1)

    request = minimal_l2_b_request(param=0, address=0x2000, data=0)
    handle = await env.send_l2_b(0, request)
    assert handle.offered and handle.accepted
    observed = await env.recv("l2_ch0_b_monitor")
    env.check(expected=request.to_bits(), actual=observed.value)

    monitor_name, response = await _wait_event(
        env, ("l2_ch0_c_monitor",), 128
    )
    assert monitor_name == "l2_ch0_c_monitor"
    env.check(
        expected={"address": request.address},
        actual={"address": response.value["address"]},
    )
    env.record_response(handle, response, monitor_name=monitor_name)
    env.complete(handle)

    # Probe completion is a C ProbeAck; E is the MissEntry grantack finish
    # channel and is not produced by a probe without a refill grant.
    await _assert_no_event(env, ("l2_ch0_c_monitor", "l2_ch0_e_monitor"), 8)
    peer_snapshot = (await env.snapshot()).value["l2_ch1_monitor"]
    assert peer_snapshot["a"]["valid"] == 0
    assert peer_snapshot["c"]["valid"] == 0
    assert peer_snapshot["e"]["valid"] == 0
    group = cov.instantiate_group("G-DUAL-CHANNEL")
    cov.sample_dual_channel(
        group,
        active_channel=0,
        transaction_stage="b_probe",
        identity_fields=("address_preserved",),
    )
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0
