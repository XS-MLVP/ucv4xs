"""Arbiter cases from docs/spec/verification/arbiter.md.

Live cases use the registered transaction environment and one clockless settled
all-channel sample per complete, in-width two-state input frame. Payloads and
histories characterize this leaf under provisional ENV-001/002/004. The
production CHI, stability, service, interface and sign-off questions stay open.
"""

from itertools import combinations

import pytest

from suites.cache.l2.testbenches.arbiter.coverage import ArbiterCoverage, FieldProbe, SettledObservation
from suites.cache.l2.testbenches.arbiter.checker import ArbiterChecker
from suites.cache.l2.testbenches.arbiter.transactions import FIELD_INDEX, FIELD_WIDTHS, LANES, InputFrame, SampleKind, Transfer


# Distinct full-width port signatures. These are leaf bit patterns under ENV-003.
PAYLOADS = tuple(
    (0x400 + lane, 0x800 + lane, lane % 4, (lane + 1) % 4,
     (lane + 2) % 4, lane % 2, (1 << (16 + lane)) | lane,
     (1 << (240 + lane)) | lane, (1 << (16 + lane)) | (lane << 8), lane)
    for lane in LANES
)
IDLE_B = (0x123, 0x456, 0, 1, 2, 0, 0x10000007, (1 << 254) | 0x55, 0x50000009, 4)


def replace_lane(payloads, lane, payload):
    return payloads[:lane] + (payload,) + payloads[lane + 1:]


def set_field(payload, field, value):
    index = FIELD_INDEX[field]
    return payload[:index] + (value,) + payload[index + 1:]


def lane_mask(lanes):
    return sum(1 << lane for lane in lanes)


def check_pins(checked, frame, winner, *, uid=None, ready_mask=None):
    """Use the authored winner and compare both predicates on the same record."""
    obs = checked.observation
    raw_lane = 15 if winner is None else winner
    if ready_mask is None:
        ready_mask = (1 << (raw_lane + 1)) - 1 if frame.ready else 0
    eligible = winner is not None and frame.ready == 1
    context = f"sample {obs.sequence}, mask=0x{frame.valid_mask:04x}, ready={frame.ready}"
    assert obs.settled and (obs.valid_mask, obs.ready, obs.lane_payloads) == (
        frame.valid_mask, frame.ready, frame.lane_payloads,
    ), context
    actual = (obs.ingress_ready_mask, obs.out_valid, obs.out_payload,
              obs.valid_mask & obs.ingress_ready_mask, bool(obs.out_valid and obs.ready),
              checked.accepted_uid)
    expected = (ready_mask, int(winner is not None), frame.lane_payloads[raw_lane],
                1 << winner if eligible else 0, eligible, uid)
    assert actual == expected, context
    return actual


async def snapshot(arbiter, frame, winner, *, ready_mask=None, kind=SampleKind.SNAPSHOT):
    checked = await arbiter.evaluate(frame, kind=kind)
    check_pins(checked, frame, winner, ready_mask=ready_mask)
    return checked


async def history_sample(arbiter, offers, ready, winner, *, series=0, payloads=PAYLOADS,
                         probe=None):
    frame = InputFrame(lane_mask(offers), ready, payloads)
    checked = await arbiter.evaluate(frame, kind=SampleKind.HISTORY, offers=offers,
                                     series=series, field_probe=probe)
    uid = offers[winner] if ready and winner is not None else None
    check_pins(checked, frame, winner, uid=uid)
    return checked


async def idle_tail(arbiter, *, series, payloads=PAYLOADS):
    for _ in range(2):
        await history_sample(arbiter, {}, 1, None, series=series, payloads=payloads)


async def drain(arbiter, offers, *, series, payloads=PAYLOADS, first_probe=None):
    """Follow the authored lane order and retire only after the checked handoff."""
    pending = dict(offers)
    for lane in sorted(offers):
        await history_sample(arbiter, pending, 1, lane, series=series, payloads=payloads,
                             probe=first_probe)
        del pending[lane]
        first_probe = None


async def stall_and_drain(arbiter, lanes, *, series, payloads=PAYLOADS, probe=None):
    offers = {lane: f"{series}/{lane}" for lane in lanes}
    await history_sample(arbiter, offers, 0, min(lanes), series=series, payloads=payloads,
                         probe=probe)
    await drain(arbiter, offers, series=series, payloads=payloads, first_probe=probe)
    await idle_tail(arbiter, series=series, payloads=payloads)


