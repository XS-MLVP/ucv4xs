"""Per-scenario real-DUT tests for the active verification scenarios.

Each test drives the native ``IssuePipeFaluFmul`` only through the transaction
environment (``accept`` / ``step`` / ``flush`` / ``writeback_m2``), states the
legal stimulus, derives the expected result from the provided contract (never
from the DUT), compares the sampled output fields, and settles the per-identity
completion obligation or records the cancellation consequence.

Basis notes kept explicit:

* writeback/wakeup identity and counts come from the independent offered-uop
  history, not from reading the DUT to build the expected value;
* numeric FALU/FMUL data is not compared (``OPEN-EXEC-01``);
* the FEX3 result taps encode the documented latency field (FALU at 0/1, FMUL at
  0/1/2, ``IssuePipeFaluFmul.md#P-EXEC-WB``); these tests use field 1 for the
  2-stage FALU result and field 2 for the 3-stage FMUL result and check only the
  interface fields (wen/pdest/robIdx), never the numeric payload;
* ``ex0RespFailLat1Next`` one-cycle forwarding and the load-M4 ex0/ex1 result
  domains are inferred/open (``OPEN-WAIT-ENC``/``OPEN-ENV-01``) and are observed
  or left to the spec residual, not asserted as confirmed behaviour.
"""

import pytest

from suites.backend.fp_region.testbenches.pipe_falu_fmul.env.monitor import dispatch_identity
from suites.backend.fp_region.testbenches.pipe_falu_fmul.transactions import Flush, M2Writeback, falu_uop


FALU_FUTYPE = 1 << 11
FMUL_FUTYPE = 1 << 12


def _all_dispatches(env):
    return [s for s in env.monitor.history if s.ex0["out_ex0_valid"]]


def _dispatches_of(env, identity):
    return [
        snapshot
        for snapshot in env.monitor.history
        if snapshot.ex0["out_ex0_valid"]
        and dispatch_identity(snapshot.ex0) == tuple(identity)
    ]


def _fp_writebacks(env, pdest):
    return [
        s
        for s in env.monitor.history
        if s.writeback["out_fpWbNext_wen"]
        and s.writeback["out_fpWbNext_pdest"] == pdest
    ]


def _rob_writebacks_for(env, uop):
    key = (uop.robIdx_flag, uop.robIdx_value, uop.robIdx_isFormer)
    return [
        s
        for s in env.monitor.history
        if s.writeback["out_robWbNext_valid"]
        and (
            s.writeback["out_robWbNext_bits_robIdx_flag"],
            s.writeback["out_robWbNext_bits_robIdx_value"],
            s.writeback["out_robWbNext_bits_robIdx_isFormer"],
        )
        == key
    ]


def _m2_wakeups(env, pdest):
    return [
        s
        for s in env.monitor.history
        if s.wakeup["out_fpWbM2Wakeup_wen"]
        and s.wakeup["out_fpWbM2Wakeup_pdest"] == pdest
    ]


def _m4_wakeups(env, pdest):
    return [
        s
        for s in env.monitor.history
        if s.wakeup["out_fpWbM4Wakeup_wen"]
        and s.wakeup["out_fpWbM4Wakeup_pdest"] == pdest
    ]


def _assert_success_constants_history(env):
    for snapshot in env.monitor.history:
        assert snapshot.response["out_is0Resp_success"] == 0
        assert snapshot.response["out_is1Resp_success"] == 0


def _hold(env, cycles=8):
    """Advance the real DUT a bounded window and check the success constants."""
    env.step(cycles)
    snapshot = env.monitor.latest()
    env.checker.check_success_constants(snapshot.response)
    return snapshot


def _accept_and_settle(env, uop, max_cycles=40):
    """Drive one legal uop and compare its contract-owned ex0 dispatch fields."""
    acceptance = env.accept(uop)
    assert acceptance.accepted, "legal uop was unexpectedly suppressed"
    snapshot = env.settle(uop.identity(), max_cycles=max_cycles)
    env.checker.check_dispatch(uop, env.frm, snapshot.ex0)
    env.checker.check_success_constants(snapshot.response)
    env.complete(uop.identity())
    return snapshot


def _accept_and_hold(env, uop, cycles=8):
    acceptance = env.accept(uop)
    assert acceptance.accepted, "legal uop was unexpectedly suppressed"
    return _hold(env, cycles=cycles)


def _begin_held_offer(env, uop):
    """Drive one uop with ``in_is0Next_valid`` held across edges (no ready).

    Used only for the confirmed ``fmaSrc3`` wait path, where the DUT must keep
    the same offered uop blocked in the is0 stage until its M2 writeback matches;
    a one-cycle accept would drop it.
    """
    env.emit(uop)
    env.step(2)


def _release_held_offer(env, uop):
    """Drop the held valid so an unblocked wait uop advances exactly once.

    ``is0`` clears on the release edge while ``is1`` captures the uop; the next
    two edges move it to ex0 (with the raw FP-read data present) and expose the
    dispatch, matching the normal accept phase.  Returns that ex0 snapshot.
    """
    env.driver.clear_issue()
    env.tick()
    env.driver.drive_side_data(uop)
    env.tick()
    return env.tick()


