"""Implemented scenario tests for active FrontendBridge scenarios.

Stage 14.1 replaces the two remaining entry templates with real tests on the
native FrontendBridge DUT for the active scenarios that did not yet have an
implemented test in test_api_basic.py: S-D-BURST and S-INDEPENDENCE-STALL.

Both cases use only the environment transaction API, record legal stimulus
through the real valid/ready handshakes, derive independent expected exported
fields from the accepted input snapshot via transactions.expected_output_fields
(no DUT internal state), rely on the independent checker ledger/scoreboard, and
settle every accepted transaction through the bounded finish window.
"""

import pytest

from env import minimal_a_request, minimal_d_response
from transactions import expected_output_fields


A_PATHS = ("icache", "icachectrl", "instr_uncache")
D_PATHS = ("icache", "icachectrl", "instr_uncache")


def _a_request(path, uid):
    """Distinct port-domain legal A request (TL semantic legality inferred/open)."""
    base = minimal_a_request(path)
    if path == "icache":
        return base.with_changes(
            source=uid & 0xF,
            address=0x1000 + uid * 0x20,
            user_alias=uid & 0x3,
        )
    if path == "icachectrl":
        return base.with_changes(
            opcode=1 + (uid % 14),
            param=uid % 8,
            size=uid % 4,
            source=(uid * 3) & 0x1F,
            address=0x1000 + uid * 0x40,
            mask=(0x5A + uid) & 0xFF,
            data=0x1000000000000000 + uid,
            corrupt=uid & 1,
        )
    if path == "instr_uncache":
        return base.with_changes(
            address=0x2000 + uid * 0x8,
            user_memPageType_NC=uid & 1,
            user_memBackType_MM=(uid >> 1) & 1,
        )
    raise AssertionError(f"unknown A path {path!r}")


def _d_response(path, uid):
    """Distinct port-domain legal D response (TL semantic legality inferred/open)."""
    base = minimal_d_response(path)
    if path == "icache":
        return base.with_changes(
            opcode=1 + (uid % 14),
            param=uid % 4,
            size=uid % 8,
            source=(uid * 2) & 0xF,
            sink=(0x1FF + uid) & 0x3FF,
            denied=uid & 1,
            data=(1 << 200) + 0x11 * uid,
            corrupt=(uid + 1) & 1,
        )
    if path == "icachectrl":
        return base.with_changes(
            opcode=2 + (uid % 12),
            size=uid % 4,
            source=(uid * 5) & 0x1F,
            data=0x0102030405060708 + uid,
        )
    if path == "instr_uncache":
        return base.with_changes(
            opcode=3 + (uid % 10),
            param=uid % 4,
            size=uid % 4,
            source=uid & 1,
            sink=(uid >> 1) & 1,
            denied=(uid >> 2) & 1,
            data=0x1122334455667788 + uid,
            corrupt=uid & 1,
        )
    raise AssertionError(f"unknown D path {path!r}")


def _expected(path, output_channel, tx):
    return expected_output_fields(path, output_channel, tx.bits_values())


def _assert_record(rec, path, output_channel, tx):
    expected = _expected(path, output_channel, tx)
    assert rec.path == path
    assert rec.channel == output_channel
    assert dict(rec.expected) == expected
    assert dict(rec.fields) == expected


def _assert_scoreboard(env, path, channel, count):
    status = env.scoreboard_status()[f"{path}.{channel}"]["check"]
    assert status.failed == 0
    assert status.checked == count
    assert status.passed == count


