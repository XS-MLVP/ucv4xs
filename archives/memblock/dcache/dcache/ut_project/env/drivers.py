"""Unique-owner signal drivers for the real DCache native DUT.

Every driver subclasses Toffee `SignalDriver`, so entering the owning
`Execution` claims its exact signal set through `Reactor.claim_driver`.
A second driver claiming the same physical pin raises immediately.

Each driver receives only its `OWNER_PIN_GROUPS` subset from
`env.bundle`; `drive_values` rejects any key outside that subset.  Request
payloads stay stable through non-accepting rising edges via Toffee's
`drive_ready_valid` helper, and every handshake wait is bounded by a
`SimTimeout` cycle budget.
"""

from __future__ import annotations

import asyncio
from typing import Any, Callable, Mapping

from toffee import SignalDriver, SimTimeout
from toffee.triggers import ClockCycles, FallingEdge

from .bundle import DCacheBundle, OwnershipError
from transactions import (
    AtomicRequest,
    CMORequest,
    L2Grant,
    L2GrantData,
    L2ReleaseAck,
    LoadRequest,
    PrefetchRequest,
    ProbeRequest,
    StoreRequest,
)

__all__ = [
    "DriverTimeoutError",
    "OwnedPinDriver",
    "ResetDriver",
    "LoadLaneDriver",
    "StoreDriver",
    "AtomicDriver",
    "CMODriver",
    "PrefetchDriver",
    "L2ManagerDriver",
    "SidebandTieoffDriver",
    "build_drivers",
]


class DriverTimeoutError(TimeoutError):
    """A bounded ready/valid handshake did not complete within its budget."""


async def _bounded_ready_valid(
    clock: Any,
    valid: Any,
    ready: Any,
    drive: Callable[[], None],
    *,
    bits: Any,
    cycles: int,
    label: str,
):
    """Run Toffee drive_ready_valid under a bounded rising-cycle timeout."""

    from toffee import drive_ready_valid

    send_task = asyncio.ensure_future(
        drive_ready_valid(clock, valid, ready, drive, bits=bits)
    )

    async def _timeout():
        return await SimTimeout(cycles, clock)

    timeout_task = asyncio.ensure_future(_timeout())
    done, pending = await asyncio.wait(
        {send_task, timeout_task}, return_when=asyncio.FIRST_COMPLETED
    )
    for task in pending:
        task.cancel()
    if pending:
        await asyncio.gather(*pending, return_exceptions=True)
    if send_task in done:
        return send_task.result()
    raise DriverTimeoutError(
        f"{label}: ready not observed within {cycles} rising cycles"
    )


class OwnedPinDriver(SignalDriver):
    """Base driver owning exactly one owner group from env.bundle."""

    def __init__(
        self,
        owner: str,
        clock: Any,
        bundle: DCacheBundle,
        idle_overrides: Mapping[str, int] | None = None,
    ) -> None:
        self.owner = owner
        self.clock = clock
        self.bundle = bundle
        self.fields = bundle.owner_bundle(owner)
        self.field_names = tuple(self.fields)
        self.idle: dict[str, int] = {name: 0 for name in self.field_names}
        if idle_overrides:
            unknown = set(idle_overrides) - set(self.field_names)
            if unknown:
                raise OwnershipError(
                    f"{owner} idle values reference unowned pins: {sorted(unknown)}"
                )
            self.idle.update({k: int(v) for k, v in idle_overrides.items()})
        super().__init__(
            [self.fields[name] for name in self.field_names],
            name=owner,
        )

    def drive_values(self, overrides: Mapping[str, int] | None = None) -> None:
        """Write the explicit idle values plus supplied owned overrides."""

        values = dict(self.idle)
        if overrides:
            unknown = set(overrides) - set(self.field_names)
            if unknown:
                raise OwnershipError(
                    f"{self.owner} attempted to drive unowned pins: {sorted(unknown)}"
                )
            values.update({k: int(v) for k, v in overrides.items()})
        self.fields.drive(values)

    async def __aenter__(self):
        driver = await super().__aenter__()
        try:
            self.drive_values(self.idle)
        except BaseException:
            self.close()
            raise
        return driver

    async def send(self, transaction: Any):
        """Drive an owned-pin mapping for one rising cycle."""

        self._claim()
        if isinstance(transaction, Mapping):
            self.drive_values(transaction)
        elif transaction is not None:
            raise TypeError(
                f"{self.owner}.send expects an owned-pin mapping or None"
            )
        return await ClockCycles(self.clock, 1)


