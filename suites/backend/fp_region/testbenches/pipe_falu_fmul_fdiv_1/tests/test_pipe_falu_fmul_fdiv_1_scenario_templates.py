"""Scenario-level real tests for the active ``IssuePipeFaluFmulFdiv_1`` cases.

Stage 14.1 implements the essential active scenarios with real legal stimulus on
the registered native DUT, an independent expectation from the input history
(OR-INPUT) and the confirmed ``P-*`` contract (OR-DOC), same-edge snapshot
comparison and a bounded completion obligation.

Execution-path selection uses the producer encoding ``fuType[11]`` (FALU),
``fuType[12]`` (FMUL/FMA), ``fuType[14]`` (FDIV) and ``opcode[5]`` (FMA). That
encoding is still ``R-ENCODING``/open, so these tests only claim the independently
derivable structural obligations (event count, identity, phase ordering and
response polarity). Numeric ``data``/``fflags`` exactness stays in the deferred
``S-NUM-ORACLE`` gap and is never asserted here.

A table drives and drains every case through ``env.cycle`` so flush, cancel,
read-return and writeback channels can be set in the intended cycle. Every
snapshot is read from the same rising edge; the helper functions below never read
the live DUT outside ``env.cycle``.

Deferred / open-oracle scenarios keep an explicit failing placeholder so an
unimplemented entry can never pass by accident. Those entries are filled by the
later batches of this stage; they are not evidence.
"""

from __future__ import annotations

import pytest

from suites.backend.fp_region.testbenches.pipe_falu_fmul_fdiv_1.env import Uop

# Producer path-selection encoding (R-ENCODING open; see module docstring).
FALU = 1 << 11
FMUL = 1 << 12
FDIV = 1 << 14
FMA_OPCODE = 1 << 5
DIV_OPCODE = 0b0110  # opcode[3]=0 (div), opcode[2:1]=3 (f64)
SQRT_OPCODE = 0b1110  # opcode[3]=1 (sqrt), opcode[2:1]=3 (f64)


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------


def _uop(rob, **kwargs):
    """Build a complete uop with a robIdx value and explicit overrides."""
    return Uop.minimal(rob_idx_value=rob, **kwargs)


async def _emit(env, uop, extra=None):
    """Drive one entry cycle carrying ``uop`` plus optional extra pin values."""
    values = uop.to_pins()
    if extra:
        values.update(extra)
    return await env.cycle(values)


async def _drain(env, cycles, extra=None):
    """Drive ``cycles`` idle (optionally overridden) entry cycles."""
    out = []
    for _ in range(cycles):
        out.append(await env.cycle(extra or {}))
    return out


async def _drain_until(env, predicate, max_cycles, extra=None):
    """Drive idle cycles until ``predicate`` holds or the bound is reached."""
    out = []
    for _ in range(max_cycles):
        snap = await env.cycle(extra or {})
        out.append(snap)
        if predicate(snap):
            break
    return out


def _ex0_rob(snap):
    """Return the ex0 mirror robIdx value when valid, else ``None``."""
    if snap.ex0_valid() != 1:
        return None
    return int(snap.ex0_ctrl()["out_ex0_bits_ctrl_robIdx_value"])


def _writeback_robs(snaps):
    return [
        s.writeback().rob_idx_value
        for s in snaps
        if s.writeback().rob_valid == 1
    ]


def _wb_indices(snaps, rob):
    return [
        i
        for i, s in enumerate(snaps)
        if s.writeback().rob_valid == 1 and s.writeback().rob_idx_value == rob
    ]


def _assert_resp_silent(resp):
    assert resp.fail == 0, "response must not report fail"
    assert resp.success == 0, "response must not report success"
    assert resp.src_cancel == (0, 0, 0), "response must not report a source cancel"


# ---------------------------------------------------------------------------
# G-FLUSH - flush cancellation of in-flight uops
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-FLUSH-CANCEL")
async def test_flush_cancel(pipe_falu_fmul_fdiv_1__env):
    """A flush hit clears the mid/younger uops while the older uop drains.

    Three FALU uops (robIdx 0x10/0x20/0x30, all write-enabled) are kept one stage
    apart.  With the older uop in the second stage and the mid uop in the entry
    stage, a flush at robIdx 0x1F (same flag, isFormer 0, level 0) matches the
    mid and the new entry by the documented wrap compare, but not the older uop.

    Independent expectation (OR-DOC P-FLUSH): the flushed uops produce no ex0
    mirror and no writeback; the older uop keeps going and writes back exactly
    once; the flush itself adds no ``*Resp.fail``/``srcCancel``.
    """
    env = pipe_falu_fmul_fdiv_1__env
    await env.reset()

    old = _uop(0x10, fuType=FALU, fpWen=1, pdest=0x01, latency=0)
    mid = _uop(0x20, fuType=FALU, fpWen=1, pdest=0x02, latency=0)
    new = _uop(0x30, fuType=FALU, fpWen=1, pdest=0x03, latency=0)

    snaps = [await _emit(env, old), await _emit(env, mid)]
    flush = {
        "in_flush_valid": 1,
        "in_flush_bits_level": 0,
        "in_flush_bits_robIdx_flag": 0,
        "in_flush_bits_robIdx_value": 0x1F,
        "in_flush_bits_robIdx_isFormer": 0,
    }
    values = new.to_pins()
    values.update(flush)
    snaps.append(await env.cycle(values))
    snaps.extend(await _drain(env, 8))

    ex0_robs = [r for r in (_ex0_rob(s) for s in snaps) if r is not None]
    assert ex0_robs == [0x10], (
        "flush must leave only the older uop at ex0, saw %s" % (ex0_robs,)
    )

    _assert_resp_silent(snaps[2].resp("out_is0Resp"))

    wb_robs = _writeback_robs(snaps)
    assert wb_robs == [0x10], (
        "only the surviving old uop may write back, saw %s" % (wb_robs,)
    )

    assert await env.finish() is True


