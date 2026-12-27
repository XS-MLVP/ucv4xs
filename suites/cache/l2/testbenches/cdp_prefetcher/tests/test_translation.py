"""Native send allocation and TLB/PMP scenarios.

Use env.cycle with explicit CycleInputs peer frames. Derive expect_tlb
and any expect_l2 plans from tagged input history. After a true TLB fire
at n, supply the matching TlbResponse UID at n+1 and PMP at n+2 for a
non-miss. These phases are the current local API contract. Start with
quiet reset and completed initialization. Internal SentUnit observations
require same-edge read-only monitor bindings.
"""

from dataclasses import replace
from random import Random

import pytest

from suites.cache.l2.testbenches.cdp_prefetcher.checker import FilterHistory
from suites.cache.l2.testbenches.cdp_prefetcher.env.traffic import (
    ENTRY_GROUPS, PHYSICAL_PAGE, accept_candidate, candidate_line, close_filter,
    expect_candidate_handoffs, filter_edge, mapped_entries, select_internal, send_entries,
    start_filter, train_hot_vpn,
)
from suites.cache.l2.testbenches.cdp_prefetcher.model import l2_handoff
from suites.cache.l2.testbenches.cdp_prefetcher.transactions import CycleInputs, PmpResponse, TlbRequest, TlbResponse