async def stalled_arrival(arbiter, old, new, *, series):
    offers = {old: f"{series}/old"}
    await history_sample(arbiter, offers, 0, old, series=series)
    offers[new] = f"{series}/new"
    await history_sample(arbiter, offers, 0, min(old, new), series=series)
    await drain(arbiter, offers, series=series)
    await idle_tail(arbiter, series=series)


def contention_sets():
    pairs = list(combinations(LANES, 2))
    higher_counts = [tuple(range(lowest, lowest + count))
                     for count in range(3, 17) for lowest in range(17 - count)]
    return pairs + higher_counts


def payload_trials():
    """Vary one field at a time, including both alternating phases and every bit."""
    for lane in LANES:
        for field, width in FIELD_WIDTHS:
            ones = (1 << width) - 1
            alternating = sum(1 << bit for bit in range(0, width, 2))
            patterns = [("zero", 0), ("one", ones), ("alternating", alternating),
                        ("alternating", ones ^ alternating)]
            patterns.extend(("walking_bit", 1 << bit) for bit in range(width))
            for mode, value in patterns:
                yield lane, field, value, FieldProbe(field, mode)
        # The walking/alternating modes alone do not enumerate all poison values.
        for value in range(16):
            yield lane, "poison", value, None


@pytest.mark.scenario("S-SINGLE")
async def test_singleton_stall_and_release_lanes_0_to_14(arbiter_env):
    """S-SINGLE: Complete the singleton matrix beside the signed lane-15 case.

    Stimulus and sampling: For each lane 0 through 14, start from empty and
    assign distinguishing DAT to all lanes. Hold the sole valid UID and its
    full DAT for one ready-low and one ready-high settled history sample.
    Independent expected: The offered lane supplies valid and the full tuple
    on both samples. P-SELECT/P-HANDSHAKE predict zero readies and accepts at
    stall, then the inclusive ready prefix and exactly one shared accept for
    that lane and UID.
    Completion: Compare all ready bits, raw DAT and both predicates on each
    sample. Retire the UID once, check two ready-high idle samples, and finish
    within four samples per lane.
    """
    async with arbiter_env(sample_budget=60) as arbiter:
        for lane in range(15):
            await stall_and_drain(arbiter, (lane,), series=lane)
    print("S-SINGLE: lanes 0..14 stalled and accepted exactly once, with two idle samples each")


@pytest.mark.scenario("S-CONTEND")
async def test_contended_offers_drain_in_lane_order(arbiter_env):
    """S-CONTEND: Compare stalled selection and finite drain for each mask.

    Stimulus and sampling: Start empty with distinct DAT and UIDs for all 120
    pairs, the full mask, and a witness for every other feasible contention
    count/minimum cell with at least two lanes. Take one settled stall, then
    drive ready high with no arrivals. Hold each offer until its own accept.
    Independent expected: Sort the input lane set. P-SELECT/P-HANDSHAKE and
    the fixed 0-versus-15 control predict first visibility at the minimum,
    unchanged full DAT when only ready changes, then the exact prefix
    readies, full DAT and shared accept for each lane and UID in order.
    Completion: For each mask check a stall with no accepts, then N checked
    handoffs and two ready-high idle samples. Finish with each of the N
    authored UIDs delivered exactly once.
    """
    masks = contention_sets()
    assert len(masks) == len({lane_mask(lanes) for lanes in masks}) == 225
    async with arbiter_env(sample_budget=sum(len(lanes) + 3 for lanes in masks)) as arbiter:
        for series, lanes in enumerate(masks):
            await stall_and_drain(arbiter, lanes, series=series)
    print("S-CONTEND: 120 pairs, 104 wider feasible cells and the full mask drained")


