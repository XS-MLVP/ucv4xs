"""Single owner driver for all driven EnterSbufferQueue input pins.

The driver owns the 13 DeqModule input pins, the two Sbuffer ready pins and the
reset pin through Toffee SignalDriver claim enforcement.  Clock ownership stays
with XCommClockBackend inside the single Execution; this driver never steps the
clock directly and only advances through Toffee triggers.

Because the input protocol is a legal two-lane prefix (lane1 valid requires
lane0 valid, and partial acceptance is resolved by upstream reordering), the
single-lane protocols.drive_ready_valid helper is not sufficient.  This driver
drives both lanes together, keeps payload/valid stable across backpressured
cycles, withdraws the complete offer after the edge, and records which lanes
were actually accepted from the observed ready pins at DriveStable.
"""

from __future__ import annotations

from typing import Any

from toffee import DriveStable, FallingEdge, RisingEdge, SignalDriver, XPhase
from toffee.events import LogicValue
from toffee.signals import write_signal

from transactions import (
    InputOffer,
    LegalDomainError,
    OfferResult,
)


class DriverTimeoutError(TimeoutError):
    """A driven offer was not accepted within the configured cycle budget."""


def _read_int(signal: Any) -> int:
    value = signal.value
    if isinstance(value, LogicValue):
        return value.as_int()
    return int(value)


def _commit_written(signal: Any) -> None:
    """Commit a staged value on a picker Rise-written pin before DriveStable."""
    is_rise = getattr(signal, "IsRiseWrite", None)
    if callable(is_rise) and is_rise():
        signal.WriteOnRise()


def _withdraw_written(signal: Any) -> None:
    """Withdraw a Rise-written pin immediately so it cannot fire next cycle."""
    is_rise = getattr(signal, "IsRiseWrite", None)
    if callable(is_rise) and is_rise():
        signal.ImmSet(0)


def _idle_payload() -> dict[str, int]:
    return {"addr": 0, "wline": 0, "vaddr": 0, "data": 0, "mask": 0}


