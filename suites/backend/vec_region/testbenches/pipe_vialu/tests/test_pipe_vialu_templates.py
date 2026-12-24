"""Real per-scenario functional cases for the IssuePipeVialu verification spec.

Every function carries exactly one ``@pytest.mark.scenario("<SCENARIO-ID>")``
and real stimulus / independent expectation / real field comparison / completion
obligation.  Expected values come only from the offered-request history and the
independent helpers in :mod:`model` (plus the confirmed design/verification
contracts); no expected value is built from a DUT output.  ``tests/test_api.py``
keeps its own basic API cases; the duplicate scenario ids here make each batch
entry independently runnable from this file.

The small ALU subset (logic AND/OR/XOR/VANDN/VORN at latency 0 and one signed
64-bit VMAX at latency 1) is documented in ``model.py``: it is exact, wide and
independent, and is used only where a data-path comparison needs a predictable
operation.  ``vm=1``, ``vl=0`` and ``uopIdx=0`` make the merge unit pass the new
value through unchanged, which is stated per case.
"""

import pytest

from suites.backend.vec_region.testbenches.pipe_vialu.env import FlushBoundary, Uop
from suites.backend.vec_region.testbenches.pipe_vialu.model import (
    OPC,
    OPC_VMAX64,
    alu_logic,
    bypass_src,
    expand_imm,
    writeback_lat0,
    writeback_lat1_max,
)


# ---------------------------------------------------------------------------
# Shared independent stimulus helpers (not oracle: they only drive the DUT).
# ---------------------------------------------------------------------------

CH_M1 = {i: int.from_bytes(bytes([0xE0 | i]) * 16, "big") for i in range(7)}
CH_W0 = {i: int.from_bytes(bytes([0xD0 | i]) * 16, "big") for i in range(7)}
CH_W1 = {i: int.from_bytes(bytes([0xB0 | i]) * 16, "big") for i in range(7)}
RD = [
    int.from_bytes(bytes([0x70]) * 16, "big"),
    int.from_bytes(bytes([0x60]) * 16, "big"),
    int.from_bytes(bytes([0x50]) * 16, "big"),
]
POS_PATTERN = 0x0123456789ABCDEF0123456789ABCDEF


async def _collect(env, cycles):
    """Advance ``cycles`` idle edges and return the snapshots in order."""

    snaps = []
    for _ in range(cycles):
        snaps.append(await env.step(1))
    return snaps


def _ex0_identities(snaps):
    return [snapshot.ex0_identity() for snapshot in snaps if snapshot.ex0_valid]


def _ex0_snapshot(snaps, identity):
    for snapshot in snaps:
        if snapshot.ex0_valid and snapshot.ex0_identity() == identity:
            return snapshot
    return None


def _robwb_index(snaps):
    for index, snapshot in enumerate(snaps):
        if snapshot.get("out_robWbNext_valid"):
            return index
    return None


async def _program_channels(env, *, rd0=RD[0], rd1=RD[1], rd2=RD[2], vl=0x10):
    """Drive the external register-file data and all broadcast channels."""

    pins = {
        "in_is2VpRdDataNext_0_data": rd0,
        "in_is2VpRdDataNext_1_data": rd1,
        "in_is2VpRdDataNext_2_data": rd2,
        "in_is2VlRdDataNext_0_data": vl,
    }
    for i in range(7):
        pins[f"in_vpWbM1_{i}"] = CH_M1[i]
        pins[f"in_vpWb0_{i}"] = CH_W0[i]
        pins[f"in_vpWb1_{i}"] = CH_W1[i]
    await env.set_levels(**pins)


def _bypass_model(delay0, idx0, delay1, idx1, rd0=0, rd1=0):
    s0 = bypass_src(
        rd_data=rd0, gp_ren=0, fp_ren=0, vp_ren=1,
        delay=delay0, index=idx0, wb_m1=CH_M1, wb_w0=CH_W0, wb_w1=CH_W1,
    )
    s1 = bypass_src(
        rd_data=rd1, gp_ren=0, fp_ren=0, vp_ren=1,
        delay=delay1, index=idx1, wb_m1=CH_M1, wb_w0=CH_W0, wb_w1=CH_W1,
    )
    return s0, s1


async def _assert_writeback(env, uop, snaps, expected_data, checkpoint):
    index = _robwb_index(snaps)
    assert index is not None, f"{checkpoint}: no robwb writeback observed"
    snap = snaps[index]
    assert snap.get("out_vpWbNext_wen") == 1, f"{checkpoint}: vpwb.out.wen must be 1"
    assert snap.get("out_vpWbNext_data") == expected_data, (
        f"{checkpoint}: vpwb data mismatch expected={expected_data:#034x} "
        f"observed={snap.get('out_vpWbNext_data'):#034x} "
        f"(src0={snap.get('out_ex0_bits_data_src_0'):#034x} "
        f"src1={snap.get('out_ex0_bits_data_src_1'):#034x} "
        f"src2={snap.get('out_ex0_bits_data_src_2'):#034x} "
        f"vl={snap.get('out_ex0_bits_data_vl')} "
        f"uopIdx={snap.get('out_ex0_bits_ctrl_uopIdx')} "
        f"vm={snap.get('out_ex0_bits_ctrl_vm')})"
    )
    assert snap.get("out_robWbNext_bits_robIdx_flag") == uop.robIdx_flag
    assert snap.get("out_robWbNext_bits_robIdx_value") == uop.robIdx_value
    assert snap.get("out_robWbNext_bits_robIdx_isFormer") == uop.robIdx_isFormer
    return snap


# ---------------------------------------------------------------------------
# R-INGRESS / C-INGRESS
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-INGRESS-SINGLE")
async def test_s_ingress_single(pipe_vialu__env):
    """One legal uop yields exactly one identity-correct completion."""

    env = pipe_vialu__env
    await env.reset()
    uop = Uop.legal(robIdx_value=0x5A, uopIdx=2, pdest=0x10, latency=0)
    offer = await env.offer(uop)
    assert offer.accepted is True and offer.cancelled is False
    snaps = await _collect(env, 7)
    assert _ex0_identities(snaps) == [(0, 0x5A, 0, 2)], (
        f"C-INGRESS: expected a single identity-correct completion, got "
        f"{_ex0_identities(snaps)}"
    )
    assert any(snapshot.is1_success for snapshot in snaps)
    summary = await env.finish(observe_cycles=2)
    assert summary["completed"] == 1 and summary["outstanding"] == 0


