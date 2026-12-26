"""Constrained-random scenario tests on the real FrontendBridge DUT.

Seeded constrained-random traffic expands wide field and timing combination
spaces that directed cases sample at fixed values, while reusing the same
independent per-path ledgers, expected_output_fields oracle, scoreboard
comparisons and bounded finish checks.  Every test derives its stimulus from
the requested RunToffee seed through the declared ``seed`` fixture and never
reads DUT internal state.
"""

import random

import pytest

from env import minimal_a_request, minimal_d_response
from transactions import FIXED_OUTPUTS, expected_output_fields

A_PATHS = ("icache", "icachectrl", "instr_uncache")
D_PATHS = ("icache", "icachectrl", "instr_uncache")

A_FIELD_WIDTHS = {
    "icache": {"source": 4, "address": 48, "user_alias": 2},
    "icachectrl": {
        "opcode": 4,
        "param": 3,
        "size": 2,
        "source": 5,
        "address": 30,
        "mask": 8,
        "data": 64,
        "corrupt": 1,
    },
    "instr_uncache": {
        "address": 48,
        "user_memPageType_NC": 1,
        "user_memBackType_MM": 1,
    },
}

D_FIELD_WIDTHS = {
    "icache": {
        "opcode": 4,
        "param": 2,
        "size": 3,
        "source": 4,
        "sink": 10,
        "denied": 1,
        "data": 256,
        "corrupt": 1,
    },
    "icachectrl": {"opcode": 4, "size": 2, "source": 5, "data": 64},
    "instr_uncache": {
        "opcode": 4,
        "param": 2,
        "size": 2,
        "source": 1,
        "sink": 1,
        "denied": 1,
        "data": 64,
        "corrupt": 1,
    },
}


def _random_a_request(rng, path):
    base = minimal_a_request(path)
    values = {
        name: rng.getrandbits(width)
        for name, width in A_FIELD_WIDTHS[path].items()
    }
    return base.with_changes(**values)


def _random_d_response(rng, path):
    base = minimal_d_response(path)
    values = {
        name: rng.getrandbits(width)
        for name, width in D_FIELD_WIDTHS[path].items()
    }
    return base.with_changes(**values)


def _expected(path, output_channel, tx):
    return expected_output_fields(path, output_channel, tx.bits_values())


def _assert_record(rec, path, output_channel, tx):
    expected = _expected(path, output_channel, tx)
    assert rec.path == path
    assert rec.channel == output_channel
    assert dict(rec.expected) == expected
    assert dict(rec.fields) == expected
    for field, value in FIXED_OUTPUTS.get((path, output_channel), {}).items():
        assert rec.fields[field] == value


def _assert_scoreboard(env, path, channel, count):
    status = env.scoreboard_status()[f"{path}.{channel}"]["check"]
    assert status.failed == 0
    assert status.checked == count
    assert status.passed == count


def _assert_distinct_outputs(path, channel, txs):
    keys = {
        tuple(sorted(_expected(path, channel, tx).items()))
        for tx in txs
    }
    assert len(keys) == len(txs), "random transactions must keep distinct identities"


