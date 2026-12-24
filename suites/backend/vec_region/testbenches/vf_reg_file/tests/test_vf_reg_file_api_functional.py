"""Basic transaction-API functional scenarios on the real native VfRegFile.

Every scenario emits a legal ``CycleRequest`` through the environment (never raw
pins), verifies the accepted write set, compares the first sampled response
against a memory model maintained only from the emitted stimulus history, and
settles every issued cycle before ``env.finish`` enforces cycle conservation.
"""

import random as _random

import pytest

from suites.backend.vec_region.testbenches.vf_reg_file.env import (
    CycleRequest,
    READ_PORT_COUNT,
    ReadTransaction,
    WRITE_PORT_COUNT,
    WritePort,
    WriteTransaction,
)
from suites.backend.vec_region.testbenches.vf_reg_file.env.coverage_support import classify_address, classify_write_activity

ZERO = 0
ONES = (1 << 128) - 1
ALT_A5 = int("A5" * 16, 16)
ALT_5A = int("5A" * 16, 16)
DATA_0 = 0x0123456789ABCDEF0123456789ABCDEF
DATA_1 = 0xFEDCBA9876543210FEDCBA9876543210
DATA_2 = 0x0F0F0F0F0F0F0F0F0F0F0F0F0F0F0F0F
DATA_3 = 0xF0F0F0F0F0F0F0F0F0F0F0F0F0F0F0F0
DATA_SEQUENCE = (DATA_0, DATA_1, ALT_A5, ALT_5A, DATA_2, DATA_3, ONES)


class ReferenceMemory:
    """Independent 128-entry store updated only by emitted write history."""

    def __init__(self) -> None:
        self._mem: dict[int, int] = {}
        self._written: set[int] = set()

    def commit(self, enabled_ports) -> dict[int, int]:
        merged: dict[int, int] = {}
        for addr, data in enabled_ports:
            merged[addr] = merged.get(addr, ZERO) | data
        for addr, value in merged.items():
            self._mem[addr] = value
            self._written.add(addr)
        return merged

    def expected(self, addr: int) -> int:
        if addr not in self._written:
            raise AssertionError(
                f"numeric comparison before initialization of address {addr:#04x}"
            )
        return self._mem[addr]

    def initialized(self) -> list[int]:
        return sorted(self._written)


def unique_value(index: int) -> int:
    return ALT_A5 ^ index


def read_addrs_with(*pairs) -> list[int]:
    addrs = [0] * READ_PORT_COUNT
    for port, addr in pairs:
        addrs[port] = addr
    return addrs


async def emit_cycle(env, model, writes, read_addrs=None):
    """Emit one legal cycle, check acceptance, commit history, settle."""

    ports = [WritePort(0, 0, 0) for _ in range(WRITE_PORT_COUNT)]
    enabled = []
    for port, addr, data in writes:
        ports[port] = WritePort(1, addr, data)
        enabled.append((addr, data))
    addrs = read_addrs if read_addrs is not None else [0] * READ_PORT_COUNT
    request = CycleRequest(writes=tuple(ports), read_addrs=tuple(addrs))
    expected_accept = tuple(
        index for index, port in enumerate(request.writes) if port.wen == 1
    )
    outcome = await env.submit(request)
    assert outcome.emitted and outcome.accepted and outcome.responded
    assert outcome.accepted_write_ports == expected_accept
    assert not outcome.completed
    model.commit(enabled)
    completed = env.complete(outcome)
    assert completed.completed
    return completed


async def emit_idle(env, read_addrs):
    junk = tuple(
        WritePort(0, (index * 0x11) & 0x7F, (ONES >> (index * 7)) & ONES)
        for index in range(WRITE_PORT_COUNT)
    )
    request = CycleRequest(writes=junk, read_addrs=tuple(read_addrs))
    outcome = await env.submit(request)
    assert outcome.accepted_write_ports == ()
    completed = env.complete(outcome)
    assert completed.completed
    return completed