# ---------------------------------------------------------------------------
# G-SRC-CANCEL - per-source cancellation (filled in a later batch)
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-SRC-LD-CANCEL")
async def test_src_ld_cancel(pipe_falu_fmul_fdiv_1__env):
    """Load cancel on a source sets srcCancel at its bypass-delay level.

    Per-source legal stimulus points ``bypassSource_i`` at load channel 0 (index
    4) and asserts ``in_ldCancel_0_ld2Cancel`` in the cycle matching the bypass
    delay: delay 2 hits the entry level (registered cancel), delay 1 the second
    level, delay 0 the execute level.  Independent expectation (OR-DOC
    P-SRC-CANCEL): the same-level ``srcCancel_i`` is set while the uop does not
    advance and never writes back; an uncancelled control writes back once.
    """
    env = pipe_falu_fmul_fdiv_1__env
    await env.reset()

    cases = [
        (0x90, 0, 2, 0),
        (0x91, 1, 1, 1),
        (0x92, 2, 0, 2),
    ]
    for rob, src, delay, cancel_cycle in cases:
        uop = _uop(
            rob,
            fuType=FALU,
            fpWen=1,
            pdest=0x60 + src,
            latency=0,
            fpRen_0=1 if src == 0 else 0,
            fpRen_1=1 if src == 1 else 0,
            fpRen_2=1 if src == 2 else 0,
            **{"bypassDelay_%d" % src: delay},
            **{"bypassSource_%d" % src: 4},
        )
        snaps = []
        for c in range(6):
            extra = {"in_ldCancel_0_ld2Cancel": 1} if c == cancel_cycle else {}
            if c == 0:
                snaps.append(await _emit(env, uop, extra))
            else:
                snaps.append(await env.cycle(extra))

        prefix = {2: "out_is0Resp", 1: "out_is1Resp", 0: "out_ex0Resp"}[delay]
        idx = {2: 1, 1: 2, 0: 3}[delay]
        resp = snaps[idx].resp(prefix)
        assert resp.src_cancel[src] == 1, (
            "source %d delay %d: expected %s srcCancel_%d at cycle %d"
            % (src, delay, prefix, src, idx)
        )
        assert resp.fail == 1, "cancelled uop must report fail at its level"
        assert all(
            not (s.writeback().rob_valid == 1 and s.writeback().rob_idx_value == rob)
            for s in snaps
        ), "a source-cancelled uop must not write back"
        assert all(_ex0_rob(s) != rob for s in snaps)

    control = _uop(
        0x93,
        fuType=FALU,
        fpWen=1,
        pdest=0x63,
        latency=0,
        fpRen_0=1,
        bypassDelay_0=2,
        bypassSource_0=4,
    )
    snaps = [await _emit(env, control)]
    snaps.extend(await _drain(env, 6))
    assert len(_wb_indices(snaps, 0x93)) == 1, "uncancelled control must write back once"
    assert await env.finish() is True


@pytest.mark.scenario("S-SRC-EX0-FAILFB")
async def test_src_ex0_fail_feedback(pipe_falu_fmul_fdiv_1__env):
    """ex0 fail feedback cancels only the source whose delayed index matches.

    Source 0 is positioned at delay 0 with bypass index 0.  Driving
    ``in_ex0RespFailLat1_0`` in the is0 cycle cancels source 0; driving an unused
    index (1) is the non-matching control that must not cancel and must still
    write back once.  Independent expectation (OR-DOC P-SRC-CANCEL): the matched
    source sets is0 srcCancel_0 and fail with no writeback; the control keeps
    success and writes back once.
    """
    env = pipe_falu_fmul_fdiv_1__env
    await env.reset()

    matched = _uop(
        0x94, fuType=FALU, fpWen=1, pdest=0x64, latency=0,
        bypassDelay_0=0, bypassSource_0=0, fpRen_0=1,
    )
    snaps = [await _emit(env, matched)]
    snaps.append(await env.cycle({"in_ex0RespFailLat1_0": 1}))
    snaps.extend(await _drain(env, 5))
    assert snaps[1].resp("out_is0Resp").src_cancel[0] == 1
    assert snaps[1].resp("out_is0Resp").fail == 1
    assert all(
        not (s.writeback().rob_valid == 1 and s.writeback().rob_idx_value == 0x94)
        for s in snaps
    )
    assert all(_ex0_rob(s) != 0x94 for s in snaps)

    control = _uop(
        0x95, fuType=FALU, fpWen=1, pdest=0x65, latency=0,
        bypassDelay_0=0, bypassSource_0=0, fpRen_0=1,
    )
    snaps = [await _emit(env, control)]
    snaps.append(await env.cycle({"in_ex0RespFailLat1_1": 1}))
    snaps.extend(await _drain(env, 5))
    assert snaps[1].resp("out_is0Resp").src_cancel[0] == 0
    assert len(_wb_indices(snaps, 0x95)) == 1, (
        "non-matching feedback must allow one write-back"
    )
    assert await env.finish() is True


@pytest.mark.scenario("S-SRC-IS0RDFAIL")
async def test_src_is0_rd_fail(pipe_falu_fmul_fdiv_1__env):
    """is0RdFail raises is0Resp.fail and blocks progress, never a srcCancel.

    ``in_is0RdFail`` is asserted in the is0-valid cycle of a write-enabled FALU
    uop.  Independent expectation (OR-DOC P-SRC-CANCEL/P-ENTRY): is0Resp.fail=1
    with srcCancel 0; the uop does not enter the second stage and never writes
    back; is0RdFail must not be widened into any srcCancel.
    """
    env = pipe_falu_fmul_fdiv_1__env
    await env.reset()

    uop = _uop(0x96, fuType=FALU, fpWen=1, pdest=0x66, latency=0)
    snaps = [await _emit(env, uop)]
    snaps.append(await env.cycle({"in_is0RdFail": 1}))
    snaps.extend(await _drain(env, 5))

    resp = snaps[1].resp("out_is0Resp")
    assert resp.fail == 1, "is0RdFail must set is0Resp.fail"
    assert resp.src_cancel == (0, 0, 0), "is0RdFail must not become a srcCancel"
    assert all(_ex0_rob(s) != 0x96 for s in snaps), "failed entry must not advance"
    assert all(
        not (s.writeback().rob_valid == 1 and s.writeback().rob_idx_value == 0x96)
        for s in snaps
    )
    assert await env.finish() is True