class ResetDriver(OwnedPinDriver):
    """Single owner of the asynchronous active-high reset input."""

    def __init__(self, clock: Any, bundle: DCacheBundle) -> None:
        super().__init__("reset_driver", clock, bundle, {"reset": 0})

    async def send(self, transaction: Any):
        self._claim()
        level = int(transaction)
        if level not in (0, 1):
            raise ValueError("reset level must be 0 or 1")
        self.drive_values({"reset": level})
        return await ClockCycles(self.clock, 1)

    async def apply_reset(self, cycles: int = 4, release_cycles: int = 2):
        if cycles <= 0 or release_cycles < 0:
            raise ValueError("reset cycles must be positive and release nonnegative")
        self._claim()
        self.drive_values({"reset": 1})
        events = []
        for _ in range(cycles):
            events.append(await ClockCycles(self.clock, 1))
        self.drive_values({"reset": 0})
        for _ in range(release_cycles):
            events.append(await ClockCycles(self.clock, 1))
        return events


class ReadyValidRequestDriver(OwnedPinDriver):
    """Base ready/valid request producer for a DUT input channel."""

    def __init__(
        self,
        owner: str,
        clock: Any,
        bundle: DCacheBundle,
        *,
        valid_name: str,
        ready_name: str,
        encode: Callable[[Any], Mapping[str, int]],
        idle_overrides: Mapping[str, int] | None = None,
        max_wait_cycles: int = 64,
    ) -> None:
        super().__init__(owner, clock, bundle, idle_overrides)
        if valid_name not in self.field_names:
            raise OwnershipError(f"{owner} does not own valid pin {valid_name}")
        self.valid_name = valid_name
        self.ready_name = ready_name
        self.valid = getattr(bundle, valid_name)
        self.ready = getattr(bundle, ready_name)
        self.encode = encode
        self.max_wait_cycles = int(max_wait_cycles)

    async def send(self, request: Any):
        self._claim()
        encoded = dict(self.idle)
        encoded.update(self.encode(request))
        encoded[self.valid_name] = 0  # drive_ready_valid asserts valid itself

        def drive() -> None:
            self.drive_values(encoded)

        try:
            event = await _bounded_ready_valid(
                self.clock,
                self.valid,
                self.ready,
                drive,
                bits=self.fields,
                cycles=self.max_wait_cycles,
                label=self.owner,
            )
        finally:
            self.drive_values(self.idle)
        return event


class LoadLaneDriver(ReadyValidRequestDriver):
    """Unique owner of one LSU load lane request + kill/sideband inputs."""

    def __init__(self, lane: int, clock: Any, bundle: DCacheBundle) -> None:
        if lane not in (0, 1, 2):
            raise ValueError(f"invalid load lane {lane}")
        prefix = f"io_lsu_load_{lane}_"
        self.lane = lane

        def encode(req: LoadRequest) -> Mapping[str, int]:
            if req.lane != lane:
                raise ValueError(f"request lane {req.lane} sent to lane {lane} driver")
            return {
                prefix + "req_bits_cmd": req.cmd,
                prefix + "req_bits_vaddr": req.vaddr,
                prefix + "req_bits_vaddr_dup": req.vaddr_dup,
                prefix + "req_bits_mask": req.mask,
                prefix + "req_bits_instrtype": req.instrtype,
                prefix + "req_bits_lqIdx_flag": req.lqIdx_flag,
                prefix + "req_bits_lqIdx_value": req.lqIdx_value,
                prefix + "s1_kill": req.s1_kill,
                prefix + "s2_kill": req.s2_kill,
                prefix + "is128Req": req.is128Req,
                prefix + "s1_paddr_dup_lsu": req.s1_paddr_dup_lsu,
                prefix + "s1_paddr_dup_dcache": req.s1_paddr_dup_dcache,
            }

        super().__init__(
            f"load_driver_{lane}",
            clock,
            bundle,
            valid_name=prefix + "req_valid",
            ready_name=prefix + "req_ready",
            encode=encode,
        )


class StoreDriver(ReadyValidRequestDriver):
    """Unique owner of the LSU store request channel."""

    def __init__(self, clock: Any, bundle: DCacheBundle) -> None:
        prefix = "io_lsu_store_"

        def encode(req: StoreRequest) -> Mapping[str, int]:
            return {
                prefix + "req_bits_vaddr": req.vaddr,
                prefix + "req_bits_addr": req.addr,
                prefix + "req_bits_data": req.data,
                prefix + "req_bits_mask": req.mask,
                prefix + "req_bits_id": req.id,
            }

        super().__init__(
            "store_driver",
            clock,
            bundle,
            valid_name=prefix + "req_valid",
            ready_name=prefix + "req_ready",
            encode=encode,
        )


