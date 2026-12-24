"""Basic transaction-API functional tests for the real VlRegFile native DUT.

Each node drives only legal transactions through the facade in ``env/__init__.py``
(legal field domain validated at the API edge), observes the first contract-phase
response on the sampling edge (never polling until a value equals the expected
answer), compares against the independent write-history oracle in ``checker.py``
(``VlRegFileChecker`` / ``toffee.Scoreboard``, which never reads DUT-internal
memory), and settles every transaction so no obligation is left outstanding.

Scenario markers map onto the accepted verification spec
``docs/spec/verification/VlRegFile.md``; the DUT is the frozen ``VlRegFile`` top.
"""

import pytest

from suites.backend.vec_region.testbenches.vl_reg_file.checker import VlRegFileChecker
from suites.backend.vec_region.testbenches.vl_reg_file.env import (
    ADDR_WIDTH,
    DATA_WIDTH,
    PHASE_ACCEPTED,
    PHASE_EMITTED,
    PHASE_RESPONDED,
    PHASE_SETTLED,
    REG_COUNT,
    READ_PORT_COUNT,
    BundleError,
)


def _value(snapshot, name):
    """Return the integer payload of one sampled Bundle field."""
    return int(getattr(snapshot[name], "value", snapshot[name]))


def _read_data(snapshot, port):
    return _value(snapshot, "io_readPorts_{}_data".format(port))


async def _settled_read_output(env, port):
    """Read the registered-address output after one more evaluation.

    The native rising-edge trigger samples the pre-edge state, so a change made
    on the last write/address edge becomes visible in the snapshot of the
    following evaluation. This extra edge keeps the read address held, so no new
    address is selected; ``wen`` is 0 after a settled write.
    """
    await env.commit(1)
    return _read_data(env.snapshot(), port)


async def _bring_up(env, checker):
    """Assert then release reset; record the documented mem_0 clear."""
    env.set_reset(1)
    await env.commit(2)
    checker.note_reset()
    env.set_reset(0)
    await env.commit(2)


async def _write_and_note(env, checker, addr, data):
    """Emit one legal write, accept it, settle it and update the reference."""
    txn = await env.execute_write(addr, data)
    assert txn.phase == PHASE_SETTLED
    assert txn.response is None
    checker.note_write(addr, data)
    return txn


async def _expect_read(env, checker, port, addr):
    """Read one port and compare the first contract response to the oracle."""
    txn = await env.execute_read(port, addr)
    assert txn.phase == PHASE_SETTLED
    checker.check_read(port, addr, txn.response)
    assert txn.response == checker.reference.value(addr)
    return txn.response


async def _expect_debug(env, checker, addr):
    """Combinational debug read compared to the oracle at the settle phase."""
    txn = await env.execute_debug(addr)
    assert txn.phase == PHASE_SETTLED
    checker.check_debug(addr, txn.response)
    assert txn.response == checker.reference.value(addr)
    return txn.response


@pytest.mark.api
@pytest.mark.scenario("S-WRITE-ALL32")
async def test_api_write_all32_readback(vl_reg_file__env):
    """Write 0..31 once, then read back every entry through both read/doc paths."""
    env = vl_reg_file__env
    checker = VlRegFileChecker()
    await _bring_up(env, checker)

    boundary_patterns = {
        0: 0x00,
        1: 0xFF,
        2: 0xAA,
        3: 0x55,
        4: 0x0F,
        5: 0xF0,
        16: 0x00,
        31: 0xFF,
    }

    def data_for(addr):
        return boundary_patterns.get(addr, (addr * 0x0B + 0x33) & 0xFF)

    for addr in range(REG_COUNT):
        await _write_and_note(env, checker, addr, data_for(addr))

    for addr in range(REG_COUNT):
        await _expect_read(env, checker, addr % 4, addr)
    for addr in range(REG_COUNT):
        await _expect_debug(env, checker, addr)

    # Directed toggle sweep (coverage closure for the frozen native build): after
    # the boundary patterns above, drive every storage-data, address and
    # read-data bit through both 0->1 and 1->0 transitions. Selecting 0x00 first
    # normalises arbitrary prior values, 0xFF raises every bit, and the final
    # 0x00 lowers every bit. Each read/debug value is still compared to the
    # independent write-history oracle and to the literal fill value; this never
    # reads DUT-internal memory.
    for fill in (0x00, 0xFF, 0x00):
        for addr in range(REG_COUNT):
            await _write_and_note(env, checker, addr, fill)
        for port in range(READ_PORT_COUNT):
            for addr in range(REG_COUNT):
                value = await _expect_read(env, checker, port, addr)
                assert value == fill
        for addr in range(REG_COUNT):
            debug = await _expect_debug(env, checker, addr)
            assert debug == fill


