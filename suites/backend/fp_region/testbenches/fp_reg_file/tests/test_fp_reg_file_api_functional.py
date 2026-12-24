"""Real-DUT functional scenarios driven through the transaction API.

Each case is a *functional* real-DUT scenario: it uses only the environment's
``emit``/``accept``/``response``/``finish`` phases, records the input history it
offered, and compares the first contract response against fixed constants
and/or the independent 256x64 input-history oracle.  Expected values never come
from a DUT readback, and every case settles with a bounded ``finish()`` that
must report no outstanding transaction.

Traceability (S-* / requirement / checkpoint) is carried by the
``pytest.mark.scenario`` marker and the module docstrings; the identifiers live
in ``docs/spec/verification/FpRegFile.md`` and ``docs/spec/design/FpRegFile.md``.
"""

import pytest

from suites.backend.fp_region.testbenches.fp_reg_file.env.transactions import WriteRequest

pytestmark = pytest.mark.api

MASK = (1 << 64) - 1
ALT_A = 0xAAAAAAAAAAAAAAAA
ALT_B = 0x5555555555555555
LOW_BIT = 0x0000000000000001
HIGH_BIT = 0x8000000000000000
PAT_A = 0x0123456789ABCDEF
PAT_B = 0xFEDCBA9876543210
PAT_C = 0x0F0F0F0F0F0F0F0F
PAT_D = 0xF0F0F0F0F0F0F0F0


async def _finish_bounded(env, expected_cycles):
    """Close the scenario: no pending request, exact edge count, real compares."""

    stats = await env.finish()
    assert stats["outstanding_writes"] == 0
    assert stats["outstanding_reads"] == 0
    assert stats["cycles"] == expected_cycles
    assert stats["checked"] > 0
    return stats


@pytest.mark.scenario("S-WRITE-SINGLE")
async def test_api_write_each_port_then_read_back(fp_reg_file__env):
    """FR-WRITE-01 / C-WRITE-01: 7 ports, zero-clear, wen=0 no-op, non-target."""

    env = fp_reg_file__env
    patterns = [0, MASK, ALT_A, ALT_B, LOW_BIT, HIGH_BIT, PAT_A]
    addrs = [0, 255, 17, 128, 64, 200, 33]
    expected_cycles = 0
    written = {}
    for port in range(7):
        addr, data = addrs[port], patterns[port]
        observation = await env.write(port, addr, data)
        expected_cycles += 1
        assert observation.active_writes == (
            WriteRequest(port, addr, data, True),
        )
        for read_port in range(14):
            response = observation.response(read_port)
            assert (response.addr, response.data) == (addr, data)
        assert observation.debug[addr] == data
        written[addr] = data

    for addr, data in written.items():
        observation = await env.read(addr)
        expected_cycles += 1
        assert all(response.addr == addr for response in observation.responses)
        assert all(response.data == data for response in observation.responses)

    env.emit_write(port=0, addr=17, data=0, wen=False)
    observation = await env.accept(read_addrs=17)
    expected_cycles += 1
    assert all(response.data == ALT_A for response in observation.responses)

    await env.write(0, 17, MASK)
    expected_cycles += 1
    observation = await env.write(0, 17, 0)
    expected_cycles += 1
    assert all(response.data == 0 for response in observation.responses)
    assert observation.debug[17] == 0

    stats = await _finish_bounded(env, expected_cycles)
    assert stats["completed_writes"] == 9


@pytest.mark.scenario("S-WRITE-PERSIST")
async def test_api_write_persists_across_three_cycles(fp_reg_file__env):
    """FR-WRITE-02 / C-WRITE-02: value held for >=3 edges with no same-address write."""

    env = fp_reg_file__env
    addr_a, addr_b = 0, 255
    data_a, data_b = PAT_A, PAT_B
    await env.write(0, addr_a, data_a)
    await env.write(1, addr_b, data_b)

    for _ in range(3):
        (observation,) = await env.settle(1, read_addrs=addr_a)
        assert all(response.addr == addr_a for response in observation.responses)
        assert all(response.data == data_a for response in observation.responses)
        assert observation.debug[addr_a] == data_a
        assert observation.debug[addr_b] == data_b

    stats = await _finish_bounded(env, 5)
    assert stats["completed_writes"] == 2


@pytest.mark.scenario("S-READ-LATCH")
async def test_api_read_address_latched_on_every_edge(fp_reg_file__env):
    """FR-READ-01 / C-READ-01: all 14 ports latch without any read enable."""

    env = fp_reg_file__env
    addr_a, addr_b = 0, 255
    data_a, data_b = ALT_A, ALT_B
    await env.write(0, addr_a, data_a)
    await env.write(1, addr_b, data_b)

    first = await env.read(addr_a)
    assert all(response.addr == addr_a for response in first.responses)
    assert all(response.data == data_a for response in first.responses)
    second = await env.read(addr_b)
    assert all(response.addr == addr_b for response in second.responses)
    assert all(response.data == data_b for response in second.responses)

    await _finish_bounded(env, 4)