@pytest.mark.scenario("S-SRC-FMAWAIT")
async def test_src_fma_wait(pipe_falu_fmul_fdiv_1__env):
    """FMA third-source wait: unmet cancels, met permits progress.

    Unmet: ``fmaSrc3Wait=1`` with no matching M2 write-back sets
    is0Resp.srcCancel_2 and produces no write-back.  Met: the same uop with a
    matching ``in_fpWbM2Vec_0`` write-back in the is0 cycle does not cancel and
    reaches a write-back.  Independent expectation from OR-DOC P-FMA / OR-INPUT.
    The FMA write-back count is tracked separately by BUG-001; this scenario only
    claims the wait/cancel polarity, so "met" asserts at least one write-back
    with the FMA identity rather than exact-once.
    """
    env = pipe_falu_fmul_fdiv_1__env
    await env.reset()

    unmet = _uop(
        0x97, fuType=FMUL, opcode=FMA_OPCODE, fpWen=1, pdest=0x67,
        latency=0, fmaSrc3Wait=1, bypassSource_2=0, psrc_2=0x78,
    )
    snaps = [await _emit(env, unmet)]
    snaps.extend(await _drain(env, 8))
    assert snaps[1].resp("out_is0Resp").src_cancel[2] == 1, (
        "unmet FMA third-source wait must cancel src2"
    )
    assert all(
        not (s.writeback().rob_valid == 1 and s.writeback().rob_idx_value == 0x97)
        for s in snaps
    ), "unmet wait must not write back"

    met = _uop(
        0x98, fuType=FMUL, opcode=FMA_OPCODE, fpWen=1, pdest=0x68,
        latency=0, fmaSrc3Wait=1, bypassSource_2=0, psrc_2=0x79,
    )
    m2 = {"in_fpWbM2Vec_0_wen": 1, "in_fpWbM2Vec_0_pdest": 0x79}
    snaps = [await _emit(env, met)]
    snaps.append(await env.cycle(m2))
    snaps.extend(await _drain(env, 10))
    assert snaps[1].resp("out_is0Resp").src_cancel[2] == 0, (
        "met FMA third-source wait must not cancel"
    )
    assert any(
        s.writeback().rob_valid == 1 and s.writeback().rob_idx_value == 0x98
        for s in snaps
    ), "met wait must permit a write-back"
    assert await env.finish() is True


# ---------------------------------------------------------------------------
# G-BYPASS-READ - bypass selection and floating-point read requests
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-BYPASS-SELECT")
async def test_bypass_select(pipe_falu_fmul_fdiv_1__env):
    """Per-source bypass stimulus plus the externally observable read request.

    For each source the test sets ``fpRen=1`` and walks ``bypassDelay`` 0/1/2
    with writeback indices 0..6 covered on one source, driving distinguishably
    different ``in_fpWb0Next``/``in_fpWb0``/``in_is1FpRdDataNext`` values.

    Independent expectation (OR-DOC P-READ/P-BYPASS): ``out_is0FpRdAddr_i_ren``
    is 1 exactly when ``fpRen_i=1`` and ``bypassDelay_i[1]=1``, with addr/robIdx/
    chanelIdx equal to the input history, and it is not re-issued.

    Observation limit: the top-level ``out_ex0_bits_data_src_*`` mirror is the
    registered ``in_is1FpRdDataNext_*`` value, so it carries the read-return data
    (not the FEX2 bypass selection). Writeback-delay selection is therefore only
    visible through numeric results (``S-NUM-ORACLE``, open) and is not claimed
    here; this test records the mirror rule explicitly.
    """
    env = pipe_falu_fmul_fdiv_1__env
    await env.reset()

    data = {
        0: 0x1111111111111111,
        1: 0x2222222222222222,
        2: 0x3333333333333333,
    }
    wb_extra = {}
    for idx in range(7):
        wb_extra["in_fpWb0Next_%d" % idx] = 0xB000000000000000 + idx
        wb_extra["in_fpWb0_%d" % idx] = 0xC000000000000000 + idx
    read_extra = {
        "in_is1FpRdDataNext_0_data": data[0],
        "in_is1FpRdDataNext_1_data": data[1],
        "in_is1FpRdDataNext_2_data": data[2],
    }
    extra = {**wb_extra, **read_extra}

    cases = [(src, delay, 0) for delay in (0, 1, 2) for src in range(3)]
    cases += [(0, 2, idx) for idx in range(7)]

    for n, (src, delay, idx) in enumerate(cases):
        rob = 0x80 + n
        uop = _uop(
            rob,
            fpRen_0=1 if src == 0 else 0,
            fpRen_1=1 if src == 1 else 0,
            fpRen_2=1 if src == 2 else 0,
            **{"bypassDelay_%d" % src: delay},
            **{"bypassSource_%d" % src: idx},
            **{"psrc_%d" % src: 0x40 + n},
        )
        snaps = [await _emit(env, uop, extra)]
        snaps.extend(await _drain(env, 5, extra))

        ren = sum(s.read_requests()[src][0] for s in snaps)
        expected_ren = 1 if delay >= 2 else 0
        assert ren == expected_ren, (
            "source %d delay %d: expected ren=%d, observed %d"
            % (src, delay, expected_ren, ren)
        )
        if expected_ren:
            requests = [
                (i, s.read_requests()[src])
                for i, s in enumerate(snaps)
                if s.read_requests()[src][0] == 1
            ]
            assert len(requests) == 1, "read request must not be re-issued"
            _, req = requests[0]
            assert req[1] == 0x40 + n, "read addr must equal psrc"
            assert req[3] == rob, "read robIdx value must equal the uop identity"
            assert req[2] == 0, "read robIdx flag must equal the input flag"
            assert req[5] == 0, "read chanelIdx must equal the input chanelIdx"

        ex0 = [s for s in snaps if s.ex0_valid() == 1]
        assert ex0, "the uop must reach the ex0 mirror"
        assert ex0[0].ex0_src()[src] == data[src], (
            "ex0 data mirror must carry the registered read-return value"
        )

    assert await env.finish() is True


