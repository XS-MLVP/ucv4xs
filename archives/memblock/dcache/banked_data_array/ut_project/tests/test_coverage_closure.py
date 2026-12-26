"""Native coverage closure tests for reachable low-address fields and readline codewords.

These tests extend the existing directed/random scenarios with legal low-address
stimulus only: addresses keep addr[47:12] == 0 and addr_dup == addr, so the
inferred set hash stays zero and expected values still come from the independent
row/conflict models in model.py.  The stimulus deliberately varies low address
fields that the candidate contract ignores for set/bank selection (addr[5:0] on
write_dup/readline requests, addr[3] on load reads) and exercises readline
capture/hold with walking patterns so every stored codeword bit can toggle.
"""

from __future__ import annotations

import pytest

from transactions import (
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
    addr_extra: int = 0,
    lqidx_flag: int = 0,
    lqidx_value: int = 0,
) -> ReadRequest:
    addr = low_addr(set_index) | ((base // 8) << 4) | addr_extra
    return ReadRequest(
        port=port,
        addr=addr,
        addr_dup=addr,
        way_en=way_en_for(way),
        bank_mask=bank_mask,
        lqidx_flag=lqidx_flag,
        lqidx_value=lqidx_value,
    )


@pytest.mark.scenario("S-WRITE-GATE-COMBINED", "S-READ-WINDOW-BASE", "S-CONFLICT-WR-READ")
async def test_low_address_field_toggle_closure(env):
    await env.idle(1)
    sets = (0, 21, 32, 63)
    for set_index in sets:
        for way in range(4):
            for low_bits in (0, 0x3F):
                entries = {
                    bank: (
                        low_addr(set_index) | low_bits,
                        way,
                        ((set_index * 7 + way * 3 + bank) ^ 0x5A5A) & 0xFFFF,
                    )
                    for bank in range(32)
                }
                out = await env.write(WriteRequest.multi_bank(entries))
                assert out.valid is True and out.committed is True
                assert len(out.selected_banks) == 32

    # Cover each read port window base with addr[3]=1 (slot-side address bit,
    # ignored by the candidate bankBase/set formula) and select all 8 slots.
    for port in range(3):
        for base in (0, 8, 16, 24):
            way = (base // 8) % 4
            mask = 0xFF << base
            req = _read_req(
                port,
                set_index=32,
                base=base,
                way=way,
                bank_mask=mask,
                addr_extra=1 << 3,
                lqidx_flag=1,
            )
            out = await env.read(req)
            expected_flags = [False, False, False]
            expected_flags[port] = True
            assert out.accepted == tuple(expected_flags)
            resp = env.read_response(port)
            assert resp is not None

    # Single-port reads with lqidx_flag=1 on every port (no conflict).
    for port in range(3):
        req = _read_req(
            port,
            set_index=63,
            base=0,
            way=0,
            bank_mask=1 << 0,
            lqidx_flag=1,
            lqidx_value=7,
        )
        out = await env.read(req)
        expected_flags = [False, False, False]
        expected_flags[port] = True
        assert out.accepted == tuple(expected_flags)

    # Write-to-read conflict on port 1 toggles wr_bank_conflict_1.
    pending = await env.write(
        WriteRequest.single_bank(0, low_addr(32), 0, 0x7777), wait_commit=False
    )
    assert pending.valid is True and pending.committed is False
    blocked = await env.read_cycle(
        [None, _read_req(1, set_index=32, base=0, way=0, bank_mask=1 << 0), None]
    )
    assert blocked == [False, False, False]
    after = await env.read(
        _read_req(1, set_index=32, base=0, way=0, bank_mask=1 << 0)
    )
    assert after.accepted == (False, True, False)
    resp = env.read_response(1)
    assert resp is not None and resp.slots[0] == 0x7777

    await env.finish()
    counts = env.checker.counts
    assert counts["write_commits"] >= len(sets) * 4 * 2
    assert counts["read_accepts"] >= 3 * 4 + 3 + 1


@pytest.mark.scenario("S-LINE-CTRL-TYPICAL", "S-LINE-DATA-RMASK", "S-ECC-ROUNDTRIP-PATTERN")
async def test_readline_codeword_pattern_toggle_closure(env):
    await env.idle(1)
    set_index = 32
    patterns = [0x0000, 0xFFFF, 0xA5A5, 0x5A5A, 0x3333, 0xCCCC, 0x0F0F, 0xF0F0]
    patterns.extend(1 << bit for bit in range(16))
    for index, pattern in enumerate(patterns):
        for way in range(4):
            entries = {
                bank: (low_addr(set_index), way, pattern)
                for bank in range(32)
            }
            await env.write(WriteRequest.multi_bank(entries))
        addr = low_addr(set_index) | ((index * 3) & 0x3F)
        line = ReadlineRequest(addr=addr, rmask=0xFFFFFFFF, way=index % 4)
        await env.readline(line, capture=True, hold_update=True, hold_read=True)
        resp = env.readline_response()
        assert resp is not None
        for bank in range(32):
            assert resp.raw_data[bank] == pattern
            assert resp.error_mask[bank] == 0
            assert resp.correctable[bank] == 0
            assert resp.uncorrectable[bank] == 0
    await env.finish()
    counts = env.checker.counts
    assert counts["write_commits"] >= len(patterns) * 4
    assert counts["line_accepts"] >= len(patterns)
    assert counts["line_compared_banks"] >= len(patterns) * 32
