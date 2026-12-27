"""Native detection slots, degree queue commitment and arbitration templates.

Drive marked Detection and VPN Training with env.cycle after quiet startup.
The shared monitor needs read-only bindings across detection, VPN lookup
and degree queues. Scenario budgets are local and apply per replay.
"""

import pytest

from suites.cache.l2.testbenches.cdp_prefetcher.checker import DegreeHistory, DetectionHistory
from suites.cache.l2.testbenches.cdp_prefetcher.env.traffic import (
    candidate_line, detect_edge, detection, drain_detection, select_detection, select_internal,
    train_hot_vpn,
)
from suites.cache.l2.testbenches.cdp_prefetcher.transactions import CycleInputs

async def run_degree_history(cdp_prefetcher_env, frames):
    select_internal(cdp_prefetcher_env, *(f"{kind}{lane}" for kind in ("detect", "slot", "degree")
                           for lane in range(4)), "send")
    await train_hot_vpn(cdp_prefetcher_env)
    detect = DetectionHistory(slots=True)
    degree = DegreeHistory()
    for frame in (*frames, *(CycleInputs() for _ in range(80))):
        sample = await cdp_prefetcher_env.cycle(frame)
        detect.observe(sample, frame.detections)
        last_edge, half = detect.consumed[-1] if detect.consumed else (None, None)
        degree.observe(sample, half if last_edge == sample.edge else None)
    detect.require_complete()
    degree.require_complete()
    # These scenarios end at the degree-to-send boundary. Reset the locally
    # stalled downstream peer after all degree obligations are settled.
    await cdp_prefetcher_env.reset()
    await cdp_prefetcher_env.finish(timeout_cycles=0, observe_cycles=2, require_quiet=True)
    print("degree capacity", sorted(degree.boundaries), "committed", len(degree.commits),
          "grants", degree.grants[:42])
    return degree


@pytest.mark.scenario("SC-CDP-DETECT-SLOTS")
async def test_detect_slot_uses_its_own_word_and_vpn_lookup(cdp_prefetcher_env):
    """Separate byte/slot identity from the candidate prediction policy.

    Stimulus and history
    Train matched VPN history through CycleInputs.vpn and launch
    a half-line with four distinct 64-bit words in its tagged 64-byte line. Rotate the selected
    lane and half across replays.
    Pair hot and cold/unmatched histories and change one low bit, page-index
    boundary or address-class high bit at a time within the local probe domain.

    Expected behavior and basis
    O-CDP-BITS/HISTORY recover each slot from the original bytes
    in lane/half/slot order. The qualification, address folding and depth
    rules in CP-CDP-DETECT-SLOTS still need independent prediction and encoding.

    First valid observation and binding
    Capture true DetectPipeline dequeue n, settled VPN
    lookup sampled at n+1 and each s3 valid/50-bit VA/two-bit depth at n+2.

    Completion budget
    Seek the target dequeue within 128 edges. Classify each slot
    by n+2 and check its own degree-queue event over the next four edges.
    Distinguish physical writes from committed candidates and reject slot swaps.
    """
    history = select_detection(cdp_prefetcher_env, slots=True)
    await cdp_prefetcher_env.reset()
    await cdp_prefetcher_env.advance(64)
    for lane in range(4):
        await detect_edge(cdp_prefetcher_env, history, detection(f"slot-data-{lane}", lane, 20 + lane))
    await drain_detection(cdp_prefetcher_env, history, 20)
    assert len(history.consumed) == 8
    print("DETECT-SLOTS input-derived word comparison on consumer and s1/s2",
          [(edge, half.uid, half.half, half.data.hex()) for edge, half in history.consumed])