@pytest.mark.api
@pytest.mark.scenario("S-WRITE-DISABLE")
async def test_api_write_disabled_holds_state(vl_reg_file__env):
    """wen=0 held across rising edges leaves every initialized entry unchanged."""
    env = vl_reg_file__env
    checker = VlRegFileChecker()
    await _bring_up(env, checker)

    for addr, value in {0: 0x11, 1: 0x22, 7: 0x33, 16: 0x44, 31: 0x55}.items():
        await _write_and_note(env, checker, addr, value)

    before = checker.reference.snapshot()

    env.set_write(0, 0x1F, 0x00)
    await env.commit(2)
    env.set_write(0, 0x09, 0xFF)
    await env.commit(2)

    for addr in range(REG_COUNT):
        if before[addr] is None:
            continue
        actual = (await env.execute_debug(addr)).response
        checker.scoreboard.check(
            expected=("hold", addr, before[addr]),
            actual=("hold", addr, actual),
        )
        assert actual == before[addr]


@pytest.mark.api
@pytest.mark.scenario("S-READ-LATENCY")
async def test_api_read_latency_and_port_independence(vl_reg_file__env):
    """Four ports read different/same entries; address changes need a sampling edge."""
    env = vl_reg_file__env
    checker = VlRegFileChecker()
    await _bring_up(env, checker)

    addrs = {0: 3, 1: 7, 2: 11, 3: 19}
    values = {3: 0x12, 7: 0x34, 11: 0x56, 19: 0x78}
    for addr in addrs.values():
        await _write_and_note(env, checker, addr, values[addr])

    # Four ports at four different addresses sampled on the same rising edge.
    txns = [env.emit_read(port, addr) for port, addr in addrs.items()]
    for txn in txns:
        await env.accept(txn)
    for txn in txns:
        response = await env.observe(txn)
        env.settle(txn)
        checker.check_read(txn.port, txn.addr, response)
        assert response == values[txn.addr]

    # Two ports sampling the same address.
    same = [env.emit_read(0, 7), env.emit_read(1, 7)]
    for txn in same:
        await env.accept(txn)
    for txn in same:
        response = await env.observe(txn)
        env.settle(txn)
        checker.check_read(txn.port, txn.addr, response)
        assert response == values[7]

    # One-cycle latency: changing the address input alone must not change the
    # selected entry until the next sampling edge (registered address select).
    # The native trigger samples the pre-edge state, so the effect of an edge is
    # visible in the snapshot taken by the following evaluation.
    env.stage({"io_readPorts_2_addr": 19})
    before_edge = _read_data(env.snapshot(), 2)
    assert before_edge == values[11]
    await env.commit(2)
    after_edge = _read_data(env.snapshot(), 2)
    checker.scoreboard.check(
        expected=("read", 2, 19, values[19]),
        actual=("read", 2, 19, after_edge),
    )
    assert after_edge == values[19]

    # Read has no side effect on any initialized entry.
    for addr in addrs.values():
        await _expect_debug(env, checker, addr)

    # Data-pattern closure for every read port: each representative pattern is
    # written into an entry and then read back through its own read port at the
    # contract sampling phase, compared value-by-value to the independent
    # write-history oracle (checker), never to DUT-internal memory. This makes
    # every r0..3_data pattern bin hit on real pins without relaxing any goal.
    for pattern in (0xAA, 0x55, 0x0F, 0xF0):
        for port in range(READ_PORT_COUNT):
            await _write_and_note(env, checker, port, pattern)
        for port in range(READ_PORT_COUNT):
            value = await _expect_read(env, checker, port, port)
            assert value == pattern


@pytest.mark.api
@pytest.mark.scenario("S-READ-FOLLOW")
async def test_api_read_data_follows_write(vl_reg_file__env):
    """Read data follows the selected entry's new content (not a latched old value)."""
    env = vl_reg_file__env
    checker = VlRegFileChecker()
    await _bring_up(env, checker)

    addr = 12
    old, new = 0x5A, 0xA6
    await _write_and_note(env, checker, addr, old)

    first = await _expect_read(env, checker, 0, addr)
    assert first == old

    # Write the same entry while the read address register keeps selecting it,
    # then observe the combinational output on the following evaluation. The
    # native trigger samples the pre-edge state, so a latched-read implementation
    # would still show the old value at this phase while a follow path shows new.
    await _write_and_note(env, checker, addr, new)
    followed = await _settled_read_output(env, 0)
    checker.check_read(0, addr, followed)
    assert followed == new
    assert followed != old