@pytest.mark.scenario("S-ACCEPT-FLUSH-SAME")
def test_accept_flush_same_cancels(pipe_falu_fmul__env):
    """Same-cycle flush cancels the offered uop; no downstream completion appears.

    Legal stimulus: one valid uop on ``in_is0Next_*`` while ``in_flush_valid=1``
    in the same cycle with flush robIdx/isFormer/level naming that uop.
    Independent expected (P-ISSUE-ACCEPT): the same-cycle flush wins, so the uop
    is not accepted and produces no ex0/writeback/wakeup.
    Completion: bounded window shows no dispatch for the cancelled identity and
    an in-range control completes once with a real writeback.
    """
    env = pipe_falu_fmul__env
    young = falu_uop(rob_value=0x91, uopIdx=0, pdest=0x1, fuType=FALU_FUTYPE,
                     latency=1, rd_data=(0xA1, 0xA2, 0xA3))
    env.flush(Flush(valid=1, robIdx_flag=0, robIdx_value=0x91,
                    robIdx_isFormer=0, level=1))
    acceptance = env.accept(young)
    env.clear_flush()
    assert not acceptance.accepted
    assert acceptance.cancelled_by_flush
    _hold(env, cycles=8)
    assert _dispatches_of(env, young.identity()) == []
    assert _fp_writebacks(env, young.pdest) == []
    assert _m2_wakeups(env, young.pdest) == []

    control = falu_uop(rob_value=0x92, uopIdx=0, pdest=0x2, fuType=FALU_FUTYPE,
                       latency=1, rd_data=(0xB1, 0xB2, 0xB3))
    _accept_and_settle(env, control)
    env.step(6)
    assert len(_fp_writebacks(env, control.pdest)) == 1
    env.check_complete(identities=(control.identity(),))


@pytest.mark.scenario("S-PIPE-BUBBLE")
def test_pipe_bubble_preserves_order(pipe_falu_fmul__env):
    """A bubble between two uops must not drop or duplicate either uop.

    Legal stimulus: ``in_is0Next_valid`` = 1 (A), 0 (bubble), 1 (B) with stable
    payloads.  Independent expected (P-PIPE-ADVANCE): each uop advances once and
    A dispatches before B.  Completion: both identities settle once in a bounded
    window with no phantom valid produced by the bubble.
    """
    env = pipe_falu_fmul__env
    first = falu_uop(rob_value=0xA1, uopIdx=0, pdest=0x1,
                     rd_data=(0x11, 0x12, 0x13))
    second = falu_uop(rob_value=0xA2, uopIdx=0, pdest=0x2,
                      rd_data=(0x21, 0x22, 0x23))
    assert env.accept(first).accepted
    env.step(1)
    assert env.accept(second).accepted
    env.step(12)

    first_hits = _dispatches_of(env, first.identity())
    second_hits = _dispatches_of(env, second.identity())
    assert len(first_hits) == 1
    assert len(second_hits) == 1
    assert first_hits[0].cycle < second_hits[0].cycle
    assert len(_all_dispatches(env)) == 2, "bubble produced a phantom dispatch"
    env.checker.check_dispatch(first, env.frm, first_hits[0].ex0)
    env.checker.check_dispatch(second, env.frm, second_hits[0].ex0)
    env.complete(first.identity())
    env.complete(second.identity())
    env.check_complete()
    assert env.checker.checks > 0


@pytest.mark.scenario("S-WAIT-M2-MISMATCH")
def test_wait_m2_mismatch_then_release(pipe_falu_fmul__env):
    """A ``fmaSrc3Wait==1`` uop holds until its M2 writeback matches, then proceeds.

    Legal stimulus: ``fmaSrc3Wait=1``, ``bypassSource_2_idx=5``, ``psrc_2=P``;
    first drive M2 slot 5 with ``wen=0`` then with ``wen=1, pdest=P``.
    Independent expected (P-PIPE-ADVANCE): no ex0 dispatch while mismatched; one
    dispatch after the match.  Completion: blocked then released exactly once.
    """
    env = pipe_falu_fmul__env
    slot = 5
    psrc2 = 0x77
    uop = falu_uop(rob_value=0xB1, uopIdx=0, pdest=0x0D, fmaSrc3Wait=1,
                   bypassSource=(0, 0, slot), psrc=(0, 0, psrc2),
                   rd_data=(0x31, 0x32, 0x33))
    env.writeback_m2(slot, M2Writeback(wen=0, pdest=psrc2))
    _begin_held_offer(env, uop)
    _hold(env, cycles=5)
    assert _dispatches_of(env, uop.identity()) == []
    assert _fp_writebacks(env, uop.pdest) == []

    env.writeback_m2(slot, M2Writeback(wen=1, pdest=psrc2))
    snapshot = _release_held_offer(env, uop)
    assert snapshot.ex0["out_ex0_valid"] == 1
    env.checker.check_dispatch(uop, env.frm, snapshot.ex0)
    env.checker.check_success_constants(snapshot.response)
    env.complete(uop.identity())
    env.check_complete(identities=(uop.identity(),))
    assert len(_dispatches_of(env, uop.identity())) == 1


@pytest.mark.scenario("S-WAIT-ENC-IS0")
def test_wait_enc_is0_blocks(pipe_falu_fmul__env):
    """An is0 wait==1 uop blocks while M2 is unmatched, then releases on a match.

    Legal stimulus: ``fmaSrc3Wait=1`` with mismatching M2 held, then a matching
    M2 (wen=1, pdest=psrc_2).  Independent expected (R-WAIT confirmed blocking):
    no ex0 dispatch while mismatched and one dispatch after the match.
    The ``srcCancel_2`` consequence is RTL-inferred (OPEN-WAIT-ENC); it is
    observed at the is0 stage, not used to upgrade the requirement basis.
    """
    env = pipe_falu_fmul__env
    slot = 3
    psrc2 = 0x66
    uop = falu_uop(rob_value=0xB2, uopIdx=0, pdest=0x0E, fmaSrc3Wait=1,
                   bypassSource=(0, 0, slot), psrc=(0, 0, psrc2),
                   rd_data=(0x34, 0x35, 0x36))
    env.writeback_m2(slot, M2Writeback(wen=0, pdest=0x1F))
    _begin_held_offer(env, uop)
    assert env.monitor.latest().response["out_is0Resp_srcCancel_2"] == 1
    _hold(env, cycles=6)
    assert _dispatches_of(env, uop.identity()) == []

    env.writeback_m2(slot, M2Writeback(wen=1, pdest=psrc2))
    snapshot = _release_held_offer(env, uop)
    assert snapshot.ex0["out_ex0_valid"] == 1
    env.checker.check_dispatch(uop, env.frm, snapshot.ex0)
    env.complete(uop.identity())
    env.check_complete(identities=(uop.identity(),))


