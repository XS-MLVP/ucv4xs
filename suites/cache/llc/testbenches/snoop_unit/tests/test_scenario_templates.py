"""Real-DUT scenario tests for the active SnoopUnit verification scenarios.

Every test drives legal transaction-level stimulus through ``SnoopUnitEnv`` on
the real Picker DUT, relies on the independent ``ReferenceModel``/checker for
per-cycle full-vector comparison, and records each planned behavior-matrix
cell through ``ut_check``.  Scenarios whose matrix cells are ``gap`` because
the requirement basis is open or inferred are still executed and observed, but
carry ``@pytest.mark.uncertain`` so they are never reported as PASS.
"""

import pytest

from suites.cache.llc.testbenches.snoop_unit.env import Ack, Request, RespInfo


MATCH_OPCODES = (0x26, 0x07, 0x0C)
ACK_OPCODE = 0x02


def _exported(request):
    """Return the seven exported payload fields of a Request/OutputSnapshot."""
    return (
        request.set,
        request.bank,
        request.tag,
        request.snp_vec_0,
        request.txn_id,
        request.chi_opcode,
        request.ret_to_src,
    )


def _const_fields(output):
    """Return the visible constant output fields (fwdNID, fwdTxnID, dnsd)."""
    return (output.fwd_nid, output.fwd_txn_id, output.do_not_go_to_sd)


def _req(
    *,
    set_=0x101,
    bank=0,
    tag=0x1001,
    repl_snp=0,
    snp_vec_0=0,
    txn_id=0x010,
    chi_opcode=0x26,
    ret_to_src=0,
):
    return Request(
        set=set_,
        bank=bank,
        tag=tag,
        repl_snp=repl_snp,
        snp_vec_0=snp_vec_0,
        txn_id=txn_id,
        chi_opcode=chi_opcode,
        ret_to_src=ret_to_src,
    )


def _match_entry(
    request, *, opcode=0x26, req_id=0x5A5, valid=1, w_compack=0
):
    """Build one respInfo entry whose set/tag match ``request``."""
    return RespInfo(
        valid=valid,
        set=request.set,
        tag=request.tag,
        opcode=opcode,
        req_id=req_id,
        w_compack=w_compack,
    )


def _ack(txn_id, *, valid=1, opcode=ACK_OPCODE):
    return Ack(valid=valid, txn_id=txn_id, opcode=opcode)


def _observed_record(output):
    """(valid, exported payload, fwdNID, fwdTxnID, doNotGoToSD) from a snapshot."""
    return (output.valid, _exported(output), *_const_fields(output))


# ---------------------------------------------------------------------------
# FG-BYPASS
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-BYPASS-NOMATCH-REPLSNP1")
async def test_bypass_nomatch_replsnp1(snoop_unit_env):
    """replSnp=1 plus any single non-match condition still bypasses same-cycle."""
    await snoop_unit_env.reset()
    base = _req(
        set_=0x011,
        bank=0b01,
        tag=0x1101,
        repl_snp=1,
        snp_vec_0=1,
        chi_opcode=0x26,
        ret_to_src=1,
    )
    conditions = [
        (
            RespInfo(
                valid=0,
                set=base.set,
                tag=base.tag,
                opcode=0x26,
                req_id=0x101,
                w_compack=0,
            ),
            "slot_invalid",
        ),
        (
            RespInfo(
                valid=1,
                set=base.set,
                tag=base.tag ^ 0x1,
                opcode=0x26,
                req_id=0x102,
                w_compack=0,
            ),
            "tag_mismatch",
        ),
        (
            RespInfo(
                valid=1,
                set=base.set ^ 0x1,
                tag=base.tag,
                opcode=0x26,
                req_id=0x103,
                w_compack=0,
            ),
            "set_mismatch",
        ),
        (
            RespInfo(
                valid=1,
                set=base.set,
                tag=base.tag,
                opcode=0x01,
                req_id=0x104,
                w_compack=0,
            ),
            "opcode_outside_set",
        ),
        (
            RespInfo(
                valid=1,
                set=base.set,
                tag=base.tag,
                opcode=0x26,
                req_id=0x105,
                w_compack=1,
            ),
            "w_compack_set",
        ),
    ]

    expected = []
    actual = []
    for index, (entry, label) in enumerate(conditions):
        request = _req(
            set_=base.set,
            bank=base.bank,
            tag=base.tag,
            repl_snp=1,
            snp_vec_0=base.snp_vec_0,
            txn_id=0x020 + index,
            chi_opcode=0x26,
            ret_to_src=1,
        )
        result = await snoop_unit_env.offer(request, out_ready=1, resp_info={0: entry})
        assert result.prediction.dep_match is False, label
        assert result.prediction.bypass_handshake is True, label
        assert result.accepted is True, label
        assert result.response is not None, label
        assert result.response.source == "bypass", label
        expected.append((1, _exported(request), 0, 0, 1))
        actual.append(_observed_record(result.actual_output))

    idle = await snoop_unit_env.drain(16)
    assert [r for r in idle if r.handshake is not None] == []
    snoop_unit_env.compare("M-BYPASS-NOMATCH-REPLSNP1", expected=expected, actual=actual)
    summary = await snoop_unit_env.finish()
    assert summary.accepted == 5
    assert summary.completed == 5
    assert summary.outstanding == 0


@pytest.mark.scenario("S-BYPASS-BACKPRESSURE-BUFFER")
async def test_bypass_backpressure_buffer(snoop_unit_env):
    """A bypass request under backpressure is buffered and emitted once later."""
    await snoop_unit_env.reset()
    request = _req(
        set_=0x012,
        bank=0b10,
        tag=0x1201,
        repl_snp=0,
        snp_vec_0=1,
        txn_id=0x031,
        chi_opcode=0x0C,
        ret_to_src=1,
    )

    held = await snoop_unit_env.offer(request, out_ready=0)
    assert held.prediction.can_flow is True
    assert held.prediction.bypass_handshake is False
    assert held.prediction.alloc is True
    assert held.prediction.insert_index == 0
    assert held.handshake is None

    hold2 = await snoop_unit_env.idle(out_ready=0)
    assert hold2.actual_output.valid == 1
    assert hold2.handshake is None

    emitted = await snoop_unit_env.idle(out_ready=1)
    assert emitted.handshake is not None
    assert emitted.handshake.source == "buffer"
    assert emitted.handshake.uid == held.prediction.offer_uid

    idle = await snoop_unit_env.drain(16)
    assert [r for r in idle if r.handshake is not None] == []

    snoop_unit_env.compare(
        "M-BYPASS-BP-VALID",
        expected=(1, _exported(request), 1, _exported(request)),
        actual=(
            held.actual_output.valid,
            _exported(held.actual_output),
            hold2.actual_output.valid,
            _exported(hold2.actual_output),
        ),
    )
    snoop_unit_env.compare(
        "M-BYPASS-BP-BUFFERED-ONCE",
        expected=_observed_record_from_request(request),
        actual=_observed_record(emitted.actual_output),
    )
    summary = await snoop_unit_env.finish()
    assert summary.accepted == 1
    assert summary.completed == 1
    assert summary.outstanding == 0


def _observed_record_from_request(request):
    """Independent O-HIST expectation for a valid buffered emission."""
    return (1, _exported(request), 0, 0, 1)


@pytest.mark.scenario("S-BYPASS-BLOCKED-BY-READY")
async def test_bypass_blocked_by_ready(snoop_unit_env):
    """A ready buffered entry blocks same-cycle bypass and is issued instead."""
    await snoop_unit_env.reset()
    old = _req(
        set_=0x013,
        bank=0b00,
        tag=0x1301,
        repl_snp=0,
        snp_vec_0=0,
        txn_id=0x041,
        chi_opcode=0x07,
        ret_to_src=0,
    )
    new = _req(
        set_=0x014,
        bank=0b11,
        tag=0x1401,
        repl_snp=0,
        snp_vec_0=1,
        txn_id=0x042,
        chi_opcode=0x26,
        ret_to_src=1,
    )

    await snoop_unit_env.offer(old, out_ready=0)
    blocked = await snoop_unit_env.offer(new, out_ready=1)
    assert blocked.prediction.can_flow is False
    assert blocked.prediction.alloc is True
    assert blocked.prediction.bypass_handshake is False
    assert blocked.prediction.insert_index == 1
    assert blocked.handshake is not None
    assert blocked.handshake.source == "buffer"
    assert _exported(blocked.handshake.payload) == _exported(old)

    later = await snoop_unit_env.idle(out_ready=1)
    assert later.handshake is not None
    assert later.handshake.source == "buffer"
    assert _exported(later.handshake.payload) == _exported(new)

    idle = await snoop_unit_env.drain(16)
    assert [r for r in idle if r.handshake is not None] == []

    snoop_unit_env.compare(
        "M-BYPASS-BLOCKED",
        expected=(_exported(old), _exported(new)),
        actual=(
            _exported(blocked.handshake.payload),
            _exported(later.handshake.payload),
        ),
    )
    summary = await snoop_unit_env.finish()
    assert summary.accepted == 2
    assert summary.completed == 2
    assert summary.outstanding == 0


