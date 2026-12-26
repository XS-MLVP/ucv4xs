"""Deferred/open-contract observation scenarios for MissQueue.

These tests execute the deferred scenarios from
ut_project/docs/spec/verification/MissQueue.md and the open-contract
requirements in ut_project/docs/spec/design/MissQueue.md.  Their expectations
are inferred (document_mode=derive) or unresolved between the provided
documentation and the current RTL, so they are marked `uncertain`: the
stimulus is legal/observable and is recorded through the coverage bins, but no
single-sided PASS verdict is claimed and the scenarios remain open residuals.

Every test only drives the MissQueueEnv transaction API and observes captured
snapshots; no direct pin writes or DUT Step calls are used.
"""

from __future__ import annotations

import pytest

from env import (
    CBO_ACK_OPCODE,
    CMO_OPCODE_CLEAN,
    GRANT_DATA_OPCODE,
    GRANT_OPCODE,
    SOURCE_AMO,
    SOURCE_LOAD,
    SOURCE_STORE,
    CmoRequest,
    GrantBeat,
    QueryRequest,
    S2Info,
    S3Info,
    expected_install_fields,
)

LINE_BYTES = 64
STORE_MASK_ALL = (1 << 64) - 1
UNCERTAIN_REFERENCE = "ut_project/docs/spec/verification/MissQueue.md"


def _channel(addr: int) -> int:
    return (addr >> 6) & 1


def _load_request(port, addr, request_id, *, vaddr=None, vaddr_alias=0, cancel=0, **extra):
    return QueryRequest(
        port=port,
        source=SOURCE_LOAD,
        cmd=extra.pop("cmd", 0),
        addr=addr,
        vaddr=addr if vaddr is None else vaddr,
        vaddr_alias=vaddr_alias,
        request_id=request_id,
        cancel=cancel,
        **extra,
    )


def _store_request(
    addr,
    request_id,
    *,
    full_overwrite,
    store_mask,
    store_data,
    vaddr_alias=0,
    **extra,
):
    return QueryRequest(
        port=0,
        source=SOURCE_STORE,
        cmd=0,
        addr=addr,
        vaddr=addr,
        vaddr_alias=vaddr_alias,
        request_id=request_id,
        full_overwrite=full_overwrite,
        store_mask=store_mask,
        store_data=store_data,
        **extra,
    )


def _amo_request(addr, request_id, *, cmd, amo_data=0, amo_mask=0, amo_cmp=0, word_idx=0, vaddr_alias=0):
    return QueryRequest(
        port=0,
        source=SOURCE_AMO,
        cmd=cmd,
        addr=addr,
        vaddr=addr,
        vaddr_alias=vaddr_alias,
        request_id=request_id,
        full_overwrite=0,
        word_idx=word_idx,
        amo_data=amo_data,
        amo_mask=amo_mask,
        amo_cmp=amo_cmp,
    )


def _grant_data(channel, source, sink, data, *, param=0, denied=0, corrupt=0):
    return GrantBeat(
        channel=channel,
        opcode=GRANT_DATA_OPCODE,
        param=param,
        size=6,
        source=source,
        sink=sink,
        denied=denied,
        data=data,
        corrupt=corrupt,
    )


def _cbo_ack(channel, *, denied=0, corrupt=0, sink=0x3FE):
    return GrantBeat(
        channel=channel,
        opcode=CBO_ACK_OPCODE,
        param=0,
        size=6,
        source=17,
        sink=sink,
        denied=denied,
        data=0,
        corrupt=corrupt,
    )


def _assert_acquire_common(event, request, expected_source, *, expected_opcode=None):
    assert event.channel == _channel(request.addr)
    assert event.size == 6
    assert event.address == request.addr
    assert event.source == expected_source
    assert event.user_alias == request.vaddr_alias
    assert event.user_vaddr == request.vaddr >> 6
    if expected_opcode is not None:
        assert event.opcode == expected_opcode


async def _release_entry(env, miss_id):
    await env.send_s3_info(S3Info(miss_id=miss_id, refill_resp=1))
    await env.send_main_pipe_resp(miss_id)
    await env.step(2)


