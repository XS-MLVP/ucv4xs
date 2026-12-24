"""Basic transaction-API DUT functional cases for the IssueQueue.

Stage scope: the smallest legal producer transactions driven through the real
DUT environment API (no direct pin access, no extra ``Execution`` steps). Every
case reads the first contract event (acceptance or emission) and compares it to
the recorded input history plus the confirmed design requirements; an expected
value is never read back from a DUT output to synthesise itself.

Scenario linkage to ``docs/spec/verification/IssueQueueFaluFmulFcvtFcmp.md``
(the spec is the maintained contract; a tag links a planned scenario, it is not
by itself a requirement verdict):

* ``S-ENQ-SINGLE``   - one legal enqueue is accepted (acceptance/occupancy part).
* ``S-ENQ-DUAL``     - both channels accepted in the same cycle, distinct ids.
* ``S-WAKEUP-HIT``   - ``wen & pdest == psrc`` makes an accepted item issuable.
* ``S-ISSUE-SINGLE`` - the emitted entry carries the offered identity.
* ``S-ISSUE-PAYLOAD-FIELDS`` - exported identity payload fields match history.
* ``S-WBBUSY-INT`` / ``S-WBBUSY-FP`` / ``S-WBBUSY-GPWEN-ABSENT`` / \
``S-WBBUSY-NOISSUE`` - writeback-busy reservation formula on emission/idle.
* ``S-STATUS-LEVELS`` / ``S-STATUS-CANACCEPT-THRESHOLD`` - occupancy/canAccept
  empty and near-full boundary.

Residuals left for later scenario/model stages (not claimed here): response
window release and phase mapping (``R-RESP-PHASE`` open), flush/ldCancel hit
sets, two-level age arbitration, bypass/loadDependency/fma deq fields, and the
12-bit busy-mask threshold (``R-WBBUSY-SEM`` open). ``srcState`` polarity and
``srcType`` derived read-enables are inferred/open; they are used only to reach
a legal waiting/ready state, never as an independent readiness oracle.
"""

import pytest

from suites.backend.fp_region.testbenches.iq_falu_fmul_fcvt_fcmp.env.iss_queue_env import EnvError
from suites.backend.fp_region.testbenches.iq_falu_fmul_fcvt_fcmp.env.transactions import (
    DEQ_IDENTITY_FIELDS,
    ResponseInjection,
    deq_identity,
    make_enq_fields,
)


pytestmark = [pytest.mark.api]


# Distinct payloads so an emitted identity can be told apart from any other
# offered item; every field is explicit (no silent zero-fill).
PAYLOAD_A = make_enq_fields(
    fuType=0x00000004,
    opcode=0x21,
    uopIdx=1,
    robIdx_value=5,
    chanelIdx=1,
    psrc_0=1,
    psrc_1=2,
    psrc_2=3,
    pdest=9,
    latency=2,
)
PAYLOAD_B = make_enq_fields(
    fuType=0x00000010,
    opcode=0x12,
    uopIdx=3,
    robIdx_value=7,
    chanelIdx=2,
    psrc_0=4,
    psrc_1=5,
    psrc_2=6,
    pdest=10,
    latency=4,
)

# Same as PAYLOAD_A but every source declares the FP read-enable (srcType bit1)
# so a confirmed wakeup ``wen & pdest==psrc`` can make it ready. The issue oracle
# is the emitted identity against the offered input history, not the wakeup.
PAYLOAD_READY = make_enq_fields(
    fuType=0x00000004,
    opcode=0x21,
    uopIdx=1,
    robIdx_value=5,
    chanelIdx=1,
    psrc_0=1,
    psrc_1=2,
    psrc_2=3,
    pdest=9,
    latency=2,
    fpWen=1,
    gpWen=0,
    srcType_0=2,
    srcType_1=2,
    srcType_2=2,
)

# FP read-enable, integer write-enable, longer latency: the R-WBBUSY formula
# must reserve BOTH an int and an fp slot with bits = latency + 3.
PAYLOAD_WB_INT = make_enq_fields(
    fuType=0x00000004,
    opcode=0x21,
    uopIdx=1,
    robIdx_value=5,
    chanelIdx=1,
    psrc_0=1,
    psrc_1=2,
    psrc_2=3,
    pdest=9,
    latency=5,
    fpWen=0,
    gpWen=1,
    srcType_0=2,
    srcType_1=2,
    srcType_2=2,
)