@pytest.mark.scenario("S-READY-PREFIX")
async def test_ready_prefix_and_eligibility_controls(arbiter_env):
    """S-READY-PREFIX: Check each ready bit and both eligibility predicates.

    Stimulus and sampling: Drive independent fully assigned snapshots for
    empty, {15}, {0,15}, and a middle winner with a higher-index competitor.
    Sample ready low and high for each while keeping mask and DAT fixed.
    Independent expected: Use the P-HANDSHAKE hand-entered vectors. Ready
    low gives all zero. At ready high expect all ones for empty and {15},
    bit 0 for {0,15}, and the inclusive prefix for the middle winner.
    The empty and singleton-15 cases have identical ready-high vectors but
    differ in both accept predicates. Compare valid and the full authored
    lane tuple, using current lane 15 for empty.
    Completion: Check all bits and both eligibility predicates in all eight
    snapshots. These probes issue no UIDs.
    """
    controls = ((0x0000, None, 0xFFFF), (0x8000, 15, 0xFFFF),
                (0x8001, 0, 0x0001), (0x8080, 7, 0x00FF))
    async with arbiter_env(sample_budget=8) as arbiter:
        for mask, winner, high_ready in controls:
            await snapshot(arbiter, InputFrame(mask, 0, PAYLOADS), winner, ready_mask=0)
            await snapshot(arbiter, InputFrame(mask, 1, PAYLOADS), winner, ready_mask=high_ready)


@pytest.mark.scenario("S-MASK-SWEEP")
@pytest.mark.parametrize("start", [
    pytest.param(0x0000, id="0000-7fff"),
    pytest.param(0x8000, id="8000-ffff"),
])
async def test_all_masks_and_ready_values(arbiter_env, start):
    """S-MASK-SWEEP: Check the exhaustive settled eligibility domain.

    Stimulus and sampling: Assign distinguishing full DAT to all 16 lanes.
    In mask-sweep mode sample each of the 65,536 masks once at each ready
    value. Capture all ingress and egress signals together after settling.
    Independent expected: Derive the minimum offered lane and inclusive
    ready prefix from the input set under P-SELECT/P-HANDSHAKE, cross-checked
    by the fixed S-READY-PREFIX controls. A valid ready-high mask has exactly
    that eligible lane and egress event. Other inputs have no eligible lane
    or egress event. Independently compare valid and all raw fields of the
    winning tuple at either ready value, or lane 15 when empty.
    Completion: Compare all 131,072 mask/ready samples exactly once. No
    history transfers, UID ledger or transaction-accept credit arise here.
    """
    # Toffee caps same-tick combinational rounds. Each contiguous half uses
    # its own native instance and one environment without clock/reset edges.
    mask_count = 1 << 15
    async with arbiter_env(sample_budget=2 * mask_count) as arbiter:
        for mask in range(start, start + mask_count):
            winner = next((lane for lane in LANES if mask & (1 << lane)), None)
            for ready in (0, 1):
                frame = InputFrame(mask, ready, PAYLOADS)
                checked = await snapshot(arbiter, frame, winner, kind=SampleKind.MASK_SWEEP)
                assert checked.observation.sequence == 2 * (mask - start) + ready
    print(f"S-MASK-SWEEP 0x{start:04x}..0x{start + mask_count - 1:04x}: "
          f"{2 * mask_count} settled comparisons, eligibility only")


@pytest.mark.scenario("S-PAYLOAD")
async def test_full_width_forwarding_and_sideband_crosses(arbiter_env):
    """S-PAYLOAD: Compare the full winning tuple through stall and release.

    Stimulus and sampling: For each winner drive the required field modes
    (zero, one, alternating and walking bit) and the sideband/ready cross.
    Enumerate respErr 0..3, poison 0..15 and zero, one and walking dataCheck.
    Exercise upper bits, disabled bytes with nonzero data, and distinguishable
    higher-index contenders. Sample once with ready low and once with ready
    high while all offers hold, then stop arrivals and drain.
    Independent expected: P-FORWARD and the authored winner tuple predict
    all 354 bits at both samples, including data under disabled bytes.
    Compare masks and both accept predicates against the input set and
    scheduled UID. Sideband expectations cover raw forwarding.
    Completion: Reconcile the required winner/field/mode and
    winner/sideband/ready witnesses. Check one stall, N exact shared accepts
    for N issued UIDs, and two ready-high idle samples per history.
    """
    trials = tuple(payload_trials())
    budget = sum(4 if lane == 15 else 5 for lane, _, _, _ in trials)
    async with arbiter_env(sample_budget=budget) as arbiter:
        for series, (lane, field, value, probe) in enumerate(trials):
            payload = set_field(PAYLOADS[lane], field, value)
            payloads = replace_lane(PAYLOADS, lane, payload)
            lanes = (lane,) if lane == 15 else (lane, 15)
            await stall_and_drain(arbiter, lanes, series=series, payloads=payloads, probe=probe)
    print(f"S-PAYLOAD: {len(trials)} field/sideband histories, {budget} samples")