async def _send_two_beats(env, channel, source, sink, beat0_data, beat1_data, *, param=0):
    await env.send_grant(
        channel, _grant_data(channel, source, sink, beat0_data, param=param), timeout_cycles=8
    )
    await env.send_grant(
        channel, _grant_data(channel, source, sink, beat1_data, param=param), timeout_cycles=8
    )


# ---------------------------------------------------------------------------
# S-WBQ-BLOCK-CONTRACT (MQ-WBQ-BLOCK open)
# ---------------------------------------------------------------------------
@pytest.mark.uncertain(
    reason="MQ-WBQ-BLOCK producer condition and transaction semantics are open; paired observation only",
    reference=UNCERTAIN_REFERENCE,
)
@pytest.mark.scenario("S-WBQ-BLOCK-CONTRACT")
async def test_deferred_wbq_block_miss_req_boundary(env):
    await env.reset()
    await env.set_acquire_ready(0, 1)
    request = _load_request(1, 0x90000, 11)

    await env.set_wbq_block(1, 1)
    blocked = await env.offer(request, timeout_cycles=2, require_accept=False)
    assert blocked is None
    assert env.observe("query_out_1")["ready"] == 0
    assert env.checker.acquires == []

    await env.set_wbq_block(1, 0)
    accept = await env.accept(request, timeout_cycles=8)
    assert (accept.resp_id, accept.resp_handled) == (0, 1)
    acquire = await env.response(0, timeout_cycles=8)
    _assert_acquire_common(acquire, request, 0, expected_opcode=6)

    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["accepted"] == 1
    assert summary["rejected"] == 1
    assert summary["pending"] == {}


# ---------------------------------------------------------------------------
# S-RELEASE-SUBSET-COMBOS (MQ-RELEASE open)
# ---------------------------------------------------------------------------
@pytest.mark.uncertain(
    reason="MQ-RELEASE release condition conflicts between provided documentation and RTL; paired observation only",
    reference=UNCERTAIN_REFERENCE,
)
@pytest.mark.scenario("S-RELEASE-SUBSET-COMBOS")
async def test_deferred_release_subset_combos(env):
    await env.reset()
    for channel in (0, 1):
        await env.set_acquire_ready(channel, 1)
        await env.set_finish_ready(channel, 1)

    requests = [
        _load_request(1, 0xA0000 + 0x40 * index, 20 + index, vaddr_alias=0)
        for index in range(4)
    ]
    for index, request in enumerate(requests):
        accept = await env.accept(request, timeout_cycles=8)
        assert (accept.resp_id, accept.resp_handled) == (index, 1)
        channel = _channel(request.addr)
        acquire = await env.response(channel, timeout_cycles=8)
        _assert_acquire_common(acquire, request, index, expected_opcode=6)
        await env.send_grant(
            channel,
            _grant_data(channel, index, 0x70 + index, 0x100 + index),
            timeout_cycles=8,
        )
        finish = await env.wait_finish(timeout_cycles=8)
        assert (finish.channel, finish.sink) == (channel, 0x70 + index)

    # Entry 0: Finish only (no MainPipe confirmations).
    await env.step(2)
    env.sample_release_reuse(control="finish_only")
    # Entry 1: Finish + s3 refill_resp only.
    await env.send_s3_info(S3Info(miss_id=1, refill_resp=1))
    await env.step(2)
    env.sample_release_reuse(control="s3_refill_resp_only")
    # Entry 2: Finish + MainPipe ack_miss_queue only.
    await env.send_main_pipe_resp(2, ack_miss_queue=1)
    await env.step(2)
    env.sample_release_reuse(control="ack_miss_queue_only")
    # Entry 3: Finish + s3 refill_resp + MainPipe ack (two-control subset).
    await env.send_s3_info(S3Info(miss_id=3, refill_resp=1))
    await env.send_main_pipe_resp(3, ack_miss_queue=1)
    await env.step(2)
    env.sample_release_reuse(control="subset_combo")

    assert len(env.checker.acquires) == 4
    assert len(env.checker.finishes) == 4
    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["accepted"] == 4
    assert summary["acquires"] == 4
    assert summary["finishes"] == 4
    assert summary["pending"] == {}


