"""Basic transaction-API functional checks for LsqEnqCtrl.

The first six cases are API-level evidence: a minimal legal Rename request, a
minimal legal Dispatch request, the offered / registered-acceptance / forwarded
/ ledger phases, named rejection of illegal payloads, and the frozen input
ownership contract.  They are the AP-RENAME-MIN, AP-DISPATCH-MIN and
AP-NEG-DOMAIN cases of verification-spec section 13.

The remaining cases are real-DUT functional scenarios driven only through the
transaction API.  Each docstring and marker names the verification-spec
scenario it executes:

    S-CLS-QUAD, S-CLS-INVALID, S-CLS-MIX, S-TAIL-COUNT,
    S-RPTR-LQ-PREFIX, S-RPTR-NOALLOC, S-RPTR-LQ-WRAP, S-TAIL-WRAP-LQ,
    S-RPTR-SQ-PREFIX, S-RPTR-SQ-WRAP, S-TAIL-WRAP-SQ, S-RPTR-SAMECYCLE,
    S-DCAN-BASE, S-ENQ-TRUTH, S-ENQ-BLOCK, S-ENQ-LANES, S-FWD-NEEDALLOC,
    S-FWD-PAYLOAD, S-HEAD-COUNT, S-HEAD-PHASE, S-REC-PTR, S-RACC-REDIRECTPTR

Every expectation is produced by the independent model derived from the design
spec, never from an observed DUT value.  Dispatch registered acceptance is
always re-verified against the following-edge enqLsq.req response; Rename has no
registered acceptance and is checked through the same-cycle preview plus the
next-edge tail.  Every test drains its accepted ledger before finish(); finish
raises if an acceptance was never observed.

These runs are directional API evidence only.  No coverage bin and no full
functional regression is claimed.  OPEN-RESET-01/02, OPEN-ACCEPT-01,
OPEN-RENAME-01, OPEN-SQFULL-01, OPEN-PAYLOAD-01, VERSION-MISMATCH-01 and
OPEN-VERIFY-01 remain open.  The redirect-driven state window
(S-RACC-WINDOW / S-REC-WINDOW / S-REC-RELEASE) and the redirect-freeze slice of
S-RPTR-SAMECYCLE are not asserted here: verification spec section 10.3 records
the confirmed one-edge establishment against a possible extra register stage,
so this API stage does not guess that transitional cycle.
"""

import pytest

from suites.backend.ctrl.testbenches.lsq_enq_ctrl import model
import suites.backend.ctrl.testbenches.lsq_enq_ctrl.transactions as tx
from suites.backend.ctrl.testbenches.lsq_enq_ctrl.env.bundle import BundleOwnershipError
from suites.backend.ctrl.testbenches.lsq_enq_ctrl.transactions import DispatchLane, RenameLane

FU_LOAD = 1 << tx.FU_LOAD_BIT
FU_STORE = 1 << tx.FU_STORE_BIT
FU_BOTH = FU_LOAD | FU_STORE


def _idle_rename():
    return [RenameLane() for _ in range(tx.LANES)]


def _idle_dispatch():
    return [DispatchLane() for _ in range(tx.LANES)]


def _dispatch_payload(**overrides):
    base = {
        "valid": 0,
        "rob_idx_flag": 0,
        "rob_idx_value": 0,
        "rob_idx_is_former": 0,
        "sq_idx_first_flag": 0,
        "sq_idx_second_flag": 0,
        "sq_idx_value": 0,
        "lq_idx_flag": 0,
        "lq_idx_value": 0,
        "iq_accept": 0,
        "need_alloc": 0,
    }
    base.update(overrides)
    return base


# ---------------------------------------------------------------------------
# Section 13 API cases (AP-RENAME-MIN, AP-DISPATCH-MIN, AP-NEG-DOMAIN)
# ---------------------------------------------------------------------------


@pytest.mark.api
async def test_api_rename_minimum_legal_transaction(lsq_enq_ctrl__env):
    """AP-RENAME-MIN: a legal Rename offer keeps offered/canAccept/preview distinct."""
    env = lsq_enq_ctrl__env
    baseline = await env.reset()
    assert baseline.can_accept == 1  # R-RENAME-ACCEPT: post-reset state=0 -> canAccept=1

    lanes = _idle_rename()
    lanes[0] = RenameLane(valid=1, fu_type=FU_LOAD)
    drive = tx.CycleDrive(rename=tuple(lanes))
    expected_preview = model.preview(
        tx.LqPtr(0, 0), tx.SqPtr(0, 0, 0), drive.rename)

    exchange = await env.offer_rename(lanes)
    assert exchange.offered_lanes == (0,)            # R-CLASSIFY: only valid lane is offered
    assert exchange.can_accept == 1                  # R-RENAME-ACCEPT: combinational ~state
    assert exchange.preview == expected_preview      # R-RENAME-PTR: model prefix preview
    assert exchange.preview[0].start.lq == tx.LqPtr(0, 0)  # R-RENAME-PTR: lane0 start = tail
    assert exchange.preview[0].end.lq == tx.LqPtr(0, 1)    # R-RENAME-PTR: lane0 end = start + load
    assert exchange.preview[1].start.lq == tx.LqPtr(0, 1)  # R-RENAME-PTR: lane1 carries lane0 offset
    assert exchange.preview[1].start.sq == exchange.preview[1].end.sq  # R-RENAME-PTR: no store

    # One later edge exposes the registered tail advance in lane0's preview.
    settled = (await env.idle(1))[0]
    assert settled.rename[0].start.lq == tx.LqPtr(0, 1)    # R-TAIL-ADV: one-edge tail advance

    report = env.finish()
    assert report["offered"] == 0                    # R-ENQLSQ-FWD: Rename creates no enq obligation
    assert report["accepted"] == report["forwarded"] == 0
    assert report["drained"] is True
    assert report["phase"] == "ledger_drain"