class AtomicDriver(ReadyValidRequestDriver):
    """Unique owner of the LSU atomic request channel."""

    def __init__(self, clock: Any, bundle: DCacheBundle) -> None:
        prefix = "io_lsu_atomics_"

        def encode(req: AtomicRequest) -> Mapping[str, int]:
            return {
                prefix + "req_bits_cmd": req.cmd,
                prefix + "req_bits_vaddr": req.vaddr,
                prefix + "req_bits_addr": req.addr,
                prefix + "req_bits_word_idx": req.word_idx,
                prefix + "req_bits_amo_data": req.amo_data,
                prefix + "req_bits_amo_mask": req.amo_mask,
                prefix + "req_bits_amo_cmp": req.amo_cmp,
            }

        super().__init__(
            "atomic_driver",
            clock,
            bundle,
            valid_name=prefix + "req_valid",
            ready_name=prefix + "req_ready",
            encode=encode,
        )


class CMODriver(ReadyValidRequestDriver):
    """Unique owner of CMO request inputs and CMO response ready."""

    def __init__(self, clock: Any, bundle: DCacheBundle) -> None:
        prefix = "io_cmoOp"

        def encode(req: CMORequest) -> Mapping[str, int]:
            return {
                prefix + "Req_bits_opcode": req.opcode,
                prefix + "Req_bits_address": req.address,
            }

        super().__init__(
            "cmo_driver",
            clock,
            bundle,
            valid_name=prefix + "Req_valid",
            ready_name=prefix + "Req_ready",
            encode=encode,
            idle_overrides={prefix + "Resp_ready": 1},
        )

    def set_resp_ready(self, ready: int) -> None:
        self.idle["io_cmoOpResp_ready"] = int(bool(ready))
        self.drive_values(self.idle)


class PrefetchDriver(ReadyValidRequestDriver):
    """Unique owner of the prefetch request channel."""

    def __init__(self, clock: Any, bundle: DCacheBundle) -> None:
        prefix = "io_prefetch_req_"

        def encode(req: PrefetchRequest) -> Mapping[str, int]:
            return {
                prefix + "bits_paddr": req.paddr,
                prefix + "bits_vaddr": req.vaddr,
                prefix + "bits_pf_source_value": req.pf_source_value,
            }

        super().__init__(
            "prefetch_driver",
            clock,
            bundle,
            valid_name=prefix + "valid",
            ready_name=prefix + "ready",
            encode=encode,
        )


class SidebandTieoffDriver(OwnedPinDriver):
    """Single owner of open/DFT/sideband inputs driven to documented idle 0.

    These inputs (spec fabric candidate ready, l2 hint/store-only, forward,
    wfiReq, boreChildrenBd, SRAM sideband, etc.) have open contracts in
    design spec OBS-10/14/15.  Driving them to legal idle 0 is an explicit
    verification-environment tie-off candidate; it is not a functional
    requirement and must be confirmed by the interface owner.
    """

    def __init__(self, clock: Any, bundle: DCacheBundle) -> None:
        super().__init__("sideband_tieoff_driver", clock, bundle)