# ---------------------------------------------------------------------------
# FG-BUFFER / FC-BUFFER-ALLOC
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-ALLOC-FIELD-HOLD")
async def test_alloc_field_hold(snoop_unit_env):
    """Four distinct buffered requests keep every payload field without crosstalk."""
    await snoop_unit_env.reset()
    requests = [
        _req(set_=0, bank=0, tag=0, repl_snp=0, snp_vec_0=0, txn_id=0, chi_opcode=0, ret_to_src=0),
        _req(
            set_=(1 << 13) - 1,
            bank=0b11,
            tag=(1 << 27) - 1,
            repl_snp=0,
            snp_vec_0=1,
            txn_id=(1 << 12) - 1,
            chi_opcode=(1 << 7) - 1,
            ret_to_src=1,
        ),
        _req(
            set_=0x1A2B,
            bank=0b10,
            tag=0x4C5D6E7,
            repl_snp=0,
            snp_vec_0=1,
            txn_id=0x321,
            chi_opcode=0x26,
            ret_to_src=1,
        ),
        _req(
            set_=0x0555,
            bank=0b01,
            tag=0x1234567,
            repl_snp=0,
            snp_vec_0=0,
            txn_id=0x777,
            chi_opcode=0x07,
            ret_to_src=0,
        ),
    ]

    offers = []
    for request in requests:
        result = await snoop_unit_env.offer(request, out_ready=0)
        assert result.prediction.alloc is True
        assert result.handshake is None
        offers.append(result)

    drain = await snoop_unit_env.drain(16)
    handshakes = [r.handshake for r in drain if r.handshake is not None]
    assert len(handshakes) == 4
    assert all(hs.source == "buffer" for hs in handshakes)
    assert [r for r in drain[4:] if r.handshake is not None] == []

    snoop_unit_env.compare(
        "M-ALLOC-FIELDS",
        expected=[_exported(request) for request in requests],
        actual=[_exported(hs.payload) for hs in handshakes],
    )
    snoop_unit_env.compare(
        "M-ALLOC-NO-DUP-LOSS",
        expected=(4, 4, [_exported(request) for request in requests]),
        actual=(
            len(handshakes),
            len({_exported(hs.payload) for hs in handshakes}),
            [_exported(hs.payload) for hs in handshakes],
        ),
    )
    summary = await snoop_unit_env.finish()
    assert summary.accepted == 4
    assert summary.completed == 4
    assert summary.outstanding == 0


@pytest.mark.scenario("S-ALLOC-LOWEST-SLOT")
async def test_alloc_lowest_slot(snoop_unit_env):
    """Released slots are re-filled at the lowest free index (lowest and non-lowest)."""
    a = _req(set_=0x021, tag=0x2101, txn_id=0x051)
    b = _req(set_=0x022, tag=0x2201, txn_id=0x052)
    c = _req(set_=0x023, tag=0x2301, txn_id=0x053)
    d = _req(set_=0x024, tag=0x2401, txn_id=0x054)

    # Phase A: release the lowest slot (slot 0) and re-fill it immediately.
    await snoop_unit_env.reset()
    await snoop_unit_env.offer(a, out_ready=0)
    await snoop_unit_env.offer(b, out_ready=0)
    await snoop_unit_env.offer(c, out_ready=0)
    released_lowest = await snoop_unit_env.idle(out_ready=1)
    assert released_lowest.handshake is not None
    assert _exported(released_lowest.handshake.payload) == _exported(a)
    refill = await snoop_unit_env.offer(d, out_ready=0)
    assert refill.prediction.alloc is True
    assert refill.prediction.insert_index == 0
    assert refill.prediction.previous_release_index == 0
    phase_a_drain = await snoop_unit_env.drain(16)

    # Phase B: release a non-lowest slot (slot 1) while slot 0 is already free.
    await snoop_unit_env.reset()
    await snoop_unit_env.offer(a, out_ready=0)
    await snoop_unit_env.offer(b, out_ready=0)
    await snoop_unit_env.offer(c, out_ready=0)
    await snoop_unit_env.idle(out_ready=1)
    second_release = await snoop_unit_env.idle(out_ready=1)
    assert second_release.handshake is not None
    assert _exported(second_release.handshake.payload) == _exported(b)
    refill2 = await snoop_unit_env.offer(d, out_ready=0)
    assert refill2.prediction.alloc is True
    assert refill2.prediction.insert_index == 0
    assert refill2.prediction.previous_release_index == 1
    phase_b_drain = await snoop_unit_env.drain(16)

    expected = [_exported(a), _exported(b), _exported(c), _exported(d)] * 2
    actual = [_exported(hs.payload) for hs in snoop_unit_env.handshakes]
    snoop_unit_env.compare("M-ALLOC-LOWEST-SLOT", expected=expected, actual=actual)
    assert [
        _exported(r.handshake.payload)
        for r in phase_a_drain
        if r.handshake is not None
    ] == [_exported(b), _exported(c), _exported(d)]
    assert [
        _exported(r.handshake.payload)
        for r in phase_b_drain
        if r.handshake is not None
    ] == [_exported(c), _exported(d)]
    summary = await snoop_unit_env.finish()
    assert summary.accepted == 8
    assert summary.completed == 8
    assert summary.outstanding == 0


@pytest.mark.scenario("S-ALLOC-DEP-WAITING")
async def test_alloc_dep_waiting(snoop_unit_env):
    """A dependency-matched request is buffered waiting until a matching ack."""
    await snoop_unit_env.reset()
    wait_id = 0x3A1
    request = _req(
        set_=0x031,
        bank=0b10,
        tag=0x3101,
        repl_snp=1,
        snp_vec_0=1,
        txn_id=0x061,
        chi_opcode=0x26,
        ret_to_src=1,
    )
    entry = _match_entry(request, opcode=0x26, req_id=wait_id)

    write = await snoop_unit_env.offer(request, out_ready=1, resp_info={0: entry})
    assert write.prediction.dep_match is True
    assert write.prediction.can_flow is False
    assert write.actual_output.valid == 0
    assert write.prediction.alloc is True
    assert write.prediction.insert_index == 0
    assert write.handshake is None

    wait_window = [await snoop_unit_env.idle(out_ready=1) for _ in range(16)]
    assert [r for r in wait_window if r.handshake is not None] == []

    ack_cycle = await snoop_unit_env.idle(out_ready=1, ack=_ack(wait_id))
    assert ack_cycle.prediction.ack_unlock_index == 0
    assert ack_cycle.handshake is None
    emitted = await snoop_unit_env.idle(out_ready=1)
    assert emitted.handshake is not None
    assert emitted.handshake.source == "buffer"
    assert _exported(emitted.handshake.payload) == _exported(request)

    idle = await snoop_unit_env.drain(16)
    assert [r for r in idle if r.handshake is not None] == []

    snoop_unit_env.compare(
        "M-ALLOC-DEP-WAIT",
        expected=(0, 0),
        actual=(
            write.actual_output.valid,
            len([r for r in wait_window if r.handshake is not None]),
        ),
    )
    snoop_unit_env.compare(
        "M-ALLOC-DEP-AFTER-ACK",
        expected=_observed_record_from_request(request),
        actual=_observed_record(emitted.actual_output),
    )
    summary = await snoop_unit_env.finish()
    assert summary.accepted == 1
    assert summary.completed == 1
    assert summary.outstanding == 0


# ---------------------------------------------------------------------------
# FG-BUFFER / FC-CONCURRENCY
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-CONC-ISSUE-ALLOC")
async def test_conc_issue_alloc(snoop_unit_env):
    """Same cycle issues an old ready slot and buffers a new non-bypass request."""
    await snoop_unit_env.reset()
    old = _req(
        set_=0x041,
        bank=0b01,
        tag=0x4101,
        txn_id=0x071,
        chi_opcode=0x26,
        ret_to_src=1,
    )
    new = _req(
        set_=0x042,
        bank=0b10,
        tag=0x4201,
        txn_id=0x072,
        chi_opcode=0x07,
        ret_to_src=0,
    )

    await snoop_unit_env.offer(old, out_ready=0)
    same_cycle = await snoop_unit_env.offer(new, out_ready=1)
    assert same_cycle.prediction.alloc is True
    assert same_cycle.prediction.insert_index == 1
    assert same_cycle.prediction.bypass_handshake is False
    assert same_cycle.prediction.can_flow is False
    assert same_cycle.handshake is not None
    assert same_cycle.handshake.source == "buffer"
    assert _exported(same_cycle.handshake.payload) == _exported(old)
    assert _exported(same_cycle.actual_output) == _exported(old)

    later = await snoop_unit_env.idle(out_ready=1)
    assert later.handshake is not None
    assert later.handshake.source == "buffer"
    assert _exported(later.handshake.payload) == _exported(new)

    idle = await snoop_unit_env.drain(16)
    assert [r for r in idle if r.handshake is not None] == []

    snoop_unit_env.compare(
        "M-CONC-ISSUE-OLD",
        expected=_observed_record_from_request(old),
        actual=_observed_record(same_cycle.actual_output),
    )
    snoop_unit_env.compare(
        "M-CONC-NEW-BUFFERED",
        expected=[_exported(new)],
        actual=[_exported(later.handshake.payload)],
    )
    observed_sequence = [
        _exported(r.actual_output)
        for r in snoop_unit_env.results
        if r.handshake is not None
    ]
    snoop_unit_env.compare(
        "M-CONC-NO-REUSE",
        expected=[_exported(old), _exported(new)],
        actual=observed_sequence,
    )
    summary = await snoop_unit_env.finish()
    assert summary.accepted == 2
    assert summary.completed == 2
    assert summary.outstanding == 0