@pytest.mark.api
@pytest.mark.scenario("S-RAW-SAME")
async def test_api_raw_same_address_reads_new_value(vl_reg_file__env):
    """Same-edge write to k while a read port samples k yields the new value."""
    env = vl_reg_file__env
    checker = VlRegFileChecker()
    await _bring_up(env, checker)

    neighbor, k = 3, 20
    old, new = 0x11, 0x99
    await _write_and_note(env, checker, neighbor, 0x22)
    await _write_and_note(env, checker, k, old)

    establish = await _expect_read(env, checker, 0, k)
    assert establish == old

    await _write_and_note(env, checker, k, new)
    raw = await _settled_read_output(env, 0)
    checker.check_read(0, k, raw)
    assert raw == new
    await _expect_debug(env, checker, neighbor)


@pytest.mark.api
@pytest.mark.scenario("S-RAW-DIFF")
async def test_api_raw_different_address_does_not_bypass(vl_reg_file__env):
    """Same-edge write to another address must not bypass into the sampled entry."""
    env = vl_reg_file__env
    checker = VlRegFileChecker()
    await _bring_up(env, checker)

    read_addr, write_addr = 7, 10
    read_old, write_new = 0x33, 0x88
    await _write_and_note(env, checker, read_addr, read_old)
    await _write_and_note(env, checker, write_addr, 0x44)

    establish = await _expect_read(env, checker, 0, read_addr)
    assert establish == read_old

    await _write_and_note(env, checker, write_addr, write_new)
    raw = await _settled_read_output(env, 0)
    checker.check_read(0, read_addr, raw)
    assert raw == read_old
    await _expect_debug(env, checker, write_addr)


@pytest.mark.api
@pytest.mark.scenario("S-DEBUG-COMB")
async def test_api_debug_combinational_before_after_write(vl_reg_file__env):
    """Debug read shows the old value before the write edge and the new value after."""
    env = vl_reg_file__env
    checker = VlRegFileChecker()
    await _bring_up(env, checker)

    addr = 9
    old, new = 0x3C, 0xC3
    await _write_and_note(env, checker, addr, old)

    before = await _expect_debug(env, checker, addr)
    assert before == old

    await _write_and_note(env, checker, addr, new)
    after = await _expect_debug(env, checker, addr)
    assert after == new
    assert after != before


@pytest.mark.api
@pytest.mark.scenario("S-RESET-PARTIAL")
async def test_api_reset_partial_clears_only_mem0(vl_reg_file__env):
    """Async reset clears mem_0 only; at least two mem_1..31 entries are preserved."""
    env = vl_reg_file__env
    checker = VlRegFileChecker()
    await _bring_up(env, checker)

    await _write_and_note(env, checker, 0, 0xAA)
    await _write_and_note(env, checker, 1, 0x55)
    await _write_and_note(env, checker, 20, 0x3C)

    assert (await _expect_debug(env, checker, 0)) == 0xAA
    assert (await _expect_debug(env, checker, 1)) == 0x55
    assert (await _expect_debug(env, checker, 20)) == 0x3C

    env.set_reset(1)
    await env.commit(1)
    checker.note_reset()

    after0 = await _expect_debug(env, checker, 0)
    after1 = await _expect_debug(env, checker, 1)
    after20 = await _expect_debug(env, checker, 20)
    assert after0 == 0x00
    assert after1 == 0x55
    assert after20 == 0x3C

    env.set_reset(0)
    await env.commit(2)
    assert (await _expect_read(env, checker, 1, 1)) == 0x55
    assert (await _expect_read(env, checker, 0, 20)) == 0x3C


@pytest.mark.api
@pytest.mark.scenario("S-RESET-WRITE")
async def test_api_reset_masks_mem0_write_but_allows_high(vl_reg_file__env):
    """While reset is high, mem_0 writes are masked and mem_1..31 writes take effect."""
    env = vl_reg_file__env
    checker = VlRegFileChecker()
    env.set_reset(1)
    await env.commit(2)
    checker.note_reset()

    masked = await env.execute_write(0, 0xAA)
    assert masked.phase == PHASE_SETTLED
    assert (await _expect_debug(env, checker, 0)) == 0x00

    high_addr = 5
    await _write_and_note(env, checker, high_addr, 0x77)
    assert (await _expect_debug(env, checker, high_addr)) == 0x77

    env.set_reset(0)
    await env.commit(2)
    assert (await _expect_read(env, checker, high_addr % 4, high_addr)) == 0x77
    assert (await _expect_read(env, checker, 0, 0)) == 0x00


