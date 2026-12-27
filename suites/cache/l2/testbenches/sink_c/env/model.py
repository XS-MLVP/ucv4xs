"""Adapt the input-only SinkC model to the cycle plan.

No pin image, DUT, monitor, clock or coverage state is accepted here.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from suites.cache.l2.testbenches.sink_c.model import Halves, pack_halves, probe_payload, refill_lane, task_payload

from .transactions import CBeat, MshrLevel, Offer, Task


Uid = tuple[int, str]


@dataclass(frozen=True, slots=True)
class ReadExpectation:
    uid: Uid
    cycle: int  # E+1, post-edge only
    halves: Halves


@dataclass(frozen=True, slots=True)
class ExpectedEdge:
    c_accept: bool                       # N-
    task_payload: Mapping[str, int] | None  # N-, None means invalid
    task_accept: bool                    # N-
    probe: Mapping[str, int] | None      # N-
    release_word: int | None             # N-
    refill_lane: int | None              # N+ (and unchanged in same-rise M resample)
    refill_word: int | None              # N+
    next_read: ReadExpectation | None    # schedule for the next rise, not N+


def predict_edge(*, cycle: int, generation: int, offer: Offer | None, task_ready: bool,
                 selected: Task | None, mshr: MshrLevel | None,
                 offer_history: tuple[CBeat, ...], task_history: tuple[CBeat, ...]) -> ExpectedEdge:
    """Predict one validated plan using previously checked input beats in UID order.

    The caller supplies an external selection/acceptance schedule, not a
    scheduler modeled after the RTL. Histories contain only the respective
    planned C beats whose acceptance was checked on earlier edges.
    """
    probe = probe_payload(offer)
    release_word = None
    if probe is not None and offer.beat.opcode == 5 and offer.last:
        (first,) = offer_history  # admitted pair; no stale/unpaired lower half
        release_word = pack_halves((first.data, offer.beat.data))

    lane = refill_lane(selected, task_ready, mshr)
    payload = None
    next_read = None
    if selected is not None:
        payload = MappingProxyType(task_payload(selected.last_beat, selected.slot))
        if task_ready and len(task_history) == 2:
            first, last = task_history
            next_read = ReadExpectation((generation, selected.uid), cycle + 1, (first.data, last.data))

    refill_word = None
    if lane is not None:
        if next_read is None:
            raise ValueError("qualified opcode-7 refill requires a previously accepted two-beat UID")
        refill_word = pack_halves(next_read.halves)
    return ExpectedEdge(offer is not None and offer.accepted, payload,
                        selected is not None and task_ready, None if probe is None else MappingProxyType(probe),
                        release_word, lane, refill_word, next_read)