def _pending_payload(rob_idx_value):
    """A legal *waiting* payload: FP sources need reading and are not woken.

    No wakeup is injected for these cases, so the entry stays occupied. The
    occupancy/canAccept checks below do not depend on the waiting polarity: they
    compare ``out_validNum`` to the accepted input history and the canAccept
    threshold to the confirmed 18-fast/2-staging capacity relation.
    """
    return make_enq_fields(
        fuType=0x00000004,
        opcode=0x21,
        uopIdx=1,
        robIdx_value=rob_idx_value,
        chanelIdx=1,
        psrc_0=1,
        psrc_1=2,
        psrc_2=3,
        pdest=9,
        latency=2,
        gpWen=0,
        fpWen=1,
        srcType_0=2,
        srcType_1=2,
        srcType_2=2,
        srcState_0=0,
        srcState_1=0,
        srcState_2=0,
    )


def _emission_snapshot(env, txn):
    """Find the sampled cycle where ``txn`` was actually emitted."""
    for snapshot in reversed(env.history):
        if snapshot.deq_valid() and deq_identity(snapshot.deq) == txn.identity():
            return snapshot
    return None


async def _wake_all_sources(env, txn):
    for source in (txn.fields["psrc_0"], txn.fields["psrc_1"],
                   txn.fields["psrc_2"]):
        await env.wakeup("m2", 0, pdest=source)


# ---------------------------------------------------------------- enqueue ---
@pytest.mark.scenario("S-ENQ-SINGLE")
async def test_reset_then_single_legal_enqueue_is_accepted(iq_falu_fmul_fcvt_fcmp__env):
    """A reset queue accepts one complete legal enqueue and reports occupancy."""
    env = iq_falu_fmul_fcvt_fcmp__env
    await env.reset()
    assert env.latest.valid_num() == 0
    assert not env.latest.deq_valid()

    txn = await env.offer(0, **PAYLOAD_A)

    assert txn.seq == 1
    assert txn.accepted is True
    assert txn.observed_valid is True
    # validNum is sampled one edge after acceptance.
    snapshot = await env.cycle(1)
    env.checker.check_occupancy(snapshot, expected=1, context="single-enqueue")
    assert env.checker.expected_occupancy() == 1

    result = await env.finish(observe_cycles=1)
    assert result.offered == 1
    assert result.accepted == 1
    assert result.outstanding == 1
    assert result.responses == 0
    assert result.coverage_errors == []


@pytest.mark.scenario("S-ENQ-DUAL")
async def test_dual_channel_same_cycle_offer_is_accepted(iq_falu_fmul_fcvt_fcmp__env):
    """Both channels offered in one cycle keep distinct accepted identities."""
    env = iq_falu_fmul_fcvt_fcmp__env
    await env.reset()

    txn0, txn1 = await env.offer_pair(PAYLOAD_A, PAYLOAD_B)

    assert txn0.channel == 0 and txn1.channel == 1
    assert txn0.tick == txn1.tick
    assert txn0.accepted is True and txn1.accepted is True
    assert txn0.identity() != txn1.identity()
    assert env.checker.expected_occupancy() == 2

    snapshot = await env.cycle(1)
    env.checker.check_occupancy(snapshot, expected=2, context="dual-channel")

    result = await env.finish(observe_cycles=1)
    assert result.offered == 2
    assert result.accepted == 2
    assert result.outstanding == 2
    assert result.coverage_errors == []


# ------------------------------------------------------------ wakeup/issue ---
@pytest.mark.scenario("S-WAKEUP-HIT", "S-ISSUE-SINGLE")
async def test_wakeup_makes_item_issuable_and_issue_identity_matches(iq_falu_fmul_fcvt_fcmp__env):
    """After confirmed wakeups the accepted item is emitted with its identity."""
    env = iq_falu_fmul_fcvt_fcmp__env
    await env.reset()
    offered = await env.offer(0, **PAYLOAD_READY)
    assert offered.accepted is True

    await _wake_all_sources(env, offered)

    issued = await env.wait_issue(after=0, timeout_cycles=24)
    assert issued is offered
    assert issued.identity() == offered.identity()
    assert env.issue_count() >= 1

    result = await env.finish()
    assert result.issued >= 1
    assert result.completed == 0


