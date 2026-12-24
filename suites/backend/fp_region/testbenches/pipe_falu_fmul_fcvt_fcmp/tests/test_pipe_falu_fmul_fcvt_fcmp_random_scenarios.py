"""Constrained-random structural scenarios for the native DUT.

Only the scenarios where random stimulus genuinely expands the legal input /
history space are randomised here.  The remaining declared scenarios are either
fully enumerable, lack an independent arbitrary-value oracle, or touch a
construction boundary the provided spec explicitly does not support; they are
recorded as ``not-applicable`` with a concrete reason in the stage evidence.

Each test draws from a seeded RNG derived from the requested ``RunToffee``
seed (``run_seed`` fixture), drives only legal uops through the public
``env.offer`` / ``env.set_levels`` API, and compares against an *independent*
oracle derived from the offered history and the confirmed P-WRITEBACK /
P-ACCEPT / P-RECOVERY rules -- never from a DUT output.

Boundary note (why S-WB-EXACTLY-ONCE is not randomised here): the provided spec
P-WRITEBACK states that the four result levels are OR-merged and that this
construction "relies on only one valid result level" (IssuePipeFaluFmulFcvtFcmp.md
P-WRITEBACK, 边界与恢复).  A random interleaving that makes different-latency
results complete on the same cycle therefore crosses an unsupported
construction boundary rather than testing the confirmed writeback obligation;
that probe is retained as a raw run instead of being turned into a passing or
failing random strategy.  Numeric ALU/FCVT/FCMP data and fflags likewise need
an independent IEEE-754/ISA model and are covered by fixed vectors, not random.
"""

import random

import pytest

pytestmark = [pytest.mark.random]

M64 = (1 << 64) - 1

#: FADD.D class used only as a legal latency=1 carrier + write-obligation oracle
#: (fpWen=1, gpWen=0).  Not a numeric expected value; data/fflags are not judged.
FADD_D = dict(fu_type=0x0800, opcode=0x006, latency=1, fp_wen=1, gp_wen=0)


def _rng(seed: int, salt: int) -> random.Random:
    """Derive a reproducible per-test RNG from the requested native seed."""
    return random.Random((int(seed) * 1_000_003) ^ int(salt))


def _set_operands(env, a: int, b: int, c: int = 0) -> None:
    """Hold one register-file read pattern constant for the whole test.

    The exported ``out_ex0_bits_data_src_*`` is the is1 RF read data (top-level
    direct wire), so the reader must not change it between overlapping uops or
    a monitor mismatch would be a harness artefact, not a DUT behaviour.
    """
    env.set_levels(
        "is1FpRdDataNext",
        {
            "in_is1FpRdDataNext_0_data": a & M64,
            "in_is1FpRdDataNext_1_data": b & M64,
            "in_is1FpRdDataNext_2_data": c & M64,
        },
    )


def _request(spec: dict, rob: int, pdest: int) -> dict:
    return dict(
        rob_flag=0,
        rob_value=rob,
        rob_is_former=0,
        fu_type=spec["fu_type"],
        opcode=spec["opcode"],
        latency=spec["latency"],
        frm=0,
        pdest=pdest,
        fp_wen=spec["fp_wen"],
        gp_wen=spec["gp_wen"],
        fp_ren=(1, 1, 1),
        bypass_delay=(2, 2, 2),
        bypass_source=(0, 0, 0),
        fma_src3_wait=0,
        fma_src3_load_m4=0,
    )


def _assert_native_seed_wiring(env, run_seed: int) -> None:
    """Prove the fixture forwarded the declared seed to the native constructor."""
    expected = (f"+verilator+seed+{run_seed}",)
    actual = getattr(getattr(env, "dut"), "native_constructor_args", None)
    assert actual == expected, (actual, expected)


def _writebacks_for(env, key):
    return [event for event in env.writeback_events() if event.rob_key == key]


