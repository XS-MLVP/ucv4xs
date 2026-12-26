"""Shared helpers for LoadUnitS0 scenario tests (legal payloads and snapshots)."""

from __future__ import annotations

import asyncio
from typing import Any, Iterable

from env.monitor import snapshot_value
from reference_oracle import compute_cycle, read_input_state
from transactions import LANE_NAMES, minimal_payload


def payload(lane: str, **overrides: int) -> dict[str, int]:
    """Build an explicit complete candidate payload (inferred legal domain)."""
    return minimal_payload(lane, **overrides)


async def reset_env(env: Any, **kwargs: Any) -> int:
    await env.reset(**kwargs)
    return env.processed_tick


def snapshots_from(env: Any, start_tick: int) -> list[Any]:
    return [snap for snap in env.snapshots if snap.tick >= start_tick]


def accepted_lane(snapshot: Any) -> str | None:
    if snapshot_value(snapshot, "inputs.reset"):
        return None
    for lane in LANE_NAMES:
        valid = snapshot_value(snapshot, f"inputs.{lane}.valid")
        ready = snapshot_value(snapshot, f"outputs.ready.{lane}")
        if valid and ready:
            return lane
    return None


def active_lanes(snapshot: Any) -> tuple[str, ...]:
    return tuple(
        lane for lane in LANE_NAMES
        if snapshot_value(snapshot, f"inputs.{lane}.valid")
    )


def accepted_events(snapshots: Iterable[Any]) -> list[tuple[int, str]]:
    events = []
    for snap in snapshots:
        lane = accepted_lane(snap)
        if lane is not None:
            events.append((int(snap.tick), lane))
    return events


async def offer_payload(env: Any, lane: str, data: dict[str, int], *, uid: int | None = None):
    return await env.offer(lane, data, uid=uid)


async def concurrent_offers(env: Any, items: list[tuple[str, dict[str, int]]]):
    tasks = [env.submit(lane, data, uid=idx) for idx, (lane, data) in enumerate(items)]
    return await asyncio.gather(*tasks)


def models_for(env: Any, start_tick: int) -> list[Any]:
    return [compute_cycle(snap) for snap in snapshots_from(env, start_tick)]


def assert_all_offered_accepted(env: Any, start_tick: int, expected_total: int) -> list[Any]:
    snaps = snapshots_from(env, start_tick)
    events = accepted_events(snaps)
    assert len(events) == expected_total, (
        f"expected {expected_total} accepted events, observed {len(events)}: {events}"
    )
    summary = env.checker.summary()
    assert summary["outstanding"] == 0, summary
    assert sum(summary["accepted"].values()) == expected_total, summary
    assert summary["accepted"] == summary["completed"], summary
    return snaps


async def finish_clean(env: Any, *, observe_cycles: int = 1) -> dict[str, Any]:
    summary = await env.finish(timeout_cycles=6, observe_cycles=observe_cycles)
    assert summary["outstanding"] == 0, summary
    assert summary["accepted"] == summary["completed"], summary
    return summary