async def emit_read(env, model, addrs, compare_ports=None):
    request = CycleRequest.build(read_addrs=addrs)
    outcome = await env.submit(request)
    assert outcome.accepted_write_ports == ()
    selected = (
        range(READ_PORT_COUNT) if compare_ports is None else tuple(compare_ports)
    )
    for port in selected:
        env.checker.check_read(
            port, model.expected(addrs[port]), outcome.observation.read(port)
        )
    completed = env.complete(outcome)
    assert completed.completed
    return completed


def check_debug(env, model, observation, addr):
    env.checker.check_debug(
        addr, model.expected(addr), observation.snapshot(addr)
    )


def check_all_initialized(env, model, observation):
    for addr in model.initialized():
        check_debug(env, model, observation, addr)


def settle(env):
    issued = env.finish()
    assert env.completed_count == issued
    return issued


@pytest.mark.api
@pytest.mark.scenario("S-WRITE-SINGLE", "S-DEBUG-SNAPSHOT", "S-ENV-INIT")
async def test_api_single_write_readback(vf_reg_file__env):
    env = vf_reg_file__env
    model = ReferenceMemory()
    patterns = (ZERO, ALT_A5, ONES)
    for address_index, addr in enumerate((0x00, 0x40, 0x7F)):
        for pattern_index, data in enumerate(patterns):
            port = (address_index + pattern_index) % WRITE_PORT_COUNT
            outcome = await emit_cycle(
                env, model, [(port, addr, data)], read_addrs_with((0, addr))
            )
            check_debug(env, model, outcome.observation, addr)
            env.checker.check_read(0, data, outcome.observation.read(0))
            check_all_initialized(env, model, outcome.observation)
    settle(env)


@pytest.mark.api
@pytest.mark.scenario("S-WRITE-MULTI", "S-DEBUG-SNAPSHOT")
async def test_api_multi_write_distinct(vf_reg_file__env):
    env = vf_reg_file__env
    model = ReferenceMemory()
    base = 0x20
    for concurrency in (2, 3, 4, 5, 6, 7):
        writes = [
            (index, base + index, (DATA_SEQUENCE[index] + concurrency) & ONES)
            for index in range(concurrency)
        ]
        read_addrs = read_addrs_with(
            *[(index, base + index) for index in range(concurrency)]
        )
        outcome = await emit_cycle(env, model, writes, read_addrs)
        for index in range(concurrency):
            addr = base + index
            check_debug(env, model, outcome.observation, addr)
            env.checker.check_read(
                index, model.expected(addr), outcome.observation.read(index)
            )
        check_all_initialized(env, model, outcome.observation)
    settle(env)


@pytest.mark.api
@pytest.mark.scenario("S-WRITE-OR", "S-DEBUG-SNAPSHOT")
async def test_api_same_address_or(vf_reg_file__env):
    env = vf_reg_file__env
    model = ReferenceMemory()
    addr = 0x50
    for concurrency in (2, 3, 4, 5, 6, 7):
        writes = [(index, addr, 1 << index) for index in range(concurrency)]
        expected = (1 << concurrency) - 1
        outcome = await emit_cycle(
            env, model, writes, read_addrs_with((0, addr))
        )
        assert model.expected(addr) == expected
        check_debug(env, model, outcome.observation, addr)
        env.checker.check_read(0, expected, outcome.observation.read(0))
    permutation = 5
    writes = [
        (index, addr, 1 << (permutation - 1 - index))
        for index in range(permutation)
    ]
    expected = (1 << permutation) - 1
    outcome = await emit_cycle(env, model, writes, read_addrs_with((1, addr)))
    assert model.expected(addr) == expected
    env.checker.check_read(1, expected, outcome.observation.read(1))
    check_debug(env, model, outcome.observation, addr)
    settle(env)