class L2ManagerDriver(OwnedPinDriver):
    """Unique owner of both L2 manager input channels (A/B/C/D/E peers).

    Implements only the environment-side protocol producer: it can drive
    Probe (B), Grant/GrantData/ReleaseAck (D) responses and ready levels
    (A/C/E).  All responses are validated through transaction types first.
    """

    def __init__(self, clock: Any, bundle: DCacheBundle) -> None:
        idle: dict[str, int] = {}
        for ch in (0, 1):
            prefix = f"auto_client_nodes_out_{ch}_"
            idle[prefix + "a_ready"] = 1
            idle[prefix + "c_ready"] = 1
            idle[prefix + "e_ready"] = 1
        super().__init__("l2_manager_mock", clock, bundle, idle)

    async def send(self, transaction: Any):
        if isinstance(transaction, ProbeRequest):
            return await self.send_probe(transaction)
        if isinstance(transaction, L2GrantData):
            return await self.send_grant_data(transaction)
        if isinstance(transaction, L2Grant):
            return await self.send_grant(transaction)
        if isinstance(transaction, L2ReleaseAck):
            return await self.send_release_ack(transaction)
        raise TypeError(f"unsupported L2 manager transaction {type(transaction).__name__}")

    def _ch(self, ch: int) -> str:
        if ch not in (0, 1):
            raise ValueError(f"invalid L2 channel {ch}")
        return f"auto_client_nodes_out_{ch}_"

    def _pin(self, ch: int, suffix: str) -> Any:
        return getattr(self.bundle, self._ch(ch) + suffix)

    def set_ready(
        self, channel: int, *, a: int | None = None, c: int | None = None, e: int | None = None
    ) -> None:
        prefix = self._ch(channel)
        if a is not None:
            self.idle[prefix + "a_ready"] = int(bool(a))
        if c is not None:
            self.idle[prefix + "c_ready"] = int(bool(c))
        if e is not None:
            self.idle[prefix + "e_ready"] = int(bool(e))
        self.drive_values(self.idle)

    async def _send_b_or_d(
        self,
        channel: int,
        valid_suffix: str,
        ready_suffix: str,
        values: Mapping[str, int],
        *,
        label: str,
    ):
        prefix = self._ch(channel)
        valid_name = prefix + valid_suffix
        valid = self._pin(channel, valid_suffix)
        ready = self._pin(channel, ready_suffix)
        encoded = dict(self.idle)
        encoded.update(values)
        encoded[valid_name] = 0

        def drive() -> None:
            self.drive_values(encoded)

        try:
            event = await _bounded_ready_valid(
                self.clock,
                valid,
                ready,
                drive,
                bits=self.fields,
                cycles=64,
                label=label,
            )
        finally:
            self.drive_values(self.idle)
        return event

    async def send_probe(self, probe: ProbeRequest):
        self._claim()
        prefix = self._ch(probe.channel)
        values = {
            prefix + "b_bits_param": probe.param,
            prefix + "b_bits_address": probe.address,
            prefix + "b_bits_data": probe.data,
        }
        return await self._send_b_or_d(
            probe.channel, "b_valid", "b_ready", values, label="l2_probe"
        )

    async def send_d_raw(
        self,
        channel: int,
        *,
        opcode: int,
        source: int,
        data: int = 0,
        param: int = 0,
        size: int = 6,
        sink: int = 0,
        denied: int = 0,
        echo: int = 0,
        corrupt: int = 0,
        label: str = "l2_d",
    ):
        self._claim()
        if not 0 <= opcode < 16:
            raise ValueError("D opcode must be 4 bits")
        prefix = self._ch(channel)
        values = {
            prefix + "d_bits_opcode": opcode,
            prefix + "d_bits_param": param,
            prefix + "d_bits_size": size,
            prefix + "d_bits_source": source,
            prefix + "d_bits_sink": sink,
            prefix + "d_bits_denied": denied,
            prefix + "d_bits_echo_isKeyword": echo,
            prefix + "d_bits_data": data,
            prefix + "d_bits_corrupt": corrupt,
        }
        return await self._send_b_or_d(
            channel, "d_valid", "d_ready", values, label=label
        )

    async def send_grant_data(self, grant: L2GrantData):
        events = []
        for index, beat_data in enumerate(grant.beats()):
            echo = grant.echo0 if index == 0 else grant.echo1
            events.append(
                await self.send_d_raw(
                    grant.channel,
                    opcode=5,
                    source=grant.source,
                    data=beat_data,
                    param=grant.param,
                    size=grant.size,
                    sink=grant.sink,
                    denied=grant.denied,
                    echo=echo,
                    corrupt=grant.corrupt,
                    label=f"l2_grant_data_beat{index}",
                )
            )
        return events

    async def send_grant(self, grant: L2Grant):
        return await self.send_d_raw(
            grant.channel,
            opcode=4,
            source=grant.source,
            param=grant.param,
            size=grant.size,
            sink=grant.sink,
            denied=grant.denied,
            corrupt=grant.corrupt,
            label="l2_grant",
        )

    async def send_release_ack(self, ack: L2ReleaseAck):
        return await self.send_d_raw(
            ack.channel,
            opcode=6,
            source=ack.source,
            param=ack.param,
            size=ack.size,
            sink=ack.sink,
            label="l2_release_ack",
        )


def build_drivers(clock: Any, bundle: DCacheBundle) -> dict[str, Any]:
    """Construct all unique-owner drivers for one DCache environment."""

    return {
        "reset": ResetDriver(clock, bundle),
        "load0": LoadLaneDriver(0, clock, bundle),
        "load1": LoadLaneDriver(1, clock, bundle),
        "load2": LoadLaneDriver(2, clock, bundle),
        "store": StoreDriver(clock, bundle),
        "atomic": AtomicDriver(clock, bundle),
        "cmo": CMODriver(clock, bundle),
        "prefetch": PrefetchDriver(clock, bundle),
        "l2": L2ManagerDriver(clock, bundle),
        "sideband": SidebandTieoffDriver(clock, bundle),
    }