@pytest.mark.scenario("S-FPREAD-SRC2-WAIT0")
def test_fpread_src2_wait0_boundary(pipe_falu_fmul__env):
    """Source 2 requests a read only while ``fmaSrc3Wait==0``.

    Legal stimulus: source 2 ``fpRen_2=1``, ``bypassDelay_2=2`` once with
    ``fmaSrc3Wait=0`` and once with ``fmaSrc3Wait=1`` (M2 matched so the uop is
    still allowed to advance).  Independent expected (P-FP-READ):
    ``out_is0FpRdAddr_2_ren`` is 1 at wait==0 and 0 at wait==1; others 0.
    """
    env = pipe_falu_fmul__env
    psrc2_match = 0x33
    match = falu_uop(rob_value=0xC1, uopIdx=1, pdest=0x2, fpRen=(0, 0, 1),
                     bypassDelay=(0, 0, 2), fmaSrc3Wait=0,
                     psrc=(0, 0, psrc2_match), rd_data=(0x37, 0x38, 0x39))
    acceptance = env.accept(match)
    assert acceptance.accepted
    env.step(1)
    snapshot = env.monitor.latest()
    assert snapshot.fpread["out_is0FpRdAddr_2_ren"] == 1
    assert snapshot.fpread["out_is0FpRdAddr_2_addr"] == psrc2_match
    for source in range(3):
        env.checker.check_fp_read(match, snapshot.fpread, source)
    dispatch = env.settle(match.identity(), max_cycles=24)
    env.checker.check_dispatch(match, env.frm, dispatch.ex0)
    env.complete(match.identity())

    psrc2_block = 0x3A
    blocked = falu_uop(rob_value=0xCA, uopIdx=1, pdest=0x3, fpRen=(0, 0, 1),
                       bypassDelay=(0, 0, 2), fmaSrc3Wait=1,
                       bypassSource=(0, 0, 2), psrc=(0, 0, psrc2_block),
                       rd_data=(0x3B, 0x3C, 0x3D))
    env.writeback_m2(2, M2Writeback(wen=1, pdest=psrc2_block))
    acceptance = env.accept(blocked)
    assert acceptance.accepted
    env.step(1)
    snapshot = env.monitor.latest()
    assert snapshot.fpread["out_is0FpRdAddr_2_ren"] == 0
    for source in range(3):
        env.checker.check_fp_read(blocked, snapshot.fpread, source)
    dispatch = env.settle(blocked.identity(), max_cycles=24)
    env.checker.check_dispatch(blocked, env.frm, dispatch.ex0)
    env.complete(blocked.identity())
    env.check_complete(identities=(match.identity(), blocked.identity()))


@pytest.mark.scenario("S-BYPASS-DELAY-CTRL")
def test_bypass_delay_ctrl_passthrough(pipe_falu_fmul__env):
    """Bypass control fields are copied exactly to the ex0 dispatch.

    Legal stimulus: per-source ``fpRen``/``bypassDelay``/``bypassSource``
    combinations on a normal uop with delays 0/1/2.  Independent expected
    (P-BYPASS + P-FP-READ): the ``out_ex0_bits_bypassCtrl_*`` group equals the
    input and ``ren = fpRen & bypassDelay[1]`` (0, 0, 1 here).
    """
    env = pipe_falu_fmul__env
    uop = falu_uop(rob_value=0xC2, uopIdx=0, pdest=0x3, fpRen=(1, 1, 1),
                   gpRen=(1, 0, 0), vpRen=(0, 1, 0),
                   bypassDelay=(0, 1, 2), bypassSource=(0, 1, 2),
                   rd_data=(0x3A, 0x3B, 0x3C))
    acceptance = env.accept(uop)
    assert acceptance.accepted
    env.step(1)
    fpread = env.monitor.latest().fpread
    assert fpread["out_is0FpRdAddr_0_ren"] == 0
    assert fpread["out_is0FpRdAddr_1_ren"] == 0
    assert fpread["out_is0FpRdAddr_2_ren"] == 1
    for source in range(3):
        env.checker.check_fp_read(uop, fpread, source)
    dispatch = env.settle(uop.identity(), max_cycles=24)
    env.checker.check_dispatch(uop, env.frm, dispatch.ex0)
    env.checker.check_success_constants(dispatch.response)
    env.complete(uop.identity())
    env.check_complete(identities=(uop.identity(),))


@pytest.mark.scenario("S-BYPASS-RAW-RDDATA")
def test_bypass_raw_rddata_passthrough(pipe_falu_fmul__env):
    """``out_ex0_bits_data_src_*`` equals the raw read data fed at is1Next.

    Legal stimulus: known ``in_is1FpRdDataNext_*_data`` values carried by an ex0
    uop.  Independent expected (R-BYPASS-OBS): the top-level ``data_src``
    reproduces the raw read data; it is not the internal bypass-selected operand.
    """
    env = pipe_falu_fmul__env
    uop = falu_uop(rob_value=0xC3, uopIdx=0, pdest=0x4,
                   rd_data=(0xDEADBEEF, 0x0123456789ABCDEF, 0xFEDCBA98))
    snapshot = _accept_and_settle(env, uop)
    for source in range(3):
        assert snapshot.ex0["out_ex0_bits_data_src_%d" % source] == uop.rd_data[source]
    env.check_complete(identities=(uop.identity(),))