@pytest.mark.scenario("SC-CDP-DEGREE-CAPACITY")
async def test_degree_capacity_separates_branch_writes_from_commit(cdp_prefetcher_env):
    """Target the last-branch commit boundary under natural contention.

    Stimulus and history
    Use VPN training and detection traffic to create s3 candidates
    tagged by lane, original slot, base VA and depth. Build 0/1/2/3+ free
    entries with actual competing degree lanes. Include full plus dequeue
    and an aligned base two cache lines before a page boundary.

    Expected behavior and basis
    O-CDP-BITS/HISTORY use byte arithmetic at base/+64/+128 and
    retain branch identity for submitted items. Three-at-once commit, stride
    and 50-bit wrap are CP-CDP-DEGREE-COMMIT model policy pending confirmation.

    First valid observation and binding
    Sample s3 fields, degreeBufSeq_0..3 pre-edge vacancy
    and the three write enables, then post-edge pointer advance.

    Completion budget
    Allow 256 edges to reach the target and 128 to drain. Match
    only actual commits to valid SentUnit offers in branch order. Partial
    writes must create no effective extra head. Retain missing histories.
    """
    frames = tuple(CycleInputs(enable=True, detections=(
        candidate_line(f"capacity-{i}", *addresses, lane=i % 4),
    )) for i, addresses in enumerate((
        (0x3F40, 0x3080, 0x30C0, 0x3100),
        (0x3140, 0x3180, 0x31C0, 0x3200),
        (0x3240, 0x3280, 0x32C0, 0x3300),
        (0x3340, 0x3380, 0x33C0, 0x3400),
        (0x3440, 0x3480, 0x34C0, 0x3500),
        (0x3540, 0x3580, 0x35C0, 0x3600),
        (0x3640, 0x3680, 0x36C0, 0x3700),
        (0x3740, 0x3780, 0x37C0, 0x3800),
    )))
    burst = tuple(CycleInputs(enable=True, detections=tuple(
        candidate_line(f"degree-full-{pulse}/{lane}", 0x3040, 0x3080, 0x30C0, 0x3100, lane=lane)
        for lane in range(4)
    )) for pulse in range(18))
    history = await run_degree_history(cdp_prefetcher_env, frames + burst)
    assert (0, True, (0, 0, 0), 0) in history.boundaries
    assert {free for free, _, _, _ in history.boundaries} >= {0, 1, 2, 8}, history.boundaries
    assert (0, False, (0, 0, 0), 0) in history.boundaries
    assert any(address == 0x3FC0 for _, _, address, _ in history.commits)


@pytest.mark.scenario("SC-CDP-DEGREE-ARB")
async def test_degree_arbiter_consumes_only_one_committed_head(cdp_prefetcher_env):
    """Distinguish grant history, empty idle, and physical slot reuse.

    Stimulus and history
    Build committed degree entries from L2 and VPN traffic on
    two and then four lanes. Replay a single contender followed by competition
    with different leading winners, then drive enough traffic to reuse slots.

    Expected behavior and basis
    O-CDP-HISTORY/EVENT track old heads by slot origin and allocation
    sequence. Each real grant consumes one head and each unselected queue
    preserves order. RR starting point and priority are candidate policy.

    First valid observation and binding
    At each contested edge bind degree RR select/valid,
    actual dequeue per lane and SentUnit.io_in_valid with its payload.

    Completion budget
    Within 256 edges reach contention and reuse, then drain for
    at most 128. Reconcile each grant and verify two all-empty edges yield
    no consumption. Report send admission separately from queue dequeue.
    """
    patterns = ((0x3040,), (0x3080, 0x30C0), (0x3100, 0x3140, 0x3180, 0x31C0))
    frames = []
    for pulse in range(12):
        addresses = patterns[min(pulse, 2)]
        frames.append(CycleInputs(enable=True, detections=(
            candidate_line(f"arb-{pulse}", *addresses, lane=pulse % 4),
        )))
        if pulse < 2:
            frames.extend(CycleInputs() for _ in range(12))
    # Preserve all byte offsets on the degree interface. Only the lower
    # two bits are restricted at detection (P-DETECT).
    offsets = (0x3058, 0x3150, 0x3248, 0x3358)
    frames.extend(CycleInputs() for _ in range(48))
    frames.append(CycleInputs(enable=True, detections=(candidate_line("offsets", *offsets),)))
    history = await run_degree_history(cdp_prefetcher_env, frames)
    for lane, base in enumerate(offsets):
        observed = [(va, depth) for _, source, _, va, depth in history.grants
                    if source == lane and va % 64]
        assert observed == [(base + step, 3) for step in (0, 64, 128)]
    assert history.contention >= {0, 1, 2, 4}, history.contention
    assert {item[1] for item in history.grants} == set(range(4))
    assert len(history.grants) >= 36