@pytest.mark.api
@pytest.mark.scenario("S-RESET-ADDR-REG")
async def test_api_reset_preserves_read_address_register(vl_reg_file__env):
    """Read address register survives reset and only updates on the next edge."""
    env = vl_reg_file__env
    checker = VlRegFileChecker()
    await _bring_up(env, checker)

    addr_a, addr_b = 5, 10
    value_a, value_b = 0x11, 0x66
    await _write_and_note(env, checker, addr_a, value_a)
    await _write_and_note(env, checker, addr_b, value_b)

    sampled = await _expect_read(env, checker, 0, addr_a)
    assert sampled == value_a

    # Change the address input and assert reset without a new sampling edge.
    env.stage({"io_readPorts_0_addr": addr_b})
    env.set_reset(1)
    env.stage({"reset": 1})
    held = _read_data(env.snapshot(), 0)
    assert held == value_a

    # Release reset without a sampling edge: the register still selects addr_a.
    env.set_reset(0)
    env.stage({"reset": 0})
    assert _read_data(env.snapshot(), 0) == value_a

    # The next rising edge updates the address register to addr_b; the effect is
    # visible in the snapshot taken by the following evaluation.
    await env.commit(2)
    moved = _read_data(env.snapshot(), 0)
    checker.scoreboard.check(
        expected=("read", 0, addr_b, value_b),
        actual=("read", 0, addr_b, moved),
    )
    assert moved == value_b


@pytest.mark.api
@pytest.mark.scenario("S-ADDR-BOUNDARY")
async def test_api_addr_boundary_write_readback(vl_reg_file__env):
    """Addresses 0, 31 and a mid address are legal and read back correctly."""
    env = vl_reg_file__env
    checker = VlRegFileChecker()
    await _bring_up(env, checker)

    cases = {0: 0x00, 16: 0x5A, 31: 0xFF}
    for addr, value in cases.items():
        await _write_and_note(env, checker, addr, value)

    for addr, value in cases.items():
        read = await _expect_read(env, checker, addr % 4, addr)
        debug = await _expect_debug(env, checker, addr)
        assert read == value
        assert debug == value


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_api_unknown_entry_is_not_used_as_expected(vl_reg_file__env):
    """The environment never fabricates an oracle value for an unwritten entry."""
    env = vl_reg_file__env
    checker = VlRegFileChecker()
    await _bring_up(env, checker)

    unknown_addr = 0x1F
    assert not checker.reference.is_known(unknown_addr)

    observed = await env.execute_read(0, unknown_addr)
    assert observed.phase == PHASE_SETTLED
    assert not checker.reference.is_known(unknown_addr)
    with pytest.raises(LookupError):
        checker.reference.value(unknown_addr)
    assert 0 <= observed.response <= (1 << DATA_WIDTH) - 1


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_api_rejects_illegal_domain_and_claims(vl_reg_file__env):
    """The API edge rejects illegal addresses/data and duplicate pin claims."""
    env = vl_reg_file__env
    with pytest.raises(BundleError):
        env.emit_write(1 << ADDR_WIDTH, 0)
    with pytest.raises(BundleError):
        env.emit_write(0, 1 << DATA_WIDTH)
    with pytest.raises(BundleError):
        env.emit_write(-1, 0)
    with pytest.raises(BundleError):
        env.emit_read(4, 0)
    with pytest.raises(BundleError):
        env.emit_read(0, 1 << ADDR_WIDTH)
    with pytest.raises(BundleError):
        env.set_write(2, 0, 0)
    with pytest.raises(BundleError):
        env.set_reset(2)
    with pytest.raises(BundleError):
        env.set_read_addr(0, 1 << ADDR_WIDTH)
    with pytest.raises(BundleError):
        env.emit("write", addr=0)
    with pytest.raises(BundleError):
        env.emit("write", addr=0, data=0, bogus=1)
    with pytest.raises(BundleError):
        env.emit("bogus", addr=0)
    with pytest.raises(BundleError):
        env.stage({"unknown_field": 1})
    with pytest.raises(BundleError):
        env.bundle.claim("io_writePorts_0_wen", "other_driver")
    with pytest.raises(TypeError):
        env.emit_write(0)
    with pytest.raises(TypeError):
        env.emit_read(0)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_api_phase_order_and_settlement(vl_reg_file__env):
    """The transaction lifecycle enforces emitted -> accepted -> responded -> settled."""
    env = vl_reg_file__env
    txn = env.emit_write(2, 0x11)
    assert txn.phase == PHASE_EMITTED

    with pytest.raises(BundleError):
        await env.observe(txn)
    with pytest.raises(BundleError):
        env.settle(txn)

    await env.accept(txn)
    assert txn.phase == PHASE_ACCEPTED
    with pytest.raises(BundleError):
        env.settle(txn)

    response = await env.observe(txn)
    assert response is None
    assert txn.phase == PHASE_RESPONDED

    env.settle(txn)
    assert txn.phase == PHASE_SETTLED
    with pytest.raises(BundleError):
        env.settle(txn)
    with pytest.raises(BundleError):
        await env.accept(txn)