@pytest.mark.uncertain(
    reason="MQ-RELEASE open; AMO versus non-AMO release condition difference is unconfirmed",
    reference=UNCERTAIN_REFERENCE,
)
@pytest.mark.scenario("S-RELEASE-AMO-VS-NONAMO")
async def test_deferred_release_amo_vs_nonamo(env):
    await env.reset()
    for channel in (0, 1):
        await env.set_acquire_ready(channel, 1)
        await env.set_finish_ready(channel, 1)

    amo = _amo_request(0xB0000, 31, cmd=0b00101, amo_data=0x1234, amo_mask=0x000F, amo_cmp=0x5678, word_idx=1)
    load = _load_request(1, 0xB0040, 32)
    accept_amo = await env.accept(amo, timeout_cycles=8)
    assert accept_amo.resp_id is None and accept_amo.resp_handled is None
    accept_load = await env.accept(load, timeout_cycles=8)
    assert (accept_load.resp_id, accept_load.resp_handled) == (1, 1)

    acq_amo = await env.response(0, timeout_cycles=8)
    _assert_acquire_common(acq_amo, amo, 0)
    acq_load = await env.response(1, timeout_cycles=8)
    _assert_acquire_common(acq_load, load, 1, expected_opcode=6)

    await env.send_grant(0, _grant_data(0, 0, 0x81, 0xAA), timeout_cycles=8)
    finish_amo = await env.wait_finish(timeout_cycles=8)
    assert (finish_amo.channel, finish_amo.sink) == (0, 0x81)
    await env.send_grant(1, _grant_data(1, 1, 0x82, 0xBB), timeout_cycles=8)
    finish_load = await env.wait_finish(timeout_cycles=8)
    assert (finish_load.channel, finish_load.sink) == (1, 0x82)

    # Same confirmation pair applied to both request kinds.
    for miss_id in (0, 1):
        await env.send_s3_info(S3Info(miss_id=miss_id, refill_resp=1))
        await env.send_main_pipe_resp(miss_id, ack_miss_queue=1)
    await env.step(2)
    env.sample_release_reuse(control="amo_vs_non_amo")

    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["accepted"] == 2
    assert summary["acquires"] == 2
    assert summary["finishes"] == 2
    assert summary["pending"] == {}


# ---------------------------------------------------------------------------
# S-ALLOC-LOWEST-AFTER-FREE (deferred on MQ-RELEASE open)
# ---------------------------------------------------------------------------
@pytest.mark.uncertain(
    reason="S-ALLOC-LOWEST-AFTER-FREE deferred: release premise MQ-RELEASE is open; consensus release used as shared premise",
    reference=UNCERTAIN_REFERENCE,
)
@pytest.mark.scenario("S-ALLOC-LOWEST-AFTER-FREE")
async def test_deferred_alloc_lowest_after_free(env):
    await env.reset()
    for channel in (0, 1):
        await env.set_acquire_ready(channel, 1)
        await env.set_finish_ready(channel, 1)
    await env.set_main_pipe_ready(1)

    base = 0xC0000
    initial = [
        _load_request(1, base, 41),
        _load_request(2, base + 0x40, 42),
        _load_request(3, base + 0x80, 43),
    ]
    for index, request in enumerate(initial):
        accept = await env.accept(request, timeout_cycles=8)
        assert (accept.resp_id, accept.resp_handled) == (index, 1)
        channel = _channel(request.addr)
        acquire = await env.response(channel, timeout_cycles=8)
        _assert_acquire_common(acquire, request, index, expected_opcode=6)

    # Fully complete and consensus-release the middle entry id 1.
    middle = initial[1]
    channel = _channel(middle.addr)
    await _send_two_beats(env, channel, 1, 0x91, 0x1111, 0x2222)
    finish = await env.wait_finish(timeout_cycles=8)
    assert (finish.channel, finish.sink) == (channel, 0x91)
    install = await env.wait_install(timeout_cycles=8)
    assert install.snapshot["miss_id"] == 1
    await env.send_s2_info(miss_id=1)
    refill = await env.wait_refill_info(timeout_cycles=8)
    assert refill.s2_miss_id == 1
    await _release_entry(env, 1)
    env.checker.note_release(1)

    replacement = _load_request(1, base + 0xC0, 44)
    accept_new = await env.accept(replacement, timeout_cycles=8)
    assert (accept_new.resp_id, accept_new.resp_handled) == (1, 1)
    channel_new = _channel(replacement.addr)
    acquire_new = await env.response(channel_new, timeout_cycles=8)
    _assert_acquire_common(acquire_new, replacement, 1, expected_opcode=6)
    env.sample_release_reuse(reuse="middle_slot_reuse", state="released")

    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["accepted"] == 4
    assert summary["acquires"] == 4
    assert summary["installs"] == 1
    assert summary["finishes"] == 1
    assert summary["refills"] == 1
    assert summary["pending"] == {}