@pytest.mark.scenario("S-INGRESS-CONSEC")
async def test_s_ingress_consec(pipe_vialu__env):
    """Four consecutive accepts advance in order without loss/duplicate."""

    env = pipe_vialu__env
    await env.reset()
    uops = [
        Uop.legal(robIdx_value=0x10 + index, uopIdx=index, latency=0)
        for index in range(4)
    ]
    for uop in uops:
        await env.offer(uop)

    snaps = await _collect(env, 12)
    observed = _ex0_identities(snaps)
    expected = [(0, 0x10 + index, 0, index) for index in range(4)]
    assert observed == expected, (
        f"C-INGRESS: ex0 identity/order mismatch expected={expected} observed={observed}"
    )
    assert all(snapshot.get("out_is1Resp_fail") == 0 for snapshot in snaps), (
        "C-INGRESS: resp.is1.fail must stay 0 through consecutive acceptance"
    )

    summary = await env.finish(observe_cycles=2)
    assert summary["completed"] == 4, (
        f"C-INGRESS: every accepted uop must complete once, got {summary['completed']}"
    )
    assert summary["outstanding"] == 0


@pytest.mark.scenario("S-INGRESS-HOLD")
async def test_s_ingress_hold(pipe_vialu__env):
    """Holding valid low never produces a second completion."""

    env = pipe_vialu__env
    await env.reset()
    uop = Uop.legal(robIdx_value=0x33, uopIdx=1, pdest=0x21, latency=0)
    assert (await env.offer(uop)).accepted is True
    snaps = await _collect(env, 10)
    assert _ex0_identities(snaps) == [(0, 0x33, 0, 1)], (
        f"C-INGRESS: exactly one completion expected while holding, got "
        f"{_ex0_identities(snaps)}"
    )
    assert env.ledger.duplicates == []
    summary = await env.finish(observe_cycles=2)
    assert summary["completed"] == 1 and summary["outstanding"] == 0


# ---------------------------------------------------------------------------
# R-FLUSH / C-FLUSH
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-FLUSH-SAME")
async def test_s_flush_same(pipe_vialu__env):
    """Same-boundary uop is cancelled while an older uop survives."""

    env = pipe_vialu__env
    await env.reset()
    older = Uop.legal(robIdx_value=0x10, uopIdx=0, latency=0)
    same = Uop.legal(robIdx_value=0x20, uopIdx=0, latency=0)
    await env.offer(older)
    await env.offer(same)
    await env.flush_edge(FlushBoundary(robIdx_value=0x20, level=1))
    env.ledger.record_cancel(same.identity())

    snaps = await _collect(env, 8)
    observed = _ex0_identities(snaps)
    assert (0, 0x20, 0, 0) not in observed, f"C-FLUSH: same-boundary uop survived: {observed}"
    assert (0, 0x10, 0, 0) in observed, f"C-FLUSH: strictly older uop must survive: {observed}"
    summary = await env.finish(observe_cycles=2)
    assert summary["completed"] == 1


@pytest.mark.scenario("S-FLUSH-YOUNGER")
async def test_s_flush_younger(pipe_vialu__env):
    """Younger-than-boundary uop is cancelled and never appears later."""

    env = pipe_vialu__env
    await env.reset()
    younger = Uop.legal(robIdx_value=0x30, uopIdx=0, latency=0)
    await env.offer(younger)
    await env.flush_edge(FlushBoundary(robIdx_value=0x20, level=1))
    env.ledger.record_cancel(younger.identity())

    snaps = await _collect(env, 8)
    assert (0, 0x30, 0, 0) not in _ex0_identities(snaps)
    summary = await env.finish(observe_cycles=2)
    assert summary["completed"] == 0 and summary["cancelled"] == 1


@pytest.mark.scenario("S-FLUSH-OLDER")
async def test_s_flush_older(pipe_vialu__env):
    """Strictly older uop survives while boundary/younger uop is cancelled."""

    env = pipe_vialu__env
    await env.reset()
    older = Uop.legal(robIdx_value=0x10, uopIdx=0, latency=0)
    boundary = Uop.legal(robIdx_value=0x20, uopIdx=0, latency=0)
    await env.offer(older)
    await env.offer(boundary)
    await env.flush_edge(FlushBoundary(robIdx_value=0x20, level=1))
    env.ledger.record_cancel(boundary.identity())

    snaps = await _collect(env, 8)
    observed = _ex0_identities(snaps)
    assert observed == [(0, 0x10, 0, 0)], (
        f"C-FLUSH: only the strictly older uop should complete, got {observed}"
    )
    summary = await env.finish(observe_cycles=2)
    assert summary["completed"] == 1


@pytest.mark.scenario("S-FLUSH-PERSIST")
async def test_s_flush_persist(pipe_vialu__env):
    """Continuous flush cancels offered uops; a released uop completes once."""

    env = pipe_vialu__env
    await env.reset()
    boundary = FlushBoundary(robIdx_value=0x20, level=1)
    for index in range(3):
        younger = Uop.legal(
            robIdx_value=0x30 + index, uopIdx=0, latency=0, flush=boundary
        )
        offer = await env.offer(younger)
        assert offer.accepted is False, "C-FLUSH: younger uop must be cancelled during flush"
    for _ in range(2):
        snapshot = await env.flush_edge(boundary)
        assert snapshot.is_idle(), "C-FLUSH: flush with no in-flight uop must stay idle"

    released = Uop.legal(robIdx_value=0x05, uopIdx=0, latency=0)
    assert (await env.offer(released)).accepted is True
    snaps = await _collect(env, 8)
    assert _ex0_identities(snaps) == [(0, 0x05, 0, 0)]
    summary = await env.finish(observe_cycles=2)
    assert summary["completed"] == 1


@pytest.mark.scenario("S-FLUSH-NO-UOP")
async def test_s_flush_no_uop(pipe_vialu__env):
    """Flush with nothing in flight creates no transaction and recovers."""

    env = pipe_vialu__env
    await env.reset()
    for _ in range(3):
        snapshot = await env.flush_edge(FlushBoundary(robIdx_value=0x40, level=1))
        assert snapshot.is_idle()
        assert snapshot.vpwb_wen == 0 and snapshot.wakeup_wen == 0
    uop = Uop.legal(robIdx_value=0x06, uopIdx=0, latency=0)
    await env.offer(uop)
    snaps = await _collect(env, 8)
    assert _ex0_identities(snaps) == [(0, 0x06, 0, 0)]
    summary = await env.finish(observe_cycles=2)
    assert summary["completed"] == 1