@pytest.mark.scenario("S-BYPASS-FPREN0")
async def test_bypass_fpren0(pipe_falu_fmul_fdiv_1__env):
    """fpRen=0 suppresses the read request; the internal net-zero is not exposed.

    One source has ``fpRen=0`` while a second enabled source requests a read and
    non-zero writeback/read data is driven.

    Independent expectation (OR-DOC P-BYPASS/P-READ): ``out_is0FpRdAddr_i_ren``
    is 0 for the disabled source and 1 for the enabled read source. The FEX2
    net-zero policy for ``fpRen=0`` is applied inside FEX2 and only affects
    numeric results, so it is not observable at the top-level ports; the
    top-level ``out_ex0_bits_data_src_*`` is the raw registered read-return, not
    the gated net. That numeric effect stays in ``S-NUM-ORACLE`` and is not
    claimed here.
    """
    env = pipe_falu_fmul_fdiv_1__env
    await env.reset()

    raw0 = 0xDEAD000000000000
    raw1 = 0xBEEF000000000000
    uop = _uop(
        0x60,
        fpRen_0=0,
        fpRen_1=1,
        bypassDelay_0=2,
        bypassDelay_1=2,
        bypassSource_0=0,
        bypassSource_1=0,
        psrc_0=0x55,
        psrc_1=0x56,
    )
    extra = {
        "in_is1FpRdDataNext_0_data": raw0,
        "in_is1FpRdDataNext_1_data": raw1,
    }
    snaps = [await _emit(env, uop, extra)]
    snaps.extend(await _drain(env, 5, extra))

    ren0 = sum(s.read_requests()[0][0] for s in snaps)
    ren1 = sum(s.read_requests()[1][0] for s in snaps)
    assert ren0 == 0, "fpRen=0 source must not issue a read request"
    assert ren1 == 1, "the enabled read source must issue exactly one request"

    ex0 = [s for s in snaps if s.ex0_valid() == 1]
    assert ex0, "the uop must reach the ex0 mirror"
    # Observation fact: the mirror registers the raw read-return, so fpRen=0 does
    # not zero this port. The FEX2 net-zero is a numeric-only effect (gap).
    assert ex0[0].ex0_src()[0] == raw0

    assert await env.finish() is True


@pytest.mark.scenario("S-READ-REQ")
async def test_read_req(pipe_falu_fmul_fdiv_1__env):
    """A needed read issues one request and the next-cycle data reaches ex0.

    Source 0 is ``fpRen=1`` with ``bypassDelay=2`` (register-read path). The test
    checks the same/delayed request identity and that the read-return data is used
    at ex0 without a re-issue; the other two ports must stay quiet.
    """
    env = pipe_falu_fmul_fdiv_1__env
    await env.reset()

    rob = 0x61
    chanel = 5
    psrc = 0x66
    ret = 0xABCD000000000000
    uop = _uop(
        rob,
        fpRen_0=1,
        bypassDelay_0=2,
        bypassSource_0=0,
        psrc_0=psrc,
        chanelIdx=chanel,
    )
    extra = {"in_is1FpRdDataNext_0_data": ret}
    snaps = [await _emit(env, uop, extra)]
    snaps.extend(await _drain(env, 6, extra))

    requests = [
        (i, s.read_requests()[0])
        for i, s in enumerate(snaps)
        if s.read_requests()[0][0] == 1
    ]
    assert len(requests) == 1, "needed read must issue exactly one request"
    req_index, req = requests[0]
    ren, addr, rob_flag, rob_value, is_former, chan = req
    assert ren == 1
    assert addr == psrc, "read addr must equal psrc"
    assert rob_value == rob, "read robIdx value must equal the uop robIdx"
    assert rob_flag == 0, "read robIdx flag must equal the input flag"
    assert is_former == 0, "read robIdx isFormer must equal the input"
    assert chan == chanel, "read chanelIdx must equal the uop chanelIdx"

    ex0 = [s for s in snaps if s.ex0_valid() == 1]
    assert len(ex0) == 1, "the uop must appear at ex0 exactly once"
    assert ex0[0].ex0_src()[0] == ret, "returned read data must reach the ex0 mirror"

    assert all(
        s.read_requests()[0][0] == 0 for s in snaps[req_index + 2:]
    ), "the read request must not be re-issued after the data is used"
    for port in (1, 2):
        assert all(
            s.read_requests()[port][0] == 0 for s in snaps
        ), "unrequested read ports must stay at ren=0"

    assert await env.finish() is True


# ---------------------------------------------------------------------------
# G-WAKEUP - M2/M4 wake-up generation (filled in a later batch)
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-WAKEUP-FIXED")
async def test_wakeup_fixed(pipe_falu_fmul_fdiv_1__env):
    """Fixed-latency M2 at cycle L+1 and FMA M4 match the write-back identity.

    Independent expectation (OR-DOC P-WAKEUP + OR-INPUT pdest): a fpWen uop with
    latency L in {1,2,3} produces one M2 wake-up whose pdest equals the uop pdest
    at cycle L+1 (entry/second/execute stage respectively); an FMA produces an M4
    wake-up with matching pdest and isLoad constant 0.  Numeric data is not
    judged here.
    """
    env = pipe_falu_fmul_fdiv_1__env
    await env.reset()

    for lat in (1, 2, 3):
        rob = 0xA0 + lat
        pdest = 0x70 + lat
        uop = _uop(rob, fuType=FMUL, opcode=0, fpWen=1, pdest=pdest, latency=lat)
        snaps = [await _emit(env, uop)]
        snaps.extend(await _drain(env, 6))
        exp = lat + 1
        assert snaps[exp].wakeup_m2() == (1, pdest), (
            "latency %d: expected M2 wake-up (1,0x%02X) at cycle %d, saw %s"
            % (lat, pdest, exp, snaps[exp].wakeup_m2())
        )

    fma = _uop(0xA4, fuType=FMUL, opcode=FMA_OPCODE, fpWen=1, pdest=0x74, latency=0)
    snaps = [await _emit(env, fma)]
    snaps.extend(await _drain(env, 6))
    m4 = [s.wakeup_m4() for s in snaps if s.wakeup_m4()[0] == 1]
    assert m4, "FMA must raise an M4 wake-up"
    assert all(v == (1, 0x74, 0) for v in m4), "M4 must match pdest and isLoad=0"
    assert await env.finish() is True


