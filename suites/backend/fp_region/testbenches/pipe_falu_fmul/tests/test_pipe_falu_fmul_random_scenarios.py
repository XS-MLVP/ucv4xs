"""Constrained-random real-DUT scenarios for IssuePipeFaluFmul.

Randomization is applied only where the verification specification leaves a
large input/history/combination space that targeted cases cannot enumerate:

* the ex0 dispatch field space (``ctrl`` / ``bypassCtrl`` / raw ``rd_data``):
  random field combinations over the legal ``in_is0Next_*`` domain, compared
  field-by-field against the independent :mod:`model` contract; and
* multi-uop acceptance history (back-to-back vs. bubbles): a random number of
  distinct uops with random inter-accept bubbles, checked for order and the
  exact per-identity dispatch fields.

Every expected value still comes from the independent model derived from
``docs/spec/design/IssuePipeFaluFmul.md`` (never from reading the DUT), numeric
FALU/FMUL data is not judged (``OPEN-EXEC-01``), and each accepted identity is
settled once.  The RNG seed is the run's requested native seed via the
``ut_seed`` fixture, so the stimulus is reproducible and reconcilable with the
signed full run.  Small or deterministic/enumerated behaviors (wait encodings,
per-slot responses, flush/reset boundaries) are deliberately not randomized;
their scenarios record ``not-applicable`` in the stage evidence.
"""

import random

import pytest

from suites.backend.fp_region.testbenches.pipe_falu_fmul.env.monitor import dispatch_identity
from suites.backend.fp_region.testbenches.pipe_falu_fmul.transactions import falu_uop


FALU_FUTYPE = 1 << 11
FMUL_FUTYPE = 1 << 12
DISPATCH_ITERATIONS = 10


def _random_dispatch_uop(rng, rob_value):
    """Build one legal uop spanning the dispatch field combination space.

    ``fmaSrc3Wait``/``fmaSrc3LoadM4`` are held at 0 so the uop advances without
    an external M2 match; every other contract-owned field is drawn from its
    legal domain so the field pass-through and FP-read formula are exercised
    across many combinations.
    """
    return falu_uop(
        rob_value=rob_value,
        uopIdx=rng.randrange(8),
        robIdx_flag=rng.randrange(2),
        robIdx_isFormer=0,
        fuType=FMUL_FUTYPE if rng.random() < 0.5 else FALU_FUTYPE,
        opcode=rng.randrange(1 << 12),
        latency=rng.randrange(8),
        frm=rng.randrange(8),
        chanelIdx=rng.randrange(8),
        fpWen=rng.randrange(2),
        fflagsWen=rng.randrange(2),
        src12Rev=rng.randrange(2),
        pdest=rng.randrange(1 << 8),
        fmaSrc3Wait=0,
        fmaSrc3LoadM4=0,
        gpRen=(rng.randrange(2), rng.randrange(2), rng.randrange(2)),
        fpRen=(rng.randrange(2), rng.randrange(2), rng.randrange(2)),
        vpRen=(rng.randrange(2), rng.randrange(2), rng.randrange(2)),
        psrc=(rng.randrange(1 << 8), rng.randrange(1 << 8), rng.randrange(1 << 8)),
        bypassDelay=(rng.randrange(4), rng.randrange(4), rng.randrange(4)),
        bypassSource=(rng.randrange(8), rng.randrange(8), rng.randrange(8)),
        rd_data=(rng.getrandbits(64), rng.getrandbits(64), rng.getrandbits(64)),
    )


def _find_fpread(env, uop):
    """The is1Next FP-read phase carrying ``uop``'s identity (source 0)."""
    for snapshot in env.monitor.history:
        channel = snapshot.fpread
        if (
            channel["out_is0FpRdAddr_0_robIdx_flag"] == uop.robIdx_flag
            and channel["out_is0FpRdAddr_0_robIdx_value"] == uop.robIdx_value
            and channel["out_is0FpRdAddr_0_robIdx_isFormer"] == uop.robIdx_isFormer
            and channel["out_is0FpRdAddr_0_chanelIdx"] == uop.chanelIdx
        ):
            return channel
    return None


