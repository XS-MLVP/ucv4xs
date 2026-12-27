"""Shared scenario helpers for IssueQueueAluI2fBrhNjmp tests."""

from typing import List, Optional, Sequence, Tuple

from suites.backend.int_region.testbenches.iq_alu_i2f_brh_njmp.transactions import (
    FU_ALU,
    IssueRequest,
    SRC_STATE_BUSY,
    SRC_TYPE_XP,
)


def make_req(rob_idx: int, fu_type: int = FU_ALU, **overrides) -> IssueRequest:
    fields = dict(rob_idx=rob_idx, fu_type=fu_type)
    fields.update(overrides)
    return IssueRequest(**fields)


def blocked_req(rob_idx: int, fu_type: int = FU_ALU, **overrides) -> IssueRequest:
    """A request with xp sources initially busy so it cannot issue yet."""
    fields = dict(
        src_type_0=SRC_TYPE_XP,
        src_type_1=SRC_TYPE_XP,
        psrc_0=0x20,
        psrc_1=0x20,
        src_state_0=SRC_STATE_BUSY,
        src_state_1=SRC_STATE_BUSY,
    )
    fields.update(overrides)
    return make_req(rob_idx, fu_type=fu_type, **fields)


def identity(entry) -> Tuple[int, int, int]:
    if isinstance(entry, IssueRequest):
        return (entry.rob_idx, entry.rob_flag, entry.rob_is_former)
    if isinstance(entry, dict):
        if "fields" in entry:
            fields = entry["fields"]
            return (
                int(fields.get("robIdx_value", 0)),
                int(fields.get("robIdx_flag", 0)),
                int(fields.get("robIdx_isFormer", 0)),
            )
        return (
            int(entry.get("rob_idx", 0)),
            int(entry.get("rob_flag", 0)),
            int(entry.get("rob_is_former", 0)),
        )
    raise TypeError(f"cannot derive identity from {type(entry).__name__}")


async def complete_port(
    env,
    port: int,
    *,
    wait_cycles: int = 2,
    hold_cycles: int = 1,
    settle_cycles: int = 1,
) -> None:
    await env.idle(wait_cycles)
    for _ in range(hold_cycles):
        await env.pulse_og1_final_success(port)
    await env.idle(settle_cycles)


async def flush_all(env, *, settle_cycles: int = 2) -> None:
    """Flush entries with rob_flag=0 and rob_idx>0 using level=0 order compare."""
    await env.pulse_flush(
        0,
        rob_flag=0,
        rob_is_former=0,
        level=0,
    )
    await env.idle(settle_cycles)


async def fill_blocked_until_ready_low(
    env,
    *,
    start_rob: int = 1,
    max_entries: int = 18,
    capacity: int = 18,
    fu_type: int = FU_ALU,
) -> List[IssueRequest]:
    """Accept blocked entries until the registered shared ready drops."""
    accepted: List[IssueRequest] = []
    for offset in range(max_entries):
        if env.history and env.history[-1].enq_ready == 0:
            break
        if len(accepted) >= capacity:
            break
        req = blocked_req(start_rob + offset, fu_type=fu_type)
        snap = await env.enqueue(0, req, timeout_cycles=2)
        accepted.append(req)
        if snap.enq_ready == 0:
            break
    if env.history and env.history[-1].enq_ready and len(accepted) >= capacity:
        await env.step()
    return accepted


async def fill_blocked_unique(
    env,
    *,
    start_rob: int,
    count: int,
    psrc_base: int = 0x60,
    fu_type: int = FU_ALU,
) -> List[IssueRequest]:
    """Fill the queue with busy requests whose destination registers are unique."""
    accepted: List[IssueRequest] = []
    for offset in range(count):
        psrc = psrc_base + offset
        req = blocked_req(
            start_rob + offset,
            fu_type=fu_type,
            psrc_0=psrc,
            psrc_1=psrc,
        )
        await env.enqueue(0, req, timeout_cycles=2)
        accepted.append(req)
    return accepted


async def wait_for_deq_snapshot(
    env,
    port: int,
    *,
    timeout_cycles: int = 12,
    **stimulus,
):
    """Return the first snapshot whose sampled deq output is valid."""
    for _ in range(timeout_cycles):
        snap = await env.step(**stimulus)
        if getattr(snap, f"deq{port}_valid"):
            return snap
    raise TimeoutError(f"deq{port} did not become valid within {timeout_cycles} cycles")


async def collect_deq_identities(
    env,
    port: int,
    *,
    cycles: int,
    initial_count: Optional[int] = None,
) -> List[Tuple[int, int, int]]:
    start = len(env.deq_log[port]) if initial_count is None else initial_count
    await env.idle(cycles)
    return [
        (
            obs["rob_idx"],
            obs["rob_flag"],
            obs["rob_is_former"],
        )
        for obs in env.deq_log[port][start:]
    ]


async def wait_for_deq_logs(
    env,
    counts: dict,
    *,
    timeout_cycles: int = 30,
    **stimulus,
) -> None:
    """Step until each port's cumulative deq_log reaches the requested count."""
    for _ in range(timeout_cycles):
        await env.step(**stimulus)
        if all(len(env.deq_log[port]) >= count for port, count in counts.items()):
            return
    raise TimeoutError(
        "deq logs did not reach "
        + ", ".join(
            f"deq{port}={len(env.deq_log[port])}/{count}"
            for port, count in counts.items()
        )
    )