@pytest.mark.scenario("SC-CDP-SEND-ALLOC")
async def test_send_tracker_distinguishes_virtual_line_and_slot_reuse(cdp_prefetcher_env):
    """Pair duplicate VA line with same-page new line and full-with-release.

    Stimulus and history
    Generate tagged degree grants using Detection and VPN Training.
    Leave A in flight. Send a repeated virtual line, a same-page different
    line and an unrelated page. Reach 15/16 occupied entries with legal peer
    stalls if possible, then release an entry concurrent with a new grant.

    Expected behavior and basis
    O-CDP-HISTORY/BITS distinguish VA // 64 and allocation sequence
    independent of physical slot. Duplicate suppression and pre-edge-full
    admission belong to the candidate CP-CDP-SEND-ALLOC policy.

    First valid observation and binding
    At a real degree dequeue inspect SentUnit.io_in_valid,
    live valids and freeEntryIdx before the edge and actual slot VA/depth
    and valid transition afterward.

    Completion budget
    Allow 256 edges for each occupancy target and 128 more for
    peer completion or observed release. Record every offer as admitted,
    rejected or unobserved. Reject overwrites of live entries and phantom
    translations. Preserve any unreached full/release combination.
    """
    select_internal(cdp_prefetcher_env, "send", "send_alloc", *ENTRY_GROUPS)
    await train_hot_vpn(cdp_prefetcher_env)
    starts = (0x3040, 0x3044, 0x3100, 0x3200, 0x3300, 0x3400, 0x3500, 0x3600, 0x4000)
    expected_lines = {(base + stride) // 64 for base in starts for stride in (0, 64, 128)}
    dispositions = {}
    owners = {}
    for i in range(120):
        pulse, phase = divmod(i, 10)
        offered = candidate_line(f"input-{pulse}", starts[pulse]) if pulse < len(starts) and not phase else None
        frame = CycleInputs(enable=bool(offered), detections=(offered,) if offered else ())
        sample = await cdp_prefetcher_env.cycle(frame)
        before, after = send_entries(sample), send_entries(sample, after=True)
        grant, allocator = (sample.internal_before[name] for name in ("send", "send_alloc"))
        live = {entry["vline"] for entry in before if entry["valid"]}
        allocated = [slot for slot in range(16) if not before[slot]["valid"] and after[slot]["valid"]]
        assert all((before[slot]["vline"], before[slot]["depth"]) ==
                   (after[slot]["vline"], after[slot]["depth"]) for slot in owners)
        if grant["valid"]:
            uid = f"degree-grant/{sample.edge}"
            line = grant["address"] // 64
            assert line in expected_lines
            permitted = line not in live and len(live) < 16
            assert allocator["enable"] == permitted
            assert len(allocated) == permitted
            if permitted:
                slot, = allocated
                assert slot == allocator["slot"]
                assert (after[slot]["vline"], after[slot]["depth"]) == (line, grant["depth"])
                owners[slot] = uid, line
                outcome = "admitted"
            else:
                outcome = "duplicate" if line in live else "full"
            dispositions[uid] = line, outcome
        else:
            assert not allocated
    assert len(owners) == 16
    assert {status for _, status in dispositions.values()} == {"admitted", "duplicate", "full"}

    # Build a real burst of distinct offered lines while the table is full.
    # A protected first translation releases its page during those grants.
    attempt = cdp_prefetcher_env.expect_tlb("release-full-page", TlbRequest(0x3040))
    burst = (0x3A00, 0x3B00, 0x3C00, 0x3D00)
    candidates = {base // 64 + offset for base in burst for offset in range(3)}
    await cdp_prefetcher_env.cycle(CycleInputs(enable=True, detections=(candidate_line("during-full", *burst),)))
    for _ in range(32):
        observed = await cdp_prefetcher_env.cycle()
        if observed.internal_before["send"]["valid"]:
            break
    else:
        pytest.fail("no candidate grant during full-state burst")
    accepted = await cdp_prefetcher_env.cycle(CycleInputs(tlb_ready=True))
    assert accepted.tlb_fire
    response = TlbResponse(attempt.uid, PHYSICAL_PAGE, gpf=True)
    await cdp_prefetcher_env.cycle(CycleInputs(translation=response))
    released = await cdp_prefetcher_env.cycle()
    grant = released.internal_before["send"]
    before, after = send_entries(released), send_entries(released, after=True)
    line = grant["address"] // 64
    assert grant["valid"] and line in candidates and line not in {entry["vline"] for entry in before}
    assert all(entry["valid"] for entry in before)
    assert not released.internal_before["send_alloc"]["enable"]
    assert tuple(bool(entry["valid"]) for entry in after) == tuple(
        entry["vline"] // 64 != 3 for entry in before
    )
    assert not any(entry["valid"] and entry["vline"] == line for entry in after)
    assert dict(cdp_prefetcher_env.history()["completed"])[attempt] == released.edge

    reused = {}
    await cdp_prefetcher_env.cycle(CycleInputs(enable=True, detections=(candidate_line("repeat-released", 0x3040),)))
    for _ in range(36):
        sample = await cdp_prefetcher_env.cycle()
        before, after = send_entries(sample), send_entries(sample, after=True)
        grant = sample.internal_before["send"]
        for slot, (old, new) in enumerate(zip(before, after, strict=True)):
            if old["valid"]:
                assert (new["valid"], new["vline"], new["depth"]) == (1, old["vline"], old["depth"])
            elif new["valid"]:
                assert grant["valid"] and new["vline"] == grant["address"] // 64
                assert new["depth"] == grant["depth"] and slot in owners
                reused[slot] = new["vline"]
        assert not sample.tlb_fire and not sample.l2_fire
    assert 0x3040 // 64 in reused.values(), reused

    reset = await cdp_prefetcher_env.cycle(CycleInputs(reset=True))
    assert all(not entry["valid"] for entry in send_entries(reset, after=True))
    for _ in range(2):
        idle = await cdp_prefetcher_env.cycle()
        assert not idle.before.tlb_request and not idle.before.l2_request
    await cdp_prefetcher_env.finish(timeout_cycles=0, observe_cycles=2, require_quiet=True)
    print("send-grant dispositions", dispositions, "observed reset cancellations", owners)


@pytest.mark.scenario("SC-CDP-TLB-REQUEST")
async def test_tlb_request_holds_until_ready_and_records_each_true_fire(cdp_prefetcher_env):
    """Distinguish first offer, acceptance and reload in an occupied pipeline.

    Stimulus and history
    Train and detect two different-page candidates plus a second
    line in one page. Predeclare aligned TlbRequest payloads. Exercise zero,
    one and multiple ready-low edges, then accept with the next page pending.

    Expected behavior and basis
    O-CDP-EVENT/BITS/HISTORY compare 50-bit VA from the input line
    coordinate and record a UID exactly once on fire. Hold behavior,
    isPrefetch, same-page eligibility and reload use CP-CDP-TLB-REQUEST
    characterization. OPEN-PROTOCOL lacks a peer progress guarantee.

    First valid observation and binding
    Compare the first valid pre-edge offer, even while
    ready is low. On the accepting edge also bind the SentUnit staging
    load and per-page in-flight state.

    Completion budget
    Give up to 256 controlled edges to accept the planned UIDs.
    Settle each accepted UID with its response and any PMP edge, then
    observe two tail edges. Record stalled and unaccepted UIDs.
    """
    select_internal(cdp_prefetcher_env, "send", "tlb_stage", *ENTRY_GROUPS)
    for wait, address in ((-1, 0x3040), (0, 0x4000), (4, 0x3040)):
        await train_hot_vpn(cdp_prefetcher_env, address=address)
        identity, accepted = await accept_candidate(cdp_prefetcher_env, address=address, wait=max(wait, 0),
                                                    ready_on_first=wait == -1,
                                                    response_uid=f"request-{wait}")
        staging = accepted.internal_after["send"]
        assert staging["tlb_s2_valid"] and staging["tlb_s2_address"] == address
        resp = TlbResponse(identity.uid, PHYSICAL_PAGE, gpf=True)
        response = await cdp_prefetcher_env.cycle(CycleInputs(translation=resp))
        assert response.edge == accepted.edge + 1 and not response.tlb_fire
        staged = response.internal_after["send"]
        assert staged["tlb_s3_valid"] and staged["tlb_response_valid"]
        assert (staged["tlb_s3_address"], staged["tlb_paddr"]) == (address, resp.paddr)
        await cdp_prefetcher_env.cycle()
        await cdp_prefetcher_env.advance(8)
        assert dict(cdp_prefetcher_env.history()["completed"])[identity] == accepted.edge + 2
    report = await cdp_prefetcher_env.finish(timeout_cycles=0, observe_cycles=2, require_quiet=True)
    assert len(report["accepted"]) == len(report["completed"]) == 3
    print("TLB accepted and completed", report["accepted"], report["completed"])


@pytest.mark.scenario("SC-CDP-TLB-RETRY")
@pytest.mark.parametrize("second_miss", [True, False], ids=["repeat-miss", "clean-retry"])
async def test_tlb_retry_eligibility_and_second_response_use_accepted_page(cdp_prefetcher_env, second_miss):
    """Distinguish first miss, eligibility, retry fire and repeat miss.

    Stimulus and history
    Establish two lines on one page and an unrelated live page.
    Send miss at n+1 after a real TLB fire, hold ready low through the candidate
    timer 9/10 boundary, then accept the retry with a new attempt UID.
    Compare second miss with a clean successful retry from the same history.

    Expected behavior and basis
    O-CDP-EVENT/HISTORY/ISOLATION keep UIDs by accepted page and
    attempt. CP-CDP-TLB-MISS-RETRY gives candidate timer, page scope and
    cancellation. The TLB/PMP retry and timing contract remains open.

    First valid observation and binding
    Bind s2 page and per-entry retryEn/retryTimer/valids
    at the first sampled miss. Require a separate real handshake before
    the retry response. Invalid payload-only probing needs a supported API.

    Completion budget
    Within 64 edges after the first miss, observe eligibility
    and retry handshake, or report a remaining UID. Within a further 128
    compare per-line success or actual release and rule out wrong-page
    updates or outflow from either miss.
    """
    eligible = tuple(f"eligible{i}" for i in range(16))
    history = await start_filter(cdp_prefetcher_env, extra_groups=ENTRY_GROUPS + eligible)
    await train_hot_vpn(cdp_prefetcher_env, initialize=False)
    addresses = (0x3040, 0x3080, 0x30C0)
    attempt, accepted = await accept_candidate(cdp_prefetcher_env, history=history, wait=4)
    miss = await filter_edge(cdp_prefetcher_env, history, CycleInputs(translation=TlbResponse(attempt.uid, 0, miss=True)))
    assert miss.edge == accepted.edge + 1
    retry_slots = {i for i, entry in enumerate(send_entries(miss, after=True))
                   if entry["valid"] and entry["vline"] * 64 in addresses}
    assert len(retry_slots) == len(addresses)
    assert all(send_entries(miss, after=True)[i]["retry"] and
               send_entries(miss, after=True)[i]["timer"] == 0 for i in retry_slots)
    identity = cdp_prefetcher_env.expect_tlb_one_of("retry", tuple(TlbRequest(va) for va in addresses))
    for elapsed in range(1, 65):
        sample = await filter_edge(cdp_prefetcher_env, history)
        entries = send_entries(sample, after=True)
        assert all(entries[i]["retry"] and entries[i]["timer"] == min(elapsed, 10) for i in retry_slots)
        if elapsed in (10, 11):
            assert all(sample.internal_before[f"eligible{i}"]["valid"] == (elapsed == 11)
                       for i in retry_slots), (elapsed, sample.internal_before)
        if sample.before.tlb_request:
            assert elapsed > 10 and not sample.tlb_fire
            break
    else:
        pytest.fail("no real TLB retry offer after the trial's 64-edge timer budget")
    retry = await filter_edge(cdp_prefetcher_env, history, CycleInputs(tlb_ready=True))
    assert retry.tlb_fire and retry.before.tlb_request.vaddr in addresses
    response = TlbResponse(identity.uid, PHYSICAL_PAGE, miss=second_miss)
    if not second_miss:
        expect_candidate_handoffs(cdp_prefetcher_env, identity.uid, response, addresses)
    response_edge = await filter_edge(cdp_prefetcher_env, history, CycleInputs(translation=response, l2_ready=True))
    assert response_edge.edge == retry.edge + 1
    if second_miss:
        assert all(not send_entries(response_edge, after=True)[i]["valid"] for i in retry_slots)
    else:
        protected = await filter_edge(cdp_prefetcher_env, history, CycleInputs(l2_ready=True))
        mapped_entries(protected, addresses, response)
    report = await close_filter(cdp_prefetcher_env, history, l2_ready=True)
    assert tuple(item for item, _ in report["accepted"] if item.channel == "tlb") == (attempt, identity)
    assert len(history.results) == (0 if second_miss else 3)


@pytest.mark.scenario("SC-CDP-TLB-MAP")
@pytest.mark.parametrize("base", [0x3F40, 0x4000, 0x8F40], ids=["page-tail", "adjacent-page", "pa-alias"])
async def test_tlb_page_mapping_preserves_each_virtual_line_offset(cdp_prefetcher_env, base):
    """Compare mapped physical lines from explicitly planned peer data.

    Stimulus and history
    Generate same-page VA 0x3fc0 and 0x3080 and adjacent VA 0x4000.
    Give their accepted pages clean preplanned PA page mappings with low
    bits chosen to differ from both VA offsets. Add an alias at VA 0x8fc0.

    Expected behavior and basis
    O-CDP-MAPPING/HISTORY compute (PA page base + original VA
    offset) // 64 and separate VA UIDs even for the same PA. The 48-bit PA
    scope and internal consumption phase are candidate configuration rules.

    First valid observation and binding
    Join TLB fire n and response n+1 to PMP and per-entry
    entries_*_paddrValid/pTag at n+2. Bind the internal VA owner before
    comparing the L2 transfer, which cannot recover aliased VA identity.

    Completion budget
    In 256 edges per history close each real TLB attempt and
    compare translated entries and their actual L2 handoffs once, with
    explicit gaps for unmatched alias ownership or missing filter progress.
    """
    history = await start_filter(cdp_prefetcher_env, extra_groups=ENTRY_GROUPS)
    await train_hot_vpn(cdp_prefetcher_env, address=base, initialize=False)
    addresses = (base, base + 64, base + 128)
    identity, accepted = await accept_candidate(cdp_prefetcher_env, history=history, address=base, wait=4)
    response = TlbResponse(identity.uid, 0x1234567BF040 if base != 0x4000 else 0x258ABF3F080)
    planned = expect_candidate_handoffs(cdp_prefetcher_env, identity.uid, response, addresses)
    observed = await filter_edge(cdp_prefetcher_env, history, CycleInputs(translation=response, l2_ready=True))
    assert observed.edge == accepted.edge + 1
    compare = await filter_edge(cdp_prefetcher_env, history, CycleInputs(l2_ready=True))
    assert compare.edge == accepted.edge + 2
    mapped_entries(compare, addresses, response)
    report = await close_filter(cdp_prefetcher_env, history, l2_ready=True)
    assert tuple(item for item, _ in report["completed"] if item.channel == "l2") == planned


@pytest.mark.scenario("SC-CDP-TLB-PROTECT")
@pytest.mark.parametrize("blocker", ["clean", "gpf", "pf", "af", "pbmt1", "pbmt2", "ld", "mmio",
                                     "early-ld", "early-mmio"])
async def test_tlb_fault_pbmt_and_pmp_controls_block_only_the_target(cdp_prefetcher_env, blocker):
    """Compare clean translation to individual blockers and phase reversal.

    Stimulus and history
    Use identical accepted-page history for clean, gpf, pf, af,
    PBMT 1/2, PMP ld and PMP mmio variants, varying one field at a time.
    Pair opposite n+1/n+2 PMP attributes and include another clean page.

    Expected behavior and basis
    O-CDP-MAPPING gives the clean address and O-CDP-HISTORY/ISOLATION
    distinguish original UIDs. Blocking outcomes and n+2 consumption are
    CP-CDP-TLB-RESULT-PMP candidates. Combined fault priority and reserved
    PBMT values still need the producer and protection contract.

    First valid observation and binding
    At n+1 confirm the actual response, then bind matching
    entry physical-valid or discard/valid transition with actual PMP at n+2.

    Completion budget
    In 128 edges after PMP, reconcile each blocked UID to an
    observed discard and check no handshake for it. Require a real clean
    transfer and unaffected second page, retaining any unobserved release.
    """
    history = await start_filter(cdp_prefetcher_env, extra_groups=ENTRY_GROUPS)
    await train_hot_vpn(cdp_prefetcher_env, initialize=False)
    identity, accepted = await accept_candidate(cdp_prefetcher_env, history=history, wait=4)
    response = TlbResponse(identity.uid, PHYSICAL_PAGE, gpf=blocker == "gpf", pf=blocker == "pf",
                           af=blocker == "af", pbmt={"pbmt1": 1, "pbmt2": 2}.get(blocker, 0))
    addresses = (0x3040, 0x3080, 0x30C0)
    released = blocker not in ("clean", "early-ld", "early-mmio")
    planned = () if released else expect_candidate_handoffs(cdp_prefetcher_env, identity.uid, response, addresses)
    first = PmpResponse(ld=blocker == "early-ld", mmio=blocker == "early-mmio")
    second = PmpResponse(ld=blocker == "ld", mmio=blocker == "mmio")
    await filter_edge(cdp_prefetcher_env, history, CycleInputs(translation=response, pmp=first, l2_ready=True))
    consume = await filter_edge(cdp_prefetcher_env, history, CycleInputs(pmp=second, l2_ready=True))
    assert consume.edge == accepted.edge + 2 and consume.before.pmp == second
    mapped_entries(consume, addresses, response, released=released)
    report = await close_filter(cdp_prefetcher_env, history, l2_ready=True)
    assert tuple(item for item, _ in report["completed"] if item.channel == "l2") == planned


@pytest.mark.scenario("SC-CDP-TLB-REQUEST", "SC-CDP-TLB-MAP")
async def test_tlb_reloads_an_adjacent_page_and_preserves_alias_identity(cdp_prefetcher_env):
    """Hold two live pages, then replay a third VA that maps to a retired PA."""
    history = await start_filter(cdp_prefetcher_env, extra_groups=ENTRY_GROUPS + ("tlb_stage",))
    await train_hot_vpn(cdp_prefetcher_env, initialize=False)
    cdp_prefetcher_env.allow_l2_reordering()
    bases = (0x3040, 0x4040)
    pa_by_base = dict(zip(bases, (PHYSICAL_PAGE, PHYSICAL_PAGE + 4096), strict=True))
    first = cdp_prefetcher_env.expect_tlb_one_of("neighbor-first", tuple(TlbRequest(va) for va in bases))
    second = cdp_prefetcher_env.expect_tlb_one_of("neighbor-second", tuple(TlbRequest(va) for va in bases))
    await filter_edge(cdp_prefetcher_env, history, CycleInputs(enable=True, detections=(candidate_line("two-pages", *bases),)))
    for _ in range(24):
        await filter_edge(cdp_prefetcher_env, history)
    accepted = await filter_edge(cdp_prefetcher_env, history, CycleInputs(tlb_ready=True))
    assert accepted.tlb_fire and accepted.internal_after["tlb_stage"]["tlb_s1_valid"]
    assert len({entry["vline"] // 64 for entry in send_entries(accepted) if entry["valid"]}) == 2

    va_a = accepted.before.tlb_request.vaddr
    va_b, = set(bases) - {va_a}
    first_response = TlbResponse(first.uid, pa_by_base[va_a])
    second_response = TlbResponse(second.uid, pa_by_base[va_b])
    planned = set()
    for base, response in ((va_a, first_response), (va_b, second_response)):
        planned.update(expect_candidate_handoffs(cdp_prefetcher_env, response.uid, response, tuple(base + i * 64 for i in range(3))))

    next_accept = await filter_edge(cdp_prefetcher_env, history, CycleInputs(tlb_ready=True, translation=first_response))
    assert next_accept.tlb_fire and next_accept.before.tlb_request.vaddr == va_b
    first_pmp = await filter_edge(cdp_prefetcher_env, history, CycleInputs(translation=second_response))
    mapped_entries(first_pmp, tuple(va_a + i * 64 for i in range(3)), first_response, concurrent_filter=True)
    second_pmp = await filter_edge(cdp_prefetcher_env, history)
    mapped_entries(second_pmp, tuple(va_b + i * 64 for i in range(3)), second_response, concurrent_filter=True)
    for _ in range(24):
        await filter_edge(cdp_prefetcher_env, history, CycleInputs(l2_ready=True))
    assert {uid for uid, _ in cdp_prefetcher_env.history()["completed"] if uid.channel == "l2"} == planned

    alias_base = 0x8040
    alias, _ = await accept_candidate(cdp_prefetcher_env, history=history, address=alias_base, response_uid="alias-page")
    alias_response = TlbResponse(alias.uid, PHYSICAL_PAGE)
    alias_lines = tuple(alias_base + i * 64 for i in range(3))
    planned.update(expect_candidate_handoffs(cdp_prefetcher_env, alias.uid, alias_response, alias_lines))
    await filter_edge(cdp_prefetcher_env, history, CycleInputs(translation=alias_response))
    alias_pmp = await filter_edge(cdp_prefetcher_env, history)
    mapped_entries(alias_pmp, alias_lines, alias_response)
    report = await close_filter(cdp_prefetcher_env, history, l2_ready=True)
    assert tuple(uid for uid, _ in report["accepted"] if uid.channel == "tlb") == (first, second, alias)
    assert {uid for uid, _ in report["completed"] if uid.channel == "l2"} == planned


async def exercise_page_pair(cdp_prefetcher_env, history, name, bases, pa_pages, gap, l2_ready_pattern):
    """Resolve accepted pages from the preplanned map and check L2 by live virtual line."""
    lines = {base: tuple(base + i * 64 for i in range(3)) for base in bases}
    pages = dict(zip(bases, pa_pages, strict=True))
    expected_l2 = {
        addr: l2_handoff(addr, TlbResponse(name, pages[base]), depth=3)
        for base in bases for addr in lines[base]
    }
    assert len({item.physical_line for item in expected_l2.values()}) == len(expected_l2)
    accepted_l2 = {}
    stalled_virtual_lines = set()

    async def observe(frame=CycleInputs()):
        sample = await filter_edge(cdp_prefetcher_env, history, frame)
        send = sample.internal_before["send"]
        if sample.before.l2_request is not None:
            slot = send["result_slot"]
            entry = send_entries(sample)[slot]
            address = entry["vline"] * 64
            settled = send_entries(sample, after=True)[slot]
            assert entry["valid"] and entry["physical_valid"]
            assert address not in accepted_l2
            assert sample.before.l2_request == expected_l2[address], (name, sample.edge, address)
            if sample.l2_fire:
                assert send["release"] and not settled["valid"]
                accepted_l2[address] = sample.edge
            else:
                assert not send["release"]
                assert (settled["valid"], settled["vline"], settled["pline"]) == (
                    1, entry["vline"], entry["pline"],
                )
                stalled_virtual_lines.add(address)
        return sample

    choices = tuple(TlbRequest(base) for base in bases)
    first = cdp_prefetcher_env.expect_tlb_one_of(f"{name}-first", choices)
    second = cdp_prefetcher_env.expect_tlb_one_of(f"{name}-second", choices)
    await observe(CycleInputs(enable=True, detections=(candidate_line(name, *bases),)))
    held = []
    for _ in range(24):
        sample = await observe()
        assert not sample.tlb_fire and not sample.l2_fire
        if sample.before.tlb_request is not None:
            held.append(sample.before.tlb_request)
    first_fire = await observe(CycleInputs(tlb_ready=True))
    assert first_fire.tlb_fire and first_fire.internal_after["tlb_stage"]["tlb_s1_valid"]
    assert len(held) >= 2 and all(offer == first_fire.before.tlb_request for offer in held)
    all_lines = {addr // 64 for addr in expected_l2}
    assert {entry["vline"] for entry in send_entries(first_fire) if entry["valid"]} == all_lines

    first_va = first_fire.before.tlb_request.vaddr
    second_va, = set(bases) - {first_va}
    first_plan = TlbResponse(first.uid, pages[first_va])
    second_plan = TlbResponse(second.uid, pages[second_va])
    handoffs = {}
    for base, plan in ((first_va, first_plan), (second_va, second_plan)):
        handoffs.update(zip(lines[base], expect_candidate_handoffs(cdp_prefetcher_env, plan.uid, plan, lines[base]),
                           strict=True))

    between_accepts = []
    for elapsed in range(gap + 1):
        ready = elapsed == gap
        translation = first_plan if elapsed == 0 else None
        sample = await observe(CycleInputs(tlb_ready=ready, translation=translation))
        assert sample.before.tlb_request == TlbRequest(second_va) and sample.tlb_fire == ready
        between_accepts.append(sample)
    second_fire = between_accepts[-1]
    assert second_fire.edge == first_fire.edge + 1 + gap
    response = await observe(CycleInputs(translation=second_plan))
    assert response.edge == second_fire.edge + 1 and not response.tlb_fire
    first_pmp = (between_accepts + [response])[1]
    assert first_pmp.edge == first_fire.edge + 2
    mapped_entries(first_pmp, lines[first_va], first_plan, concurrent_filter=True)
    second_pmp = await observe()
    assert second_pmp.edge == second_fire.edge + 2
    mapped_entries(second_pmp, lines[second_va], second_plan, concurrent_filter=True)
    settled = send_entries(second_pmp, after=True)
    assert {entry["vline"] for entry in settled if entry["valid"] and entry["physical_valid"]} == all_lines

    for ready in l2_ready_pattern:
        assert not (await observe(CycleInputs(l2_ready=ready))).tlb_fire
    for _ in range(48):
        sample = await observe(CycleInputs(l2_ready=True))
        assert not sample.tlb_fire
        if set(accepted_l2) == set(expected_l2):
            break
    assert stalled_virtual_lines and stalled_virtual_lines <= set(accepted_l2)
    assert set(accepted_l2) == set(expected_l2)
    assert not any(entry["valid"] for entry in send_entries(sample, after=True))

    accepted = dict(cdp_prefetcher_env.history()["accepted"])
    responses = dict(cdp_prefetcher_env.history()["responses"])
    completed = dict(cdp_prefetcher_env.history()["completed"])
    for uid, fire in ((first, first_fire), (second, second_fire)):
        assert (accepted[uid], responses[uid], completed[uid]) == (fire.edge, fire.edge + 1, fire.edge + 2)
    for address, uid in handoffs.items():
        assert accepted[uid] == completed[uid] == accepted_l2[address]
    return (name, first_va, first_fire.edge, second_va, second_fire.edge, len(held),
            sorted(stalled_virtual_lines), sorted(accepted_l2.items()))


@pytest.mark.random
@pytest.mark.scenario("SC-CDP-TLB-REQUEST", "SC-CDP-TLB-MAP", "SC-CDP-L2-STALL")
async def test_seeded_adjacent_pages_and_l2_backpressure(cdp_prefetcher_env, cdp_prefetcher_seed, record_property):
    """Exercise adjacent and aliased PA pages while both virtual identities remain live."""
    rng = Random(cdp_prefetcher_seed)
    distinct_pages = tuple(page << 12 for page in rng.sample(range(1, 1 << 28), 2))
    alias_page = rng.randrange(1, 1 << 28) << 12
    alias_bases = [0x3000 + 64 * rng.randint(1, 29), 0x4000 + 64 * rng.randint(33, 61)]
    rng.shuffle(alias_bases)
    plans = (
        ("adjacent", (0x3F40, 0x4000), distinct_pages, 0, (False, True, False, True)),
        ("alias", tuple(alias_bases), (alias_page, alias_page), rng.randint(2, 8),
         (False, True, False) + tuple(bool(rng.getrandbits(1)) for _ in range(10))),
    )
    record_property("cdp_random_stimulus_seed", cdp_prefetcher_seed)
    record_property("cdp_tlb_plan", repr(plans))
    print("TLB/L2 seed and plan", cdp_prefetcher_seed, plans)

    history = await start_filter(cdp_prefetcher_env, extra_groups=ENTRY_GROUPS + ("tlb_stage",))
    await train_hot_vpn(cdp_prefetcher_env, initialize=False)
    cdp_prefetcher_env.allow_l2_reordering()
    for plan in plans:
        result = await exercise_page_pair(cdp_prefetcher_env, history, *plan)
        print("TLB/L2 completion", result)
        for _ in range(4):
            quiet = await filter_edge(cdp_prefetcher_env, history, CycleInputs(tlb_ready=True, l2_ready=True))
            assert quiet.before.tlb_request is None and quiet.before.l2_request is None
    report = await close_filter(cdp_prefetcher_env, history, l2_ready=True, budget=0)
    assert len(report["accepted"]) == len(report["completed"]) == 16
    assert len(report["responses"]) == 4
    assert report["outstanding"] == report["cancelled"] == ()


@pytest.mark.scenario("SC-CDP-TLB-RETRY", "SC-CDP-TLB-MAP", "SC-CDP-L2-STALL")
@pytest.mark.parametrize(
    "historical_pages,pages,bases",
    [
        pytest.param(
            (0xD55555555000, 0x2AAAAAAA9000),
            (PHYSICAL_PAGE, PHYSICAL_PAGE + 4096),
            (0x3040, 0x3100, 0x3200, 0x3300, 0x3400, 0x4000),
            id="pattern-a",
        ),
        pytest.param(
            (0x2AAAAAAA9000, 0xD55555555000),
            (PHYSICAL_PAGE + 4096, PHYSICAL_PAGE),
            (0x3040, 0x31C0, 0x3940, 0x3B80, 0x3F40, 0x4F40),
            id="pattern-b",
        ),
    ],
)
async def test_full_send_table_retries_then_maps_every_live_slot(cdp_prefetcher_env, historical_pages, pages, bases):
    """Exercise historical and added mapping patterns with independent ledgers."""
    history = await start_filter(cdp_prefetcher_env, extra_groups=ENTRY_GROUPS + ("tlb_stage",))
    historical_bases = (0x3040, 0x3100, 0x3200, 0x3300, 0x3400, 0x4000)
    await exercise_full_send_table(cdp_prefetcher_env, history, historical_pages, historical_bases)

    # Reset starts a second independent legal-history epoch for the added patterns.
    history = FilterHistory()
    await filter_edge(cdp_prefetcher_env, history, CycleInputs(reset=True))
    for _ in range(66):
        await filter_edge(cdp_prefetcher_env, history)
    await exercise_full_send_table(cdp_prefetcher_env, history, pages, bases)
    await cdp_prefetcher_env.finish(timeout_cycles=0, observe_cycles=2, require_quiet=True)


async def exercise_full_send_table(cdp_prefetcher_env, history, pages, bases, *, cdp_hit=False):
    expected_depth = 1 if cdp_hit else 3
    prior = cdp_prefetcher_env.history()
    await train_hot_vpn(cdp_prefetcher_env, initialize=False, address=bases[0])
    cdp_prefetcher_env.allow_l2_reordering()
    # Five degree-three bursts, then one final free slot. Partition every
    # line separately so the boundary may also lie inside a burst.
    planned = [base + offset for base in bases[:-1] for offset in (0, 64, 128)] + [bases[-1]]
    addresses = set(planned)
    assert len(addresses) == 16
    lines = {page: tuple(va for va in planned if va >> 12 == page)
             for page in sorted({va >> 12 for va in planned})}
    pa_pages = dict(zip(lines, pages, strict=True))
    expected_l2 = {
        va: l2_handoff(va, TlbResponse("planned", pa_pages[page]), depth=expected_depth)
        for page, page_lines in lines.items() for va in page_lines
    }
    attempts = {}
    handoffs = {}
    releases = {}

    async def observe(frame=CycleInputs()):
        sample = await filter_edge(cdp_prefetcher_env, history, frame)
        if sample.before.l2_request is not None:
            send = sample.internal_before["send"]
            slot = send["result_slot"]
            entry = send_entries(sample)[slot]
            va = entry["vline"] * 64
            assert entry["valid"] and entry["physical_valid"] and va not in releases
            assert sample.before.l2_request == expected_l2[va]
            settled = send_entries(sample, after=True)[slot]
            if sample.l2_fire:
                assert send["release"] and not settled["valid"]
                releases[va] = sample.edge
            else:
                assert not send["release"] and settled["valid"]
                assert (settled["vline"], settled["pline"]) == (entry["vline"], entry["pline"])
        return sample

    for base in bases:
        trigger = candidate_line(f"slot-fill-{base:x}", base)
        if cdp_hit:
            trigger = replace(trigger, hit=True, pf_source=9, depth=3)
        await observe(CycleInputs(enable=True, detections=(trigger,)))
        for _ in range(12):
            sample = await observe()
            assert not sample.tlb_fire and not sample.before.l2_request
    full = send_entries(sample, after=True)
    assert all(entry["valid"] for entry in full)
    assert all(entry["depth"] == expected_depth for entry in full)
    assert {entry["vline"] * 64 for entry in full} == addresses
    assert all(not entry["retry"] and not entry["physical_valid"] for entry in full)

    async def accept(label, remaining):
        choices = tuple(TlbRequest(va) for page in sorted(remaining) for va in lines[page])
        uid = cdp_prefetcher_env.expect_tlb_one_of(label, choices)
        for _ in range(48):
            held = await observe()
            if held.before.tlb_request is not None:
                break
        else:
            pytest.fail(f"{label}: no local offer for pages {remaining}")
        accepted = await observe(CycleInputs(tlb_ready=True))
        assert accepted.tlb_fire and accepted.before.tlb_request == held.before.tlb_request
        assert accepted.before.tlb_request in choices
        page = accepted.before.tlb_request.vaddr // 4096
        remaining.remove(page)
        return uid, accepted.edge, page

    remaining = set(lines)
    for index in range(len(lines)):
        uid, edge, page = await accept(f"full-first-{index}", remaining)
        missed = await observe(CycleInputs(translation=TlbResponse(uid.uid, 0, miss=True)))
        assert missed.edge == edge + 1 and not missed.before.l2_request
        attempts[uid] = (edge, missed.edge, missed.edge)
        before, after = send_entries(missed), send_entries(missed, after=True)
        for original, old, new in zip(full, before, after, strict=True):
            assert new["valid"] and new["vline"] == original["vline"] and not new["physical_valid"]
            if new["vline"] // 64 == page:
                assert not old["retry"] and (new["retry"], new["timer"]) == (1, 0)
            else:
                assert new["retry"] == old["retry"]
    last_page_slots = {slot for slot, entry in enumerate(full) if entry["vline"] // 64 == page}
    for elapsed in range(1, 12):
        sample = await observe()
        assert not sample.before.l2_request
        for slot, entry in enumerate(send_entries(sample, after=True)):
            assert entry["retry"] and entry["valid"] and not entry["physical_valid"]
            if slot in last_page_slots:
                assert entry["timer"] == min(elapsed, 10)

    remaining = set(lines)
    for index in range(len(lines)):
        uid, edge, page = await accept(f"full-retry-{index}", remaining)
        response = TlbResponse(uid.uid, pa_pages[page])
        page_handoffs = expect_candidate_handoffs(cdp_prefetcher_env, uid.uid, response, lines[page],
                                                   depth=expected_depth)
        handoffs.update(zip(lines[page], page_handoffs, strict=True))
        staged = await observe(CycleInputs(translation=response))
        consume = await observe()
        assert (staged.edge, consume.edge) == (edge + 1, edge + 2)
        mapped_entries(consume, lines[page], response, concurrent_filter=True)
        attempts[uid] = (edge, staged.edge, consume.edge)

    mapped = send_entries(consume, after=True)
    valid = {entry["vline"] * 64 for entry in mapped
             if entry["valid"] and entry["physical_valid"]}
    assert valid == addresses
    low_line_by_slot = []
    for allocated, entry in zip(full, mapped, strict=True):
        va = allocated["vline"] * 64
        requested_line = expected_l2[va]
        assert entry["valid"] and entry["physical_valid"]
        assert entry["vline"] == allocated["vline"]
        assert entry["pline"] == (requested_line.tag << 10) | requested_line.set
        low_line_by_slot.append((va, entry["pline"] & 0xFF))
    print("mapped VA and pTag[7:0] by slot", low_line_by_slot)
    for _ in range(96):
        drained = await observe(CycleInputs(tlb_ready=True, l2_ready=True))
        assert not drained.tlb_fire
        if set(releases) == addresses:
            break
    assert set(releases) == addresses
    assert not any(entry["valid"] for entry in send_entries(drained, after=True))
    for _ in range(4):
        quiet = await observe(CycleInputs(tlb_ready=True, l2_ready=True))
        assert not quiet.before.tlb_request and not quiet.before.l2_request
    history.require_complete()
    for _ in range(2):
        quiet = await cdp_prefetcher_env.cycle(CycleInputs(tlb_ready=True, l2_ready=True))
        assert not quiet.before.tlb_request and not quiet.before.l2_request
    report = cdp_prefetcher_env.history()
    accepted, responses, completed = (
        dict(report[key][len(prior[key]):]) for key in ("accepted", "responses", "completed")
    )
    assert responses == {uid: edges[1] for uid, edges in attempts.items()}
    assert accepted == {uid: edges[0] for uid, edges in attempts.items()} | {
        uid: releases[va] for va, uid in handoffs.items()
    }
    assert completed == {uid: edges[2] for uid, edges in attempts.items()} | {
        uid: releases[va] for va, uid in handoffs.items()
    }
    assert report["cancelled"] == report["outstanding"] == ()
    print("full table VA by slot, TLB events and L2 releases", [entry["vline"] * 64 for entry in full], attempts, releases)


@pytest.mark.scenario("SC-CDP-TLB-RETRY", "SC-CDP-TLB-MAP", "SC-CDP-L2-STALL")
async def test_positive_address_full_table_transport(cdp_prefetcher_env):
    """Change the tag of both adjacent pages without changing their line offsets.

    Use a low canonical positive VA below 2**38 and the positive Sv48 training
    prefix witnessed at L2Top. Check local stored identity and mapped delivery.
    No prediction about unsupported translation modes is needed.
    """
    select_internal(cdp_prefetcher_env, *FilterHistory.groups, *ENTRY_GROUPS, "tlb_stage")
    adjacent = (0x3040, 0x31C0, 0x3940, 0x3B80, 0x3F40, 0x4F40)
    patterns = [tuple(prefix + va for va in adjacent)
                for prefix in (0x3FFFE00000, 0x1F8000, 0x8000000000, 0x1000)]
    patterns.extend((
        (0x4040, 0x4F80, 0x6040, 0x7F80, 0x8140, 0x8340),
        (0x4040, 0x4140, 0x4240, 0x4FC0, 0x6040, 0x6340),
        (0x4040, 0x4140, 0x4FC0, 0x5340, 0x6440, 0x7440),
        (0x4040, 0x4140, 0x4240, 0x5340, 0x6440, 0x7440),
    ))
    # Extend the positive-dual-miss page pair to sixteen distinct lines.
    # Repeat with a qualified CDP hit to contrast P-DETECT depths 3 and 1.
    upper = tuple(0x7FFFFFFFC000 + offset for offset in (0x80, 0x1C0, 0x940, 0xB80, 0xFC0, 0x1F40))
    for bases, hit in [(pattern, False) for pattern in patterns] + [(upper, False), (upper, True)]:
        history = FilterHistory()
        await filter_edge(cdp_prefetcher_env, history, CycleInputs(reset=True))
        for _ in range(66):
            await filter_edge(cdp_prefetcher_env, history)
        pages = sorted({(base + delta) >> 12 for base in bases for delta in (0, 64, 128)})
        mapping = tuple(0x80008000 + i * 4096 for i in range(len(pages)))
        await exercise_full_send_table(cdp_prefetcher_env, history, mapping, bases, cdp_hit=hit)
    await cdp_prefetcher_env.finish(timeout_cycles=0, observe_cycles=2, require_quiet=True)
