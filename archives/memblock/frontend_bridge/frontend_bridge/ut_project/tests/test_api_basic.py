"""Basic transaction-API functional tests on the real FrontendBridge DUT.

Each case is marked api plus the existing verification-spec scenario ID it
exercises.  Cases use only the environment transaction API (never raw pins),
assert real acceptance, read the first contract response for an accepted
transaction, rely on the independent checker ledger/expected-field comparison,
and settle all obligations through the bounded finish window.
"""

import pytest

from env import minimal_a_request, minimal_d_response
from transactions import expected_output_fields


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


A_PATHS = ("icache", "icachectrl", "instr_uncache")
D_PATHS = ("icache", "icachectrl", "instr_uncache")


@pytest.mark.api
@pytest.mark.scenario("S-A-SINGLE")
async def test_api_a_single_request_all_paths(env):
    await env.reset()
    for path in A_PATHS:
        tx = _a_request(path, 0)
        event = await env.send_a(path, tx)
        assert event is not None
        assert env.checker.accepted[path]["a"] == 1
        rec = await env.receive_a(path, timeout_cycles=12)
        _assert_record(rec, path, "out_a", tx)
    await env.finish(timeout_cycles=16, observe_cycles=2)
    assert env.checker.is_empty()
    for path in A_PATHS:
        _assert_scoreboard(env, path, "out_a", 1)
        assert env.outstanding()[path]["a"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-A-BURST")
async def test_api_a_burst_order_all_paths(env):
    await env.reset()
    env.set_traffic_mode(a="burst")
    for path in A_PATHS:
        txs = [_a_request(path, uid) for uid in range(8)]
        for tx in txs:
            await env.send_a(path, tx)
        for tx in txs:
            rec = await env.receive_a(path, timeout_cycles=20)
            _assert_record(rec, path, "out_a", tx)
        assert env.checker.delivered_count[path]["a"] == 8
        await env.finish(timeout_cycles=20, observe_cycles=2)
        _assert_scoreboard(env, path, "out_a", 8)


@pytest.mark.api
@pytest.mark.scenario("S-A-FIELDS")
async def test_api_a_field_mapping_all_paths(env):
    await env.reset()
    for path in A_PATHS:
        txs = [_a_request(path, uid) for uid in range(3)]
        for tx in txs:
            await env.send_a(path, tx)
        for tx in txs:
            rec = await env.receive_a(path, timeout_cycles=16)
            _assert_record(rec, path, "out_a", tx)
        await env.finish(timeout_cycles=16, observe_cycles=2)
        _assert_scoreboard(env, path, "out_a", 3)


@pytest.mark.api
@pytest.mark.scenario("S-A-BACKPRESSURE")
async def test_api_a_backpressure_and_recovery(env):
    await env.reset()
    for path in A_PATHS:
        txs = [_a_request(path, uid) for uid in range(2)]
        for tx in txs:
            await env.send_a(path, tx)
        assert env.outstanding()[path]["a"] == 2
        before = env.checker.hold_checks
        await env.backpressure(path, cycles=2, channel="out_a")
        assert env.checker.hold_checks > before
        for tx in txs:
            rec = await env.receive_a(path, timeout_cycles=16)
            _assert_record(rec, path, "out_a", tx)
        stability = env.scoreboard_status()[f"{path}.out_a"]["stability"]
        assert stability.failed == 0
        assert stability.checked >= 1
        await env.finish(timeout_cycles=16, observe_cycles=2)
        _assert_scoreboard(env, path, "out_a", 2)


@pytest.mark.api
@pytest.mark.scenario("S-D-SINGLE")
async def test_api_d_single_response_all_paths(env):
    await env.reset()
    for path in D_PATHS:
        tx = _d_response(path, 0)
        event = await env.send_d(path, tx)
        assert event is not None
        assert env.checker.accepted[path]["d"] == 1
        rec = await env.receive_d(path, timeout_cycles=12)
        _assert_record(rec, path, "in_d", tx)
    await env.finish(timeout_cycles=16, observe_cycles=2)
    assert env.checker.is_empty()
    for path in D_PATHS:
        _assert_scoreboard(env, path, "in_d", 1)
        assert env.outstanding()[path]["d"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-D-FIELDS")
async def test_api_d_field_mapping_all_paths(env):
    await env.reset()
    for path in D_PATHS:
        txs = [_d_response(path, uid) for uid in range(3)]
        for tx in txs:
            await env.send_d(path, tx)
        for tx in txs:
            rec = await env.receive_d(path, timeout_cycles=16)
            _assert_record(rec, path, "in_d", tx)
        await env.finish(timeout_cycles=16, observe_cycles=2)
        _assert_scoreboard(env, path, "in_d", 3)


@pytest.mark.api
@pytest.mark.scenario("S-D-NOREADY")
async def test_api_d_no_ready_paths_every_cycle(env):
    await env.reset()
    for path in ("icache", "instr_uncache"):
        assert path not in env.d_ready
        txs = [_d_response(path, uid) for uid in range(4)]
        for tx in txs:
            await env.send_d(path, tx)
        for tx in txs:
            rec = await env.receive_d(path, timeout_cycles=16)
            _assert_record(rec, path, "in_d", tx)
        assert env.checker.delivered_count[path]["d"] == 4
        await env.finish(timeout_cycles=16, observe_cycles=2)
        _assert_scoreboard(env, path, "in_d", 4)


@pytest.mark.api
@pytest.mark.scenario("S-D-BACKPRESSURE-ICACHECTRL")
async def test_api_d_icachectrl_backpressure_and_recovery(env):
    await env.reset()
    tx = _d_response("icachectrl", 0)
    await env.send_d("icachectrl", tx)
    assert env.outstanding()["icachectrl"]["d"] == 1
    await env.backpressure("icachectrl", cycles=3, channel="in_d")
    assert env.checker.hold_checks >= 1
    stability = env.scoreboard_status()["icachectrl.in_d"]["stability"]
    assert stability.failed == 0
    assert stability.checked >= 1
    rec = await env.receive_d("icachectrl", timeout_cycles=16)
    _assert_record(rec, "icachectrl", "in_d", tx)
    await env.finish(timeout_cycles=16, observe_cycles=2)
    _assert_scoreboard(env, "icachectrl", "in_d", 1)


@pytest.mark.api
@pytest.mark.scenario("S-FIXED-ICACHE-A")
async def test_api_fixed_fields_icache_a(env):
    await env.reset()
    txs = [_a_request("icache", uid) for uid in range(3)]
    for tx in txs:
        await env.send_a("icache", tx)
        rec = await env.receive_a("icache", timeout_cycles=16)
        _assert_record(rec, "icache", "out_a", tx)
        assert rec.opcode == 4
        assert rec.param == 0
        assert rec.size == 6
        assert rec.user_reqSource == 1
        assert rec.corrupt == 0
    await env.finish(timeout_cycles=16, observe_cycles=2)
    _assert_scoreboard(env, "icache", "out_a", 3)


@pytest.mark.api
@pytest.mark.scenario("S-FIXED-INSTRUNCACHE-A")
async def test_api_fixed_fields_instr_uncache_a(env):
    await env.reset()
    txs = [_a_request("instr_uncache", uid) for uid in range(3)]
    for tx in txs:
        await env.send_a("instr_uncache", tx)
        rec = await env.receive_a("instr_uncache", timeout_cycles=16)
        _assert_record(rec, "instr_uncache", "out_a", tx)
        assert rec.param == 0
        assert rec.corrupt == 0
    await env.finish(timeout_cycles=16, observe_cycles=2)
    _assert_scoreboard(env, "instr_uncache", "out_a", 3)


@pytest.mark.api
@pytest.mark.scenario("S-FIXED-ICACHECTRL-D")
async def test_api_fixed_fields_icachectrl_d(env):
    await env.reset()
    txs = [_d_response("icachectrl", uid) for uid in range(3)]
    for tx in txs:
        await env.send_d("icachectrl", tx)
        rec = await env.receive_d("icachectrl", timeout_cycles=16)
        _assert_record(rec, "icachectrl", "in_d", tx)
        assert rec.param == 0
        assert rec.sink == 0
        assert rec.denied == 0
        assert rec.corrupt == 0
    await env.finish(timeout_cycles=16, observe_cycles=2)
    _assert_scoreboard(env, "icachectrl", "in_d", 3)


@pytest.mark.api
@pytest.mark.scenario("S-CAPACITY-A")
async def test_api_capacity_a_submit_and_recovery(env):
    await env.reset()
    for path in A_PATHS:
        env.set_out_a_ready(path, 0)
        for uid in range(4):
            pending = env.submit_a(path, _a_request(path, uid))
            await pending.wait()
            assert pending.accepted
        assert env.outstanding()[path]["a"] == 4
        fifth = env.submit_a(path, _a_request(path, 4))
        await env.advance(2)
        assert not fifth.accepted
        assert not fifth.done
        assert env.outstanding()[path]["a"] == 4
        env.set_out_a_ready(path, 1)
        await fifth.wait()
        assert fifth.accepted
        for uid in range(5):
            rec = await env.receive_a(path, timeout_cycles=20)
            _assert_record(rec, path, "out_a", _a_request(path, uid))
        await env.finish(timeout_cycles=20, observe_cycles=2)
        _assert_scoreboard(env, path, "out_a", 5)


@pytest.mark.api
@pytest.mark.scenario("S-CAPACITY-D-ICACHECTRL")
async def test_api_capacity_d_icachectrl_submit_and_recovery(env):
    await env.reset()
    env.set_in_d_ready("icachectrl", 0)
    for uid in range(4):
        pending = env.submit_d("icachectrl", _d_response("icachectrl", uid))
        await pending.wait()
        assert pending.accepted
    assert env.outstanding()["icachectrl"]["d"] == 4
    fifth = env.submit_d("icachectrl", _d_response("icachectrl", 4))
    await env.advance(2)
    assert not fifth.accepted
    assert not fifth.done
    assert env.outstanding()["icachectrl"]["d"] == 4
    env.set_in_d_ready("icachectrl", 1)
    await fifth.wait()
    assert fifth.accepted
    for uid in range(5):
        rec = await env.receive_d("icachectrl", timeout_cycles=20)
        _assert_record(rec, "icachectrl", "in_d", _d_response("icachectrl", uid))
    await env.finish(timeout_cycles=20, observe_cycles=2)
    _assert_scoreboard(env, "icachectrl", "in_d", 5)


@pytest.mark.api
@pytest.mark.scenario("S-CAPACITY-SAME-CYCLE")
async def test_api_same_cycle_accept_and_deliver(env):
    await env.reset()
    env.set_out_a_ready("icache", 0)
    first = _a_request("icache", 0)
    await env.send_a("icache", first)
    await env.advance(1)
    assert env.outstanding()["icache"]["a"] == 1
    env.set_out_a_ready("icache", 1)
    second = _a_request("icache", 1)
    pending = env.submit_a("icache", second)
    await pending.wait()
    assert pending.accepted
    rec1 = await env.receive_a("icache", timeout_cycles=16)
    rec2 = await env.receive_a("icache", timeout_cycles=16)
    _assert_record(rec1, "icache", "out_a", first)
    _assert_record(rec2, "icache", "out_a", second)
    await env.finish(timeout_cycles=16, observe_cycles=2)
    _assert_scoreboard(env, "icache", "out_a", 2)


@pytest.mark.api
@pytest.mark.scenario("S-INDEPENDENCE-AD")
async def test_api_independence_ad_and_stall_isolation(env):
    await env.reset()
    env.set_out_a_ready("icache", 0)
    env.set_in_d_ready("icachectrl", 0)

    stalled_a = [_a_request("icache", 0), _a_request("icache", 1)]
    for tx in stalled_a:
        pending = env.submit_a("icache", tx)
        await pending.wait()
        assert pending.accepted

    other_a = {path: _a_request(path, 2) for path in ("icachectrl", "instr_uncache")}
    other_d = {path: _d_response(path, 3) for path in D_PATHS}
    pending_a = {path: env.submit_a(path, tx) for path, tx in other_a.items()}
    pending_d = {path: env.submit_d(path, tx) for path, tx in other_d.items()}
    for pending in (*pending_a.values(), *pending_d.values()):
        await pending.wait()
        assert pending.accepted

    await env.advance(4)
    outstanding = env.outstanding()
    assert outstanding["icache"]["a"] == 2
    assert outstanding["icachectrl"]["d"] == 1
    assert outstanding["icachectrl"]["a"] == 0
    assert outstanding["instr_uncache"]["a"] == 0
    assert outstanding["icache"]["d"] == 0
    assert outstanding["instr_uncache"]["d"] == 0

    env.set_out_a_ready("icache", 1)
    env.set_in_d_ready("icachectrl", 1)

    for tx in stalled_a:
        rec = await env.receive_a("icache", timeout_cycles=20)
        _assert_record(rec, "icache", "out_a", tx)
    for path, tx in other_a.items():
        rec = await env.receive_a(path, timeout_cycles=20)
        _assert_record(rec, path, "out_a", tx)
    for path, tx in other_d.items():
        rec = await env.receive_d(path, timeout_cycles=20)
        _assert_record(rec, path, "in_d", tx)

    await env.finish(timeout_cycles=20, observe_cycles=2)
    assert env.checker.is_empty()
    _assert_scoreboard(env, "icache", "out_a", 2)
    _assert_scoreboard(env, "icachectrl", "out_a", 1)
    _assert_scoreboard(env, "instr_uncache", "out_a", 1)
    _assert_scoreboard(env, "icache", "in_d", 1)
    _assert_scoreboard(env, "icachectrl", "in_d", 1)
    _assert_scoreboard(env, "instr_uncache", "in_d", 1)