class EnterSbufferDriver(SignalDriver[InputOffer | None]):
    """Claim and drive every non-clock DUT input from one owner."""

    def __init__(
        self,
        ports: Any,
        clock: Any,
        backend: Any,
        checker: Any | None = None,
        *,
        name: str = "entersbuffer_input_driver",
    ) -> None:
        self.ports = ports
        self.clock = clock
        self.backend = backend
        self.checker = checker
        self._input_lanes = (ports.bundle.from_deq0, ports.bundle.from_deq1)
        self._sink_ready = (
            ports.bundle.to_sbuffer0.ready,
            ports.bundle.to_sbuffer1.ready,
        )
        self._reset = ports.bundle.reset
        signals = (
            list(ports.signals_for_owner("input_driver"))
            + list(ports.signals_for_owner("sink_ready_driver"))
            + list(ports.signals_for_owner("reset"))
        )
        super().__init__(signals, name=name)
        self._ready_state = (0, 0)
        self._reset_state = 0
        self._active_offer: InputOffer | None = None

    async def _align_falling(self) -> None:
        if getattr(self.backend, "phase", None) is not XPhase.FALLING_STABLE:
            await FallingEdge(self.clock)

    def set_ready(self, lane0: Any, lane1: Any) -> None:
        """Drive the legal output ready pair; lane1 requires lane0 ready."""
        r0 = 1 if bool(lane0) else 0
        r1 = 1 if bool(lane1) else 0
        if r1 and not r0:
            raise LegalDomainError(
                "illegal output ready prefix: io_toSbuffer_req_1_ready requires "
                "io_toSbuffer_req_0_ready"
            )
        write_signal(self._sink_ready[0], r0, "io_toSbuffer_req_0_ready")
        write_signal(self._sink_ready[1], r1, "io_toSbuffer_req_1_ready")
        _commit_written(self._sink_ready[0])
        _commit_written(self._sink_ready[1])
        self._ready_state = (r0, r1)

    def set_reset(self, asserted: Any) -> None:
        value = 1 if bool(asserted) else 0
        write_signal(self._reset, value, "reset")
        if value == 0:
            _withdraw_written(self._reset)
        else:
            _commit_written(self._reset)
        self._reset_state = value

    def _bits_value(self, lane: int, request: Any | None) -> dict[str, int]:
        value = _idle_payload() if request is None else request.payload.drive_dict()
        if lane == 0:
            value["deqPtrMove"] = (
                0 if request is None else int(request.credit)
            )
        return value

    def _drive_offer(self, offer: InputOffer | None) -> None:
        for lane, lane_bundle in enumerate(self._input_lanes):
            request = None if offer is None else offer.request_for_lane(lane)
            lane_bundle.bits.drive(self._bits_value(lane, request))
            for _, leaf in lane_bundle.bits.leaves():
                _commit_written(leaf)
            valid_value = 0 if request is None else 1
            write_signal(
                lane_bundle.valid,
                valid_value,
                f"io_fromDeqModule_{lane}_valid",
            )
            if valid_value == 0:
                _withdraw_written(lane_bundle.valid)
            else:
                _commit_written(lane_bundle.valid)

    def _withdraw_offer(self) -> None:
        for lane, lane_bundle in enumerate(self._input_lanes):
            write_signal(lane_bundle.valid, 0, f"io_fromDeqModule_{lane}_valid")
            _withdraw_written(lane_bundle.valid)
            lane_bundle.bits.drive(self._bits_value(lane, None))
            for _, leaf in lane_bundle.bits.leaves():
                _commit_written(leaf)
        if self.checker is not None:
            self.checker.set_active_offer(None)
        self._active_offer = None

    def _sample_acceptance(
        self, offer: InputOffer | None
    ) -> tuple[list[int], list[int]]:
        accepted_lanes: list[int] = []
        rejected_lanes: list[int] = []
        if offer is None:
            return accepted_lanes, rejected_lanes
        for lane, _ in offer.lanes:
            if _read_int(self._input_lanes[lane].ready):
                accepted_lanes.append(lane)
            else:
                rejected_lanes.append(lane)
        return accepted_lanes, rejected_lanes

    @staticmethod
    def _result(
        tick: int,
        cycles: int,
        offer: InputOffer | None,
        accepted_lanes: list[int],
        rejected_lanes: list[int],
    ) -> OfferResult:
        accepted = tuple(
            offer.request_for_lane(lane)
            for lane in accepted_lanes
            if offer is not None and offer.request_for_lane(lane) is not None
        )
        rejected = tuple(
            offer.request_for_lane(lane)
            for lane in rejected_lanes
            if offer is not None and offer.request_for_lane(lane) is not None
        )
        return OfferResult(
            tick=tick,
            cycles=cycles,
            accepted=accepted,
            rejected=rejected,
            accepted_lanes=tuple(accepted_lanes),
            rejected_lanes=tuple(rejected_lanes),
        )

    async def drive_cycle(self, offer: InputOffer | None = None) -> OfferResult:
        """Drive one offer for exactly one cycle, then withdraw it."""
        await self._align_falling()
        self._active_offer = offer
        if self.checker is not None:
            self.checker.set_active_offer(offer)
        self._drive_offer(offer)
        try:
            drive_event = await DriveStable(self.clock)
            accepted_lanes, rejected_lanes = self._sample_acceptance(offer)
            await RisingEdge(self.clock)
        finally:
            self._withdraw_offer()
        return self._result(
            drive_event.tick, 1, offer, accepted_lanes, rejected_lanes
        )

    async def drive_noise_cycle(self, payloads: tuple[Any, Any]) -> None:
        """Drive one idle cycle with valid low and explicit payload noise."""
        await self._align_falling()
        self._active_offer = None
        if self.checker is not None:
            self.checker.set_active_offer(None)
        for lane, lane_bundle in enumerate(self._input_lanes):
            payload = payloads[lane]
            bits = payload.drive_dict()
            if lane == 0:
                bits["deqPtrMove"] = 0
            lane_bundle.bits.drive(bits)
            for _, leaf in lane_bundle.bits.leaves():
                _commit_written(leaf)
            write_signal(
                lane_bundle.valid, 0, f"io_fromDeqModule_{lane}_valid"
            )
            _withdraw_written(lane_bundle.valid)
        try:
            await DriveStable(self.clock)
            await RisingEdge(self.clock)
        finally:
            self._withdraw_offer()

    async def send(
        self,
        transaction: InputOffer | None,
        *,
        timeout_cycles: int = 64,
    ) -> OfferResult:
        """Hold a nonempty offer until at least one offered lane is accepted.

        Payload and valid remain stable through non-accepting rising edges.
        A partial result reports only the lanes accepted at that legal prefix
        handshake; unaccepted requests are withdrawn and returned for upstream
        reordering/retry as new lane0 offers.
        """
        if transaction is None or not transaction.lanes:
            raise LegalDomainError("send requires at least one offered lane")
        if timeout_cycles <= 0:
            raise ValueError("timeout_cycles must be positive")
        await self._align_falling()
        self._active_offer = transaction
        if self.checker is not None:
            self.checker.set_active_offer(transaction)
        self._drive_offer(transaction)
        cycles = 0
        try:
            while True:
                drive_event = await DriveStable(self.clock)
                accepted_lanes, rejected_lanes = self._sample_acceptance(transaction)
                await RisingEdge(self.clock)
                cycles += 1
                if accepted_lanes:
                    return self._result(
                        drive_event.tick,
                        cycles,
                        transaction,
                        accepted_lanes,
                        rejected_lanes,
                    )
                if cycles >= timeout_cycles:
                    uids = tuple(request.uid for _, request in transaction.lanes)
                    raise DriverTimeoutError(
                        f"offer UIDs {uids} not accepted within "
                        f"{timeout_cycles} cycles"
                    )
        finally:
            self._withdraw_offer()
