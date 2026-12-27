"""Native L2 result and backpressure templates.

Use env.cycle for Detection, Training, translation, PMP and ready changes.
Use expect_l2 for independently planned handshake payloads. Capture the
SentUnit query owner, result and release in the same monitor as l2_fire.
"""

import pytest

from suites.cache.l2.testbenches.cdp_prefetcher.env.traffic import (
    ENTRY_GROUPS, PHYSICAL_PAGE, accept_candidate, close_filter, expect_candidate_handoffs,
    filter_edge, filter_training, send_entries, send_filter_training, start_filter, train_hot_vpn,
)
from suites.cache.l2.testbenches.cdp_prefetcher.transactions import CycleInputs, TlbResponse


@pytest.mark.scenario("SC-CDP-L2-FILTER")
@pytest.mark.parametrize("match,increments,ready", [(False, 2, True), (True, 1, True),
                                                     (True, 2, True), (True, 2, False)],
                         ids=["same-group-tag-miss", "count-two", "count-three", "count-three-not-ready"])
async def test_l2_filter_tag_miss_count_two_and_saturation(cdp_prefetcher_env, match, increments, ready):
    """Pair real L2 handoff with observed filtering retirement.

    Stimulus and history
    Build distinct same-group tags and different offsets with
    filter Training and planned TLB mappings. With L2 ready high, compare
    query tag miss, valid matching count two, and valid matching count three.
    Keep the input UIDs for any same-PA, different-VA pair.

    Expected behavior and basis
    O-CDP-EVENT/HISTORY/MAPPING derive handoff physical line from
    peer map and preserve candidate depth. Threshold and fixed remaining
    fields in CP-CDP-L2-RESULT are local policy. Independent filter and
    L2 field-consumer contracts remain open.

    First valid observation and binding
    On accepted filter query q associate group/offset
    and slot with q+1 response consumption and q+2 candidate result.
    Bind canPft and slot release for passing and suppressed results. Compare
    tag/set/vaddr/need_t/source/pf_source/depth at the real L2 fire.

    Completion budget
    Within 256 edges per variant reconcile each actual
    handshake or individually observed suppressed release. Check two tail
    edges for extra offers. L2 filling remains with the parent.
    """
    history = await start_filter(cdp_prefetcher_env, extra_groups=ENTRY_GROUPS)
    await train_hot_vpn(cdp_prefetcher_env, initialize=False)
    tag = 0xCAFE if match else 0xCBFE
    await send_filter_training(cdp_prefetcher_env, history, filter_training("seed-offset", tag, 0xC1, evict=True))
    await send_filter_training(cdp_prefetcher_env, history, *(
        filter_training(f"inc-{i}", tag, 0xC1, evict=True, used=False) for i in range(increments)
    ))
    uid, _ = await accept_candidate(cdp_prefetcher_env, history=history)
    response = TlbResponse(uid.uid, PHYSICAL_PAGE)
    suppress = match and increments == 2
    planned = () if suppress else expect_candidate_handoffs(cdp_prefetcher_env, uid.uid, response, (0x3040, 0x3080, 0x30C0))
    await filter_edge(cdp_prefetcher_env, history, CycleInputs(translation=response, l2_ready=ready))
    report = await close_filter(cdp_prefetcher_env, history, l2_ready=ready)
    assert len(history.results) == 3
    assert all(allow == (not suppress) and released for _, _, _, allow, released, _ in history.results)
    assert tuple(identity for identity, _ in report["completed"] if identity.channel == "l2") == planned


@pytest.mark.scenario("SC-CDP-L2-STALL")
async def test_l2_unaccepted_result_can_reenter_competition_before_retiring(cdp_prefetcher_env):
    """Check low-ready offers and later competition by original identity.

    Stimulus and history
    Prepare distinct translated A/B via accepted TLB traffic
    and passing filter history. Hold L2 ready low around A's first valid
    while B competes, then restore ready. Pair immediate-ready and a
    separately suppressed entry to distinguish their release conditions.

    Expected behavior and basis
    O-CDP-EVENT/HISTORY/MAPPING count zero accepts with ready
    low. CP-CDP-L2-RESULT permits the offer to change while the same
    passing slot stays live. L2 tolerance and progress remain OPEN-PROTOCOL.

    First valid observation and binding
    Capture the first pre-edge offer under low ready
    with all fields, same-edge pft_s2_valid, original slot, reqInflight
    and actual releases. Observe a subsequent query if A re-competes.

    Completion budget
    Track both candidates for at most 128 edges after ready
    resumes. Check each accepted UID and independently released suppressed
    UID once. Record outstanding/recontending UIDs at the budget boundary.
    """
    history = await start_filter(cdp_prefetcher_env, extra_groups=ENTRY_GROUPS)
    await train_hot_vpn(cdp_prefetcher_env, initialize=False)
    cdp_prefetcher_env.allow_l2_reordering()
    uid, _ = await accept_candidate(cdp_prefetcher_env, history=history, wait=4)
    response = TlbResponse(uid.uid, PHYSICAL_PAGE)
    planned = expect_candidate_handoffs(cdp_prefetcher_env, uid.uid, response, (0x3040, 0x3080, 0x30C0))
    await filter_edge(cdp_prefetcher_env, history, CycleInputs(translation=response))
    stalled_slots = set()
    for _ in range(8):
        sample = await filter_edge(cdp_prefetcher_env, history)
        assert not sample.l2_fire
        unit = sample.internal_before["send"]
        if sample.before.l2_request is not None:
            slot = unit["result_slot"]
            assert unit["result"] and unit["allows_l2"] and not unit["release"]
            assert send_entries(sample, after=True)[slot]["valid"]
            stalled_slots.add(slot)
    assert len(stalled_slots) >= 2
    report = await close_filter(cdp_prefetcher_env, history, l2_ready=True)
    released = {slot for _, _, slot, allow, release, _ in history.results if allow and release}
    assert stalled_slots <= released
    assert {item for item, _ in report["completed"] if item.channel == "l2"} == set(planned)
    for slot in stalled_slots:
        assert sum(1 for _, _, result_slot, _, release, _ in history.results
                   if slot == result_slot and release) == 1