# ---------------------------------------------------------------------------
# FG-DEP / FC-DEP-ACK
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-DEP-ACK-MATCH")
async def test_dep_ack_match(snoop_unit_env):
    """A matching ack unlocks one waiting item, which then issues exactly once."""
    await snoop_unit_env.reset()
    wait_id = 0x4A1
    request = _req(
        set_=0x051,
        bank=0b11,
        tag=0x5101,
        repl_snp=1,
        snp_vec_0=1,
        txn_id=0x081,
        chi_opcode=0x0C,
        ret_to_src=1,
    )
    entry = _match_entry(request, opcode=0x0C, req_id=wait_id)

    await snoop_unit_env.offer(request, out_ready=1, resp_info={0: entry})
    pre_ack = [await snoop_unit_env.idle(out_ready=1) for _ in range(4)]
    assert [r for r in pre_ack if r.handshake is not None] == []

    ack_cycle = await snoop_unit_env.idle(out_ready=1, ack=_ack(wait_id))
    assert ack_cycle.prediction.ack_unlock_index == 0
    assert ack_cycle.handshake is None

    emitted = await snoop_unit_env.idle(out_ready=1)
    assert emitted.handshake is not None
    assert emitted.handshake.source == "buffer"
    assert _exported(emitted.handshake.payload) == _exported(request)

    idle = await snoop_unit_env.drain(16)
    assert [r for r in idle if r.handshake is not None] == []

    snoop_unit_env.compare(
        "M-DEP-ACK-MATCH-UNLOCK",
        expected=_observed_record_from_request(request),
        actual=_observed_record(emitted.actual_output),
    )
    summary = await snoop_unit_env.finish()
    assert summary.accepted == 1
    assert summary.completed == 1
    assert summary.outstanding == 0


@pytest.mark.scenario("S-DEP-ACK-NEG")
async def test_dep_ack_neg(snoop_unit_env):
    """Wrong-opcode, wrong-txnID and invalid acks never unlock a waiter."""
    await snoop_unit_env.reset()
    wait_id = 0x4B2
    request = _req(
        set_=0x052,
        bank=0b01,
        tag=0x5201,
        repl_snp=1,
        snp_vec_0=0,
        txn_id=0x082,
        chi_opcode=0x07,
        ret_to_src=0,
    )
    entry = _match_entry(request, opcode=0x07, req_id=wait_id)

    await snoop_unit_env.offer(request, out_ready=1, resp_info={0: entry})

    negative_acks = [
        ("opcode", _ack(wait_id, valid=1, opcode=0x01)),
        ("txnid", _ack(wait_id ^ 0x001, valid=1, opcode=0x02)),
        ("valid", _ack(wait_id, valid=0, opcode=0x02)),
    ]
    windows = {}
    for label, bad_ack in negative_acks:
        ack_cycle = await snoop_unit_env.idle(out_ready=1, ack=bad_ack)
        window = [ack_cycle] + [
            await snoop_unit_env.idle(out_ready=1) for _ in range(16)
        ]
        assert [r for r in window if r.handshake is not None] == [], label
        windows[label] = window

    # The waiter must still be alive: the correct ack unlocks it once.
    await snoop_unit_env.idle(out_ready=1, ack=_ack(wait_id, valid=1, opcode=0x02))
    emitted = await snoop_unit_env.idle(out_ready=1)
    assert emitted.handshake is not None
    assert _exported(emitted.handshake.payload) == _exported(request)

    idle = await snoop_unit_env.drain(16)
    assert [r for r in idle if r.handshake is not None] == []

    emitted_count = 1 if emitted.handshake is not None else 0
    for label, cell in (
        ("opcode", "M-DEP-ACK-OPCODE"),
        ("txnid", "M-DEP-ACK-TXNID"),
        ("valid", "M-DEP-ACK-VALID"),
    ):
        snoop_unit_env.compare(
            cell,
            expected=(0, 1),
            actual=(
                len([r for r in windows[label] if r.handshake is not None]),
                emitted_count,
            ),
        )
    summary = await snoop_unit_env.finish()
    assert summary.accepted == 1
    assert summary.completed == 1
    assert summary.outstanding == 0


@pytest.mark.scenario("S-DEP-ACK-MULTI")
async def test_dep_ack_multi(snoop_unit_env):
    """Two waiters sharing waitID unlock one-per-ack, lowest index first."""
    await snoop_unit_env.reset()
    wait_id = 0x4C3
    first = _req(
        set_=0x061,
        bank=0b00,
        tag=0x6101,
        repl_snp=1,
        snp_vec_0=1,
        txn_id=0x091,
        chi_opcode=0x26,
        ret_to_src=1,
    )
    second = _req(
        set_=0x061,
        bank=0b00,
        tag=0x6101,
        repl_snp=1,
        snp_vec_0=0,
        txn_id=0x092,
        chi_opcode=0x26,
        ret_to_src=0,
    )
    entry = _match_entry(first, opcode=0x26, req_id=wait_id)

    await snoop_unit_env.offer(first, out_ready=1, resp_info={0: entry})
    await snoop_unit_env.offer(second, out_ready=1, resp_info={0: entry})
    pre_ack = [await snoop_unit_env.idle(out_ready=1) for _ in range(4)]
    assert [r for r in pre_ack if r.handshake is not None] == []

    first_ack = await snoop_unit_env.idle(out_ready=1, ack=_ack(wait_id))
    assert first_ack.prediction.ack_matching_waiters == 2
    assert first_ack.prediction.ack_unlock_index == 0
    after_first = await snoop_unit_env.idle(out_ready=1)
    assert after_first.handshake is not None
    assert _exported(after_first.handshake.payload) == _exported(first)
    between = [await snoop_unit_env.idle(out_ready=1) for _ in range(16)]
    assert [r for r in between if r.handshake is not None] == []

    second_ack = await snoop_unit_env.idle(out_ready=1, ack=_ack(wait_id))
    assert second_ack.prediction.ack_unlock_index == 1
    after_second = await snoop_unit_env.idle(out_ready=1)
    assert after_second.handshake is not None
    assert _exported(after_second.handshake.payload) == _exported(second)

    idle = await snoop_unit_env.drain(16)
    assert [r for r in idle if r.handshake is not None] == []

    pre_ack_handshakes = [r for r in pre_ack if r.handshake is not None]
    between_handshakes = [r for r in between if r.handshake is not None]
    snoop_unit_env.compare(
        "M-DEP-ACK-ONE-PER-CYCLE",
        expected=(0, 1, [_exported(first)], 0, 1, [_exported(second)]),
        actual=(
            len(pre_ack_handshakes),
            int(after_first.handshake is not None),
            [_exported(after_first.handshake.payload)],
            len(between_handshakes),
            int(after_second.handshake is not None),
            [_exported(after_second.handshake.payload)],
        ),
    )
    summary = await snoop_unit_env.finish()
    assert summary.accepted == 2
    assert summary.completed == 2
    assert summary.outstanding == 0