@pytest.mark.scenario("S-IDLE")
async def test_current_lane15_raw_bits_on_idle(arbiter_env):
    """S-IDLE: Check raw idle forwarding at both ready values.

    Stimulus and sampling: Drive no valid lanes and assign distinct known
    DAT everywhere. At each ready value change invalid lane 15 between
    two full nonzero tuples differing in all ten fields, including traceTag.
    Take one settled idle sample per assignment.
    Independent expected: The P-EMPTY literal control predicts valid low,
    16 ready bits equal to downstream ready, no accept on either side and
    all raw bits from current lane 15. Distinct previous and other-lane
    values distinguish zero, stale and wrong-lane behavior.
    Completion: Compare both patterns at both ready values with zero UID
    activity. Check the consecutive ready-high idle pair.
    """
    assert all(a != b for a, b in zip(PAYLOADS[15], IDLE_B, strict=True))
    changed = replace_lane(PAYLOADS, 15, IDLE_B)
    async with arbiter_env(sample_budget=4) as arbiter:
        for ready in (0, 1):
            for payloads in (PAYLOADS, changed):
                await history_sample(arbiter, {}, ready, None, series=ready, payloads=payloads)


@pytest.mark.scenario("S-TRANSITION")
@pytest.mark.parametrize("entry_ready,return_ready", [
    pytest.param(0, 0, id="entry-low-return-low"),
    pytest.param(0, 1, id="entry-low-return-high"),
    pytest.param(1, 0, id="entry-high-return-low"),
    pytest.param(1, 1, id="entry-high-return-high"),
])
async def test_empty_to_offer_and_return_to_empty(arbiter_env, entry_ready, return_ready):
    """S-TRANSITION: Check both directions at both empty-side ready values.

    Stimulus and sampling: Start with fully assigned idle, then issue one
    fresh non-15 UID and sample its ready-high accept. Retire the UID, update
    the invalid lane-15 tuple, and sample the immediate return to zero valids.
    Exercise both ready values at each empty endpoint in separate histories.
    Independent expected: Use the authored schedule and P-EMPTY/P-SELECT/
    P-HANDSHAKE. Each empty sample has current lane-15 bits, no accepts and
    readies matching downstream ready. The adjacent valid sample has the
    prefix readies and full fresh DAT at first settlement, with one shared
    accept for that UID and no replay after it retires.
    Completion: Check all four empty-ready/direction cells and the sole
    delivery per history. Finish with two ready-high idle samples. Count a
    ready-high return as the first tail sample and add two after a low return.
    """
    fresh = replace_lane(PAYLOADS, 7, set_field(PAYLOADS[7], "data", (1 << 255) | 0xA7))
    returned = replace_lane(fresh, 15, IDLE_B)
    async with arbiter_env(sample_budget=5 - return_ready) as arbiter:
        await history_sample(arbiter, {}, entry_ready, None)
        await history_sample(arbiter, {7: "transition"}, 1, 7, payloads=fresh)
        await history_sample(arbiter, {}, return_ready, None, payloads=returned)
        for _ in range(2 - return_ready):
            await history_sample(arbiter, {}, 1, None, payloads=returned)


@pytest.mark.scenario("S-PREEMPT")
async def test_higher_priority_arrival_during_stall(arbiter_env):
    """S-PREEMPT: Compare all 120 ordered higher-priority arrival pairs.

    Stimulus and sampling: Offer old lane j on the first ready-low settled
    sample. Add a distinguishable UID at lane i < j for the second while j
    holds valid and all fields. Then assert ready with no new arrivals.
    Independent expected: P-SELECT/P-FORWARD and the fixed 15-then-0 trace
    predict full output DAT from j then i, valid high, and no readies or
    accepts on either stall. The two drain samples deliver i then j,
    each with its authored tuple, prefix readies and both accept predicates.
    Completion: For each pair compare both stalled samples, both releases and
    two ready-high idle samples. Finish with both UIDs delivered once. The
    stalls witness the ordered preemption bin and release is checked separately.
    """
    pairs = tuple(combinations(LANES, 2))
    assert len(pairs) == 120
    async with arbiter_env(sample_budget=6 * len(pairs)) as arbiter:
        for series, (new, old) in enumerate(pairs):
            await stalled_arrival(arbiter, old, new, series=series)
    print("S-PREEMPT: all 120 stalled arrival pairs and their ordered drains")


