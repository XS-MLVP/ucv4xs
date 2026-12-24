"""Basic transaction-API functional tests against the real native DUT (stage 12).

These tests drive real uops through the accepted base transaction API
(``env.offer`` / ``env.receive`` / ``env.finish``) on the registered
``IssuePipeFaluFmulFdiv_1`` native package and compare the execute-entry mirror
against the independent input history (OR-INPUT) and the confirmed P-ENTRY /
P-PIPE contract (OR-DOC). They carry the ``api`` marker for the basic-API
functional gate and are tagged with the verification-spec scenario they cover.

The asserted scope is structural only: entry acceptance without ready, the
fixed-stage arrival of an accepted uop, the identity mirror (including the
realtime ``frm`` rule) and the staged response phase. Numeric data/fflags
exactness (S-NUM-ORACLE) and encoding-dependent path selection (S-ENCODING)
remain open and are deliberately not claimed here.
"""

from __future__ import annotations

import pytest

from suites.backend.fp_region.testbenches.pipe_falu_fmul_fdiv_1.env import Uop

# Level A: the whole file is the basic transaction-API functional population.
pytestmark = pytest.mark.api

# Measured entry-to-ex0 stage difference on this build (see stage journal):
# an accepted entry uop is mirrored at ``out_ex0`` this many receive() cycles
# after the offer snapshot. This is the confirmed P-PIPE fixed-stage contract,
# not a per-test tolerance.
ENTRY_TO_EX0_CYCLES = 3


def _assert_normal_response(env, offer, response):
    """Independently compare one normal completion against the input history.

    Identity comes from ``offer.expected_ex0`` (OR-INPUT + P-PIPE), never from a
    live DUT read. Response phase is checked separately: success is expressed by
    ``ex0Resp`` only, ``is0``/``is1`` success are architecturally constant 0, and
    a normal (non load-M4) uop leaves ``ex1`` silent.
    """
    assert response.offer is offer
    assert offer.matches_ex0(response.snapshot)
    env.checker.check_fields(
        offer.expected_ex0,
        response.snapshot.channels["ex0"],
        label="ex0.identity",
    )

    for prefix in ("out_is0Resp", "out_is1Resp"):
        assert response.snapshot.resp(prefix).success == 0

    ex0 = response.snapshot.resp("out_ex0Resp")
    assert ex0.fail == 0, "normal accepted uop must not report an ex0 fail"
    assert ex0.success == 1, "normal accepted uop must report ex0Resp.success"
    assert ex0.src_cancel == (0, 0, 0)

    ex1 = response.snapshot.resp("out_ex1Resp")
    assert ex1.fail == 0
    assert ex1.success == 0
    assert ex1.src_cancel == (0, 0, 0)


@pytest.mark.scenario("S-ENTRY-ACCEPT")
async def test_entry_accept_mirror_identity(pipe_falu_fmul_fdiv_1__env):
    """A valid entry uop without flush is accepted (no ready) and mirrored at ex0.

    Also exercises the realtime ``frm`` rule: a stored ``frm`` of 7 selects the
    current ``in_frm`` (driven idle to 0 here), so the mirror must show 0 rather
    than copying the stored payload.
    """
    env = pipe_falu_fmul_fdiv_1__env
    await env.reset()
    uop = Uop.minimal(
        rob_idx_value=0x2A,
        robIdx_flag=1,
        uopIdx=5,
        chanelIdx=3,
        fuType=0,
        opcode=0,
        latency=0,
        fpWen=0,
        pdest=0x11,
        fflagsWen=1,
        src12Rev=1,
        frm=0x7,
        gpRen_0=1,
        fpRen_1=1,
        vpRen_2=1,
        bypassDelay_0=1,
        bypassSource_0=3,
    )

    offer = await env.offer(uop)
    assert offer.emitted is True
    assert offer.accepted is True

    # Entry acceptance is reported synchronously; no srcCancel/fail on a clean
    # legal entry uop.
    entry = offer.snapshot
    entry_resp = entry.resp("out_is0Resp")
    assert entry_resp.fail == 0
    assert entry_resp.src_cancel == (0, 0, 0)
    assert entry.ex0_valid() == 0

    response = await env.receive(offer, timeout_cycles=8)
    assert response.elapsed_cycles == ENTRY_TO_EX0_CYCLES
    _assert_normal_response(env, offer, response)

    # Realtime frm: stored 7 is replaced by the current in_frm (0), and the
    # independent expectation already models that rule.
    assert response.snapshot.get("ex0", "out_ex0_bits_ctrl_frm") == 0
    assert offer.expected_ex0["out_ex0_bits_ctrl_frm"] == 0

    # A following valid=0 cycle establishes no new transaction.
    empty = await env.cycle()
    assert empty.ex0_valid() == 0
    assert await env.finish() is True


