"""Constrained-random real-DUT scenarios for FpRegFile.

Each case drives the real exported pins through the transaction environment with
stimulus derived deterministically from the requested run seed
(``toffee_seed``).  The native constructor receives the same seed through
``--seed``; this DUT has no random reset or random initial value, so the seed
does not change DUT state.  It only makes the generated addresses, 64-bit data
words, port subsets and address histories reproducible.

Expected values are the fixed input constants or the independent 256x64
input-history oracle (``env.oracle``), never a DUT readback.  The shared env
checker compares every observed read/debug value; each case additionally asserts
its own expected relation and closes with a bounded ``finish()``.

Scenarios whose behaviour is exhaustively or structurally determined (port map,
port scope, 256-address sweep, input-domain precondition, zero-identity merge,
no-reset init) are not given a forced random case; see the ``random.strategies``
record in ``docs/reviews/FpRegFile-stage-evidence.md`` for the per-scenario
reason.
"""

import random

import pytest

from suites.backend.fp_region.testbenches.fp_reg_file.env.transactions import WriteRequest

pytestmark = [pytest.mark.api, pytest.mark.random]

MASK = (1 << 64) - 1


def _rng(seed):
    return random.Random(seed)


def _nonzero_random(rng, forbidden=None):
    value = rng.getrandbits(64)
    if forbidden is not None:
        while value == forbidden:
            value = rng.getrandbits(64)
    return value


async def _finish_bounded(env, expected_cycles):
    """Close the scenario: no pending request, exact edge count, real compares."""

    stats = await env.finish()
    assert stats["outstanding_writes"] == 0
    assert stats["outstanding_reads"] == 0
    assert stats["cycles"] == expected_cycles
    assert stats["checked"] > 0
    return stats


@pytest.mark.scenario("S-WRITE-SINGLE")
async def test_random_write_data_and_non_target(fp_reg_file__env, fp_reg_file__toffee_seed):
    """FR-WRITE-01: random 64-bit data on each write port, non-targets held."""

    env = fp_reg_file__env
    toffee_seed = fp_reg_file__toffee_seed
    rng = _rng(toffee_seed * 0x9E3779B1 + 1)
    model = {}
    cycles = 0
    for trial in range(7):
        port = trial % 7
        addr = rng.randrange(256)
        data = rng.getrandbits(64)
        observation = await env.write(port, addr, data)
        cycles += 1
        model[addr] = data
        assert observation.active_writes == (WriteRequest(port, addr, data, True),)
        for read_port in range(14):
            response = observation.response(read_port)
            assert (response.addr, response.data) == (addr, data)
        assert observation.debug[addr] == data

    target = rng.choice(sorted(model))
    (held,) = await env.settle(1, read_addrs=target)
    cycles += 1
    assert all(
        response.addr == target and response.data == model[target]
        for response in held.responses
    )
    for addr, data in model.items():
        assert held.debug[addr] == data

    await _finish_bounded(env, cycles)


@pytest.mark.scenario("S-READ-LATCH")
@pytest.mark.scenario("S-READ-DATA")
async def test_random_read_vectors(fp_reg_file__env, fp_reg_file__toffee_seed):
    """FR-READ-01/02: random per-port addresses latched each edge, full-width data."""

    env = fp_reg_file__env
    toffee_seed = fp_reg_file__toffee_seed
    rng = _rng(toffee_seed * 0x517CC1B7 + 2)
    addrs = rng.sample(range(256), 18)
    for boundary in (0, 255):
        if boundary not in addrs:
            addrs.append(boundary)

    model = {}
    cycles = 0
    for index, addr in enumerate(addrs):
        data = rng.getrandbits(64)
        await env.write(index % 7, addr, data)
        cycles += 1
        model[addr] = data

    known = sorted(model)
    for _ in range(6):
        vector = tuple(rng.choice(known) for _ in range(14))
        observation = await env.accept(read_addrs=vector)
        cycles += 1
        for port, addr in enumerate(vector):
            response = observation.response(port)
            assert response.addr == addr
            assert response.data == model[addr]

    await _finish_bounded(env, cycles)