@pytest.mark.api
@pytest.mark.scenario("S-ENQ-TRUTH", "S-FWD-PAYLOAD", "S-DCAN-BASE")
async def test_api_dispatch_acceptance_and_forwarded_identity(lsq_enq_ctrl__env):
    """AP-DISPATCH-MIN: a legal Dispatch offer is accepted and forwarded with its identity."""
    env = lsq_enq_ctrl__env
    await env.reset()
    await env.idle(2)

    lanes = _idle_dispatch()
    lanes[0] = DispatchLane(
        valid=1, rob_idx_flag=1, rob_idx_value=0x5A, rob_idx_is_former=1,
        sq_idx_first_flag=0, sq_idx_second_flag=1, sq_idx_value=7,
        lq_idx_flag=1, lq_idx_value=13, iq_accept=1, need_alloc=3)

    exchange = await env.offer_dispatch(lanes)
    assert exchange.offered_lanes == (0,)            # R-DISPATCH-ENQ: driven valid lane
    assert exchange.accepted_lanes == (0,)           # R-DISPATCH-ENQ: do_enq predicate
    assert exchange.accepted_payloads == (lanes[0].payload(),)  # R-DISPATCH-ENQ: same-lane identity
    # dispatch.canAccept is a registered readiness value, never acceptance.
    assert exchange.accept_ready in (0, 1)           # R-DISPATCH-CANACCEPT: 1-bit readiness

    forwarded = await env.collect_forwarded()
    assert forwarded.forwarded_lanes == (0,)         # R-ENQLSQ-FWD: next-edge registered response
    assert forwarded.lanes[0].valid == 1
    assert forwarded.payloads[0] == lanes[0].payload()  # R-DISPATCH-ENQ: payload identity
    assert forwarded.need_alloc[0] == 3              # R-ENQLSQ-FWD: needAlloc pass-through
    assert all(not forwarded.lanes[lane].valid
               for lane in range(1, tx.LANES))       # R-DISPATCH-ENQ: no cross-lane accept

    report = env.finish()
    assert report["offered"] == 1                    # ledger: offered/accepted/forwarded conserved
    assert report["accepted"] == 1
    assert report["forwarded"] == 1
    assert report["drained"] is True


@pytest.mark.api
async def test_api_settle_keeps_offer_accept_forward_separate(lsq_enq_ctrl__env):
    """AP-DISPATCH-MIN: settle_dispatch binds one offer to its forwarded response."""
    env = lsq_enq_ctrl__env
    await env.reset()
    await env.idle(2)

    lanes = _idle_dispatch()
    lanes[1] = DispatchLane(
        valid=1, rob_idx_flag=0, rob_idx_value=0x11, rob_idx_is_former=0,
        sq_idx_first_flag=1, sq_idx_second_flag=0, sq_idx_value=3,
        lq_idx_flag=0, lq_idx_value=2, iq_accept=1, need_alloc=2)

    settlement = await env.settle_dispatch(lanes)
    assert settlement.offer.offered_lanes == (1,)     # R-DISPATCH-ENQ: offered lane
    assert settlement.offer.accepted_lanes == (1,)    # R-DISPATCH-ENQ: registered acceptance
    assert settlement.forwarded.forwarded_lanes == (1,)  # R-ENQLSQ-FWD: forwarded response
    assert settlement.forwarded_as_predicted          # phases stay bound but distinct
    assert settlement.forwarded.payloads[1] == lanes[1].payload()  # R-DISPATCH-ENQ: identity
    assert settlement.forwarded.need_alloc[1] == 2    # R-ENQLSQ-FWD: needAlloc pass-through

    report = env.finish()
    assert report["offered"] == report["accepted"] == report["forwarded"] == 1


@pytest.mark.api
async def test_api_rejects_unknown_missing_and_duplicate_fields(lsq_enq_ctrl__env):
    """AP-NEG-DOMAIN: illegal payload keys are rejected by name before any clock."""
    env = lsq_enq_ctrl__env
    await env.reset()
    steps = env.checker.steps
    previous = env.prev

    good_rename = {"valid": 1, "fu_type": FU_LOAD}
    idle_rename = [RenameLane() for _ in range(tx.LANES - 1)]

    with pytest.raises(tx.UnknownFieldError) as caught:
        await env.offer_rename([dict(good_rename, surprise=1)] + idle_rename)
    assert "surprise" in str(caught.value)  # AP-NEG-DOMAIN: unknown field named, no edge driven

    with pytest.raises(tx.MissingFieldError) as caught:
        await env.offer_rename([{"valid": 1}] + idle_rename)
    assert "fu_type" in str(caught.value)   # AP-NEG-DOMAIN: missing field named

    with pytest.raises(tx.DuplicateDriveError) as caught:
        await env.offer_rename(
            [[("valid", 1), ("valid", 1), ("fu_type", 0)]] + idle_rename)
    assert "valid" in str(caught.value)     # AP-NEG-DOMAIN: duplicate field named

    lanes = [_dispatch_payload() for _ in range(tx.LANES)]
    lanes[0] = _dispatch_payload(valid=1, iq_accept=1, need_alloc=1, bogus=1)
    with pytest.raises(tx.UnknownFieldError) as caught:
        await env.offer_dispatch(lanes)
    assert "bogus" in str(caught.value)     # AP-NEG-DOMAIN: dispatch unknown field named

    lanes = [_dispatch_payload() for _ in range(tx.LANES)]
    del lanes[0]["need_alloc"]
    with pytest.raises(tx.MissingFieldError) as caught:
        await env.offer_dispatch(lanes)
    assert "need_alloc" in str(caught.value)  # AP-NEG-DOMAIN: dispatch missing field named

    assert env.checker.steps == steps       # AP-NEG-DOMAIN: no clock consumed
    assert env.prev is previous             # AP-NEG-DOMAIN: no output resampled