@pytest.mark.api
@pytest.mark.scenario("S-WRITE-HOLD", "S-NO-RESET")
async def test_api_idle_hold(vf_reg_file__env):
    env = vf_reg_file__env
    model = ReferenceMemory()
    addr = 0x33
    for data in (ZERO, ONES, ALT_A5):
        outcome = await emit_cycle(env, model, [(0, addr, data)])
        check_debug(env, model, outcome.observation, addr)
        for _ in range(2):
            idle = await emit_idle(env, read_addrs_with((0, addr)))
            check_debug(env, model, idle.observation, addr)
            env.checker.check_read(0, data, idle.observation.read(0))
    settle(env)


@pytest.mark.api
@pytest.mark.scenario("S-READ-LATENCY", "S-ENV-INIT")
async def test_api_read_latency(vf_reg_file__env):
    env = vf_reg_file__env
    model = ReferenceMemory()
    entries = [(0x00, DATA_0), (0x40, DATA_1), (0x7F, DATA_2)]
    for index, (addr, data) in enumerate(entries):
        await emit_cycle(env, model, [(index, addr, data)])
    for port, (addr, expected) in enumerate(entries):
        outcome = await emit_read(
            env, model, read_addrs_with((port, addr)), [port]
        )
        env.checker.check_read(port, expected, outcome.observation.read(port))
        check_debug(env, model, outcome.observation, addr)
    settle(env)


@pytest.mark.api
@pytest.mark.scenario("S-READ-PORTS", "S-ENV-INIT")
async def test_api_read_ports_all_modes(vf_reg_file__env):
    env = vf_reg_file__env
    model = ReferenceMemory()
    base = 0x60
    for index in range(READ_PORT_COUNT):
        await emit_cycle(
            env,
            model,
            [(index % WRITE_PORT_COUNT, base + index, unique_value(index))],
        )
    same = base + 5
    await emit_read(env, model, [same] * READ_PORT_COUNT)
    distinct = [base + index for index in range(READ_PORT_COUNT)]
    await emit_read(env, model, distinct)
    mixed = [
        distinct[index] if index % 2 == 0 else same
        for index in range(READ_PORT_COUNT)
    ]
    await emit_read(env, model, mixed)
    settle(env)


@pytest.mark.api
@pytest.mark.scenario("S-READ-STREAM", "S-ENV-INIT")
async def test_api_read_stream(vf_reg_file__env):
    env = vf_reg_file__env
    model = ReferenceMemory()
    port = 2
    addrs = [0x70, 0x71, 0x72, 0x73]
    for index, addr in enumerate(addrs):
        await emit_cycle(
            env,
            model,
            [(index % WRITE_PORT_COUNT, addr, unique_value(index))],
        )
    previous = None
    for addr in addrs:
        outcome = await emit_read(
            env, model, read_addrs_with((port, addr)), [port]
        )
        value = outcome.observation.read(port)
        env.checker.check_read(port, model.expected(addr), value)
        if previous is not None:
            assert value != previous
        previous = value
    settle(env)


@pytest.mark.api
@pytest.mark.scenario("S-READ-WRITE-SAME", "S-ENV-INIT")
async def test_api_read_write_same_edge(vf_reg_file__env):
    env = vf_reg_file__env
    model = ReferenceMemory()
    addr = 0x44
    await emit_cycle(env, model, [(0, addr, DATA_0)])
    new = DATA_1
    outcome = await emit_cycle(
        env, model, [(1, addr, new)], read_addrs_with((0, addr))
    )
    env.checker.check_read(0, new, outcome.observation.read(0))
    check_debug(env, model, outcome.observation, addr)
    concurrency = 3
    writes = [(index, addr, 1 << index) for index in range(concurrency)]
    expected = (1 << concurrency) - 1
    outcome = await emit_cycle(
        env, model, writes, read_addrs_with((1, addr))
    )
    env.checker.check_read(1, expected, outcome.observation.read(1))
    check_debug(env, model, outcome.observation, addr)
    settle(env)