@pytest.mark.scenario("S-EXEC-FALU-WB")
def test_exec_falu_writeback(pipe_falu_fmul__env):
    """A FALU uop writes back fp/rob exactly once at its latency stage.

    Legal stimulus: FALU-class uop (``fuType[11]``), documented result-tap field
    ``latency=1`` (the 2-stage FALU result), ``fpWen=1``, ``pdest=D``,
    ``robIdx=R``.  Independent expected (P-EXEC-WB): exactly one
    ``out_fpWbNext_wen``/``pdest`` and one matching ``out_robWbNext`` for this
    identity; numeric data is not judged (OPEN-EXEC-01).
    """
    env = pipe_falu_fmul__env
    uop = falu_uop(rob_value=0xC4, uopIdx=0, pdest=0x5, fuType=FALU_FUTYPE,
                   opcode=0, latency=1, fpWen=1, fflagsWen=1,
                   rd_data=(0x41, 0x42, 0x43))
    dispatch = _accept_and_settle(env, uop)
    env.step(14)
    fp = _fp_writebacks(env, uop.pdest)
    rob = _rob_writebacks_for(env, uop)
    assert len(fp) == 1, "expected exactly one FALU fp writeback, got %d" % len(fp)
    assert len(rob) == 1, "expected exactly one FALU rob writeback, got %d" % len(rob)
    assert fp[0].cycle > dispatch.cycle
    assert fp[0].cycle == rob[0].cycle
    env.check_complete(identities=(uop.identity(),))


@pytest.mark.scenario("S-EXEC-FMUL-WB")
def test_exec_fmul_writeback(pipe_falu_fmul__env):
    """An FMUL uop writes back exactly once at latency 3 (field 2).

    Legal stimulus: FMUL-class uop (``fuType[12]``, ``opcode[5]=1``) with
    result-tap field ``latency=2`` (the 3-stage FMUL result), ``fpWen=1``.
    Independent expected (P-EXEC-WB): one ``out_fpWbNext_wen``/``out_robWbNext``
    for this identity; numeric data not judged (OPEN-EXEC-01).
    """
    env = pipe_falu_fmul__env
    uop = falu_uop(rob_value=0xC5, uopIdx=0, pdest=0x6, fuType=FMUL_FUTYPE,
                   opcode=0, latency=2, fpWen=1, fmaSrc3LoadM4=0,
                   rd_data=(0x51, 0x52, 0x53))
    dispatch = _accept_and_settle(env, uop)
    env.step(16)
    fp = _fp_writebacks(env, uop.pdest)
    rob = _rob_writebacks_for(env, uop)
    assert len(fp) == 1, "expected exactly one FMUL fp writeback, got %d" % len(fp)
    assert len(rob) == 1, "expected exactly one FMUL rob writeback, got %d" % len(rob)
    assert fp[0].cycle > dispatch.cycle
    assert fp[0].cycle == rob[0].cycle
    env.check_complete(identities=(uop.identity(),))


@pytest.mark.scenario("S-EXEC-NOFPWEN")
def test_exec_no_fpwen(pipe_falu_fmul__env):
    """``fpWen=0`` must not produce a floating-point register write.

    Legal stimulus: otherwise-valid FALU uop (``fuType[11]``, result-tap field
    ``latency=1``) with ``fpWen=0``.  Independent expected (P-EXEC-WB): no
    ``out_fpWbNext_wen`` for this destination while the rest of the pipeline
    still advances.
    """
    env = pipe_falu_fmul__env
    uop = falu_uop(rob_value=0xC6, uopIdx=0, pdest=0x7, fuType=FALU_FUTYPE,
                   fpWen=0, latency=1, rd_data=(0x54, 0x55, 0x56))
    _accept_and_settle(env, uop)
    env.step(14)
    assert _fp_writebacks(env, uop.pdest) == []
    env.check_complete(identities=(uop.identity(),))


@pytest.mark.scenario("S-WAKEUP-M2-LAT")
def test_wakeup_m2_latency(pipe_falu_fmul__env):
    """M2 wakeup fires for ``fuType[14]=0`` at latency 1/2/3, not for the control.

    Legal stimulus: ``fpWen=1`` uops at latency 1, 2 and 3 plus a
    ``fuType[14]=1`` negative control.  Independent expected (P-WAKEUP): one
    M2 ``wen``/``pdest`` event per positive latency and none for the control.
    """
    env = pipe_falu_fmul__env
    pdests = {1: 0x10, 2: 0x11, 3: 0x12}
    rob = 0xD0
    identities = []
    for latency in (1, 2, 3):
        rob += 1
        uop = falu_uop(rob_value=rob, uopIdx=0, pdest=pdests[latency], fuType=0,
                       latency=latency, fpWen=1)
        _accept_and_settle(env, uop)
        env.step(14)
        hits = _m2_wakeups(env, uop.pdest)
        assert len(hits) == 1, (
            "latency=%d expected one M2 wakeup, got %d" % (latency, len(hits))
        )
        identities.append(uop.identity())

    control = falu_uop(rob_value=0xD9, uopIdx=0, pdest=0x13, fuType=(1 << 14),
                       latency=2, fpWen=1)
    _accept_and_settle(env, control)
    env.step(14)
    assert _m2_wakeups(env, control.pdest) == []
    identities.append(control.identity())
    env.check_complete(identities=tuple(identities))