@pytest.mark.scenario("S-NONPREEMPT")
async def test_lower_priority_arrival_during_stall(arbiter_env):
    """S-NONPREEMPT: Reverse the boundary pair as a preemption control.

    Stimulus and sampling: Offer lane 0 first and add lane 15 on the next
    ready-low settled sample with distinct full DAT and a new UID. Hold lane
    0 through both stalls, then raise ready with no new offers.
    Independent expected: The fixed reversed-arrival trace predicts lane 0
    valid and its full tuple throughout both stalls with zero readies and
    accepts. Check exact prefix readies and shared handoffs for the old
    lane-0 UID and then the new lane-15 UID. The later arrival alone does
    not change priority or witness an ordered-preemption bin.
    Completion: Compare both stalls, both once-only UID deliveries and two
    ready-high idle samples, then finish.
    """
    async with arbiter_env(sample_budget=6) as arbiter:
        await stalled_arrival(arbiter, 0, 15, series=0)


@pytest.mark.scenario("S-REPLENISH")
@pytest.mark.parametrize("replenishments", [pytest.param(1, id="K1"), pytest.param(4, id="K4")])
async def test_finite_replenishment_defers_lane15(arbiter_env, replenishments):
    """S-REPLENISH: Check bounded deferral followed by immediate service.

    Stimulus and sampling: In separate K=1 and K=4 histories hold one
    lane-15 UID and supply K lane-0 offers, one per ready-high settled sample.
    Retire each accepted lane-0 UID before offering the next, with repeated
    txnID and distinguishing full DAT. Stop arrivals after the Kth offer.
    Independent expected: The input schedule and CK-SERVICE-PROBE predict
    exactly the K lane-0 UIDs in order, each with their authored DAT and
    prefix readies. The held lane-15 UID transfers on the first sample
    without a lane-0 offer. This is a finite characterization schedule.
    Completion: Compare both accept predicates and the full DAT for K+1
    once-only deliveries, then finish after two ready-high idle samples.
    """
    held = {15: "service-lane-15"}
    async with arbiter_env(sample_budget=replenishments + 3) as arbiter:
        for ordinal in range(replenishments):
            data = PAYLOADS[0][FIELD_INDEX["data"]] ^ ordinal
            current = replace_lane(PAYLOADS, 0, set_field(PAYLOADS[0], "data", data))
            await history_sample(arbiter, {**held, 0: f"replenishment/{ordinal}"}, 1, 0,
                                 payloads=current)
        first_without_competitor = await history_sample(arbiter, held, 1, 15)
        assert first_without_competitor.observation.sequence == replenishments
        await idle_tail(arbiter, series=0)


@pytest.mark.scenario("S-SERVICE-CONTROL")
async def test_lane15_service_without_replenishment(arbiter_env):
    """S-SERVICE-CONTROL: Remove the competing stream from the paired case.

    Stimulus and sampling: Reuse the held lane-15 DAT and known invalid
    lane fields from S-REPLENISH, keep lane 0 invalid and ready high, and
    observe the first fully assigned settled offer.
    Independent expected: The fixed P-HANDSHAKE/CK-SERVICE-PROBE control
    predicts valid, lane-15 full DAT, all 16 readies and one shared accept
    for the only UID at first settlement.
    Completion: Retire that UID once and check two ready-high idle samples
    with no extra handoffs before finish.
    """
    async with arbiter_env(sample_budget=3) as arbiter:
        first = await history_sample(arbiter, {15: "service-lane-15"}, 1, 15)
        assert first.observation.sequence == 0
        await idle_tail(arbiter, series=0)


