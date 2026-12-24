"""Constrained-random real-DUT scenarios for ``IssuePipeFaluFmulFdiv_1``.

These add input / history / combination space that the directed scenario tests do
not enumerate, while keeping an independent expectation from the input history
(``OR-INPUT``) and the confirmed ``P-*`` contract (``OR-DOC``). No expected value
is read back from the DUT, and no open numeric oracle is invented.

Randomness is reproducible: every case takes the ``random_seed`` fixture (the
same seed the Toffee runner requests for the whole run) and prints the resolved
value so the stimulus stream can be replayed and reconciled with the run receipt.

Chosen random scenarios (see ``docs/reviews/...-stage-evidence.md`` for the full
per-scenario decision):

* ``test_entry_identity_mirror_random`` - S-ENTRY-ACCEPT / S-PIPE-ORDER: many
  legal payloads over the full 8-bit robIdx / pdest / psrc space reach ex0 in
  entry order with a bit-exact identity mirror (including the realtime ``frm``
  rule).  This expands the input space and the in-flight history.
* ``test_bypass_read_random`` - S-BYPASS-SELECT / S-BYPASS-FPREN0 / S-READ-REQ:
  per-source ``fpRen`` / ``bypassDelay`` / ``bypassSource`` / ``psrc`` and the
  read-return data are randomized, so many cross-source read/bypass combinations
  are exercised against the independent read-request rule.
* ``test_reset_quiesce_random`` - S-RESET-QUIESCE: the async reset is asserted at
  a random in-flight stage, with random uop fields; every staged valid/response
  register must be silent during reset and a fresh uop is accepted after release.
"""

from __future__ import annotations

import random

import pytest

from suites.backend.fp_region.testbenches.pipe_falu_fmul_fdiv_1.env import Uop
from suites.backend.fp_region.testbenches.pipe_falu_fmul_fdiv_1.env.uop import expected_ex0_identity

# Producer path-selection encoding (R-ENCODING open; identity mirror copies the
# verbatim field, so only the two structural execution families are used here to
# avoid undocumented execution side paths).
FALU = 1 << 11
FMUL = 1 << 12

ENTRY_TO_EX0_CYCLES = 3


def _ex0_rob(snap):
    """Return the ex0 mirror robIdx value when valid, else ``None``."""
    if snap.ex0_valid() != 1:
        return None
    return int(snap.ex0_ctrl()["out_ex0_bits_ctrl_robIdx_value"])


def _assert_resp_silent(resp):
    assert resp.fail == 0, "response must not report fail"
    assert resp.success == 0, "response must not report success"
    assert resp.src_cancel == (0, 0, 0), "response must not report a source cancel"


def _random_identity_uop(rng, rob):
    """Build a valid, non-cancelled uop that always reaches the ex0 mirror.

    ``fmaSrc3Wait`` / ``fmaSrc3LoadM4`` / flush / cancel are held at their no-op
    values so the only claim is the identity mirror, not an execution path.  All
    mirror fields (robIdx, uopIdx, fuType, opcode, latency, fpWen, pdest,
    fflagsWen, src12Rev, frm, renames, bypass controls) vary over their legal
    domain.  ``frm`` sometimes stores 7 to exercise the realtime rule.
    """
    return Uop.minimal(
        rob_idx_value=rob,
        robIdx_flag=rng.randrange(2),
        robIdx_isFormer=rng.randrange(2),
        uopIdx=rng.randrange(8),
        chanelIdx=rng.randrange(8),
        fuType=rng.choice((FALU, FMUL)),
        opcode=0,
        latency=rng.randrange(3),
        fpWen=rng.randrange(2),
        fflagsWen=rng.randrange(2),
        src12Rev=rng.randrange(2),
        pdest=rng.randrange(256),
        frm=7 if rng.randrange(2) else rng.randrange(7),
        gpRen_0=rng.randrange(2),
        gpRen_1=rng.randrange(2),
        gpRen_2=rng.randrange(2),
        fpRen_0=rng.randrange(2),
        fpRen_1=rng.randrange(2),
        fpRen_2=rng.randrange(2),
        vpRen_0=rng.randrange(2),
        vpRen_1=rng.randrange(2),
        vpRen_2=rng.randrange(2),
        psrc_0=rng.randrange(256),
        psrc_1=rng.randrange(256),
        psrc_2=rng.randrange(256),
        bypassDelay_0=rng.randrange(4),
        bypassDelay_1=rng.randrange(4),
        bypassDelay_2=rng.randrange(4),
        bypassSource_0=rng.randrange(7),
        bypassSource_1=rng.randrange(7),
        bypassSource_2=rng.randrange(7),
        fmaSrc3Wait=0,
        fmaSrc3LoadM4=0,
    )


