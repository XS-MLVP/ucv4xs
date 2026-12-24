"""Legal-stimulus coverage-closure cases for the IssuePipeFaluFmul cover model.

These cases exist so every declared functional cover bin is exercised by a real
DUT transaction, not by fabricated samples.  Each case drives only legal
``in_is0Next_*`` transactions through the environment, compares the contract
owned ex0 dispatch fields through the independent :mod:`model` (numeric data is
not compared, ``OPEN-EXEC-01``), and settles the identity obligation.  A bin
being reached is still only observational evidence; it never substitutes for
the field comparisons or the requirement verdicts.

The stimulus families are the documented open corners of the cover model:
bypass delay/slot classes, the FMUL result-tap latencies, the load-M4 result
domain (``ex0``/``ex1``), per-source load cancel, the is1 cancel gate, and the
reset-window M2 residue boundary (``OPEN-RESET-WAKEUP-01``).
"""

from suites.backend.fp_region.testbenches.pipe_falu_fmul.env.monitor import dispatch_identity
from suites.backend.fp_region.testbenches.pipe_falu_fmul.transactions import M2Writeback, falu_uop


FALU_FUTYPE = 1 << 11
FMUL_FUTYPE = 1 << 12


def _accept_checked(env, uop):
    """Drive one legal uop, settle its ex0 dispatch and compare the fields."""
    acceptance = env.accept(uop)
    assert acceptance.accepted, "legal uop %r was unexpectedly suppressed" % (uop.identity(),)
    snapshot = env.settle(uop.identity(), max_cycles=32)
    env.checker.check_dispatch(uop, env.frm, snapshot.ex0)
    env.checker.check_success_constants(snapshot.response)
    env.complete(uop.identity())
    return snapshot


def _has_success(env, stage):
    key = "out_%sResp_success" % stage
    return any(s.response[key] == 1 for s in env.monitor.history)


def test_cov_bypass_delay_and_slot_classes(pipe_falu_fmul__env):
    """Cover bypass delay 0/1/2/3 and every bypassSource slot class.

    Legal stimulus: uops with all-source ``bypassDelay`` 0..3, a writeback slot
    (0-3), a load-M2 slot (4-6), the index-7 alias, and empty/single/multi
    source selection.  Expected dispatch fields come from the independent model;
    the selected operand value stays internal (``OBS-BYPASS-SELECT``).
    """
    env = pipe_falu_fmul__env
    cases = [
        (0, (1, 1, 1), (1, 1, 1)),
        (1, (1, 1, 1), (1, 1, 1)),
        (2, (1, 1, 1), (1, 1, 1)),
        (3, (1, 1, 1), (1, 1, 1)),
        (0, (1, 1, 1), (1, 1, 7)),
        (0, (1, 1, 1), (1, 1, 5)),
        (0, (0, 0, 0), (1, 1, 1)),
        (0, (1, 0, 1), (1, 1, 1)),
    ]
    for index, (delay, fpren, source) in enumerate(cases):
        uop = falu_uop(
            rob_value=0x10 + index,
            pdest=0x10 + index,
            fuType=FALU_FUTYPE,
            latency=1,
            fpRen=fpren,
            bypassDelay=(delay, delay, delay),
            bypassSource=source,
            rd_data=(0x10 + index, 0x20 + index, 0x30 + index),
        )
        _accept_checked(env, uop)
        env.step(3)
    env.check_complete()


def test_cov_fmul_result_tap_latencies(pipe_falu_fmul__env):
    """Cover the FMUL x latency 0/1/3 result-tap classes.

    Legal stimulus: FMUL-class uops with ``latency`` 0, 1 and 3 (the FMUL
    latency-2 tap is already covered by the scenario suite).  Expected: each
    dispatches once with its model-derived fields; numeric data is not judged.
    """
    env = pipe_falu_fmul__env
    for latency in (0, 1, 3):
        uop = falu_uop(
            rob_value=0x20 + latency,
            pdest=0x20 + latency,
            fuType=FMUL_FUTYPE,
            opcode=0,
            latency=latency,
            fpWen=1,
            fmaSrc3LoadM4=0,
            rd_data=(0x41, 0x42, 0x43),
        )
        _accept_checked(env, uop)
        env.step(6)
    env.check_complete()


def test_cov_load_m4_result_domain(pipe_falu_fmul__env):
    """Cover the load-M4 ex0/ex1 result domain.

    Legal stimulus: FMUL load-M4 uop (``fmaSrc3LoadM4=1``, ``fmaSrc3Wait==2``,
    ``bypassSource_2_idx=4``) with a matching M2 writeback, then allowed to flow
    without a load cancel.  Expected per P-RESP-CANCEL: ``ex0`` success is
    excluded for this uop while the load-M4 ``ex1`` completion reports success
    exactly once.  The M2 suppression/gating phase itself stays inferred
    (``OPEN-ENV-01``) and is only observed, not used as an independent oracle.
    """
    env = pipe_falu_fmul__env
    psrc2 = 0x5A
    uop = falu_uop(
        rob_value=0x30,
        pdest=0x70,
        fuType=FMUL_FUTYPE,
        opcode=(1 << 5),
        latency=2,
        fmaSrc3LoadM4=1,
        fmaSrc3Wait=2,
        fpRen=(0, 0, 1),
        bypassDelay=(0, 0, 2),
        bypassSource=(0, 0, 4),
        psrc=(0, 0, psrc2),
        rd_data=(0x51, 0x52, 0x53),
    )
    env.writeback_m2(4, M2Writeback(wen=1, pdest=psrc2))
    snapshot = _accept_checked(env, uop)
    assert snapshot.response["out_ex0Resp_success"] == 0, (
        "load-M4 wait==2 uop must not report plain ex0 success"
    )
    env.step(10)
    assert _has_success(env, "ex1"), "load-M4 uop never reported ex1 success"
    env.check_complete()