@pytest.mark.scenario("S-WAKEUP-M4")
def test_wakeup_m4_condition(pipe_falu_fmul__env):
    """M4 wakeup fires for the FMUL condition; the negative control does not.

    Legal stimulus: ``fuType[12]=1``, ``opcode[5]=1``, ``fmaSrc3LoadM4=0`` uop,
    plus an ``opcode[5]=0`` negative control.  Independent expected (P-WAKEUP):
    one same-cycle ``out_fpWbM4Wakeup_wen``/``pdest`` for the positive case and
    none for the control (``isLoad=0`` is RTL-inferred; observed, not upgraded).
    """
    env = pipe_falu_fmul__env
    positive = falu_uop(rob_value=0xD4, uopIdx=0, pdest=0x14, fuType=FMUL_FUTYPE,
                        opcode=(1 << 5), latency=2, fpWen=1, fmaSrc3LoadM4=0)
    _accept_and_settle(env, positive)
    env.step(12)
    hits = _m4_wakeups(env, positive.pdest)
    assert len(hits) == 1, "expected one M4 wakeup, got %d" % len(hits)
    assert hits[0].wakeup["out_fpWbM4Wakeup_isLoad"] == 0

    control = falu_uop(rob_value=0xD5, uopIdx=0, pdest=0x15, fuType=FMUL_FUTYPE,
                       opcode=0, latency=2, fpWen=1, fmaSrc3LoadM4=0)
    _accept_and_settle(env, control)
    env.step(12)
    assert _m4_wakeups(env, control.pdest) == []
    env.check_complete(identities=(positive.identity(), control.identity()))


@pytest.mark.scenario("S-RESP-RDFAIL")
def test_resp_rd_fail(pipe_falu_fmul__env):
    """A same-cycle ``in_is0RdFail`` reports ``is0Resp_fail`` for that uop.

    Legal stimulus: valid uop with ``in_is0RdFail=1`` on the acceptance edge and
    a no-fail control.  Independent expected (P-RESP-CANCEL): ``fail=1`` once and
    no success for that identity; the control does not assert fail.
    """
    env = pipe_falu_fmul__env
    uop = falu_uop(rob_value=0xE1, uopIdx=0, pdest=0x20, latency=2,
                   rd_data=(0x61, 0x62, 0x63))
    env.driver.drive_rd_fail(1)
    acceptance = env.accept(uop)
    assert acceptance.accepted
    env.step(1)
    snapshot = env.monitor.latest()
    env.driver.drive_rd_fail(0)
    assert snapshot.response["out_is0Resp_fail"] == 1
    assert snapshot.response["out_is0Resp_success"] == 0
    env.step(4)

    control = falu_uop(rob_value=0xE7, uopIdx=0, pdest=0x21, latency=2,
                       rd_data=(0x64, 0x65, 0x66))
    acceptance = env.accept(control)
    assert acceptance.accepted
    env.step(1)
    assert env.monitor.latest().response["out_is0Resp_fail"] == 0
    dispatch = env.settle(control.identity(), max_cycles=24)
    env.checker.check_dispatch(control, env.frm, dispatch.ex0)
    env.complete(control.identity())
    env.check_complete(identities=(control.identity(),))


@pytest.mark.scenario("S-RESP-EX0FAILLAT1")
def test_resp_ex0_fail_lat1(pipe_falu_fmul__env):
    """A per-slot ``ex0RespFailLat1`` cancels the matching is0 source.

    Legal stimulus: ``bypassDelay_source=0`` with ``bypassSource_source=k`` and
    ``in_ex0RespFailLat1_k=1`` on the acceptance edge; a ``bypassDelay!=0``
    control with the same slot must not cancel.  Independent expected
    (P-RESP-CANCEL): ``out_is0Resp_srcCancel_source=1`` for the zero-delay case
    and 0 for the delay!=0 control.  The one-cycle ``ex0FailLat1Next`` forward is
    inferred/open and is not asserted here.
    """
    env = pipe_falu_fmul__env
    slot = 2
    uop = falu_uop(rob_value=0xE2, uopIdx=0, pdest=0x21,
                   bypassDelay=(0, 0, 0), bypassSource=(slot, slot, slot),
                   rd_data=(0x64, 0x65, 0x66))
    env.driver.drive_ex0_fail_lat1(slot, 1)
    acceptance = env.accept(uop)
    assert acceptance.accepted
    env.step(1)
    snapshot = env.monitor.latest()
    env.driver.drive_ex0_fail_lat1(slot, 0)
    for source in range(3):
        assert snapshot.response["out_is0Resp_srcCancel_%d" % source] == 1
    env.step(4)

    control = falu_uop(rob_value=0xE8, uopIdx=0, pdest=0x22,
                       bypassDelay=(1, 1, 1), bypassSource=(slot, slot, slot),
                       rd_data=(0x67, 0x68, 0x69))
    env.driver.drive_ex0_fail_lat1(slot, 1)
    acceptance = env.accept(control)
    assert acceptance.accepted
    env.step(1)
    snapshot = env.monitor.latest()
    env.driver.drive_ex0_fail_lat1(slot, 0)
    for source in range(3):
        assert snapshot.response["out_is0Resp_srcCancel_%d" % source] == 0
    dispatch = env.settle(control.identity(), max_cycles=24)
    env.checker.check_dispatch(control, env.frm, dispatch.ex0)
    env.complete(control.identity())
    env.check_complete(identities=(control.identity(),))