@pytest.mark.scenario("S-NOBP-STREAM")
async def test_random_no_backpressure_stream(pipe_falu_fmul_fcvt_fcmp__env, pipe_falu_fmul_fcvt_fcmp__run_seed):
    """Random no-backpressure stream: each accepted identity writes back once.

    Randomises the stream length (3..8), distinct robIdx values sampled without
    replacement, destinations, the constant operand pattern and the idle gaps
    between valid edges.  Independent expected: per the input history every
    accepted identity completes exactly one fp writeback to its destination and
    no extra writeback appears on the drained idle cycles.
    """
    env = pipe_falu_fmul_fcvt_fcmp__env
    run_seed = pipe_falu_fmul_fcvt_fcmp__run_seed
    _assert_native_seed_wiring(env, run_seed)
    rng = _rng(run_seed, 0x51)
    env.set_levels("frm", {"in_frm": 0})
    _set_operands(env, rng.getrandbits(64), rng.getrandbits(64), rng.getrandbits(64))

    count = rng.randint(3, 8)
    robs = rng.sample(range(256), count)
    expected = {}
    for rob in robs:
        pdest = rng.randrange(256)
        offer = await env.offer(**_request(FADD_D, rob, pdest))
        assert offer.accepted is True
        expected[offer.rob_key] = pdest
        gap = rng.randint(0, 2)
        if gap:
            await env.idle(gap)

    await env.finish(observe_cycles=count + 4)

    writebacks = env.writeback_events()
    for key, pdest in expected.items():
        matched = [event for event in writebacks if event.rob_key == key]
        assert len(matched) == 1, (key, [event.rob_key for event in writebacks])
        assert (matched[0].fp_wen, matched[0].gp_wen) == (1, 0), key
        assert matched[0].fp_pdest == pdest, (key, matched[0].fp_pdest, pdest)
    assert len(writebacks) == count, [event.rob_key for event in writebacks]

    report = env.checker.report
    assert (report.offers, report.ex0_checked, report.writeback_checked) == (
        count,
        count,
        count,
    )


@pytest.mark.scenario("S-RESET-INFLIGHT")
async def test_random_reset_clears_inflight_and_recovers(pipe_falu_fmul_fcvt_fcmp__env, pipe_falu_fmul_fcvt_fcmp__run_seed):
    """Random in-flight depth, asynchronous reset, then a fresh completion.

    Randomises how many uops (1..4) are left in flight and their identities,
    then asserts reset before the next edge.  Independent expected: none of the
    pre-reset identities may write back, and a fresh post-reset uop writes back
    exactly once.  The completion ledger is intentionally not finalised here
    because the pre-reset uops are legally discarded by reset.
    """
    env = pipe_falu_fmul_fcvt_fcmp__env
    run_seed = pipe_falu_fmul_fcvt_fcmp__run_seed
    _assert_native_seed_wiring(env, run_seed)
    rng = _rng(run_seed, 0x3D)
    env.set_levels("frm", {"in_frm": 0})
    _set_operands(env, rng.getrandbits(64), rng.getrandbits(64), rng.getrandbits(64))

    depth = rng.randint(1, 4)
    robs = rng.sample(range(256), depth + 1)
    pre = []
    for rob in robs[:depth]:
        offer = await env.offer(**_request(FADD_D, rob, rng.randrange(256)))
        assert offer.accepted is True
        pre.append(offer)

    # Assert reset immediately, before the next rising edge can complete any
    # latency=1 pre-reset uop; the env verifies the held outputs are clear.
    await env.reset(cycles=2)

    post_rob = robs[depth]
    post = await env.offer(**_request(FADD_D, post_rob, rng.randrange(256)))
    assert post.accepted is True
    await env.idle(10)

    for offer in pre:
        assert _writebacks_for(env, offer.rob_key) == [], offer.rob_key
    assert len(_writebacks_for(env, post.rob_key)) == 1, post.rob_key