@pytest.mark.scenario("S-HISTORY")
@pytest.mark.parametrize("current_lane,ready", [
    pytest.param(None, 0, id="empty-ready-low"),
    pytest.param(None, 1, id="empty-ready-high"),
    pytest.param(7, 0, id="fresh-ready-low"),
    pytest.param(7, 1, id="fresh-ready-high"),
])
async def test_same_current_frame_after_distinct_histories(arbiter_env, current_lane, ready):
    """S-HISTORY: Compare current inputs after two distinct completed prefixes.

    Stimulus and sampling: Compare a first fully driven evaluation with a
    prefix draining lane 0 immediately and one draining lane 15 after a
    ready-low stall. End each prefix with two ready-high idles. At each
    comparison point apply identical full frames for empty and fresh lane-7
    DAT at both ready values. Separately change only the valid lane's DAT in
    independent snapshots.
    Independent expected: P-EMPTY/CK-CAPACITY and current-input equality
    predict identical all-pin responses for the same full frame, current
    lane-15 raw bits when empty, and the current lane-7 tuple on its first
    settlement. Both predicates accept only on ready high, with no earlier
    UID or payload replay. Snapshots track the new tuple with all other
    inputs unchanged.
    Completion: Compare every equal-frame case and each changed-DAT probe.
    Each prefix and fresh history checks its one shared UID handoff and two
    ready-high idle samples. Hold any fresh stalled UID through release.
    """
    current_payloads = replace_lane(PAYLOADS, 15, IDLE_B)
    comparison = None
    current_samples = 3 + (1 - ready) if current_lane is not None else 1
    async with arbiter_env(sample_budget=7 + 3 * current_samples + 2) as arbiter:
        for series, prefix in enumerate((None, 0, 15)):
            if prefix == 0:
                await drain(arbiter, {0: "prefix-0"}, series=series)
                await idle_tail(arbiter, series=series)
            elif prefix == 15:
                await stall_and_drain(arbiter, (15,), series=series)
            offers = {} if current_lane is None else {current_lane: f"current/{series}"}
            result = await history_sample(arbiter, offers, ready, current_lane,
                                          series=series, payloads=current_payloads)
            obs = result.observation
            pins = (obs.valid_mask, obs.ready, obs.lane_payloads, obs.ingress_ready_mask,
                    obs.out_valid, obs.out_payload)
            if comparison is None:
                comparison = pins
            assert pins == comparison, f"current frame after prefix {prefix}"
            if offers:
                if not ready:
                    await drain(arbiter, offers, series=series, payloads=current_payloads)
                await idle_tail(arbiter, series=series, payloads=current_payloads)
        if current_lane is None:
            await idle_tail(arbiter, series=2, payloads=current_payloads)


@pytest.mark.scenario("S-HISTORY")
async def test_current_dat_change_in_independent_snapshots(arbiter_env):
    """Only the valid lane's DAT changes in each pair of independent probes."""
    changed = replace_lane(PAYLOADS, 7, IDLE_B)
    async with arbiter_env(sample_budget=4) as arbiter:
        for ready in (0, 1):
            old = await snapshot(arbiter, InputFrame(1 << 7, ready, PAYLOADS), 7)
            new = await snapshot(arbiter, InputFrame(1 << 7, ready, changed), 7)
            assert old.observation.out_payload != new.observation.out_payload


@pytest.mark.scenario("S-ENV-HOLD")
async def test_lane7_holds_through_two_stalls_and_completes(arbiter_env):
    """S-ENV-HOLD follows a legal five-sample history on the native DUT.

    Drive only lane 7 valid and keep its UID and all ten marked DAT fields
    fixed through two ready-low stalls and one ready-high release. Drive
    every invalid lane with known bits, including a distinct lane-15 tuple.
    Use one HISTORY evaluation per sample and compare the settled valid mask,
    consumer ready and all sixteen full input tuples with the authored frame.

    The two stalls each show valid=1, full lane-7 DAT, ready mask 0x0000,
    and zero ingress and egress accepts. Release still shows the same DAT
    with ready mask 0x00FF. Require only lane 7 to accept at the same settled
    sample as the egress accept, with exactly one consumer entry for its UID.
    Derive these expectations from the authored offer and ready schedule
    under ENV-001/002/004 and the inferred leaf policy.

    Retire the offer after release. Check two ready-high idle samples with
    mask 0xFFFF on ingress ready, valid=0, current raw lane-15 DAT and zero
    accepts. Require empty ledgers and the single checked delivery at
    sample 2 (zero-based) before finishing within the five-sample budget.
    """
    offers = {7: "held-lane-7"}
    async with arbiter_env(sample_budget=5) as arbiter:
        for sequence in range(2):
            checked = await history_sample(arbiter, offers, 0, 7)
            assert checked.observation.sequence == sequence
        release = await history_sample(arbiter, offers, 1, 7)
        assert (release.observation.sequence, release.accepted_uid) == (2, offers[7])
        await idle_tail(arbiter, series=0)


