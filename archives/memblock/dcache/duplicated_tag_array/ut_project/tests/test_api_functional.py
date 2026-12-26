"""Basic transaction-API functional tests for the real DuplicatedTagArray DUT.

Each test drives legal inputs only through the DuplicatedTagArrayEnv transaction
API, associates an existing active verification scenario, and relies on the
independent model/checker for acceptance, first contract response comparison
and bounded completion (env.finish).  Expected codewords are built from the
independent linear XOR formula in model.encode_tag or from explicit input
history, never from DUT readback.
"""

from __future__ import annotations

import pytest

from env.bundle import EXPECTED_PORT_NAMES
from model import encode_tag
from transactions import MbistRequest, ReadRequest, WriteRequest

CODEWORD_MASK = (1 << 43) - 1
ROW_MASK = (1 << 86) - 1


def _codeword(tag: int) -> tuple[int, int, int, int]:
    value = encode_tag(tag)
    return (value, value, value, value)


def _row(low: int, high: int) -> int:
    return (((high & CODEWORD_MASK) << 43) | (low & CODEWORD_MASK)) & ROW_MASK


def _row_parts(row: int) -> tuple[int, int]:
    return (row & CODEWORD_MASK, (row >> 43) & CODEWORD_MASK)


async def _write(env, idx: int, way_en: int, tag: int):
    checked = await env.step(write=WriteRequest(idx=idx, way_en=way_en, tag=tag))
    assert checked.write_committed is True
    assert checked.snapshot.ready == 0
    return checked


async def _read(env, port: int, idx: int):
    response = await env.read(port=port, idx=idx)
    assert response.port == port
    assert response.idx == idx
    return response


async def _mbist_write(
    env,
    array: int,
    idx: int,
    row: int,
    *,
    be: int = 3,
    all_: bool = False,
    addr: int | None = None,
    addr_rd: int | None = None,
):
    request = MbistRequest(
        array=array,
        all=all_,
        writeen=True,
        readen=False,
        be=be,
        addr=idx if addr is None else addr,
        addr_rd=idx if addr_rd is None else addr_rd,
        indata=row,
    )
    receipt = await env.mbist(request)
    assert receipt.captured is True
    ack = await env.step()
    assert ack.expectation.ack == 1
    assert ack.snapshot.mbist_ack == 1
    return receipt


async def _mbist_read(
    env,
    array: int,
    idx: int,
    *,
    all_: bool = False,
    addr: int | None = None,
    addr_rd: int | None = None,
):
    request = MbistRequest(
        array=array,
        all=all_,
        writeen=False,
        readen=True,
        be=0,
        addr=idx if addr is None else addr,
        addr_rd=idx if addr_rd is None else addr_rd,
        indata=0,
    )
    receipt = await env.mbist(request)
    assert receipt.captured is True
    ack = await env.step()
    assert ack.expectation.ack == 1
    assert ack.snapshot.mbist_ack == 1
    wait = await env.step()
    assert wait.expectation.ack == 0
    assert wait.expectation.outdata_valid is False
    result = await env.step()
    assert result.expectation.outdata_valid is True
    return result


# ---------------------------------------------------------------------------
# Reset and scan API scenarios (DTA-CLK-RST / DTA-RESET)
# ---------------------------------------------------------------------------