@pytest.mark.api
@pytest.mark.scenario("S-READ-WRITE-DIFF", "S-ENV-INIT")
async def test_api_read_write_different(vf_reg_file__env):
    env = vf_reg_file__env
    model = ReferenceMemory()
    a, b = 0x45, 0x46
    await emit_cycle(env, model, [(0, a, DATA_0)])
    await emit_cycle(env, model, [(0, b, DATA_1)])
    new_b = DATA_2
    outcome = await emit_cycle(
        env, model, [(2, b, new_b)], read_addrs_with((0, a))
    )
    env.checker.check_read(0, DATA_0, outcome.observation.read(0))
    check_debug(env, model, outcome.observation, a)
    check_debug(env, model, outcome.observation, b)
    readback = await emit_read(env, model, read_addrs_with((3, b)), [3])
    env.checker.check_read(3, new_b, readback.observation.read(3))
    settle(env)


@pytest.mark.api
@pytest.mark.scenario("S-READ-FOLLOW", "S-ENV-INIT")
async def test_api_read_follow(vf_reg_file__env):
    env = vf_reg_file__env
    model = ReferenceMemory()
    a, b = 0x47, 0x48
    await emit_cycle(env, model, [(0, a, DATA_0)])
    await emit_read(env, model, read_addrs_with((0, a)), [0])
    new = DATA_1
    outcome = await emit_cycle(
        env, model, [(1, a, new)], read_addrs_with((0, a))
    )
    env.checker.check_read(0, new, outcome.observation.read(0))
    await emit_cycle(env, model, [(0, b, DATA_2)])
    outcome = await emit_cycle(
        env, model, [(1, b, DATA_3)], read_addrs_with((0, a))
    )
    env.checker.check_read(0, new, outcome.observation.read(0))
    check_debug(env, model, outcome.observation, b)
    settle(env)


@pytest.mark.api
@pytest.mark.scenario("S-DEBUG-SNAPSHOT", "S-ENV-INIT")
async def test_api_debug_snapshot(vf_reg_file__env):
    env = vf_reg_file__env
    model = ReferenceMemory()
    await emit_cycle(env, model, [(0, 0x10, DATA_0)])
    await emit_cycle(
        env,
        model,
        [(0, 0x11, DATA_1), (1, 0x12, DATA_2), (2, 0x13, DATA_3)],
    )
    await emit_cycle(
        env, model, [(0, 0x14, 1), (1, 0x14, 2), (2, 0x14, 4)]
    )
    outcome = await emit_read(
        env, model, read_addrs_with((0, 0x10)), [0]
    )
    check_all_initialized(env, model, outcome.observation)
    assert outcome.observation.snapshot(0x14) == 7
    settle(env)


@pytest.mark.api
@pytest.mark.scenario("S-ADDR-BOUNDARY", "S-ENV-INIT")
async def test_api_address_boundary(vf_reg_file__env):
    env = vf_reg_file__env
    model = ReferenceMemory()
    values = {0x00: DATA_0, 0x01: DATA_1, 0x7E: DATA_2, 0x7F: DATA_3}
    for index, (addr, data) in enumerate(values.items()):
        await emit_cycle(
            env, model, [(index % WRITE_PORT_COUNT, addr, data)]
        )
    addresses = list(values)
    addrs = read_addrs_with(
        *[(port, addr) for port, addr in enumerate(addresses)]
    )
    outcome = await emit_read(
        env, model, addrs, list(range(len(addresses)))
    )
    for port, addr in enumerate(addresses):
        env.checker.check_read(
            port, values[addr], outcome.observation.read(port)
        )
        check_debug(env, model, outcome.observation, addr)
    settle(env)