@pytest.mark.scenario("S-READ-DATA")
async def test_api_read_data_full_width(fp_reg_file__env):
    """FR-READ-02 / C-READ-02: complete 64-bit value per latched address."""

    env = fp_reg_file__env
    values = {0: 0, 255: MASK, 42: ALT_A, 100: ALT_B}
    for port, (addr, data) in enumerate(values.items()):
        await env.write(port, addr, data)

    vector = (0, 255, 42, 100) * 3 + (0, 255)
    assert len(vector) == 14
    observation = await env.accept(read_addrs=vector)
    for port, addr in enumerate(vector):
        response = observation.response(port)
        assert response.addr == addr
        assert response.data == values[addr]

    await _finish_bounded(env, 5)


@pytest.mark.scenario("S-RW-SAME")
async def test_api_same_cycle_read_old_then_new(fp_reg_file__env):
    """FR-RW-01 / C-RW-01: pre-edge old value, post-edge new value, same address."""

    env = fp_reg_file__env
    addr = 9
    old, new = PAT_A, PAT_B
    await env.write(0, addr, old)

    env.emit_write(port=3, addr=addr, data=new)
    observation = await env.accept(read_addrs=addr)
    for port in range(14):
        assert observation.pre_response(port).addr == addr
        assert observation.pre_response(port).data == old
        assert observation.response(port).data == new
    assert observation.debug[addr] == new

    await _finish_bounded(env, 2)


@pytest.mark.scenario("S-RW-PRELATCH")
async def test_api_prelatched_read_sees_same_cycle_write(fp_reg_file__env):
    """FR-RW-01 / C-RW-01: address latched last edge, write visible this edge."""

    env = fp_reg_file__env
    addr = 21
    old, new = ALT_A, ALT_B
    await env.write(0, addr, old)

    env.emit_write(port=0, addr=addr, data=new)
    observation = await env.accept()
    for port in range(14):
        assert observation.pre_response(port).addr == addr
        assert observation.pre_response(port).data == old
        assert observation.response(port).data == new
    assert observation.debug[addr] == new

    await _finish_bounded(env, 2)


@pytest.mark.scenario("S-MERGE-OR")
async def test_api_same_address_multi_write_or(fp_reg_file__env):
    """FR-MERGE-01 / C-MERGE-01: 2/3/7-port OR, zero identity and zero clear."""

    env = fp_reg_file__env
    addr = 0x33
    two = [(0, ALT_A), (1, ALT_B)]
    three = [(0, ALT_A), (3, PAT_C), (6, PAT_D)]
    seven = [
        (0, ALT_A),
        (1, ALT_B),
        (2, PAT_A),
        (3, PAT_B),
        (4, PAT_C),
        (5, PAT_D),
        (6, LOW_BIT),
    ]
    expected_cycles = 0
    for case in (two, three, seven):
        await env.write(0, addr, 0)
        expected_cycles += 1
        expected = 0
        for port, data in case:
            env.emit_write(port=port, addr=addr, data=data)
            expected |= data
        observation = await env.accept(read_addrs=addr)
        expected_cycles += 1
        assert all(response.data == expected for response in observation.responses)
        assert observation.debug[addr] == expected

    await env.write(0, addr, 0)
    expected_cycles += 1
    env.emit_write(port=0, addr=addr, data=0)
    env.emit_write(port=1, addr=addr, data=PAT_A)
    observation = await env.accept(read_addrs=addr)
    expected_cycles += 1
    assert all(response.data == PAT_A for response in observation.responses)

    await env.write(2, addr, MASK)
    expected_cycles += 1
    observation = await env.write(2, addr, 0)
    expected_cycles += 1
    assert all(response.data == 0 for response in observation.responses)

    await _finish_bounded(env, expected_cycles)


@pytest.mark.scenario("S-DEBUG-MIRROR")
async def test_api_debug_mirror_independent_of_read_address(fp_reg_file__env):
    """FR-DEBUG-01 / C-DEBUG-01: debug[K] mirrors mem[K] without the read path."""

    env = fp_reg_file__env
    writes = [(0, 0, PAT_A), (1, 255, PAT_B), (3, 137, ALT_A)]
    for port, addr, data in writes:
        observation = await env.write(port, addr, data)
        assert observation.debug[addr] == data

    observation = await env.read(0)
    assert all(response.addr == 0 for response in observation.responses)
    assert all(response.data == PAT_A for response in observation.responses)
    assert observation.debug[0] == PAT_A
    assert observation.debug[255] == PAT_B
    assert observation.debug[137] == ALT_A

    await _finish_bounded(env, 4)