# ---------------------------------------------------------------------------
# R-IS0-FAIL / C-IS0-FAIL
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-IS0FAIL-BOTH")
async def test_s_is0fail_both(pipe_vialu__env):
    """RdFail & LdCancel on the is0 cycle drops the transaction once."""

    env = pipe_vialu__env
    await env.reset()
    uop = Uop.legal(robIdx_value=0x21, uopIdx=0, latency=0)
    offer = await env.offer(uop)
    assert offer.is0_fail == 0, "C-IS0-FAIL: no fail before the is0 cycle"
    fail_snap = await env.fail_edge(rd_fail=1, ld_cancel=1)
    assert fail_snap.is0_fail == 1, "C-IS0-FAIL: both-active must raise resp.is0.fail"
    snaps = await _collect(env, 8)
    assert all(snapshot.is0_fail == 0 for snapshot in snaps)
    assert (0, 0x21, 0, 0) not in _ex0_identities(snaps)
    assert all(snapshot.get("out_vpWbNext_wen") == 0 for snapshot in snaps)
    env.ledger.record_cancel(uop.identity())
    summary = await env.finish(observe_cycles=2)
    assert summary["completed"] == 0 and summary["cancelled"] == 1


@pytest.mark.scenario("S-IS0FAIL-SINGLE")
async def test_s_is0fail_single(pipe_vialu__env):
    """Only both-active fails; each single/zero combination advances normally."""

    env = pipe_vialu__env
    await env.reset()
    for rd_fail, ld_cancel, rob in ((1, 0, 0x31), (0, 1, 0x32), (0, 0, 0x33)):
        uop = Uop.legal(
            robIdx_value=rob, uopIdx=0, latency=0,
            rdFail=rd_fail, ldCancel=ld_cancel,
        )
        offer = await env.offer(uop)
        assert offer.is0_fail == 0, (
            f"C-IS0-FAIL: (RdFail,LdCancel)=({rd_fail},{ld_cancel}) must not fail"
        )
        snaps = await _collect(env, 7)
        assert all(snapshot.is0_fail == 0 for snapshot in snaps)
        assert _ex0_snapshot(snaps, (0, rob, 0, 0)) is not None
    summary = await env.finish(observe_cycles=2)
    assert summary["completed"] == 3 and summary["cancelled"] == 0


@pytest.mark.scenario("S-IS0FAIL-FLUSH")
async def test_s_is0fail_flush(pipe_vialu__env):
    """Fail and flush on the same edge both drop the transaction."""

    env = pipe_vialu__env
    await env.reset()
    boundary = FlushBoundary(robIdx_value=0x22, level=1)
    uop = Uop.legal(
        robIdx_value=0x22, uopIdx=0, latency=0,
        rdFail=1, ldCancel=1, flush=boundary,
    )
    offer = await env.offer(uop)
    assert offer.accepted is False, "C-IS0-FAIL: same-edge flush cancels acceptance"
    snaps = await _collect(env, 8)
    assert (0, 0x22, 0, 0) not in _ex0_identities(snaps)
    assert all(snapshot.get("out_vpWbNext_wen") == 0 for snapshot in snaps)
    summary = await env.finish(observe_cycles=2)
    assert summary["accepted"] == 0 and summary["completed"] == 0


# ---------------------------------------------------------------------------
# R-VP-READ / C-VP-READ
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-VPREAD-SINGLE")
async def test_s_vpread_single(pipe_vialu__env):
    """Each VP source requested alone drives ren/addr/identity and consumes data."""

    env = pipe_vialu__env
    await _program_channels(env)
    await env.reset()
    for source, addr in ((0, 0x05), (1, 0x7F), (2, 0x40)):
        rob = 0x40 + source
        fields = {f"vpRen_{source}": 1, f"psrc_{source}": addr}
        uop = Uop.legal(robIdx_value=rob, uopIdx=0, latency=0, **fields)
        await env.offer(uop)
        snaps = await _collect(env, 7)
        req = snaps[0]
        assert req.get(f"out_is1VpRdAddrNext_{source}_ren") == 1
        assert req.get(f"out_is1VpRdAddrNext_{source}_addr") == addr & 0x7F
        assert req.get(f"out_is1VpRdAddrNext_{source}_robIdx_value") == rob
        assert req.get(f"out_is1VpRdAddrNext_{source}_chanelIdx") == 0
        for other in range(3):
            if other != source:
                assert req.get(f"out_is1VpRdAddrNext_{other}_ren") == 0
        assert req.get("out_is1V0RdAddrNext_0_ren") == 0
        assert req.get("out_is1VlRdAddrNext_0_ren") == 0

        response = _ex0_snapshot(snaps, (0, rob, 0, 0))
        assert response is not None
        assert response.get(f"out_ex0_bits_data_src_{source}") == RD[source], (
            f"C-VP-READ: source {source} must consume its register-read data"
        )
    summary = await env.finish(observe_cycles=2)
    assert summary["completed"] == 3


@pytest.mark.scenario("S-VPREAD-ALL")
async def test_s_vpread_all(pipe_vialu__env):
    """All five read requests are valid in the same request edge."""

    env = pipe_vialu__env
    await _program_channels(env, vl=0x2C)
    await env.reset()
    uop = Uop.legal(
        robIdx_value=0x43, uopIdx=0, latency=0,
        vpRen_0=1, vpRen_1=1, vpRen_2=1,
        psrc_0=0x11, psrc_1=0x22, psrc_2=0x33,
        psrcV0_valid=1, psrcV0_bits=0x0A, psrcVl_valid=1, psrcVl_bits=0x1B,
    )
    await env.offer(uop)
    snaps = await _collect(env, 7)
    req = snaps[0]
    for source, addr in ((0, 0x11), (1, 0x22), (2, 0x33)):
        assert req.get(f"out_is1VpRdAddrNext_{source}_ren") == 1
        assert req.get(f"out_is1VpRdAddrNext_{source}_addr") == addr
    assert req.get("out_is1V0RdAddrNext_0_ren") == 1
    assert req.get("out_is1V0RdAddrNext_0_addr") == 0x0A
    assert req.get("out_is1VlRdAddrNext_0_ren") == 1
    assert req.get("out_is1VlRdAddrNext_0_addr") == 0x1B

    response = _ex0_snapshot(snaps, (0, 0x43, 0, 0))
    assert response is not None
    for source in range(3):
        assert response.get(f"out_ex0_bits_data_src_{source}") == RD[source]
    assert response.get("out_ex0_bits_data_vl") == 0x2C
    assert (await env.finish(observe_cycles=2))["completed"] == 1