@pytest.mark.scenario("S-ISSUE-PAYLOAD-FIELDS")
async def test_issued_payload_matches_offered_identity_fields(iq_falu_fmul_fcvt_fcmp__env):
    """Every exported deq identity field equals the offered input history."""
    env = iq_falu_fmul_fcvt_fcmp__env
    await env.reset()
    offered = await env.offer(0, **PAYLOAD_WB_INT)
    assert offered.accepted is True

    await _wake_all_sources(env, offered)

    issued = await env.wait_issue(after=0, timeout_cycles=24)
    assert issued is offered
    emission = _emission_snapshot(env, issued)
    assert emission is not None, "no sampled emission cycle matched the issued id"
    assert emission.deq_valid() is True

    for field in DEQ_IDENTITY_FIELDS:
        assert int(emission.deq[field]) == int(offered.fields[field]), (
            f"deq.{field}: expected {offered.fields[field]}, "
            f"observed {emission.deq[field]} at tick {emission.tick}"
        )

    result = await env.finish()
    assert result.issued >= 1
    assert result.completed == 0


# --------------------------------------------------------------- wbbusy -----
@pytest.mark.scenario("S-WBBUSY-INT", "S-WBBUSY-FP")
async def test_writeback_busy_reserves_int_and_fp_with_latency(iq_falu_fmul_fcvt_fcmp__env):
    """R-WBBUSY: int needs gpWen, fp needs fuType[14]==0, bits = latency+3."""
    env = iq_falu_fmul_fcvt_fcmp__env
    await env.reset()
    offered = await env.offer(0, **PAYLOAD_WB_INT)
    assert offered.accepted is True

    await _wake_all_sources(env, offered)
    issued = await env.wait_issue(after=0, timeout_cycles=24)
    assert issued is offered

    emission = _emission_snapshot(env, issued)
    assert emission is not None

    fu_bit14 = (int(offered.fields["fuType"]) >> 14) & 1
    expected_int = 1 if (int(offered.fields["gpWen"]) and fu_bit14 == 0) else 0
    expected_fp = 1 if fu_bit14 == 0 else 0
    expected_bits = (int(offered.fields["latency"]) + 3) & 0xF

    assert int(emission.wb_busy_int.get("valid", 0)) == expected_int
    assert int(emission.wb_busy_fp.get("valid", 0)) == expected_fp
    assert int(emission.wb_busy_int.get("bits", 0)) == (
        expected_bits if expected_int else 0
    )
    assert int(emission.wb_busy_fp.get("bits", 0)) == (
        expected_bits if expected_fp else 0
    )

    result = await env.finish()
    assert result.issued >= 1
    assert result.completed == 0


@pytest.mark.scenario("S-WBBUSY-GPWEN-ABSENT", "S-WBBUSY-FP")
async def test_writeback_busy_no_int_reservation_without_gpwen(iq_falu_fmul_fcvt_fcmp__env):
    """gpWen=0 keeps the int reservation invalid while fp still reserves."""
    env = iq_falu_fmul_fcvt_fcmp__env
    await env.reset()
    offered = await env.offer(0, **PAYLOAD_READY)
    assert offered.accepted is True

    await _wake_all_sources(env, offered)
    issued = await env.wait_issue(after=0, timeout_cycles=24)
    assert issued is offered

    emission = _emission_snapshot(env, issued)
    assert emission is not None
    assert int(offered.fields["fuType"] >> 14) & 1 == 0
    assert int(emission.wb_busy_int.get("valid", 0)) == 0
    assert int(emission.wb_busy_int.get("bits", 0)) == 0
    assert int(emission.wb_busy_fp.get("valid", 0)) == 1
    assert int(emission.wb_busy_fp.get("bits", 0)) == (
        int(offered.fields["latency"]) + 3
    ) & 0xF


@pytest.mark.scenario("S-WBBUSY-NOISSUE")
async def test_writeback_busy_idle_when_no_issue(iq_falu_fmul_fcvt_fcmp__env):
    """No emission in the window means both reservations are zero."""
    env = iq_falu_fmul_fcvt_fcmp__env
    await env.reset()
    snapshot = await env.cycle(2)
    assert snapshot.deq_valid() is False
    assert int(snapshot.wb_busy_int.get("valid", 0)) == 0
    assert int(snapshot.wb_busy_int.get("bits", 0)) == 0
    assert int(snapshot.wb_busy_fp.get("valid", 0)) == 0
    assert int(snapshot.wb_busy_fp.get("bits", 0)) == 0

    result = await env.finish()
    assert result.issued == 0
    assert result.responses == 0
    assert result.completed == 0


# -------------------------------------------------------------- status ------
@pytest.mark.scenario("S-STATUS-LEVELS")
async def test_empty_status_and_can_accept(iq_falu_fmul_fcvt_fcmp__env):
    """Empty queue: validNum 0, canAccept high, deq quiet."""
    env = iq_falu_fmul_fcvt_fcmp__env
    await env.reset()
    snapshot = env.latest
    assert snapshot.valid_num() == 0
    assert snapshot.can_accept() is True
    assert snapshot.deq_valid() is False
    env.checker.check_reset_quiet(snapshot)

    result = await env.finish()
    assert result.accepted == 0
    assert result.issued == 0
    assert result.outstanding == 0