@pytest.mark.api
@pytest.mark.scenario("S-WRITE-SINGLE", "S-READ-LATENCY", "S-ENV-INIT")
async def test_api_transaction_objects(vf_reg_file__env):
    env = vf_reg_file__env
    model = ReferenceMemory()
    addr, data = 0x2A, DATA_0
    write_outcome = await env.write_transaction(
        WriteTransaction(port=0, addr=addr, data=data)
    )
    assert write_outcome.accepted_write_ports == (0,)
    assert write_outcome.responded and not write_outcome.completed
    model.commit([(addr, data)])
    completed = env.complete(write_outcome)
    assert completed.completed
    check_debug(env, model, completed.observation, addr)
    read_outcome = await env.read_transaction(
        ReadTransaction(port=0, addr=addr)
    )
    assert read_outcome.accepted_write_ports == ()
    env.checker.check_read(0, data, read_outcome.observation.read(0))
    env.complete(read_outcome)
    settle(env)


@pytest.mark.api
@pytest.mark.scenario("S-ENV-INIT")
async def test_api_env_init_precondition(vf_reg_file__env):
    env = vf_reg_file__env
    model = ReferenceMemory()
    with pytest.raises(AssertionError, match="before initialization"):
        model.expected(0x7F)
    await emit_cycle(env, model, [(0, 0x7F, DATA_0)])
    outcome = await emit_read(
        env, model, read_addrs_with((0, 0x7F)), [0]
    )
    env.checker.check_read(0, DATA_0, outcome.observation.read(0))
    settle(env)


COV_ALT = int("10" * 64, 2)


def _encode_write_ports(request):
    wen_mask = 0
    addrs = [0] * WRITE_PORT_COUNT
    datas = [0] * WRITE_PORT_COUNT
    for index, port in enumerate(request.writes):
        addrs[index] = port.addr
        datas[index] = port.data
        if port.wen == 1:
            wen_mask |= 1 << index
    return wen_mask, addrs, datas