@pytest.mark.scenario("S-PIPE-ORDER")
async def test_pipe_order_in_flight_pairs(pipe_falu_fmul_fdiv_1__env):
    """Accepted uops keep entry order and each reaches ex0 exactly once.

    Two uops are kept in flight per pair so ordering is exercised with a real
    overlap, then the pair is drained and the next pair is issued. After the
    final drain the ex0 mirror must be empty (no duplicate/replayed uop).
    """
    env = pipe_falu_fmul_fdiv_1__env
    await env.reset()

    pairs = ((0x10, 0), (0x11, 1)), ((0x12, 0), (0x13, 1))
    for (first_idx, first_uop), (second_idx, second_uop) in pairs:
        first = await env.offer(
            Uop.minimal(rob_idx_value=first_idx, uopIdx=first_uop)
        )
        second = await env.offer(
            Uop.minimal(rob_idx_value=second_idx, uopIdx=second_uop)
        )
        assert first.accepted is True
        assert second.accepted is True

        # Receive in entry order: the first uop must settle before the second,
        # which also proves it was not reordered behind the second.
        first_resp = await env.receive(first, timeout_cycles=8)
        second_resp = await env.receive(second, timeout_cycles=8)
        _assert_normal_response(env, first, first_resp)
        _assert_normal_response(env, second, second_resp)

        assert first_resp.elapsed_cycles <= ENTRY_TO_EX0_CYCLES + 1
        assert second_resp.elapsed_cycles <= ENTRY_TO_EX0_CYCLES + 1

    # No duplicate or lingering transaction after the pipeline drains.
    for _ in range(3):
        snap = await env.cycle()
        assert snap.ex0_valid() == 0
    assert await env.finish() is True


@pytest.mark.scenario("S-PIPE-RESP-PHASE")
async def test_pipe_resp_phase_normal(pipe_falu_fmul_fdiv_1__env):
    """Sample the staged response channels across the entry/second stages.

    ``is0``/``is1`` success must stay 0 at every sampled phase; a normal uop
    reports exactly one ``ex0Resp.success`` with no fail/srcCancel; ``ex1`` stays
    silent because this uop does not use the load-M4 src2 path.
    """
    env = pipe_falu_fmul_fdiv_1__env
    await env.reset()
    offer = await env.offer(Uop.minimal(rob_idx_value=0x31, uopIdx=2))
    assert offer.accepted is True

    samples = [offer.snapshot]
    # One more cycle places the uop in the second stage; sampling there covers a
    # phase other than the response itself while staying before ex0 arrival.
    samples.append(await env.cycle())
    response = await env.receive(offer, timeout_cycles=8)
    samples.append(response.snapshot)

    for snap in samples:
        assert snap.resp("out_is0Resp").success == 0
        assert snap.resp("out_is1Resp").success == 0

    ex0 = response.snapshot.resp("out_ex0Resp")
    assert ex0.fail == 0
    assert ex0.success == 1
    assert ex0.src_cancel == (0, 0, 0)
    ex1 = response.snapshot.resp("out_ex1Resp")
    assert (ex1.fail, ex1.success, ex1.src_cancel) == (0, 0, (0, 0, 0))

    _assert_normal_response(env, offer, response)
    assert await env.finish() is True
