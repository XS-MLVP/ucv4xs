"""Real native-DUT scenario tests for the eight previously templated active scenarios.

Each node implements the legal stimulus precondition, independent expected
value (O-ROW / O-TIMING / O-CONFLICT / O-ECC), actual comparison through the
single checker consumer, and the completion obligation recorded in
`ut_project/docs/spec/verification/BankedDataArray.md`.  Existing implemented
scenarios remain in `test_basic_api.py`.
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
    """Build a legal low-address read request for one 8-bank window base."""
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


async def _prime(env, bank: int, set_index: int, way: int, data: int) -> None:
    out = await env.write(
        WriteRequest.single_bank(bank, low_addr(set_index), way, data)
    )
    assert out.valid is True
    assert out.committed is True
    assert out.selected_banks == (bank,)


@pytest.mark.scenario("S-WRITE-INDEP-MATRIX")
async def test_scenario_write_indep_matrix(env):
    """S-WRITE-INDEP-MATRIX: 32 bank x 4 way independent row matrix.

    Legal stimulus: low-address set 0, mixed multi-bank same-beat and
    single-bank aligned writes with single-hot way_en; a set 1 control row is
    primed to observe cross-set isolation.
    Independent expected (O-ROW): each written (set, way, bank) row reads back
    its own distinct pattern with no row/way/bank aliasing and the control row
    is unchanged.
    Completion: all 128 bank x way identities written and read back; write
    commits and compared slots reconcile; finish settles with no extra
    response.
    """
    await env.idle(1)
    patterns = {
        (way, bank): 0x8000 | (way << 10) | (bank << 2)
        for way in range(4)
        for bank in range(32)
    }
    assert len(set(patterns.values())) == 128

    await _prime(env, 0, 1, 0, 0xABCD)

    for way in range(4):
        for start in (0, 4, 8, 12):
            entries = {
                bank: (low_addr(0), way, patterns[(way, bank)])
                for bank in range(start, start + 4)
            }
            out = await env.write(WriteRequest.multi_bank(entries))
            assert out.valid is True
            assert out.committed is True
            assert out.selected_banks == tuple(range(start, start + 4))
        for bank in range(16, 32):
            out = await env.write(
                WriteRequest.single_bank(
                    bank, low_addr(0), way, patterns[(way, bank)]
                )
            )
            assert out.valid is True
            assert out.committed is True
            assert out.selected_banks == (bank,)

    read_ids: set[tuple[int, int]] = set()
    for way in range(4):
        for base_index, base in enumerate((0, 8, 16, 24)):
            port = (way + base_index) % 3
            out = await env.read(
                _read_req(
                    port,
                    set_index=0,
                    base=base,
                    way=way,
                    bank_mask=0xFF << base,
                )
            )
            flags = [False, False, False]
            flags[port] = True
            assert out.accepted == tuple(flags)
            resp = env.read_response(port)
            assert resp is not None
            for slot in range(8):
                bank = base + slot
                assert resp.slots[slot] == patterns[(way, bank)]
                read_ids.add((way, bank))
    assert len(read_ids) == 128

    control = await env.read(
        _read_req(0, set_index=1, base=0, way=0, bank_mask=1)
    )
    assert control.accepted == (True, False, False)
    assert env.read_response(0).slots[0] == 0xABCD

    await env.finish()
    counts = env.checker.counts
    assert counts["write_commits"] >= 129
    assert counts["read_slots_compared"] >= 129
    assert counts["read_accepts"] >= 17


@pytest.mark.scenario("S-WRITE-TIMING-SAMECYCLE")
async def test_scenario_write_timing_samecycle(env):
    """S-WRITE-TIMING-SAMECYCLE: same-cycle write/read old value and ready.

    Legal stimulus: prime the target row with an old value, then drive
    write_valid=1 and read port valid=1 on the same rising edge with matching
    bank mask and single-hot way_en.
    Independent expected (O-TIMING + O-ROW): read ready is independent of the
    same-cycle write, so the read is accepted and returns the old value on the
    next beat; the write commits on that following edge and a later read
    returns the new value.
    Completion: same-cycle ready, old-value response and post-commit new-value
    response are all observed; accepted identities reconcile and finish
    settles.
    """
    await env.idle(1)
    set_index, bank, way = 5, 0, 0
    await _prime(env, bank, set_index, way, 0x1111)
    await env.idle(1)

    read_req = _read_req(
        0, set_index=set_index, base=0, way=way, bank_mask=1 << bank
    )
    write_req = WriteRequest.single_bank(
        bank, low_addr(set_index), way, 0x2222
    )
    commits_before = env.checker.counts["write_commits"]
    accepts_before = env.checker.counts["read_accepts"]

    write_out, read_out = await env.write_read_same_cycle(write_req, read_req)
    assert write_out.valid is True
    assert write_out.committed is True
    assert write_out.selected_banks == (bank,)
    assert read_out.accepted == (True, False, False)
    assert read_out.response_waited is True
    old_resp = env.read_response(0)
    assert old_resp is not None
    assert old_resp.slots[0] == 0x1111
    assert env.checker.counts["write_commits"] == commits_before + 1
    assert env.checker.counts["read_accepts"] == accepts_before + 1

    new_read = await env.read(read_req)
    assert new_read.accepted == (True, False, False)
    new_resp = env.read_response(0)
    assert new_resp is not None
    assert new_resp.slots[0] == 0x2222

    await env.finish()
    counts = env.checker.counts
    assert counts["write_commits"] >= 2
    assert counts["read_slots_compared"] >= 2
    assert counts["ready_checks"] >= 2


@pytest.mark.scenario("S-CONFLICT-RR-DETECT")
async def test_scenario_conflict_rr_detect(env):
    """S-CONFLICT-RR-DETECT: read-read conflict loser slow/suppression.

    Legal stimulus: two- and three-port same-beat valid reads with intersecting
    bank masks and different set addresses; same lqIdx flag and distinct values
    so both candidate winner rules agree.  Disjoint-mask and same-set controls
    are included.
    Independent expected (O-CONFLICT): loser ports raise
    bank_conflict_slow=1 and rr_bank_conflict_slow=1 on the next beat, their
    read enable is suppressed and their response is not their own row; the
    winner returns its independent model data; all same-beat ready are 1
    without write blocking.
    Completion: two-port and three-port conflicts plus with/without overlap
    and same/different set controls are observed; slow flags, ready and winner
    data are checked; accepted requests settle.
    """
    await env.idle(1)
    data = {
        10: 0x1010,
        11: 0x1111,
        12: 0x1212,
        13: 0x1313,
        14: 0x1414,
        15: 0x1515,
    }
    for set_index, value in data.items():
        await _prime(env, 0, set_index, 0, value)
    await _prime(env, 1, 11, 0, 0xB111)
    await _prime(env, 1, 12, 0, 0xB122)
    await env.idle(1)

    # Pre-read a control row so the shared bank output is distinct from the
    # loser rows before the conflict beat.
    pre = await env.read(
        _read_req(0, set_index=10, base=0, way=0, bank_mask=1)
    )
    assert pre.accepted == (True, False, False)
    assert env.read_response(0).slots[0] == 0x1010

    # Two-port conflict: port 0 value 1 wins over port 1 value 2.
    req0 = _read_req(
        0, set_index=11, base=0, way=0, bank_mask=1, lqidx_value=1
    )
    req1 = _read_req(
        1, set_index=12, base=0, way=0, bank_mask=1, lqidx_value=2
    )
    out = await env.read_batch([req0, req1, None])
    assert out.accepted == (True, True, False)
    assert env.checker.last_slow_bank == [False, True, False]
    assert env.checker.last_slow_rr == [False, True, False]
    resp0 = env.read_response(0)
    resp1 = env.read_response(1)
    assert resp0 is not None and resp0.slots[0] == data[11]
    assert resp1 is not None and resp1.slots[0] != data[12]

    # Three-port conflict: port 1 value 1 wins; ports 0 and 2 are losers.
    reqs = [
        _read_req(
            0, set_index=13, base=0, way=0, bank_mask=1, lqidx_value=3
        ),
        _read_req(
            1, set_index=14, base=0, way=0, bank_mask=1, lqidx_value=1
        ),
        _read_req(
            2, set_index=15, base=0, way=0, bank_mask=1, lqidx_value=2
        ),
    ]
    out = await env.read_batch(reqs)
    assert out.accepted == (True, True, True)
    assert env.checker.last_slow_bank == [True, False, True]
    assert env.checker.last_slow_rr == [True, False, True]
    resp1 = env.read_response(1)
    resp0 = env.read_response(0)
    resp2 = env.read_response(2)
    assert resp1 is not None and resp1.slots[0] == data[14]
    assert resp0 is not None and resp0.slots[0] != data[13]
    assert resp2 is not None and resp2.slots[0] != data[15]

    # Control: overlapping-free (disjoint) masks are not a conflict.
    disjoint = await env.read_batch(
        [
            _read_req(0, set_index=11, base=0, way=0, bank_mask=1 << 0),
            _read_req(1, set_index=12, base=0, way=0, bank_mask=1 << 1),
            None,
        ]
    )
    assert disjoint.accepted == (True, True, False)
    assert env.checker.last_slow_bank == [False, False, False]
    assert env.checker.last_slow_rr == [False, False, False]
    assert env.read_response(0).slots[0] == data[11]
    assert env.read_response(1).slots[1] == 0xB122

    # Control: overlapping masks with the same set are not a conflict.
    same_set = await env.read_batch(
        [
            _read_req(0, set_index=11, base=0, way=0, bank_mask=1 << 0),
            _read_req(1, set_index=11, base=0, way=0, bank_mask=1 << 0),
            None,
        ]
    )
    assert same_set.accepted == (True, True, False)
    assert env.checker.last_slow_bank == [False, False, False]
    assert env.checker.last_slow_rr == [False, False, False]
    assert env.read_response(0).slots[0] == data[11]
    assert env.read_response(1).slots[0] == data[11]

    await env.finish()
    counts = env.checker.counts
    assert counts["read_slots_skipped_slow"] >= 3
    assert counts["read_slots_compared"] >= 5
    assert counts["slow_checks"] >= 12


@pytest.mark.scenario("S-CONFLICT-RR-NOCONFLICT")
async def test_scenario_conflict_rr_noconflict(env):
    """S-CONFLICT-RR-NOCONFLICT: disjoint, same-set and single-port controls.

    Legal stimulus: two/three read ports valid on the same beat with pairwise
    disjoint bank masks, overlapping masks with equal set address, or a single
    active port; single-hot way_en throughout.
    Independent expected (O-CONFLICT): no read-read conflict is raised, slow
    flags stay 0 and every active port returns its independent model data.
    Completion: all three controls executed with slow flags and data compared;
    accepted requests settle with no extra responses.
    """
    await env.idle(1)
    await _prime(env, 0, 20, 0, 0x2020)
    await _prime(env, 1, 21, 0, 0x2121)
    await _prime(env, 2, 22, 0, 0x2222)
    await env.idle(1)

    disjoint = await env.read_batch(
        [
            _read_req(0, set_index=20, base=0, way=0, bank_mask=1 << 0),
            _read_req(1, set_index=21, base=0, way=0, bank_mask=1 << 1),
            _read_req(2, set_index=22, base=0, way=0, bank_mask=1 << 2),
        ]
    )
    assert disjoint.accepted == (True, True, True)
    assert env.checker.last_slow_bank == [False, False, False]
    assert env.checker.last_slow_rr == [False, False, False]
    assert env.read_response(0).slots[0] == 0x2020
    assert env.read_response(1).slots[1] == 0x2121
    assert env.read_response(2).slots[2] == 0x2222

    same_set = await env.read_batch(
        [
            _read_req(0, set_index=20, base=0, way=0, bank_mask=1 << 0),
            _read_req(1, set_index=20, base=0, way=0, bank_mask=1 << 0),
            _read_req(2, set_index=20, base=0, way=0, bank_mask=1 << 0),
        ]
    )
    assert same_set.accepted == (True, True, True)
    assert env.checker.last_slow_bank == [False, False, False]
    assert env.checker.last_slow_rr == [False, False, False]
    for port in range(3):
        assert env.read_response(port).slots[0] == 0x2020

    single = await env.read(
        _read_req(1, set_index=20, base=0, way=0, bank_mask=1 << 0)
    )
    assert single.accepted == (False, True, False)
    assert env.checker.last_slow_bank == [False, False, False]
    assert env.checker.last_slow_rr == [False, False, False]
    assert env.read_response(1).slots[0] == 0x2020

    await env.finish()
    counts = env.checker.counts
    assert counts["read_accepts"] >= 7
    assert counts["read_slots_compared"] >= 7
    assert counts["read_slots_skipped_slow"] == 0


@pytest.mark.scenario("S-CONFLICT-LINE-DETECT")
async def test_scenario_conflict_line_detect(env):
    """S-CONFLICT-LINE-DETECT: same-beat readline/read conflict slow flag.

    Legal stimulus: readline valid with non-zero rmask and a read port valid
    on the same beat with intersecting bank masks and different set addresses,
    with no write block.
    Independent expected (O-CONFLICT): the read port raises
    bank_conflict_slow=1 on the next beat, readline ready stays 1 and accepts
    the request; the conflict-affected read response data is not compared as
    legal, while the readline response itself matches its independent row
    model with clean ECC.
    Completion: an intersecting/different-set trigger and a non-trigger
    control are both observed; slow flag and readline ready reconcile and the
    readline capture settles.
    """
    await env.idle(1)
    await _prime(env, 0, 30, 0, 0x3030)
    await _prime(env, 0, 31, 0, 0x3131)
    await _prime(env, 1, 30, 0, 0xB030)
    await env.idle(1)

    line_req = ReadlineRequest(addr=low_addr(30), rmask=1 << 0, way=0)
    read_req = _read_req(
        0, set_index=31, base=0, way=0, bank_mask=1 << 0
    )
    line_ready, out = await env.read_with_readline_same_cycle(
        line_req, read_req
    )
    assert line_ready is True
    assert out.accepted == (True, False, False)
    assert env.checker.last_slow_bank == [True, False, False]
    assert env.checker.last_slow_rr == [False, False, False]
    resp = env.read_response(0)
    assert resp is not None
    assert resp.slots[0] != 0x3131

    await env.readline_control(ReadlineControl(can_go=True, can_resp=True))
    await env.idle(1)
    line_resp = env.readline_response()
    assert line_resp is not None
    assert line_resp.raw_data[0] == 0x3030
    assert line_resp.error_mask[0] == 0
    assert line_resp.correctable[0] == 0
    assert line_resp.uncorrectable[0] == 0

    # Non-trigger control: disjoint rmask/bankMask does not set slow.
    control_line = ReadlineRequest(addr=low_addr(30), rmask=1 << 1, way=0)
    control_read = _read_req(
        0, set_index=31, base=0, way=0, bank_mask=1 << 0
    )
    control_ready, control_out = await env.read_with_readline_same_cycle(
        control_line, control_read
    )
    assert control_ready is True
    assert control_out.accepted == (True, False, False)
    assert env.checker.last_slow_bank == [False, False, False]
    assert env.checker.last_slow_rr == [False, False, False]
    assert env.read_response(0).slots[0] == 0x3131
    await env.readline_control(ReadlineControl(can_go=True, can_resp=True))
    await env.idle(1)
    control_resp = env.readline_response()
    assert control_resp is not None
    assert control_resp.raw_data[1] == 0xB030
    assert control_resp.error_mask[1] == 0

    await env.finish()
    counts = env.checker.counts
    assert counts["line_accepts"] >= 2
    assert counts["read_slots_skipped_slow"] >= 1
    assert counts["read_slots_compared"] >= 1


@pytest.mark.scenario("S-CONFLICT-LINE-NOCONFLICT")
async def test_scenario_conflict_line_noconflict(env):
    """S-CONFLICT-LINE-NOCONFLICT: disjoint, same-set and inactive controls.

    Legal stimulus: same-beat readline valid and read port valid with (a)
    disjoint rmask/bankMask, (b) overlapping masks with equal set address, and
    (c) readline_valid=0.
    Independent expected (O-CONFLICT): read ports do not set
    bank_conflict_slow; readline ready is unaffected and accepts normally;
    returned data matches the independent row model.
    Completion: all three controls execute with slow flags, readline ready and
    data compared; no extra slow flag or unsettled readline remains.
    """
    await env.idle(1)
    await _prime(env, 0, 40, 0, 0x4040)
    await _prime(env, 1, 40, 0, 0xB040)
    await _prime(env, 0, 41, 0, 0x4141)
    await env.idle(1)

    # (a) disjoint rmask and bankMask.
    line_a = ReadlineRequest(addr=low_addr(40), rmask=1 << 1, way=0)
    read_a = _read_req(0, set_index=40, base=0, way=0, bank_mask=1 << 0)
    ready_a, out_a = await env.read_with_readline_same_cycle(line_a, read_a)
    assert ready_a is True
    assert out_a.accepted == (True, False, False)
    assert env.checker.last_slow_bank == [False, False, False]
    assert env.checker.last_slow_rr == [False, False, False]
    assert env.read_response(0).slots[0] == 0x4040
    await env.readline_control(ReadlineControl(can_go=True, can_resp=True))
    await env.idle(1)
    resp_a = env.readline_response()
    assert resp_a is not None
    assert resp_a.raw_data[1] == 0xB040
    assert resp_a.error_mask[1] == 0

    # (b) overlapping masks with the same set address.
    line_b = ReadlineRequest(addr=low_addr(41), rmask=1 << 0, way=0)
    read_b = _read_req(1, set_index=41, base=0, way=0, bank_mask=1 << 0)
    ready_b, out_b = await env.read_with_readline_same_cycle(line_b, read_b)
    assert ready_b is True
    assert out_b.accepted == (False, True, False)
    assert env.checker.last_slow_bank == [False, False, False]
    assert env.checker.last_slow_rr == [False, False, False]
    assert env.read_response(1).slots[0] == 0x4141
    await env.readline_control(ReadlineControl(can_go=True, can_resp=True))
    await env.idle(1)
    resp_b = env.readline_response()
    assert resp_b is not None
    assert resp_b.raw_data[0] == 0x4141
    assert resp_b.error_mask[0] == 0

    # (c) readline_valid=0: read port alone.
    read_c = _read_req(2, set_index=41, base=0, way=0, bank_mask=1 << 0)
    out_c = await env.read(read_c)
    assert out_c.accepted == (False, False, True)
    assert env.checker.last_slow_bank == [False, False, False]
    assert env.checker.last_slow_rr == [False, False, False]
    assert env.read_response(2).slots[0] == 0x4141

    await env.finish()
    counts = env.checker.counts
    assert counts["line_accepts"] >= 2
    assert counts["read_accepts"] >= 3
    assert counts["read_slots_skipped_slow"] == 0


@pytest.mark.scenario("S-ECC-ROUNDTRIP-ALL-ROWS")
async def test_scenario_ecc_roundtrip_all_rows(env):
    """S-ECC-ROUNDTRIP-ALL-ROWS: 32 bank x 4 way rows through load and readline.

    Legal stimulus: sampled confirmable low-address sets 0 and 21; each set's
    32 bank x 4 way rows are written with independent distinct 16-bit patterns.
    Independent expected (O-ROW + O-ECC): every written row reads back its own
    pattern through load windows and readline with no cross-talk and clean ECC
    flags; sampled set scope and residual are recorded in the verification
    spec.
    Completion: all 32 x 4 row identities are read back at least once through
    both load and readline paths (here for both sampled sets); write/read
    identities reconcile; finish settles.
    """
    await env.idle(1)
    sets = (0, 21)

    def pattern(set_tag: int, way: int, bank: int) -> int:
        return 0x8000 | (set_tag << 12) | (way << 10) | (bank << 2) | 0x0001

    for set_tag, set_index in enumerate(sets):
        for way in range(4):
            for start in range(0, 32, 8):
                entries = {
                    bank: (
                        low_addr(set_index),
                        way,
                        pattern(set_tag, way, bank),
                    )
                    for bank in range(start, start + 8)
                }
                out = await env.write(WriteRequest.multi_bank(entries))
                assert out.valid is True
                assert out.committed is True
                assert out.selected_banks == tuple(range(start, start + 8))

    load_covered: set[tuple[int, int, int]] = set()
    line_covered: set[tuple[int, int, int]] = set()
    for set_tag, set_index in enumerate(sets):
        for way in range(4):
            for base_index, base in enumerate((0, 8, 16, 24)):
                port = (set_tag + way + base_index) % 3
                out = await env.read(
                    _read_req(
                        port,
                        set_index=set_index,
                        base=base,
                        way=way,
                        bank_mask=0xFF << base,
                    )
                )
                flags = [False, False, False]
                flags[port] = True
                assert out.accepted == tuple(flags)
                resp = env.read_response(port)
                assert resp is not None
                for slot in range(8):
                    bank = base + slot
                    assert resp.slots[slot] == pattern(set_tag, way, bank)
                    load_covered.add((set_index, way, bank))
        for way in range(4):
            await env.readline(
                ReadlineRequest(
                    addr=low_addr(set_index),
                    rmask=0xFFFFFFFF,
                    way=way,
                )
            )
            line_resp = env.readline_response()
            assert line_resp is not None
            for bank in range(32):
                assert line_resp.raw_data[bank] == pattern(set_tag, way, bank)
                assert line_resp.error_mask[bank] == 0
                assert line_resp.correctable[bank] == 0
                assert line_resp.uncorrectable[bank] == 0
                line_covered.add((set_index, way, bank))

    assert len(load_covered) == len(sets) * 128
    assert len(line_covered) == len(sets) * 128
    assert load_covered == line_covered

    await env.finish()
    counts = env.checker.counts
    assert counts["write_commits"] >= len(sets) * 128
    assert counts["read_slots_compared"] >= len(sets) * 128
    assert counts["line_compared_banks"] >= len(sets) * 128
    assert counts["line_ecc_checks"] >= len(sets) * 128


@pytest.mark.scenario("S-ECC-LOAD-FLAGS-SLOW")
async def test_scenario_ecc_load_flags_slow(env):
    """S-ECC-LOAD-FLAGS-SLOW: clean delayed ECC flags with slow suppression.

    Legal stimulus: prime clean rows; first run a no-slow single read control,
    then create a read-read conflict with an accepted winner and an accepted
    but suppressed loser, sampling the delayed ECC flags on the slow-active
    beat and the beat before it.
    Independent expected (O-TIMING + O-CONFLICT): while bank_conflict_slow is
    active the delayed flags are suppressed to 0; clean rows produce no error
    pulse in the no-slow control.
    Completion: at least one slow-suppressed sample and one no-slow control are
    compared with the flag/slow phase relation; all reads settle.
    """
    await env.idle(1)
    await _prime(env, 0, 50, 0, 0x5050)
    await _prime(env, 0, 51, 0, 0x5151)
    await _prime(env, 0, 52, 0, 0x5252)
    await env.idle(1)

    # No-slow control read.
    control = await env.read(
        _read_req(0, set_index=50, base=0, way=0, bank_mask=1 << 0)
    )
    assert control.accepted == (True, False, False)
    assert env.checker.last_slow_bank == [False, False, False]
    assert env.checker.last_slow_rr == [False, False, False]
    assert env.checker.last_delayed_correctable == [0, 0, 0]
    assert env.checker.last_delayed_uncorrectable == [0, 0, 0]
    await env.idle(1)
    assert env.checker.last_slow_bank == [False, False, False]
    assert env.checker.last_delayed_correctable == [0, 0, 0]
    assert env.checker.last_delayed_uncorrectable == [0, 0, 0]

    delayed_before = env.checker.counts["delayed_ecc_checks"]
    # Slow-active beat: port 0 value 5 wins, port 1 value 6 is the loser.
    req0 = _read_req(
        0, set_index=51, base=0, way=0, bank_mask=1 << 0, lqidx_value=5
    )
    req1 = _read_req(
        1, set_index=52, base=0, way=0, bank_mask=1 << 0, lqidx_value=6
    )
    out = await env.read_batch([req0, req1, None])
    assert out.accepted == (True, True, False)
    assert env.checker.last_slow_bank == [False, True, False]
    assert env.checker.last_slow_rr == [False, True, False]
    assert env.checker.last_delayed_correctable == [0, 0, 0]
    assert env.checker.last_delayed_uncorrectable == [0, 0, 0]

    # Following beat observes the delayed-flag phase for the accepted reads.
    await env.idle(1)
    assert env.checker.last_slow_bank == [False, False, False]
    assert env.checker.last_slow_rr == [False, False, False]
    assert env.checker.last_delayed_correctable == [0, 0, 0]
    assert env.checker.last_delayed_uncorrectable == [0, 0, 0]
    assert env.checker.counts["delayed_ecc_checks"] >= delayed_before + 2

    await env.finish()
    counts = env.checker.counts
    assert counts["read_slots_skipped_slow"] >= 1
    assert counts["slow_checks"] >= 3