@pytest.mark.api
@pytest.mark.scenario("S-CLK-RST-ASYNC")
async def test_api_clk_rst_async_ready_and_no_reset_done_port(env):
    """Asserted reset drops ready immediately; no reset-done port exists."""
    assert not any(
        "reset" in name and name != "reset" for name in EXPECTED_PORT_NAMES
    )
    reset_cycle = await env.step(reset=True)
    assert reset_cycle.snapshot.ready == 0
    scan = await env.idle(256)
    assert scan.snapshot.ready == 0
    ready_cycle = await env.step()
    assert ready_cycle.snapshot.ready == 1
    response = await _read(env, 3, 0x00)
    assert response.codewords == (0, 0, 0, 0)
    await env.finish(observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-CLK-RST-READY-MASK")
async def test_api_clk_rst_ready_mask_across_four_phases(env):
    """ready is 0 in reset/scan/write phases and ~write_valid after scan."""
    reset_cycle = await env.step(reset=True)
    assert reset_cycle.snapshot.ready == 0
    scan = await env.idle(2)
    assert scan.snapshot.ready == 0
    await env.idle(254)
    idle_cycle = await env.step()
    assert idle_cycle.snapshot.ready == 1
    write_cycle = await env.step(
        write=WriteRequest(idx=0x05, way_en=0xF, tag=0x11)
    )
    assert write_cycle.snapshot.ready == 0
    assert write_cycle.write_committed is True
    recovered = await env.step()
    assert recovered.snapshot.ready == 1
    await env.finish(observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-RST-SWEEP-ALL-ZERO")
async def test_api_reset_sweep_all_sets_zero(env):
    """After reset and 256 scan edges all 256 sets x 4 ways read zero."""
    await env.step(reset=True)
    scan = await env.idle(256)
    assert scan.snapshot.ready == 0
    ready_cycle = await env.step()
    assert ready_cycle.snapshot.ready == 1
    seen = set()
    for base in range(0, 256, 4):
        requests = [
            ReadRequest(port=port, idx=base + port) for port in range(4)
        ]
        responses = await env.read_many(requests)
        assert set(responses) == {0, 1, 2, 3}
        for port, response in responses.items():
            assert response.idx == base + port
            assert response.codewords == (0, 0, 0, 0)
            seen.add(response.idx)
    assert seen == set(range(256))
    await env.finish(observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-RST-SCAN-BLOCK-READ")
async def test_api_reset_scan_blocks_reads(env):
    """Reads during the 256-edge scan are rejected; post-scan read succeeds."""
    await env.step(reset=True)
    first = await env.step(read_requests=[ReadRequest(port=0, idx=0x10)])
    assert first.snapshot.ready == 0
    assert first.accepted_reads == ()
    assert first.read_responses == ()
    await env.idle(254)
    last_scan = await env.step(read_requests=[ReadRequest(port=1, idx=0x11)])
    assert last_scan.snapshot.ready == 0
    assert last_scan.accepted_reads == ()
    assert last_scan.read_responses == ()
    response = await _read(env, 0, 0x10)
    assert response.codewords == (0, 0, 0, 0)
    await env.finish(observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-RST-SCAN-WRITE-IGNORED")
async def test_api_reset_scan_ignores_functional_write(env):
    """A write during scan is not committed; post-scan write is visible."""
    await env.step(reset=True)
    ignored = await env.step(
        write=WriteRequest(idx=0x2A, way_en=0xF, tag=0x12345)
    )
    assert ignored.snapshot.ready == 0
    assert ignored.write_committed is False
    await env.idle(255)
    ready_cycle = await env.step()
    assert ready_cycle.snapshot.ready == 1
    zero = await _read(env, 0, 0x2A)
    assert zero.codewords == (0, 0, 0, 0)
    await _write(env, 0x2A, 0xF, 0x12345)
    value = await _read(env, 0, 0x2A)
    assert value.codewords == _codeword(0x12345)
    await env.finish(observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-RST-HOLD-RESCAN")
async def test_api_reset_hold_rescan_clears_sets(env):
    """Holding reset multiple cycles keeps ready low and restarts the scan."""
    for _ in range(3):
        held = await env.step(reset=True)
        assert held.snapshot.ready == 0
    scan = await env.idle(256)
    assert scan.snapshot.ready == 0
    ready_cycle = await env.step()
    assert ready_cycle.snapshot.ready == 1
    responses = await env.read_many(
        [
            ReadRequest(port=0, idx=0),
            ReadRequest(port=1, idx=128),
            ReadRequest(port=2, idx=255),
        ]
    )
    for port, idx in ((0, 0), (1, 128), (2, 255)):
        assert responses[port].idx == idx
        assert responses[port].codewords == (0, 0, 0, 0)
    await env.finish(observe_cycles=1)


# ---------------------------------------------------------------------------
# Read replica / addressing API scenarios (DTA-READ-REP / DTA-SET-ADDR)
# ---------------------------------------------------------------------------


@pytest.mark.api
@pytest.mark.scenario("S-READ-4PORT-SAME")
async def test_api_read_4port_same_set_replicas_agree(env):
    """All four read ports return the same 4-way codewords for one set."""
    tag = 0x123456789
    await _write(env, 0x5A, 0xF, tag)
    responses = await env.read_many(
        [ReadRequest(port=port, idx=0x5A) for port in range(4)]
    )
    assert set(responses) == {0, 1, 2, 3}
    expected = _codeword(tag)
    for port, response in responses.items():
        assert response.idx == 0x5A
        assert response.codewords == expected
    await env.finish(observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-READ-4PORT-DIFFSET")
async def test_api_read_4port_different_sets(env):
    """Simultaneous reads of different sets return each port's own set."""
    sets = [0, 1, 127, 128]
    tags = [0x10101, 0x20202, 0x30303, 0x40404]
    for idx, tag in zip(sets, tags):
        await _write(env, idx, 0xF, tag)
    responses = await env.read_many(
        [ReadRequest(port=port, idx=idx) for port, idx in enumerate(sets)]
    )
    for port, (idx, tag) in enumerate(zip(sets, tags)):
        assert responses[port].idx == idx
        assert responses[port].codewords == _codeword(tag)
    reordered = [128, 0, 1, 127]
    responses = await env.read_many(
        [ReadRequest(port=port, idx=idx) for port, idx in enumerate(reordered)]
    )
    expected_by_set = {idx: _codeword(tag) for idx, tag in zip(sets, tags)}
    for port, idx in enumerate(reordered):
        assert responses[port].idx == idx
        assert responses[port].codewords == expected_by_set[idx]
    await env.finish(observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-READ-NO-SIDE-EFFECT")
async def test_api_read_repeats_do_not_change_storage(env):
    """Repeated and multi-port reads leave all sets unchanged."""
    tag_a = 0xABCDEF012
    tag_b = 0x55AA55AA5
    await _write(env, 0x42, 0xF, tag_a)
    await _write(env, 0x43, 0xF, tag_b)
    expected_a = _codeword(tag_a)
    expected_b = _codeword(tag_b)
    for _ in range(2):
        responses = await env.read_many(
            [ReadRequest(port=port, idx=0x42) for port in range(4)]
        )
        for response in responses.values():
            assert response.codewords == expected_a
    response_b = await _read(env, 0, 0x43)
    assert response_b.codewords == expected_b
    response_a = await _read(env, 2, 0x42)
    assert response_a.codewords == expected_a
    neighbour = await _read(env, 1, 0x44)
    assert neighbour.codewords == (0, 0, 0, 0)
    await env.finish(observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-SET-BOUNDARY")
async def test_api_set_boundary_addressing_is_isolated(env):
    """Boundary sets 0/1/127/128/254/255 address independently."""
    targets = [0, 1, 127, 128, 254, 255]
    controls = {
        0: [1, 255],
        1: [0, 127],
        127: [126, 128],
        128: [127, 129],
        254: [253, 255],
        255: [0, 254],
    }
    expected = {}
    for number, idx in enumerate(targets):
        tag = 0x100000 + number
        await _write(env, idx, 0xF, tag)
        expected[idx] = _codeword(tag)
        read_sets = [idx] + controls[idx]
        responses = await env.read_many(
            [
                ReadRequest(port=port, idx=read_idx)
                for port, read_idx in enumerate(read_sets)
            ]
        )
        for port, read_idx in enumerate(read_sets):
            assert responses[port].idx == read_idx
            assert responses[port].codewords == expected.get(
                read_idx, (0, 0, 0, 0)
            )
    await env.finish(observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-SET-ISOLATION")
async def test_api_set_isolation_other_sets_unchanged(env):
    """Writing one set leaves unrelated sets at their previous values."""
    tag_a = 0x111111111
    tag_b = 0x222222222
    await _write(env, 128, 0xF, tag_a)
    responses = await env.read_many(
        [
            ReadRequest(port=0, idx=0),
            ReadRequest(port=1, idx=127),
            ReadRequest(port=2, idx=129),
            ReadRequest(port=3, idx=255),
        ]
    )
    for response in responses.values():
        assert response.codewords == (0, 0, 0, 0)
    await _write(env, 255, 0xF, tag_b)
    responses = await env.read_many(
        [
            ReadRequest(port=0, idx=0),
            ReadRequest(port=1, idx=254),
            ReadRequest(port=2, idx=128),
            ReadRequest(port=3, idx=129),
        ]
    )
    assert responses[0].codewords == (0, 0, 0, 0)
    assert responses[1].codewords == (0, 0, 0, 0)
    assert responses[2].codewords == _codeword(tag_a)
    assert responses[3].codewords == (0, 0, 0, 0)
    await env.finish(observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-SET-UNIQUE-256")
async def test_api_set_unique_256_full_address_space(env):
    """All 256 sets hold unique values and read back without aliasing."""
    tags = [((idx << 20) ^ (idx << 8) ^ idx) for idx in range(256)]
    for idx, tag in enumerate(tags):
        await _write(env, idx, 0xF, tag)
    seen = set()
    for base in range(0, 256, 4):
        requests = [
            ReadRequest(port=port, idx=base + port) for port in range(4)
        ]
        responses = await env.read_many(requests)
        for port in range(4):
            idx = base + port
            assert responses[port].idx == idx
            assert responses[port].codewords == _codeword(tags[idx])
            seen.add(idx)
    assert seen == set(range(256))
    await env.finish(observe_cycles=1)


# ---------------------------------------------------------------------------
# Way-mask and write-visibility API scenarios (DTA-WAY-MASK / DTA-WAR-VIS)
# ---------------------------------------------------------------------------


async def _preload_four_ways(env, idx: int) -> list[int]:
    tags = [0x1001, 0x2002, 0x3003, 0x4004]
    ways = []
    for bit, tag in zip((0x1, 0x2, 0x4, 0x8), tags):
        await _write(env, idx, bit, tag)
        ways.append(encode_tag(tag))
    return ways


@pytest.mark.api
@pytest.mark.scenario("S-WAY-MASK-SINGLE")
async def test_api_way_mask_single_updates_only_selected_way(env):
    """Each single-bit way_en updates only its mapped way."""
    idx = 0x40
    ways = await _preload_four_ways(env, idx)
    for number, mask in enumerate((0x1, 0x2, 0x4, 0x8)):
        tag = 0x5000 + number
        await _write(env, idx, mask, tag)
        expected = encode_tag(tag)
        for way in range(4):
            if mask & (1 << way):
                ways[way] = expected
        response = await _read(env, 0, idx)
        assert response.codewords == tuple(ways)
    await env.finish(observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-WAY-MASK-DOUBLE")
async def test_api_way_mask_double_updates_and_preserves(env):
    """All six two-way masks update exactly the selected pair."""
    idx = 0x41
    ways = await _preload_four_ways(env, idx)
    for number, mask in enumerate((0x3, 0x5, 0x9, 0x6, 0xA, 0xC)):
        tag = 0x6000 + number
        await _write(env, idx, mask, tag)
        expected = encode_tag(tag)
        for way in range(4):
            if mask & (1 << way):
                ways[way] = expected
        response = await _read(env, 1, idx)
        assert response.codewords == tuple(ways)
    await env.finish(observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-WAY-MASK-TRIPLE")
async def test_api_way_mask_triple_updates_and_preserves(env):
    """All four three-way masks update exactly the selected three ways."""
    idx = 0x42
    ways = await _preload_four_ways(env, idx)
    for number, mask in enumerate((0x7, 0xB, 0xD, 0xE)):
        tag = 0x7000 + number
        await _write(env, idx, mask, tag)
        expected = encode_tag(tag)
        for way in range(4):
            if mask & (1 << way):
                ways[way] = expected
        response = await _read(env, 2, idx)
        assert response.codewords == tuple(ways)
    await env.finish(observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-WAY-MASK-ALL")
async def test_api_way_mask_all_updates_four_ways(env):
    """way_en=1111 updates all four ways."""
    idx = 0x43
    await _preload_four_ways(env, idx)
    tag = 0x8888
    await _write(env, idx, 0xF, tag)
    response = await _read(env, 3, idx)
    assert response.codewords == _codeword(tag)
    await env.finish(observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-WAY-MASK-ZERO")
async def test_api_way_mask_zero_blocks_read_and_preserves_storage(env):
    """way_en=0000 occupies the write port but changes no way."""
    idx = 0x44
    ways = await _preload_four_ways(env, idx)
    checked = await env.step(
        write=WriteRequest(idx=idx, way_en=0, tag=0xBAD),
        read_requests=[ReadRequest(port=0, idx=idx)],
    )
    assert checked.snapshot.ready == 0
    assert checked.write_committed is True
    assert checked.accepted_reads == ()
    assert checked.read_responses == ()
    idle = await env.step()
    assert idle.read_responses == ()
    response = await _read(env, 0, idx)
    assert response.codewords == tuple(ways)
    await env.finish(observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-WAR-4PORT-VIS")
async def test_api_write_then_4port_read_visibility(env):
    """A committed write is visible to all four read ports."""
    idx = 0x50
    tag = 0x9999
    await _write(env, idx, 0xF, tag)
    responses = await env.read_many(
        [ReadRequest(port=port, idx=idx) for port in range(4)]
    )
    for response in responses.values():
        assert response.codewords == _codeword(tag)
    partial_tag = 0xAAAA
    await _write(env, idx, 0x5, partial_tag)
    partial = encode_tag(partial_tag)
    full = encode_tag(tag)
    expected = (partial, full, partial, full)
    responses = await env.read_many(
        [ReadRequest(port=port, idx=idx) for port in range(4)]
    )
    for response in responses.values():
        assert response.codewords == expected
    await env.finish(observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-WAR-CONSECUTIVE-PARTIAL")
async def test_api_consecutive_partial_writes_preserve_per_way(env):
    """Sequential partial writes keep the latest value per way."""
    idx = 0x51
    tag_a = 0x111
    tag_b = 0x222
    tag_c = 0x333
    await _write(env, idx, 0x1, tag_a)
    response = await _read(env, 3, idx)
    assert response.codewords == (encode_tag(tag_a), 0, 0, 0)
    await _write(env, idx, 0x4, tag_b)
    response = await _read(env, 2, idx)
    assert response.codewords == (
        encode_tag(tag_a),
        0,
        encode_tag(tag_b),
        0,
    )
    await _write(env, idx, 0xA, tag_c)
    response = await _read(env, 1, idx)
    assert response.codewords == (
        encode_tag(tag_a),
        encode_tag(tag_c),
        encode_tag(tag_b),
        encode_tag(tag_c),
    )
    await env.finish(observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-WAR-OVERWRITE-SAME-WAY")
async def test_api_overwrite_same_way_last_writer_wins(env):
    """Overwriting the same way returns the most recent codeword."""
    idx = 0x52
    tag_a = 0x444
    tag_b = 0x555
    await _write(env, idx, 0x2, tag_a)
    response = await _read(env, 0, idx)
    assert response.codewords == (0, encode_tag(tag_a), 0, 0)
    await _write(env, idx, 0x2, tag_b)
    response = await _read(env, 0, idx)
    assert response.codewords == (0, encode_tag(tag_b), 0, 0)
    await env.finish(observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-WAR-WRITE-READ-TURNAROUND")
async def test_api_write_read_turnaround_next_cycle(env):
    """The cycle immediately after a write is accepted and reads new data."""
    idx = 0x53
    tag = 0x666
    write_cycle = await env.step(
        write=WriteRequest(idx=idx, way_en=0xF, tag=tag)
    )
    assert write_cycle.snapshot.ready == 0
    assert write_cycle.write_committed is True
    read_cycle = await env.step(read_requests=[ReadRequest(port=3, idx=idx)])
    assert read_cycle.snapshot.ready == 1
    assert read_cycle.accepted_reads == (ReadRequest(port=3, idx=idx),)
    assert read_cycle.read_responses == ()
    response_cycle = await env.step()
    assert len(response_cycle.read_responses) == 1
    response = response_cycle.read_responses[0]
    assert response.port == 3
    assert response.idx == idx
    assert response.codewords == _codeword(tag)
    await env.finish(observe_cycles=1)


# ---------------------------------------------------------------------------
# Read/write mutex API scenarios (DTA-RW-MUTEX)
# ---------------------------------------------------------------------------


@pytest.mark.api
@pytest.mark.scenario("S-MUTEX-READ-ONLY")
async def test_api_read_only_back_to_back_reads(env):
    """Back-to-back read cycles are accepted and return next-edge data."""
    idx = 0x60
    tag = 0x777
    await _write(env, idx, 0xF, tag)
    expected = _codeword(tag)
    first = await env.step(read_requests=[ReadRequest(port=0, idx=idx)])
    assert first.snapshot.ready == 1
    assert first.accepted_reads == (ReadRequest(port=0, idx=idx),)
    assert first.read_responses == ()
    second = await env.step(read_requests=[ReadRequest(port=1, idx=idx)])
    assert second.snapshot.ready == 1
    assert second.accepted_reads == (ReadRequest(port=1, idx=idx),)
    assert len(second.read_responses) == 1
    assert second.read_responses[0].port == 0
    assert second.read_responses[0].codewords == expected
    third = await env.step()
    assert len(third.read_responses) == 1
    assert third.read_responses[0].port == 1
    assert third.read_responses[0].codewords == expected
    quiet = await env.step()
    assert quiet.read_responses == ()
    await env.finish(observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-MUTEX-WRITE-ONLY")
async def test_api_write_only_blocks_ready_then_recovers(env):
    """A write-only cycle has ready=0 and the next idle cycle ready=1."""
    idx = 0x61
    tag = 0x888
    write_cycle = await env.step(
        write=WriteRequest(idx=idx, way_en=0xF, tag=tag)
    )
    assert write_cycle.snapshot.ready == 0
    assert write_cycle.write_committed is True
    idle_cycle = await env.step()
    assert idle_cycle.snapshot.ready == 1
    response = await _read(env, 0, idx)
    assert response.codewords == _codeword(tag)
    await env.finish(observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-MUTEX-SAME-CYCLE-RW")
async def test_api_same_cycle_read_write_rejects_read(env):
    """Same-cycle read and write rejects the read and commits the write."""
    same_idx = 0x62
    other_idx = 0x63
    tag0 = 0x900
    tag1 = 0xA00
    tag_new = 0xB00
    await _write(env, same_idx, 0xF, tag0)
    await _write(env, other_idx, 0xF, tag1)

    same_cycle = await env.step(
        write=WriteRequest(idx=same_idx, way_en=0xF, tag=tag_new),
        read_requests=[ReadRequest(port=0, idx=same_idx)],
    )
    assert same_cycle.snapshot.ready == 0
    assert same_cycle.write_committed is True
    assert same_cycle.accepted_reads == ()
    assert same_cycle.read_responses == ()
    quiet = await env.step()
    assert quiet.read_responses == ()
    response = await _read(env, 1, same_idx)
    assert response.codewords == _codeword(tag_new)

    other_cycle = await env.step(
        write=WriteRequest(idx=other_idx, way_en=0xF, tag=tag_new),
        read_requests=[ReadRequest(port=2, idx=same_idx)],
    )
    assert other_cycle.snapshot.ready == 0
    assert other_cycle.write_committed is True
    assert other_cycle.accepted_reads == ()
    assert other_cycle.read_responses == ()
    quiet = await env.step()
    assert quiet.read_responses == ()
    response = await _read(env, 3, other_idx)
    assert response.codewords == _codeword(tag_new)
    response = await _read(env, 0, same_idx)
    assert response.codewords == _codeword(tag_new)
    await env.finish(observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-MUTEX-WRITE-HOLD-LEVEL")
async def test_api_write_hold_level_keeps_ready_low(env):
    """Held write_valid blocks ready and rejects reads on every cycle."""
    idx = 0x64
    tags = [0xC01, 0xC02, 0xC03]
    for tag in tags:
        checked = await env.step(
            write=WriteRequest(idx=idx, way_en=0xF, tag=tag),
            read_requests=[ReadRequest(port=0, idx=idx)],
        )
        assert checked.snapshot.ready == 0
        assert checked.write_committed is True
        assert checked.accepted_reads == ()
        assert checked.read_responses == ()
    idle_cycle = await env.step()
    assert idle_cycle.snapshot.ready == 1
    assert idle_cycle.read_responses == ()
    response = await _read(env, 0, idx)
    assert response.codewords == _codeword(tags[-1])
    await env.finish(observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-MUTEX-ZERO-MASK-BLOCK")
async def test_api_zero_mask_write_still_blocks_read(env):
    """way_en=0 write cycle rejects a same-cycle read and preserves data."""
    idx = 0x65
    tag = 0xD00
    await _write(env, idx, 0xF, tag)
    checked = await env.step(
        write=WriteRequest(idx=idx, way_en=0, tag=0xEEE),
        read_requests=[ReadRequest(port=1, idx=idx)],
    )
    assert checked.snapshot.ready == 0
    assert checked.write_committed is True
    assert checked.accepted_reads == ()
    assert checked.read_responses == ()
    quiet = await env.step()
    assert quiet.read_responses == ()
    response = await _read(env, 1, idx)
    assert response.codewords == _codeword(tag)
    await env.finish(observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-MUTEX-SCAN-BLOCK")
async def test_api_scan_phase_blocks_read_then_accepts(env):
    """Scan phase rejects reads; after scan a read is accepted and returns zero."""
    await env.step(reset=True)
    during_scan = await env.step(
        read_requests=[ReadRequest(port=0, idx=0x20)]
    )
    assert during_scan.snapshot.ready == 0
    assert during_scan.accepted_reads == ()
    await env.idle(255)
    ready_cycle = await env.step()
    assert ready_cycle.snapshot.ready == 1
    response = await _read(env, 0, 0x20)
    assert response.codewords == (0, 0, 0, 0)
    await env.finish(observe_cycles=1)


# ---------------------------------------------------------------------------
# ECC API scenarios (DTA-ECC)
# ---------------------------------------------------------------------------


@pytest.mark.api
@pytest.mark.scenario("S-ECC-ZERO-TAG")
async def test_api_ecc_zero_tag_codeword_is_zero(env):
    """tag=0 encodes to an all-zero codeword on full and partial masks."""
    idx_full = 0x70
    await _write(env, idx_full, 0xF, 0x12345)
    await _write(env, idx_full, 0xF, 0)
    response = await _read(env, 0, idx_full)
    assert response.codewords == (0, 0, 0, 0)

    idx_partial = 0x71
    tag = 0x6789
    await _write(env, idx_partial, 0xF, tag)
    await _write(env, idx_partial, 0x2, 0)
    response = await _read(env, 1, idx_partial)
    expected = encode_tag(tag)
    assert response.codewords == (expected, 0, expected, expected)
    await env.finish(observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-ECC-SINGLE-BIT")
async def test_api_ecc_all_single_bit_tags(env):
    """All 36 single-bit tags match the linear formula with nonzero ECC."""
    for bit in range(36):
        await _write(env, bit, 0xF, 1 << bit)
    for bit in range(36):
        response = await _read(env, bit % 4, bit)
        expected = encode_tag(1 << bit)
        assert response.codewords == (expected, expected, expected, expected)
        assert (expected >> 36) != 0
    await env.finish(observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-ECC-MULTI-BIT")
async def test_api_ecc_multi_bit_patterns(env):
    """Dense, alternating, sparse and fixed-random tags match the formula."""
    tags = [
        0xFFFFFFFFF,
        0xAAAAAAAAA,
        0x555555555,
        0x000000001,
        0xFFFF0000F,
        0xFFFFFF0FF,
        0x123456789,
        0x9ABCDEF01,
    ]
    for offset, tag in enumerate(tags):
        await _write(env, 0x80 + offset, 0xF, tag)
    codewords = set()
    for offset, tag in enumerate(tags):
        response = await _read(env, offset % 4, 0x80 + offset)
        expected = encode_tag(tag)
        assert response.codewords == (expected, expected, expected, expected)
        codewords.add(expected)
    assert len(codewords) == len(tags)
    await env.finish(observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-ECC-LINEARITY")
async def test_api_ecc_linearity_property(env):
    """codeword(a^b) equals codeword(a) XOR codeword(b)."""
    a = 0x123456789
    b = 0x0F0F0F0F0
    await _write(env, 0x90, 0xF, a)
    await _write(env, 0x91, 0xF, b)
    await _write(env, 0x92, 0xF, a ^ b)
    ca = (await _read(env, 0, 0x90)).codewords[0]
    cb = (await _read(env, 1, 0x91)).codewords[0]
    cab = (await _read(env, 2, 0x92)).codewords[0]
    assert ca == encode_tag(a)
    assert cb == encode_tag(b)
    assert cab == encode_tag(a ^ b)
    assert cab == (ca ^ cb)
    await env.finish(observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-ECC-LOCATION-INVARIANT")
async def test_api_ecc_codeword_location_invariant(env):
    """The same tag yields the same codeword across sets, ways and ports."""
    tag = 0xABCDE1234
    expected = encode_tag(tag)
    for idx in (0xA0, 0xA1, 0xA2):
        await _write(env, idx, 0xF, tag)
    responses = await env.read_many(
        [
            ReadRequest(port=0, idx=0xA0),
            ReadRequest(port=1, idx=0xA1),
            ReadRequest(port=2, idx=0xA2),
            ReadRequest(port=3, idx=0xA0),
        ]
    )
    for response in responses.values():
        assert response.codewords == (expected, expected, expected, expected)
    await _write(env, 0xA3, 0x1, tag)
    response = await _read(env, 3, 0xA3)
    assert response.codewords == (expected, 0, 0, 0)
    await _write(env, 0xA4, 0x8, tag)
    response = await _read(env, 2, 0xA4)
    assert response.codewords == (0, 0, 0, expected)
    await env.finish(observe_cycles=1)


# ---------------------------------------------------------------------------
# MBIST/DFT API scenarios (DTA-MBIST)
# ---------------------------------------------------------------------------


@pytest.mark.api
@pytest.mark.scenario("S-MBIST-ACK-TIMING")
async def test_api_mbist_ack_timing_all_legal_arrays(env):
    """Each legal array ID produces a single-cycle ack on the next edge."""
    for array in range(0x20, 0x28):
        request = MbistRequest(
            array=array,
            all=False,
            writeen=False,
            readen=False,
            be=0,
            addr=0,
            addr_rd=0,
            indata=0,
        )
        receipt = await env.mbist(request)
        assert receipt.captured is True
        ack_cycle = await env.step()
        assert ack_cycle.expectation.ack == 1
        assert ack_cycle.snapshot.mbist_ack == 1
        after_ack = await env.step()
        assert after_ack.expectation.ack == 0
        assert after_ack.snapshot.mbist_ack == 0
    await env.finish(observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-MBIST-WRITE-READ-RAW")
async def test_api_mbist_write_read_raw_all_arrays(env):
    """DFT write/read bypasses ECC and preserves the raw 86-bit row."""
    for offset, array in enumerate(range(0x20, 0x28)):
        idx = 0x20 + offset
        low = (0x1555555555 + offset * 0x202020202) & CODEWORD_MASK
        high = (0x2AAAAAAAAA + offset * 0x101010101) & CODEWORD_MASK
        row = _row(low, high)
        await _mbist_write(env, array, idx, row)
        result = await _mbist_read(env, array, idx)
        assert result.snapshot.mbist_outdata == row
        assert result.expectation.outdata == row
        port = offset // 2
        response = await _read(env, port, idx)
        if offset % 2 == 0:
            expected = (low, high, 0, 0)
        else:
            expected = (0, 0, low, high)
        assert response.codewords == expected
    await env.finish(observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-MBIST-BE-MASK")
async def test_api_mbist_be_mask_partial_raw_write(env):
    """be[0] updates low 43 bits, be[1] high 43 bits, unset bits persist."""
    array = 0x20
    idx = 0x30
    base_low = 0x1111111111
    base_high = 0x2222222222
    base = _row(base_low, base_high)
    await _mbist_write(env, array, idx, base, be=3)
    current_low, current_high = _row_parts(base)
    cases = [
        (0, _row(0x3333333333, 0x4444444444)),
        (1, _row(0x5555555555, 0x6666666666)),
        (2, _row(0x7777777777, 0x8888888888)),
        (3, _row(0x9999999999, 0xAAAAAAAAAA)),
    ]
    for be, new_row in cases:
        await _mbist_write(env, array, idx, new_row, be=be)
        new_low, new_high = _row_parts(new_row)
        if be & 1:
            current_low = new_low
        if be & 2:
            current_high = new_high
        expected_row = _row(current_low, current_high)
        result = await _mbist_read(env, array, idx)
        assert result.snapshot.mbist_outdata == expected_row
    await env.finish(observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-MBIST-UNSELECTED-BANK")
async def test_api_mbist_selective_write_leaves_other_banks(env):
    """A selective DFT write updates only its selected bank."""
    idx = 0x40
    tag = 0x1234
    codeword = encode_tag(tag)
    await _write(env, idx, 0xF, tag)
    low = 0x123456789A & CODEWORD_MASK
    high = 0x0FEDCBA987 & CODEWORD_MASK
    row = _row(low, high)
    await _mbist_write(env, 0x22, idx, row, be=3)
    responses = await env.read_many(
        [ReadRequest(port=port, idx=idx) for port in range(4)]
    )
    assert responses[0].codewords == (codeword, codeword, codeword, codeword)
    assert responses[1].codewords == (low, high, codeword, codeword)
    assert responses[2].codewords == (codeword, codeword, codeword, codeword)
    assert responses[3].codewords == (codeword, codeword, codeword, codeword)
    await env.finish(observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-MBIST-ALL-BROADCAST")
async def test_api_mbist_all_broadcast_writes_all_banks(env):
    """all=1 broadcasts raw writes to all banks; outdata still selects array."""
    idx = 0x41
    low = 0x0ABCDEF012 & CODEWORD_MASK
    high = 0x1FEDCBA987 & CODEWORD_MASK
    row = _row(low, high)
    await _mbist_write(env, 0x20, idx, row, be=3, all_=True)
    responses = await env.read_many(
        [ReadRequest(port=port, idx=idx) for port in range(4)]
    )
    for response in responses.values():
        assert response.codewords == (low, high, low, high)
    result = await _mbist_read(env, 0x23, idx, all_=True)
    assert result.snapshot.mbist_outdata == row

    control_idx = 0x42
    control_low = 0x0011223344
    control_high = 0x0055667788
    control_row = _row(control_low, control_high)
    await _mbist_write(env, 0x20, control_idx, control_row, be=3, all_=False)
    responses = await env.read_many(
        [ReadRequest(port=port, idx=control_idx) for port in range(4)]
    )
    assert responses[0].codewords == (control_low, control_high, 0, 0)
    for port in (1, 2, 3):
        assert responses[port].codewords == (0, 0, 0, 0)
    await env.finish(observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-MBIST-OUTDATA-SELECT")
async def test_api_mbist_outdata_selects_only_selected_bank(env):
    """outdata returns only the arrayReg-selected bank's raw row."""
    idx = 0x43
    rows = []
    for bank in range(8):
        low = (0x0101010101 * (bank + 1)) & CODEWORD_MASK
        high = (0x1010101010 * (bank + 1)) & CODEWORD_MASK
        row = _row(low, high)
        rows.append(row)
        await _mbist_write(env, 0x20 + bank, idx, row, be=3)
    for bank, array in enumerate(range(0x20, 0x28)):
        result = await _mbist_read(env, array, idx)
        assert result.snapshot.mbist_outdata == rows[bank]
    selected = await _mbist_read(env, 0x23, idx, all_=True)
    assert selected.snapshot.mbist_outdata == rows[3]
    await env.finish(observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-MBIST-ADDR-PATH")
async def test_api_mbist_addr_path_characterization(env):
    """Characterization: RTL uses addr_rd[7:0] and ignores addr/bit8."""
    idx_effective = 0x02
    low = 0x123456789A & CODEWORD_MASK
    high = 0x0FEDCBA987 & CODEWORD_MASK
    row = _row(low, high)
    await _mbist_write(
        env, 0x20, 0, row, be=3, addr=0x001, addr_rd=0x102
    )
    response = await _read(env, 0, idx_effective)
    assert response.codewords == (low, high, 0, 0)
    response = await _read(env, 0, 0x01)
    assert response.codewords == (0, 0, 0, 0)
    await env.finish(observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-MBIST-READ-LATENCY")
async def test_api_mbist_read_latency_characterization(env):
    """Characterization records ack at edge+1 and outdata at edge+3."""
    idx = 0x44
    low = 0x0DEADBEEF1 & CODEWORD_MASK
    high = 0x1CAFEBABE2 & CODEWORD_MASK
    row = _row(low, high)
    await _mbist_write(env, 0x20, idx, row, be=3)
    request = MbistRequest(
        array=0x20,
        all=False,
        writeen=False,
        readen=True,
        be=0,
        addr=idx,
        addr_rd=idx,
        indata=0,
    )
    receipt = await env.mbist(request)
    assert receipt.captured is True
    ack = await env.step()
    assert ack.expectation.ack == 1
    assert ack.expectation.outdata_valid is False
    wait = await env.step()
    assert wait.expectation.ack == 0
    assert wait.expectation.outdata_valid is False
    result = await env.step()
    assert result.expectation.outdata_valid is True
    assert result.snapshot.mbist_outdata == row
    await env.finish(observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-MBIST-VIS-CROSSPORT")
async def test_api_mbist_single_bank_visibility_characterization(env):
    """Characterization: selective DFT write is visible only on its port."""
    idx = 0x45
    tag = 0x4321
    codeword = encode_tag(tag)
    await _write(env, idx, 0xF, tag)
    low = 0x0AA55AA55A & CODEWORD_MASK
    high = 0x155AA55AA5 & CODEWORD_MASK
    row = _row(low, high)
    await _mbist_write(env, 0x27, idx, row, be=3)
    responses = await env.read_many(
        [ReadRequest(port=port, idx=idx) for port in range(4)]
    )
    for port in (0, 1, 2):
        assert responses[port].codewords == (
            codeword,
            codeword,
            codeword,
            codeword,
        )
    assert responses[3].codewords == (codeword, codeword, low, high)
    await env.finish(observe_cycles=1)