@pytest.mark.api
async def test_api_rejects_out_of_range_legal_domain(lsq_enq_ctrl__env):
    """AP-NEG-DOMAIN: width, ring, lane-count and deq-range violations use named errors."""
    env = lsq_enq_ctrl__env
    await env.reset()
    steps = env.checker.steps
    previous = env.prev

    cases = [
        (tx.FieldRangeError, "120-entry ring",
         lambda: DispatchLane(lq_idx_value=tx.LQ_RING)),
        # The 64-entry SQ ring is exactly the 6-bit value domain 0..63, so
        # the width rejection is the ring rejection for this field.
        (tx.FieldRangeError, "6-bit",
         lambda: DispatchLane(sq_idx_value=tx.SQ_RING)),
        (tx.FieldRangeError, "2-bit",
         lambda: DispatchLane(need_alloc=4)),
        (tx.FieldRangeError, "1-bit",
         lambda: DispatchLane(valid=2)),
        (tx.FieldRangeError, "8-bit",
         lambda: DispatchLane(rob_idx_value=1 << 8)),
        (tx.FieldRangeError, "32-bit",
         lambda: RenameLane(fu_type=1 << 32)),
        (tx.FieldRangeError, "120-entry ring",
         lambda: tx.RedirectPtrLq(valid=1, value=tx.LQ_RING)),
        (tx.FieldRangeError, "6-bit",
         lambda: tx.RedirectPtrSq(valid=1, value=tx.SQ_RING)),
        (tx.FieldRangeError, "4-bit",
         lambda: tx.CycleDrive(lq_deq_valid=1, lq_deq_bits=16)),
        (tx.FieldRangeError, "2-bit",
         lambda: tx.CycleDrive(sq_deq_valid=1, sq_deq_bits=4)),
        (tx.LaneCountError, "exactly 8 lanes",
         lambda: tx.CycleDrive(
             rename=tuple(RenameLane() for _ in range(tx.LANES - 1)))),
        (tx.LaneCountError, "exactly 8 lanes",
         lambda: tx.CycleDrive(
             dispatch=tuple(DispatchLane() for _ in range(tx.LANES + 1)))),
    ]
    for error, needle, factory in cases:
        with pytest.raises(error) as caught:
            factory()
        assert needle in str(caught.value), (needle, str(caught.value))  # AP-NEG-DOMAIN: named domain error

    with pytest.raises(tx.LaneCountError):
        await env.offer_rename(
            [RenameLane() for _ in range(tx.LANES - 1)])   # AP-NEG-DOMAIN: lane count rejected at API
    with pytest.raises(tx.LaneCountError):
        await env.offer_dispatch(
            [DispatchLane() for _ in range(tx.LANES + 1)])

    assert env.checker.steps == steps       # AP-NEG-DOMAIN: no clock consumed
    assert env.prev is previous             # AP-NEG-DOMAIN: no output resampled


@pytest.mark.api
async def test_api_claim_conflict_is_named(lsq_enq_ctrl__env):
    """AP-NEG-DOMAIN: a second role cannot claim an already owned input leaf."""
    env = lsq_enq_ctrl__env
    await env.reset()
    with pytest.raises(BundleOwnershipError) as caught:
        env.bundle.registry.claim(
            "dispatch.req", ("io_fromRename_req_0_valid",))
    assert "claim conflict" in str(caught.value)  # AP-NEG-DOMAIN: ownership conflict named


# ---------------------------------------------------------------------------
# Functional scenarios (real DUT, transaction API only)
# ---------------------------------------------------------------------------


@pytest.mark.api
@pytest.mark.scenario("S-CLS-QUAD")
async def test_api_rename_classification_quad(lsq_enq_ctrl__env):
    """S-CLS-QUAD: four fuType[17:16] encodings over 8 lanes (R-CLASSIFY / C-CLASSIFY)."""
    env = lsq_enq_ctrl__env
    baseline = await env.reset()
    assert baseline.can_accept == 1                          # R-RENAME-ACCEPT: state=0 after reset

    lanes = _idle_rename()
    lanes[0] = RenameLane(valid=1, fu_type=0)                # 00: no allocation
    lanes[1] = RenameLane(valid=1, fu_type=FU_LOAD)          # 10: load
    lanes[2] = RenameLane(valid=1, fu_type=FU_STORE)         # 01: store
    lanes[3] = RenameLane(valid=1, fu_type=FU_BOTH)          # 11: load + store
    lanes[4] = RenameLane(valid=1, fu_type=FU_LOAD)
    lanes[5] = RenameLane(valid=1, fu_type=FU_STORE)
    lanes[6] = RenameLane(valid=1, fu_type=FU_BOTH)
    lanes[7] = RenameLane(valid=1, fu_type=0)

    expected = model.preview(tx.LqPtr(0, 0), tx.SqPtr(0, 0, 0), lanes)
    assert model.load_count(lanes) == 4                      # R-CLASSIFY: valid & fuType[16] per lane
    assert model.store_count(lanes) == 4                     # R-CLASSIFY: valid & fuType[17] per lane

    exchange = await env.offer_rename(lanes)
    assert exchange.offered_lanes == tuple(range(tx.LANES))  # R-CLASSIFY: all 8 lanes offered
    assert exchange.can_accept == 1                          # R-RENAME-ACCEPT: state=0
    assert exchange.preview == expected                      # R-RENAME-PTR / C-CLASSIFY: model prefix
    # lane3 has both bits: its own end adds exactly one entry to each ring.
    assert expected[3].end.lq == model.advance_lq(expected[3].start.lq, 1)  # R-CLASSIFY: 11 counts load
    assert expected[3].end.sq == model.advance_sq(expected[3].start.sq, 1)  # R-CLASSIFY: 11 counts store

    settled = (await env.idle(1))[0]
    assert settled.rename[0].start.lq == model.advance_lq(
        tx.LqPtr(0, 0), model.load_count(lanes))             # R-TAIL-ADV: next-edge LQ tail
    assert settled.rename[0].start.sq == model.advance_sq(
        tx.SqPtr(0, 0, 0), model.store_count(lanes))         # R-TAIL-ADV: next-edge SQ tail

    report = env.finish()
    assert report["offered"] == report["accepted"] == report["forwarded"] == 0
    assert report["drained"] is True