@pytest.mark.scenario("S-VPREAD-ADDR-BOUND")
async def test_s_vpread_addr_bound(pipe_vialu__env):
    """VP address uses psrc[6:0]; V0/VL use their 5-bit address."""

    env = pipe_vialu__env
    await _program_channels(env)
    await env.reset()
    cases = [(0x00, 0x00, 0x00), (0x7F, 0x1F, 0x1F), (0x85, 0x00, 0x1F)]
    for index, (psrc, pv0, pvl) in enumerate(cases):
        rob = 0x50 + index
        uop = Uop.legal(
            robIdx_value=rob, uopIdx=0,
            vpRen_0=1, psrc_0=psrc,
            psrcV0_valid=1, psrcV0_bits=pv0, psrcVl_valid=1, psrcVl_bits=pvl,
        )
        await env.offer(uop)
        snaps = await _collect(env, 6)
        req = snaps[0]
        assert req.get("out_is1VpRdAddrNext_0_addr") == psrc & 0x7F, (
            f"C-VP-READ: VP addr must be psrc[6:0] for psrc={psrc:#x}"
        )
        assert req.get("out_is1V0RdAddrNext_0_addr") == pv0 & 0x1F
        assert req.get("out_is1VlRdAddrNext_0_addr") == pvl & 0x1F
    assert (await env.finish(observe_cycles=2))["completed"] == 3


@pytest.mark.scenario("S-VPREAD-NOREQ")
async def test_s_vpread_noreq(pipe_vialu__env):
    """No requested source raises no read enable (paired negative control)."""

    env = pipe_vialu__env
    await env.reset()
    uop = Uop.legal(robIdx_value=0x53, uopIdx=0, latency=0)
    await env.offer(uop)
    snaps = await _collect(env, 6)
    req = snaps[0]
    for source in range(3):
        assert req.get(f"out_is1VpRdAddrNext_{source}_ren") == 0
    assert req.get("out_is1V0RdAddrNext_0_ren") == 0
    assert req.get("out_is1VlRdAddrNext_0_ren") == 0
    assert (await env.finish(observe_cycles=2))["completed"] == 1


@pytest.mark.scenario("S-VPREAD-FLUSH")
async def test_s_vpread_flush(pipe_vialu__env):
    """A flush-cancelled is1 transaction issues no read request; older does."""

    env = pipe_vialu__env
    await _program_channels(env)
    await env.reset()
    older = Uop.legal(robIdx_value=0x10, uopIdx=0, vpRen_0=1, psrc_0=0x05)
    younger = Uop.legal(robIdx_value=0x20, uopIdx=0, vpRen_0=1, psrc_0=0x06)

    await env.offer(older)
    request_edge = await env.step(1)
    assert request_edge.get("out_is1VpRdAddrNext_0_ren") == 1
    assert request_edge.get("out_is1VpRdAddrNext_0_addr") == 0x05

    await env.offer(younger)
    cancelled_edge = await env.flush_edge(FlushBoundary(robIdx_value=0x20, level=1))
    assert cancelled_edge.get("out_is1VpRdAddrNext_0_ren") == 0, (
        "C-VP-READ: a flush-cancelled is0->is1 uop must not issue a read request"
    )
    env.ledger.record_cancel(younger.identity())

    snaps = await _collect(env, 8)
    observed = _ex0_identities(snaps)
    assert (0, 0x20, 0, 0) not in observed
    assert (0, 0x10, 0, 0) in observed, "C-VP-READ: older uop must still complete"
    assert (await env.finish(observe_cycles=2))["completed"] == 1


# ---------------------------------------------------------------------------
# R-IMM-SEL / C-IMM-SEL
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-IMM-RD")
async def test_s_imm_rd(pipe_vialu__env):
    """vpRen=1 selects the register read data, not the expanded immediate."""

    env = pipe_vialu__env
    await _program_channels(env)
    await env.reset()
    for source in range(3):
        rob = 0x60 + source
        fields = {f"vpRen_{source}": 1, f"psrc_{source}": 0x10 + source}
        uop = Uop.legal(
            robIdx_value=rob, uopIdx=0, latency=0,
            imm=0x1F, immType=0x9, vtype_vsew=0, **fields,
        )
        await env.offer(uop)
        snaps = await _collect(env, 7)
        response = _ex0_snapshot(snaps, (0, rob, 0, 0))
        assert response is not None
        assert response.get(f"out_ex0_bits_data_src_{source}") == RD[source], (
            f"C-IMM-SEL: vpRen=1 source {source} must equal the read data"
        )
    assert (await env.finish(observe_cycles=2))["completed"] == 3


@pytest.mark.scenario("S-IMM-IMM")
async def test_s_imm_imm(pipe_vialu__env):
    """vpRen=0 selects the independently modelled immediate expansion."""

    env = pipe_vialu__env
    await env.reset()
    cases = [
        (0, 0x8, 0), (15, 0x8, 0), (16, 0x8, 0), (31, 0x8, 0),
        (16, 0x9, 1), (5, 0x9, 2), (3, 0x8, 3),
    ]
    for index, (imm, imm_type, vsew) in enumerate(cases):
        rob = 0x70 + index
        uop = Uop.legal(
            robIdx_value=rob, uopIdx=0, latency=0,
            imm=imm, immType=imm_type, vtype_vsew=vsew,
        )
        await env.offer(uop)
        snaps = await _collect(env, 7)
        response = _ex0_snapshot(snaps, (0, rob, 0, 0))
        assert response is not None
        expected = expand_imm(imm, imm_type, vsew)
        assert response.get("out_ex0_bits_data_src_0") == expected, (
            f"C-IMM-SEL: imm=0x{imm:x} type=0x{imm_type:x} vsew={vsew} expansion mismatch"
        )
        assert response.get("out_ex0_bits_data_imm") == imm
    assert (await env.finish(observe_cycles=2))["completed"] == len(cases)


@pytest.mark.scenario("S-IMM-V0VL")
async def test_s_imm_v0vl(pipe_vialu__env):
    """Contract-constant V0, direct VL payload and raw imm are observable."""

    env = pipe_vialu__env
    await _program_channels(env, vl=0x5A)
    await env.reset()
    for index, imm in enumerate((0x07, 0x1A)):
        rob = 0x78 + index
        uop = Uop.legal(
            robIdx_value=rob, uopIdx=0, latency=0,
            imm=imm, immType=0x9, vtype_vsew=0,
        )
        await env.offer(uop)
        snaps = await _collect(env, 7)
        response = _ex0_snapshot(snaps, (0, rob, 0, 0))
        assert response is not None
        assert response.get("out_ex0_bits_data_v0") == 0, "C-IMM-SEL: data_v0 is constant 0"
        assert response.get("out_ex0_bits_data_vl") == 0x5A
        assert response.get("out_ex0_bits_data_imm") == imm
    assert (await env.finish(observe_cycles=2))["completed"] == 2


