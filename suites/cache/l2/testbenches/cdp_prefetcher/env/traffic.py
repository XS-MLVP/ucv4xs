"""Controlled local peer histories for exercising the native transaction API."""

from ..checker import DetectionHistory, FilterHistory
from ..model import l2_handoff
from ..transactions import CycleInputs, Detection, TlbRequest, TlbResponse, Training

HOT_ADDRESS = 0x3040
PHYSICAL_PAGE = 0xCAFE3000


def training(uid, *, address=HOT_ADDRESS, tag=0, set_index=0, evict_tag=0,
             evict_set=0, filter_hit=False, filter_evict=False):
    return Training(
        uid=uid, tag=tag, set=set_index, vaddr=address // 64, need_t=False, source=0,
        hit=True, prefetched=True, pf_source=9, req_source=0, evict_tag=evict_tag,
        evict_set=evict_set, vpn_valid=not (filter_hit or filter_evict),
        filter_hit=filter_hit, filter_evict=filter_evict, is_cdp=True, is_other=False,
    )


def detection(uid, lane, marker, *, depth=0, source=0, hit=False):
    # Tagged data words have bit 0 set so they stay outside the candidate probe.
    words = tuple(((marker * 8 + slot) << 2) | 1 for slot in range(8))
    return Detection(uid, lane, b"".join(word.to_bytes(8, "little") for word in words),
                     depth, source, hit)


def candidate_line(uid, *addresses, lane=0):
    words = b"".join(address.to_bytes(8, "little") for address in addresses)
    return Detection(uid, lane, words.ljust(64, b"\0"), 0, 0, False)


def select_internal(env, *groups):
    assert not (missing := env.observe_internal(*groups)), missing


def select_detection(env, *, slots=False):
    groups = [f"detect{lane}" for lane in range(4)]
    if slots:
        groups.extend(f"slot{lane}" for lane in range(4))
    select_internal(env, *groups)
    return DetectionHistory(slots=slots)


async def detect_edge(env, history, *detections, enable=True):
    sample = await env.cycle(CycleInputs(enable=enable, detections=detections))
    history.observe(sample, detections)
    return sample


async def drain_detection(env, history, budget):
    for _ in range(budget):
        await detect_edge(env, history, enable=False)
    history.require_complete()
    return await env.finish(timeout_cycles=0, observe_cycles=2, require_quiet=True)


async def train_hot_vpn(env, *, address=HOT_ADDRESS, history=None, initialize=True):
    """Replay the fixture's native-observed hot-entry setup through VPN training."""
    if initialize:
        await env.reset()
        await env.advance(128)
    for i in range(136):
        frame = CycleInputs(enable=True, vpn=training(f"hot-{i}", address=address))
        if history is None:
            await env.cycle(frame)
            await env.advance(5)
        else:
            history.observe(await env.cycle(frame), frame.vpn)
            for _ in range(5):
                history.observe(await env.cycle())
    await env.advance(24)


async def filter_edge(env, history, frame=CycleInputs()):
    sample = await env.cycle(frame)
    history.observe(sample, frame.filtering)
    return sample


async def start_filter(env, *, sweep_edges=66, extra_groups=()):
    select_internal(env, *FilterHistory.groups, *extra_groups)
    history = FilterHistory()
    await filter_edge(env, history, CycleInputs(reset=True))
    for _ in range(sweep_edges):
        await filter_edge(env, history)
    return history


def filter_training(uid, tag, set_index, *, evict=False, used=True):
    # A distinguishable demand address accompanies eviction to expose key swaps.
    return training(uid, tag=tag ^ (0x100 if evict else 0), set_index=set_index,
                    evict_tag=tag, evict_set=set_index,
                    filter_hit=used, filter_evict=evict)


async def send_filter_training(env, history, *items, spacing=7):
    for item in items:
        await filter_edge(env, history, CycleInputs(enable=True, filtering=item))
        for _ in range(spacing):
            await filter_edge(env, history)


async def accept_candidate(env, *, history=None, address=HOT_ADDRESS, response_uid="tlb-first",
                           wait=0, ready_on_first=False):
    expected = TlbRequest(address)
    uid = env.expect_tlb(response_uid, expected)
    frame = CycleInputs(enable=True, detections=(candidate_line("candidate-" + response_uid, address),))

    async def cycle(frame):
        return (await env.cycle(frame) if history is None else
                await filter_edge(env, history, frame))

    await cycle(frame)
    for _ in range(48):
        sample = await cycle(CycleInputs(tlb_ready=ready_on_first))
        if sample.before.tlb_request is not None:
            assert sample.before.tlb_request == expected and sample.tlb_fire == ready_on_first
            if ready_on_first:
                return uid, sample
            break
    else:
        raise AssertionError(f"{response_uid}: no TLB offer for {address:#x} within 48 edges")
    for _ in range(wait):
        held = await cycle(CycleInputs())
        assert held.before.tlb_request == expected and not held.tlb_fire
    accepted = await cycle(CycleInputs(tlb_ready=True))
    assert accepted.tlb_fire and accepted.before.tlb_request == expected
    return uid, accepted


def expect_candidate_handoffs(env, uid, response, addresses, *, depth=3):
    return tuple(env.expect_l2(f"{uid}/l2/{address:#x}", l2_handoff(address, response, depth))
                 for address in addresses)


async def close_filter(env, history, *, l2_ready=False, budget=24):
    for _ in range(budget):
        await filter_edge(env, history, CycleInputs(l2_ready=l2_ready))
    history.require_complete()
    report = await env.finish(timeout_cycles=0, observe_cycles=2, require_quiet=False)
    print("filter compared accepts", [(edge, owner, row, getattr(uid, "uid", uid))
                                       for edge, owner, row, uid in history.accepted],
          "consumption edges", [entry[0] for entry in history.consumed],
          "writes", history.writes, "block edges", history.blocks[:20], "results", history.results,
          "completed", report["completed"])
    return report


ENTRY_GROUPS = tuple(f"entry{slot}" for slot in range(16))


def send_entries(sample, *, after=False):
    data = sample.internal_after if after else sample.internal_before
    return tuple(data[group] for group in ENTRY_GROUPS)


def mapped_entries(sample, vaddrs, response, *, released=False, concurrent_filter=False):
    from ..model import physical_line

    before = send_entries(sample)
    after = send_entries(sample, after=True)
    expected = {va // 64: physical_line(va, response) if not released else None for va in vaddrs}
    matching = {slot: entry for slot, entry in enumerate(before)
                if entry["valid"] and entry["vline"] in expected}
    assert {entry["vline"] for entry in matching.values()} == set(expected), (sample.edge, matching)
    for slot, entry in matching.items():
        settled = after[slot]
        if released:
            assert not settled["valid"], (sample.edge, slot, entry, settled)
        else:
            assert (settled["valid"], settled["physical_valid"], settled["pline"]) == (
                1, 1, expected[entry["vline"]],
            ), (sample.edge, slot, entry, settled, expected[entry["vline"]])
    fields = ("valid", "vline", "depth", "physical_valid", "pline", "retry", "timer") if concurrent_filter else before[0].keys()
    assert all(all(entry[field] == after[slot][field] for field in fields)
               for slot, entry in enumerate(before) if entry["valid"] and entry["vline"] not in expected), (
        sample.edge, before, after,
    )
    print("translation consumed", sample.edge,
          [(slot, entry["vline"], expected[entry["vline"]], after[slot]["valid"],
            after[slot]["physical_valid"], after[slot]["pline"]) for slot, entry in matching.items()])