# ---------------------------------------------------------------------------
# S-PROBE-REPLACE-CONFLICT (MQ-PROBE-REPLACE open)
# ---------------------------------------------------------------------------
async def _drive_probe_replace(env, case, addr, vaddr):
    await env.set_probe(addr, vaddr)
    await env.set_replace(addr, vaddr)
    probe = env.observe("probe_out")
    replace = env.observe("replace_out")
    assert probe["block"] in (0, 1)
    assert replace["block"] in (0, 1)
    env.sample_probe_replace(
        case=case, probe_block=probe["block"], replace_block=replace["block"]
    )
    return probe["block"], replace["block"]


@pytest.mark.uncertain(
    reason="MQ-PROBE-REPLACE blocking condition conflicts between provided documentation and RTL; snapshots recorded without a single-sided oracle",
    reference=UNCERTAIN_REFERENCE,
)
@pytest.mark.scenario("S-PROBE-REPLACE-CONFLICT")
async def test_deferred_probe_replace_conflict(env):
    await env.reset()
    await env.set_acquire_ready(0, 1)
    await env.set_finish_ready(0, 1)
    await env.set_main_pipe_ready(1)

    addr = 0x40000
    owner = _load_request(1, addr, 51, vaddr=0, vaddr_alias=0)
    accept = await env.accept(owner, timeout_cycles=8)
    assert (accept.resp_id, accept.resp_handled) == (0, 1)

    # Request still in parallel_pipe_reg before the entry becomes active.
    await _drive_probe_replace(env, "in_pipe_reg", addr, 0)
    acquire = await env.response(0, timeout_cycles=8)
    _assert_acquire_common(acquire, owner, 0, expected_opcode=6)
    await env.step(1)

    # Entry valid before the first grant beat.
    await _drive_probe_replace(env, "before_first_beat", addr, 0)
    # Same block, different alias (vaddr 0x1000 computes alias 1).
    probe_alias, replace_alias = await _drive_probe_replace(
        env, "alias_mismatch", addr, 0x1000
    )
    assert probe_alias == 0 and replace_alias == 0
    # Different block address.
    probe_block, replace_block = await _drive_probe_replace(
        env, "block_mismatch", addr + 0x40, 0
    )
    assert probe_block == 0 and replace_block == 0

    # After the first grant beat the entry is no longer before-first-beat.
    await env.send_grant(
        0, _grant_data(0, 0, 0x61, 0x1111), timeout_cycles=8
    )
    finish = await env.wait_finish(timeout_cycles=8)
    assert (finish.channel, finish.sink) == (0, 0x61)
    await _drive_probe_replace(env, "after_first_beat", addr, 0)

    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["accepted"] == 1
    assert summary["acquires"] == 1
    assert summary["finishes"] == 1
    assert summary["pending"] == {}