@pytest.mark.scenario("S-IMM-FLUSH")
async def test_s_imm_flush(pipe_vialu__env):
    """A cancelled uop never writes back; the control uop matches the model."""

    env = pipe_vialu__env
    await env.reset()
    target = Uop.legal(robIdx_value=0x20, uopIdx=0, imm=0x05, immType=0x9, vtype_vsew=0)
    control = Uop.legal(robIdx_value=0x10, uopIdx=0, imm=0x0F, immType=0x8, vtype_vsew=0)
    await env.offer(target)
    await env.step(1)
    await env.offer(control)
    await env.flush_edge(FlushBoundary(robIdx_value=0x20, level=1))
    env.ledger.record_cancel(target.identity())

    snaps = await _collect(env, 9)
    observed = _ex0_identities(snaps)
    assert (0, 0x20, 0, 0) not in observed, "C-IMM-SEL: cancelled uop must not reach ex0"
    response = _ex0_snapshot(snaps, (0, 0x10, 0, 0))
    assert response is not None
    assert response.get("out_ex0_bits_data_src_0") == expand_imm(0x0F, 0x8, 0)
    assert (await env.finish(observe_cycles=2))["completed"] == 1


# ---------------------------------------------------------------------------
# R-BYPASS / C-BYPASS
# ---------------------------------------------------------------------------


async def _run_bypass(env, *, rob, delay0, idx0, delay1, idx1, rd0=0, rd1=0,
                      op="and", imm=0, imm_type=0x9, gp0=0, fp0=0):
    uop = Uop.legal(
        robIdx_value=rob, uopIdx=0, latency=0,
        vpRen_0=0 if (gp0 or fp0) else 1,
        vpRen_1=1,
        gpRen_0=gp0, fpRen_0=fp0,
        bypassDelay_0=delay0, bypassSource_0=idx0,
        bypassDelay_1=delay1, bypassSource_1=idx1,
        vpWen=1, pdest=0x30, fuType=1 << 21, opcode=OPC[op], vm=1,
        imm=imm, immType=imm_type, vtype_vsew=0,
    )
    await env.offer(uop)
    snaps = await _collect(env, 7)
    return uop, snaps


@pytest.mark.scenario("S-BYPASS-DELAY0")
async def test_s_bypass_delay0(pipe_vialu__env):
    """bypassDelay=0 selects vpWbM1[bypassSource_idx]."""

    env = pipe_vialu__env
    await _program_channels(env)
    await env.reset()
    uop, snaps = await _run_bypass(env, rob=0xA0, delay0=0, idx0=0, delay1=0, idx1=3)
    s0, s1 = _bypass_model(0, 0, 0, 3)
    await _assert_writeback(env, uop, snaps, writeback_lat0("and", s0, s1), "C-BYPASS")
    assert (await env.finish(observe_cycles=2))["completed"] == 1


@pytest.mark.scenario("S-BYPASS-DELAY1")
async def test_s_bypass_delay1(pipe_vialu__env):
    """bypassDelay=1 selects vpWbW0[bypassSource_idx]."""

    env = pipe_vialu__env
    await _program_channels(env)
    await env.reset()
    uop, snaps = await _run_bypass(env, rob=0xA1, delay0=1, idx0=1, delay1=1, idx1=4)
    s0, s1 = _bypass_model(1, 1, 1, 4)
    await _assert_writeback(env, uop, snaps, writeback_lat0("and", s0, s1), "C-BYPASS")
    assert (await env.finish(observe_cycles=2))["completed"] == 1


@pytest.mark.scenario("S-BYPASS-DELAY2")
async def test_s_bypass_delay2(pipe_vialu__env):
    """bypassDelay=2 selects vpWbW1[bypassSource_idx]."""

    env = pipe_vialu__env
    await _program_channels(env)
    await env.reset()
    uop, snaps = await _run_bypass(env, rob=0xA2, delay0=2, idx0=2, delay1=2, idx1=5)
    s0, s1 = _bypass_model(2, 2, 2, 5)
    await _assert_writeback(env, uop, snaps, writeback_lat0("and", s0, s1), "C-BYPASS")
    assert (await env.finish(observe_cycles=2))["completed"] == 1


@pytest.mark.scenario("S-BYPASS-DELAY3")
async def test_s_bypass_delay3(pipe_vialu__env):
    """bypassDelay=3 falls back to the register read data."""

    env = pipe_vialu__env
    await _program_channels(env)
    await env.reset()
    uop, snaps = await _run_bypass(
        env, rob=0xA3, delay0=3, idx0=0, delay1=3, idx1=0, rd0=RD[0], rd1=RD[1]
    )
    s0, s1 = _bypass_model(3, 0, 3, 0, rd0=RD[0], rd1=RD[1])
    await _assert_writeback(env, uop, snaps, writeback_lat0("and", s0, s1), "C-BYPASS")
    assert (await env.finish(observe_cycles=2))["completed"] == 1


@pytest.mark.scenario("S-BYPASS-GPFP")
async def test_s_bypass_gpfp(pipe_vialu__env):
    """Any gp/fp ren masks the register read data entering the ALU."""

    env = pipe_vialu__env
    await _program_channels(env)
    await env.reset()
    for index, (gp, fp) in enumerate(((1, 0), (0, 1))):
        uop, snaps = await _run_bypass(
            env, rob=0xA4 + index, delay0=0, idx0=0, delay1=3, idx1=0,
            rd0=RD[0], rd1=RD[1], imm=0x1F, imm_type=0x8, gp0=gp, fp0=fp,
        )
        s0 = bypass_src(
            rd_data=0, gp_ren=gp, fp_ren=fp, vp_ren=0,
            delay=0, index=0, wb_m1=CH_M1, wb_w0=CH_W0, wb_w1=CH_W1,
        )
        s1 = bypass_src(
            rd_data=RD[1], gp_ren=0, fp_ren=0, vp_ren=1,
            delay=3, index=0, wb_m1=CH_M1, wb_w0=CH_W0, wb_w1=CH_W1,
        )
        await _assert_writeback(env, uop, snaps, writeback_lat0("and", s0, s1), "C-BYPASS")
    assert (await env.finish(observe_cycles=2))["completed"] == 2