@pytest.mark.scenario("S-STATUS-LEVELS")
async def test_occupancy_tracks_accepted_items(iq_falu_fmul_fcvt_fcmp__env):
    """Each accepted item raises validNum by one while un-released."""
    env = iq_falu_fmul_fcvt_fcmp__env
    await env.reset()
    count = 6
    for index in range(count):
        txn = await env.offer(0, **_pending_payload(index + 1))
        assert txn.accepted is True
        snapshot = await env.cycle(1)
        env.checker.check_occupancy(
            snapshot,
            expected=env.checker.expected_occupancy(),
            context=f"occupancy-after-{index + 1}",
        )
        # canAccept high implies at most 16 fast + 2 staging entries.
        if snapshot.can_accept():
            assert snapshot.valid_num() <= 18

    assert env.checker.expected_occupancy() == count
    result = await env.finish(observe_cycles=1)
    assert result.accepted == count
    assert result.outstanding == count
    assert result.completed == 0
    assert result.coverage_errors == []


@pytest.mark.scenario("S-STATUS-CANACCEPT-THRESHOLD")
async def test_can_accept_deasserts_near_full_without_loss(iq_falu_fmul_fcvt_fcmp__env):
    """Legal offers stop when canAccept drops; no accepted item is lost."""
    env = iq_falu_fmul_fcvt_fcmp__env
    await env.reset()
    accepted = 0
    max_offers = 30
    for _ in range(max_offers):
        snapshot = env.latest
        if not snapshot.can_accept():
            break
        # canAccept high => fast free >= 2 => total (2 staging + 18 fast) <= 18
        assert snapshot.valid_num() <= 18, (
            f"canAccept high with out_validNum={snapshot.valid_num()} "
            f"at tick {snapshot.tick}"
        )
        txn = await env.offer(0, **_pending_payload(accepted + 1))
        assert txn.accepted is True
        accepted += 1
        snapshot = await env.cycle(1)
        env.checker.check_occupancy(
            snapshot,
            expected=env.checker.expected_occupancy(),
            context=f"fill-after-{accepted}",
        )
        if not snapshot.can_accept():
            break
    else:
        pytest.fail(
            f"out_canAccept never deasserted within {max_offers} legal offers"
        )

    snapshot = env.latest
    assert snapshot.can_accept() is False
    # canAccept low => fast free <= 1 => fast occupied >= 17 => total >= 17.
    assert snapshot.valid_num() >= 17, (
        f"canAccept low with out_validNum={snapshot.valid_num()} below 17"
    )
    assert env.checker.expected_occupancy() == accepted
    env.checker.check_occupancy(
        snapshot, expected=accepted, context="near-full"
    )

    result = await env.finish()
    assert result.accepted == accepted
    assert result.outstanding == accepted
    assert result.completed == 0
    assert result.coverage_errors == []


# ---------------------------------------------------- response / boundary ---
async def test_response_injection_is_not_a_completion(iq_falu_fmul_fcvt_fcmp__env):
    """A response pulse is recorded as an injection, never as completion."""
    env = iq_falu_fmul_fcvt_fcmp__env
    await env.reset()

    record = await env.respond("is0", "success")

    assert isinstance(record, ResponseInjection)
    assert record.kind == "success"
    result = await env.finish()
    assert result.responses == 1
    assert result.completed == 0
    assert result.cancel_injections == 0


async def test_illegal_enqueue_requests_are_rejected(iq_falu_fmul_fcvt_fcmp__env):
    """Unknown, missing, explicit-valid and out-of-range fields are rejected."""
    env = iq_falu_fmul_fcvt_fcmp__env
    await env.reset()

    with pytest.raises(EnvError):
        await env.offer(0, **PAYLOAD_A, valid=1)

    unknown = dict(PAYLOAD_A)
    unknown["not_a_field"] = 0
    with pytest.raises(EnvError):
        await env.offer(0, **unknown)

    missing = dict(PAYLOAD_A)
    missing.pop("opcode")
    with pytest.raises(EnvError):
        await env.offer(0, **missing)

    out_of_range = dict(PAYLOAD_A)
    out_of_range["opcode"] = 1 << 12  # opcode is 12 bits
    with pytest.raises(EnvError):
        await env.offer(0, **out_of_range)

    # No rejected request may have been recorded as offered/accepted.
    result = await env.finish()
    assert result.offered == 0
    assert result.accepted == 0