def test_cov_load_cancel_all_sources(pipe_falu_fmul__env):
    """Cover per-source load cancel on all three source slots.

    Legal stimulus: a uop with ``bypassDelay`` 2 and ``bypassSource_idx`` 4/5/6
    on sources 0/1/2 while all three ``ld2Cancel`` branches are asserted.
    Expected per P-RESP-CANCEL: each matching source reports ``is0Resp_srcCancel``
    and the uop produces no ex0 dispatch.
    """
    env = pipe_falu_fmul__env
    uop = falu_uop(
        rob_value=0x31,
        pdest=0x72,
        fpRen=(1, 1, 1),
        bypassDelay=(2, 2, 2),
        bypassSource=(4, 5, 6),
        psrc=(0x61, 0x62, 0x63),
        rd_data=(0x61, 0x62, 0x63),
    )
    for branch in range(3):
        env.driver.drive_load_cancel(branch, ld1=0, ld2=1)
    acceptance = env.accept(uop)
    assert acceptance.accepted
    env.step(1)
    snapshot = env.monitor.latest()
    for branch in range(3):
        env.driver.drive_load_cancel(branch, ld1=0, ld2=0)
    for source in range(3):
        assert snapshot.response["out_is0Resp_srcCancel_%d" % source] == 1
    env.step(4)
    assert not any(
        dispatch_identity(s.ex0) == uop.identity()
        for s in env.monitor.history if s.ex0["out_ex0_valid"]
    )


def test_cov_is1_cancel_gate(pipe_falu_fmul__env):
    """Cover the is1-stage source-cancel gate observation.

    Legal stimulus: one uop with ``bypassDelay`` 1 and load-M2 slot indices 4/5/6
    on its three sources, with the matching ``ld2Cancel`` branches asserted while
    it occupies the is0/is1Next register.  Per the RTL the is1 cancel registers
    from the is0 delay==1 load-slot match; the consequence is observed on the
    is1 response channel (``R-PIPE-CANCEL-GATE`` is inferred and not upgraded).
    """
    env = pipe_falu_fmul__env
    uop = falu_uop(
        rob_value=0x32,
        pdest=0x73,
        fpRen=(1, 1, 1),
        bypassDelay=(1, 1, 1),
        bypassSource=(4, 5, 6),
        psrc=(0x71, 0x72, 0x73),
        rd_data=(0x71, 0x72, 0x73),
    )
    for branch in range(3):
        env.driver.drive_load_cancel(branch, ld1=0, ld2=1)
    assert env.accept(uop).accepted
    cancelled = False
    for _ in range(3):
        env.step(1)
        snapshot = env.monitor.latest()
        if any(snapshot.response["out_is1Resp_srcCancel_%d" % s] == 1 for s in range(3)):
            cancelled = True
    for branch in range(3):
        env.driver.drive_load_cancel(branch, ld1=0, ld2=0)
    assert cancelled, "is1 stage never reported the load-slot source cancel"
    env.step(4)


def test_cov_reset_window_residue_and_release(pipe_falu_fmul__env):
    """Cover the reset-window M2 residue boundary and post-reset acceptance.

    Legal stimulus: a latency-1 writeback uop accepted, then ``reset`` asserted
    across edges before release, then a fresh legal uop after release.  Expected
    per P-RESET: no valid ex0/completion during reset; the released uop completes
    once.  The M2 residue bin is only observed (``OPEN-RESET-WAKEUP-01``) and is
    excluded from the pass verdict.
    """
    env = pipe_falu_fmul__env
    flying = falu_uop(rob_value=0x33, pdest=0x74, fuType=FALU_FUTYPE,
                      latency=1, rd_data=(0x81, 0x82, 0x83))
    assert env.accept(flying).accepted
    # Let the latency-1 M2 wakeup register latch before reset is asserted: the
    # RTL reset branch does not clear fpWbM2Wakeup_*, so the registered `wen`
    # remains observable inside the reset window (OPEN-RESET-WAKEUP-01).
    env.step(1)
    getattr(env, "dut").reset.value = 1
    env.step(3)
    for snapshot in env.monitor.history[-3:]:
        assert snapshot.ex0["out_ex0_valid"] == 0
        assert snapshot.writeback["out_fpWbNext_wen"] == 0
    getattr(env, "dut").reset.value = 0

    fresh = falu_uop(rob_value=0x34, pdest=0x75, fuType=FALU_FUTYPE,
                     latency=1, rd_data=(0x84, 0x85, 0x86))
    _accept_checked(env, fresh)
    env.step(8)
    assert _has_success(env, "ex0")
    assert not any(
        dispatch_identity(s.ex0) == flying.identity()
        for s in env.monitor.history if s.ex0["out_ex0_valid"]
    )
    env.check_complete(identities=(fresh.identity(),))