# ---------------------------------------------------------------------------
# FG-DEP / FC-DEP-ACK (same-cycle write) and FC-DEP-MATCH
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-DEP-ACK-SAMECYCLE-WRITE")
async def test_dep_ack_samecycle_write(snoop_unit_env):
    """A matching ack does not unlock the slot written in the same cycle."""
    await snoop_unit_env.reset()
    wait_id = 0x4D4
    request = _req(
        set_=0x071,
        bank=0b10,
        tag=0x7101,
        repl_snp=1,
        snp_vec_0=1,
        txn_id=0x0A1,
        chi_opcode=0x0C,
        ret_to_src=1,
    )
    entry = _match_entry(request, opcode=0x0C, req_id=wait_id)

    write = await snoop_unit_env.offer(
        request, out_ready=1, resp_info={0: entry}, ack=_ack(wait_id)
    )
    assert write.prediction.dep_match is True
    assert write.prediction.alloc is True
    assert write.prediction.ack_matching_waiters == 0
    assert write.prediction.ack_unlock_index is None
    assert write.actual_output.valid == 0
    assert write.handshake is None

    after_write = [await snoop_unit_env.idle(out_ready=1) for _ in range(16)]
    assert [r for r in after_write if r.handshake is not None] == []

    later_ack = await snoop_unit_env.idle(out_ready=1, ack=_ack(wait_id))
    assert later_ack.prediction.ack_unlock_index == 0
    emitted = await snoop_unit_env.idle(out_ready=1)
    assert emitted.handshake is not None
    assert _exported(emitted.handshake.payload) == _exported(request)

    idle = await snoop_unit_env.drain(16)
    assert [r for r in idle if r.handshake is not None] == []

    snoop_unit_env.compare(
        "M-DEP-ACK-NEWWRITE",
        expected=(0, 1, _exported(request)),
        actual=(
            len([r for r in after_write if r.handshake is not None]),
            1 if emitted.handshake is not None else 0,
            _exported(emitted.actual_output),
        ),
    )
    summary = await snoop_unit_env.finish()
    assert summary.accepted == 1
    assert summary.completed == 1
    assert summary.outstanding == 0


@pytest.mark.scenario("S-DEP-MATCH-POS")
async def test_dep_match_pos(snoop_unit_env):
    """Positive dependency match for all three legal opcodes waits, then unlocks."""
    await snoop_unit_env.reset()
    cases = [
        (
            0,
            0x26,
            0x0A1,
            _req(
                set_=0x081,
                bank=0b00,
                tag=0x8101,
                repl_snp=1,
                snp_vec_0=1,
                txn_id=0x0B1,
                chi_opcode=0x26,
                ret_to_src=1,
            ),
        ),
        (
            1,
            0x07,
            0x0A2,
            _req(
                set_=0x082,
                bank=0b01,
                tag=0x8201,
                repl_snp=1,
                snp_vec_0=0,
                txn_id=0x0B2,
                chi_opcode=0x07,
                ret_to_src=0,
            ),
        ),
        (
            2,
            0x0C,
            0x0A3,
            _req(
                set_=0x083,
                bank=0b10,
                tag=0x8301,
                repl_snp=1,
                snp_vec_0=1,
                txn_id=0x0B3,
                chi_opcode=0x0C,
                ret_to_src=1,
            ),
        ),
    ]

    write_cycles = []
    for index, opcode, req_id, request in cases:
        entry = _match_entry(request, opcode=opcode, req_id=req_id)
        result = await snoop_unit_env.offer(request, out_ready=1, resp_info={index: entry})
        assert result.prediction.dep_match is True
        assert result.prediction.can_flow is False
        assert result.actual_output.valid == 0
        assert result.prediction.alloc is True
        assert result.handshake is None
        write_cycles.append(result)

    hold_window = [await snoop_unit_env.idle(out_ready=1) for _ in range(16)]
    assert [r for r in hold_window if r.handshake is not None] == []

    emitted = []
    for index, opcode, req_id, request in cases:
        ack_cycle = await snoop_unit_env.idle(out_ready=1, ack=_ack(req_id))
        assert ack_cycle.prediction.ack_unlock_index == index
        response_cycle = await snoop_unit_env.idle(out_ready=1)
        assert response_cycle.handshake is not None
        assert _exported(response_cycle.handshake.payload) == _exported(request)
        emitted.append(response_cycle)
        settle = [await snoop_unit_env.idle(out_ready=1) for _ in range(4)]
        assert [r for r in settle if r.handshake is not None] == []

    idle = await snoop_unit_env.drain(16)
    assert [r for r in idle if r.handshake is not None] == []

    snoop_unit_env.compare(
        "M-DEP-MATCH-NOBYPASS",
        expected=[(0, 0)] * 3,
        actual=[
            (r.actual_output.valid, int(r.handshake is not None))
            for r in write_cycles
        ],
    )
    snoop_unit_env.compare(
        "M-DEP-MATCH-HOLD",
        expected=0,
        actual=len([r for r in hold_window if r.handshake is not None]),
    )
    snoop_unit_env.compare(
        "M-DEP-MATCH-ACK-UNLOCK",
        expected=[_exported(request) for _, _, _, request in cases],
        actual=[_exported(r.actual_output) for r in emitted],
    )
    summary = await snoop_unit_env.finish()
    assert summary.accepted == 3
    assert summary.completed == 3
    assert summary.outstanding == 0


@pytest.mark.scenario("S-DEP-MATCH-NEG")
async def test_dep_match_neg(snoop_unit_env):
    """Every single dependency-negation condition still bypasses same-cycle."""
    await snoop_unit_env.reset()
    base = _req(
        set_=0x091,
        bank=0b01,
        tag=0x9101,
        repl_snp=1,
        snp_vec_0=1,
        txn_id=0x0C1,
        chi_opcode=0x26,
        ret_to_src=1,
    )

    checks = [
        (
            "M-DEP-MATCH-NEG-REPLSNP",
            _req(
                set_=base.set,
                bank=base.bank,
                tag=base.tag,
                repl_snp=0,
                snp_vec_0=1,
                txn_id=0x0C2,
                chi_opcode=0x26,
                ret_to_src=1,
            ),
            RespInfo(
                valid=1,
                set=base.set,
                tag=base.tag,
                opcode=0x26,
                req_id=0x0D1,
                w_compack=0,
            ),
        ),
        (
            "M-DEP-MATCH-NEG-VALID",
            _req(
                set_=base.set,
                bank=base.bank,
                tag=base.tag,
                repl_snp=1,
                snp_vec_0=1,
                txn_id=0x0C3,
                chi_opcode=0x26,
                ret_to_src=1,
            ),
            RespInfo(
                valid=0,
                set=base.set,
                tag=base.tag,
                opcode=0x26,
                req_id=0x0D2,
                w_compack=0,
            ),
        ),
        (
            "M-DEP-MATCH-NEG-TAGSET",
            _req(
                set_=base.set,
                bank=base.bank,
                tag=base.tag,
                repl_snp=1,
                snp_vec_0=1,
                txn_id=0x0C4,
                chi_opcode=0x26,
                ret_to_src=1,
            ),
            RespInfo(
                valid=1,
                set=base.set,
                tag=base.tag ^ 0x1,
                opcode=0x26,
                req_id=0x0D3,
                w_compack=0,
            ),
        ),
        (
            "M-DEP-MATCH-NEG-TAGSET",
            _req(
                set_=base.set,
                bank=base.bank,
                tag=base.tag,
                repl_snp=1,
                snp_vec_0=1,
                txn_id=0x0C5,
                chi_opcode=0x26,
                ret_to_src=1,
            ),
            RespInfo(
                valid=1,
                set=base.set ^ 0x1,
                tag=base.tag,
                opcode=0x26,
                req_id=0x0D4,
                w_compack=0,
            ),
        ),
        (
            "M-DEP-MATCH-NEG-OPCODE",
            _req(
                set_=base.set,
                bank=base.bank,
                tag=base.tag,
                repl_snp=1,
                snp_vec_0=1,
                txn_id=0x0C6,
                chi_opcode=0x26,
                ret_to_src=1,
            ),
            RespInfo(
                valid=1,
                set=base.set,
                tag=base.tag,
                opcode=0x01,
                req_id=0x0D5,
                w_compack=0,
            ),
        ),
        (
            "M-DEP-MATCH-NEG-WCOMPACK",
            _req(
                set_=base.set,
                bank=base.bank,
                tag=base.tag,
                repl_snp=1,
                snp_vec_0=1,
                txn_id=0x0C7,
                chi_opcode=0x26,
                ret_to_src=1,
            ),
            RespInfo(
                valid=1,
                set=base.set,
                tag=base.tag,
                opcode=0x26,
                req_id=0x0D6,
                w_compack=1,
            ),
        ),
    ]

    grouped = {}
    for cell, request, entry in checks:
        result = await snoop_unit_env.offer(request, out_ready=1, resp_info={0: entry})
        assert result.prediction.dep_match is False
        assert result.prediction.can_flow is True
        assert result.prediction.bypass_handshake is True
        assert result.response is not None
        assert result.response.source == "bypass"
        grouped.setdefault(cell, []).append(
            (_exported(request), _observed_record(result.actual_output))
        )

    idle = await snoop_unit_env.drain(16)
    assert [r for r in idle if r.handshake is not None] == []

    for cell, pairs in grouped.items():
        expected = [
            (1, payload, 0, 0, 1) for payload, _ in pairs
        ]
        actual = [observed for _, observed in pairs]
        snoop_unit_env.compare(cell, expected=expected, actual=actual)

    summary = await snoop_unit_env.finish()
    assert summary.accepted == 6
    assert summary.completed == 6
    assert summary.outstanding == 0