@pytest.mark.scenario("S-WAKEUP-FDIV-BUSYTABLE")
async def test_wakeup_fdiv_busytable(pipe_falu_fmul_fdiv_1__env):
    """busyTableEmpty gates the FDIV completion M2 wake-up; write-back remains.

    Two runs issue one FDIV each: with ``in_busyTableEmpty=1`` the completion
    produces an M2 wake-up carrying the FDIV pdest, and with ``=0`` that wake-up
    is suppressed while the result still writes back through fpWbNext/robWbNext.
    Independent expectation (OR-DOC P-WAKEUP).  FDIV/M2 priority over the fixed
    path is not asserted because the exact completion cycle is R-FDIV-LAT open.
    """
    env = pipe_falu_fmul_fdiv_1__env
    await env.reset()

    async def run(busy):
        rob = 0xB0 + busy
        pdest = 0x80 + busy
        uop = _uop(rob, fuType=FDIV, opcode=DIV_OPCODE, fpWen=1, pdest=pdest, latency=0)
        extra = {"in_busyTableEmpty": busy}
        snaps = [await _emit(env, uop, extra)]
        snaps.extend(
            await _drain_until(
                env,
                lambda s: s.writeback().rob_valid == 1
                and s.writeback().rob_idx_value == rob,
                500,
                extra,
            )
        )
        return pdest, rob, snaps

    pdest1, rob1, snaps1 = await run(1)
    assert any(
        s.wakeup_m2()[0] == 1 and s.wakeup_m2()[1] == pdest1 for s in snaps1
    ), "busyTableEmpty=1 must allow the FDIV M2 wake-up"
    assert len(_wb_indices(snaps1, rob1)) == 1, "FDIV must still write back once"

    await env.reset()
    pdest0, rob0, snaps0 = await run(0)
    assert not any(
        s.wakeup_m2()[0] == 1 and s.wakeup_m2()[1] == pdest0 for s in snaps0
    ), "busyTableEmpty=0 must suppress the FDIV completion M2 wake-up"
    wb0 = _wb_indices(snaps0, rob0)
    assert len(wb0) == 1, (
        "busyTableEmpty=0 FDIV result must still write back; cycles=%d "
        "ex0_success=%s all_wb_robs=%s"
        % (
            len(snaps0),
            [s.resp("out_ex0Resp").success for s in snaps0 if _ex0_rob(s) == rob0],
            sorted(
                {
                    s.writeback().rob_idx_value
                    for s in snaps0
                    if s.writeback().rob_valid == 1
                }
            ),
        )
    )
    assert await env.finish() is True


@pytest.mark.scenario("S-WAKEUP-LOADM4")
async def test_wakeup_load_m4(pipe_falu_fmul_fdiv_1__env):
    """load-M4 cancel (wait=2) suppresses the same-cycle M2 wake-up.

    A latency=3 FMA with ``fmaSrc3LoadM4=1`` and ``fmaSrc3Wait=2`` (third source
    on load channel 0) raises a fixed M2 wake-up at ex0.  When the load cancel is
    asserted in the ex1 cycle, ``~ex1LoadM4Cancel`` masks that M2 wake-up to 0 and
    ``out_ex1Resp`` reports fail/srcCancel_2; without the cancel the M2 wake-up is
    visible.  Independent expectation (OR-DOC P-WAKEUP).  The completion write-back
    of the cancelled FMA add chain is not claimed here (FMA path is tracked by
    BUG-001); the exact ex1 timing follows the documented load-M4 wait=2 path.
    """
    env = pipe_falu_fmul_fdiv_1__env
    await env.reset()

    async def run(with_cancel):
        rob = 0xC0 + with_cancel
        pdest = 0x90 + with_cancel
        uop = _uop(
            rob,
            fuType=FMUL,
            opcode=FMA_OPCODE,
            fpWen=1,
            pdest=pdest,
            latency=3,
            fmaSrc3Wait=2,
            fmaSrc3LoadM4=1,
            fpRen_2=1,
            bypassDelay_2=2,
            bypassSource_2=4,
            psrc_2=0x99,
        )
        extra = {"in_fpWbM2Vec_4_wen": 1, "in_fpWbM2Vec_4_pdest": 0x99}
        snaps = [await _emit(env, uop, extra)]
        for c in range(1, 7):
            cycle_extra = dict(extra)
            if with_cancel and c == 4:
                cycle_extra["in_ldCancel_0_ld2Cancel"] = 1
            snaps.append(await env.cycle(cycle_extra))
        return pdest, snaps

    pdest_c, snaps_c = await run(1)
    assert snaps_c[4].wakeup_m2()[0] == 0, "ex1LoadM4Cancel must mask the M2 wake-up"
    assert snaps_c[4].resp("out_ex1Resp").fail == 1
    assert snaps_c[4].resp("out_ex1Resp").src_cancel[2] == 1

    pdest_n, snaps_n = await run(0)
    assert snaps_n[4].wakeup_m2() == (1, pdest_n), (
        "without the load cancel the M2 wake-up must appear"
    )
    assert await env.finish() is True


@pytest.mark.scenario("S-WAKEUP-OR")
async def test_wakeup_or(pipe_falu_fmul_fdiv_1__env):
    """Multiple fixed-latency M2 events in one cycle OR their pdest.

    A latency=2 uop (is1 stage) and a latency=1 uop (is0 stage) are aligned so
    both contribute to the same registered M2 wake-up cycle.  Independent
    expectation (OR-DOC P-WAKEUP): the single ``out_fpWbM2Wakeup`` carries the
    bitwise OR of the two pdests.  FDIV-vs-fixed priority is not asserted because
    the FDIV completion cycle is R-FDIV-LAT open.
    """
    env = pipe_falu_fmul_fdiv_1__env
    await env.reset()

    a = _uop(0x9A, fuType=FMUL, opcode=0, fpWen=1, pdest=0x11, latency=2)
    b = _uop(0x9B, fuType=FMUL, opcode=0, fpWen=1, pdest=0x22, latency=1)
    snaps = [await _emit(env, a), await _emit(env, b)]
    snaps.extend(await _drain(env, 5))

    assert snaps[3].wakeup_m2() == (1, 0x33), (
        "two same-cycle fixed M2 events must OR their pdest, saw %s"
        % (snaps[3].wakeup_m2(),)
    )
    assert await env.finish() is True