# ---------------------------------------------------------------------------
# S-STORE-BLOCK-CONTRACT (MQ-STORE-BLOCK open)
# ---------------------------------------------------------------------------
@pytest.mark.uncertain(
    reason="MQ-STORE-BLOCK interface semantics are undefined; observed block responses recorded without an RTL-derived oracle",
    reference=UNCERTAIN_REFERENCE,
)
@pytest.mark.scenario("S-STORE-BLOCK-CONTRACT")
async def test_deferred_store_block_contract(env):
    await env.reset()
    await env.set_acquire_ready(0, 1)

    addr = 0x50000
    owner = _load_request(1, addr, 61, vaddr=0, vaddr_alias=2)
    accept = await env.accept(owner, timeout_cycles=8)
    assert (accept.resp_id, accept.resp_handled) == (0, 1)

    # Request still in parallel_pipe_reg.
    await env.set_store_block(1, addr)
    pipe_out = env.observe("store_block_out")
    assert pipe_out["block"] in (0, 1)
    env.sample_store_block(case="pipe_reg_match", block_out=pipe_out["block"])
    acquire = await env.response(0, timeout_cycles=8)
    _assert_acquire_common(acquire, owner, 0, expected_opcode=6)
    await env.step(1)

    # Matching block address (owner carries alias 2; request has no alias).
    await env.set_store_block(1, addr)
    match_out = env.observe("store_block_out")
    assert match_out["block"] in (0, 1)
    env.sample_store_block(case="block_match", block_out=match_out["block"])
    env.sample_store_block(case="block_match_diff_alias", block_out=match_out["block"])

    # Different block address.
    await env.set_store_block(1, addr + 0x40)
    mismatch_out = env.observe("store_block_out")
    assert mismatch_out["block"] == 0
    env.sample_store_block(case="block_mismatch", block_out=mismatch_out["block"])

    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["accepted"] == 1
    assert summary["acquires"] == 1
    assert summary["pending"] == {}


# ---------------------------------------------------------------------------
# S-RESET-INFLIGHT / S-CANCEL-REQUEST (MQ-RESET open)
# ---------------------------------------------------------------------------
def _snapshot_outputs(env):
    snapshot = {}
    for name in ("acquire_out_0", "acquire_out_1", "finish_out_0", "finish_out_1",
                 "main_pipe_req_out", "cmo_req_out", "cmo_resp_out", "status_out"):
        try:
            snapshot[name] = env.observe(name)
        except KeyError:
            continue
    return snapshot


@pytest.mark.uncertain(
    reason="MQ-RESET open: reset terminal state of in-flight entries has no confirmed independent contract",
    reference=UNCERTAIN_REFERENCE,
)
@pytest.mark.scenario("S-RESET-INFLIGHT")
async def test_deferred_reset_inflight_entry(env):
    await env.reset()
    await env.set_acquire_ready(0, 1)
    request = _load_request(1, 0x60000, 21)
    accept = await env.accept(request, timeout_cycles=8)
    assert (accept.resp_id, accept.resp_handled) == (0, 1)
    acquire = await env.response(0, timeout_cycles=8)
    _assert_acquire_common(acquire, request, 0, expected_opcode=6)

    await env.reset(hold_cycles=2, release_cycles=2)
    before = _snapshot_outputs(env)
    assert all(
        int(value) in (0, 1)
        for bundle in before.values()
        for value in bundle.values()
        if value in (0, 1)
    )
    env.sample_reset_cancel(case="reset_inflight_entry", state="observed_open")

    summary = await env.end(timeout_cycles=8, observe_cycles=1)
    assert summary["accepted"] == 1
    assert summary["acquires"] == 1
    assert summary["pending"] == {}


@pytest.mark.uncertain(
    reason="MQ-RESET open: reset during the parallel_pipe_reg window has no confirmed contract",
    reference=UNCERTAIN_REFERENCE,
)
@pytest.mark.scenario("S-RESET-INFLIGHT")
async def test_deferred_reset_pipe_reg(env):
    await env.reset()
    await env.set_acquire_ready(0, 1)
    request = _load_request(1, 0x60400, 22)
    accept = await env.accept(request, timeout_cycles=8)
    assert (accept.resp_id, accept.resp_handled) == (0, 1)

    # Reset before the entry becomes active (same-cycle pipe_reg stage).
    await env.reset(hold_cycles=2, release_cycles=2)
    snapshot = _snapshot_outputs(env)
    assert snapshot["main_pipe_req_out"]["valid"] in (0, 1)
    env.sample_reset_cancel(case="reset_pipe_reg", state="observed_open")

    summary = await env.end(timeout_cycles=8)
    assert summary["accepted"] == 1
    assert summary["pending"] == {}


