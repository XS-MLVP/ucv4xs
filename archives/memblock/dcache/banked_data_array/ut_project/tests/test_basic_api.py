"""Real native-DUT basic transaction API functional tests for BankedDataArray.

Each node drives the implemented transaction API against the compiled native DUT,
checks actual acceptance, the first contract response snapshot produced by the
single checker consumer, settlement through `env.finish()`, and associates the
run with an existing active scenario from the verification specification.

No test drives or polls physical pins directly; expected values come from the
independent row/timing/conflict models in `model.py`/historical write inputs.
"""

from __future__ import annotations

import pytest

from transactions import (
    ReadlineControl,
    ReadlineRequest,
    ReadRequest,
    WriteRequest,
    low_addr,
    way_en_for,
)


def _read_req(
    port: int,
    *,
    set_index: int,
    base: int,
    way: int,
    bank_mask: int,
    byte_sel: int = 0,
    lqidx_flag: int = 0,
    lqidx_value: int = 0,
) -> ReadRequest:
    """Build a legal low-address read request for a chosen bank window base."""
    addr = low_addr(set_index, byte_sel) | ((base // 8) << 4)
    return ReadRequest(
        port=port,
        addr=addr,
        addr_dup=addr,
        way_en=way_en_for(way),
        bank_mask=bank_mask,
        lqidx_flag=lqidx_flag,
        lqidx_value=lqidx_value,
    )


@pytest.mark.api
@pytest.mark.scenario("S-WRITE-INDEP-ISOLATION")
async def test_api_write_read_isolation(env):
    await env.idle(1)

    out = await env.write(WriteRequest.single_bank(0, low_addr(0), 0, 0x1111))
    assert out.valid is True
    assert out.committed is True
    assert out.selected_banks == (0,)
    await env.write(WriteRequest.single_bank(0, low_addr(0), 1, 0x2222))
    await env.write(WriteRequest.single_bank(1, low_addr(1), 0, 0x3333))
    await env.write(WriteRequest.single_bank(0, low_addr(0), 0, 0xA5A5))

    r0 = await env.read(
        _read_req(0, set_index=0, base=0, way=0, bank_mask=1 << 0)
    )
    assert r0.accepted == (True, False, False)
    assert r0.response_waited is True
    resp0 = env.read_response(0)
    assert resp0 is not None
    assert resp0.port == 0
    assert resp0.slots[0] == 0xA5A5

    r1 = await env.read(
        _read_req(1, set_index=0, base=0, way=1, bank_mask=1 << 0)
    )
    assert r1.accepted == (False, True, False)
    resp1 = env.read_response(1)
    assert resp1 is not None
    assert resp1.slots[0] == 0x2222

    r2 = await env.read(
        _read_req(2, set_index=1, base=0, way=0, bank_mask=1 << 1)
    )
    assert r2.accepted == (False, False, True)
    resp2 = env.read_response(2)
    assert resp2 is not None
    assert resp2.slots[1] == 0x3333

    await env.finish()
    counts = env.checker.counts
    assert counts["write_commits"] >= 4
    assert counts["read_accepts"] == 3
    assert counts["read_slots_compared"] >= 3


@pytest.mark.api
@pytest.mark.scenario("S-WRITE-GATE-COMBINED")
async def test_api_write_gate_combined(env):
    await env.idle(1)

    prime_multi = WriteRequest.multi_bank(
        {
            0: (low_addr(2), 0, 0x1010),
            1: (low_addr(2), 0, 0x2020),
            2: (low_addr(2), 0, 0x3030),
        }
    )
    out_prime = await env.write(prime_multi)
    assert out_prime.selected_banks == (0, 1, 2)
    await env.write(WriteRequest.single_bank(0, low_addr(2), 1, 0x1212))

    # write_dup_i_valid=0 must block update even though wmask selects bank 0.
    gate_dup = WriteRequest.multi_bank(
        {0: (low_addr(2), 0, 0xDEAD)}, wmask=1 << 0, dup_valid=0
    )
    out_gate_dup = await env.write(gate_dup)
    assert out_gate_dup.selected_banks == ()

    # wmask=0 must block update even though dup_valid selects bank 0.
    gate_wmask = WriteRequest.multi_bank(
        {0: (low_addr(2), 0, 0xBEEF)}, wmask=0, dup_valid=1 << 0
    )
    out_gate_wmask = await env.write(gate_wmask)
    assert out_gate_wmask.selected_banks == ()

    # write valid=0 beat must not update bank 2.
    gate_valid = WriteRequest.multi_bank(
        {2: (low_addr(2), 0, 0xF00D)}, valid=False
    )
    out_gate_valid = await env.write(gate_valid)
    assert out_gate_valid.valid is False
    assert out_gate_valid.selected_banks == ()

    # way_en selects way 1 while way 0 keeps its value.
    out_way = await env.write(
        WriteRequest.multi_bank(
            {0: (low_addr(2), 1, 0xCCCC)}, wmask=1 << 0, dup_valid=1 << 0
        )
    )
    assert out_way.selected_banks == (0,)

    # Selected single-bank write updates way 0 bank 0.
    out_sel = await env.write(WriteRequest.single_bank(0, low_addr(2), 0, 0x7777))
    assert out_sel.selected_banks == (0,)

    r0 = await env.read(
        _read_req(
            0,
            set_index=2,
            base=0,
            way=0,
            bank_mask=(1 << 0) | (1 << 1) | (1 << 2),
        )
    )
    assert r0.accepted == (True, False, False)
    resp0 = env.read_response(0)
    assert resp0 is not None
    assert resp0.slots[0] == 0x7777
    assert resp0.slots[1] == 0x2020
    assert resp0.slots[2] == 0x3030

    r1 = await env.read(
        _read_req(1, set_index=2, base=0, way=1, bank_mask=1 << 0)
    )
    assert r1.accepted == (False, True, False)
    resp1 = env.read_response(1)
    assert resp1 is not None
    assert resp1.slots[0] == 0xCCCC

    await env.finish()
    counts = env.checker.counts
    assert counts["read_slots_compared"] >= 4
    assert counts["write_commits"] >= 5


@pytest.mark.api
@pytest.mark.scenario("S-WRITE-GATE-COMBINED")
async def test_api_write_gate_mask_cross(env):
    """Complete the C-WRITE-GATE cross: wmask class x dup valid class x target.

    Legal stimulus: low-address set 13, aligned write_dup valid with main write
    valid, single-hot way_en for every bank addressed by wmask; wmask classes
    none/all/single/contiguous/noncontiguous; dup valid classes none/single/multi;
    valid=1 and valid=0 beats.  Every wmask=none beat uses bank 0 as the explicit
    non-written probe.  Independent expected (O-ROW): only rows selected by
    valid & wmask[i] & dup_valid[i] & way_en[i] update; readback checks the
    committed value or the unchanged baseline.
    Completion: all gate combinations exercised with real post-beat read
    comparisons; finish settles.
    """
    await env.idle(1)
    addr = low_addr(13)

    # Baseline rows used by the readback controls.
    await env.write(WriteRequest.single_bank(0, addr, 0, 0xB000))
    await env.write(WriteRequest.single_bank(1, addr, 0, 0xB001))
    await env.write(WriteRequest.single_bank(2, addr, 0, 0xB002))

    async def readback(bank: int, way: int, expected: int) -> None:
        base = (bank // 8) * 8
        slot = bank - base
        out = await env.read(
            _read_req(
                0,
                set_index=13,
                base=base,
                way=way,
                bank_mask=1 << bank,
            )
        )
        assert out.accepted == (True, False, False)
        resp = env.read_response(0)
        assert resp is not None
        assert resp.slots[slot] == expected

    # --- wmask class none (bank 0 is the non-written probe) ---
    single0 = {0: (addr, 0, 0xE000)}
    for dup_valid in (
        0,
        1 << 0,
        1 << 1,
        (1 << 0) | (1 << 1),
        (1 << 1) | (1 << 2),
    ):
        await env.write(
            WriteRequest.multi_bank(
                single0, wmask=0, dup_valid=dup_valid
            )
        )
        await readback(0, 0, 0xB000)

    # --- wmask class all ---
    all_entries = {
        bank: (addr, 0, 0x1000 | bank) for bank in range(32)
    }
    await env.write(
        WriteRequest.multi_bank(all_entries, wmask=0xFFFFFFFF, dup_valid=0)
    )
    await readback(0, 0, 0xB000)
    await readback(1, 0, 0xB001)

    await env.write(
        WriteRequest.multi_bank(
            all_entries, wmask=0xFFFFFFFF, dup_valid=1 << 0
        )
    )
    await readback(0, 0, 0x1000)
    await readback(1, 0, 0xB001)

    await env.write(
        WriteRequest.multi_bank(
            all_entries, wmask=0xFFFFFFFF, dup_valid=(1 << 0) | (1 << 1)
        )
    )
    await readback(0, 0, 0x1000)
    await readback(1, 0, 0x1001)
    await readback(2, 0, 0xB002)

    # --- wmask class single (bank 0) ---
    single_entries = {0: (addr, 0, 0x2000)}
    await env.write(
        WriteRequest.multi_bank(
            single_entries, wmask=1 << 0, dup_valid=0
        )
    )
    await readback(0, 0, 0x1000)

    await env.write(
        WriteRequest.multi_bank(
            single_entries, wmask=1 << 0, dup_valid=1 << 0
        )
    )
    await readback(0, 0, 0x2000)

    await env.write(
        WriteRequest.multi_bank(
            single_entries, wmask=1 << 0, dup_valid=1 << 1
        )
    )
    await readback(0, 0, 0x2000)

    await env.write(
        WriteRequest.multi_bank(
            single_entries, wmask=1 << 0, dup_valid=(1 << 0) | (1 << 1)
        )
    )
    await readback(0, 0, 0x2000)

    await env.write(
        WriteRequest.multi_bank(
            single_entries, wmask=1 << 0, dup_valid=(1 << 1) | (1 << 2)
        )
    )
    await readback(0, 0, 0x2000)

    # --- wmask class contiguous (banks 0..3) ---
    contig_entries = {
        bank: (addr, 0, 0x3000 | bank) for bank in range(4)
    }
    await env.write(
        WriteRequest.multi_bank(
            contig_entries, wmask=0xF, dup_valid=0
        )
    )
    await readback(0, 0, 0x2000)
    await readback(2, 0, 0xB002)

    await env.write(
        WriteRequest.multi_bank(
            contig_entries, wmask=0xF, dup_valid=1 << 0
        )
    )
    await readback(0, 0, 0x3000)
    await readback(2, 0, 0xB002)

    await env.write(
        WriteRequest.multi_bank(
            contig_entries, wmask=0xF, dup_valid=(1 << 0) | (1 << 1)
        )
    )
    await readback(0, 0, 0x3000)
    await readback(1, 0, 0x3001)
    await readback(2, 0, 0xB002)

    # --- wmask class noncontiguous (banks 0 and 2) ---
    noncontig_entries = {
        0: (addr, 0, 0x4000),
        2: (addr, 0, 0x4002),
    }
    await env.write(
        WriteRequest.multi_bank(
            noncontig_entries, wmask=0x5, dup_valid=0
        )
    )
    await readback(0, 0, 0x3000)
    await readback(2, 0, 0xB002)

    await env.write(
        WriteRequest.multi_bank(
            noncontig_entries, wmask=0x5, dup_valid=1 << 0
        )
    )
    await readback(0, 0, 0x4000)
    await readback(2, 0, 0xB002)

    await env.write(
        WriteRequest.multi_bank(
            noncontig_entries, wmask=0x5, dup_valid=(1 << 0) | (1 << 1)
        )
    )
    await readback(0, 0, 0x4000)
    await readback(2, 0, 0xB002)

    # --- main write valid=0 beat with otherwise active controls ---
    out_valid_low = await env.write(
        WriteRequest.multi_bank(
            {0: (addr, 0, 0x5000)},
            wmask=1 << 0,
            dup_valid=1 << 0,
            valid=False,
        )
    )
    assert out_valid_low.valid is False
    assert out_valid_low.selected_banks == ()
    await readback(0, 0, 0x4000)

    await env.finish()
    counts = env.checker.counts
    assert counts["write_commits"] >= 1
    assert counts["read_slots_compared"] >= 20


@pytest.mark.api
@pytest.mark.scenario("S-WRITE-TIMING-COMMIT", "S-CONFLICT-WR-READ")
async def test_api_write_commit_blocks_overlap_read(env):
    await env.idle(1)
    await env.write(WriteRequest.single_bank(0, low_addr(3), 0, 0x1111))
    await env.write(WriteRequest.single_bank(1, low_addr(3), 0, 0x2222))

    old = await env.read(
        _read_req(0, set_index=3, base=0, way=0, bank_mask=1 << 0)
    )
    assert old.accepted == (True, False, False)
    assert env.read_response(0).slots[0] == 0x1111

    pending = await env.write(
        WriteRequest.single_bank(0, low_addr(3), 0, 0x4321), wait_commit=False
    )
    assert pending.valid is True
    assert pending.committed is False
    assert pending.selected_banks == (0,)

    # Next beat is blocked by the registered write mask (commit happens here).
    blocked = await env.read_cycle(
        [_read_req(0, set_index=3, base=0, way=0, bank_mask=1 << 0), None, None]
    )
    assert blocked == [False, False, False]

    after = await env.read(
        _read_req(0, set_index=3, base=0, way=0, bank_mask=1 << 0)
    )
    assert after.accepted == (True, False, False)
    assert env.read_response(0).slots[0] == 0x4321

    # Disjoint bank_mask is not blocked by the previous-beat write.
    pending2 = await env.write(
        WriteRequest.single_bank(0, low_addr(3), 0, 0x8888), wait_commit=False
    )
    assert pending2.committed is False
    disjoint = await env.read_cycle(
        [_read_req(0, set_index=3, base=0, way=0, bank_mask=1 << 1), None, None]
    )
    assert disjoint == [True, False, False]
    await env.idle(1)
    resp_disjoint = env.read_response(0)
    assert resp_disjoint is not None
    assert resp_disjoint.slots[1] == 0x2222

    # Same bank with a different set/way is still blocked (conservative mask).
    pending3 = await env.write(
        WriteRequest.single_bank(0, low_addr(3), 0, 0x9999), wait_commit=False
    )
    assert pending3.committed is False
    blocked_other = await env.read_cycle(
        [_read_req(0, set_index=8, base=0, way=1, bank_mask=1 << 0), None, None]
    )
    assert blocked_other == [False, False, False]

    final = await env.read(
        _read_req(0, set_index=3, base=0, way=0, bank_mask=1 << 0)
    )
    assert final.accepted == (True, False, False)
    assert env.read_response(0).slots[0] == 0x9999

    await env.finish()
    counts = env.checker.counts
    assert counts["write_commits"] >= 5
    assert counts["read_accepts"] >= 4
    assert counts["ready_checks"] >= 4


@pytest.mark.api
@pytest.mark.scenario("S-READ-WINDOW-BASE")
async def test_api_read_window_base_and_mask(env):
    await env.idle(1)
    await env.write(WriteRequest.single_bank(0, low_addr(5), 0, 0x0101))
    await env.write(WriteRequest.single_bank(1, low_addr(5), 0, 0x0202))
    await env.write(WriteRequest.single_bank(7, low_addr(5), 0, 0x0707))
    await env.write(WriteRequest.single_bank(8, low_addr(5), 0, 0x0800))
    await env.write(WriteRequest.single_bank(8, low_addr(5), 1, 0x0808))
    await env.write(WriteRequest.single_bank(9, low_addr(5), 0, 0x0909))
    await env.write(WriteRequest.single_bank(16, low_addr(5), 2, 0x1616))
    await env.write(WriteRequest.single_bank(24, low_addr(5), 3, 0x2424))

    r0 = await env.read(
        _read_req(
            0,
            set_index=5,
            base=0,
            way=0,
            bank_mask=(1 << 0) | (1 << 1) | (1 << 7) | (1 << 8),
        )
    )
    assert r0.accepted == (True, False, False)
    resp0 = env.read_response(0)
    assert resp0 is not None
    assert resp0.slots[0] == 0x0101
    assert resp0.slots[1] == 0x0202
    assert resp0.slots[7] == 0x0707

    r1 = await env.read(
        _read_req(1, set_index=5, base=16, way=2, bank_mask=1 << 16)
    )
    assert r1.accepted == (False, True, False)
    resp1 = env.read_response(1)
    assert resp1 is not None
    assert resp1.slots[0] == 0x1616

    r2 = await env.read(
        _read_req(2, set_index=5, base=24, way=3, bank_mask=1 << 24)
    )
    assert r2.accepted == (False, False, True)
    resp2 = env.read_response(2)
    assert resp2 is not None
    assert resp2.slots[0] == 0x2424

    # bankMask = 0 and only out-of-window mask bits select no window slot.
    zero_mask = await env.read(
        _read_req(0, set_index=5, base=0, way=0, bank_mask=0)
    )
    assert zero_mask.accepted == (True, False, False)
    out_of_window = await env.read(
        _read_req(0, set_index=5, base=0, way=0, bank_mask=1 << 8)
    )
    assert out_of_window.accepted == (True, False, False)

    # Multi-bit bankMask entirely outside the base-0 8-slot window selects no
    # response slot in this window (out_of_window_only class).
    out_of_window_multi = await env.read(
        _read_req(
            0, set_index=5, base=0, way=0, bank_mask=(1 << 8) | (1 << 9)
        )
    )
    assert out_of_window_multi.accepted == (True, False, False)

    # addr[0] byte select must not change set/bank selection.
    byte_sel = await env.read(
        _read_req(
            0, set_index=5, base=0, way=0, bank_mask=1 << 1, byte_sel=1
        )
    )
    assert byte_sel.accepted == (True, False, False)
    assert env.read_response(0).slots[1] == 0x0202

    await env.finish()
    counts = env.checker.counts
    assert counts["read_accepts"] == 7
    assert counts["read_slots_compared"] >= 6


@pytest.mark.api
@pytest.mark.scenario("S-READ-WINDOW-PARALLEL")
async def test_api_read_parallel_ports(env):
    await env.idle(1)
    await env.write(WriteRequest.single_bank(0, low_addr(6), 0, 0xB000))
    await env.write(WriteRequest.single_bank(1, low_addr(6), 0, 0xB001))
    await env.write(WriteRequest.single_bank(8, low_addr(6), 1, 0xB008))
    await env.write(WriteRequest.single_bank(16, low_addr(6), 2, 0xB016))
    await env.write(WriteRequest.single_bank(24, low_addr(6), 3, 0xB024))

    batch = await env.read_batch(
        [
            _read_req(
                0, set_index=6, base=0, way=0, bank_mask=(1 << 0) | (1 << 1)
            ),
            _read_req(1, set_index=6, base=8, way=1, bank_mask=1 << 8),
            _read_req(2, set_index=6, base=16, way=2, bank_mask=1 << 16),
        ]
    )
    assert batch.accepted == (True, True, True)
    assert batch.response_waited is True
    resp0 = env.read_response(0)
    resp1 = env.read_response(1)
    resp2 = env.read_response(2)
    assert resp0 is not None and resp1 is not None and resp2 is not None
    assert resp0.slots[0] == 0xB000
    assert resp0.slots[1] == 0xB001
    assert resp1.slots[0] == 0xB008
    assert resp2.slots[0] == 0xB016

    batch2 = await env.read_batch(
        [
            _read_req(0, set_index=6, base=24, way=3, bank_mask=1 << 24),
            _read_req(1, set_index=6, base=0, way=0, bank_mask=1 << 0),
            _read_req(2, set_index=6, base=8, way=1, bank_mask=1 << 8),
        ]
    )
    assert batch2.accepted == (True, True, True)
    assert env.read_response(0).slots[0] == 0xB024
    assert env.read_response(1).slots[0] == 0xB000
    assert env.read_response(2).slots[0] == 0xB008

    await env.finish()
    counts = env.checker.counts
    assert counts["read_accepts"] >= 6
    assert counts["read_slots_compared"] >= 7


@pytest.mark.api
@pytest.mark.scenario("S-READ-WAY-EACH")
async def test_api_read_way_select(env):
    await env.idle(1)
    for way in range(4):
        await env.write(
            WriteRequest.single_bank(0, low_addr(7), way, 0xD000 + way)
        )

    for way in range(4):
        expected = 0xD000 + way
        for port in range(3):
            out = await env.read(
                _read_req(
                    port, set_index=7, base=0, way=way, bank_mask=1 << 0
                )
            )
            flags = [False, False, False]
            flags[port] = True
            assert out.accepted == tuple(flags)
            resp = env.read_response(port)
            assert resp is not None
            assert resp.slots[0] == expected

    await env.finish()
    counts = env.checker.counts
    assert counts["read_accepts"] >= 12
    assert counts["read_slots_compared"] >= 12


@pytest.mark.api
@pytest.mark.scenario("S-LINE-DATA-WAY", "S-LINE-CTRL-TYPICAL", "S-ECC-LINE-CLEAN")
async def test_api_readline_typical_and_way(env):
    await env.idle(1)
    for way in range(4):
        await env.write(WriteRequest.single_bank(0, low_addr(8), way, 0xE000 + way))
        await env.write(
            WriteRequest.single_bank(31, low_addr(8), way, 0xE100 + way)
        )

    for way in range(4):
        line = ReadlineRequest(
            addr=low_addr(8), rmask=(1 << 0) | (1 << 31), way=way
        )
        await env.readline(line, capture=True, hold_update=True, hold_read=True)
        resp = env.readline_response()
        assert resp is not None
        assert resp.raw_data[0] == 0xE000 + way
        assert resp.raw_data[31] == 0xE100 + way
        for bank in (0, 31):
            assert resp.error_mask[bank] == 0
            assert resp.correctable[bank] == 0
            assert resp.uncorrectable[bank] == 0

    await env.finish()
    counts = env.checker.counts
    assert counts["line_accepts"] >= 4
    assert counts["line_compared_banks"] >= 8
    assert counts["line_ecc_checks"] >= 8


@pytest.mark.api
@pytest.mark.scenario("S-LINE-DATA-RMASK")
async def test_api_readline_rmask_partial(env):
    await env.idle(1)
    await env.write(WriteRequest.single_bank(0, low_addr(10), 1, 0x1111))
    await env.write(WriteRequest.single_bank(1, low_addr(10), 1, 0x4444))
    await env.write(WriteRequest.single_bank(2, low_addr(10), 1, 0x2222))
    await env.write(WriteRequest.single_bank(17, low_addr(10), 1, 0x3333))

    all_banks = await env.readline(
        ReadlineRequest(addr=low_addr(10), rmask=0xFFFFFFFF, way=1)
    )
    # readline returns None; inspect the captured immutable response
    assert all_banks is None
    resp_all = env.readline_response()
    assert resp_all is not None
    assert resp_all.raw_data[0] == 0x1111
    assert resp_all.raw_data[2] == 0x2222
    assert resp_all.raw_data[17] == 0x3333
    for bank in (0, 2, 17):
        assert resp_all.error_mask[bank] == 0
        assert resp_all.correctable[bank] == 0
        assert resp_all.uncorrectable[bank] == 0

    await env.readline(ReadlineRequest(addr=low_addr(10), rmask=1 << 2, way=1))
    resp_single = env.readline_response()
    assert resp_single is not None
    assert resp_single.raw_data[2] == 0x2222

    await env.readline(
        ReadlineRequest(addr=low_addr(10), rmask=(1 << 0) | (1 << 17), way=1)
    )
    resp_partial = env.readline_response()
    assert resp_partial is not None
    assert resp_partial.raw_data[0] == 0x1111
    assert resp_partial.raw_data[17] == 0x3333

    # Adjacent partial rmask (banks 0 and 1) selects both rows.
    await env.readline(
        ReadlineRequest(addr=low_addr(10), rmask=(1 << 0) | (1 << 1), way=1)
    )
    resp_adjacent = env.readline_response()
    assert resp_adjacent is not None
    assert resp_adjacent.raw_data[0] == 0x1111
    assert resp_adjacent.raw_data[1] == 0x4444
    for bank in (0, 1):
        assert resp_adjacent.error_mask[bank] == 0
        assert resp_adjacent.correctable[bank] == 0
        assert resp_adjacent.uncorrectable[bank] == 0

    await env.finish()
    counts = env.checker.counts
    assert counts["line_accepts"] >= 4
    assert counts["line_compared_banks"] >= 8


@pytest.mark.api
@pytest.mark.scenario("S-CONFLICT-WR-LINE")
async def test_api_readline_write_block(env):
    await env.idle(1)
    await env.write(WriteRequest.single_bank(0, low_addr(9), 0, 0x1111))

    pending = await env.write(
        WriteRequest.single_bank(0, low_addr(9), 0, 0xF00D), wait_commit=False
    )
    assert pending.committed is False
    cycles = await env.readline_accept(
        ReadlineRequest(addr=low_addr(9), rmask=1 << 0, way=0)
    )
    assert cycles == 2
    await env.readline_control(ReadlineControl(can_go=True, can_resp=True))
    await env.idle(1)
    resp = env.readline_response()
    assert resp is not None
    assert resp.raw_data[0] == 0xF00D
    assert resp.error_mask[0] == 0

    pending2 = await env.write(
        WriteRequest.single_bank(0, low_addr(9), 0, 0x2468), wait_commit=False
    )
    assert pending2.committed is False
    cycles_disjoint = await env.readline_accept(
        ReadlineRequest(addr=low_addr(9), rmask=1 << 1, way=0)
    )
    assert cycles_disjoint == 1
    await env.readline_control(ReadlineControl(can_go=True, can_resp=True))
    await env.idle(1)

    await env.finish()
    counts = env.checker.counts
    assert counts["line_accepts"] >= 2
    assert counts["line_compared_banks"] >= 1


@pytest.mark.api
@pytest.mark.scenario("S-ECC-ROUNDTRIP-PATTERN", "S-ECC-LOAD-FLAGS-CLEAN")
async def test_api_ecc_roundtrip_patterns(env):
    await env.idle(1)
    patterns = [
        0x0000,
        0xFFFF,
        0xA5A5,
        0x5A5A,
        0x0001,
        0x8000,
        0xFFFE,
        0x7FFF,
        0x3C96,
    ]

    for pattern in patterns:
        await env.write(
            WriteRequest.single_bank(0, low_addr(11), 0, pattern)
        )
        out = await env.read(
            _read_req(0, set_index=11, base=0, way=0, bank_mask=1 << 0)
        )
        assert out.accepted == (True, False, False)
        resp = env.read_response(0)
        assert resp is not None
        assert resp.slots[0] == pattern

        line = ReadlineRequest(
            addr=low_addr(11), rmask=1 << 0, way=0
        )
        await env.readline(line)
        line_resp = env.readline_response()
        assert line_resp is not None
        assert line_resp.raw_data[0] == pattern
        assert line_resp.error_mask[0] == 0
        assert line_resp.correctable[0] == 0
        assert line_resp.uncorrectable[0] == 0

    await env.finish()
    counts = env.checker.counts
    assert counts["write_commits"] >= len(patterns)
    assert counts["read_slots_compared"] >= len(patterns)
    assert counts["delayed_ecc_checks"] >= len(patterns)
    assert counts["line_ecc_checks"] >= len(patterns)


@pytest.mark.api
@pytest.mark.scenario("S-INIT-PRIMED-NONPRIMED")
async def test_api_init_primed_and_unprimed(env):
    await env.idle(1)
    await env.reset()

    await env.write(WriteRequest.single_bank(0, low_addr(12), 0, 0xCAFE))
    primed = await env.read(
        _read_req(0, set_index=12, base=0, way=0, bank_mask=1 << 0)
    )
    assert primed.accepted == (True, False, False)
    assert env.read_response(0).slots[0] == 0xCAFE

    unprimed = await env.read(
        _read_req(1, set_index=12, base=0, way=0, bank_mask=1 << 1)
    )
    assert unprimed.accepted == (False, True, False)
    assert unprimed.response_waited is True
    assert env.read_response(1) is not None

    await env.finish()
    counts = env.checker.counts
    assert counts["write_commits"] >= 1
    assert counts["read_slots_compared"] >= 1
    assert counts["read_unprimed_slots"] >= 1