@pytest.mark.scenario("S-DEP-MATCH-MULTI")
async def test_dep_match_multi(snoop_unit_env):
    """Multiple matching respInfo slots use the lowest-index reqID as waitID."""
    await snoop_unit_env.reset()
    low_req_id = 0x2A2
    high_req_id = 0x5A5
    request = _req(
        set_=0x0A1,
        bank=0b01,
        tag=0xA101,
        repl_snp=1,
        snp_vec_0=1,
        txn_id=0x0E1,
        chi_opcode=0x26,
        ret_to_src=1,
    )
    low_entry = RespInfo(
        valid=1,
        set=request.set,
        tag=request.tag,
        opcode=0x26,
        req_id=low_req_id,
        w_compack=0,
    )
    high_entry = RespInfo(
        valid=1,
        set=request.set,
        tag=request.tag,
        opcode=0x07,
        req_id=high_req_id,
        w_compack=0,
    )

    write = await snoop_unit_env.offer(
        request, out_ready=1, resp_info={2: low_entry, 5: high_entry}
    )
    assert write.prediction.dep_match is True
    assert write.prediction.match_indices == (2, 5)
    assert write.prediction.wait_id == low_req_id
    assert write.actual_output.valid == 0
    assert write.handshake is None

    await snoop_unit_env.idle(out_ready=1, ack=_ack(high_req_id))
    wrong_window = [await snoop_unit_env.idle(out_ready=1) for _ in range(16)]
    assert [r for r in wrong_window if r.handshake is not None] == []

    await snoop_unit_env.idle(out_ready=1, ack=_ack(low_req_id))
    emitted = await snoop_unit_env.idle(out_ready=1)
    assert emitted.handshake is not None
    assert _exported(emitted.handshake.payload) == _exported(request)

    idle = await snoop_unit_env.drain(16)
    assert [r for r in idle if r.handshake is not None] == []

    snoop_unit_env.compare(
        "M-DEP-MATCH-LOWEST-REQID",
        expected=(0, 1, _exported(request)),
        actual=(
            len([r for r in wrong_window if r.handshake is not None]),
            1 if emitted.handshake is not None else 0,
            _exported(emitted.actual_output),
        ),
    )
    summary = await snoop_unit_env.finish()
    assert summary.accepted == 1
    assert summary.completed == 1
    assert summary.outstanding == 0


@pytest.mark.scenario("S-DEP-MATCH-MULTI")
async def test_dep_match_multi_slot14_15_priority(snoop_unit_env):
    """respInfo slots 14/15 match together and slot 14 supplies waitID."""
    await snoop_unit_env.reset()
    low_req_id = 0x7E4
    high_req_id = 0x7E5
    request = _req(
        set_=0x21E,
        bank=0b10,
        tag=0x21E0,
        repl_snp=1,
        snp_vec_0=1,
        txn_id=0x21E,
        chi_opcode=0x07,
        ret_to_src=1,
    )
    entries = {
        14: _match_entry(request, opcode=0x07, req_id=low_req_id),
        15: _match_entry(request, opcode=0x07, req_id=high_req_id),
    }

    write = await snoop_unit_env.offer(request, out_ready=1, resp_info=entries)
    assert write.prediction.dep_match is True
    assert write.prediction.match_indices == (14, 15)
    assert write.prediction.wait_id == low_req_id
    assert write.actual_output.valid == 0
    assert write.handshake is None

    await snoop_unit_env.idle(out_ready=1, ack=_ack(high_req_id))
    wrong_window = [await snoop_unit_env.idle(out_ready=1) for _ in range(16)]
    assert [r for r in wrong_window if r.handshake is not None] == []

    await snoop_unit_env.idle(out_ready=1, ack=_ack(low_req_id))
    emitted = await snoop_unit_env.idle(out_ready=1)
    assert emitted.handshake is not None
    assert _exported(emitted.handshake.payload) == _exported(request)

    idle = await snoop_unit_env.drain(16)
    assert [r for r in idle if r.handshake is not None] == []

    snoop_unit_env.compare(
        "M-DEP-MATCH-LOWEST-REQID",
        expected=(0, 1, _exported(request)),
        actual=(
            len([r for r in wrong_window if r.handshake is not None]),
            1 if emitted.handshake is not None else 0,
            _exported(emitted.actual_output),
        ),
    )
    summary = await snoop_unit_env.finish()
    assert summary.accepted == 1
    assert summary.completed == 1
    assert summary.outstanding == 0


@pytest.mark.scenario("S-DEP-ACK-MULTI")
async def test_dep_ack_multi_slot14_15_order(snoop_unit_env):
    """Waiters at slots 14/15 sharing waitID unlock one per ack in slot order."""
    await snoop_unit_env.reset()
    shared_wait_id = 0x7EF
    fillers = []
    for index in range(14):
        request = _req(
            set_=0x200 + index,
            bank=index & 0b11,
            tag=0x2000 + index,
            repl_snp=1,
            snp_vec_0=index & 1,
            txn_id=0x200 + index,
            chi_opcode=0x26,
            ret_to_src=index & 1,
        )
        entry = _match_entry(request, opcode=0x26, req_id=0x300 + index)
        write = await snoop_unit_env.offer(request, out_ready=1, resp_info={0: entry})
        assert write.prediction.dep_match is True
        assert write.prediction.alloc is True
        assert write.prediction.insert_index == index
        assert write.actual_output.valid == 0
        assert write.handshake is None
        fillers.append(request)

    first = _req(
        set_=0x21E,
        bank=0b10,
        tag=0x21E1,
        repl_snp=1,
        snp_vec_0=1,
        txn_id=0x21E,
        chi_opcode=0x07,
        ret_to_src=1,
    )
    second = _req(
        set_=0x21F,
        bank=0b11,
        tag=0x21F1,
        repl_snp=1,
        snp_vec_0=0,
        txn_id=0x21F,
        chi_opcode=0x0C,
        ret_to_src=0,
    )
    first_write = await snoop_unit_env.offer(
        first,
        out_ready=1,
        resp_info={14: _match_entry(first, opcode=0x07, req_id=shared_wait_id)},
    )
    assert first_write.prediction.insert_index == 14
    assert first_write.prediction.wait_id == shared_wait_id
    assert first_write.handshake is None

    second_write = await snoop_unit_env.offer(
        second,
        out_ready=1,
        resp_info={15: _match_entry(second, opcode=0x0C, req_id=shared_wait_id)},
    )
    assert second_write.prediction.insert_index == 15
    assert second_write.prediction.wait_id == shared_wait_id
    assert second_write.handshake is None

    first_ack = await snoop_unit_env.idle(out_ready=1, ack=_ack(shared_wait_id))
    assert first_ack.prediction.ack_matching_waiters == 2
    assert first_ack.prediction.ack_unlock_index == 14
    after_first = await snoop_unit_env.idle(out_ready=1)
    assert after_first.handshake is not None
    assert _exported(after_first.handshake.payload) == _exported(first)

    between = [await snoop_unit_env.idle(out_ready=1) for _ in range(16)]
    assert [r for r in between if r.handshake is not None] == []

    second_ack = await snoop_unit_env.idle(out_ready=1, ack=_ack(shared_wait_id))
    assert second_ack.prediction.ack_matching_waiters == 1
    assert second_ack.prediction.ack_unlock_index == 15
    after_second = await snoop_unit_env.idle(out_ready=1)
    assert after_second.handshake is not None
    assert _exported(after_second.handshake.payload) == _exported(second)

    idle = await snoop_unit_env.drain(16)
    assert [r for r in idle if r.handshake is not None] == []

    snoop_unit_env.compare(
        "M-DEP-ACK-ONE-PER-CYCLE",
        expected=(0, 1, _exported(first), 1, _exported(second)),
        actual=(
            len([r for r in between if r.handshake is not None]),
            1 if after_first.handshake is not None else 0,
            _exported(after_first.actual_output),
            1 if after_second.handshake is not None else 0,
            _exported(after_second.actual_output),
        ),
    )
    summary = await snoop_unit_env.finish(allow_outstanding=True)
    assert summary.offered == 16
    assert summary.accepted == 16
    assert summary.completed == 2
    assert summary.outstanding == 14
    assert summary.outstanding_uids == tuple(range(14))
    assert len(fillers) == 14