@pytest.mark.scenario("S-BIND")
async def test_settled_binding_probe_on_every_lane_and_empty(arbiter_env):
    """S-BIND checks native readback across every lane and the empty case.

    Drive 16 independent singleton snapshots plus one all-invalid control
    through the registered native environment, with consumer ready low.
    Assign full tuples on all lanes, including invalid lanes, using distinct
    lane and field signatures and upper-bit differences in data, dataCheck
    and be. Compare the settled mask, ready and all sixteen complete tuples
    against the authored frame at each probe.

    Each singleton must produce valid=1 and the complete marked raw DAT of
    its own lane. The empty control must produce valid=0 and the current raw
    lane-15 DAT. Compare all 16 ingress readies to zero, the ingress accept
    set to empty and the egress accept to false on all 17 samples. The answers
    come from the authored lane patterns and inferred leaf characterization.

    Complete all 17 comparisons without issuing any history UIDs. The
    companion export inventory and fixture selftests qualify the binding.
    """
    async with arbiter_env(sample_budget=17) as arbiter:
        for lane in LANES:
            await snapshot(arbiter, InputFrame(1 << lane, 0, PAYLOADS), lane)
        await snapshot(arbiter, InputFrame(0, 0, PAYLOADS), None)


@pytest.mark.selftest
@pytest.mark.scenario("S-ENV-NEGATIVE")
def test_consumer_log_rejects_delivery_during_ready_high_idle():
    """S-ENV-NEGATIVE: Check false consumption in a settled idle record.

    Stimulus and sampling: Author the passing lane-7 history records for
    two stalls, one release and two ready-high idle samples. In an isolated
    copy of one idle record keep all pins and the sample index unchanged
    and inject one consumer transfer for the retired UID.
    Independent expected: Provisional ENV-004 and the authored schedule
    require zero accepts and an empty consumer log for that sample, although
    all ingress readies are high. CK-API must reject the injected log at
    that sample. The unchanged record must pass and finish its history.
    Completion: Confirm the exact diagnostic and the positive control's one
    delivery and two-sample tail. No live DUT ledger or coverage credit.
    """
    uid = "held-lane-7"
    delivery = Transfer(7, uid, PAYLOADS[7])
    # Authored input and comparison records. Only the consumer log is changed
    # in the negative control, with the first idle sample still ready-high.
    plan = (
        (0x0080, 0, 0x0000, 7, ()),
        (0x0080, 0, 0x0000, 7, ()),
        (0x0080, 1, 0x00FF, 7, (delivery,)),
        (0x0000, 1, 0xFFFF, 15, ()),
        (0x0000, 1, 0xFFFF, 15, ()),
    )
    checker = ArbiterChecker(sample_budget=len(plan))
    observed_uids = []
    for sequence, (mask, ready, ready_mask, data_lane, consumer_log) in enumerate(plan):
        frame = InputFrame(mask, ready, PAYLOADS)
        record = SettledObservation(sequence, 0, True, mask, ready, PAYLOADS,
                                    ready_mask, int(bool(mask)), PAYLOADS[data_lane])
        prepared = checker.prepare(frame, kind=SampleKind.HISTORY, offers={7: uid} if mask else {})
        if sequence == 3:
            with pytest.raises((Exception, pytest.fail.Exception)) as caught:
                checker.check_prepared(prepared, record, consumer_events=(delivery,))
            error = caught.value
            assert type(error).__name__ == "ScoreboardMismatch"
            assert "CK-API sample 3 consumer accounts for each physical transfer" in str(error)
            assert error.expected == ()
            assert error.actual == (delivery,)
            print(error)
        checked = checker.check_prepared(prepared, record, consumer_events=consumer_log)
        check_pins(checked, frame, 7 if mask else None, uid=uid if sequence == 2 else None,
                   ready_mask=ready_mask)
        if checked.accepted_uid is not None:
            observed_uids.append((sequence, checked.accepted_uid))
    checker.finish()
    assert checker.finished and observed_uids == [(2, uid)]