@pytest.mark.scenario("S-BYPASS-FLUSH")
async def test_s_bypass_flush(pipe_vialu__env):
    """A cancelled ex0 uop writes nothing back; the control uop matches."""

    env = pipe_vialu__env
    await _program_channels(env)
    await env.reset()
    target = Uop.legal(
        robIdx_value=0x20, uopIdx=0, latency=0, vpRen_0=1, vpRen_1=1,
        bypassDelay_0=0, bypassDelay_1=0, bypassSource_0=0, bypassSource_1=3,
        vpWen=1, pdest=0x31, fuType=1 << 21, opcode=OPC["and"], vm=1,
    )
    control = Uop.legal(
        robIdx_value=0x10, uopIdx=0, latency=0, vpRen_0=1, vpRen_1=1,
        bypassDelay_0=0, bypassDelay_1=0, bypassSource_0=0, bypassSource_1=3,
        vpWen=1, pdest=0x32, fuType=1 << 21, opcode=OPC["and"], vm=1,
    )
    await env.offer(target)
    await env.step(1)
    await env.offer(control)
    await env.flush_edge(FlushBoundary(robIdx_value=0x20, level=1))
    env.ledger.record_cancel(target.identity())

    snaps = await _collect(env, 10)
    observed = _ex0_identities(snaps)
    assert (0, 0x20, 0, 0) not in observed
    s0, s1 = _bypass_model(0, 0, 0, 3)
    await _assert_writeback(env, control, snaps, writeback_lat0("and", s0, s1), "C-BYPASS")
    assert (await env.finish(observe_cycles=2))["completed"] == 1


# ---------------------------------------------------------------------------
# R-EXEC-WB / C-EXEC-WB
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-WB-LAT0")
async def test_s_wb_lat0(pipe_vialu__env):
    """latency=0 writes vp/v0/rob back from ex_0 with modelled data."""

    env = pipe_vialu__env
    await _program_channels(env)
    await env.reset()
    uop = Uop.legal(
        robIdx_value=0xB0, uopIdx=0, latency=0, vpRen_0=1, vpRen_1=1,
        bypassDelay_0=0, bypassDelay_1=0, bypassSource_0=0, bypassSource_1=3,
        vpWen=1, v0Wen=1, pdest=0x2A, pdestV0=0x0B,
        fuType=1 << 21, opcode=OPC["and"], vm=1,
    )
    await env.offer(uop)
    snaps = await _collect(env, 7)
    s0, s1 = _bypass_model(0, 0, 0, 3)
    snap = await _assert_writeback(env, uop, snaps, writeback_lat0("and", s0, s1), "C-EXEC-WB")
    assert snap.get("out_vpWbNext_pdest") == 0x2A & 0x7F
    assert snap.get("out_v0WbNext_wen") == 1
    assert snap.get("out_v0WbNext_pdest") == 0x0B & 0x1F
    assert snap.get("out_v0WbNext_data") == 0
    assert (await env.finish(observe_cycles=2))["completed"] == 1


@pytest.mark.scenario("S-WB-LAT1")
async def test_s_wb_lat1(pipe_vialu__env):
    """latency=1 writes back from ex_1 (signed VMAX, one cycle later)."""

    env = pipe_vialu__env
    await _program_channels(env, rd0=0, rd1=POS_PATTERN)
    await env.reset()
    uop = Uop.legal(
        robIdx_value=0xB1, uopIdx=0, latency=1, vpRen_0=1, vpRen_1=1,
        bypassDelay_0=3, bypassDelay_1=3,
        vpWen=1, pdest=0x15, fuType=1 << 21, opcode=OPC_VMAX64, vm=1,
    )
    await env.offer(uop)
    snaps = await _collect(env, 8)
    expected = writeback_lat1_max(0, POS_PATTERN)
    snap = await _assert_writeback(env, uop, snaps, expected, "C-EXEC-WB")
    assert snap.get("out_vpWbNext_pdest") == 0x15
    assert (await env.finish(observe_cycles=2))["completed"] == 1


@pytest.mark.scenario("S-WB-SRC12REV")
async def test_s_wb_src12rev(pipe_vialu__env):
    """src12Rev swaps src_0/src_1; VANDN makes the swap observable."""

    env = pipe_vialu__env
    await _program_channels(env)
    await env.reset()
    b0 = CH_M1[0]
    b1 = CH_M1[4]
    for rev, rob in ((0, 0xC0), (1, 0xC1)):
        uop = Uop.legal(
            robIdx_value=rob, uopIdx=0, latency=0, vpRen_0=1, vpRen_1=1,
            bypassDelay_0=0, bypassDelay_1=0, bypassSource_0=0, bypassSource_1=4,
            vpWen=1, pdest=0x33, fuType=1 << 21, opcode=OPC["vandn"], vm=1,
            src12Rev=rev,
        )
        await env.offer(uop)
        snaps = await _collect(env, 7)
        eff0 = b1 if rev else b0
        eff1 = b0 if rev else b1
        expected = alu_logic("vandn", eff0, eff1)
        await _assert_writeback(env, uop, snaps, expected, "C-EXEC-WB")
    assert (await env.finish(observe_cycles=2))["completed"] == 2


@pytest.mark.scenario("S-WB-WEN")
async def test_s_wb_wen(pipe_vialu__env):
    """vecWen/v0Wen combinations gate the vp/v0 write enables."""

    env = pipe_vialu__env
    await _program_channels(env)
    await env.reset()
    s0, s1 = _bypass_model(0, 0, 0, 3)
    expected = writeback_lat0("and", s0, s1)
    for vp_wen, v0_wen, rob in ((1, 0, 0xD0), (0, 1, 0xD1), (1, 1, 0xD2), (0, 0, 0xD3)):
        uop = Uop.legal(
            robIdx_value=rob, uopIdx=0, latency=0, vpRen_0=1, vpRen_1=1,
            bypassDelay_0=0, bypassDelay_1=0, bypassSource_0=0, bypassSource_1=3,
            vpWen=vp_wen, v0Wen=v0_wen, pdest=0x40, pdestV0=0x05,
            fuType=1 << 21, opcode=OPC["and"], vm=1,
        )
        await env.offer(uop)
        snaps = await _collect(env, 7)
        index = _robwb_index(snaps)
        assert index is not None, "C-EXEC-WB: robwb writeback must appear for a valid ex_0"
        snap = snaps[index]
        assert snap.get("out_vpWbNext_wen") == vp_wen, (
            f"C-EXEC-WB: vpwb.wen must equal vecWen={vp_wen}"
        )
        assert snap.get("out_v0WbNext_wen") == v0_wen, (
            f"C-EXEC-WB: v0wb.wen must equal v0Wen={v0_wen}"
        )
        if vp_wen:
            assert snap.get("out_vpWbNext_data") == expected
        if v0_wen:
            assert snap.get("out_v0WbNext_data") == 0
    assert (await env.finish(observe_cycles=2))["completed"] == 4