@pytest.mark.random
@pytest.mark.scenario("S-A-SINGLE")
@pytest.mark.scenario("S-A-BURST")
@pytest.mark.scenario("S-A-FIELDS")
@pytest.mark.scenario("S-A-BACKPRESSURE")
@pytest.mark.scenario("S-FIXED-ICACHE-A")
@pytest.mark.scenario("S-FIXED-INSTRUNCACHE-A")
@pytest.mark.scenario("S-CAPACITY-A")
@pytest.mark.scenario("S-CAPACITY-SAME-CYCLE")
async def test_random_a_fields_burst_backpressure(env, seed):
    """Seeded random A field/burst/backpressure/capacity combinations."""
    rng = random.Random(seed)
    await env.reset()
    env.set_traffic_mode(a="burst")
    full_path = A_PATHS[rng.randrange(len(A_PATHS))]
    for path in A_PATHS:
        count = rng.randint(4, 8)
        txs = [_random_a_request(rng, path) for _ in range(count)]
        _assert_distinct_outputs(path, "out_a", txs)
        if path == full_path:
            fill = 4
        else:
            fill = rng.randint(1, 4)

        env.set_out_a_ready(path, 0)
        accepted = []
        for tx in txs[:fill]:
            pending = env.submit_a(path, tx)
            await pending.wait()
            assert pending.accepted
            accepted.append(tx)
        assert env.outstanding()[path]["a"] == fill
        await env.advance(rng.randint(1, 3))
        assert env.outstanding()[path]["a"] == fill

        rejected = None
        if fill == 4 and count > fill:
            rejected = env.submit_a(path, txs[fill])
            await env.advance(2)
            assert not rejected.accepted
            assert not rejected.done
            assert env.outstanding()[path]["a"] == 4

        env.set_out_a_ready(path, 1)
        if rejected is not None:
            await rejected.wait()
            assert rejected.accepted
            accepted.append(txs[fill])
            next_index = fill + 1
        else:
            next_index = fill

        # Offer the next request right after release so acceptance and a
        # delivery can share a clock edge while the ledger is non-empty.
        if next_index < count:
            pending = env.submit_a(path, txs[next_index])
            await pending.wait()
            assert pending.accepted
            accepted.append(txs[next_index])
            next_index += 1

        for tx in accepted:
            if rng.random() < 0.4:
                env.set_out_a_ready(path, 0)
                await env.advance(rng.randint(1, 2))
                env.set_out_a_ready(path, 1)
            rec = await env.receive_a(path, timeout_cycles=24)
            _assert_record(rec, path, "out_a", tx)

        for tx in txs[next_index:]:
            pending = env.submit_a(path, tx)
            await pending.wait()
            assert pending.accepted
            if rng.random() < 0.4:
                env.set_out_a_ready(path, 0)
                await env.advance(rng.randint(1, 2))
                env.set_out_a_ready(path, 1)
            rec = await env.receive_a(path, timeout_cycles=24)
            _assert_record(rec, path, "out_a", tx)

        await env.finish(timeout_cycles=24, observe_cycles=2)
        assert env.outstanding()[path]["a"] == 0
        _assert_scoreboard(env, path, "out_a", count)
        stability = env.scoreboard_status()[f"{path}.out_a"]["stability"]
        assert stability.failed == 0


@pytest.mark.random
@pytest.mark.scenario("S-D-SINGLE")
@pytest.mark.scenario("S-D-BURST")
@pytest.mark.scenario("S-D-FIELDS")
@pytest.mark.scenario("S-D-BACKPRESSURE-ICACHECTRL")
@pytest.mark.scenario("S-D-NOREADY")
@pytest.mark.scenario("S-FIXED-ICACHECTRL-D")
@pytest.mark.scenario("S-CAPACITY-D-ICACHECTRL")
@pytest.mark.scenario("S-CAPACITY-SAME-CYCLE")
async def test_random_d_fields_burst_backpressure(env, seed):
    """Seeded random D field/burst/backpressure/capacity combinations."""
    rng = random.Random(seed)
    await env.reset()
    env.set_traffic_mode(d="burst")

    for path in ("icache", "instr_uncache"):
        count = rng.randint(4, 8)
        txs = [_random_d_response(rng, path) for _ in range(count)]
        _assert_distinct_outputs(path, "in_d", txs)
        for tx in txs:
            event = await env.send_d(path, tx)
            assert event is not None
        for tx in txs:
            rec = await env.receive_d(path, timeout_cycles=24)
            _assert_record(rec, path, "in_d", tx)
        await env.finish(timeout_cycles=24, observe_cycles=2)
        assert env.outstanding()[path]["d"] == 0
        _assert_scoreboard(env, path, "in_d", count)

    path = "icachectrl"
    count = rng.randint(4, 8)
    txs = [_random_d_response(rng, path) for _ in range(count)]
    _assert_distinct_outputs(path, "in_d", txs)
    fill = 4
    env.set_in_d_ready(path, 0)
    accepted = []
    for tx in txs[:fill]:
        pending = env.submit_d(path, tx)
        await pending.wait()
        assert pending.accepted
        accepted.append(tx)
    assert env.outstanding()[path]["d"] == 4
    await env.advance(rng.randint(1, 3))
    assert env.outstanding()[path]["d"] == 4

    rejected = None
    if count > fill:
        rejected = env.submit_d(path, txs[fill])
        await env.advance(2)
        assert not rejected.accepted
        assert not rejected.done
        assert env.outstanding()[path]["d"] == 4

    env.set_in_d_ready(path, 1)
    if rejected is not None:
        await rejected.wait()
        assert rejected.accepted
        accepted.append(txs[fill])
        next_index = fill + 1
    else:
        next_index = fill

    if next_index < count:
        pending = env.submit_d(path, txs[next_index])
        await pending.wait()
        assert pending.accepted
        accepted.append(txs[next_index])
        next_index += 1

    for tx in accepted:
        if rng.random() < 0.4:
            env.set_in_d_ready(path, 0)
            await env.advance(rng.randint(1, 2))
            env.set_in_d_ready(path, 1)
        rec = await env.receive_d(path, timeout_cycles=24)
        _assert_record(rec, path, "in_d", tx)

    for tx in txs[next_index:]:
        pending = env.submit_d(path, tx)
        await pending.wait()
        assert pending.accepted
        if rng.random() < 0.4:
            env.set_in_d_ready(path, 0)
            await env.advance(rng.randint(1, 2))
            env.set_in_d_ready(path, 1)
        rec = await env.receive_d(path, timeout_cycles=24)
        _assert_record(rec, path, "in_d", tx)

    await env.finish(timeout_cycles=24, observe_cycles=2)
    assert env.outstanding()[path]["d"] == 0
    _assert_scoreboard(env, path, "in_d", count)
    stability = env.scoreboard_status()[f"{path}.in_d"]["stability"]
    assert stability.failed == 0