@pytest.mark.random
@pytest.mark.scenario("S-ENTRY-ACCEPT")
@pytest.mark.scenario("S-PIPE-ORDER")
async def test_entry_identity_mirror_random(pipe_falu_fmul_fdiv_1__env, pipe_falu_fmul_fdiv_1__random_seed):
    """Random legal payloads reach ex0 in entry order with a bit-exact mirror.

    A burst of back-to-back valid uops fills the three-stage pipeline.  The
    independent expectation uses the input history (OR-INPUT) and the confirmed
    P-PIPE fixed 3-edge table / P-ENTRY latch contract: the ex0 robIdx sequence
    must equal the entry order, the first uop appears exactly 3 edges later, and
    every mirrored field matches ``expected_ex0_identity`` (including the
    realtime ``frm`` replacement when the stored value is 7).
    """
    env = pipe_falu_fmul_fdiv_1__env
    random_seed = pipe_falu_fmul_fdiv_1__random_seed
    rng = random.Random(random_seed)
    print("[random] seed=%d scenario=entry-identity" % random_seed)
    await env.reset()

    n = 16
    robs = rng.sample(range(256), n)
    frm_realtime = rng.randrange(7)  # current in_frm, never the all-ones marker
    uops = [_random_identity_uop(rng, rob) for rob in robs]

    snaps = []
    for uop in uops:
        snaps.append(await env.cycle({**uop.to_pins(), "in_frm": frm_realtime}))
    for _ in range(6):
        snaps.append(await env.cycle({"in_frm": frm_realtime}))

    events = [
        (i, _ex0_rob(snap), snap)
        for i, snap in enumerate(snaps)
        if snap.ex0_valid() == 1
    ]
    observed = [rob for _, rob, _ in events]
    assert observed == robs, (
        "ex0 must present every accepted uop once, in entry order; "
        "expected %s, observed %s" % (robs, observed)
    )
    assert [i for i, _, _ in events] == list(
        range(ENTRY_TO_EX0_CYCLES, ENTRY_TO_EX0_CYCLES + n)
    ), "each uop must arrive exactly 3 edges after its entry cycle"

    for (i, rob, snap), uop in zip(events, uops):
        expected = expected_ex0_identity(uop, in_frm=frm_realtime)
        env.checker.check_fields(
            expected, snap.channels["ex0"], label="ex0.identity.rob%d" % rob
        )
        assert snap.resp("out_is0Resp").success == 0
        assert snap.resp("out_is1Resp").success == 0
        ex0 = snap.resp("out_ex0Resp")
        assert ex0.success == 1, "accepted non-cancelled uop must succeed at ex0"
        assert ex0.fail == 0
        assert ex0.src_cancel == (0, 0, 0)

    assert await env.finish() is True