# ---------------------------------------------------------------------------
# FG-BUFFER / FC-BUFFER-ISSUE
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-ISSUE-RR-DRAIN")
async def test_issue_rr_drain(snoop_unit_env):
    """Round-robin drain order, rate, release and cross-grant state updates."""
    await snoop_unit_env.reset()
    phase1 = [
        _req(
            set_=0x100 + i,
            bank=i & 0b11,
            tag=0x1000 + i,
            snp_vec_0=i & 1,
            txn_id=0x100 + i,
            chi_opcode=0x26,
            ret_to_src=i & 1,
        )
        for i in range(5)
    ]
    for request in phase1:
        await snoop_unit_env.offer(request, out_ready=0)
    drain1 = await snoop_unit_env.drain(16)
    emitted1 = [r for r in drain1 if r.handshake is not None]
    assert [_exported(r.handshake.payload) for r in emitted1] == [
        _exported(r) for r in phase1
    ]
    assert [r for r in drain1[5:] if r.handshake is not None] == []

    await snoop_unit_env.reset()
    phase2 = [
        _req(
            set_=0x200 + i,
            bank=i & 0b11,
            tag=0x2000 + i,
            snp_vec_0=i & 1,
            txn_id=0x200 + i,
            chi_opcode=0x0C,
            ret_to_src=i & 1,
        )
        for i in range(3)
    ]
    new_item = _req(
        set_=0x209,
        bank=0b11,
        tag=0x2009,
        snp_vec_0=1,
        txn_id=0x209,
        chi_opcode=0x0C,
        ret_to_src=1,
    )
    for request in phase2:
        await snoop_unit_env.offer(request, out_ready=0)
    first_release = await snoop_unit_env.idle(out_ready=1)
    assert first_release.handshake is not None
    assert _exported(first_release.handshake.payload) == _exported(phase2[0])
    add_item = await snoop_unit_env.offer(new_item, out_ready=0)
    assert add_item.prediction.alloc is True
    assert add_item.prediction.previous_release_index == 0
    drain2 = await snoop_unit_env.drain(16)
    emitted2 = [r for r in drain2 if r.handshake is not None]
    expected2 = [
        _exported(phase2[1]),
        _exported(phase2[2]),
        _exported(new_item),
    ]
    assert [_exported(r.handshake.payload) for r in emitted2] == expected2
    assert [r for r in drain2[3:] if r.handshake is not None] == []

    all_emitted = [_exported(hs.payload) for hs in snoop_unit_env.handshakes]
    expected_order = [_exported(r) for r in phase1 + phase2] + [
        _exported(new_item)
    ]
    snoop_unit_env.compare("M-ISSUE-RR-ORDER", expected=expected_order, actual=all_emitted)

    accepted_count = len(snoop_unit_env.accepted_results())
    emitted_count = len(snoop_unit_env.handshakes)
    distinct_emitted = len(
        {(hs.uid, _exported(hs.payload)) for hs in snoop_unit_env.handshakes}
    )
    snoop_unit_env.compare(
        "M-ISSUE-COUNT-ONCE",
        expected=(9, 9, 9),
        actual=(accepted_count, emitted_count, distinct_emitted),
    )
    snoop_unit_env.compare(
        "M-ISSUE-RATE",
        expected=([1] * 5 + [0] * 11, [1] * 3 + [0] * 13),
        actual=(
            [int(r.handshake is not None) for r in drain1],
            [int(r.handshake is not None) for r in drain2],
        ),
    )
    snoop_unit_env.compare(
        "M-ISSUE-RELEASE",
        expected=(sorted(expected_order), 9),
        actual=(sorted(all_emitted), distinct_emitted),
    )
    summary = await snoop_unit_env.finish()
    assert summary.accepted == 9
    assert summary.completed == 9
    assert summary.outstanding == 0


@pytest.mark.scenario("S-ISSUE-BACKPRESSURE")
async def test_issue_backpressure(snoop_unit_env):
    """Backpressure holds the presented payload stable, then resumes once."""
    await snoop_unit_env.reset()
    first = _req(
        set_=0x111,
        bank=0b01,
        tag=0x1101,
        txn_id=0x111,
        chi_opcode=0x26,
        ret_to_src=1,
    )
    second = _req(
        set_=0x112,
        bank=0b10,
        tag=0x1201,
        txn_id=0x112,
        chi_opcode=0x07,
        ret_to_src=0,
    )

    await snoop_unit_env.offer(first, out_ready=0)
    await snoop_unit_env.offer(second, out_ready=0)
    stall = [await snoop_unit_env.idle(out_ready=0) for _ in range(4)]
    assert all(r.actual_output.valid == 1 for r in stall)
    assert all(_exported(r.actual_output) == _exported(first) for r in stall)
    assert all(r.handshake is None for r in stall)

    release = await snoop_unit_env.idle(out_ready=1)
    assert release.handshake is not None
    assert _exported(release.handshake.payload) == _exported(first)

    stall2 = [await snoop_unit_env.idle(out_ready=0) for _ in range(4)]
    assert all(r.actual_output.valid == 1 for r in stall2)
    assert all(_exported(r.actual_output) == _exported(second) for r in stall2)
    assert all(r.handshake is None for r in stall2)

    release2 = await snoop_unit_env.idle(out_ready=1)
    assert release2.handshake is not None
    assert _exported(release2.handshake.payload) == _exported(second)

    idle = await snoop_unit_env.drain(16)
    assert [r for r in idle if r.handshake is not None] == []

    snoop_unit_env.compare(
        "M-ISSUE-BP-HOLD",
        expected=(
            [(1, _exported(first))] * 4,
            [(1, _exported(second))] * 4,
        ),
        actual=(
            [(r.actual_output.valid, _exported(r.actual_output)) for r in stall],
            [(r.actual_output.valid, _exported(r.actual_output)) for r in stall2],
        ),
    )
    snoop_unit_env.compare(
        "M-ISSUE-BP-RESUME",
        expected=([_exported(first)], [_exported(second)]),
        actual=(
            [_exported(release.actual_output)],
            [_exported(release2.actual_output)],
        ),
    )
    summary = await snoop_unit_env.finish()
    assert summary.accepted == 2
    assert summary.completed == 2
    assert summary.outstanding == 0


@pytest.mark.scenario("S-ISSUE-BACKPRESSURE")
async def test_issue_backpressure_ack_unlock_hold(snoop_unit_env):
    """Horizontal hold must survive an ack unlocking a lower-index waiter."""
    await snoop_unit_env.reset()
    waiters = []
    for index in range(5):
        request = _req(
            set_=0x180 + index,
            bank=index & 0b11,
            tag=0x1800 + index,
            repl_snp=1,
            snp_vec_0=index & 1,
            txn_id=0x180 + index,
            chi_opcode=0x26,
            ret_to_src=index & 1,
        )
        entry = _match_entry(request, opcode=0x26, req_id=0x380 + index)
        write = await snoop_unit_env.offer(request, out_ready=0, resp_info={0: entry})
        assert write.prediction.alloc is True
        assert write.handshake is None
        waiters.append((request, 0x380 + index))

    ready = _req(
        set_=0x1FF,
        bank=0b11,
        tag=0x1FFF,
        repl_snp=0,
        snp_vec_0=1,
        txn_id=0x1FF,
        chi_opcode=0x07,
        ret_to_src=1,
    )
    staged = await snoop_unit_env.offer(ready, out_ready=0)
    assert staged.prediction.alloc is True
    assert staged.prediction.insert_index == 5
    stalled = await snoop_unit_env.idle(out_ready=0)
    assert stalled.actual_output.valid == 1
    assert _exported(stalled.actual_output) == _exported(ready)

    ack_cycle = await snoop_unit_env.idle(out_ready=0, ack=_ack(waiters[0][1]))
    assert ack_cycle.prediction.ack_unlock_index == 0
    assert ack_cycle.handshake is None
    assert _exported(ack_cycle.actual_output) == _exported(ready)

    # The stalled payload (slot 5) must not be preempted by the newly unlocked
    # lower-index slot 0 while io_out_ready stays low.
    held_after_ack = await snoop_unit_env.idle(out_ready=0)
    assert held_after_ack.actual_output.valid == 1
    assert _exported(held_after_ack.actual_output) == _exported(ready)


# ---------------------------------------------------------------------------
# FG-BUFFER / FC-BUFFER-FULL (open: gap cells, observed but uncertain)
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-FULL-DROP-17TH")
@pytest.mark.uncertain(
    reason=(
        "FC-BUFFER-FULL is open: silent drop of the 17th request and the "
        "upstream send guarantee are unconfirmed"
    ),
    reference="docs/spec/verification/snoop_unit.md#FC-BUFFER-FULL",
)
async def test_full_drop_17th(snoop_unit_env):
    """A 17th request to a full ready buffer is never emitted in bounded window."""
    await snoop_unit_env.reset()
    fillers = [
        _req(
            set_=0x300 + i,
            bank=i & 0b11,
            tag=0x3000 + i,
            snp_vec_0=i & 1,
            txn_id=0x300 + i,
            chi_opcode=0x26,
            ret_to_src=i & 1,
        )
        for i in range(16)
    ]
    overflow = _req(
        set_=0x3FF,
        bank=0b11,
        tag=0x3FFF,
        snp_vec_0=1,
        txn_id=0x3FF,
        chi_opcode=0x0C,
        ret_to_src=1,
    )
    for request in fillers:
        result = await snoop_unit_env.offer(request, out_ready=0)
        assert result.prediction.alloc is True
        assert result.handshake is None

    rejected = await snoop_unit_env.offer(overflow, out_ready=0)
    assert rejected.prediction.alloc is False
    assert rejected.prediction.bypass_handshake is False
    assert rejected.handshake is None
    assert _exported(rejected.actual_output) == _exported(fillers[0])

    drain = await snoop_unit_env.drain(16)
    emitted = [_exported(r.handshake.payload) for r in drain if r.handshake is not None]
    assert emitted == [_exported(r) for r in fillers]
    idle = await snoop_unit_env.drain(16)
    assert [r for r in idle if r.handshake is not None] == []
    assert _exported(overflow) not in [
        _exported(hs.payload) for hs in snoop_unit_env.handshakes
    ]
    summary = await snoop_unit_env.finish()
    assert summary.offered == 17
    assert summary.accepted == 16
    assert summary.completed == 16
    assert summary.unaccepted == 1
    assert summary.outstanding == 0