@pytest.mark.api
@pytest.mark.scenario("S-CLS-INVALID")
async def test_api_rename_invalid_lanes(lsq_enq_ctrl__env):
    """S-CLS-INVALID: invalid lanes with live fuType add zero offset (R-CLASSIFY)."""
    env = lsq_enq_ctrl__env
    baseline = await env.reset()
    assert baseline.to_dispatch.lq == tx.LqPtr(0, 0)         # R-RESET: post-reset LQ head

    lanes = _idle_rename()
    lanes[0] = RenameLane(valid=0, fu_type=FU_LOAD)
    lanes[1] = RenameLane(valid=0, fu_type=FU_STORE)
    lanes[2] = RenameLane(valid=0, fu_type=FU_BOTH)
    lanes[3] = RenameLane(valid=0, fu_type=0xFFFF0000)

    exchange = await env.offer_rename(lanes)
    assert exchange.offered_lanes == ()                      # R-CLASSIFY: no valid lane offered
    assert exchange.can_accept == 1                          # R-RENAME-ACCEPT: state=0
    for lane in exchange.preview:
        assert lane.start == lane.end                        # R-RENAME-PTR: invalid lane offset 0
        assert lane.start.lq == tx.LqPtr(0, 0)               # R-RENAME-PTR: start = current tail
        assert lane.start.sq == tx.SqPtr(0, 0, 0)

    settled = (await env.idle(1))[0]
    assert settled.rename[0].start.lq == tx.LqPtr(0, 0)      # R-TAIL-ADV: no tail advance
    assert settled.rename[0].start.sq == tx.SqPtr(0, 0, 0)

    report = env.finish()
    assert report["offered"] == report["accepted"] == report["forwarded"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-CLS-MIX", "S-TAIL-COUNT")
async def test_api_rename_mixed_counts(lsq_enq_ctrl__env):
    """S-CLS-MIX / S-TAIL-COUNT: 0/8 load and store counts advance the tails (R-CLASSIFY, R-TAIL-ADV)."""
    env = lsq_enq_ctrl__env
    await env.reset()

    # All load: LQ +8, SQ +0.
    lanes = [RenameLane(valid=1, fu_type=FU_LOAD) for _ in range(tx.LANES)]
    expected = model.preview(tx.LqPtr(0, 0), tx.SqPtr(0, 0, 0), lanes)
    exchange = await env.offer_rename(lanes)
    assert exchange.preview == expected                      # R-RENAME-PTR: full-load prefix
    settled = (await env.idle(1))[0]
    assert settled.rename[0].start.lq == tx.LqPtr(0, 8)      # R-TAIL-ADV: LQ +8
    assert settled.rename[0].start.sq == tx.SqPtr(0, 0, 0)   # R-TAIL-ADV: SQ unchanged

    # All store: LQ +0, SQ +8.
    lanes = [RenameLane(valid=1, fu_type=FU_STORE) for _ in range(tx.LANES)]
    expected = model.preview(tx.LqPtr(0, 8), tx.SqPtr(0, 0, 0), lanes)
    exchange = await env.offer_rename(lanes)
    assert exchange.preview == expected                      # R-RENAME-PTR: full-store prefix
    settled = (await env.idle(1))[0]
    assert settled.rename[0].start.lq == tx.LqPtr(0, 8)      # R-TAIL-ADV: LQ unchanged
    assert settled.rename[0].start.sq == tx.SqPtr(0, 0, 8)   # R-TAIL-ADV: SQ +8

    # Alternating lanes: LQ +4, SQ +4.
    lanes = _idle_rename()
    for index in range(4):
        lanes[index] = RenameLane(valid=1, fu_type=FU_LOAD)
        lanes[index + 4] = RenameLane(valid=1, fu_type=FU_STORE)
    assert model.load_count(lanes) == 4                      # R-CLASSIFY: mixed per-lane count
    assert model.store_count(lanes) == 4
    expected = model.preview(tx.LqPtr(0, 8), tx.SqPtr(0, 0, 8), lanes)
    exchange = await env.offer_rename(lanes)
    assert exchange.preview == expected                      # R-RENAME-PTR: mixed prefix
    settled = (await env.idle(1))[0]
    assert settled.rename[0].start.lq == tx.LqPtr(0, 12)     # R-TAIL-ADV: LQ +4
    assert settled.rename[0].start.sq == tx.SqPtr(0, 0, 12)  # R-TAIL-ADV: SQ +4

    report = env.finish()
    assert report["offered"] == report["accepted"] == report["forwarded"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-RPTR-LQ-PREFIX", "S-RPTR-NOALLOC")
async def test_api_rename_lq_prefix_and_noalloc(lsq_enq_ctrl__env):
    """S-RPTR-LQ-PREFIX / S-RPTR-NOALLOC: LQ prefix sum and zero-offset lanes (R-RENAME-PTR)."""
    env = lsq_enq_ctrl__env
    await env.reset()
    # A legal redirectPtr establishes a known LQ tail at (flag=0, value=37).
    await env.offer_rename(
        _idle_rename(),
        lq_redirect_ptr=tx.RedirectPtrLq(valid=1, flag=0, value=37))
    exposed = (await env.idle(1))[0]
    tail_lq = tx.LqPtr(0, 37)
    assert exposed.rename[0].start.lq == tail_lq             # R-TAIL-ADV: override visible next edge

    lanes = _idle_rename()
    lanes[0] = RenameLane(valid=1, fu_type=FU_LOAD)
    lanes[1] = RenameLane(valid=1, fu_type=0)                # valid but no allocation
    lanes[2] = RenameLane(valid=1, fu_type=FU_LOAD)
    lanes[3] = RenameLane(valid=0, fu_type=FU_LOAD)          # invalid: not in the prefix
    lanes[4] = RenameLane(valid=1, fu_type=0)
    lanes[5] = RenameLane(valid=1, fu_type=FU_LOAD)
    lanes[6] = RenameLane(valid=1, fu_type=0)
    lanes[7] = RenameLane(valid=1, fu_type=FU_LOAD)

    expected = model.preview(tail_lq, tx.SqPtr(0, 0, 0), lanes)
    exchange = await env.offer_rename(lanes)
    assert exchange.preview == expected                      # R-RENAME-PTR: full per-lane prefix
    # R-RENAME-PTR: lane1 has no load, so start==end but carries lane0's prefix.
    assert expected[1].start.lq == tx.LqPtr(0, 38)
    assert expected[1].start.lq == expected[1].end.lq
    # R-RENAME-PTR: invalid lane3 has zero own offset and keeps lane2's prefix.
    assert expected[3].start.lq == tx.LqPtr(0, 39)
    assert expected[3].start.lq == expected[3].end.lq

    settled = (await env.idle(1))[0]
    assert settled.rename[0].start.lq == tx.LqPtr(0, 41)     # R-TAIL-ADV: 37 + 4 valid loads

    report = env.finish()
    assert report["offered"] == report["accepted"] == report["forwarded"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-RPTR-LQ-WRAP", "S-TAIL-WRAP-LQ")
async def test_api_rename_lq_wrap(lsq_enq_ctrl__env):
    """S-RPTR-LQ-WRAP / S-TAIL-WRAP-LQ: 119->0 wrap flips the LQ flag (R-RENAME-PTR, R-TAIL-ADV)."""
    env = lsq_enq_ctrl__env
    await env.reset()
    await env.offer_rename(
        _idle_rename(),
        lq_redirect_ptr=tx.RedirectPtrLq(valid=1, flag=0, value=118))
    exposed = (await env.idle(1))[0]
    assert exposed.rename[0].start.lq == tx.LqPtr(0, 118)    # R-TAIL-ADV: known LQ tail

    lanes = [RenameLane(valid=1, fu_type=FU_LOAD)] + [RenameLane() for _ in range(tx.LANES - 1)]
    # 118 + 1 = 119: exact boundary, flag unchanged.
    exchange = await env.offer_rename(lanes)
    assert exchange.preview[0].end.lq == tx.LqPtr(0, 119)    # R-RENAME-PTR: exact boundary
    settled = (await env.idle(1))[0]
    assert settled.rename[0].start.lq == tx.LqPtr(0, 119)    # R-TAIL-ADV

    # 119 + 1 = 120 -> flag 1, value 0 (120-entry ring, not a 128 wrap).
    exchange = await env.offer_rename(lanes)
    assert exchange.preview[0].start.lq == tx.LqPtr(0, 119)  # R-RENAME-PTR: old tail
    assert exchange.preview[0].end.lq == tx.LqPtr(1, 0)      # R-RENAME-PTR: ring wrap
    settled = (await env.idle(1))[0]
    assert settled.rename[0].start.lq == tx.LqPtr(1, 0)      # R-TAIL-ADV: next-edge tail

    report = env.finish()
    assert report["offered"] == report["accepted"] == report["forwarded"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-RPTR-SQ-PREFIX", "S-RPTR-SQ-WRAP", "S-TAIL-WRAP-SQ")
async def test_api_rename_sq_prefix_and_wrap(lsq_enq_ctrl__env):
    """S-RPTR-SQ-PREFIX / S-RPTR-SQ-WRAP / S-TAIL-WRAP-SQ: 8-bit two-flag SQ arithmetic (R-RENAME-PTR, R-TAIL-ADV)."""
    env = lsq_enq_ctrl__env
    await env.reset()
    # Prefix from (first=0, second=0, value=58).
    await env.offer_rename(
        _idle_rename(),
        sq_redirect_ptr=tx.RedirectPtrSq(
            valid=1, first_flag=0, second_flag=0, value=58))
    exposed = (await env.idle(1))[0]
    assert exposed.rename[0].start.sq == tx.SqPtr(0, 0, 58)  # R-TAIL-ADV: known SQ tail

    lanes = _idle_rename()
    for index in (1, 3, 4, 6):
        lanes[index] = RenameLane(valid=1, fu_type=FU_STORE)
    expected = model.preview(tx.LqPtr(0, 0), tx.SqPtr(0, 0, 58), lanes)
    exchange = await env.offer_rename(lanes)
    assert exchange.preview == expected                      # R-RENAME-PTR: SQ prefix
    assert expected[2].start.sq == tx.SqPtr(0, 0, 59)        # R-RENAME-PTR: lane1 offset carried
    assert expected[2].start.sq == expected[2].end.sq        # R-RENAME-PTR: lane2 has no store
    settled = (await env.idle(1))[0]
    assert settled.rename[0].start.sq == tx.SqPtr(0, 0, 62)  # R-TAIL-ADV: 58 + 4 stores

    # 62 + 2 crosses value 63: second flag sets and value folds to 0.
    await env.offer_rename(
        _idle_rename(),
        sq_redirect_ptr=tx.RedirectPtrSq(
            valid=1, first_flag=0, second_flag=0, value=62))
    await env.idle(1)
    lanes = [RenameLane(valid=1, fu_type=FU_STORE),
             RenameLane(valid=1, fu_type=FU_STORE)] + _idle_rename()[2:]
    exchange = await env.offer_rename(lanes)
    assert exchange.preview[0].end.sq == tx.SqPtr(0, 0, 63)  # R-RENAME-PTR: first store 62->63
    assert exchange.preview[1].end.sq == tx.SqPtr(0, 1, 0)   # R-RENAME-PTR: 63->64 sets second
    settled = (await env.idle(1))[0]
    assert settled.rename[0].start.sq == tx.SqPtr(0, 1, 0)   # R-TAIL-ADV

    # {first=0, second=1, value=63} + 1 -> {first=1, second=0, value=0}.
    await env.offer_rename(
        _idle_rename(),
        sq_redirect_ptr=tx.RedirectPtrSq(
            valid=1, first_flag=0, second_flag=1, value=63))
    await env.idle(1)
    lanes = [RenameLane(valid=1, fu_type=FU_STORE)] + _idle_rename()[1:]
    exchange = await env.offer_rename(lanes)
    assert exchange.preview[0].end.sq == tx.SqPtr(1, 0, 0)   # R-RENAME-PTR: second->first carry
    settled = (await env.idle(1))[0]
    assert settled.rename[0].start.sq == tx.SqPtr(1, 0, 0)   # R-TAIL-ADV

    report = env.finish()
    assert report["offered"] == report["accepted"] == report["forwarded"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-RPTR-SAMECYCLE", "S-RACC-REDIRECTPTR")
async def test_api_rename_samecycle_override(lsq_enq_ctrl__env):
    """S-RPTR-SAMECYCLE / S-RACC-REDIRECTPTR: same-cycle preview ignores redirectPtr (R-RENAME-PTR, R-RENAME-ACCEPT)."""
    env = lsq_enq_ctrl__env
    await env.reset()
    await env.offer_rename(
        _idle_rename(),
        lq_redirect_ptr=tx.RedirectPtrLq(valid=1, flag=0, value=10),
        sq_redirect_ptr=tx.RedirectPtrSq(
            valid=1, first_flag=0, second_flag=0, value=5))
    await env.idle(1)

    lanes = _idle_rename()
    lanes[0] = RenameLane(valid=1, fu_type=FU_LOAD)
    # Same-cycle redirectPtr to LQ=0; the preview must still use the old tail (10).
    exchange = await env.offer_rename(
        lanes,
        lq_redirect_ptr=tx.RedirectPtrLq(valid=1, flag=0, value=0))
    expected = model.preview(tx.LqPtr(0, 10), tx.SqPtr(0, 0, 5), lanes)
    assert exchange.preview == expected                      # R-RENAME-PTR: same-cycle preview uses old tail
    assert exchange.preview[0].end.lq == tx.LqPtr(0, 11)     # R-RENAME-PTR: not the override value
    assert exchange.can_accept == 1                          # R-RENAME-ACCEPT: redirectPtr does not set state

    settled = (await env.idle(1))[0]
    assert settled.rename[0].start.lq == tx.LqPtr(0, 0)      # R-TAIL-ADV: override visible next edge
    assert settled.rename[0].start.sq == tx.SqPtr(0, 0, 5)   # R-TAIL-ADV: SQ tail unchanged

    report = env.finish()
    assert report["offered"] == report["accepted"] == report["forwarded"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-ENQ-TRUTH", "S-DCAN-BASE")
async def test_api_dispatch_truth_table(lsq_enq_ctrl__env):
    """S-ENQ-TRUTH / S-DCAN-BASE: per-lane do_enq truth table and registered enq (R-DISPATCH-ENQ)."""
    env = lsq_enq_ctrl__env
    await env.reset()
    quiet = await env.idle(2)
    # S-DCAN-BASE: non-full, state=0, no redirectUpdate -> registered readiness is 1.
    assert quiet[-1].dispatch_can_accept == 1                # R-DISPATCH-CANACCEPT

    lanes = _idle_dispatch()
    lanes[0] = DispatchLane(valid=1, iq_accept=1, need_alloc=1)  # accept
    lanes[1] = DispatchLane(valid=0, iq_accept=1, need_alloc=3)  # valid=0 blocks
    lanes[2] = DispatchLane(valid=1, iq_accept=0, need_alloc=2)  # iqAccept=0 blocks
    lanes[3] = DispatchLane(valid=1, iq_accept=1, need_alloc=0)  # needAlloc=0 blocks
    lanes[4] = DispatchLane(valid=1, iq_accept=1, need_alloc=3)  # accept
    lanes[5] = DispatchLane(valid=1, iq_accept=1, need_alloc=2)  # accept
    lanes[6] = DispatchLane(valid=1, iq_accept=0, need_alloc=0)  # paired block
    lanes[7] = DispatchLane(valid=1, iq_accept=1, need_alloc=1)  # accept

    expected_accept = tuple(
        index for index, lane in enumerate(lanes)
        if model.do_enq(lane, 0, 0))
    assert expected_accept == (0, 4, 5, 7)                   # R-DISPATCH-ENQ: do_enq truth table

    exchange = await env.offer_dispatch(lanes)
    assert exchange.offered_lanes == (0, 2, 3, 4, 5, 6, 7)   # R-DISPATCH-ENQ: valid lanes offered
    assert exchange.accepted_lanes == expected_accept        # R-DISPATCH-ENQ: registered accept set
    assert exchange.accept_ready in (0, 1)                   # R-DISPATCH-CANACCEPT: readiness only

    forwarded = await env.collect_forwarded()
    assert forwarded.forwarded_lanes == expected_accept      # R-ENQLSQ-FWD: next-edge response
    for index in expected_accept:
        assert forwarded.payloads[index] == lanes[index].payload()  # R-DISPATCH-ENQ: same-lane identity
    for index in range(tx.LANES):
        if index not in expected_accept:
            assert forwarded.lanes[index].valid == 0         # R-DISPATCH-ENQ: blocked lanes stay invalid

    report = env.finish()
    assert report["offered"] == 7                            # ledger
    assert report["accepted"] == report["forwarded"] == 4
    assert report["drained"] is True


@pytest.mark.api
@pytest.mark.scenario("S-ENQ-BLOCK", "S-ENQ-LANES")
async def test_api_dispatch_blocking_and_lanes(lsq_enq_ctrl__env):
    """S-ENQ-BLOCK / S-ENQ-LANES: block reasons and lane independence (R-DISPATCH-ENQ)."""
    env = lsq_enq_ctrl__env
    await env.reset()
    await env.idle(2)

    # All eight lanes accept independently.
    lanes = [DispatchLane(valid=1, iq_accept=1, need_alloc=(index % 3) + 1)
             for index in range(tx.LANES)]
    exchange = await env.offer_dispatch(lanes)
    assert exchange.accepted_lanes == tuple(range(tx.LANES))  # R-DISPATCH-ENQ: no cross-lane arbitration
    forwarded = await env.collect_forwarded()
    assert forwarded.forwarded_lanes == tuple(range(tx.LANES))  # R-ENQLSQ-FWD: all 8 forwarded
    assert tuple(forwarded.need_alloc[index] for index in range(tx.LANES)) ==         tuple(lane.need_alloc for lane in lanes)             # R-ENQLSQ-FWD: per-lane needAlloc

    # Mixed lanes: lane0/3/7 accept; every other lane is blocked by a distinct reason.
    lanes = _idle_dispatch()
    lanes[0] = DispatchLane(valid=1, iq_accept=1, need_alloc=1)
    lanes[1] = DispatchLane(valid=0, iq_accept=1, need_alloc=1)  # valid=0
    lanes[2] = DispatchLane(valid=1, iq_accept=0, need_alloc=1)  # iqAccept=0
    lanes[3] = DispatchLane(valid=1, iq_accept=1, need_alloc=2)
    lanes[4] = DispatchLane(valid=1, iq_accept=0, need_alloc=0)  # paired block
    lanes[5] = DispatchLane(valid=0, iq_accept=0, need_alloc=0)  # paired block
    lanes[6] = DispatchLane(valid=1, iq_accept=1, need_alloc=0)  # needAlloc=0
    lanes[7] = DispatchLane(valid=1, iq_accept=1, need_alloc=3)
    expected = tuple(
        index for index, lane in enumerate(lanes)
        if model.do_enq(lane, 0, 0))
    assert expected == (0, 3, 7)                             # R-DISPATCH-ENQ: independent per-lane accept
    exchange = await env.offer_dispatch(lanes)
    assert exchange.accepted_lanes == expected
    forwarded = await env.collect_forwarded()
    assert forwarded.forwarded_lanes == expected             # R-ENQLSQ-FWD: only accepted lanes valid

    # All blocked: no lane is accepted or forwarded.
    lanes = [DispatchLane(valid=1, iq_accept=0, need_alloc=0)
             for _ in range(tx.LANES)]
    exchange = await env.offer_dispatch(lanes)
    assert exchange.accepted_lanes == ()                     # R-DISPATCH-ENQ: all blocked
    forwarded = await env.collect_forwarded()
    assert forwarded.forwarded_lanes == ()                   # R-ENQLSQ-FWD: nothing forwarded

    report = env.finish()
    assert report["offered"] == 8 + 6 + 8                    # ledger: valid lanes over three drives
    assert report["accepted"] == report["forwarded"] == 8 + 3 + 0


@pytest.mark.api
@pytest.mark.scenario("S-FWD-NEEDALLOC", "S-FWD-PAYLOAD")
async def test_api_forwarded_needalloc_and_payload(lsq_enq_ctrl__env):
    """S-FWD-NEEDALLOC / S-FWD-PAYLOAD: one-edge needAlloc pass-through and per-lane payload identity."""
    env = lsq_enq_ctrl__env
    await env.reset()
    await env.idle(2)

    lanes = _idle_dispatch()
    # needAlloc 0..3 on every lane, with accepted and blocked examples for each value.
    lanes[0] = DispatchLane(valid=1, iq_accept=1, need_alloc=0,
                            rob_idx_flag=1, rob_idx_value=0x10, rob_idx_is_former=1,
                            sq_idx_first_flag=0, sq_idx_second_flag=0, sq_idx_value=1,
                            lq_idx_flag=0, lq_idx_value=2)
    lanes[1] = DispatchLane(valid=1, iq_accept=1, need_alloc=1,
                            rob_idx_flag=0, rob_idx_value=0x21, rob_idx_is_former=0,
                            sq_idx_first_flag=1, sq_idx_second_flag=0, sq_idx_value=3,
                            lq_idx_flag=1, lq_idx_value=4)
    lanes[2] = DispatchLane(valid=1, iq_accept=0, need_alloc=2,
                            rob_idx_flag=1, rob_idx_value=0x32, rob_idx_is_former=0,
                            sq_idx_first_flag=0, sq_idx_second_flag=1, sq_idx_value=5,
                            lq_idx_flag=0, lq_idx_value=6)
    lanes[3] = DispatchLane(valid=1, iq_accept=0, need_alloc=3,
                            rob_idx_flag=0, rob_idx_value=0x43, rob_idx_is_former=1,
                            sq_idx_first_flag=1, sq_idx_second_flag=1, sq_idx_value=7,
                            lq_idx_flag=1, lq_idx_value=8)
    lanes[4] = DispatchLane(valid=1, iq_accept=1, need_alloc=0,
                            rob_idx_flag=1, rob_idx_value=0x54, rob_idx_is_former=1,
                            sq_idx_first_flag=0, sq_idx_second_flag=0, sq_idx_value=9,
                            lq_idx_flag=0, lq_idx_value=10)
    lanes[5] = DispatchLane(valid=0, iq_accept=1, need_alloc=1,
                            rob_idx_flag=0, rob_idx_value=0x65, rob_idx_is_former=0,
                            sq_idx_first_flag=1, sq_idx_second_flag=0, sq_idx_value=11,
                            lq_idx_flag=1, lq_idx_value=12)
    lanes[6] = DispatchLane(valid=1, iq_accept=1, need_alloc=2,
                            rob_idx_flag=1, rob_idx_value=0x76, rob_idx_is_former=0,
                            sq_idx_first_flag=0, sq_idx_second_flag=1, sq_idx_value=13,
                            lq_idx_flag=0, lq_idx_value=14)
    lanes[7] = DispatchLane(valid=1, iq_accept=1, need_alloc=3,
                            rob_idx_flag=0, rob_idx_value=0x87, rob_idx_is_former=1,
                            sq_idx_first_flag=1, sq_idx_second_flag=1, sq_idx_value=15,
                            lq_idx_flag=1, lq_idx_value=16)

    expected = tuple(
        index for index, lane in enumerate(lanes)
        if model.do_enq(lane, 0, 0))
    assert expected == (1, 6, 7)                             # R-DISPATCH-ENQ: needAlloc 0 blocks

    exchange = await env.offer_dispatch(lanes)
    assert exchange.accepted_lanes == expected
    forwarded = await env.collect_forwarded()

    # R-ENQLSQ-FWD: needAlloc is an unconditional one-edge pass-through on every lane.
    assert tuple(forwarded.need_alloc[index] for index in range(tx.LANES)) ==         tuple(lane.need_alloc for lane in lanes)
    assert forwarded.forwarded_lanes == expected             # R-ENQLSQ-FWD: only accepted lanes valid
    for index in expected:
        assert forwarded.payloads[index] == lanes[index].payload()  # R-DISPATCH-ENQ: per-field identity

    report = env.finish()
    assert report["offered"] == sum(1 for lane in lanes if lane.valid)
    assert report["accepted"] == report["forwarded"] == len(expected)


@pytest.mark.api
@pytest.mark.scenario("S-HEAD-COUNT", "S-HEAD-PHASE")
async def test_api_head_phase_and_count(lsq_enq_ctrl__env):
    """S-HEAD-COUNT / S-HEAD-PHASE: deq is registered before it moves the head (R-HEAD-ADV)."""
    env = lsq_enq_ctrl__env
    baseline = await env.reset()
    assert baseline.to_dispatch.lq == tx.LqPtr(0, 0)         # R-RESET / R-HEAD-ADV
    assert baseline.to_dispatch.sq == tx.SqPtr(0, 0, 0)

    first = await env.step(tx.CycleDrive(lq_deq_valid=1, lq_deq_bits=1))
    assert first.to_dispatch.lq == tx.LqPtr(0, 0)            # R-HEAD-ADV: same edge uses old head
    second = await env.step(tx.CycleDrive())
    assert second.to_dispatch.lq == tx.LqPtr(0, 0)           # R-HEAD-ADV: deq only in count register
    third = await env.step(tx.CycleDrive())
    assert third.to_dispatch.lq == tx.LqPtr(0, 1)            # R-HEAD-ADV: head advances 2 edges later

    # SQ deq follows the same two-edge phase with a 2-bit count.
    sq_first = await env.step(tx.CycleDrive(sq_deq_valid=1, sq_deq_bits=3))
    assert sq_first.to_dispatch.sq == tx.SqPtr(0, 0, 0)      # R-HEAD-ADV
    sq_second = await env.step(tx.CycleDrive())
    assert sq_second.to_dispatch.sq == tx.SqPtr(0, 0, 0)     # R-HEAD-ADV
    sq_third = await env.step(tx.CycleDrive())
    assert sq_third.to_dispatch.sq == tx.SqPtr(0, 0, 3)      # R-HEAD-ADV

    # valid=0 with nonzero bits is a zero count.
    invalid = await env.step(tx.CycleDrive(lq_deq_valid=0, lq_deq_bits=15))
    assert invalid.to_dispatch.lq == tx.LqPtr(0, 1)          # R-HEAD-ADV: invalid count = 0
    after_invalid = await env.step(tx.CycleDrive())
    assert after_invalid.to_dispatch.lq == tx.LqPtr(0, 1)    # R-HEAD-ADV: no spurious advance

    report = env.finish()
    assert report["offered"] == report["accepted"] == report["forwarded"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-REC-PTR", "S-RACC-REDIRECTPTR")
async def test_api_redirectptr_override_and_pulse(lsq_enq_ctrl__env):
    """S-REC-PTR / S-RACC-REDIRECTPTR: redirectPtr overrides a tail and pulses recoverStall one edge (R-REDIRECT-RECOVER, R-RENAME-ACCEPT)."""
    env = lsq_enq_ctrl__env
    await env.reset()
    await env.idle(2)

    # LQ-only override.
    await env.offer_rename(
        _idle_rename(),
        lq_redirect_ptr=tx.RedirectPtrLq(valid=1, flag=0, value=7))
    pulse = (await env.idle(1))[0]
    assert pulse.rename[0].start.lq == tx.LqPtr(0, 7)        # R-REDIRECT-RECOVER: tail override
    assert pulse.can_accept == 1                             # R-RENAME-ACCEPT: redirectPtr does not set state
    assert pulse.dispatch_recover_stall == 1                 # R-REDIRECT-RECOVER: one-edge pulse
    clear = (await env.idle(1))[0]
    assert clear.dispatch_recover_stall == 0                 # R-REDIRECT-RECOVER: not a persistent window
    assert clear.rename[0].start.lq == tx.LqPtr(0, 7)

    # SQ-only override.
    await env.offer_rename(
        _idle_rename(),
        sq_redirect_ptr=tx.RedirectPtrSq(
            valid=1, first_flag=0, second_flag=1, value=9))
    pulse = (await env.idle(1))[0]
    assert pulse.rename[0].start.sq == tx.SqPtr(0, 1, 9)     # R-REDIRECT-RECOVER: SQ tail override
    assert pulse.dispatch_recover_stall == 1                 # R-REDIRECT-RECOVER: one-edge pulse
    clear = (await env.idle(1))[0]
    assert clear.dispatch_recover_stall == 0
    assert clear.rename[0].start.sq == tx.SqPtr(0, 1, 9)

    report = env.finish()
    assert report["offered"] == report["accepted"] == report["forwarded"] == 0