@pytest.mark.api
@pytest.mark.scenario("S-D-BURST")
async def test_d_burst_order_all_paths(env):
    """S-D-BURST (FBR-INT-02): D multi-response in-order delivery.

    Legal stimulus: reset=0; on each of icache/icachectrl/instr_uncache accept
    eight distinguishable D responses at out_d following valid/ready (hold
    while out_d_ready=0).  The ICacheCtrl consumer deasserts in_d_ready while
    the path fills and then releases it; ICache/InstrUncache have no in_d_ready
    and are sampled every posedge clock.

    Independent expected/oracle: each per-path independent response FIFO ledger
    records out_d handshake snapshots and compares in_d delivery in order; every
    accepted response appears once with matching exported fields and no loss,
    duplication or cross-path leakage; bounded idle window has in_d_valid=0.
    """
    await env.reset()
    env.set_traffic_mode(d="burst")
    for path in D_PATHS:
        txs = [_d_response(path, uid) for uid in range(8)]
        exported = [
            tuple(sorted(_expected(path, "in_d", tx).items())) for tx in txs
        ]
        assert len(set(exported)) == 8, "burst identities must be distinguishable"

        if path == "icachectrl":
            env.set_in_d_ready(path, 0)
            for tx in txs[:4]:
                event = await env.send_d(path, tx)
                assert event is not None
            assert env.outstanding()[path]["d"] == 4
            before_holds = env.checker.hold_checks
            await env.advance(2)
            assert env.checker.hold_checks > before_holds
            env.set_in_d_ready(path, 1)
            for tx in txs[4:]:
                event = await env.send_d(path, tx)
                assert event is not None
        else:
            for tx in txs:
                event = await env.send_d(path, tx)
                assert event is not None

        assert env.checker.accepted[path]["d"] == 8
        for tx in txs:
            rec = await env.receive_d(path, timeout_cycles=20)
            _assert_record(rec, path, "in_d", tx)
        assert env.checker.delivered_count[path]["d"] == 8
        await env.finish(timeout_cycles=20, observe_cycles=2)
        _assert_scoreboard(env, path, "in_d", 8)
        stability = env.scoreboard_status()[f"{path}.in_d"]["stability"]
        assert stability.failed == 0
    assert env.checker.is_empty()
    for path in D_PATHS:
        assert env.outstanding()[path]["d"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-INDEPENDENCE-STALL")
async def test_independence_stall(env):
    """S-INDEPENDENCE-STALL (FBR-INT-05): one stalled path isolates.

    Legal stimulus: reset=0; block icache A with out_a_ready=0 until candidate
    full (4 accepted entries) and keep it blocked; concurrently drive legal
    transactions on the other two A paths and all three D paths to completion;
    then release the blocked path.

    Independent expected/oracle: per-path independent ledgers plus the per-cycle
    stability comparator; the blocked path keeps only accepted entries without
    overwrite, other paths' acceptance/order/fields/completion are unchanged,
    and after release the blocked path delivers all accepted entries in order.
    """
    await env.reset()
    stalled_path = "icache"
    env.set_out_a_ready(stalled_path, 0)

    stalled_txs = [_a_request(stalled_path, uid) for uid in range(4)]
    assert len({tx.address for tx in stalled_txs}) == 4
    for tx in stalled_txs:
        pending = env.submit_a(stalled_path, tx)
        await pending.wait()
        assert pending.accepted
    assert env.outstanding()[stalled_path]["a"] == 4

    other_a = {
        path: _a_request(path, 5)
        for path in A_PATHS
        if path != stalled_path
    }
    other_d = {path: _d_response(path, 7) for path in D_PATHS}
    pending_a = {path: env.submit_a(path, tx) for path, tx in other_a.items()}
    pending_d = {path: env.submit_d(path, tx) for path, tx in other_d.items()}
    for pending in (*pending_a.values(), *pending_d.values()):
        await pending.wait()
        assert pending.accepted

    # Unaffected paths must deliver to completion while the blocked path holds.
    for path, tx in other_a.items():
        rec = await env.receive_a(path, timeout_cycles=20)
        _assert_record(rec, path, "out_a", tx)
        assert env.outstanding()[path]["a"] == 0
        _assert_scoreboard(env, path, "out_a", 1)
    for path, tx in other_d.items():
        rec = await env.receive_d(path, timeout_cycles=20)
        _assert_record(rec, path, "in_d", tx)
        assert env.outstanding()[path]["d"] == 0
        _assert_scoreboard(env, path, "in_d", 1)

    # The blocked path still holds its four accepted entries without loss.
    assert env.outstanding()[stalled_path]["a"] == 4
    stability = env.scoreboard_status()[f"{stalled_path}.out_a"]["stability"]
    assert stability.failed == 0
    assert stability.checked >= 1

    env.set_out_a_ready(stalled_path, 1)
    for tx in stalled_txs:
        rec = await env.receive_a(stalled_path, timeout_cycles=20)
        _assert_record(rec, stalled_path, "out_a", tx)
    await env.finish(timeout_cycles=20, observe_cycles=2)
    assert env.checker.is_empty()
    _assert_scoreboard(env, stalled_path, "out_a", 4)
    for path in A_PATHS:
        if path != stalled_path:
            _assert_scoreboard(env, path, "out_a", 1)
    for path in D_PATHS:
        _assert_scoreboard(env, path, "in_d", 1)
    for path in A_PATHS:
        assert env.outstanding()[path]["a"] == 0
    for path in D_PATHS:
        assert env.outstanding()[path]["d"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-INDEPENDENCE-AD")
async def test_independence_three_paths_pure_a_and_pure_d(env):
    """S-INDEPENDENCE-AD (FBR-INT-05): three-path pure-A and pure-D concurrency.

    Legal stimulus: reset=0.  First hold all three A outputs with
    out_a_ready=0, accept one distinguishable A request on each path
    concurrently and hold them, so all three paths are active in the A
    direction with no D activity.  Then drain and settle.  Next hold the
    ICacheCtrl D consumer at in_d_ready=0 with one accepted response and send
    one distinguishable D response on ICache and InstrUncache concurrently, so
    all three paths are active in the D direction with no A activity; release
    and drain.

    Independent expected/oracle: per-path independent ledgers compare every
    delivered exported field with expected_output_fields from the accepted
    input snapshot; bounded finish settles all accepted entries and checks an
    idle window; scoreboards confirm one checked comparison per path/direction.
    """
    await env.reset()

    # Pure-A three-path concurrency (no D valid in the same snapshot).
    for path in A_PATHS:
        env.set_out_a_ready(path, 0)
    txs_a = {
        path: _a_request(path, 10 + index)
        for index, path in enumerate(A_PATHS)
    }
    pending_a = {path: env.submit_a(path, tx) for path, tx in txs_a.items()}
    for pending in pending_a.values():
        await pending.wait()
        assert pending.accepted
    await env.advance(2)
    for path in A_PATHS:
        assert env.outstanding()[path]["a"] == 1
    for path in A_PATHS:
        env.set_out_a_ready(path, 1)
    for path, tx in txs_a.items():
        rec = await env.receive_a(path, timeout_cycles=20)
        _assert_record(rec, path, "out_a", tx)
        _assert_scoreboard(env, path, "out_a", 1)
    await env.finish(timeout_cycles=20, observe_cycles=2)
    assert env.checker.is_empty()

    # Pure-D three-path concurrency (no A valid in the same snapshot).
    env.set_in_d_ready("icachectrl", 0)
    tx_ctrl = _d_response("icachectrl", 20)
    pending_ctrl = env.submit_d("icachectrl", tx_ctrl)
    await pending_ctrl.wait()
    assert pending_ctrl.accepted
    await env.advance(2)
    tx_icache = _d_response("icache", 21)
    tx_instr = _d_response("instr_uncache", 22)
    pending_icache = env.submit_d("icache", tx_icache)
    pending_instr = env.submit_d("instr_uncache", tx_instr)
    for pending in (pending_icache, pending_instr):
        await pending.wait()
        assert pending.accepted
    await env.advance(2)
    assert env.outstanding()["icachectrl"]["d"] == 1
    env.set_in_d_ready("icachectrl", 1)
    for path, tx in (
        ("icachectrl", tx_ctrl),
        ("icache", tx_icache),
        ("instr_uncache", tx_instr),
    ):
        rec = await env.receive_d(path, timeout_cycles=20)
        _assert_record(rec, path, "in_d", tx)
        _assert_scoreboard(env, path, "in_d", 1)
    await env.finish(timeout_cycles=20, observe_cycles=2)
    assert env.checker.is_empty()
    for path in A_PATHS:
        assert env.outstanding()[path]["a"] == 0
    for path in D_PATHS:
        assert env.outstanding()[path]["d"] == 0