@pytest.mark.random
@pytest.mark.scenario("S-BYPASS-SELECT")
@pytest.mark.scenario("S-BYPASS-FPREN0")
@pytest.mark.scenario("S-READ-REQ")
async def test_bypass_read_random(pipe_falu_fmul_fdiv_1__env, pipe_falu_fmul_fdiv_1__random_seed):
    """Random per-source bypass/read combinations obey the read-request contract.

    For each uop a rotating source gets a deterministic ``bypassDelay`` 0..3 and
    ``bypassSource`` index 0..6 so the delay/route grid is fully exercised, while
    the other sources and all ``psrc`` / read-return data are random.  The
    independent expectation (OR-DOC P-READ / P-BYPASS) is ``ren = fpRen &
    bypassDelay[1]`` with addr=psrc, robIdx/chanelIdx equal to the uop identity,
    at most one request per port, and the raw registered read-return visible on
    the ex0 ``data_src_*`` mirror.  ``fpRen=0`` sources must not request.
    """
    env = pipe_falu_fmul_fdiv_1__env
    random_seed = pipe_falu_fmul_fdiv_1__random_seed
    rng = random.Random(random_seed)
    print("[random] seed=%d scenario=bypass-read" % random_seed)
    await env.reset()

    n = 21
    robs = rng.sample(range(256), n)
    for k, rob in enumerate(robs):
        focus = k % 3
        focus_delay = (k // 3) % 4
        focus_index = k % 7
        chanel = rng.randrange(8)
        srcs = []
        for src in range(3):
            if src == focus:
                fp_ren = 1
                delay = focus_delay
                index = focus_index
            else:
                fp_ren = rng.randrange(2)
                delay = rng.randrange(4)
                index = rng.randrange(7)
            if k < 3 and src == (k + 1) % 3:
                fp_ren = 0  # guarantee fpRen=0 sources exist (S-BYPASS-FPREN0)
            srcs.append((fp_ren, delay, index, rng.randrange(256)))

        uop = Uop.minimal(
            rob_idx_value=rob,
            robIdx_flag=rng.randrange(2),
            robIdx_isFormer=rng.randrange(2),
            chanelIdx=chanel,
            **{
                "fpRen_%d" % src: srcs[src][0] for src in range(3)
            },
            **{
                "bypassDelay_%d" % src: srcs[src][1] for src in range(3)
            },
            **{
                "bypassSource_%d" % src: srcs[src][2] for src in range(3)
            },
            **{"psrc_%d" % src: srcs[src][3] for src in range(3)},
        )
        data = [rng.getrandbits(64) for _ in range(3)]
        extra = {
            "in_is1FpRdDataNext_0_data": data[0],
            "in_is1FpRdDataNext_1_data": data[1],
            "in_is1FpRdDataNext_2_data": data[2],
        }

        snaps = [await env.cycle({**uop.to_pins(), **extra})]
        for _ in range(5):
            snaps.append(await env.cycle(extra))

        for src in range(3):
            fp_ren, delay, _index, psrc = srcs[src]
            needs_read = bool(fp_ren and ((delay >> 1) & 1))
            ports = [snap.read_requests()[src] for snap in snaps]
            total = sum(port[0] for port in ports)
            assert total == (1 if needs_read else 0), (
                "rob=%d src=%d fpRen=%d delay=%d: expected ren=%d, observed %d"
                % (rob, src, fp_ren, delay, int(needs_read), total)
            )
            if needs_read:
                requests = [(i, port) for i, port in enumerate(ports) if port[0] == 1]
                assert len(requests) == 1, "read request must not be re-issued"
                _, port = requests[0]
                assert port[1] == psrc, "read addr must equal psrc"
                assert port[2] == uop.get("robIdx_flag")
                assert port[3] == rob, "read robIdx value must equal the uop robIdx"
                assert port[4] == uop.get("robIdx_isFormer")
                assert port[5] == chanel, "read chanelIdx must equal the uop chanelIdx"

        ex0 = [snap for snap in snaps if snap.ex0_valid() == 1]
        assert len(ex0) == 1, "the uop must reach the ex0 mirror exactly once"
        assert ex0[0].ex0_src() == tuple(data), (
            "ex0 data mirror must carry the registered read-return values"
        )

    assert await env.finish() is True


@pytest.mark.random
@pytest.mark.scenario("S-RESET-QUIESCE")
async def test_reset_quiesce_random(pipe_falu_fmul_fdiv_1__env, pipe_falu_fmul_fdiv_1__random_seed):
    """Async reset at a random in-flight stage quiesces and re-accepts.

    One write-enabled FALU uop is put in flight, then ``reset`` is asserted for a
    random 1-2 edges while the old uop is one or two stages deep.  Independent
    expectation (OR-DOC P-RESET): every staged response/valid register and the
    write-back are 0 during reset, the discarded uop never writes back or
    reappears, and a fresh uop issued after release is accepted and reaches ex0.
    """
    env = pipe_falu_fmul_fdiv_1__env
    random_seed = pipe_falu_fmul_fdiv_1__random_seed
    rng = random.Random(random_seed)
    print("[random] seed=%d scenario=reset-quiesce" % random_seed)
    await env.reset()

    quiet = {
        "in_ex0RespFailLat1_0": 0,
        "in_ex0RespFailLat1_1": 0,
        "in_ex0RespFailLat1_2": 0,
        "in_ex0RespFailLat1_3": 0,
        "in_busyTableEmpty": 0,
    }
    rob_old = rng.randrange(256)
    old = Uop.minimal(
        rob_idx_value=rob_old,
        fuType=FALU,
        fpWen=1,
        pdest=rng.randrange(256),
        latency=rng.randrange(3),
    )

    snaps = [await env.cycle({**old.to_pins(), **quiet})]
    inflight_delay = rng.randrange(2)  # 0 or 1 idle cycles before reset
    for _ in range(inflight_delay):
        snaps.append(await env.cycle(quiet))

    hold = 1 + rng.randrange(2)  # 1 or 2 reset edges
    for _ in range(hold):
        snap = await env.cycle({"reset": 1, **quiet})
        snaps.append(snap)
        _assert_resp_silent(snap.resp("out_is0Resp"))
        _assert_resp_silent(snap.resp("out_is1Resp"))
        _assert_resp_silent(snap.resp("out_ex0Resp"))
        _assert_resp_silent(snap.resp("out_ex1Resp"))
        assert snap.ex0_valid() == 0, "reset must clear ex0_valid"
        assert snap.writeback().fp_wen == 0, "reset must clear fpWbNext.wen"
        assert snap.writeback().rob_valid == 0, "reset must clear robWbNext.valid"
        assert snap.wakeup_m4()[0] == 0, "reset must gate M4 to 0"

    released = await env.cycle({"reset": 0, **quiet})
    snaps.append(released)
    assert released.ex0_valid() == 0, "released cycle still shows no stale ex0"
    assert released.writeback().rob_valid == 0
    _assert_resp_silent(released.resp("out_ex0Resp"))

    rob_new = (rob_old + 1 + rng.randrange(255)) % 256
    new = Uop.minimal(
        rob_idx_value=rob_new,
        fuType=FALU,
        fpWen=1,
        pdest=rng.randrange(256),
        latency=0,
    )
    snaps_new = [await env.cycle({**new.to_pins(), **quiet})]
    for _ in range(6):
        snaps_new.append(await env.cycle(quiet))

    assert any(_ex0_rob(s) == rob_new for s in snaps_new), (
        "a new uop must be accepted and reach ex0 after reset release"
    )
    assert all(_ex0_rob(s) != rob_old for s in snaps), (
        "the reset-discarded uop must not reappear"
    )
    assert all(
        not (s.writeback().rob_valid == 1 and s.writeback().rob_idx_value == rob_old)
        for s in snaps + snaps_new
    ), "the reset-discarded uop must not write back"

    assert await env.finish() is True