@pytest.mark.scenario("S-PORT-PARALLEL")
async def test_api_parallel_reads_and_writes_are_independent(fp_reg_file__env):
    """FR-PORT-02 / C-PORT-02: 14 reads and 7 writes active on the same edge."""

    env = fp_reg_file__env
    addrs = list(range(14))
    initial = [PAT_A + i for i in addrs]
    for index, addr in enumerate(addrs):
        await env.write(index % 7, addr, initial[index])

    updated = [PAT_B + index for index in range(7)]
    for port in range(7):
        env.emit_write(port=port, addr=addrs[port], data=updated[port])
    for port in range(14):
        env.emit_read(port=port, addr=addrs[port])
    observation = await env.accept()

    for port in range(14):
        expected = updated[port] if port < 7 else initial[port]
        response = observation.response(port)
        assert response.addr == addrs[port]
        assert response.data == expected
    for port in range(7):
        assert observation.debug[addrs[port]] == updated[port]

    await _finish_bounded(env, 15)


@pytest.mark.scenario("S-MEM-OVERWRITE")
async def test_api_overwrite_replaces_without_residual_bits(fp_reg_file__env):
    """FR-MEM-01 / C-MEM-01: only a later same-address write changes a stored item."""

    env = fp_reg_file__env
    addr_a, addr_b = 0xAA, 0xBB
    data_0, data_1, data_b = PAT_A, PAT_B, PAT_C
    await env.write(0, addr_a, data_0)
    (held,) = await env.settle(1, read_addrs=addr_a)
    assert all(response.data == data_0 for response in held.responses)

    env.emit_write(port=2, addr=addr_a, data=data_1)
    env.emit_write(port=4, addr=addr_b, data=data_b)
    observation = await env.accept(read_addrs=(addr_a,) * 7 + (addr_b,) * 7)
    for port in range(7):
        assert observation.response(port).data == data_1
    for port in range(7, 14):
        assert observation.response(port).data == data_b
    assert observation.debug[addr_a] == data_1
    assert observation.debug[addr_b] == data_b

    await _finish_bounded(env, 3)


@pytest.mark.scenario("S-INPUT-STABLE")
async def test_api_rejects_out_of_range_input_domain(fp_reg_file__env):
    """FR-INPUT-01 / C-INPUT-01: legal domain is 0..255 writes and 0..13/0..6 ports.

    Out-of-range offers are rejected by the producer contract before any pin is
    driven; this is the negative control for the input domain, observed together
    with the rejection assertion (no clock edge advances).
    """

    env = fp_reg_file__env
    assert env.coverage is not None
    rejected = 0
    for fields in (
        {"port": 7, "addr": 0, "data": 0},
        {"port": 0, "addr": 256, "data": 0},
        {"port": 0, "addr": 0, "data": (1 << 64)},
    ):
        with pytest.raises((TypeError, ValueError)):
            env.emit_write(**fields)
        env.coverage.record_rejected_input()
        rejected += 1
    with pytest.raises((TypeError, ValueError)):
        env.emit_read(port=0, addr=256)
    env.coverage.record_rejected_input()
    rejected += 1

    stats = await env.finish()
    assert stats["cycles"] == 0
    assert stats["outstanding_writes"] == 0
    assert stats["outstanding_reads"] == 0
    assert stats["checked"] == 0
    assert rejected == 4


@pytest.mark.scenario("S-MERGE-ZERO")
async def test_api_merge_zero_and_pattern_classes(fp_reg_file__env):
    """FR-MERGE-01 / C-MERGE-01: single-port zero clear plus merge data classes.

    Covers the single-port all-zero clear, a zero port that cannot clear another
    port's ones, the alt_a/alt_5 equivalence classes and the full complementary
    pair; every observation is compared against the independent input-history
    oracle and the exact expected constant.
    """

    env = fp_reg_file__env
    addr = 0x5A
    await env.write(0, addr, MASK)

    clear = await env.write(0, addr, 0)
    assert all(response.data == 0 for response in clear.responses)
    assert clear.debug[addr] == 0

    env.emit_write(port=0, addr=addr, data=ALT_A)
    env.emit_write(port=1, addr=addr, data=0)
    alt_a = await env.accept(read_addrs=addr)
    assert all(response.data == ALT_A for response in alt_a.responses)
    assert alt_a.debug[addr] == ALT_A

    env.emit_write(port=0, addr=addr, data=ALT_B)
    env.emit_write(port=1, addr=addr, data=0)
    alt_5 = await env.accept(read_addrs=addr)
    assert all(response.data == ALT_B for response in alt_5.responses)
    assert alt_5.debug[addr] == ALT_B

    env.emit_write(port=0, addr=addr, data=ALT_A)
    env.emit_write(port=1, addr=addr, data=ALT_B)
    complementary = await env.accept(read_addrs=addr)
    assert all(response.data == MASK for response in complementary.responses)
    assert complementary.debug[addr] == MASK

    for port in (0, 1, 2):
        env.emit_write(port=port, addr=addr, data=MASK)
    three_ones = await env.accept(read_addrs=addr)
    assert all(response.data == MASK for response in three_ones.responses)
    assert three_ones.debug[addr] == MASK

    await _finish_bounded(env, 6)