# ---------------------------------------------------------------------------
# G-WRITEBACK - write-back count, identity and absence of extra writes
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-WB-SINGLE")
async def test_wb_single(pipe_falu_fmul_fdiv_1__env):
    """Each uncancelled non-FMA uop writes back exactly once with its identity.

    FALU (latency 0), FMUL (latency 1) and FDIV uops are issued in separate runs;
    independent expectation (OR-INPUT identity + OR-DOC P-RESULT): exactly one
    fpWbNext/robWbNext write-back per uop with matching pdest/robIdx.  The FMA
    exact-once rule is covered by S-FMA-CHAIN and currently tracked by BUG-001,
    so it is not re-asserted here.
    """
    env = pipe_falu_fmul_fdiv_1__env
    await env.reset()

    falu = _uop(0xA5, fuType=FALU, fpWen=1, pdest=0xA0, latency=0)
    snaps = [await _emit(env, falu)]
    snaps.extend(await _drain(env, 6))
    wb = _wb_indices(snaps, 0xA5)
    assert len(wb) == 1, "FALU must write back exactly once, saw %s" % (wb,)
    assert snaps[wb[0]].writeback().fp_pdest == 0xA0

    fmul = _uop(0xA6, fuType=FMUL, opcode=0, fpWen=1, pdest=0xA1, latency=1)
    snaps = [await _emit(env, fmul)]
    snaps.extend(await _drain(env, 7))
    wb = _wb_indices(snaps, 0xA6)
    assert len(wb) == 1, "FMUL must write back exactly once, saw %s" % (wb,)
    assert snaps[wb[0]].writeback().fp_pdest == 0xA1

    fdiv = _uop(0xA7, fuType=FDIV, opcode=DIV_OPCODE, fpWen=1, pdest=0xA2, latency=0)
    snaps = [await _emit(env, fdiv)]
    snaps.extend(
        await _drain_until(
            env,
            lambda s: s.writeback().rob_valid == 1 and s.writeback().rob_idx_value == 0xA7,
            500,
            {"in_busyTableEmpty": 1},
        )
    )
    snaps.extend(await _drain(env, 2, {"in_busyTableEmpty": 1}))
    wb = _wb_indices(snaps, 0xA7)
    assert len(wb) == 1, "FDIV must write back exactly once, saw %s" % (wb,)
    assert snaps[wb[0]].writeback().fp_pdest == 0xA2
    assert await env.finish() is True


@pytest.mark.scenario("S-WB-NOEXTRA")
async def test_wb_noextra(pipe_falu_fmul_fdiv_1__env):
    """Flushed, source-cancelled and failed uops never write back.

    One normal FALU uop is the positive control (exactly one write-back).  A
    flushed uop, an is0RdFail uop and an FDIV busy-failed uop are each driven in
    the same run and must contribute no write-back.  Independent expectation
    (OR-DOC P-FLUSH/P-SRC-CANCEL/P-FDIV): write-back count equals the number of
    successful uops.
    """
    env = pipe_falu_fmul_fdiv_1__env
    await env.reset()

    snaps = []

    # Positive control: one normal FALU uop must write back exactly once.
    normal = _uop(0x10, fuType=FALU, fpWen=1, pdest=0xB0, latency=0)
    snaps.append(await _emit(env, normal))

    # Flushed uop: a flush strictly older than its robIdx drops it at its level.
    flushed = _uop(0x20, fuType=FALU, fpWen=1, pdest=0xB1, latency=0)
    snaps.append(await _emit(env, flushed))
    flush = {
        "in_flush_valid": 1,
        "in_flush_bits_level": 0,
        "in_flush_bits_robIdx_flag": 0,
        "in_flush_bits_robIdx_value": 0x18,
        "in_flush_bits_robIdx_isFormer": 0,
    }
    snaps.append(await env.cycle({**flushed.to_pins(), **flush}))

    # Source-cancelled uop: is0RdFail blocks progress with no write-back.
    rd_fail = _uop(0x30, fuType=FALU, fpWen=1, pdest=0xB2, latency=0)
    snaps.append(await _emit(env, rd_fail))
    snaps.append(await env.cycle({"in_is0RdFail": 1}))

    # Busy-failed divide: second divide fails while the unit is busy.
    d1 = _uop(0x40, fuType=FDIV, opcode=DIV_OPCODE, fpWen=1, pdest=0xB3, latency=0)
    d2 = _uop(0x41, fuType=FDIV, opcode=DIV_OPCODE, fpWen=1, pdest=0xB4, latency=0)
    snaps.append(await _emit(env, d1))
    snaps.append(await _emit(env, d2))
    snaps.extend(await _drain(env, 12, {"in_busyTableEmpty": 1}))

    assert len(_wb_indices(snaps, 0x10)) == 1, "normal uop must write back exactly once"
    bad = {0x20, 0x30, 0x41}
    leaked = [
        s.writeback().rob_idx_value
        for s in snaps
        if s.writeback().rob_valid == 1 and s.writeback().rob_idx_value in bad
    ]
    assert not leaked, "cancelled/flushed/busy-failed uops must not write back, saw %s" % (
        leaked,
    )
    assert await env.finish() is True


