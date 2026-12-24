"""Real-DUT basic transaction API functional tests.

Each case drives the native ``IssuePipeFaluFmul`` only through the transaction
environment (never raw pins), checks the actual acceptance event, reads the
*first* contract response for that identity (the ``out_ex0`` dispatch), and
compares it against the independent model in :mod:`model`.  Completion is
bounded: ``env.settle(max_cycles=...)`` is the watchdog and the checker ledger
must end with no outstanding identity.

The scenarios are the active contracts from
``docs/spec/verification/IssuePipeFaluFmul.md``.  Numeric FALU/FMUL data is not
compared here (``OPEN-EXEC-01``); this stage only exercises acceptance,
field/dynamic-``frm`` pass-through, the FP-read formula and ordering.
"""

import pytest

from suites.backend.fp_region.testbenches.pipe_falu_fmul.env.monitor import dispatch_identity
from suites.backend.fp_region.testbenches.pipe_falu_fmul.transactions import falu_uop


def _dispatches(env):
    """Every observed ``out_ex0`` dispatch as ``(cycle, identity, snapshot)``."""
    recorded = []
    for snapshot in env.monitor.history:
        ex0 = snapshot.ex0
        if ex0["out_ex0_valid"]:
            recorded.append((snapshot.cycle, dispatch_identity(ex0), snapshot))
    return recorded


def _dispatches_of(env, identity):
    return [entry for entry in _dispatches(env) if entry[1] == tuple(identity)]


def _settle_and_check(env, uop):
    """Enforce one acceptance, one dispatch and the independent field compare."""
    acceptance = env.accept(uop)
    assert acceptance.accepted, "uop %r was suppressed by flush" % (uop.identity(),)
    assert not acceptance.cancelled_by_flush

    snapshot = env.settle(uop.identity(), max_cycles=24)
    assert snapshot.ex0["out_ex0_valid"] == 1
    assert _dispatches_of(env, uop.identity())

    env.checker.check_dispatch(uop, env.frm, snapshot.ex0)
    env.checker.check_success_constants(snapshot.response)
    env.complete(uop.identity())
    return snapshot


@pytest.mark.api
@pytest.mark.scenario("S-ACCEPT-BASIC")
def test_api_accept_basic_dispatch(pipe_falu_fmul__env):
    """An accepted uop produces one ex0 dispatch whose fields match the model."""
    env = pipe_falu_fmul__env
    uop = falu_uop(
        rob_value=0x21,
        uopIdx=0,
        pdest=0x5,
        fflagsWen=1,
        rd_data=(0x1111222233334444, 0x5555666677778888, 0x9999AAAABBBBCCCC),
    )

    acceptance = env.accept(uop)
    assert acceptance.accepted
    assert not acceptance.cancelled_by_flush

    snapshot = env.settle(uop.identity(), max_cycles=24)
    assert snapshot.ex0["out_ex0_valid"] == 1
    assert len(_dispatches_of(env, uop.identity())) == 1

    env.checker.check_dispatch(uop, env.frm, snapshot.ex0)
    env.checker.check_success_constants(snapshot.response)
    env.complete(uop.identity())
    env.check_complete()
    assert env.checker.checks > 0


@pytest.mark.api
@pytest.mark.scenario("S-DISPATCH-FIELDS")
def test_api_dispatch_field_passthrough(pipe_falu_fmul__env):
    """Ctrl, bypassCtrl and raw read data are copied to the ex0 dispatch."""
    env = pipe_falu_fmul__env
    uop = falu_uop(
        rob_value=0x43,
        uopIdx=5,
        chanelIdx=3,
        pdest=0x9,
        opcode=0x1AB,
        latency=2,
        fpWen=1,
        fflagsWen=1,
        src12Rev=1,
        frm=0b001,
        gpRen=(1, 0, 0),
        vpRen=(0, 1, 0),
        bypassDelay=(0, 1, 2),
        bypassSource=(7, 0, 4),
        rd_data=(0x0123456789ABCDEF, 0xFEDCBA9876543210, 0x0F1E2D3C4B5A6978),
    )

    _settle_and_check(env, uop)
    env.check_complete()