@pytest.mark.scenario("S-WB-PDEST")
async def test_s_wb_pdest(pipe_vialu__env):
    """vp/v0 destination indices match the exported low-bit fields."""

    env = pipe_vialu__env
    await _program_channels(env)
    await env.reset()
    for index, (pdest, pdest_v0) in enumerate(((0x00, 0x00), (0x7F, 0x1F), (0x85, 0x0A))):
        uop = Uop.legal(
            robIdx_value=0xE0 + index, uopIdx=0, latency=0, vpRen_0=1, vpRen_1=1,
            bypassDelay_0=0, bypassDelay_1=0, bypassSource_0=0, bypassSource_1=3,
            vpWen=1, v0Wen=1, pdest=pdest, pdestV0=pdest_v0,
            fuType=1 << 21, opcode=OPC["and"], vm=1,
        )
        await env.offer(uop)
        snaps = await _collect(env, 7)
        idx = _robwb_index(snaps)
        assert idx is not None
        snap = snaps[idx]
        assert snap.get("out_vpWbNext_pdest") == pdest & 0x7F
        assert snap.get("out_v0WbNext_pdest") == pdest_v0 & 0x1F
    assert (await env.finish(observe_cycles=2))["completed"] == 3


@pytest.mark.scenario("S-WB-FLUSH")
async def test_s_wb_flush(pipe_vialu__env):
    """A flush-cancelled ex0 uop produces no writeback; the control does."""

    env = pipe_vialu__env
    await _program_channels(env)
    await env.reset()
    target = Uop.legal(
        robIdx_value=0x20, uopIdx=0, latency=0, vpRen_0=1, vpRen_1=1,
        bypassDelay_0=0, bypassDelay_1=0, bypassSource_0=0, bypassSource_1=3,
        vpWen=1, pdest=0x41, fuType=1 << 21, opcode=OPC["and"], vm=1,
    )
    control = Uop.legal(
        robIdx_value=0x10, uopIdx=0, latency=0, vpRen_0=1, vpRen_1=1,
        bypassDelay_0=0, bypassDelay_1=0, bypassSource_0=0, bypassSource_1=3,
        vpWen=1, pdest=0x42, fuType=1 << 21, opcode=OPC["and"], vm=1,
    )
    await env.offer(target)
    await env.step(1)
    await env.offer(control)
    await env.flush_edge(FlushBoundary(robIdx_value=0x20, level=1))
    env.ledger.record_cancel(target.identity())

    snaps = await _collect(env, 10)
    rob_ids = [snapshot.get("out_robWbNext_bits_robIdx_value")
               for snapshot in snaps if snapshot.get("out_robWbNext_valid")]
    assert 0x20 not in rob_ids, f"C-EXEC-WB: cancelled uop wrote back: {rob_ids}"
    s0, s1 = _bypass_model(0, 0, 0, 3)
    await _assert_writeback(env, control, snaps, writeback_lat0("and", s0, s1), "C-EXEC-WB")
    assert (await env.finish(observe_cycles=2))["completed"] == 1


@pytest.mark.scenario("S-CONST-ZERO")
async def test_s_const_zero(pipe_vialu__env):
    """Contract-constant outputs stay zero over valid and idle edges."""

    env = pipe_vialu__env
    await env.reset()
    snapshots = []
    for index in range(2):
        uop = Uop.legal(
            robIdx_value=0xF0 + index, uopIdx=0, latency=0,
            vpWen=1, v0Wen=1, pdest=0x11, pdestV0=0x03,
        )
        await env.offer(uop)
        snapshots.extend(await _collect(env, 6))
    snapshots.extend(await _collect(env, 3))
    for snapshot in snapshots:
        env.checker.check_constant_zero(snapshot, checkpoint="C-EXEC-WB")
        assert snapshot.get("out_is0Resp_success") == 0
        assert snapshot.get("out_is1Resp_fail") == 0
    assert (await env.finish(observe_cycles=2))["completed"] == 2


# ---------------------------------------------------------------------------
# R-WAKEUP / C-WAKEUP
# ---------------------------------------------------------------------------


async def _wakeup_case(env, latent, rob, pdest):
    uop = Uop.legal(
        robIdx_value=rob, uopIdx=0, latency=latent, vpWen=1, pdest=pdest
    )
    await env.offer(uop)
    snaps = await _collect(env, 8)
    index = latent
    assert index < len(snaps)
    assert snaps[index].wakeup_wen == 1, (
        f"C-WAKEUP: latency={latent} must wake on its matching stage edge"
    )
    assert snaps[index].get("out_vpWbM3Wakeup_pdest") == pdest & 0x7F
    assert snaps[index].get("out_vpWbM3Wakeup_delay") == 0
    return snaps


@pytest.mark.scenario("S-WAKEUP-LAT0")
async def test_s_wakeup_lat0(pipe_vialu__env):
    env = pipe_vialu__env
    await env.reset()
    await _wakeup_case(env, 0, 0x11, 0x35)
    assert (await env.finish(observe_cycles=2))["completed"] == 1


@pytest.mark.scenario("S-WAKEUP-LAT1")
async def test_s_wakeup_lat1(pipe_vialu__env):
    env = pipe_vialu__env
    await env.reset()
    await _wakeup_case(env, 1, 0x12, 0x36)
    assert (await env.finish(observe_cycles=2))["completed"] == 1


@pytest.mark.scenario("S-WAKEUP-LAT2")
async def test_s_wakeup_lat2(pipe_vialu__env):
    env = pipe_vialu__env
    await env.reset()
    await _wakeup_case(env, 2, 0x13, 0x37)
    assert (await env.finish(observe_cycles=2))["completed"] == 1


@pytest.mark.scenario("S-WAKEUP-LAT3")
async def test_s_wakeup_lat3(pipe_vialu__env):
    env = pipe_vialu__env
    await env.reset()
    await _wakeup_case(env, 3, 0x14, 0x38)
    assert (await env.finish(observe_cycles=2))["completed"] == 1


