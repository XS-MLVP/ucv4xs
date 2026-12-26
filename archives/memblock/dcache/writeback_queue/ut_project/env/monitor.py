"""Step-aligned immutable monitor snapshots for the WritebackQueue DUT.

A single monitor is registered with the shared Execution, but its samples are
taken synchronously at the pre-edge DriveStable phase by the environment's
single stepper.  This deliberately avoids a free-running RisingEdge
SamplingMonitor trigger: such a trigger both advances the clock in the
background and samples post-edge values (where ready/valid handshakes have
already changed).  capture_now() instead samples all channels together before
each rising edge and returns one immutable CycleSnapshot.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any, Mapping, Tuple

from toffee import Monitor


@dataclass(frozen=True)
class ReleaseSnapshot:
    valid: int
    ready: int
    opcode: int
    param: int
    size: int
    source: int
    address: int
    data: int
    corrupt: int

    @property
    def fire(self) -> bool:
        return bool(self.valid and self.ready)


@dataclass(frozen=True)
class GrantSnapshot:
    valid: int
    ready: int
    source: int

    @property
    def fire(self) -> bool:
        return bool(self.valid and self.ready)


@dataclass(frozen=True)
class MissCheckSnapshot:
    valid: Tuple[int, int, int, int]
    bits: Tuple[int, int, int, int]
    blocked: Tuple[int, int, int, int]


@dataclass(frozen=True)
class CycleSnapshot:
    index: int
    reset: int
    clock: int
    req_ready: int
    req_valid: int
    req_param: int
    req_voluntary: int
    req_hasData: int
    req_corrupt: int
    req_addr: int
    req_data: int
    release: Tuple[ReleaseSnapshot, ReleaseSnapshot]
    grant: Tuple[GrantSnapshot, GrantSnapshot]
    miss: MissCheckSnapshot
    perf: Tuple[int, int, int, int, int]

    @property
    def req_fire(self) -> bool:
        return bool(self.req_valid and self.req_ready)

    @property
    def release_fires(self) -> Tuple[bool, bool]:
        return (self.release[0].fire, self.release[1].fire)

    @property
    def grant_fires(self) -> Tuple[bool, bool]:
        return (self.grant[0].fire, self.grant[1].fire)


def _as_int(value: Any) -> int:
    if hasattr(value, "as_int"):
        return int(value.as_int())
    return int(value)


def _snapshot_from_sample(sample: Mapping[str, Any], index: int) -> CycleSnapshot:
    req = sample["req"]
    req_bits = req["bits"]
    release = []
    for channel in range(2):
        rel = sample["release"][channel]
        bits = rel["bits"]
        release.append(
            ReleaseSnapshot(
                valid=_as_int(rel["valid"]),
                ready=_as_int(rel["ready"]),
                opcode=_as_int(bits["opcode"]),
                param=_as_int(bits["param"]),
                size=_as_int(bits["size"]),
                source=_as_int(bits["source"]),
                address=_as_int(bits["address"]),
                data=_as_int(bits["data"]),
                corrupt=_as_int(bits["corrupt"]),
            )
        )
    grant = []
    for channel in range(2):
        gr = sample["grant"][channel]
        grant.append(
            GrantSnapshot(
                valid=_as_int(gr["valid"]),
                ready=_as_int(gr["ready"]),
                source=_as_int(gr["bits"]["source"]),
            )
        )
    miss_entries = sample["miss_conflict_check"]
    miss = MissCheckSnapshot(
        valid=tuple(_as_int(miss_entries[i]["valid"]) for i in range(4)),
        bits=tuple(_as_int(miss_entries[i]["bits"]) for i in range(4)),
        blocked=tuple(_as_int(sample["block_miss_req"][i]) for i in range(4)),
    )
    perf = tuple(_as_int(sample["perf"][i]) for i in range(5))
    return CycleSnapshot(
        index=index,
        reset=_as_int(sample["reset"]),
        clock=_as_int(sample["clock"]),
        req_ready=_as_int(req["ready"]),
        req_valid=_as_int(req["valid"]),
        req_param=_as_int(req_bits["param"]),
        req_voluntary=_as_int(req_bits["voluntary"]),
        req_hasData=_as_int(req_bits["hasData"]),
        req_corrupt=_as_int(req_bits["corrupt"]),
        req_addr=_as_int(req_bits["addr"]),
        req_data=_as_int(req_bits["data"]),
        release=tuple(release),
        grant=tuple(grant),
        miss=miss,
        perf=perf,
    )


class WritebackQueueMonitor(Monitor[CycleSnapshot]):
    """Explicit pre-edge all-channel sampler managed by one Execution."""

    def __init__(self, bundle, clock, *, capacity: int = 4096):
        self.bundle = bundle
        self.clock = clock
        self.capacity = capacity
        self._sample_index = 0
        self._execution = None
        self._queue: asyncio.Queue[CycleSnapshot] = asyncio.Queue()
        self.last_snapshot: CycleSnapshot | None = None

    def start(self, execution):
        self._execution = execution
        return self

    async def aclose(self) -> None:
        self._execution = None

    async def recv(self) -> CycleSnapshot:
        return await self._queue.get()

    def capture_now(self) -> CycleSnapshot:
        self._sample_index += 1
        value = self.bundle.sample()
        snapshot = _snapshot_from_sample(value, self._sample_index)
        self.last_snapshot = snapshot
        self._queue.put_nowait(snapshot)
        return snapshot

    @property
    def sample_count(self) -> int:
        return self._sample_index


__all__ = [
    "CycleSnapshot",
    "GrantSnapshot",
    "MissCheckSnapshot",
    "ReleaseSnapshot",
    "WritebackQueueMonitor",
]
