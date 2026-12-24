"""G-RESP scenario implementation: success release, fail cancel, source cancel.

Because the external response-phase mapping is ``open`` (R-RESP-PHASE,
S-RESP-PHASE-MAP deferred), these tests use only the single-phase unique-hit
invariant that does not assume an external cycle number: the item's response
window advances through is0/is1/ex0/ex1, so a fixed-offset single-cycle injection
matches exactly one phase. Assignment of a phase to an external pipeline cycle
is explicitly not claimed.
"""

import pytest

from suites.backend.fp_region.testbenches.iq_falu_fmul_fcvt_fcmp.env.checker import CheckFailure
from suites.backend.fp_region.testbenches.iq_falu_fmul_fcvt_fcmp.env.oracle import identity, sources, waiting_item


PHASES = ("is0", "is1", "ex0", "ex1")


async def _issue_one(env, payload):
    txn = await env.offer(0, **payload)
    assert txn.accepted is True
    for lane, source in enumerate(sources(payload)):
        await env.wakeup("m2", lane, pdest=source)
    issued = await env.wait_issue(after=0, timeout_cycles=32)
    assert issued.identity() == identity(payload)
    # One settle edge: the issued response window is now active.
    await env.cycle(1)
    return txn


def _payload(index, *, psrc_base=100, opcode=0x700):
    return waiting_item(
        robIdx_value=10 + index,
        psrc_0=psrc_base,
        psrc_1=psrc_base + 1,
        psrc_2=psrc_base + 2,
        opcode=opcode,
        uopIdx=index % 8,
    )


@pytest.mark.scenario("S-RESP-SUCCESS")
async def test_resp_success(iq_falu_fmul_fcvt_fcmp__env):
    """Exactly one of the four single-phase success injections releases the item;
    the other three are ignored, and a no-response control stays occupied.

    Oracle: independent response-window/occupancy model plus the single-phase
    unique-hit invariant.
    """
    env = iq_falu_fmul_fcvt_fcmp__env
    releases = 0
    ignores = 0
    for phase in PHASES:
        await env.reset()
        payload = _payload(0, psrc_base=100, opcode=0x700)
        await _issue_one(env, payload)
        before = env.latest.valid_num()
        assert before == 1, f"{phase}: item not occupied before response"

        await env.respond(phase, "success")
        after = await env.cycle(2)
        if after.valid_num() == 0:
            releases += 1
        else:
            ignores += 1
            assert after.valid_num() == before, (
                f"{phase}: ignored success changed occupancy to {after.valid_num()}"
            )

    assert releases == 1, f"exactly one phase must release; saw {releases}"
    assert ignores == 3, f"exactly three phases must be ignored; saw {ignores}"

    # No-response control: the issued item stays occupied for a bounded window.
    await env.reset()
    payload = _payload(1, psrc_base=110, opcode=0x701)
    await _issue_one(env, payload)
    before = env.latest.valid_num()
    for _ in range(4):
        snap = await env.cycle(1)
        assert snap.valid_num() == before, (
            "item released without any response: "
            f"validNum={snap.valid_num()} expected {before}"
        )
    assert identity(payload) not in [
        entry.identity() for entry in env.checker.issued[1:]
    ]


@pytest.mark.scenario("S-RESP-FAIL")
async def test_resp_fail(iq_falu_fmul_fcvt_fcmp__env):
    """Exactly one of the four single-phase fail injections cancels the item; the
    other three are ignored (no false cancel).

    Oracle: independent response-window model distinguishing a hit from an
    ignore via the unique-hit invariant; the cancelled item is not emitted again.
    """
    env = iq_falu_fmul_fcvt_fcmp__env
    cancels = 0
    ignores = 0
    for index, phase in enumerate(PHASES):
        await env.reset()
        # Distinct identities per phase so a re-emission is attributable.
        payload = _payload(0, psrc_base=120 + 10 * index, opcode=0x710 + index)
        txn = await _issue_one(env, payload)
        before = env.latest.valid_num()
        assert before == 1

        await env.respond(phase, "fail")
        try:
            after = await env.cycle(3)
        except CheckFailure as error:
            raise AssertionError(
                f"{phase}: matched fail left the cancelled entry re-issuable and it "
                "re-emitted; R-RESP-FAIL requires the cancelled item to leave deq: "
                f"{error}"
            ) from error
        if after.valid_num() == 0:
            cancels += 1
            assert txn in env.checker.issued
            assert after.deq_valid() is False
        else:
            ignores += 1
            assert after.valid_num() == before, (
                f"{phase}: ignored fail changed occupancy to {after.valid_num()}"
            )

    assert cancels == 1, f"exactly one phase must cancel; saw {cancels}"
    assert ignores == 3, f"exactly three phases must be ignored; saw {ignores}"


@pytest.mark.scenario("S-RESP-SRCCANCEL")
async def test_resp_srccancel(iq_falu_fmul_fcvt_fcmp__env):
    """srcCancel never releases or whole-item cancels an issued item, and a
    subsequent matched success still releases it.

    Port-observable obligation: occupancy is unchanged by source-cancel pulses,
    no re-emission occurs, and the item still settles by its success response.
    Per-source state clearing is not directly exported (OBS-RESP-PHASE open); it
    is exercised only through the matched-phase source-cancel path and its
    no-occupancy-effect consequence.
    """
    env = iq_falu_fmul_fcvt_fcmp__env
    await env.reset()
    payload = _payload(0, psrc_base=130, opcode=0x720)
    txn = await _issue_one(env, payload)
    before = env.latest.valid_num()
    issues_before = env.issue_count()
    assert before == 1

    # Sweep all four phases for each source slot; the matched phase fires the
    # issued-source-cancel path, the others are ignored. None may release the item.
    for src in (0, 1, 2):
        for phase in PHASES:
            await env.respond(phase, "srccancel", src=src)
    after = await env.cycle(2)
    assert after.valid_num() == before, (
        "srcCancel changed occupancy: "
        f"expected {before}, observed {after.valid_num()}"
    )
    assert env.issue_count() == issues_before, "srcCancel caused a re-emission"
    assert txn in env.checker.issued

    # The item is still releasable by a matched success (sweep the four phases).
    released = False
    for phase in PHASES:
        await env.respond(phase, "success")
        check = await env.cycle(1)
        if check.valid_num() == 0:
            released = True
            break
    assert released, "matched success did not release the srcCancel-marked item"


@pytest.mark.scenario("S-RESP-PHASE-MAP")
async def test_resp_ex0_fail_lat1_empty_queue(iq_falu_fmul_fcvt_fcmp__env):
    """A single ``ex0RespFailLat1`` pulse on an empty queue creates no phantom.

    The external channel semantics are ``open`` (R-RESP-PHASE), so this does not
    claim a phase mapping. It only drives one legal producer channel per cycle
    and checks the independent empty-queue obligation: ``validNum`` stays 0 and
    ``deq.valid`` stays low.
    """
    env = iq_falu_fmul_fcvt_fcmp__env
    await env.reset()
    for channel in range(4):
        await env.respond_lat1(channel)
        snapshot = await env.cycle(1)
        assert snapshot.valid_num() == 0, (
            f"lat1 channel {channel}: phantom occupancy {snapshot.valid_num()}"
        )
        assert snapshot.deq_valid() is False, (
            f"lat1 channel {channel}: phantom emission"
        )
    result = await env.finish()
    assert result.accepted == 0
    assert result.issued == 0