@pytest.mark.scenario("S-RESP-LDCANCEL")
def test_resp_load_cancel(pipe_falu_fmul__env):
    """A per-slot ``ld2Cancel`` cancels the matching is0 source for slots 4/5/6.

    Legal stimulus: ``bypassSource_source_idx in {4,5,6}`` with
    ``bypassDelay_source=2`` and the matching ``in_ldCancel_*_ld2Cancel=1`` on
    the acceptance edge.  Independent expected (P-RESP-CANCEL):
    ``out_is0Resp_srcCancel_0=1`` and the cancelled uop produces no ex0
    dispatch.  A no-cancel control flows through and completes.
    """
    env = pipe_falu_fmul__env
    cancelled = []
    for slot in (4, 5, 6):
        rob = 0xE3 + slot
        uop = falu_uop(rob_value=rob & 0xFF, uopIdx=0, pdest=0x22 + slot,
                       bypassDelay=(2, 0, 0), bypassSource=(slot, 0, 0),
                       fpRen=(1, 0, 0), rd_data=(0x67, 0x68, 0x69))
        branch = slot - 4
        env.driver.drive_load_cancel(branch, ld1=0, ld2=1)
        acceptance = env.accept(uop)
        assert acceptance.accepted
        env.step(1)
        snapshot = env.monitor.latest()
        env.driver.drive_load_cancel(branch, ld1=0, ld2=0)
        assert snapshot.response["out_is0Resp_srcCancel_0"] == 1
        env.step(4)
        assert _dispatches_of(env, uop.identity()) == []
        cancelled.append(uop)

    control = falu_uop(rob_value=0xEA & 0xFF, uopIdx=0, pdest=0x2A,
                       bypassDelay=(2, 0, 0), bypassSource=(5, 0, 0),
                       fpRen=(1, 0, 0), rd_data=(0x6A, 0x6B, 0x6C))
    _accept_and_settle(env, control)
    env.check_complete(identities=(control.identity(),))


@pytest.mark.scenario("S-RESP-SUCCESS-CONST")
def test_resp_success_constant(pipe_falu_fmul__env):
    """is0/is1 success stay constant 0; load-cancel and wait==2 do not complete.

    Legal stimulus: one normal-completion uop plus a load-cancel variant and a
    ``fmaSrc3Wait==2`` variant (M2 released afterwards).  Independent expected
    (P-RESP-CANCEL): ``is0``/``is1`` success are identically 0 across the run,
    and the two negatives produce no ex0 dispatch.
    """
    env = pipe_falu_fmul__env
    normal = falu_uop(rob_value=0xE4, uopIdx=0, pdest=0x23,
                      rd_data=(0x6A, 0x6B, 0x6C))
    _accept_and_settle(env, normal)
    env.step(4)
    _assert_success_constants_history(env)

    load_cancel = falu_uop(rob_value=0xE5, uopIdx=0, pdest=0x24,
                           bypassDelay=(2, 0, 0), bypassSource=(5, 0, 0),
                           fpRen=(1, 0, 0), rd_data=(0x6D, 0x6E, 0x6F))
    env.driver.drive_load_cancel(1, ld1=0, ld2=1)
    assert env.accept(load_cancel).accepted
    env.step(1)
    env.driver.drive_load_cancel(1, ld1=0, ld2=0)
    _hold(env, cycles=6)
    assert _dispatches_of(env, load_cancel.identity()) == []
    _assert_success_constants_history(env)

    wait2 = falu_uop(rob_value=0xE6, uopIdx=0, pdest=0x25, fmaSrc3Wait=2,
                     bypassSource=(0, 0, 3), psrc=(0, 0, 0x44),
                     rd_data=(0x70, 0x71, 0x72))
    env.writeback_m2(3, M2Writeback(wen=0, pdest=0x44))
    _begin_held_offer(env, wait2)
    _hold(env, cycles=6)
    assert _dispatches_of(env, wait2.identity()) == []
    _assert_success_constants_history(env)
    env.check_complete(identities=(normal.identity(),))


@pytest.mark.scenario("S-FLUSH-YOUNG")
def test_flush_young(pipe_falu_fmul__env):
    """A flush younger than an in-flight uop cancels only the young uop.

    Legal stimulus: older uop O in flight, younger uop Y at is0, then
    ``in_flush_valid`` with robIdx/isFormer/level naming Y.  Independent expected
    (P-FLUSH): Y produces no ex0/writeback/wakeup and O completes once.
    """
    env = pipe_falu_fmul__env
    older = falu_uop(rob_value=0xF0, uopIdx=0, pdest=0x30, fuType=FALU_FUTYPE,
                     latency=1, rd_data=(0x73, 0x74, 0x75))
    younger = falu_uop(rob_value=0xF1, uopIdx=0, pdest=0x31, fuType=FALU_FUTYPE,
                       latency=1, rd_data=(0x76, 0x77, 0x78))
    assert env.accept(older).accepted
    assert env.accept(younger).accepted
    env.flush(Flush(valid=1, robIdx_flag=0, robIdx_value=0xF1,
                    robIdx_isFormer=0, level=1))
    env.step(10)
    env.clear_flush()
    env.step(8)

    older_hits = _dispatches_of(env, older.identity())
    assert len(older_hits) == 1
    env.checker.check_dispatch(older, env.frm, older_hits[0].ex0)
    assert _dispatches_of(env, younger.identity()) == []
    assert _fp_writebacks(env, younger.pdest) == []
    assert _m2_wakeups(env, younger.pdest) == []
    assert len(_fp_writebacks(env, older.pdest)) == 1
    env.complete(older.identity())
    env.check_complete(identities=(older.identity(),))