@pytest.mark.api
@pytest.mark.scenario("S-DISPATCH-DYN-FRM")
def test_api_dynamic_frm_substitution(pipe_falu_fmul__env):
    """``frm=3'b111`` takes the live ``in_frm`` while a normal frm passes through."""
    env = pipe_falu_fmul__env
    env.set_frm(0b101)
    dynamic = falu_uop(rob_value=0x51, uopIdx=0, pdest=0x6, frm=0b111)
    snapshot = _settle_and_check(env, dynamic)
    assert snapshot.ex0["out_ex0_bits_ctrl_frm"] == 0b101

    plain = falu_uop(rob_value=0x52, uopIdx=0, pdest=0x7, frm=0b010)
    snapshot = _settle_and_check(env, plain)
    assert snapshot.ex0["out_ex0_bits_ctrl_frm"] == 0b010

    env.check_complete()


@pytest.mark.api
@pytest.mark.scenario("S-FPREAD-HIT")
def test_api_fp_read_hit(pipe_falu_fmul__env):
    """``fpRen & bypassDelay[1]`` (and src2 ``wait==0``) requests each source."""
    env = pipe_falu_fmul__env
    uop = falu_uop(
        rob_value=0x61,
        uopIdx=2,
        pdest=0x3,
        fpRen=(1, 1, 1),
        bypassDelay=(2, 2, 2),
        fmaSrc3Wait=0,
        psrc=(0x11, 0x22, 0x33),
    )

    _settle_and_check(env, uop)

    fpread = None
    for snapshot in env.monitor.history:
        channel = snapshot.fpread
        if (
            channel["out_is0FpRdAddr_0_robIdx_flag"] == uop.robIdx_flag
            and channel["out_is0FpRdAddr_0_robIdx_value"] == uop.robIdx_value
            and channel["out_is0FpRdAddr_0_robIdx_isFormer"] == uop.robIdx_isFormer
            and channel["out_is0FpRdAddr_0_chanelIdx"] == uop.chanelIdx
        ):
            fpread = channel
            break
    assert fpread is not None, "no FP-read request observed for %r" % (uop.identity(),)

    for source in range(3):
        env.checker.check_fp_read(uop, fpread, source)

    env.check_complete()


@pytest.mark.api
@pytest.mark.scenario("S-FPREAD-NOHIT")
def test_api_fp_read_no_hit(pipe_falu_fmul__env):
    """``bypassDelay[1]==0`` suppresses the FP-read request even with ``fpRen=1``."""
    env = pipe_falu_fmul__env
    uop = falu_uop(
        rob_value=0x71,
        uopIdx=1,
        pdest=0x4,
        fpRen=(1, 1, 1),
        bypassDelay=(1, 0, 1),
        psrc=(0x44, 0x55, 0x66),
    )

    _settle_and_check(env, uop)

    fpread = None
    for snapshot in env.monitor.history:
        channel = snapshot.fpread
        if (
            channel["out_is0FpRdAddr_0_robIdx_flag"] == uop.robIdx_flag
            and channel["out_is0FpRdAddr_0_robIdx_value"] == uop.robIdx_value
            and channel["out_is0FpRdAddr_0_robIdx_isFormer"] == uop.robIdx_isFormer
            and channel["out_is0FpRdAddr_0_chanelIdx"] == uop.chanelIdx
        ):
            fpread = channel
            break
    assert fpread is not None, "no is1Next FP-read phase observed for %r" % (uop.identity(),)

    for source in range(3):
        env.checker.check_fp_read(uop, fpread, source)

    env.check_complete()


@pytest.mark.api
@pytest.mark.scenario("S-ACCEPT-BACKTOBACK")
def test_api_back_to_back_order(pipe_falu_fmul__env):
    """Two back-to-back uops are each accepted and dispatched once, in order."""
    env = pipe_falu_fmul__env
    first = falu_uop(rob_value=0x81, uopIdx=0, pdest=0x1,
                     rd_data=(0xA1, 0xA2, 0xA3))
    second = falu_uop(rob_value=0x82, uopIdx=0, pdest=0x2,
                      rd_data=(0xB1, 0xB2, 0xB3))

    env.accept(first)
    env.accept(second)
    env.run(24)

    first_hits = _dispatches_of(env, first.identity())
    second_hits = _dispatches_of(env, second.identity())
    assert len(first_hits) == 1
    assert len(second_hits) == 1
    assert first_hits[0][0] < second_hits[0][0], "dispatch order must be A then B"

    env.checker.check_dispatch(first, env.frm, first_hits[0][2].ex0)
    env.checker.check_dispatch(second, env.frm, second_hits[0][2].ex0)
    env.checker.check_success_constants(first_hits[0][2].response)
    env.checker.check_success_constants(second_hits[0][2].response)
    env.complete(first.identity())
    env.complete(second.identity())
    env.check_complete()
