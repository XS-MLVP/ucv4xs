"""Shared transaction-level helpers for LoadQueueReplay scenario tests.

These helpers build legal transaction records, drive bounded raw hint/redirect
windows through the environment's single driver, and collect/compare replay
responses against the independent transaction ledger.  They never read DUT
internal state.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any, Iterable, Mapping, Sequence

from env.transactions import (
    AllocRequest,
    CAUSE_BC,
    CAUSE_DM,
    CAUSE_DR,
    CAUSE_FF,
    CAUSE_MA,
    CAUSE_MF,
    CAUSE_NK,
    CAUSE_RAR,
    CAUSE_RAW,
    CAUSE_SMF,
    CAUSE_TM,
    CAUSE_UNCACHE,
    CAUSE_WF,
    EnqRequest,
    LQ_ENTRIES,
    LOAD_QUEUE_REPLAY_SIZE,
    LqPtr,
    RepInfo,
    RobPtr,
    SqPtr,
    Uid,
    assert_replay_payload,
    expected_replay_payload,
    minimal_alloc,
    minimal_direct_enq,
)


def owner_alloc_values(
    lane: int,
    rob_value: int,
    lq_value: int,
    *,
    rob_flag: int = 0,
    is_former: int = 0,
    lq_flag: int = 0,
) -> AllocRequest:
    return minimal_alloc(
        lane=lane,
        rob_idx=RobPtr(flag=rob_flag, value=rob_value, is_former=is_former),
        lq_idx=LqPtr(flag=lq_flag, value=lq_value),
    )


def owner_alloc_seq(
    lane: int,
    seq: int,
    *,
    is_former: int = 0,
    rob_flag: int | None = None,
    lq_flag: int | None = None,
) -> AllocRequest:
    """Unique owner identity from a monotonically increasing sequence number."""
    rob_value = (seq * 7 + 0x11) & 0xFF
    lq_value = (seq * 5 + 0x13) % LQ_ENTRIES
    rf = ((seq // 37) & 1) if rob_flag is None else rob_flag
    lf = ((seq // 24) & 1) if lq_flag is None else lq_flag
    return owner_alloc_values(
        lane,
        rob_value,
        lq_value,
        rob_flag=rf,
        is_former=is_former,
        lq_flag=lf,
    )


def build_enq(
    slot: int,
    rob_idx: RobPtr,
    lq_idx: LqPtr,
    cause: int | None,
    *,
    lane: int = 0,
    need_rep: int | None = None,
    is_load_replay: int = 0,
    valid: int = 1,
    mshr_id: int = 0,
    data_inv_sq_idx: SqPtr | None = None,
    addr_inv_sq_idx: SqPtr | None = None,
    last_beat: int = 0,
    tlb_id: int = 0,
    tlb_full: int = 0,
    rep_from_unalign_head: int = 0,
    vaddr: int = 0x40,
    mask: int = 0,
    nc: int = 0,
    special_mode_request: int = 0,
    isvec: int = 0,
    aligned_type: int = 0,
    handled_by_mshr: int = 0,
    uop_overrides: Mapping[str, Any] | None = None,
) -> EnqRequest:
    zero_sq = SqPtr(first_flag=0, second_flag=0, value=0)
    if need_rep is None:
        need_rep = 1 if cause is not None else 0
    base = minimal_direct_enq(
        slot=slot, lane=lane, rob_idx=rob_idx, lq_idx=lq_idx, vaddr=vaddr
    )
    uop = base.uop
    if uop_overrides:
        uop = replace(uop, **dict(uop_overrides))
    rep = RepInfo(
        mshr_id=mshr_id,
        data_inv_sq_idx=zero_sq if data_inv_sq_idx is None else data_inv_sq_idx,
        addr_inv_sq_idx=zero_sq if addr_inv_sq_idx is None else addr_inv_sq_idx,
        last_beat=last_beat,
        need_rep=need_rep,
        cause=cause,
        tlb_id=tlb_id,
        tlb_full=tlb_full,
        rep_from_unalign_head=rep_from_unalign_head,
    )
    return EnqRequest(
        lane=lane,
        valid=valid,
        sched_index=slot,
        rob_idx=rob_idx,
        lq_idx=lq_idx,
        is_load_replay=is_load_replay,
        uop=uop,
        vaddr=vaddr,
        mask=mask,
        nc=nc,
        special_mode_request=special_mode_request,
        isvec=isvec,
        aligned_type=aligned_type,
        handled_by_mshr=handled_by_mshr,
        rep_info=rep,
    )


def completion_request(
    env: Any,
    slot: int,
    *,
    lane: int = 0,
    need_rep: int = 0,
    cause: int | None = None,
) -> EnqRequest:
    """Build a legal isLoadReplay=1 feedback for an owned slot."""
    rec = env.ledger.slot_record(slot)
    base = rec.last_enq
    if base is None:
        raise AssertionError(f"slot {slot} has no accepted enqueue record")
    return build_enq(
        slot,
        base.rob_idx,
        base.lq_idx,
        cause,
        lane=lane,
        need_rep=need_rep,
        is_load_replay=1,
        mshr_id=base.rep_info.mshr_id,
        data_inv_sq_idx=base.rep_info.data_inv_sq_idx,
        addr_inv_sq_idx=base.rep_info.addr_inv_sq_idx,
        last_beat=base.rep_info.last_beat,
        tlb_id=base.rep_info.tlb_id,
        tlb_full=base.rep_info.tlb_full,
        rep_from_unalign_head=base.rep_info.rep_from_unalign_head,
        vaddr=base.vaddr,
        mask=base.mask,
        nc=base.nc,
        special_mode_request=base.special_mode_request,
        isvec=base.isvec,
        aligned_type=base.aligned_type,
        handled_by_mshr=base.handled_by_mshr,
        uop_overrides=base.uop.as_dict(),
    )


def lq_add(ptr: LqPtr, delta: int) -> LqPtr:
    """Independent 120-entry LqPtr ring addition."""
    total = int(ptr.flag) * LQ_ENTRIES + int(ptr.value) + int(delta)
    total %= 2 * LQ_ENTRIES
    return LqPtr(flag=total // LQ_ENTRIES, value=total % LQ_ENTRIES)


def redirect_ports(rob_idx: RobPtr, *, level: int = 1) -> dict[str, int]:
    return {
        "io_redirect_valid": 1,
        "io_redirect_bits_level": int(level),
        "io_redirect_bits_robIdx_flag": int(rob_idx.flag),
        "io_redirect_bits_robIdx_value": int(rob_idx.value),
        "io_redirect_bits_robIdx_isFormer": int(rob_idx.is_former),
    }


async def step_cycle(
    env: Any,
    *,
    ready: Sequence[int] | None = None,
    raw: Mapping[str, int] | None = None,
    raw_clear: Iterable[str] | None = None,
):
    if raw:
        env.set_inputs(**dict(raw))
    out = await env.drive_cycle(ready=ready)
    if raw_clear:
        env.set_inputs(**{port: 0 for port in raw_clear})
    elif raw:
        env.set_inputs(**{port: 0 for port in raw})
    return out


async def pulse(env: Any, *, ready: Sequence[int] | None = None, **raw: int):
    return await step_cycle(env, ready=ready, raw=raw)


async def drive_with_raw(
    env: Any,
    *,
    allocs: Sequence[AllocRequest] = (),
    enqs: Sequence[EnqRequest] = (),
    ready: Sequence[int] | None = None,
    raw: Mapping[str, int] | None = None,
):
    if raw:
        env.set_inputs(**dict(raw))
    out = await env.drive_cycle(allocs=allocs, enqs=enqs, ready=ready)
    if raw:
        env.set_inputs(**{port: 0 for port in raw})
    return out


async def pulse_redirect(
    env: Any,
    rob_idx: RobPtr,
    *,
    level: int = 1,
    ready: Sequence[int] | None = None,
):
    return await drive_with_raw(
        env, ready=ready, raw=redirect_ports(rob_idx, level=level)
    )


async def fill_slots(
    env: Any,
    count: int,
    *,
    uid_start: int = 1,
    ready: Sequence[int] = (1, 1, 1),
    alloc_factory: Any = None,
) -> list[tuple[int, AllocRequest]]:
    """Allocate fresh slots with an independent FreeList window model.

    Assumes the caller left the pool empty and waited for refill (or starts
    from the post-reset 6-slot window).  Uses only observed allocIndex values
    and the independent window/refill count model for legal pacing.
    """
    allocated = len(env.ledger.slots)
    if allocated != 0:
        raise AssertionError("fill_slots expects an empty pool")
    window = min(6, LOAD_QUEUE_REPLAY_SIZE)
    result: list[tuple[int, AllocRequest]] = []
    seq = uid_start
    while len(result) < count:
        if window == 0:
            await env.drive_cycle(ready=ready)
            free_pre = LOAD_QUEUE_REPLAY_SIZE - allocated - window
            refill = min(6 - window, 3, max(0, free_pre))
            window += refill
            continue
        k = min(3, window, count - len(result))
        if alloc_factory is None:
            reqs = [owner_alloc_seq(lane, seq + lane) for lane in range(k)]
        else:
            reqs = [alloc_factory(seq + lane, lane) for lane in range(k)]
        seq += k
        pre_count = len(env.ledger.slots)
        out = await env.alloc(*reqs)
        slots = [out.slot(req.lane) for req in reqs]
        assert len(set(slots)) == len(slots), f"duplicate same-cycle slots: {slots}"
        for slot in slots:
            assert 0 <= slot < LOAD_QUEUE_REPLAY_SIZE, f"illegal alloc slot {slot}"
            assert slot not in {s for s, _ in result}, "allocated duplicate live slot"
        assert out.sample.output("io_lqFull") == (
            1 if pre_count == LOAD_QUEUE_REPLAY_SIZE else 0
        )
        assert out.sample.output("io_replayAllocate") == (1 if pre_count > 0 else 0)
        free_pre = LOAD_QUEUE_REPLAY_SIZE - allocated - window
        refill = min(6 - window, 3, max(0, free_pre))
        window = window - k + refill
        allocated += k
        result.extend(zip(slots, reqs))
    return result


async def enqueue_slots(
    env: Any,
    items: Sequence[tuple[int, AllocRequest]],
    cause: int = CAUSE_DR,
    *,
    ready: Sequence[int] = (0, 0, 0),
    raw: Mapping[str, int] | None = None,
    **kwargs: Any,
):
    """Enqueue each (slot, alloc) item on lane 0 one per cycle."""
    outcomes = []
    for slot, alloc in items:
        req = build_enq(slot, alloc.rob_idx, alloc.lq_idx, cause, **kwargs)
        outcomes.append(await drive_with_raw(env, enqs=[req], ready=ready, raw=raw))
    return outcomes


async def collect_fires(
    env: Any,
    expected_slots: Iterable[int],
    *,
    ready: Sequence[int] = (1, 1, 1),
    max_cycles: int = 120,
    check_payload: bool = True,
) -> dict[int, Any]:
    expected = set(expected_slots)
    seen: dict[int, Any] = {}
    for _ in range(max_cycles):
        out = await env.drive_cycle(ready=ready)
        for response in out.responses:
            slot = response.replay_queue_idx
            assert slot in expected, (
                f"unexpected replay response for slot {slot}, expected {sorted(expected)}"
            )
            assert slot not in seen, f"slot {slot} replayed more than once"
            assert response.lane == slot % 3, (
                f"lane {response.lane} carries slot {slot}"
            )
            if check_payload:
                env.check_replay(response, slot=slot)
            seen[slot] = response
        if len(seen) == len(expected):
            return seen
    raise AssertionError(
        f"missing replay responses within {max_cycles} cycles: "
        f"missing={sorted(expected - set(seen))}"
    )


async def expect_slot_fire(
    env: Any,
    slot: int,
    *,
    timeout_cycles: int = 12,
    ready: Sequence[int] = (1, 1, 1),
    check_payload: bool = True,
):
    for _ in range(timeout_cycles):
        out = await env.drive_cycle(ready=ready)
        for response in out.responses:
            assert response.replay_queue_idx == slot, (
                f"unexpected replay for slot {response.replay_queue_idx}, wanted {slot}"
            )
            assert response.lane == slot % 3
            if check_payload:
                env.check_replay(response, slot=slot)
            return response
    raise AssertionError(f"slot {slot} did not fire within {timeout_cycles} cycles")


async def assert_slots_never_selected(
    env: Any,
    slots: Iterable[int],
    cycles: int,
    *,
    ready: Sequence[int] = (1, 1, 1),
    allow_fires: Iterable[int] = (),
) -> list[Any]:
    forbidden = set(slots)
    allowed = set(allow_fires)
    samples = []
    for _ in range(cycles):
        out = await env.drive_cycle(ready=ready)
        sample = out.sample
        for lane in range(3):
            if sample.output(f"io_replay_{lane}_valid"):
                idx = sample.output(f"io_replay_{lane}_bits_replayQueueIdx")
                assert idx not in forbidden, (
                    f"cycle {sample.cycle}: forbidden slot {idx} became valid on lane {lane}"
                )
        for response in out.responses:
            assert response.replay_queue_idx not in forbidden, (
                f"cycle {response.cycle}: forbidden slot {response.replay_queue_idx} fired"
            )
            if allowed:
                assert response.replay_queue_idx in allowed, (
                    f"cycle {response.cycle}: unexpected fire slot {response.replay_queue_idx}"
                )
        samples.append(sample)
    return samples


async def complete_all(
    env: Any,
    slots: Iterable[int],
    *,
    ready: Sequence[int] = (0, 0, 0),
):
    """Complete slots normally using up to 3 lanes per cycle."""
    requested = list(slots)
    pending = list(requested)
    while pending:
        batch = pending[:3]
        reqs = [
            completion_request(env, slot, lane=lane)
            for lane, slot in enumerate(batch)
        ]
        out = await env.drive_cycle(enqs=reqs, ready=ready)
        for lane in range(len(batch)):
            assert out.enq_events[lane].accepted, (
                f"completion rejected for slot {batch[lane]}"
            )
        pending = pending[3:]
    for slot in requested:
        assert slot not in env.ledger.slots, f"slot {slot} was not released"
    return env.obligations()


async def enter_special_mode(
    env: Any,
    rob_idx: RobPtr,
    *,
    cycles: int = 2055,
    is_load: int = 1,
):
    """Hold ROB head identity/load steady long enough to enter specialMode."""
    env.set_inputs(
        io_robHeadPtr_flag=rob_idx.flag,
        io_robHeadPtr_value=rob_idx.value,
        io_robHeadPtr_isFormer=rob_idx.is_former,
        io_robHeadIsLoad=int(is_load),
    )
    await env.step(cycles)
    return env.checker.samples


async def enqueue_batched(
    env: Any,
    items: Sequence[tuple[int, AllocRequest]],
    cause: int = CAUSE_DR,
    *,
    ready: Sequence[int] = (0, 0, 0),
    **kwargs: Any,
):
    """Enqueue items up to 3 lanes per cycle with legal per-slot identities."""
    pending = list(items)
    outcomes = []
    while pending:
        batch = pending[:3]
        reqs = [
            build_enq(
                slot,
                alloc.rob_idx,
                alloc.lq_idx,
                cause,
                lane=lane,
                **kwargs,
            )
            for lane, (slot, alloc) in enumerate(batch)
        ]
        out = await env.drive_cycle(enqs=reqs, ready=ready)
        for lane in range(len(batch)):
            assert out.enq_events[lane].accepted, (
                f"enqueue rejected for slot {batch[lane][0]}"
            )
        outcomes.append(out)
        pending = pending[3:]
    return outcomes


async def reset_env(env):
    """Reset DUT and zero all persistent raw inputs used by scenario tests."""
    ports = {
        "io_robHeadPtr_flag": 0,
        "io_robHeadPtr_value": 0,
        "io_robHeadPtr_isFormer": 0,
        "io_robHeadIsLoad": 0,
        "io_ldWbPtr_flag": 0,
        "io_ldWbPtr_value": 0,
        "io_rarFull": 0,
        "io_rawFull": 0,
        "io_sqEmpty": 0,
        "io_sqDeqPtr_first_flag": 0,
        "io_sqDeqPtr_second_flag": 0,
        "io_sqDeqPtr_value": 0,
        "io_physicalUpperSqIdx_first_flag": 0,
        "io_physicalUpperSqIdx_second_flag": 0,
        "io_physicalUpperSqIdx_value": 0,
        "io_stAddrReadySqPtr_first_flag": 0,
        "io_stAddrReadySqPtr_second_flag": 0,
        "io_stAddrReadySqPtr_value": 0,
        "io_stDataReadySqPtr_first_flag": 0,
        "io_stDataReadySqPtr_second_flag": 0,
        "io_stDataReadySqPtr_value": 0,
        "io_redirect_valid": 0,
        "io_redirect_bits_level": 0,
        "io_redirect_bits_robIdx_flag": 0,
        "io_redirect_bits_robIdx_value": 0,
        "io_redirect_bits_robIdx_isFormer": 0,
        "io_mmioWakeup_valid": 0,
        "io_mmioWakeup_bits_flag": 0,
        "io_mmioWakeup_bits_value": 0,
        "io_ncWakeup_valid": 0,
        "io_ncWakeup_bits_flag": 0,
        "io_ncWakeup_bits_value": 0,
        "io_tlb_hint_resp_valid": 0,
        "io_tlb_hint_resp_bits_id": 0,
        "io_tlb_hint_resp_bits_replay_all": 0,
        "io_fast_tlb_hint_valid": 0,
        "io_fast_tlb_hint_bits_id": 0,
    }
    for lane in range(2):
        ports[f"io_loadWakeup_{lane}_valid"] = 0
        ports[f"io_loadWakeup_{lane}_bits_mshrId"] = 0
        ports[f"io_storeAddrWakeup_{lane}_valid"] = 0
        ports[f"io_storeAddrWakeup_{lane}_bits_sqIdx_first_flag"] = 0
        ports[f"io_storeAddrWakeup_{lane}_bits_sqIdx_second_flag"] = 0
        ports[f"io_storeAddrWakeup_{lane}_bits_sqIdx_value"] = 0
        ports[f"io_storeDataWakeup_{lane}_valid"] = 0
        ports[f"io_storeDataWakeup_{lane}_bits_sqIdx_first_flag"] = 0
        ports[f"io_storeDataWakeup_{lane}_bits_sqIdx_second_flag"] = 0
        ports[f"io_storeDataWakeup_{lane}_bits_sqIdx_value"] = 0
        ports[f"io_storeDataWrite_{lane}_valid"] = 0
        ports[f"io_storeDataWrite_{lane}_bits_first_flag"] = 0
        ports[f"io_storeDataWrite_{lane}_bits_second_flag"] = 0
        ports[f"io_storeDataWrite_{lane}_bits_value"] = 0
        ports[f"io_l2_hint_{lane}_valid"] = 0
        ports[f"io_l2_hint_{lane}_bits_sourceId"] = 0
        ports[f"io_l2_hint_{lane}_bits_isKeyword"] = 0
    for idx in range(64):
        ports[f"io_stAddrReadyVec_{idx}"] = 0
        ports[f"io_stDataReadyVec_{idx}"] = 0
    env.set_inputs(**ports)
    await env.reset()