@pytest.mark.scenario("S-FLUSH-OLDER-SURVIVE")
def test_flush_older_survive(pipe_falu_fmul__env):
    """A flush younger than the in-flight uop must not cancel it.

    Legal stimulus: in-flight older uop O, flush robIdx younger than O.
    Independent expected (P-FLUSH): O survives, dispatches once and writes back
    once; the cancel is not widened.  Negative control for the age comparison.
    """
    env = pipe_falu_fmul__env
    older = falu_uop(rob_value=0xF2, uopIdx=0, pdest=0x32, fuType=FALU_FUTYPE,
                     latency=1, rd_data=(0x79, 0x7A, 0x7B))
    assert env.accept(older).accepted
    env.flush(Flush(valid=1, robIdx_flag=0, robIdx_value=0xF3,
                    robIdx_isFormer=0, level=1))
    env.step(8)
    env.clear_flush()
    env.step(8)

    hits = _dispatches_of(env, older.identity())
    assert len(hits) == 1, "older uop was wrongly cancelled"
    env.checker.check_dispatch(older, env.frm, hits[0].ex0)
    assert len(_fp_writebacks(env, older.pdest)) == 1
    env.complete(older.identity())
    env.check_complete(identities=(older.identity(),))


@pytest.mark.scenario("S-RESET-ASYNC")
def test_reset_async_clears(pipe_falu_fmul__env):
    """Asynchronous reset clears valid/responses and suppresses writeback.

    Legal stimulus: an in-flight FALU uop, then ``reset=1`` held across edges
    before release.  Independent expected (P-RESET): during reset
    ``out_ex0_valid=0``, ``out_*Resp_*`` clear and no valid ``out_fpWbNext_wen``;
    the reset-cleared identity never completes.  The M2 residue is excluded
    (OPEN-RESET-WAKEUP-01) and not asserted.
    """
    env = pipe_falu_fmul__env
    uop = falu_uop(rob_value=0xF4, uopIdx=0, pdest=0x33, fuType=FALU_FUTYPE,
                   latency=1, rd_data=(0x7C, 0x7D, 0x7E))
    assert env.accept(uop).accepted
    env.step(2)

    getattr(env, "dut").reset.value = 1
    env.step(2)
    for snapshot in env.monitor.history[-2:]:
        assert snapshot.ex0["out_ex0_valid"] == 0
        assert snapshot.writeback["out_fpWbNext_wen"] == 0
        assert snapshot.wakeup["out_fpWbM4Wakeup_wen"] == 0
        for stage in ("is0", "is1", "ex0", "ex1"):
            assert snapshot.response["out_%sResp_fail" % stage] == 0
            assert snapshot.response["out_%sResp_success" % stage] == 0
            for source in range(3):
                assert snapshot.response["out_%sResp_srcCancel_%d" % (stage, source)] == 0
    getattr(env, "dut").reset.value = 0
    env.step(4)
    assert _dispatches_of(env, uop.identity()) == []
    assert _fp_writebacks(env, uop.pdest) == []


@pytest.mark.scenario("S-RESET-RELEASE")
def test_reset_release_accepts(pipe_falu_fmul__env):
    """After reset release the pipeline accepts and completes a new uop once.

    Legal stimulus: ``reset`` released, then a fresh legal FALU uop on the next
    edge.  Independent expected (P-RESET): the new identity is accepted,
    dispatches once and writes back once with no reset residue.
    """
    env = pipe_falu_fmul__env
    getattr(env, "dut").reset.value = 1
    env.step(2)
    getattr(env, "dut").reset.value = 0
    env.step(1)
    uop = falu_uop(rob_value=0xF5, uopIdx=0, pdest=0x34, fuType=FALU_FUTYPE,
                   latency=1, rd_data=(0x7F, 0x80, 0x81))
    _accept_and_settle(env, uop)
    env.step(12)
    assert len(_dispatches_of(env, uop.identity())) == 1
    assert len(_fp_writebacks(env, uop.pdest)) == 1
    env.check_complete(identities=(uop.identity(),))


@pytest.mark.scenario("S-ACCEPT-BASIC")
def test_accept_basic_single_completion(pipe_falu_fmul__env):
    """A legal accepted uop dispatches and writes back exactly once.

    Legal stimulus: one FALU-class uop (``fuType[11]``, result-tap field 1) with
    ``fpWen=1``/``fflagsWen=1``, ``in_flush_valid=0``.  Independent expected
    (P-ISSUE-ACCEPT + P-EXEC-WB): one ex0 dispatch matching the input fields, one
    fp writeback to its pdest and one rob writeback to its robIdx.
    """
    env = pipe_falu_fmul__env
    uop = falu_uop(rob_value=0x11, uopIdx=0, pdest=0x40, fuType=FALU_FUTYPE,
                   latency=1, fpWen=1, fflagsWen=1,
                   rd_data=(0x1111222233334444, 0x5555666677778888, 0x9999AAAABBBBCCCC))
    _accept_and_settle(env, uop)
    env.step(12)
    assert len(_dispatches_of(env, uop.identity())) == 1
    assert len(_fp_writebacks(env, uop.pdest)) == 1
    assert len(_rob_writebacks_for(env, uop)) == 1
    env.check_complete(identities=(uop.identity(),))


@pytest.mark.scenario("S-ACCEPT-BACKTOBACK")
def test_accept_back_to_back_order(pipe_falu_fmul__env):
    """Two back-to-back uops are each accepted and dispatched once, in order.

    Legal stimulus: two consecutive ``in_is0Next_valid=1`` edges with different
    identities and no flush.  Independent expected (P-ISSUE-ACCEPT / P-PIPE):
    one dispatch per identity, A before B, no merge or duplicate.
    """
    env = pipe_falu_fmul__env
    first = falu_uop(rob_value=0x81, uopIdx=0, pdest=0x20,
                     rd_data=(0xA1, 0xA2, 0xA3))
    second = falu_uop(rob_value=0x82, uopIdx=0, pdest=0x21,
                      rd_data=(0xB1, 0xB2, 0xB3))
    assert env.accept(first).accepted
    assert env.accept(second).accepted
    env.step(16)

    first_hits = _dispatches_of(env, first.identity())
    second_hits = _dispatches_of(env, second.identity())
    assert len(first_hits) == 1
    assert len(second_hits) == 1
    assert first_hits[0].cycle < second_hits[0].cycle
    env.checker.check_dispatch(first, env.frm, first_hits[0].ex0)
    env.checker.check_dispatch(second, env.frm, second_hits[0].ex0)
    env.complete(first.identity())
    env.complete(second.identity())
    env.check_complete()