@pytest.mark.scenario("S-WRITE-PERSIST")
@pytest.mark.scenario("S-MEM-OVERWRITE")
@pytest.mark.scenario("S-READ-FOLLOW")
@pytest.mark.scenario("S-RW-PRELATCH")
async def test_random_persist_overwrite_and_follow(fp_reg_file__env, fp_reg_file__toffee_seed):
    """FR-WRITE-02/FR-MEM-01/FR-READ-03/FR-RW-01: random history, held then overwritten."""

    env = fp_reg_file__env
    toffee_seed = fp_reg_file__toffee_seed
    rng = _rng(toffee_seed * 0x2545F491 + 3)
    addrs = rng.sample(range(256), 6)
    model = {}
    cycles = 0
    for index, addr in enumerate(addrs):
        data = rng.getrandbits(64)
        await env.write(index % 7, addr, data)
        cycles += 1
        model[addr] = data

    known = sorted(model)
    for _ in range(3):
        vector = tuple(rng.choice(known) for _ in range(14))
        observation = await env.accept(read_addrs=vector)
        cycles += 1
        for port, addr in enumerate(vector):
            response = observation.response(port)
            assert response.addr == addr and response.data == model[addr]
        for addr, data in model.items():
            assert observation.debug[addr] == data

    target = rng.choice(known)
    old = model[target]
    new = _nonzero_random(rng, old)
    (latched,) = await env.settle(1, read_addrs=target)
    cycles += 1
    assert all(response.data == old for response in latched.responses)

    env.emit_write(port=rng.randrange(7), addr=target, data=new)
    observation = await env.accept()
    cycles += 1
    for port in range(14):
        assert observation.pre_response(port).addr == target
        assert observation.pre_response(port).data == old
        assert observation.response(port).addr == target
        assert observation.response(port).data == new
    assert observation.debug[target] == new
    model[target] = new

    (after,) = await env.settle(1, read_addrs=target)
    cycles += 1
    assert all(response.data == new for response in after.responses)
    assert after.debug[target] == new

    await _finish_bounded(env, cycles)


@pytest.mark.scenario("S-MERGE-OR")
async def test_random_merge_or(fp_reg_file__env, fp_reg_file__toffee_seed):
    """FR-MERGE-01: random port subsets (2/3/7) and data merge by bitwise OR."""

    env = fp_reg_file__env
    toffee_seed = fp_reg_file__toffee_seed
    rng = _rng(toffee_seed * 0x27D4EB2F + 4)
    cycles = 0
    for _ in range(5):
        addr = rng.randrange(256)
        width = rng.choice((2, 3, 7))
        ports = rng.sample(range(7), width)
        expected = 0
        for port in ports:
            data = rng.getrandbits(64)
            env.emit_write(port=port, addr=addr, data=data)
            expected |= data
        observation = await env.accept(read_addrs=addr)
        cycles += 1
        assert all(
            response.addr == addr and response.data == expected
            for response in observation.responses
        )
        assert observation.debug[addr] == expected

    await _finish_bounded(env, cycles)