@pytest.mark.scenario("S-COVER")
async def test_live_checked_histories_are_coverage_witnesses(arbiter_env, monkeypatch):
    """S-COVER: Trace live settled samples from comparison to credited bins.

    Stimulus and sampling: Use the registered environment and the contract's
    coverage-source histories for singleton, contention, stalled arrival,
    release, idle transitions and sideband tuples. Preserve full held offers
    and take one external settled observation per sample. Pair the resulting
    witness audit with the separate synthetic qualification selftests.
    Independent expected: Hand-label event classes and required crosses from
    the authored input histories and CK-COVER. Compare the bin witnesses to
    records that passed the applicable field, ready, selection, accept and
    environment comparisons. A stall may witness its own class, with two
    checked stalls for preemption. Only a checked history handoff qualifies
    as an accept. Early, failed, incomplete or broken-hold controls earn
    no applicable credit.
    Completion: Reconcile COV-NORMAL, COV-BOUNDARY, COV-EMPTY and COV-ERROR
    witnesses with their checked records and report missing comparisons or
    bins. Check UID drains and two ready-high idle samples in the owning live
    histories. Synthetic capture-disabled qualification produces no live
    DUT or coverage evidence.
    """
    # Observe the real sampler's report deltas after it consumes the real
    # checker's record. The wrapper never generates or resubmits samples.
    witnesses = []
    sample_checked = ArbiterCoverage.sample_checked

    def counts(sampler):
        return {
            (entry["name"], key): count
            for group in sampler.reports().values()
            for entry in group["points"]
            for key, count in entry["counts"].items()
        }

    def observe(sampler, record):
        before = counts(sampler)
        sample_checked(sampler, record)
        after = counts(sampler)
        witnesses.append((record, {key: count - before[key] for key, count in after.items()
                                   if count != before[key]}))

    monkeypatch.setattr(ArbiterCoverage, "sample_checked", observe)
    changed_idle = replace_lane(PAYLOADS, 15, IDLE_B)
    walking = replace_lane(PAYLOADS, 0, set_field(PAYLOADS[0], "data", 1 << 255))
    probe = FieldProbe("data", "walking_bit")

    async with arbiter_env(sample_budget=13) as arbiter:
        await history_sample(arbiter, {}, 0, None)
        await history_sample(arbiter, {}, 0, None, payloads=changed_idle)
        await history_sample(arbiter, {15: "old"}, 0, 15, payloads=walking)
        pair = {15: "old", 0: "new"}
        await history_sample(arbiter, pair, 0, 0, payloads=walking, probe=probe)
        await history_sample(arbiter, pair, 1, 0, payloads=walking, probe=probe)
        await history_sample(arbiter, {15: "old"}, 1, 15, payloads=walking)
        await history_sample(arbiter, {}, 1, None)
        await history_sample(arbiter, {}, 1, None, payloads=changed_idle)
        await history_sample(arbiter, {0: "after-high"}, 1, 0)
        await history_sample(arbiter, {}, 0, None)
        await history_sample(arbiter, {0: "after-low"}, 1, 0)
        await idle_tail(arbiter, series=0)

    mask = "mask_ready"
    count = "count_lowest_ready"
    idle = "idle_ready"
    raw = "raw_change_ready"
    transition = "empty_ready_direction"
    sideband = "winner_sideband_ready"
    lane0_low = tuple((sideband, f"0/{key}/0") for key in (
        "respErr=0", "poison=0", "dataCheck=walking_bit",
    ))
    lane0_high = tuple((sideband, key[:-1] + "1") for _, key in lane0_low)
    expected = (
        ((idle, "0"),),
        ((idle, "0"), (raw, "0")),
        ((count, "1/15/0"), (sideband, "15/respErr=3/0"), (sideband, "15/poison=15/0")),
        ((count, "2/0/0"), (mask, "8001/0"), ("old_new", "15/0"), *lane0_low),
        ((count, "2/0/1"), (mask, "8001/1"), ("winner_field_mode", "0/data/walking_bit"),
         *lane0_high),
        ((count, "1/15/1"), (sideband, "15/respErr=3/1"), (sideband, "15/poison=15/1")),
        ((idle, "1"), (transition, "1/valid_to_empty")),
        ((idle, "1"), (raw, "1")),
        ((count, "1/0/1"), (transition, "1/empty_to_valid"), *lane0_high),
        ((idle, "0"), (transition, "0/valid_to_empty")),
        ((count, "1/0/1"), (transition, "0/empty_to_valid"), *lane0_high),
        ((idle, "1"), (transition, "1/valid_to_empty")),
        ((idle, "1"),),
    )
    assert len(witnesses) == len(expected)
    for sequence, ((record, delta), bins) in enumerate(zip(witnesses, expected, strict=True)):
        assert record.observation.sequence == sequence
        required = ["CK-API", "CK-SELECT", "CK-READY", "CK-ACCEPT"]
        required.append("CK-PAYLOAD" if record.observation.valid_mask else "CK-EMPTY")
        if sequence in (2, 3):
            required.append("CK-PREEMPT")
        assert record.passed(required)
        assert delta == dict.fromkeys(bins, 1), f"CK-COVER sample {sequence}"
        print(f"CK-COVER sample {sequence}, UID {record.accepted_uid!r}, bins {bins}")