@pytest.mark.scenario("S-FULL-SAMECYCLE-RELEASE")
@pytest.mark.uncertain(
    reason=(
        "FC-BUFFER-FULL is open: same-cycle release non-reuse is candidate "
        "behaviour pending owner confirmation"
    ),
    reference="docs/spec/verification/snoop_unit.md#FC-BUFFER-FULL",
)
async def test_full_samecycle_release(snoop_unit_env):
    """Full-buffer same-cycle release rejects the 17th; slot frees next cycle."""
    await snoop_unit_env.reset()
    fillers = [
        _req(
            set_=0x400 + i,
            bank=i & 0b11,
            tag=0x4000 + i,
            snp_vec_0=i & 1,
            txn_id=0x400 + i,
            chi_opcode=0x26,
            ret_to_src=i & 1,
        )
        for i in range(16)
    ]
    overflow = _req(
        set_=0x4FF,
        bank=0b11,
        tag=0x4FFF,
        snp_vec_0=1,
        txn_id=0x4FF,
        chi_opcode=0x0C,
        ret_to_src=1,
    )
    for request in fillers:
        await snoop_unit_env.offer(request, out_ready=0)

    same_cycle = await snoop_unit_env.offer(overflow, out_ready=1)
    assert same_cycle.prediction.alloc is False
    assert same_cycle.handshake is not None
    assert _exported(same_cycle.handshake.payload) == _exported(fillers[0])

    drain = await snoop_unit_env.drain(16)
    emitted = [_exported(r.handshake.payload) for r in drain if r.handshake is not None]
    assert emitted == [_exported(r) for r in fillers[1:]]
    idle = await snoop_unit_env.drain(16)
    assert [r for r in idle if r.handshake is not None] == []
    assert _exported(overflow) not in [
        _exported(hs.payload) for hs in snoop_unit_env.handshakes
    ]

    # The slot freed in the same cycle becomes usable on the following cycle.
    followup = _req(
        set_=0x4AA,
        bank=0b10,
        tag=0x4AAA,
        snp_vec_0=1,
        txn_id=0x4AA,
        chi_opcode=0x07,
        ret_to_src=1,
    )
    alloc_next = await snoop_unit_env.offer(followup, out_ready=0)
    assert alloc_next.prediction.alloc is True
    assert alloc_next.prediction.insert_index == 0
    after = await snoop_unit_env.drain(16)
    assert [
        _exported(r.handshake.payload)
        for r in after
        if r.handshake is not None
    ] == [_exported(followup)]

    summary = await snoop_unit_env.finish()
    assert summary.offered == 18
    assert summary.accepted == 17
    assert summary.completed == 17
    assert summary.unaccepted == 1
    assert summary.outstanding == 0


@pytest.mark.scenario("S-FULL-BYPASS-WHEN-FULL")
async def test_full_bypass_when_full(snoop_unit_env):
    """A full all-waiting buffer still allows a no-dependency same-cycle bypass."""
    await snoop_unit_env.reset()
    waiters = [
        _req(
            set_=0x500 + i,
            bank=i & 0b11,
            tag=0x5000 + i,
            repl_snp=1,
            snp_vec_0=i & 1,
            txn_id=0x500 + i,
            chi_opcode=0x26,
            ret_to_src=i & 1,
        )
        for i in range(16)
    ]
    for i, request in enumerate(waiters):
        entry = _match_entry(request, opcode=0x26, req_id=0x600 + i)
        write = await snoop_unit_env.offer(request, out_ready=1, resp_info={0: entry})
        assert write.prediction.dep_match is True
        assert write.prediction.alloc is True
        assert write.actual_output.valid == 0
        assert write.handshake is None

    bypass_req = _req(
        set_=0x5FF,
        bank=0b11,
        tag=0x5FFF,
        repl_snp=0,
        snp_vec_0=1,
        txn_id=0x5FF,
        chi_opcode=0x07,
        ret_to_src=1,
    )
    bypass = await snoop_unit_env.offer(bypass_req, out_ready=1)
    assert bypass.prediction.can_flow is True
    assert bypass.prediction.dep_match is False
    assert bypass.prediction.bypass_handshake is True
    assert bypass.prediction.alloc is False
    assert bypass.handshake is not None
    assert bypass.handshake.source == "bypass"

    idle = await snoop_unit_env.drain(16)
    assert [r for r in idle if r.handshake is not None] == []

    snoop_unit_env.compare(
        "M-FULL-BYPASS-NOREADY",
        expected=_observed_record_from_request(bypass_req),
        actual=_observed_record(bypass.actual_output),
    )
    summary = await snoop_unit_env.finish(allow_outstanding=True)
    assert summary.offered == 17
    assert summary.accepted == 17
    assert summary.completed == 1
    assert summary.outstanding == 16
    assert summary.outstanding_uids == tuple(range(16))


# ---------------------------------------------------------------------------
# FG-OUT / FC-OUT-HANDSHAKE
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-OUT-HANDSHAKE")
async def test_out_handshake(snoop_unit_env):
    """Handshake counting, valid independence from ready and source selection."""
    await snoop_unit_env.reset()
    bypass_req = _req(
        set_=0x601,
        bank=0b01,
        tag=0x6101,
        txn_id=0x601,
        chi_opcode=0x26,
        ret_to_src=1,
    )
    first = _req(
        set_=0x602,
        bank=0b10,
        tag=0x6201,
        txn_id=0x602,
        chi_opcode=0x07,
        ret_to_src=0,
    )
    second = _req(
        set_=0x603,
        bank=0b11,
        tag=0x6301,
        txn_id=0x603,
        chi_opcode=0x0C,
        ret_to_src=1,
    )

    bypass = await snoop_unit_env.offer(bypass_req, out_ready=1)
    assert bypass.handshake is not None
    assert bypass.handshake.source == "bypass"
    assert _exported(bypass.handshake.payload) == _exported(bypass_req)

    offer_first = await snoop_unit_env.offer(first, out_ready=0)
    offer_second = await snoop_unit_env.offer(second, out_ready=0)
    hold = [await snoop_unit_env.idle(out_ready=0) for _ in range(2)]
    hold_cycles = [offer_first, offer_second, *hold]
    assert all(r.actual_output.valid == 1 for r in hold_cycles)
    assert all(r.handshake is None for r in hold_cycles)
    assert all(_exported(r.actual_output) == _exported(first) for r in hold_cycles)

    drain1 = await snoop_unit_env.idle(out_ready=1)
    drain2 = await snoop_unit_env.idle(out_ready=1)
    assert drain1.handshake is not None
    assert _exported(drain1.handshake.payload) == _exported(first)
    assert drain2.handshake is not None
    assert _exported(drain2.handshake.payload) == _exported(second)
    idle = await snoop_unit_env.drain(16)
    assert [r for r in idle if r.handshake is not None] == []

    valid_ready_edges = sum(
        1
        for r in snoop_unit_env.results
        if r.actual_output.valid and r.frame.out_ready
    )
    snoop_unit_env.compare(
        "M-OUT-VALID-INDEP-READY",
        expected=([(1, _exported(first))] * len(hold_cycles)),
        actual=[
            (r.actual_output.valid, _exported(r.actual_output))
            for r in hold_cycles
        ],
    )
    snoop_unit_env.compare(
        "M-OUT-HANDSHAKE-COUNT",
        expected=(3, 3, 0),
        actual=(
            valid_ready_edges,
            len(snoop_unit_env.handshakes),
            sum(1 for r in hold_cycles if r.handshake is not None),
        ),
    )
    snoop_unit_env.compare(
        "M-OUT-SOURCE-SELECT",
        expected=[
            ("bypass", _exported(bypass_req)),
            ("buffer", _exported(first)),
            ("buffer", _exported(second)),
        ],
        actual=[
            (hs.source, _exported(hs.payload)) for hs in snoop_unit_env.handshakes
        ],
    )
    summary = await snoop_unit_env.finish()
    assert summary.accepted == 3
    assert summary.completed == 3
    assert summary.outstanding == 0