@pytest.mark.scenario("S-WAKEUP-FUTYPE")
async def test_s_wakeup_futype(pipe_vialu__env):
    """fuType[23] or fuType[25] masks the latency-matched wakeup."""

    env = pipe_vialu__env
    await env.reset()
    for bit, rob in ((23, 0x15), (25, 0x16)):
        uop = Uop.legal(
            robIdx_value=rob, uopIdx=0, latency=0, vpWen=1, pdest=0x39,
            fuType=1 << bit,
        )
        await env.offer(uop)
        snaps = await _collect(env, 6)
        assert all(snapshot.wakeup_wen == 0 for snapshot in snaps), (
            f"C-WAKEUP: fuType[{bit}]=1 must suppress wakeup"
        )
    assert (await env.finish(observe_cycles=2))["completed"] == 2


@pytest.mark.scenario("S-WAKEUP-VPWEN0")
async def test_s_wakeup_vpwen0(pipe_vialu__env):
    """vpWen=0 does not wake even when latency matches."""

    env = pipe_vialu__env
    await env.reset()
    uop = Uop.legal(robIdx_value=0x17, uopIdx=0, latency=0, vpWen=0, pdest=0x39)
    await env.offer(uop)
    snaps = await _collect(env, 6)
    assert all(snapshot.wakeup_wen == 0 for snapshot in snaps)
    assert (await env.finish(observe_cycles=2))["completed"] == 1


@pytest.mark.scenario("S-WAKEUP-MULTI")
async def test_s_wakeup_multi(pipe_vialu__env):
    """Two stages hitting the same edge OR their pdest fields."""

    env = pipe_vialu__env
    await env.reset()
    first = Uop.legal(robIdx_value=0x18, uopIdx=0, latency=1, vpWen=1, pdest=0x21)
    second = Uop.legal(robIdx_value=0x19, uopIdx=0, latency=0, vpWen=1, pdest=0x42)
    await env.offer(first)
    await env.offer(second)
    snaps = await _collect(env, 8)
    assert snaps[0].wakeup_wen == 1, "C-WAKEUP: multi-stage hit must raise wakeup"
    assert snaps[0].get("out_vpWbM3Wakeup_pdest") == (0x21 | 0x42) & 0x7F
    assert (await env.finish(observe_cycles=2))["completed"] == 2


@pytest.mark.scenario("S-WAKEUP-FLUSH")
async def test_s_wakeup_flush(pipe_vialu__env):
    """A flush-cancelled uop must not wake; a later control uop still does."""

    env = pipe_vialu__env
    await env.reset()
    target = Uop.legal(robIdx_value=0x20, uopIdx=0, latency=0, vpWen=1, pdest=0x55)
    await env.offer(target)
    cancel_edge = await env.flush_edge(FlushBoundary(robIdx_value=0x20, level=1))
    assert cancel_edge.wakeup_wen == 0, (
        "C-WAKEUP: a uop cancelled on this edge must not raise wakeup"
    )
    env.ledger.record_cancel(target.identity())

    control = Uop.legal(robIdx_value=0x10, uopIdx=0, latency=0, vpWen=1, pdest=0x2A)
    await env.offer(control)
    snaps = await _collect(env, 7)
    assert snaps[0].wakeup_wen == 1, "C-WAKEUP: the surviving control uop must still wake"
    assert snaps[0].get("out_vpWbM3Wakeup_pdest") == 0x2A
    assert (await env.finish(observe_cycles=2))["completed"] == 1


# ---------------------------------------------------------------------------
# R-RESET / C-RESET
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-RESET-DURING")
async def test_s_reset_during(pipe_vialu__env):
    """Asynchronous reset keeps every observable output idle while asserted."""

    env = pipe_vialu__env
    await env.reset()
    uops = [Uop.legal(robIdx_value=0x01 + index, uopIdx=0, latency=0) for index in range(3)]
    for uop in uops:
        await env.offer(uop)
    assert env.counts["completed"] == 0
    snaps = await env.reset_assert(cycles=3)
    for snapshot in snaps:
        assert snapshot.ex0_valid == 0
        assert snapshot.vpwb_wen == 0
        assert snapshot.get("out_v0WbNext_wen") == 0
        assert snapshot.wakeup_wen == 0
    for uop in uops:
        env.ledger.record_cancel(uop.identity())
    released = await _collect(env, 2)
    for snapshot in released:
        assert snapshot.is_idle()
    summary = await env.finish(observe_cycles=2)
    assert summary["completed"] == 0 and summary["cancelled"] == 3


@pytest.mark.scenario("S-RESET-RELEASE")
async def test_s_reset_release(pipe_vialu__env):
    """Reset release with no request leaves every output idle."""

    env = pipe_vialu__env
    snapshot = await env.reset()
    assert snapshot.is_idle()
    for snapshot in await _collect(env, 3):
        assert snapshot.is_idle()
    summary = await env.finish(observe_cycles=2)
    assert summary["offered"] == 0
    assert summary["accepted"] == 0
    assert summary["completed"] == 0


@pytest.mark.scenario("S-RESET-RECOVER")
async def test_s_reset_recover(pipe_vialu__env):
    """A uop submitted after reset release completes exactly once."""

    env = pipe_vialu__env
    await env.reset()
    uop = Uop.legal(robIdx_value=0x31, uopIdx=0, latency=0)
    assert (await env.offer(uop)).accepted is True
    snaps = await _collect(env, 8)
    assert _ex0_snapshot(snaps, (0, 0x31, 0, 0)) is not None
    assert any(snapshot.is1_success for snapshot in snaps)
    assert (await env.finish(observe_cycles=2))["completed"] == 1


@pytest.mark.scenario("S-RESET-FLUSH")
async def test_s_reset_flush(pipe_vialu__env):
    """Reset and flush on the same edge both clear the in-flight valid bits."""

    env = pipe_vialu__env
    await env.reset()
    uops = [Uop.legal(robIdx_value=0x02 + index, uopIdx=0, latency=0) for index in range(2)]
    for uop in uops:
        await env.offer(uop)
    edge = await env.reset_flush_edge(FlushBoundary(robIdx_value=0x30, level=1))
    assert edge.is_idle(), "C-RESET: reset+flush edge must show no valid output"
    for uop in uops:
        env.ledger.record_cancel(uop.identity())

    new_uop = Uop.legal(robIdx_value=0x04, uopIdx=0, latency=0)
    assert (await env.offer(new_uop)).accepted is True
    snaps = await _collect(env, 8)
    assert _ex0_snapshot(snaps, (0, 0x04, 0, 0)) is not None
    assert (await env.finish(observe_cycles=2))["completed"] == 1