def _checked_accept(env, uop):
    acceptance = env.accept(uop)
    assert acceptance.accepted, "legal uop %r was suppressed" % (uop.identity(),)
    snapshot = env.settle(uop.identity(), max_cycles=40)
    env.checker.check_dispatch(uop, env.frm, snapshot.ex0)
    env.checker.check_success_constants(snapshot.response)
    fpread = _find_fpread(env, uop)
    assert fpread is not None, "no FP-read phase for %r" % (uop.identity(),)
    for source in range(3):
        env.checker.check_fp_read(uop, fpread, source)
    env.complete(uop.identity())
    return snapshot


@pytest.mark.random
@pytest.mark.scenario("S-ACCEPT-BASIC")
@pytest.mark.scenario("S-FPREAD-HIT")
@pytest.mark.scenario("S-FPREAD-NOHIT")
@pytest.mark.scenario("S-DISPATCH-FIELDS")
@pytest.mark.scenario("S-DISPATCH-DYN-FRM")
@pytest.mark.scenario("S-BYPASS-DELAY-CTRL")
@pytest.mark.scenario("S-BYPASS-RAW-RDDATA")
def test_random_dispatch_field_combinations(pipe_falu_fmul__env, pipe_falu_fmul__ut_seed):
    """Random legal field combinations still match the independent model.

    Each iteration draws a fresh uop from the legal domain (fuType, opcode,
    latency, frm incl. the all-ones dynamic form, fpWen/fflagsWen/src12Rev,
    per-source ren/delay/source/psrc, and full 64-bit raw read data), drives it
    through the real DUT, and compares every contract-owned ``out_ex0_bits_*``
    field plus the ``fpRen & bypassDelay[1]`` read enable against :mod:`model`.
    """
    env = pipe_falu_fmul__env
    ut_seed = pipe_falu_fmul__ut_seed
    rng = random.Random(ut_seed)
    for index in range(DISPATCH_ITERATIONS):
        env.set_frm(rng.randrange(8))
        uop = _random_dispatch_uop(rng, rob_value=0x40 + index)
        _checked_accept(env, uop)
        env.step(rng.randrange(4))
    env.check_complete()


@pytest.mark.random
@pytest.mark.scenario("S-ACCEPT-BACKTOBACK")
@pytest.mark.scenario("S-PIPE-BUBBLE")
def test_random_sequence_order_and_bubbles(pipe_falu_fmul__env, pipe_falu_fmul__ut_seed):
    """Random multi-uop history keeps order and exact per-identity fields.

    Draws a random number of distinct uops, inserts a random bubble before some
    accepts, drains the pipeline, then requires each identity to dispatch
    exactly once in acceptance order with model-matching fields.  Random
    length/bubble placement adds history/combination coverage beyond the fixed
    two-uop directed case.
    """
    env = pipe_falu_fmul__env
    ut_seed = pipe_falu_fmul__ut_seed
    rng = random.Random(ut_seed ^ 0x5EED)
    env.set_frm(rng.randrange(8))
    count = rng.randint(2, 5)
    uops = []
    for offset in range(count):
        uop = _random_dispatch_uop(rng, rob_value=0x80 + offset)
        uops.append(uop)
        assert env.accept(uop).accepted
        if rng.random() < 0.5:
            env.step(rng.randint(1, 2))

    env.step(48)

    observed = []
    for snapshot in env.monitor.history:
        if snapshot.ex0["out_ex0_valid"]:
            observed.append((snapshot.cycle, dispatch_identity(snapshot.ex0), snapshot))

    wanted = {uop.identity() for uop in uops}
    order = [identity for _, identity, _ in observed if identity in wanted]
    assert order == [uop.identity() for uop in uops], (
        "dispatch order %r did not match acceptance order" % (order,)
    )
    for uop in uops:
        hits = [entry for entry in observed if entry[1] == uop.identity()]
        assert len(hits) == 1, "identity %r dispatched %d times" % (uop.identity(), len(hits))
        env.checker.check_dispatch(uop, env.frm, hits[0][2].ex0)
    env.step(6)
    for uop in uops:
        env.complete(uop.identity())
    env.check_complete()