@pytest.mark.uncertain(
    reason="MQ-RESET open: reset of an in-flight CMO transaction has no confirmed contract",
    reference=UNCERTAIN_REFERENCE,
)
@pytest.mark.scenario("S-RESET-INFLIGHT")
async def test_deferred_reset_cmo(env):
    await env.reset()
    await env.set_acquire_ready(0, 1)
    await env.set_cmo_resp_ready(1)
    await env.send_cmo_request(CmoRequest(opcode=CMO_OPCODE_CLEAN, address=0x61000), timeout_cycles=8)
    await env.wait_acquire(0, timeout_cycles=8)

    await env.reset(hold_cycles=2, release_cycles=2)
    snapshot = _snapshot_outputs(env)
    assert snapshot["cmo_req_out"]["ready"] in (0, 1)
    env.sample_reset_cancel(case="reset_cmo", state="observed_open")

    summary = await env.end(timeout_cycles=8, observe_cycles=1)
    assert summary["acquires"] == 1
    assert summary["pending"] == {}


@pytest.mark.uncertain(
    reason="MQ-RESET/MQ-IF-READY cancel semantics are open: idle cancel request is a paired observation only",
    reference=UNCERTAIN_REFERENCE,
)
@pytest.mark.scenario("S-CANCEL-REQUEST")
async def test_deferred_cancel_idle(env):
    await env.reset()
    await env.set_acquire_ready(0, 1)
    cancelled = _load_request(1, 0x70000, 23, cancel=1)
    rejected = await env.offer(cancelled, timeout_cycles=2, require_accept=False)
    assert rejected is None
    assert env.observe("query_out_1")["ready"] == 0
    env.sample_reset_cancel(case="cancel_idle", state="observed_open")

    control = _load_request(1, 0x70000, 23, cancel=0)
    accept = await env.accept(control, timeout_cycles=8)
    assert (accept.resp_id, accept.resp_handled) == (0, 1)
    acquire = await env.response(0, timeout_cycles=8)
    _assert_acquire_common(acquire, control, 0, expected_opcode=6)

    summary = await env.end(timeout_cycles=8, observe_cycles=1)
    assert summary["accepted"] == 1
    assert summary["rejected"] == 1
    assert summary["pending"] == {}


@pytest.mark.uncertain(
    reason="MQ-RESET/MQ-IF-READY cancel semantics are open: cancel with an existing owner is a paired observation only",
    reference=UNCERTAIN_REFERENCE,
)
@pytest.mark.scenario("S-CANCEL-REQUEST")
async def test_deferred_cancel_with_owner(env):
    await env.reset()
    await env.set_acquire_ready(0, 1)
    owner = _load_request(1, 0x70400, 24, vaddr_alias=0)
    accept_owner = await env.accept(owner, timeout_cycles=8)
    assert (accept_owner.resp_id, accept_owner.resp_handled) == (0, 1)
    acquire_owner = await env.response(0, timeout_cycles=8)
    _assert_acquire_common(acquire_owner, owner, 0, expected_opcode=6)

    cancelled = _load_request(2, 0x70400, 25, vaddr_alias=0, cancel=1)
    rejected = await env.offer(cancelled, timeout_cycles=2, require_accept=False)
    assert rejected is None
    assert len(env.checker.acquires) == 1
    env.sample_reset_cancel(case="cancel_with_owner", state="observed_open")

    summary = await env.end(timeout_cycles=8, observe_cycles=1)
    assert summary["accepted"] == 1
    assert summary["rejected"] == 1
    assert summary["pending"] == {}