@pytest.mark.random
@pytest.mark.scenario("S-INDEPENDENCE-AD")
@pytest.mark.scenario("S-INDEPENDENCE-STALL")
@pytest.mark.scenario("S-CAPACITY-A")
@pytest.mark.scenario("S-CAPACITY-D-ICACHECTRL")
@pytest.mark.scenario("S-CAPACITY-SAME-CYCLE")
@pytest.mark.scenario("S-D-NOREADY")
async def test_random_mixed_concurrency_stall_isolation(env, seed):
    """Seeded random mixed A/D concurrency with one full stalled path."""
    rng = random.Random(seed)
    await env.reset()
    env.set_traffic_mode(a="burst", d="burst")

    stalled = A_PATHS[rng.randrange(len(A_PATHS))]
    stalled_txs = [_random_a_request(rng, stalled) for _ in range(4)]
    _assert_distinct_outputs(stalled, "out_a", stalled_txs)
    env.set_out_a_ready(stalled, 0)
    for tx in stalled_txs:
        pending = env.submit_a(stalled, tx)
        await pending.wait()
        assert pending.accepted
    assert env.outstanding()[stalled]["a"] == 4

    env.set_in_d_ready("icachectrl", 0)
    active = []
    other_a = {}
    for path in A_PATHS:
        if path == stalled:
            continue
        tx = _random_a_request(rng, path)
        other_a[path] = tx
        active.append((path, tx, env.submit_a(path, tx)))
    d_txs = {}
    for path in D_PATHS:
        tx = _random_d_response(rng, path)
        d_txs[path] = tx
        active.append((path, tx, env.submit_d(path, tx)))
    for path, tx, pending in active:
        await pending.wait()
        assert pending.accepted

    await env.advance(rng.randint(1, 3))
    assert env.outstanding()[stalled]["a"] == 4
    env.set_in_d_ready("icachectrl", 1)

    for path, tx in other_a.items():
        rec = await env.receive_a(path, timeout_cycles=24)
        _assert_record(rec, path, "out_a", tx)
        _assert_scoreboard(env, path, "out_a", 1)
    for path, tx in d_txs.items():
        rec = await env.receive_d(path, timeout_cycles=24)
        _assert_record(rec, path, "in_d", tx)
        _assert_scoreboard(env, path, "in_d", 1)

    stability = env.scoreboard_status()[f"{stalled}.out_a"]["stability"]
    assert stability.failed == 0
    assert stability.checked >= 1

    fifth = _random_a_request(rng, stalled)
    fifth_pending = env.submit_a(stalled, fifth)
    env.set_out_a_ready(stalled, 1)
    await fifth_pending.wait()
    assert fifth_pending.accepted
    for tx in stalled_txs + [fifth]:
        rec = await env.receive_a(stalled, timeout_cycles=24)
        _assert_record(rec, stalled, "out_a", tx)

    await env.finish(timeout_cycles=24, observe_cycles=2)
    assert env.checker.is_empty()
    _assert_scoreboard(env, stalled, "out_a", 5)
    for path in A_PATHS:
        assert env.outstanding()[path]["a"] == 0
    for path in D_PATHS:
        assert env.outstanding()[path]["d"] == 0