@pytest.mark.api
@pytest.mark.scenario(
    "S-WRITE-SINGLE",
    "S-WRITE-MULTI",
    "S-WRITE-OR",
    "S-WRITE-HOLD",
    "S-READ-LATENCY",
    "S-READ-PORTS",
    "S-READ-STREAM",
    "S-READ-WRITE-SAME",
    "S-READ-WRITE-DIFF",
    "S-READ-FOLLOW",
    "S-DEBUG-SNAPSHOT",
    "S-ADDR-BOUNDARY",
    "S-NO-RESET",
    "S-ENV-INIT",
)
async def test_api_functional_coverage_sweep(vf_reg_file__coverage_env):
    """Drive every formal functional coverpoint with legally compared cycles."""
    coverage_env = vf_reg_file__coverage_env
    env = coverage_env
    model = ReferenceMemory()
    cov = env.coverage
    assert cov is not None
    previous = {"read_addrs": None}

    async def drive(writes, read_addrs):
        ports = [WritePort(0, 0, 0) for _ in range(WRITE_PORT_COUNT)]
        for port, addr, data in writes:
            ports[port] = WritePort(1, addr, data)
        request = CycleRequest(
            writes=tuple(ports), read_addrs=tuple(read_addrs)
        )
        outcome = await env.submit(request)
        expected_accept = tuple(
            index for index, port in enumerate(request.writes) if port.wen == 1
        )
        assert outcome.accepted_write_ports == expected_accept
        model.commit([(addr, data) for _, addr, data in writes])
        return request, outcome

    def compare_reads(outcome, ports):
        for port in ports:
            env.checker.check_read(
                port,
                model.expected(outcome.request.read_addrs[port]),
                outcome.observation.read(port),
            )

    def compare_debug_all(outcome):
        for addr in model.initialized():
            env.checker.check_debug(
                addr, model.expected(addr), outcome.observation.snapshot(addr)
            )

    def captured_mask(request):
        prior = previous["read_addrs"]
        if prior is None:
            return (1 << READ_PORT_COUNT) - 1
        mask = 0
        for index in range(READ_PORT_COUNT):
            if request.read_addrs[index] != prior[index]:
                mask |= 1 << index
        return mask

    def record(
        request,
        outcome,
        compared_ports,
        *,
        debug_all=False,
        idle_cycles=None,
        boundary_addrs=(),
    ):
        wen_mask, addrs, datas = _encode_write_ports(request)
        mask = captured_mask(request)
        prior = previous["read_addrs"]
        cov.sample_write(
            wen_mask=wen_mask, addrs=addrs, datas=datas, compared=True
        )
        cov.sample_read(
            port_count=len(compared_ports),
            write_wen_mask=wen_mask,
            write_addrs=addrs,
            read_addrs=list(request.read_addrs),
            previous_read_addrs=prior,
            captured_mask=mask,
            compared=True,
        )
        if debug_all:
            cov.sample_debug(
                write_activity=classify_write_activity(wen_mask, addrs),
                all_initialized=True,
                compared=True,
            )
        if idle_cycles is not None:
            cov.sample_recovery(
                idle_cycles=idle_cycles,
                read_initialized=True,
                compared=True,
            )
        if boundary_addrs:
            cov.sample_boundary(addresses=list(boundary_addrs), compared=True)
        previous["read_addrs"] = list(request.read_addrs)
        env.complete(outcome)

    async def single(addr, data):
        read_addrs = [addr] + [0] * (READ_PORT_COUNT - 1)
        request, outcome = await drive([(0, addr, data)], read_addrs)
        compare_reads(outcome, [0])
        compare_debug_all(outcome)
        record(
            request, outcome, [0], debug_all=True, boundary_addrs=[addr]
        )
        return outcome

    await single(0x00, ZERO)
    await single(0x01, DATA_1)
    await single(0x7E, DATA_2)
    await single(0x7F, DATA_3)
    await single(0x40, DATA_0)
    await single(0x10, ONES)
    await single(0x11, COV_ALT)

    request, outcome = await drive(
        [(0, 0x20, DATA_0), (1, 0x21, DATA_1)],
        [0x20, 0x21] + [0] * (READ_PORT_COUNT - 2),
    )
    compare_reads(outcome, [0, 1])
    compare_debug_all(outcome)
    record(request, outcome, [0, 1], debug_all=True)

    request, outcome = await drive(
        [(0, 0x30, 0x1), (1, 0x30, 0x2)],
        [0x30] + [0] * (READ_PORT_COUNT - 1),
    )
    compare_reads(outcome, [0])
    compare_debug_all(outcome)
    record(request, outcome, [0], debug_all=True)

    request, outcome = await drive(
        [(0, 0x50, DATA_2)], [0x40] + [0] * (READ_PORT_COUNT - 1)
    )
    compare_reads(outcome, [0])
    compare_debug_all(outcome)
    record(request, outcome, [0], debug_all=True)

    all_ports = [
        0x00,
        0x01,
        0x10,
        0x11,
        0x20,
        0x21,
        0x30,
        0x40,
        0x50,
        0x7E,
        0x7F,
        0x40,
        0x40,
        0x40,
    ]
    request, outcome = await drive([], all_ports)
    compare_reads(outcome, range(READ_PORT_COUNT))
    record(request, outcome, list(range(READ_PORT_COUNT)))

    await single(0x33, DATA_3)

    idle_read_addrs = [0x33] + [0] * (READ_PORT_COUNT - 1)
    request, outcome = await drive([], idle_read_addrs)
    compare_reads(outcome, [0])
    compare_debug_all(outcome)
    record(request, outcome, [0], debug_all=True, idle_cycles=1)

    request, outcome = await drive([], idle_read_addrs)
    compare_reads(outcome, [0])
    compare_debug_all(outcome)
    record(request, outcome, [0], debug_all=True, idle_cycles=2)

    request, outcome = await drive(
        [(0, 0x60, DATA_0)], [0] * READ_PORT_COUNT
    )
    compare_debug_all(outcome)
    record(request, outcome, [], debug_all=True)

    request, outcome = await drive(
        [], [0x11] + [0] * (READ_PORT_COUNT - 1)
    )
    compare_reads(outcome, [0])
    compare_debug_all(outcome)
    record(request, outcome, [0], debug_all=True)

    request, outcome = await drive(
        [(0, 0x11, COV_ALT)], [0x11] + [0] * (READ_PORT_COUNT - 1)
    )
    compare_reads(outcome, [0])
    compare_debug_all(outcome)
    record(request, outcome, [0], debug_all=True)

    settle(env)