# ---------------------------------------------------------------------------
# G-EXEC - per-unit latency / chain structure (numeric exactness elsewhere)
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-FALU-LAT")
async def test_falu_lat(pipe_falu_fmul_fdiv_1__env):
    """FALU latency 0/1 writes back once, never before ex0 admission.

    Two FALU uops (``fuType[11]``, ``fpWen=1``) with latency 0 and 1 are issued in
    separate runs.  Independent expectation (OR-DOC P-FALU): each produces exactly
    one writeback at its latency phase with matching pdest/robIdx, not before its
    ex0 mirror, and ``is0``/``is1`` success stay 0.  Numeric exactness is
    ``S-NUM-ORACLE`` (open).
    """
    env = pipe_falu_fmul_fdiv_1__env
    await env.reset()

    rel = {}
    for lat in (0, 1):
        rob = 0x62 + lat
        pdest = 0x30 + lat
        uop = _uop(rob, fuType=FALU, fpWen=1, pdest=pdest, latency=lat)
        snaps = [await _emit(env, uop)]
        snaps.extend(await _drain(env, 7))

        ex0 = [i for i, s in enumerate(snaps) if _ex0_rob(s) == rob]
        assert len(ex0) == 1, "latency %d: uop must reach ex0 once" % lat
        wb = _wb_indices(snaps, rob)
        assert len(wb) == 1, (
            "latency %d: expected exactly one writeback, saw %s" % (lat, wb)
        )
        assert wb[0] >= ex0[0], "result must not precede ex0 admission"
        assert snaps[wb[0]].writeback().fp_wen == 1
        assert snaps[wb[0]].writeback().fp_pdest == pdest

        for s in snaps:
            assert s.resp("out_is0Resp").success == 0
            assert s.resp("out_is1Resp").success == 0

        rel[lat] = wb[0]

    assert rel[0] <= rel[1], "latency 0 must not complete after latency 1"
    assert await env.finish() is True


@pytest.mark.scenario("S-FMUL-LAT")
async def test_fmul_lat(pipe_falu_fmul_fdiv_1__env):
    """Non-FMA multiply latency 0/1/2 writes back once at its phase.

    The test issues ``fuType[12]`` uops with ``opcode[5]=0`` and latency 0/1/2 in
    separate runs.  Independent expectation (OR-DOC P-FMUL): one writeback at the
    latency-selected phase with matching pdest/robIdx, and monotonic completion
    (latency0 not after latency1 not after latency2).  Numeric exactness stays in
    ``S-NUM-ORACLE``.
    """
    env = pipe_falu_fmul_fdiv_1__env
    await env.reset()

    rel = {}
    for lat in (0, 1, 2):
        rob = 0x64 + lat
        pdest = 0x40 + lat
        uop = _uop(rob, fuType=FMUL, opcode=0, fpWen=1, pdest=pdest, latency=lat)
        snaps = [await _emit(env, uop)]
        snaps.extend(await _drain(env, 8))

        ex0 = [i for i, s in enumerate(snaps) if _ex0_rob(s) == rob]
        assert len(ex0) == 1, "latency %d: uop must reach ex0 once" % lat
        wb = _wb_indices(snaps, rob)
        assert len(wb) == 1, (
            "latency %d: expected exactly one writeback, saw %s" % (lat, wb)
        )
        assert wb[0] >= ex0[0], "result must not precede ex0 admission"
        assert snaps[wb[0]].writeback().fp_pdest == pdest
        rel[lat] = wb[0]

    assert rel[0] <= rel[1] <= rel[2], "multiply latency must be monotonic"
    assert await env.finish() is True


@pytest.mark.scenario("S-FMA-CHAIN")
async def test_fma_chain(pipe_falu_fmul_fdiv_1__env):
    """FMA product-plus-third-source writes back once with an M4 wake-up.

    Run 1: FMA uop (``fuType[12]``, ``opcode[5]=1``, ``fmaSrc3Wait=0``) whose
    third source is a register read.  Independent expectation (OR-DOC P-FMA /
    P-WAKEUP): exactly one writeback with matching pdest/robIdx and an M4 wake-up
    whose pdest matches and whose ``isLoad`` is 0.
    Run 2 (control): ``fmaSrc3Wait=1`` with no matching M2 writeback; the documented
    unmet-wait path sets ``is0Resp.srcCancel_2`` and produces no writeback.
    Numeric exactness stays in ``S-NUM-ORACLE``.
    """
    env = pipe_falu_fmul_fdiv_1__env
    await env.reset()

    rob = 0x68
    pdest = 0x50
    ret = 0x4444000000000000
    uop = _uop(
        rob,
        fuType=FMUL,
        opcode=FMA_OPCODE,
        fpWen=1,
        pdest=pdest,
        latency=0,
        fmaSrc3Wait=0,
        fpRen_2=1,
        bypassDelay_2=2,
        bypassSource_2=0,
        psrc_2=0x77,
    )
    extra = {"in_is1FpRdDataNext_2_data": ret, "in_busyTableEmpty": 1}
    snaps = [await _emit(env, uop, extra)]
    snaps.extend(await _drain(env, 12, extra))

    m4 = [(i, s.wakeup_m4()) for i, s in enumerate(snaps) if s.wakeup_m4()[0] == 1]
    assert m4, "FMA must raise an M4 wake-up"
    for _, (wen, wake_pdest, is_load) in m4:
        assert wen == 1
        assert wake_pdest == pdest, "M4 pdest must match the write-back pdest"
        assert is_load == 0, "M4 isLoad is architecturally constant 0"

    wb = _wb_indices(snaps, rob)
    assert len(wb) == 1, (
        "FMA must write back exactly once; ex0 cycle(s)=%s writeback cycles/details=%s"
        % (
            [i for i, s in enumerate(snaps) if _ex0_rob(s) == rob],
            [(i, snaps[i].writeback()) for i in wb],
        )
    )
    assert snaps[wb[0]].writeback().fp_pdest == pdest

    rob2 = 0x69
    unmet = _uop(
        rob2,
        fuType=FMUL,
        opcode=FMA_OPCODE,
        fpWen=1,
        pdest=0x51,
        latency=0,
        fmaSrc3Wait=1,
        bypassSource_2=0,
        psrc_2=0x78,
    )
    snaps2 = [await _emit(env, unmet)]
    snaps2.extend(await _drain(env, 10))

    assert snaps2[1].resp("out_is0Resp").src_cancel[2] == 1, (
        "unmet FMA third-source wait must set is0Resp.srcCancel_2"
    )
    assert all(
        not (s.writeback().rob_valid == 1 and s.writeback().rob_idx_value == rob2)
        for s in snaps2
    ), "an unmet FMA wait must not write back"

    assert await env.finish() is True


