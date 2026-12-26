"""Toffee input drivers for the ProbeQueue environment.

Every DUT input port is claimed by exactly one SyncDriver subclass.  Drivers
hold their payload until the DriveStable snapshot observes ready=1, then wait
through the accepting rising edge before releasing valid.  No driver calls
Step(); the single time advancer is the Execution reactor (ClockCycles and
DriveStable triggers).  The clock itself is driven by XCommClockBackend.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any, Callable, Mapping

from toffee import ClockCycles, DriveStable, SyncDriver

from transactions import (
    EvictRequest,
    ProbeRequest,
    require_bit,
    require_int,
    require_non_negative_int,
    require_positive_int,
)


@dataclass(frozen=True)
class ResetRequest:
    level: int
    cycles: int = 1

    def __post_init__(self) -> None:
        require_bit("reset level", self.level)
        require_non_negative_int("reset cycles", self.cycles)


@dataclass(frozen=True)
class LevelRequest:
    value: int
    cycles: int = 1

    def __post_init__(self) -> None:
        require_bit("level value", self.value)
        require_positive_int("level cycles", self.cycles)


@dataclass(frozen=True)
class LrscRequest:
    valid: int
    block: int
    cycles: int = 1

    def __post_init__(self) -> None:
        require_bit("lrsc valid", self.valid)
        require_int("lrsc block", self.block, 48)
        require_positive_int("lrsc cycles", self.cycles)


@dataclass(frozen=True)
class EvictDoneRequest:
    bits: int
    cycles: int = 1

    def __post_init__(self) -> None:
        require_bit("evict done bits", self.bits)
        require_positive_int("evict done cycles", self.cycles)


@dataclass(frozen=True)
class RespRequest:
    id: int
    replay: int = 0
    cycles: int = 1

    def __post_init__(self) -> None:
        require_int("response id", self.id, 3)
        require_bit("response replay", self.replay)
        require_positive_int("response cycles", self.cycles)


class _HandshakeDriver(SyncDriver):
    """Shared hold-until-ready handshake driver."""

    def __init__(
        self,
        *,
        name: str,
        clock: Any,
        valid: Any,
        ready: Any,
        fields: Mapping[str, Any],
        encoder: Callable[[Any], Mapping[str, int]],
    ) -> None:
        self.clock = clock
        self.valid = valid
        self.ready = ready
        self.fields = dict(fields)
        self.encoder = encoder
        # ready is a DUT output: observe it but never claim/drive it.
        signals = [valid, *self.fields.values()]
        super().__init__(signals, name=name, max_active=1)
        # Per-request emission events let the environment report the emitted
        # (valid asserted, payload on pins) phase separately from acceptance.
        self._start_events: dict[int, asyncio.Event] = {}

    def prepare_start(self, request: Any) -> asyncio.Event:
        """Register an event set once this request is emitted on the pins."""

        event = asyncio.Event()
        self._start_events[id(request)] = event
        return event

    def _set_fields(self, request: Any) -> None:
        for field, value in self.encoder(request).items():
            self.fields[field].Set(int(value))

    async def _drive_one(self, request: Any) -> Any:
        self._set_fields(request)
        self.valid.Set(1)
        started = self._start_events.pop(id(request), None)
        if started is not None:
            started.set()
        try:
            while True:
                await DriveStable(self.clock)
                if int(self.ready.value) == 1:
                    break
            edge = await ClockCycles(self.clock, 1)
            return edge
        finally:
            self.valid.Set(0)


class ProbeDriver(_HandshakeDriver):
    """B-channel probe producer: valid/ready with param/address/data."""

    def __init__(self, dut: Any, clock: Any) -> None:
        super().__init__(
            name="probe_driver",
            clock=clock,
            valid=dut.io_mem_probe_valid,
            ready=dut.io_mem_probe_ready,
            fields={
                "param": dut.io_mem_probe_bits_param,
                "address": dut.io_mem_probe_bits_address,
                "data": dut.io_mem_probe_bits_data,
            },
            encoder=lambda req: {
                "param": req.param,
                "address": req.address,
                "data": req.data,
            },
        )


class EvictDriver(_HandshakeDriver):
    """Tag or data ECC evict producer."""

    def __init__(self, dut: Any, clock: Any, kind: str) -> None:
        prefix = "io_tag_evict" if kind == "tag" else "io_data_evict"
        super().__init__(
            name=f"{kind}_evict_driver",
            clock=clock,
            valid=getattr(dut, prefix + "_valid"),
            ready=getattr(dut, prefix + "_ready"),
            fields={
                "addr": getattr(dut, prefix + "_bits_addr"),
                "vaddr": getattr(dut, prefix + "_bits_vaddr"),
                "way_en": getattr(dut, prefix + "_bits_way_en"),
                "clean_only": getattr(dut, prefix + "_bits_clean_only"),
                "probe": getattr(dut, prefix + "_bits_probe"),
                "probe_id": getattr(dut, prefix + "_bits_probe_id"),
            },
            encoder=lambda req: {
                "addr": req.addr,
                "vaddr": req.vaddr,
                "way_en": req.way_en,
                "clean_only": req.clean_only,
                "probe": req.probe,
                "probe_id": req.probe_id,
            },
        )


class RespDriver(SyncDriver):
    """MainPipe response producer (no ready; consumed on the next edge)."""

    def __init__(self, dut: Any, clock: Any) -> None:
        self.clock = clock
        self.valid = dut.io_pipe_resp_valid
        self.bits_id = dut.io_pipe_resp_bits_id
        self.bits_replay = dut.io_pipe_resp_bits_replay
        super().__init__(
            [self.valid, self.bits_id, self.bits_replay],
            name="resp_driver",
            max_active=1,
        )

    async def _drive_one(self, request: RespRequest) -> Any:
        self.bits_id.Set(int(request.id))
        self.bits_replay.Set(int(request.replay))
        self.valid.Set(1)
        try:
            return await ClockCycles(self.clock, request.cycles)
        finally:
            self.valid.Set(0)


class ResetDriver(SyncDriver):
    """Reset producer; level is kept after the requested cycles."""

    def __init__(self, dut: Any, clock: Any) -> None:
        self.clock = clock
        self.signal = dut.reset
        super().__init__([self.signal], name="reset_driver", max_active=1)

    async def _drive_one(self, request: ResetRequest) -> Any:
        self.signal.Set(int(request.level))
        return await ClockCycles(self.clock, request.cycles)


class PipeReadyDriver(SyncDriver):
    """MainPipe request consumer ready level."""

    def __init__(self, dut: Any, clock: Any) -> None:
        self.clock = clock
        self.signal = dut.io_pipe_req_ready
        super().__init__([self.signal], name="pipe_ready_driver", max_active=1)

    async def _drive_one(self, request: LevelRequest) -> Any:
        self.signal.Set(int(request.value))
        return await ClockCycles(self.clock, request.cycles)


class ResvsetDriver(SyncDriver):
    """io_update_resv_set pulse/sustain driver."""

    def __init__(self, dut: Any, clock: Any) -> None:
        self.clock = clock
        self.signal = dut.io_update_resv_set
        super().__init__([self.signal], name="resvset_driver", max_active=1)

    async def _drive_one(self, request: LevelRequest) -> Any:
        self.signal.Set(int(request.value))
        try:
            return await ClockCycles(self.clock, request.cycles)
        finally:
            self.signal.Set(0)


class LrscDriver(SyncDriver):
    """LRSC locked-block producer."""

    def __init__(self, dut: Any, clock: Any) -> None:
        self.clock = clock
        self.valid = dut.io_lrsc_locked_block_valid
        self.bits = dut.io_lrsc_locked_block_bits
        super().__init__(
            [self.valid, self.bits], name="lrsc_driver", max_active=1
        )

    async def _drive_one(self, request: LrscRequest) -> Any:
        self.bits.Set(int(request.block))
        self.valid.Set(int(request.valid))
        try:
            return await ClockCycles(self.clock, request.cycles)
        finally:
            self.valid.Set(0)


class EvictDoneDriver(SyncDriver):
    """Local evict done completion pulse."""

    def __init__(self, dut: Any, clock: Any) -> None:
        self.clock = clock
        self.valid = dut.io_evict_done_valid
        self.bits = dut.io_evict_done_bits
        super().__init__(
            [self.valid, self.bits], name="evict_done_driver", max_active=1
        )

    async def _drive_one(self, request: EvictDoneRequest) -> Any:
        self.bits.Set(int(request.bits))
        self.valid.Set(1)
        try:
            return await ClockCycles(self.clock, request.cycles)
        finally:
            self.valid.Set(0)


__all__ = [
    "EvictDoneRequest",
    "EvictDriver",
    "EvictDoneDriver",
    "LevelRequest",
    "LrscRequest",
    "LrscDriver",
    "PipeReadyDriver",
    "ProbeDriver",
    "ResetDriver",
    "ResetRequest",
    "RespDriver",
    "RespRequest",
    "ResvsetDriver",
]
