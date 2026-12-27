"""Shared real-DUT transaction helpers for active scenario tests."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from suites.cache.l2.testbenches.v_best_offset_prefetch.env import (
    TlbRequest,
    TlbResponse,
    TrainingRequest,
)
from suites.cache.l2.testbenches.v_best_offset_prefetch.model import (
    DELAY_ENTRIES,
    LINE_BITS,
    TEACHER_CANDIDATE_COUNT,
    TEACHER_OFFSETS,
    TEACHER_SCORE_MAX,
    mask_for,
    recent_write_key,
    sign_extend,
    wrap_bits,
)


@dataclass(frozen=True)
class TlbExchange:
    request: TlbRequest
    response_cycle: int
    response: TlbResponse


@dataclass(frozen=True)
class _MbistTarget:
    prefix: str
    addr_width: int
    data_width: int
    hold_name: str


MBIST_TARGETS: dict[str, _MbistTarget] = {
    "recent_request_table": _MbistTarget(
        "boreChildrenBd_bore", 9, 13, "sigFromSrams_bore_ram_hold"
    ),
    "student_filter_0": _MbistTarget(
        "boreChildrenBd_bore_1", 7, 64, "sigFromSrams_bore_1_ram_hold"
    ),
    "student_filter_1": _MbistTarget(
        "boreChildrenBd_bore_2", 7, 64, "sigFromSrams_bore_2_ram_hold"
    ),
    "student_filter_2": _MbistTarget(
        "boreChildrenBd_bore_3", 7, 64, "sigFromSrams_bore_3_ram_hold"
    ),
    "student_filter_3": _MbistTarget(
        "boreChildrenBd_bore_4", 7, 64, "sigFromSrams_bore_4_ram_hold"
    ),
}


def request(
    vaddr: int,
    *,
    tag: int = 0x13579BDF,
    set_index: int = 0x155,
    need_t: int = 1,
    source: int = 0xA5,
) -> TrainingRequest:
    return TrainingRequest(
        tag=tag,
        set_index=set_index,
        need_t=need_t,
        source=source,
        vaddr=vaddr,
    )


def request_fields(item: TrainingRequest) -> dict[str, int]:
    return {
        "tag": item.tag,
        "set_index": item.set_index,
        "need_t": item.need_t,
        "source": item.source,
        "vaddr": item.vaddr,
    }


async def prime_teacher_offset(
    v_best_offset_prefetch_env: Any,
    *,
    target_vaddr: int = 0x12345678910,
    committed_offset: int = 0x20,
) -> int:
    """Reach the independently predicted 0x20 teacher commit on the real DUT.

    The seed training writes ``target_vaddr - signed(offset)`` into the recent
    table through delayed feedback.  Repeated training at ``target_vaddr`` then
    hits that one candidate once per 72-entry teacher round until its score
    saturates at 31 and the phase commits.
    """

    assert committed_offset in TEACHER_OFFSETS
    signed_offset = sign_extend(committed_offset, 10)
    prep_vaddr = (target_vaddr - signed_offset) & mask_for(44)
    target = request(target_vaddr)
    prep = TrainingRequest(
        tag=target.tag,
        set_index=target.set_index,
        need_t=target.need_t,
        source=target.source,
        vaddr=prep_vaddr,
    )

    await v_best_offset_prefetch_env.reset(hold_cycles=2, scan_cycles=256)
    await v_best_offset_prefetch_env.step(0, io_pfCtrlOfDelayLatency=1)
    prep_accepted = await v_best_offset_prefetch_env.offer_training(prep, timeout_cycles=32)
    assert prep_accepted.request == prep
    await v_best_offset_prefetch_env.step(6)

    hit_slot = TEACHER_OFFSETS.index(committed_offset)
    first_hit_event = hit_slot + 1
    final_hit_event = (
        first_hit_event
        + (TEACHER_SCORE_MAX - 1) * TEACHER_CANDIDATE_COUNT
    )
    streamed = await v_best_offset_prefetch_env.stream_training(
        target,
        accepted_count=final_hit_event - 1,
        timeout_cycles=5000,
    )
    assert len(streamed) == final_hit_event - 1
    await v_best_offset_prefetch_env.step(8)
    return committed_offset


async def wait_for_new_tlb_request(
    v_best_offset_prefetch_env: Any,
    *,
    before_count: int,
    timeout_cycles: int = 32,
) -> TlbRequest | None:
    for _ in range(timeout_cycles):
        await v_best_offset_prefetch_env.step(1)
        current = v_best_offset_prefetch_env.session_tlb_requests()
        if len(current) > before_count:
            return current[-1]
    return None


async def send_aligned_tlb_response(
    v_best_offset_prefetch_env: Any,
    response: TlbResponse | Mapping[str, int],
) -> TlbExchange | tuple[int, Any]:
    """Send one response at the inferred s3 alignment for the latest request.

    The environment records the registered TLB request on the edge after the
    arbiter grant.  Driving the response at the immediately following falling
    edge samples it on the matching s3 request-fire edge.
    """

    response_cycle = v_best_offset_prefetch_env.cycle + 1
    snapshot = await v_best_offset_prefetch_env.send_tlb_response(response)
    return response_cycle, snapshot


async def send_response_for_request(
    v_best_offset_prefetch_env: Any,
    tlb_request: TlbRequest,
    response: TlbResponse | Mapping[str, int],
) -> TlbExchange:
    normalized = (
        response
        if isinstance(response, TlbResponse)
        else TlbResponse.from_mapping(response)
    )
    response_cycle, _ = await send_aligned_tlb_response(v_best_offset_prefetch_env, normalized)
    return TlbExchange(
        request=tlb_request,
        response_cycle=response_cycle,
        response=normalized,
    )


async def drain_outputs(
    v_best_offset_prefetch_env: Any,
    *,
    expected_count: int,
    timeout_cycles: int = 64,
) -> list[Any]:
    start = len(v_best_offset_prefetch_env.session_outputs())
    if expected_count > 0:
        for _ in range(timeout_cycles):
            await v_best_offset_prefetch_env.step(1, io_req_ready=1)
            if len(v_best_offset_prefetch_env.session_outputs()) - start >= expected_count:
                break
    await v_best_offset_prefetch_env.step(0, io_req_ready=0)
    return v_best_offset_prefetch_env.session_outputs()[start:]


async def wait_until_output_valid(
    v_best_offset_prefetch_env: Any,
    *,
    timeout_cycles: int = 32,
) -> bool:
    for _ in range(timeout_cycles):
        snapshot = await v_best_offset_prefetch_env.step(1, io_req_ready=0)
        if v_best_offset_prefetch_env.decode_output(snapshot, "io_req_valid") == 1:
            return True
    return False


def recent_stored_value(vaddr: int) -> tuple[int, int]:
    """Return (set index, 13-bit stored word) for a 44-bit training vaddr."""

    internal = wrap_bits(vaddr << LINE_BITS, 50)
    key = recent_write_key(internal)
    return key.set_index, (1 << 12) | key.tag


def recent_probe_vaddr_for_seed(
    seed_vaddr: int,
    test_offset: int,
    *,
    high_bits: int = 0,
) -> int:
    """Choose a 44-bit base whose teacher probe matches ``seed_vaddr``."""

    signed_offset = sign_extend(test_offset, 10)
    low20 = ((seed_vaddr & mask_for(20)) + signed_offset) & mask_for(20)
    return (high_bits << 20) | low20


def _mbist_fields(
    target: str,
    *,
    ack: int,
    addr: int = 0,
    addr_rd: int = 0,
    wdata: int = 0,
    wmask: int = 0,
    re: int = 0,
    we: int = 0,
    selected_oh: int = 0,
    array: int = 0,
    hold: int = 0,
) -> dict[str, int]:
    spec = MBIST_TARGETS[target]
    return {
        f"{spec.prefix}_addr": addr,
        f"{spec.prefix}_addr_rd": addr_rd,
        f"{spec.prefix}_wdata": wdata,
        f"{spec.prefix}_wmask": wmask,
        f"{spec.prefix}_re": re,
        f"{spec.prefix}_we": we,
        f"{spec.prefix}_ack": ack,
        f"{spec.prefix}_selectedOH": selected_oh,
        f"{spec.prefix}_array": array,
        spec.hold_name: hold,
    }


def mbist_rdata_name(target: str) -> str:
    return f"{MBIST_TARGETS[target].prefix}_rdata"


async def mbist_cycle(
    v_best_offset_prefetch_env: Any,
    target: str,
    *,
    ack: int,
    addr: int = 0,
    addr_rd: int = 0,
    wdata: int = 0,
    wmask: int = 0,
    re: int = 0,
    we: int = 0,
    selected_oh: int = 0,
    array: int = 0,
    hold: int = 0,
) -> Any:
    return await v_best_offset_prefetch_env.step(
        1,
        **_mbist_fields(
            target,
            ack=ack,
            addr=addr,
            addr_rd=addr_rd,
            wdata=wdata,
            wmask=wmask,
            re=re,
            we=we,
            selected_oh=selected_oh,
            array=array,
            hold=hold,
        ),
    )


async def mbist_idle(v_best_offset_prefetch_env: Any, target: str, *, hold: int = 0) -> None:
    await v_best_offset_prefetch_env.step(
        0,
        **_mbist_fields(
            target,
            ack=0,
            re=0,
            we=0,
            selected_oh=0,
            hold=hold,
        ),
    )


async def mbist_write(
    v_best_offset_prefetch_env: Any,
    target: str,
    *,
    addr_rd: int,
    wdata: int,
    addr: int | None = None,
    wmask: int = 0,
    selected_oh: int = 0,
    hold: int = 0,
) -> Any:
    snapshot = await mbist_cycle(
        v_best_offset_prefetch_env,
        target,
        ack=1,
        addr=addr_rd if addr is None else addr,
        addr_rd=addr_rd,
        wdata=wdata,
        wmask=wmask,
        re=0,
        we=1,
        selected_oh=selected_oh,
        hold=hold,
    )
    await mbist_idle(v_best_offset_prefetch_env, target)
    return snapshot


async def mbist_read(
    v_best_offset_prefetch_env: Any,
    target: str,
    *,
    addr_rd: int,
    addr: int | None = None,
    selected_oh: int = 0,
    hold: int = 0,
) -> int:
    fields = _mbist_fields(
        target,
        ack=1,
        addr=addr_rd if addr is None else addr,
        addr_rd=addr_rd,
        re=1,
        we=0,
        selected_oh=selected_oh,
        hold=hold,
    )
    await v_best_offset_prefetch_env.step(1, **fields)
    await v_best_offset_prefetch_env.step(1, **fields)
    snapshot = await v_best_offset_prefetch_env.step(1, **fields)
    value = v_best_offset_prefetch_env.decode_output(snapshot, mbist_rdata_name(target))
    await mbist_idle(v_best_offset_prefetch_env, target)
    return value


def delay_entry_limit() -> int:
    return DELAY_ENTRIES