@pytest.mark.scenario("S-FDIV-RESULT")
async def test_fdiv_result(pipe_falu_fmul_fdiv_1__env):
    """A started divide and square-root each write back once on completion.

    Each operation is issued while the unit is idle.  Independent expectation
    (OR-DOC P-FDIV): ``ex0Resp.success`` marks the start and exactly one delayed
    writeback with matching identity follows; nothing writes back before the start
    and completion is not judged by a fixed cycle count.  Exact latency and
    numeric values stay ``S-FDIV-LAT``/``S-NUM-ORACLE`` (open).
    """
    env = pipe_falu_fmul_fdiv_1__env
    await env.reset()
    idle = {"in_busyTableEmpty": 1}

    for opcode, rob, pdest, label in (
        (DIV_OPCODE, 0x6A, 0x60, "divide"),
        (SQRT_OPCODE, 0x6B, 0x61, "square-root"),
    ):
        uop = _uop(rob, fuType=FDIV, opcode=opcode, fpWen=1, pdest=pdest, latency=0)
        snaps = [await _emit(env, uop, idle)]
        snaps.extend(
            await _drain_until(
                env,
                lambda s: s.writeback().rob_valid == 1
                and s.writeback().rob_idx_value == rob,
                400,
                idle,
            )
        )
        snaps.extend(await _drain(env, 3, idle))

        start = [i for i, s in enumerate(snaps) if _ex0_rob(s) == rob]
        assert start, "%s must reach the ex0 mirror" % label
        assert snaps[start[0]].resp("out_ex0Resp").success == 1, (
            "%s start must report ex0Resp.success" % label
        )

        wb = _wb_indices(snaps, rob)
        assert len(wb) == 1, "%s must write back exactly once, saw %s" % (label, wb)
        assert wb[0] > start[0], "%s result must arrive after the start" % label
        assert snaps[wb[0]].writeback().fp_pdest == pdest, (
            "%s writeback pdest must match the input identity" % label
        )
        assert all(
            not (s.writeback().rob_valid == 1) for s in snaps[: start[0]]
        ), "%s must not write back before the start" % label

    assert await env.finish() is True


@pytest.mark.scenario("S-FDIV-BUSY")
async def test_fdiv_busy(pipe_falu_fmul_fdiv_1__env):
    """A divide issued while the unit is busy fails and never writes back.

    Two divides are issued on consecutive cycles.  Independent expectation
    (OR-DOC P-FDIV): the first starts (``ex0Resp.success``); the second reaches
    ex0 while the unit is busy and reports ``ex0Resp.fail=1`` with no writeback
    and no queued/back-filled result.
    """
    env = pipe_falu_fmul_fdiv_1__env
    await env.reset()

    first = _uop(0x6C, fuType=FDIV, opcode=DIV_OPCODE, fpWen=1, pdest=0x70, latency=0)
    second = _uop(0x6D, fuType=FDIV, opcode=DIV_OPCODE, fpWen=1, pdest=0x71, latency=0)

    snaps = [await _emit(env, first), await _emit(env, second)]
    snaps.extend(await _drain(env, 10, {"in_busyTableEmpty": 1}))

    first_ex0 = [s for s in snaps if _ex0_rob(s) == 0x6C]
    assert first_ex0, "the first divide must reach ex0"
    assert first_ex0[0].resp("out_ex0Resp").success == 1, "first divide must start"

    second_ex0 = [(i, s) for i, s in enumerate(snaps) if _ex0_rob(s) == 0x6D]
    assert second_ex0, "the second divide must reach ex0"
    second_snap = second_ex0[0][1]
    assert second_snap.resp("out_ex0Resp").fail == 1, "busy divide must report fail"
    assert second_snap.resp("out_ex0Resp").success == 0, "busy divide must not succeed"

    assert all(
        not (s.writeback().rob_valid == 1 and s.writeback().rob_idx_value == 0x6D)
        for s in snaps
    ), "a busy-failed divide must not write back"

    assert await env.finish() is True


# ---------------------------------------------------------------------------
# G-RESET - asynchronous reset quiescence and re-acceptance
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-RESET-QUIESCE")
async def test_reset_quiesce(pipe_falu_fmul_fdiv_1__env):
    """Async reset clears valid/response and a new uop is accepted afterwards.

    A write-enabled FALU uop is put in flight, then ``reset`` is asserted for two
    edges with the external ``in_ex0RespFailLat1_*`` feedback pulled low and old
    payload isolated.  Independent expectation (OR-DOC P-RESET): all registered
    response/valid/writeback outputs are 0 and M4 is 0; after release a new uop is
    accepted and reaches ex0 while the old uop never reappears.  The unreset M2
    wake-up register is not judged.
    """
    env = pipe_falu_fmul_fdiv_1__env
    await env.reset()

    old = _uop(0x6E, fuType=FALU, fpWen=1, pdest=0x80, latency=1)
    await _emit(env, old)

    quiet = {
        "in_ex0RespFailLat1_0": 0,
        "in_ex0RespFailLat1_1": 0,
        "in_ex0RespFailLat1_2": 0,
        "in_ex0RespFailLat1_3": 0,
        "in_busyTableEmpty": 0,
    }

    for _ in range(2):
        snap = await env.cycle({"reset": 1, **quiet})
        _assert_resp_silent(snap.resp("out_is0Resp"))
        _assert_resp_silent(snap.resp("out_is1Resp"))
        _assert_resp_silent(snap.resp("out_ex0Resp"))
        _assert_resp_silent(snap.resp("out_ex1Resp"))
        assert snap.ex0_valid() == 0, "reset must clear ex0_valid"
        assert snap.writeback().fp_wen == 0, "reset must clear fpWbNext.wen"
        assert snap.writeback().rob_valid == 0, "reset must clear robWbNext.valid"
        assert snap.wakeup_m4()[0] == 0, "reset must gate M4 to 0"

    released = await env.cycle({"reset": 0, **quiet})
    assert released.ex0_valid() == 0
    assert released.writeback().rob_valid == 0
    _assert_resp_silent(released.resp("out_ex0Resp"))

    new = _uop(0x6F, fuType=FALU, fpWen=1, pdest=0x81, latency=0)
    snaps = [await _emit(env, new)]
    snaps.extend(await _drain(env, 6))

    assert any(_ex0_rob(s) == 0x6F for s in snaps), (
        "a new uop must be accepted and reach ex0 after reset release"
    )
    assert all(_ex0_rob(s) != 0x6E for s in snaps), (
        "the reset-discarded uop must not reappear after release"
    )

    assert await env.finish() is True