@pytest.mark.random
@pytest.mark.scenario(
    "S-WRITE-SINGLE",
    "S-WRITE-MULTI",
    "S-WRITE-OR",
    "S-WRITE-HOLD",
    "S-READ-LATENCY",
    "S-READ-PORTS",
    "S-READ-STREAM",
    "S-READ-WRITE-SAME",
    "S-READ-WRITE-DIFF",
    "S-DEBUG-SNAPSHOT",
    "S-NO-RESET",
    "S-ENV-INIT",
)
async def test_random_cycle_stream(vf_reg_file__env, request):
    """Constrained-random legal cycles on the real native DUT.

    The stimulus RNG and the native Verilator seed come from the same
    ``toffee_ut_seed`` option, so a requested seed is reproducible on both the
    DUT and the transaction stream.  Every compared value still comes from the
    independent stimulus-history model, never from a DUT read.
    """

    env = vf_reg_file__env
    seed = int(request.config.getoption("toffee_ut_seed"))
    rng = _random.Random(seed)
    model = ReferenceMemory()

    def random_data() -> int:
        return rng.getrandbits(128)

    # Initialize every address so all numeric reads are legal, using random
    # data across all seven write ports at once.
    for base in range(0, 128, WRITE_PORT_COUNT):
        writes = []
        for offset in range(WRITE_PORT_COUNT):
            addr = base + offset
            if addr >= 128:
                break
            writes.append((offset, addr, random_data()))
        await emit_cycle(env, model, writes)
    initialized = list(range(128))
    assert model.initialized() == initialized

    for _ in range(40):
        num_writes = rng.randint(0, WRITE_PORT_COUNT)
        chosen_ports = rng.sample(range(WRITE_PORT_COUNT), num_writes)
        if num_writes >= 2 and rng.random() < 0.4:
            shared_addr = rng.choice(initialized)
            writes = [
                (port, shared_addr, random_data()) for port in chosen_ports
            ]
            written_addrs = [shared_addr]
        elif num_writes == 1:
            addr = rng.choice(initialized)
            writes = [(chosen_ports[0], addr, random_data())]
            written_addrs = [addr]
        else:
            addrs = rng.sample(initialized, num_writes)
            writes = [
                (chosen_ports[index], addrs[index], random_data())
                for index in range(num_writes)
            ]
            written_addrs = addrs

        read_addrs = [rng.choice(initialized) for _ in range(READ_PORT_COUNT)]
        if written_addrs:
            for port in rng.sample(
                range(READ_PORT_COUNT), rng.randint(1, 3)
            ):
                read_addrs[port] = written_addrs[0]

        outcome = await emit_cycle(env, model, writes, read_addrs)
        for port in range(READ_PORT_COUNT):
            env.checker.check_read(
                port, model.expected(read_addrs[port]),
                outcome.observation.read(port),
            )
        check_all_initialized(env, model, outcome.observation)

        if rng.random() < 0.3:
            idle_cycles = 1 if rng.random() < 0.5 else 2
            for _ in range(idle_cycles):
                idle = await emit_idle(env, read_addrs)
                for port in range(READ_PORT_COUNT):
                    env.checker.check_read(
                        port, model.expected(read_addrs[port]),
                        idle.observation.read(port),
                    )
                check_all_initialized(env, model, idle.observation)

    settle(env)