@pytest.mark.scenario("S-OUT-CONST-FIELDS")
async def test_out_const_fields(snoop_unit_env):
    """Both bypass and buffered handshakes carry fwdNID=fwdTxnID=0, dnsd=1."""
    await snoop_unit_env.reset()
    bypass_req = _req(
        set_=0x701,
        bank=0b01,
        tag=0x7101,
        snp_vec_0=1,
        txn_id=0x701,
        chi_opcode=0x26,
        ret_to_src=1,
    )
    buffered_req = _req(
        set_=0x702,
        bank=0b10,
        tag=0x7201,
        snp_vec_0=0,
        txn_id=0x702,
        chi_opcode=0x07,
        ret_to_src=0,
    )

    bypass = await snoop_unit_env.offer(bypass_req, out_ready=1)
    await snoop_unit_env.offer(buffered_req, out_ready=0)
    buffered = await snoop_unit_env.idle(out_ready=1)
    idle = await snoop_unit_env.drain(16)
    assert [r for r in idle if r.handshake is not None] == []
    assert bypass.handshake is not None
    assert buffered.handshake is not None

    snoop_unit_env.compare(
        "M-OUT-CONST-FWD",
        expected=[(0, 0), (0, 0)],
        actual=[
            (bypass.actual_output.fwd_nid, bypass.actual_output.fwd_txn_id),
            (buffered.actual_output.fwd_nid, buffered.actual_output.fwd_txn_id),
        ],
    )
    snoop_unit_env.compare(
        "M-OUT-CONST-DNSD",
        expected=[1, 1],
        actual=[
            bypass.actual_output.do_not_go_to_sd,
            buffered.actual_output.do_not_go_to_sd,
        ],
    )
    assert _exported(bypass.actual_output) == _exported(bypass_req)
    assert _exported(buffered.actual_output) == _exported(buffered_req)
    summary = await snoop_unit_env.finish()
    assert summary.accepted == 2
    assert summary.completed == 2
    assert summary.outstanding == 0


# ---------------------------------------------------------------------------
# FG-RESET
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-RESET-CANCEL")
@pytest.mark.uncertain(
    reason=(
        "FC-RESET is inferred: cancellation timing and reset assertion edge "
        "lack independent documentation"
    ),
    reference="docs/spec/verification/snoop_unit.md#FC-RESET",
)
async def test_reset_cancel(snoop_unit_env):
    """Async reset cancels ready and waiting in-flight entries with no residual."""
    await snoop_unit_env.reset()
    ready_a = _req(set_=0x801, tag=0x8101, txn_id=0x801, chi_opcode=0x26, ret_to_src=1)
    ready_b = _req(set_=0x802, tag=0x8201, txn_id=0x802, chi_opcode=0x07, ret_to_src=0)
    waiting = _req(
        set_=0x803,
        tag=0x8301,
        repl_snp=1,
        txn_id=0x803,
        chi_opcode=0x0C,
        ret_to_src=1,
    )

    await snoop_unit_env.offer(ready_a, out_ready=0)
    await snoop_unit_env.offer(ready_b, out_ready=0)
    entry = _match_entry(waiting, opcode=0x0C, req_id=0x900)
    await snoop_unit_env.offer(waiting, out_ready=0, resp_info={0: entry})
    assert [r for r in snoop_unit_env.results if r.handshake is not None] == []

    reset_cycles = await snoop_unit_env.reset()
    assert reset_cycles[0].prediction.cancelled_uids == (0, 1, 2)
    assert reset_cycles[0].actual_output.valid == 0

    after_reset = [await snoop_unit_env.idle(out_ready=1) for _ in range(16)]
    assert [r for r in after_reset if r.handshake is not None] == []

    new_req = _req(set_=0x804, tag=0x8401, txn_id=0x804, chi_opcode=0x26, ret_to_src=1)
    emitted = await snoop_unit_env.offer(new_req, out_ready=1)
    assert emitted.handshake is not None
    assert emitted.handshake.source == "bypass"
    assert _exported(emitted.handshake.payload) == _exported(new_req)

    idle = await snoop_unit_env.drain(16)
    assert [r for r in idle if r.handshake is not None] == []
    summary = await snoop_unit_env.finish()
    assert summary.offered == 4
    assert summary.accepted == 4
    assert summary.completed == 1
    assert summary.cancelled == 3
    assert summary.outstanding == 0


@pytest.mark.scenario("S-RESET-BYPASS-DURING")
@pytest.mark.uncertain(
    reason=(
        "FC-RESET is inferred: whether reset must gate combinational bypass "
        "or constrain inputs is unconfirmed"
    ),
    reference="docs/spec/verification/snoop_unit.md#FC-RESET",
)
async def test_reset_bypass_during(snoop_unit_env):
    """Combinational bypass is not gated by reset assertion (candidate rule)."""
    await snoop_unit_env.reset()
    req_a = _req(set_=0x901, bank=0b01, tag=0x9101, txn_id=0x901, chi_opcode=0x26, ret_to_src=1)
    req_b = _req(set_=0x902, bank=0b10, tag=0x9201, txn_id=0x902, chi_opcode=0x07, ret_to_src=0)
    req_c = _req(set_=0x903, bank=0b11, tag=0x9301, txn_id=0x903, chi_opcode=0x0C, ret_to_src=1)
    req_d = _req(set_=0x904, bank=0b00, tag=0x9401, txn_id=0x904, chi_opcode=0x26, ret_to_src=0)

    r_a = await snoop_unit_env.cycle(req_a, out_ready=0, reset=1)
    r_b = await snoop_unit_env.cycle(req_b, out_ready=1, reset=1)
    r_c = await snoop_unit_env.cycle(req_c, out_ready=0, reset=1)
    r_idle = await snoop_unit_env.cycle(None, out_ready=1, reset=1)
    r_d = await snoop_unit_env.cycle(req_d, out_ready=1, reset=1)

    assert (r_a.actual_output.valid, _exported(r_a.actual_output)) == (1, _exported(req_a))
    assert r_a.handshake is None
    assert (r_b.actual_output.valid, _exported(r_b.actual_output)) == (1, _exported(req_b))
    assert r_b.handshake is not None and r_b.handshake.source == "bypass"
    assert (r_c.actual_output.valid, _exported(r_c.actual_output)) == (1, _exported(req_c))
    assert r_c.handshake is None
    assert r_idle.actual_output.valid == 0
    assert r_idle.handshake is None
    assert (r_d.actual_output.valid, _exported(r_d.actual_output)) == (1, _exported(req_d))
    assert r_d.handshake is not None and r_d.handshake.source == "bypass"

    release = [await snoop_unit_env.idle(out_ready=1) for _ in range(16)]
    assert [r for r in release if r.handshake is not None] == []

    post_req = _req(set_=0x905, tag=0x9501, txn_id=0x905, chi_opcode=0x07, ret_to_src=1)
    post = await snoop_unit_env.offer(post_req, out_ready=1)
    assert post.handshake is not None
    assert post.handshake.source == "bypass"
    assert _exported(post.handshake.payload) == _exported(post_req)

    idle = await snoop_unit_env.drain(16)
    assert [r for r in idle if r.handshake is not None] == []
    summary = await snoop_unit_env.finish()
    assert summary.offered == 5
    assert summary.accepted == 3
    assert summary.completed == 3
    assert summary.unaccepted == 2
    assert summary.outstanding == 0


@pytest.mark.scenario("S-RESET-POST-EMPTY")
async def test_reset_post_empty(snoop_unit_env):
    """After reset release the DUT works from empty: bypass then buffered once."""
    await snoop_unit_env.reset()
    bypass_req = _req(
        set_=0xA01,
        bank=0b01,
        tag=0xA101,
        txn_id=0xA01,
        chi_opcode=0x26,
        ret_to_src=1,
    )
    buffered_req = _req(
        set_=0xA02,
        bank=0b10,
        tag=0xA201,
        txn_id=0xA02,
        chi_opcode=0x07,
        ret_to_src=0,
    )

    bypass = await snoop_unit_env.offer(bypass_req, out_ready=1)
    assert bypass.prediction.bypass_handshake is True
    assert bypass.handshake is not None
    assert bypass.handshake.source == "bypass"

    write = await snoop_unit_env.offer(buffered_req, out_ready=0)
    assert write.prediction.alloc is True
    assert write.prediction.insert_index == 0
    assert write.handshake is None

    buffered = await snoop_unit_env.idle(out_ready=1)
    assert buffered.handshake is not None
    assert buffered.handshake.source == "buffer"
    idle = await snoop_unit_env.drain(16)
    assert [r for r in idle if r.handshake is not None] == []

    snoop_unit_env.compare(
        "M-RESET-POST-EMPTY",
        expected=[
            ("bypass", _exported(bypass_req)),
            ("buffer", _exported(buffered_req)),
        ],
        actual=[
            (bypass.handshake.source, _exported(bypass.handshake.payload)),
            (buffered.handshake.source, _exported(buffered.handshake.payload)),
        ],
    )
    summary = await snoop_unit_env.finish()
    assert summary.accepted == 2
    assert summary.completed == 2
    assert summary.outstanding == 0