@pytest.mark.scenario("S-RW-SAME")
@pytest.mark.scenario("S-RW-OFFADDR")
async def test_random_same_cycle_and_off_address_rw(fp_reg_file__env, fp_reg_file__toffee_seed):
    """FR-RW-01: random old/new, same-address pre-old/post-new and off-address pairs."""

    env = fp_reg_file__env
    toffee_seed = fp_reg_file__toffee_seed
    rng = _rng(toffee_seed * 0x165667B1 + 5)
    addr_a = rng.randrange(256)
    old = rng.getrandbits(64)
    new = _nonzero_random(rng, old)
    await env.write(rng.randrange(7), addr_a, old)
    cycles = 1

    observation = await env.cycle(
        [WriteRequest(rng.randrange(7), addr_a, new)], [addr_a] * 14
    )
    cycles += 1
    for port in range(14):
        assert observation.pre_response(port).addr == addr_a
        assert observation.pre_response(port).data == old
        assert observation.response(port).addr == addr_a
        assert observation.response(port).data == new
    assert observation.debug[addr_a] == new

    addr_b = rng.choice([addr for addr in range(256) if addr != addr_a])
    old_b = rng.getrandbits(64)
    await env.write(rng.randrange(7), addr_b, old_b)
    cycles += 1

    new_a = _nonzero_random(rng, new)
    observation = await env.cycle(
        [WriteRequest(rng.randrange(7), addr_a, new_a)], [addr_b] * 14
    )
    cycles += 1
    assert all(
        response.addr == addr_b and response.data == old_b
        for response in observation.responses
    )
    assert observation.debug[addr_a] == new_a

    new_b = _nonzero_random(rng, old_b)
    observation = await env.cycle(
        [WriteRequest(rng.randrange(7), addr_b, new_b)], [addr_a] * 14
    )
    cycles += 1
    assert all(
        response.addr == addr_a and response.data == new_a
        for response in observation.responses
    )
    assert observation.debug[addr_a] == new_a
    assert observation.debug[addr_b] == new_b

    await _finish_bounded(env, cycles)


@pytest.mark.scenario("S-DEBUG-MIRROR")
async def test_random_debug_mirror(fp_reg_file__env, fp_reg_file__toffee_seed):
    """FR-DEBUG-01: random indices/values mirrored without the read path."""

    env = fp_reg_file__env
    toffee_seed = fp_reg_file__toffee_seed
    rng = _rng(toffee_seed * 0x68E31DA4 + 6)
    model = {}
    cycles = 0
    for index in range(6):
        addr = rng.randrange(256)
        data = rng.getrandbits(64)
        observation = await env.write(index % 7, addr, data)
        cycles += 1
        model[addr] = data
        assert observation.debug[addr] == data

    read_addr = rng.randrange(256)
    observation = await env.read(read_addr)
    cycles += 1
    for addr, data in model.items():
        assert observation.debug[addr] == data

    target = rng.choice(sorted(model))
    new = _nonzero_random(rng, model[target])
    observation = await env.write(rng.randrange(7), target, new)
    cycles += 1
    model[target] = new
    for addr, data in model.items():
        assert observation.debug[addr] == data

    await _finish_bounded(env, cycles)


@pytest.mark.scenario("S-PORT-PARALLEL")
async def test_random_parallel_ports(fp_reg_file__env, fp_reg_file__toffee_seed):
    """FR-PORT-02: random 14-read/7-write simultaneous edge, no cross-port coupling."""

    env = fp_reg_file__env
    toffee_seed = fp_reg_file__toffee_seed
    rng = _rng(toffee_seed * 0x1B873593 + 7)
    init_addrs = rng.sample(range(256), 14)
    model = {}
    cycles = 0
    for index, addr in enumerate(init_addrs):
        data = rng.getrandbits(64)
        await env.write(index % 7, addr, data)
        cycles += 1
        model[addr] = data

    write_addrs = rng.sample(range(256), 7)
    write_data = {addr: rng.getrandbits(64) for addr in write_addrs}
    expected = dict(model)
    for port, addr in enumerate(write_addrs):
        expected[addr] = write_data[addr]
        env.emit_write(port=port, addr=addr, data=write_data[addr])

    known = sorted(expected)
    vector = tuple(rng.sample(known, 14))
    observation = await env.accept(read_addrs=vector)
    cycles += 1
    for port, addr in enumerate(vector):
        response = observation.response(port)
        assert response.addr == addr
        assert response.data == expected[addr]
    for addr, data in expected.items():
        assert observation.debug[addr] == data

    confirm = tuple(rng.sample(known, 14))
    observation = await env.accept(read_addrs=confirm)
    cycles += 1
    for port, addr in enumerate(confirm):
        assert observation.response(port).data == expected[addr]

    await _finish_bounded(env, cycles)