@pytest.mark.scenario("S-FPREAD-HIT")
def test_fpread_hit_requests_all_sources(pipe_falu_fmul__env):
    """Each source with ``fpRen=1`` and ``bypassDelay[1]=1`` requests a read.

    Legal stimulus: all three sources ``fpRen=1``, ``bypassDelay=2``, distinct
    psrc values, src2 ``fmaSrc3Wait=0``.  Independent expected (P-FP-READ):
    ``out_is0FpRdAddr_s_ren=1`` and ``addr=psrc_s`` for each source, with the
    input robIdx/chanelIdx identity.
    """
    env = pipe_falu_fmul__env
    uop = falu_uop(rob_value=0x61, uopIdx=2, chanelIdx=2, pdest=0x41,
                   fpRen=(1, 1, 1), bypassDelay=(2, 2, 2), fmaSrc3Wait=0,
                   psrc=(0x11, 0x22, 0x33))
    assert env.accept(uop).accepted
    env.step(1)
    fpread = env.monitor.latest().fpread
    for source in range(3):
        assert fpread["out_is0FpRdAddr_%d_ren" % source] == 1
        assert fpread["out_is0FpRdAddr_%d_addr" % source] == uop.psrc[source]
        env.checker.check_fp_read(uop, fpread, source)
    dispatch = env.settle(uop.identity(), max_cycles=24)
    env.checker.check_dispatch(uop, env.frm, dispatch.ex0)
    env.complete(uop.identity())
    env.check_complete(identities=(uop.identity(),))


@pytest.mark.scenario("S-FPREAD-NOHIT")
def test_fpread_no_hit_suppresses_requests(pipe_falu_fmul__env):
    """``bypassDelay[1]==0`` suppresses every FP-read request.

    Legal stimulus: ``fpRen=1`` on all sources but ``bypassDelay=(1,0,1)``.
    Independent expected (P-FP-READ): ``out_is0FpRdAddr_s_ren=0`` for all sources
    (negative control for the hit case).
    """
    env = pipe_falu_fmul__env
    uop = falu_uop(rob_value=0x71, uopIdx=1, pdest=0x42,
                   fpRen=(1, 1, 1), bypassDelay=(1, 0, 1),
                   psrc=(0x44, 0x55, 0x66))
    assert env.accept(uop).accepted
    env.step(1)
    fpread = env.monitor.latest().fpread
    for source in range(3):
        assert fpread["out_is0FpRdAddr_%d_ren" % source] == 0
        env.checker.check_fp_read(uop, fpread, source)
    dispatch = env.settle(uop.identity(), max_cycles=24)
    env.checker.check_dispatch(uop, env.frm, dispatch.ex0)
    env.complete(uop.identity())
    env.check_complete(identities=(uop.identity(),))


@pytest.mark.scenario("S-DISPATCH-FIELDS")
def test_dispatch_fields_passthrough(pipe_falu_fmul__env):
    """Ctrl, bypassCtrl and raw read data are copied to the ex0 dispatch.

    Legal stimulus: distinguishable opcode/uopIdx/chanelIdx/bypass fields and raw
    read data.  Independent expected (P-EX0-DISPATCH): every ctrl/bypassCtrl
    field and ``data_src`` equals the offered value (model comparison).
    """
    env = pipe_falu_fmul__env
    uop = falu_uop(rob_value=0x43, uopIdx=5, chanelIdx=3, pdest=0x43,
                   opcode=0x1AB, latency=2, fpWen=1, fflagsWen=1, src12Rev=1,
                   frm=0b001, gpRen=(1, 0, 0), vpRen=(0, 1, 0),
                   bypassDelay=(0, 1, 2), bypassSource=(7, 0, 4),
                   rd_data=(0x0123456789ABCDEF, 0xFEDCBA9876543210, 0x0F1E2D3C4B5A6978))
    _accept_and_settle(env, uop)
    env.check_complete(identities=(uop.identity(),))


@pytest.mark.scenario("S-DISPATCH-DYN-FRM")
def test_dispatch_dynamic_frm(pipe_falu_fmul__env):
    """``frm=3'b111`` takes the live ``in_frm``; a normal frm passes through.

    Legal stimulus: one uop with ``frm=3'b111`` while ``in_frm=0b101`` and one
    with ``frm=0b010``.  Independent expected (P-EX0-DISPATCH): the dynamic uop
    dispatches ``frm=0b101`` and the plain uop keeps ``0b010``.
    """
    env = pipe_falu_fmul__env
    env.set_frm(0b101)
    dynamic = falu_uop(rob_value=0x51, uopIdx=0, pdest=0x44, frm=0b111)
    snapshot = _accept_and_settle(env, dynamic)
    assert snapshot.ex0["out_ex0_bits_ctrl_frm"] == 0b101

    plain = falu_uop(rob_value=0x52, uopIdx=0, pdest=0x45, frm=0b010)
    snapshot = _accept_and_settle(env, plain)
    assert snapshot.ex0["out_ex0_bits_ctrl_frm"] == 0b010
    env.check_complete(identities=(dynamic.identity(), plain.identity()))
