"""Slice transaction environment, cycle monitors, and coverage integration."""

from __future__ import annotations

import asyncio
from collections import deque
from contextlib import suppress
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping

from toffee import ClockCycles, DriveStable, FallingEdge, RisingEdge, SamplingMonitor

from suites.cache.l2.testbenches.slice0 import coverage as coverage_model

from .bundle import CHANNEL_SPECS, PORT_SPECS, SlicePorts
from .drivers import SliceLevelDriver, SliceReadyValidDriver, make_single_cycle_driver
from .model import (
    ARequest,
    CRequest,
    DResponse,
    LedgerStatus,
    PrefetchRequest,
    RequestRecord,
    RxSnpRequest,
    SliceModelError,
    SliceReferenceModel,
)
from .transaction import (
    EmittedTransaction,
    ResponseExpectation,
    ResponseTimeoutError,
    SampledResponse,
    TransactionContractError,
    ValidatedRequest,
    expectation_from_accepted,
    normalize_request,
    request_channel,
    validate_fields,
)


@dataclass(frozen=True)
class CycleObservation:
    """All relevant channel snapshots captured before one rising clock edge."""

    tick: int
    phase: str
    snapshots: Mapping[str, Any]
    fires: frozenset[str]

    def channel(self, name: str) -> Any:
        return self.snapshots[name]


@dataclass(frozen=True)
class AcceptedTransaction:
    uid: str
    channel: str
    record: RequestRecord
    drive_tick: int | None


_FORMAL_COVERAGE: dict[str, Any] | None = None
# RequestArb and MainPipe use a 10-bit resetIdx to clear all 1024 directory
# sets after reset; RequestArb holds channel admission closed until it reaches 0.
_RESET_INITIALIZATION_CYCLES = 1024


def _formal_coverage() -> dict[str, Any]:
    global _FORMAL_COVERAGE
    if _FORMAL_COVERAGE is None:
        _FORMAL_COVERAGE = coverage_model.instantiate_formal_coverage()
    return _FORMAL_COVERAGE


def _fields_of(channel: str) -> tuple[str, ...]:
    return tuple(CHANNEL_SPECS[channel])


def _payload_fields(channel: str) -> tuple[str, ...]:
    return tuple(name for name in CHANNEL_SPECS[channel] if name != "valid")


def _bit(snapshot: Any, field: str) -> int:
    return int(snapshot[field].as_int())


def _event_tick(event: Any, fallback: int) -> int:
    tick = getattr(event, "tick", fallback)
    return int(tick)


def _is_fire(valid: Any, ready: Any) -> bool:
    return bool(int(valid.as_int()) and int(ready.as_int()))


class SliceEnv:
    """Own the real port bindings, single driver set, monitor, and ledger."""

    def __init__(self, dut: Any, *, capture_coverage: bool = True) -> None:
        self.dut = dut
        self.ports = SlicePorts(dut)
        self.model = SliceReferenceModel()
        self.capture_coverage = capture_coverage
        self._formal_groups = _formal_coverage() if capture_coverage else {}
        self._cycle_index = 0
        self._history: deque[CycleObservation] = deque(maxlen=128)
        self._d_responses: deque[tuple[int, DResponse]] = deque(maxlen=128)
        self._response_snapshots: dict[tuple[str, int], Any] = {}
        self._ready_levels: dict[str, int] = {
            "b": 0,
            "d": 0,
            "l1hint": 0,
            "prefetch_resp": 0,
            "tx_req": 0,
            "tx_rsp": 0,
            "tx_dat": 0,
        }
        self._pcrd_pending_tick: list[int | None] = [None] * 16
        self._pcrd_delayed_sampled = [False] * 16
        self._prev_l2miss = 0
        self._prev_error_valid = 0
        self._prev_bore_outdata: int | None = None
        self._post_reset = False
        self._post_reset_completion_pending = False
        self._b_backpressure_seen = False
        self._d_backpressure_sources: set[int] = set()
        self._txrsp_backpressure_seen = False
        self._txdat_backpressure_seen = False
        self._txdat_burst_counts: dict[tuple[int, int, int], int] = {}
        self._l1hint_backpressure_seen = False
        self._pfresp_backpressure_seen = False
        self._pfresp_pressure_active = False
        self._non_l2_pf_watch: list[int] = []
        self._rxsnp_response_pending = 0
        self._d_progress: dict[str, dict[str, Any]] = {}
        self._grant_issue_ticks: dict[int, list[int]] = {}
        self._released_sinks: set[int] = set()
        self._ack_quiet_pending: list[tuple[int, int]] = []
        self._capacity_full_active = False
        self._writeback_completed_pending = False
        self._c_beat_counts: dict[tuple[int, int, int], int] = {}
        self._txreq_txn_ids: set[int] = set()
        self._completed_isolated_lines: set[tuple[int, int]] = set()
        self._pending_rxsnp_lines: list[tuple[int, int]] = []
        self._bist_selected_kind: str | None = None
        self._prev_perf: tuple[int, ...] | None = None
        self._perf_refill_pending_tick: int | None = None
        self._heartbeat_task: asyncio.Task[None] | None = None
        self.initialized = False
        self.released = False
        self._capture_error: Exception | None = None

        self._build_drivers_and_monitor()

    @property
    def drivers(self) -> tuple[Any, ...]:
        return self._drivers

    @property
    def monitor(self) -> SamplingMonitor:
        return self.cycle_monitor

    @property
    def history(self) -> tuple[CycleObservation, ...]:
        return tuple(self._history)

    @property
    def last_cycle(self) -> CycleObservation | None:
        return self._history[-1] if self._history else None

    def _build_drivers_and_monitor(self) -> None:
        clock = self.ports.pin("clock")
        a_driver = SliceReadyValidDriver(
            clock=clock,
            channel_bundle=self.ports.bundle("a_input"),
            payload_fields=_payload_fields("a_input"),
            valid_pin=getattr(self.ports.bundle("a_input"), "valid"),
            ready_pin=self.ports.pin("io_in_a_ready"),
            encoder=lambda request: request.payload(),
            name="slice.a.request",
        )
        c_driver = SliceReadyValidDriver(
            clock=clock,
            channel_bundle=self.ports.bundle("c_input"),
            payload_fields=_payload_fields("c_input"),
            valid_pin=getattr(self.ports.bundle("c_input"), "valid"),
            ready_pin=self.ports.pin("io_in_c_ready"),
            encoder=lambda request: request.payload(),
            name="slice.c.request",
        )
        prefetch_driver = SliceReadyValidDriver(
            clock=clock,
            channel_bundle=self.ports.bundle("prefetch_req"),
            payload_fields=_payload_fields("prefetch_req"),
            valid_pin=getattr(self.ports.bundle("prefetch_req"), "valid"),
            ready_pin=self.ports.pin("io_prefetch_req_ready"),
            encoder=lambda request: request.payload(),
            name="slice.prefetch.request",
        )
        rxsnp_driver = SliceReadyValidDriver(
            clock=clock,
            channel_bundle=self.ports.bundle("rx_snp"),
            payload_fields=_payload_fields("rx_snp"),
            valid_pin=getattr(self.ports.bundle("rx_snp"), "valid"),
            ready_pin=self.ports.pin("io_out_rx_snp_ready"),
            encoder=lambda request: request.payload(),
            name="slice.rx.snp",
        )
        e_driver = make_single_cycle_driver(
            clock=clock,
            bundle=self.ports.bundle("e_input"),
            field_names=_fields_of("e_input"),
            name="slice.e",
        )
        rxrsp_driver = make_single_cycle_driver(
            clock=clock,
            bundle=self.ports.bundle("rx_rsp"),
            field_names=_fields_of("rx_rsp"),
            name="slice.rx.rsp",
        )
        rxdat_driver = make_single_cycle_driver(
            clock=clock,
            bundle=self.ports.bundle("rx_dat"),
            field_names=_fields_of("rx_dat"),
            name="slice.rx.dat",
        )
        bist_driver = make_single_cycle_driver(
            clock=clock,
            bundle=self.ports.bundle("bore_children_input"),
            field_names=_fields_of("bore_children_input"),
            name="slice.bist",
        )

        self._a_driver = a_driver
        self._c_driver = c_driver
        self._prefetch_driver = prefetch_driver
        self._rxsnp_driver = rxsnp_driver
        self._e_driver = e_driver
        self._rxrsp_driver = rxrsp_driver
        self._rxdat_driver = rxdat_driver
        self._bist_driver = bist_driver

        request_owned = {
            spec.port
            for channel in ("a_input", "c_input", "prefetch_req", "rx_snp")
            for spec in CHANNEL_SPECS[channel].values()
        }
        single_cycle_owned = {
            spec.port
            for channel in (
                "e_input",
                "rx_rsp",
                "rx_dat",
                "bore_children_input",
            )
            for spec in CHANNEL_SPECS[channel].values()
        }
        level_ports = tuple(
            spec.port
            for spec in PORT_SPECS.values()
            if spec.direction == "in"
            and spec.port != "clock"
            and spec.port not in request_owned
            and spec.port not in single_cycle_owned
        )
        self._level_driver = SliceLevelDriver(
            clock=clock,
            signals={
                port: self.ports.pin(port)
                for port in level_ports
            },
            name="slice.levels",
        )
        self._drivers = (
            a_driver,
            c_driver,
            prefetch_driver,
            rxsnp_driver,
            e_driver,
            rxrsp_driver,
            rxdat_driver,
            bist_driver,
            self._level_driver,
        )
        self.cycle_monitor = SamplingMonitor(
            DriveStable(clock),
            capture=self._capture_cycle,
            delivery="latest",
            capacity=1,
        )

    def _install_default_levels(self) -> None:
        self._set_input("reset", 0)
        for port in (
            "io_in_b_ready",
            "io_in_d_ready",
            "io_l1Hint_ready",
            "io_prefetch_resp_ready",
            "io_out_tx_req_ready",
            "io_out_tx_rsp_ready",
            "io_out_tx_dat_ready",
        ):
            self._set_input(port, 0)
        for index in range(16):
            self._set_input(f"io_pCrd_{index}_grant", 0)
            self._pcrd_pending_tick[index] = None
            self._pcrd_delayed_sampled[index] = False
        for index in range(18):
            for local_name, spec in CHANNEL_SPECS[f"sram_bore_{index}"].items():
                self._set_input(spec.port, 0)
        self._ready_levels = {name: 0 for name in self._ready_levels}

    def _set_input(self, port: str, value: int) -> None:
        spec = PORT_SPECS[port]
        if spec.direction != "in":
            raise ValueError(f"{port} is not an environment-driven input")
        if type(value) is not int or not 0 <= value < (1 << spec.width):
            raise ValueError(
                f"invalid value {value!r} for {port} ({spec.width} bits)"
            )
        self.ports.pin(port).Set(value)

    async def initialize(self) -> "SliceEnv":
        if self.initialized:
            raise RuntimeError("SliceEnv.initialize() may only run once")
        self._install_default_levels()
        self._heartbeat_task = asyncio.create_task(
            self._heartbeat_loop(), name="slice-drive-heartbeat"
        )
        await self.reset(assert_cycles=2, release_cycles=2, _initial=True)
        self.initialized = True
        self.released = False
        self._raise_capture_error()
        return self

    def _raise_capture_error(self) -> None:
        """Surface the first sampled-ledger error in the active test call."""
        if self._capture_error is not None:
            raise self._capture_error

    async def _heartbeat_loop(self) -> None:
        """Request one empty drive slot per cycle so DriveStable observes tails."""
        while True:
            transfer = self._level_driver.send({})
            try:
                await transfer
            except BaseException:
                cancel = getattr(transfer, "cancel", None)
                if callable(cancel):
                    cancel()
                raise
            await RisingEdge(self.ports.pin("clock"))

    async def shutdown(self) -> None:
        """Stop passive monitoring support before Execution closes its drivers."""
        task = self._heartbeat_task
        self._heartbeat_task = None
        if task is None:
            return
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task

    async def reset(
        self,
        *,
        assert_cycles: int = 2,
        release_cycles: int = 2,
        _initial: bool = False,
    ) -> None:
        if assert_cycles <= 0 or release_cycles <= 0:
            raise ValueError("reset assertion and release cycles must be positive")
        self.model.idle_reset(self._cycle_index)
        self._set_input("reset", 1)
        await self._advance_cycles(assert_cycles)
        asserted = self.ports.snapshot("status_output")
        if _bit(asserted, "error_valid") != 0:
            raise AssertionError("M-ENV-RESET io_error_valid did not clear under reset")
        self._sample(
            "FG-RESET",
            {
                "reset_event": "idle_reset_asserted",
                "reset_phase": "asserted",
            },
            action="reset_assert",
        )
        if _bit(asserted, "error_valid") == 0:
            self._sample(
                "FG-PF-HINT-STATS",
                {
                    "status_perf_event": "error_reset_clear",
                    "stat_flow": "cleared",
                },
                action="reset_clear",
            )
        if self._prev_l2miss:
            self._sample(
                "FG-PF-HINT-STATS",
                {
                    "status_perf_event": "l2miss_cleared",
                    "stat_flow": "cleared",
                },
                action="reset_l2miss_clear",
            )
        self._prev_l2miss = 0
        self._prev_error_valid = 0

        self._set_input("reset", 0)
        await self._advance_cycles(release_cycles)
        released = self.ports.snapshot("status_output")
        if _bit(released, "error_valid") != 0:
            raise AssertionError("M-ENV-RESET io_error_valid rose after reset")
        self._sample(
            "FG-RESET",
            {
                "reset_event": "idle_reset_released",
                "reset_phase": "released",
            },
            action="reset_release",
        )
        await self._advance_cycles(_RESET_INITIALIZATION_CYCLES)
        self._post_reset = True
        self._post_reset_completion_pending = False
        self._b_backpressure_seen = False
        self._d_backpressure_sources.clear()
        self._txrsp_backpressure_seen = False
        self._txdat_backpressure_seen = False
        self._txdat_burst_counts.clear()
        self._l1hint_backpressure_seen = False
        self._pfresp_backpressure_seen = False
        self._pfresp_pressure_active = False
        self._non_l2_pf_watch.clear()
        self._rxsnp_response_pending = 0
        self._d_progress.clear()
        self._grant_issue_ticks.clear()
        self._released_sinks.clear()
        self._ack_quiet_pending.clear()
        self._capacity_full_active = False
        self._writeback_completed_pending = False
        self._c_beat_counts.clear()
        self._txreq_txn_ids.clear()
        self._completed_isolated_lines.clear()
        self._pending_rxsnp_lines.clear()
        self._bist_selected_kind = None
        self._perf_refill_pending_tick = None
        self._raise_capture_error()

    def set_ready(self, channel: str, enabled: bool) -> None:
        ports = {
            "b": "io_in_b_ready",
            "d": "io_in_d_ready",
            "l1hint": "io_l1Hint_ready",
            "prefetch_resp": "io_prefetch_resp_ready",
            "tx_req": "io_out_tx_req_ready",
            "tx_rsp": "io_out_tx_rsp_ready",
            "tx_dat": "io_out_tx_dat_ready",
        }
        if channel not in ports:
            raise KeyError(f"unknown ready channel {channel!r}")
        value = 1 if enabled else 0
        self._set_input(ports[channel], value)
        self._ready_levels[channel] = value

    def grant_pcrd(self, index: int, enabled: bool) -> None:
        if type(index) is not int or not 0 <= index < 16:
            raise ValueError(f"pCrd index out of range: {index!r}")
        self._set_input(f"io_pCrd_{index}_grant", 1 if enabled else 0)

    def drive_sram_bore(self, index: int, controls: Mapping[str, int]) -> None:
        if type(index) is not int or not 0 <= index < 18:
            raise ValueError(f"SRAM bore index out of range: {index!r}")
        specs = CHANNEL_SPECS[f"sram_bore_{index}"]
        unknown = set(controls) - set(specs)
        if unknown:
            raise KeyError(f"unknown SRAM bore controls: {sorted(unknown)}")
        for field, value in controls.items():
            if type(value) is not int:
                raise TypeError(f"{field} must be an integer")
            self._set_input(specs[field].port, value)

    def validate_fields(
        self,
        channel: str,
        values: Mapping[str, Any],
        *,
        include_valid: bool = False,
    ) -> Mapping[str, int]:
        """Validate exact field names and width ranges at the public boundary."""
        return validate_fields(
            channel,
            values,
            include_valid=include_valid,
        )

    def validate_request(
        self,
        channel: str,
        request: Any,
        *,
        uid: str | None = None,
    ) -> ValidatedRequest:
        """Validate a typed request or mapping without mutating the ledger."""
        normalized = normalize_request(channel, request, uid=uid)
        self.ports.validate_values(
            normalized.channel,
            normalized.payload(),
            omitted={"valid": 0},
        )
        return normalized

    def emit(
        self,
        channel: str,
        request: Any,
        *,
        uid: str | None = None,
    ) -> EmittedTransaction:
        """Offer one request to its driver without waiting for acceptance."""
        routes = {
            "a": ("a", self._a_driver),
            "a_input": ("a", self._a_driver),
            "c": ("c", self._c_driver),
            "c_input": ("c", self._c_driver),
            "prefetch_req": ("prefetch_req", self._prefetch_driver),
            "rx_snp": ("rx_snp", self._rxsnp_driver),
        }
        if channel not in routes:
            raise KeyError(f"unknown request channel {channel!r}")
        model_channel, driver = routes[channel]
        return self._emit_ready_valid(
            model_channel,
            driver,
            request,
            uid=uid,
        )

    def emit_a(
        self,
        request: Any,
        *,
        uid: str | None = None,
    ) -> EmittedTransaction:
        return self._emit_ready_valid("a", self._a_driver, request, uid=uid)

    def emit_c(
        self,
        request: Any,
        *,
        uid: str | None = None,
    ) -> EmittedTransaction:
        return self._emit_ready_valid("c", self._c_driver, request, uid=uid)

    def emit_prefetch(
        self,
        request: Any,
        *,
        uid: str | None = None,
    ) -> EmittedTransaction:
        return self._emit_ready_valid(
            "prefetch_req",
            self._prefetch_driver,
            request,
            uid=uid,
        )

    def emit_rxsnp(
        self,
        request: Any,
        *,
        uid: str | None = None,
    ) -> EmittedTransaction:
        return self._emit_ready_valid(
            "rx_snp",
            self._rxsnp_driver,
            request,
            uid=uid,
        )

    async def wait_accepted(
        self,
        emission: EmittedTransaction,
    ) -> AcceptedTransaction:
        """Wait for the real handshake after a request was emitted."""
        if not isinstance(emission, EmittedTransaction):
            raise TypeError("wait_accepted() expects an EmittedTransaction")
        accepted = await emission.wait_accepted()
        self._raise_capture_error()
        return accepted

    async def send_a(self, request: ARequest) -> AcceptedTransaction:
        return await self.wait_accepted(self.emit_a(request))

    async def send_c(self, request: CRequest) -> AcceptedTransaction:
        return await self.wait_accepted(self.emit_c(request))

    async def send_prefetch(
        self, request: PrefetchRequest
    ) -> AcceptedTransaction:
        return await self.wait_accepted(self.emit_prefetch(request))

    async def send_rxsnp(self, request: RxSnpRequest) -> AcceptedTransaction:
        return await self.wait_accepted(self.emit_rxsnp(request))

    def _emit_ready_valid(
        self,
        channel: str,
        driver: Any,
        request: Any,
        *,
        uid: str | None = None,
    ) -> EmittedTransaction:
        if not self.initialized:
            raise RuntimeError("call initialize() before emitting requests")
        if self.released:
            raise RuntimeError("environment has already been released")
        normalized = self.validate_request(channel, request, uid=uid)
        offered_tick = self._cycle_index
        offered_uid = self.model.offer(
            channel,
            normalized,
            tick=offered_tick,
        )
        task = asyncio.create_task(
            self._drive_emission(
                offered_uid,
                channel,
                driver,
                normalized,
            ),
            name=f"slice-emission-{offered_uid}",
        )
        task.add_done_callback(
            lambda done, offered_uid=offered_uid: self._cleanup_emission_task(
                offered_uid,
                done,
            )
        )
        return EmittedTransaction(
            uid=offered_uid,
            channel=channel,
            request=normalized,
            offered_tick=offered_tick,
            _acceptance_task=task,
        )

    async def _drive_emission(
        self,
        uid: str,
        channel: str,
        driver: Any,
        request: ValidatedRequest,
    ) -> AcceptedTransaction:
        try:
            event = await driver.send(request)
        except BaseException:
            record = self.model.offered.get(uid)
            if record is not None and record.accepted_tick is None:
                with suppress(KeyError, ValueError):
                    self.model.cancel_offer(uid)
            raise
        record = self.model.accepted_for(uid)
        tick = getattr(event, "tick", record.accepted_tick)
        return AcceptedTransaction(
            uid=uid,
            channel=channel,
            record=record,
            drive_tick=None if tick is None else int(tick),
        )

    def _cleanup_emission_task(
        self,
        uid: str,
        task: asyncio.Task[Any],
    ) -> None:
        # A task cancelled before its coroutine starts still needs ledger cleanup.
        record = self.model.offered.get(uid)
        if record is None or record.accepted_tick is not None:
            return
        with suppress(KeyError, ValueError):
            self.model.cancel_offer(uid)

    async def send_e_ack(self, sink: int) -> None:
        payload = {"valid": 1, "bits_sink": sink}
        self.ports.validate_values("e_input", payload)
        await self._e_driver.send(payload)

    async def send_rxrsp(self, payload: Mapping[str, int]) -> None:
        complete = self._complete_payload("rx_rsp", payload)
        self.ports.validate_values("rx_rsp", complete)
        await self._rxrsp_driver.send(complete)

    async def send_rxdat(self, payload: Mapping[str, int]) -> None:
        complete = self._complete_payload("rx_dat", payload)
        self.ports.validate_values("rx_dat", complete)
        await self._rxdat_driver.send(complete)

    async def send_bist(self, payload: Mapping[str, int]) -> None:
        complete = self._complete_payload("bore_children_input", payload)
        self.ports.validate_values("bore_children_input", complete)
        await self._bist_driver.send(complete)

    def _complete_payload(
        self,
        channel: str,
        values: Mapping[str, int],
    ) -> dict[str, int]:
        allowed = set(_payload_fields(channel))
        unknown = set(values) - allowed - {"valid"}
        missing = allowed - set(values)
        if unknown:
            raise KeyError(f"{channel} received unknown fields: {sorted(unknown)}")
        if missing:
            raise KeyError(f"{channel} is missing fields: {sorted(missing)}")
        if "valid" in CHANNEL_SPECS[channel]:
            result = {"valid": int(values.get("valid", 1))}
        else:
            result = {}
        result.update(values)
        return result

    async def _advance_cycles(self, cycles: int) -> None:
        await ClockCycles(self.ports.pin("clock"), cycles)
        # Return on the low phase so callers may change level inputs without
        # racing the next rising edge that the DUT and monitor sample.
        await FallingEdge(self.ports.pin("clock"))

    async def step(
        self,
        cycles: int = 1,
        *,
        raise_capture_error: bool = True,
    ) -> CycleObservation | None:
        if cycles <= 0:
            raise ValueError("cycles must be positive")
        await self._advance_cycles(cycles)
        if raise_capture_error:
            self._raise_capture_error()
        return self.last_cycle

    async def wait_for_fire(
        self,
        channel: str,
        *,
        timeout_cycles: int = 32,
        after_tick: int | None = None,
    ) -> CycleObservation:
        """Wait for one observed ready/valid or valid-only channel fire."""
        known_channels = {
            "a",
            "b",
            "c",
            "d",
            "e",
            "l1hint",
            "prefetch_req",
            "prefetch_resp",
            "tx_req",
            "tx_rsp",
            "tx_dat",
            "rx_snp",
            "rx_rsp",
            "rx_dat",
        }
        if channel not in known_channels:
            raise KeyError(f"unknown channel fire {channel!r}")
        if timeout_cycles <= 0:
            raise ValueError("timeout_cycles must be positive")
        for _ in range(timeout_cycles + 1):
            self._raise_capture_error()
            observation = self.last_cycle
            if observation is not None and channel in observation.fires:
                if after_tick is None or observation.tick > after_tick:
                    return observation
            if _ == timeout_cycles:
                break
            await self._advance_cycles(1)
            self._raise_capture_error()
        raise TimeoutError(
            f"M-ENV-FIRE-TIMEOUT channel={channel} did not fire within "
            f"{timeout_cycles} cycles"
        )

    async def wait_for_completion(
        self,
        uid: str,
        *,
        timeout_cycles: int = 32,
    ) -> RequestRecord:
        if timeout_cycles <= 0:
            raise ValueError("timeout_cycles must be positive")
        if uid not in self.model.offered:
            raise KeyError(uid)
        for _ in range(timeout_cycles):
            self._raise_capture_error()
            record = self.model.offered[uid]
            if record.completed_tick is not None:
                return record
            await self._advance_cycles(1)
            self._raise_capture_error()
        record = self.model.offered[uid]
        if record.completed_tick is None:
            raise TimeoutError(
                f"M-ENV-TIMEOUT uid={uid} did not complete within {timeout_cycles} cycles"
            )
        return record

    async def wait_response(
        self,
        transaction: EmittedTransaction | AcceptedTransaction,
        *,
        timeout_cycles: int = 32,
        expectation: ResponseExpectation | None = None,
    ) -> SampledResponse:
        """Return and check the first bounded completion for a transaction.

        The response carries the sampled widths.  Unless an explicit
        independent expectation is supplied, the criterion is derived only
        from accepted input history and staged-RTL spec widths.
        """
        if timeout_cycles <= 0:
            raise ValueError("timeout_cycles must be positive")
        if isinstance(transaction, EmittedTransaction):
            accepted = await self.wait_accepted(transaction)
        elif isinstance(transaction, AcceptedTransaction):
            accepted = transaction
        else:
            raise TypeError(
                "wait_response() expects an EmittedTransaction or "
                "AcceptedTransaction"
            )

        uid = accepted.uid
        if uid not in self.model.offered:
            raise KeyError(uid)
        for _ in range(timeout_cycles):
            self._raise_capture_error()
            record = self.model.offered[uid]
            if record.completed_tick is not None:
                break
            await self._advance_cycles(1)
            self._raise_capture_error()
        record = self.model.offered[uid]
        if record.completed_tick is None:
            raise ResponseTimeoutError(
                f"M-API-TIMEOUT uid={uid} did not return within "
                f"{timeout_cycles} cycles"
            )

        completion = record.completion or {}
        kind = completion.get("kind")
        if kind == "d":
            response_channel = "d_output"
        elif kind == "prefetch_resp":
            response_channel = "prefetch_resp"
        else:
            raise TransactionContractError(
                f"completion kind {kind!r} has no sampled response channel"
            )

        completion_tick = int(record.completed_tick)
        snapshot = self._response_snapshots.get(
            (response_channel, completion_tick)
        )
        if snapshot is None:
            for observation in reversed(self._history):
                if observation.tick == completion_tick:
                    snapshot = observation.snapshots.get(response_channel)
                    break
        if snapshot is None:
            raise TransactionContractError(
                f"uid={uid} completed at tick={completion_tick} but "
                f"{response_channel} snapshot was not captured"
            )

        response = SampledResponse.from_snapshot(
            uid=uid,
            channel=accepted.channel,
            response_channel=response_channel,
            completion_tick=completion_tick,
            snapshot=snapshot,
        )
        criterion = (
            expectation
            if expectation is not None
            else expectation_from_accepted(accepted)
        )
        criterion.verify(response)
        return response

    def latest_d_response(self, *, source: int | None = None) -> DResponse | None:
        for _tick, response in reversed(self._d_responses):
            if source is None or response.source == source:
                return response
        return None

    async def finish(
        self,
        *,
        timeout_cycles: int = 0,
        observe_cycles: int = 1,
    ) -> LedgerStatus:
        """Settle only autonomous tail activity; never invent or flush a response."""
        if timeout_cycles < 0 or observe_cycles < 0:
            raise ValueError("finish cycle windows must be non-negative")
        self._raise_capture_error()
        for _ in range(timeout_cycles):
            if self.model.status().closed:
                break
            await self._advance_cycles(1)
            self._raise_capture_error()
        if observe_cycles:
            await self._advance_cycles(observe_cycles)
        self._raise_capture_error()
        return self.model.require_closed()

    def _capture_cycle(self, event: Any) -> CycleObservation:
        tick = _event_tick(event, self._cycle_index)
        self._cycle_index = max(self._cycle_index + 1, tick + 1)
        snapshots = {
            name: self.ports.snapshot(name) for name in self.ports.names()
        }
        snapshots = MappingProxyType(snapshots)
        fires: set[str] = set()

        a_fire = _is_fire(
            snapshots["a_input"].valid, snapshots["a_ready"].value
        )
        b_fire = _is_fire(
            snapshots["b_output"].valid, snapshots["b_ready"].value
        )
        c_fire = _is_fire(
            snapshots["c_input"].valid, snapshots["c_ready"].value
        )
        d_fire = _is_fire(
            snapshots["d_output"].valid, snapshots["d_ready"].value
        )
        e_fire = bool(_bit(snapshots["e_input"], "valid"))
        l1hint_fire = _is_fire(
            snapshots["l1hint_output"].valid,
            snapshots["l1hint_ready"].value,
        )
        prefetch_req_fire = _is_fire(
            snapshots["prefetch_req"].valid,
            snapshots["prefetch_req_ready"].value,
        )
        prefetch_resp_fire = _is_fire(
            snapshots["prefetch_resp"].valid,
            snapshots["prefetch_resp_ready"].value,
        )
        txreq_fire = _is_fire(
            snapshots["tx_req"].valid, snapshots["tx_req_ready"].value
        )
        txrsp_fire = _is_fire(
            snapshots["tx_rsp"].valid, snapshots["tx_rsp_ready"].value
        )
        txdat_fire = _is_fire(
            snapshots["tx_dat"].valid, snapshots["tx_dat_ready"].value
        )
        rxsnp_fire = _is_fire(
            snapshots["rx_snp"].valid, snapshots["rx_snp_ready"].value
        )
        rxrsp_fire = bool(_bit(snapshots["rx_rsp"], "valid"))
        rxdat_fire = bool(_bit(snapshots["rx_dat"], "valid"))

        for name, flag in (
            ("a", a_fire),
            ("b", b_fire),
            ("c", c_fire),
            ("d", d_fire),
            ("e", e_fire),
            ("l1hint", l1hint_fire),
            ("prefetch_req", prefetch_req_fire),
            ("prefetch_resp", prefetch_resp_fire),
            ("tx_req", txreq_fire),
            ("tx_rsp", txrsp_fire),
            ("tx_dat", txdat_fire),
            ("rx_snp", rxsnp_fire),
            ("rx_rsp", rxrsp_fire),
            ("rx_dat", rxdat_fire),
        ):
            if flag:
                fires.add(name)

        accepted_records: dict[str, RequestRecord] = {}
        d_response: DResponse | None = None
        completed_record: RequestRecord | None = None
        ack_matched = False

        def observe_without_losing_coverage(operation: Any) -> tuple[bool, Any]:
            try:
                return True, operation()
            except (SliceModelError, ValueError) as exc:
                # Keep the first semantic failure for the test body, but let
                # later independent observations reach the coverage monitor.
                if self._capture_error is None:
                    self._capture_error = exc
                return False, None

        for channel_name, fired in (
            ("a", a_fire),
            ("c", c_fire),
            ("prefetch_req", prefetch_req_fire),
            ("rx_snp", rxsnp_fire),
        ):
            if fired:
                accepted_ok, accepted_record = observe_without_losing_coverage(
                    lambda channel_name=channel_name: self.model.accept_next(
                        channel_name,
                        tick,
                    )
                )
                if accepted_ok:
                    accepted_records[channel_name] = accepted_record

        if d_fire:
            response_snapshot = snapshots["d_output"]
            candidate_response = DResponse(
                tick=tick,
                source=_bit(response_snapshot, "bits_source"),
                sink=_bit(response_snapshot, "bits_sink"),
                opcode=_bit(response_snapshot, "bits_opcode"),
                param=_bit(response_snapshot, "bits_param"),
                denied=_bit(response_snapshot, "bits_denied"),
                corrupt=_bit(response_snapshot, "bits_corrupt"),
            )
            d_ok, observed_record = observe_without_losing_coverage(
                lambda: self.model.observe_d(candidate_response)
            )
            if d_ok:
                d_response = candidate_response
                completed_record = observed_record
                self._d_responses.append((tick, candidate_response))
                self._response_snapshots[("d_output", tick)] = response_snapshot
        if b_fire:
            observe_without_losing_coverage(lambda: self.model.observe_b(tick))
        if prefetch_resp_fire:
            prefetch_ok, _ = observe_without_losing_coverage(
                lambda: self.model.observe_prefetch_resp(tick)
            )
            if prefetch_ok:
                self._response_snapshots[("prefetch_resp", tick)] = snapshots[
                    "prefetch_resp"
                ]
        if e_fire:
            e_ok, matched = observe_without_losing_coverage(
                lambda: self.model.observe_e_ack(
                    _bit(snapshots["e_input"], "bits_sink")
                )
            )
            ack_matched = bool(e_ok and matched)
        if rxrsp_fire:
            observe_without_losing_coverage(lambda: self.model.observe_rx("rxrsp", tick))
        if rxdat_fire:
            observe_without_losing_coverage(lambda: self.model.observe_rx("rxdat", tick))

        observation = CycleObservation(
            tick=tick,
            phase="drive_stable_before_rising",
            snapshots=snapshots,
            fires=frozenset(fires),
        )
        self._history.append(observation)

        if self.capture_coverage:
            self._sample_cycle_coverage(
                observation,
                accepted_records=accepted_records,
                d_response=d_response,
                completed_record=completed_record,
                ack_matched=ack_matched,
                flags={
                    "a": a_fire,
                    "b": b_fire,
                    "c": c_fire,
                    "d": d_fire,
                    "e": e_fire,
                    "l1hint": l1hint_fire,
                    "prefetch_req": prefetch_req_fire,
                    "prefetch_resp": prefetch_resp_fire,
                    "tx_req": txreq_fire,
                    "tx_rsp": txrsp_fire,
                    "tx_dat": txdat_fire,
                    "rx_snp": rxsnp_fire,
                    "rx_rsp": rxrsp_fire,
                    "rx_dat": rxdat_fire,
                },
            )
        return observation

    def _sample(
        self,
        group_id: str,
        record: Mapping[str, Any],
        *,
        action: str,
    ) -> None:
        if not self.capture_coverage:
            return
        self._formal_groups[group_id].sample(
            coverage_model._complete_record(group_id, record),
            metadata={"tick": self._cycle_index, "action": action},
            details=False,
        )

    def _record_isolated_line_completion(
        self,
        line_key: tuple[int, int],
        *,
        action: str,
    ) -> None:
        tag, set_index = line_key
        adjacent_completed = any(
            prior_tag == tag and abs(prior_set - set_index) == 1
            or prior_set == set_index and prior_tag != tag
            for prior_tag, prior_set in self._completed_isolated_lines
        )
        self._completed_isolated_lines.add(line_key)
        if adjacent_completed:
            self._sample(
                "FG-HIT-MISS",
                {
                    "cache_access_event": "adjacent_way_isolated",
                    "memory_flow": "completed",
                },
                action=action,
            )

    def _sample_cycle_coverage(
        self,
        observation: CycleObservation,
        *,
        accepted_records: Mapping[str, RequestRecord],
        d_response: DResponse | None,
        completed_record: RequestRecord | None,
        ack_matched: bool,
        flags: Mapping[str, bool],
    ) -> None:
        snaps = observation.snapshots
        tick = observation.tick

        # Maintain per-request monitor state used only to classify real events
        # into coverage bins.  It never supplies expected response values.
        for channel_name, accepted_record in accepted_records.items():
            if accepted_record.route != "d":
                continue
            line_key: tuple[int, int] | None = None
            if channel_name in {"a", "c"}:
                address = int(accepted_record.fields.get("bits_address", 0))
                line_key = (
                    (address >> 18) & ((1 << 30) - 1),
                    (address >> 8) & 0x3FF,
                )
            progress: dict[str, Any] = {
                "channel": channel_name,
                "line_key": line_key,
                "refill": False,
                "txreq": False,
                "rxrsp": False,
                "merged": False,
                "pf_source": accepted_record.fields.get("bits_pfSource"),
            }
            if line_key is not None:
                same_line_uids = [
                    uid
                    for uid, record in self.model.outstanding.items()
                    if uid != accepted_record.uid
                    and record.channel in {"a", "c"}
                    and (
                        (
                            int(record.fields.get("bits_address", 0)) >> 18
                        )
                        & ((1 << 30) - 1),
                        (int(record.fields.get("bits_address", 0)) >> 8)
                        & 0x3FF,
                    )
                    == line_key
                ]
                if same_line_uids:
                    progress["merged"] = True
                    for uid in same_line_uids:
                        if uid in self._d_progress:
                            self._d_progress[uid]["merged"] = True
                    self._sample(
                        "FG-HIT-MISS",
                        {
                            "cache_access_event": "same_line_merged",
                            "memory_flow": "in_progress",
                        },
                        action="same_line_merged",
                    )
            self._d_progress[accepted_record.uid] = progress
            if (
                channel_name == "prefetch_req"
                and progress.get("pf_source") not in (8, 9)
            ):
                self._non_l2_pf_watch.append(int(accepted_record.accepted_tick))
            if self._capacity_full_active:
                self._sample(
                    "FG-HIT-MISS",
                    {
                        "cache_access_event": "capacity_release_progress",
                        "memory_flow": "outstanding",
                    },
                    action="capacity_release_outstanding",
                )
                self._sample(
                    "FG-HIT-MISS",
                    {
                        "cache_access_event": "capacity_release_progress",
                        "memory_flow": "completed",
                    },
                    action="capacity_release_completed",
                )
                self._capacity_full_active = False

        if self._post_reset and any(
            flags[name]
            for name in ("a", "c", "prefetch_req", "rx_snp")
        ):
            self._sample(
                "FG-RESET",
                {
                    "reset_event": "post_reset_accepted",
                    "reset_phase": "accepted",
                },
                action="post_reset_accept",
            )
            self._post_reset = False
            self._post_reset_completion_pending = True

        a_valid = bool(_bit(snaps["a_input"], "valid"))
        a_ready = bool(_bit(snaps["a_ready"], "value"))
        pf_valid = bool(_bit(snaps["prefetch_req"], "valid"))
        pf_ready = bool(_bit(snaps["prefetch_req_ready"], "value"))

        if a_valid and not a_ready:
            self._sample(
                "FG-ACCEPT",
                {
                    "a_map_event": "backpressure_wait",
                    "accept_flow": "waiting",
                },
                action="a_backpressure",
            )
            outstanding_a_c = sum(
                1
                for record in self.model.outstanding.values()
                if record.channel in {"a", "c"} and record.route == "d"
            )
            if outstanding_a_c >= 16:
                self._capacity_full_active = True
                self._sample(
                    "FG-HIT-MISS",
                    {
                        "cache_access_event": "capacity_16_full",
                        "memory_flow": "backpressured",
                    },
                    action="capacity_16_full",
                )
        if flags["a"]:
            record = accepted_records["a"]
            variant = (
                record.fields.get("bits_opcode") != 4
                or record.fields.get("bits_param") != 0
                or record.fields.get("bits_size") != 5
                or record.fields.get("bits_corrupt") != 0
            )
            self._sample(
                "FG-ACCEPT",
                {
                    "a_map_event": "variant_accept" if variant else "single_accept",
                    "accept_flow": "accepted",
                },
                action="a_accept",
            )

        if a_valid and pf_valid:
            if flags["a"]:
                self._sample(
                    "FG-ACCEPT",
                    {
                        "prefetch_arb_event": "both_a_wins",
                        "accept_flow": "accepted",
                    },
                    action="prefetch_arb_both_a_wins",
                )
            elif not flags["prefetch_req"]:
                self._sample(
                    "FG-ACCEPT",
                    {
                        "prefetch_arb_event": "both_stalled",
                        "accept_flow": "waiting",
                    },
                    action="prefetch_arb_both_stalled",
                )
        elif a_valid and flags["a"]:
            self._sample(
                "FG-ACCEPT",
                {
                    "prefetch_arb_event": "a_only_accept",
                    "accept_flow": "accepted",
                },
                action="prefetch_arb_a_only",
            )
        elif pf_valid and flags["prefetch_req"]:
            self._sample(
                "FG-ACCEPT",
                {
                    "prefetch_arb_event": "prefetch_only_accept",
                    "accept_flow": "accepted",
                },
                action="prefetch_arb_prefetch_only",
            )

        c_valid = bool(_bit(snaps["c_input"], "valid"))
        c_ready = bool(_bit(snaps["c_ready"], "value"))
        if c_valid and not c_ready:
            self._sample(
                "FG-ACCEPT",
                {
                    "c_accept_event": "backpressure_wait",
                    "accept_flow": "waiting",
                },
                action="c_backpressure",
            )
        if flags["c"]:
            c_record = accepted_records["c"]
            c_opcode = int(c_record.fields.get("bits_opcode", 0))
            c_size = int(c_record.fields.get("bits_size", 0))
            c_source = int(c_record.fields.get("bits_source", 0))
            c_address = int(c_record.fields.get("bits_address", 0))
            c_key = (c_source, c_address, c_opcode)
            c_beat = self._c_beat_counts.get(c_key, 0) + 1
            self._c_beat_counts[c_key] = c_beat
            if c_opcode == 5 and c_size == 6:
                c_event = (
                    "release_last_accept" if c_beat >= 2 else "release_nonlast_accept"
                )
            elif c_size == 6 and c_beat >= 2:
                c_event = "multibeat_last_accept"
            else:
                c_event = "single_beat_accept"
            self._sample(
                "FG-ACCEPT",
                {
                    "c_accept_event": c_event,
                    "accept_flow": "accepted",
                },
                action="c_accept",
            )

        b_valid = bool(_bit(snaps["b_output"], "valid"))
        b_ready = bool(_bit(snaps["b_ready"], "value"))
        if b_valid and not b_ready:
            self._b_backpressure_seen = True
            self._sample(
                "FG-L1-RESP",
                {
                    "b_response_event": "backpressure_wait",
                    "response_flow": "waiting",
                },
                action="b_backpressure",
            )
        if flags["b"]:
            self._sample(
                "FG-L1-RESP",
                {
                    "b_response_event": "delivered",
                    "response_flow": "delivered",
                },
                action="b_delivery",
            )
            if self._b_backpressure_seen:
                self._sample(
                    "FG-L1-RESP",
                    {
                        "b_response_event": "backpressure_recovered_delivery",
                        "response_flow": "delivered",
                    },
                    action="b_backpressure_recovered",
                )
                self._b_backpressure_seen = False
            self._sample(
                "FG-L1-RESP",
                {
                    "b_response_event": "completion_observed",
                    "response_flow": "completed",
                },
                action="b_completion",
            )
            if self._rxsnp_response_pending:
                self._rxsnp_response_pending -= 1
                self._sample(
                    "FG-CHI-RX",
                    {
                        "rxsnp_event": "response_issued",
                        "rx_flow": "completed",
                    },
                    action="rxsnp_b_response",
                )

        d_valid = bool(_bit(snaps["d_output"], "valid"))
        d_ready = bool(_bit(snaps["d_ready"], "value"))
        if d_valid and not d_ready:
            d_source = _bit(snaps["d_output"], "bits_source")
            self._d_backpressure_sources.add(d_source)
            self._sample(
                "FG-L1-RESP",
                {
                    "d_response_event": "backpressure_wait",
                    "response_flow": "waiting",
                },
                action="d_backpressure",
            )
        if d_response is not None:
            progress = self._d_progress.pop(completed_record.uid, {})
            d_sink_low = d_response.sink & 0xF
            self._grant_issue_ticks.setdefault(d_sink_low, []).append(tick)
            if d_response.denied:
                self._sample(
                    "FG-L1-RESP",
                    {
                        "d_response_event": "denied",
                        "response_flow": "delivered",
                    },
                    action="d_denied",
                )
            if d_response.corrupt:
                self._sample(
                    "FG-L1-RESP",
                    {
                        "d_response_event": "corrupt",
                        "response_flow": "delivered",
                    },
                    action="d_corrupt",
                )
            if progress.get("refill"):
                self._sample(
                    "FG-L1-RESP",
                    {
                        "d_response_event": "refill_delivery",
                        "response_flow": "delivered",
                    },
                    action="d_refill_delivery",
                )
            is_hit_completion = (
                completed_record.channel == "a"
                and not progress.get("txreq")
                and not progress.get("refill")
            )
            if is_hit_completion:
                self._sample(
                    "FG-L1-RESP",
                    {
                        "d_response_event": "hit_delivery",
                        "response_flow": "delivered",
                    },
                    action="d_hit_delivery",
                )
            if d_response.source in self._d_backpressure_sources:
                self._sample(
                    "FG-L1-RESP",
                    {
                        "d_response_event": "backpressure_recovered",
                        "response_flow": "delivered",
                    },
                    action="d_backpressure_recovered",
                )
                self._d_backpressure_sources.discard(d_response.source)
            self._sample(
                "FG-L1-RESP",
                {
                    "d_response_event": "completion_observed",
                    "response_flow": "completed",
                },
                action="d_delivery",
            )

            if completed_record.channel == "a":
                self._sample(
                    "FG-ACCEPT",
                    {
                        "a_map_event": "response_complete",
                        "accept_flow": "completed",
                    },
                    action="a_response_complete",
                )
            elif completed_record.channel == "c":
                self._sample(
                    "FG-ACCEPT",
                    {
                        "c_accept_event": "response_complete",
                        "accept_flow": "completed",
                    },
                    action="c_response_complete",
                )
            if self._post_reset_completion_pending:
                self._sample(
                    "FG-RESET",
                    {
                        "reset_event": "post_reset_completed",
                        "reset_phase": "completed",
                    },
                    action="post_reset_complete",
                )
                self._post_reset_completion_pending = False

            if progress.get("merged"):
                self._sample(
                    "FG-HIT-MISS",
                    {
                        "cache_access_event": "same_line_merged",
                        "memory_flow": "completed",
                    },
                    action="same_line_completed",
                )
            elif is_hit_completion:
                self._sample(
                    "FG-HIT-MISS",
                    {
                        "cache_access_event": "hit_completed",
                        "memory_flow": "completed",
                    },
                    action="hit_completed",
                )
            if is_hit_completion:
                line_key = progress.get("line_key")
                if line_key is not None:
                    self._record_isolated_line_completion(
                        line_key,
                        action="adjacent_hit_line",
                    )
            if progress.get("refill"):
                self._sample(
                    "FG-HIT-MISS",
                    {
                        "refill_event": "request_completed",
                        "memory_flow": "completed",
                    },
                    action="refill_request_completed",
                )
                self._sample(
                    "FG-CHI-RX",
                    {
                        "rxdat_event": "refill_completed",
                        "rx_flow": "completed",
                    },
                    action="rxdat_refill_completed",
                )
            if progress.get("rxrsp"):
                self._sample(
                    "FG-CHI-RX",
                    {
                        "rxrsp_event": "completion_propagated",
                        "rx_flow": "completed",
                    },
                    action="rxrsp_completion_propagated",
                )
            self._sample(
                "FG-HIT-MISS",
                {"memory_flow": "completed"},
                action="memory_completed",
            )
            if self._capacity_full_active:
                self._sample(
                    "FG-HIT-MISS",
                    {
                        "cache_access_event": "capacity_release_progress",
                        "memory_flow": "outstanding",
                    },
                    action="capacity_release_outstanding",
                )
            if self._writeback_completed_pending:
                self._sample(
                    "FG-HIT-MISS",
                    {
                        "release_event": "next_access_completed",
                        "memory_flow": "slot_reused",
                    },
                    action="release_next_access",
                )
                self._writeback_completed_pending = False
            if (
                completed_record.channel == "prefetch_req"
                and progress.get("pf_source") not in (8, 9)
            ):
                self._sample(
                    "FG-PF-HINT-STATS",
                    {
                        "pfresp_event": "non_l2pft_kept_off_channel",
                        "stat_flow": "cleared",
                    },
                    action="pfresp_non_l2pft",
                )
            if d_sink_low in self._released_sinks:
                self._released_sinks.discard(d_sink_low)
                self._sample(
                    "FG-L1-RESP",
                    {
                        "e_ack_event": "slot_reuse_observed",
                        "response_flow": "completed",
                    },
                    action="e_slot_reuse",
                )
            self._ack_quiet_pending = [
                item
                for item in self._ack_quiet_pending
                if item[1] != d_sink_low
            ]

        if flags["e"] and ack_matched:
            e_sink = _bit(snaps["e_input"], "bits_sink")
            e_low = e_sink & 0xF
            self._sample(
                "FG-L1-RESP",
                {
                    "e_ack_event": "matched_ack",
                    "response_flow": "acknowledged",
                },
                action="e_ack",
            )
            issue_ticks = self._grant_issue_ticks.get(e_low)
            issue_tick = issue_ticks.pop(0) if issue_ticks else None
            if issue_tick is not None and tick > issue_tick:
                self._sample(
                    "FG-L1-RESP",
                    {
                        "e_ack_event": "delayed_ack",
                        "response_flow": "acknowledged",
                    },
                    action="e_delayed_ack",
                )
            self._released_sinks.add(e_low)
            self._ack_quiet_pending.append((tick, e_low))

        for ack_tick, ack_sink in list(self._ack_quiet_pending):
            if tick - ack_tick >= 2:
                self._ack_quiet_pending.remove((ack_tick, ack_sink))
                self._sample(
                    "FG-L1-RESP",
                    {
                        "e_ack_event": "no_new_d_observed",
                        "response_flow": "acknowledged",
                    },
                    action="e_no_new_d",
                )

        txreq_valid = bool(_bit(snaps["tx_req"], "valid"))
        txreq_ready = bool(_bit(snaps["tx_req_ready"], "value"))
        if txreq_valid and not txreq_ready:
            self._sample(
                "FG-CHI-TX",
                {
                    "txreq_event": "backpressured_wait",
                    "tx_flow": "waiting",
                },
                action="txreq_backpressure",
            )
        if flags["tx_req"]:
            txreq_qos = _bit(snaps["tx_req"], "bits_qos")
            txreq_txn = _bit(snaps["tx_req"], "bits_txnID")
            self._txreq_txn_ids.add(txreq_txn)
            # TXREQ marks its high-priority pipeReq entry with qos=0xE;
            # opcode values overlap between ordinary reads and writebacks.
            txreq_class = "pipe_request" if txreq_qos == 0xE else "mshr_request"
            self._sample(
                "FG-CHI-TX",
                {"txreq_event": "delivered", "tx_flow": "delivered"},
                action="txreq_delivery",
            )
            self._sample(
                "FG-CHI-TX",
                {"txreq_event": txreq_class, "tx_flow": "completed"},
                action=f"txreq_{txreq_class}",
            )
            if self.model.status().outstanding > 1:
                self._sample(
                    "FG-CHI-TX",
                    {
                        "txreq_event": "concurrent_delivery",
                        "tx_flow": "delivered",
                    },
                    action="txreq_concurrent_delivery",
                )
            for progress in self._d_progress.values():
                progress["txreq"] = True

        txrsp_valid = bool(_bit(snaps["tx_rsp"], "valid"))
        txrsp_ready = bool(_bit(snaps["tx_rsp_ready"], "value"))
        if txrsp_valid and not txrsp_ready:
            self._txrsp_backpressure_seen = True
            self._sample(
                "FG-CHI-TX",
                {"txrsp_event": "dispatch_wait", "tx_flow": "waiting"},
                action="txrsp_wait",
            )
        if flags["tx_rsp"]:
            self._sample(
                "FG-CHI-TX",
                {"txrsp_event": "delivered", "tx_flow": "delivered"},
                action="txrsp_delivery",
            )
            if self._txrsp_backpressure_seen:
                self._sample(
                    "FG-CHI-TX",
                    {
                        "txrsp_event": "backpressure_recovered",
                        "tx_flow": "completed",
                    },
                    action="txrsp_backpressure_recovered",
                )
                self._txrsp_backpressure_seen = False
            if self._rxsnp_response_pending:
                self._rxsnp_response_pending -= 1
                self._sample(
                    "FG-CHI-RX",
                    {
                        "rxsnp_event": "response_issued",
                        "rx_flow": "completed",
                    },
                    action="rxsnp_txrsp_response",
                )

        txdat_valid = bool(_bit(snaps["tx_dat"], "valid"))
        txdat_ready = bool(_bit(snaps["tx_dat_ready"], "value"))
        txdat_opcode = _bit(snaps["tx_dat"], "bits_opcode")
        txdat_id = _bit(snaps["tx_dat"], "bits_dataID")
        # CopyBackWrData plus the full-write/evict opcode low nibbles.
        is_writeback_txdat = txdat_opcode in {0x02, 0x04, 0x05, 0x07, 0x0B, 0x0D}
        if txdat_valid and is_writeback_txdat:
            self._sample(
                "FG-HIT-MISS",
                {
                    "release_event": "writeback_started",
                    "memory_flow": "in_progress",
                },
                action="writeback_started",
            )
        if txdat_valid and not txdat_ready:
            self._txdat_backpressure_seen = True
            self._sample(
                "FG-CHI-TX",
                {"txdat_event": "dispatch_wait", "tx_flow": "waiting"},
                action="txdat_wait",
            )
        if flags["tx_dat"]:
            txdat_tgt = _bit(snaps["tx_dat"], "bits_tgtID")
            txdat_txn = _bit(snaps["tx_dat"], "bits_txnID")
            txdat_db = _bit(snaps["tx_dat"], "bits_dbID")
            txdat_key = (txdat_tgt, txdat_txn, txdat_db)
            prior_beats = self._txdat_burst_counts.get(txdat_key, 0)
            self._txdat_burst_counts[txdat_key] = prior_beats + 1
            if prior_beats > 0 or txdat_id == 2:
                self._sample(
                    "FG-CHI-TX",
                    {
                        "txdat_event": "multibeat_delivered",
                        "tx_flow": "completed",
                    },
                    action="txdat_multibeat",
                )
            else:
                self._sample(
                    "FG-CHI-TX",
                    {
                        "txdat_event": "single_beat_delivered",
                        "tx_flow": "delivered",
                    },
                    action="txdat_single",
                )
            if self._txdat_backpressure_seen:
                self._sample(
                    "FG-CHI-TX",
                    {
                        "txdat_event": "backpressure_recovered",
                        "tx_flow": "completed",
                    },
                    action="txdat_backpressure_recovered",
                )
                self._txdat_backpressure_seen = False
            if txdat_id == 2:
                if self._pending_rxsnp_lines:
                    line_key = self._pending_rxsnp_lines.pop(0)
                    self._record_isolated_line_completion(
                        line_key,
                        action="rxsnp_data_completion",
                    )
                if is_writeback_txdat:
                    self._sample(
                        "FG-HIT-MISS",
                        {
                            "release_event": "writeback_completed",
                            "memory_flow": "completed",
                        },
                        action="writeback_completed",
                    )
                    self._writeback_completed_pending = True

        pcrd_active = 0
        for index in range(16):
            query_valid = bool(
                _bit(snaps[f"pcrd_{index}_query"], "valid")
            )
            grant = bool(
                _bit(snaps[f"pcrd_{index}_grant"], "value")
            )
            if query_valid:
                pcrd_active += 1
                if self._pcrd_pending_tick[index] is None:
                    self._pcrd_pending_tick[index] = tick
                    self._pcrd_delayed_sampled[index] = False
                    self._sample(
                        "FG-CHI-TX",
                        {"pcrd_event": "query_active", "tx_flow": "waiting"},
                        action="pcrd_query",
                    )
                elif not self._pcrd_delayed_sampled[index]:
                    self._pcrd_delayed_sampled[index] = True
                    self._sample(
                        "FG-CHI-TX",
                        {"pcrd_event": "delayed_grant", "tx_flow": "waiting"},
                        action="pcrd_delayed",
                    )
            if grant and self._pcrd_pending_tick[index] is not None:
                self._pcrd_pending_tick[index] = None
                self._pcrd_delayed_sampled[index] = False
                self._sample(
                    "FG-CHI-TX",
                    {
                        "pcrd_event": "grant_paired",
                        "tx_flow": "delivered",
                    },
                    action="pcrd_grant",
                )
        if pcrd_active == 16:
            self._sample(
                "FG-CHI-TX",
                {"pcrd_event": "all16_active", "tx_flow": "completed"},
                action="pcrd_all16",
            )

        rxsnp_valid = bool(_bit(snaps["rx_snp"], "valid"))
        rxsnp_ready = bool(_bit(snaps["rx_snp_ready"], "value"))
        if rxsnp_valid and not rxsnp_ready:
            self._sample(
                "FG-CHI-RX",
                {
                    "rxsnp_event": "backpressure_wait",
                    "rx_flow": "waiting",
                },
                action="rxsnp_backpressure",
            )
        if flags["rx_snp"]:
            self._rxsnp_response_pending += 1
            snoop_addr = _bit(snaps["rx_snp"], "bits_addr")
            self._pending_rxsnp_lines.append(
                (
                    (snoop_addr >> 15) & ((1 << 30) - 1),
                    (snoop_addr >> 5) & 0x3FF,
                )
            )
            self._sample(
                "FG-CHI-RX",
                {"rxsnp_event": "accepted", "rx_flow": "accepted"},
                action="rxsnp_accept",
            )
        if flags["rx_rsp"]:
            rxrsp_txn = _bit(snaps["rx_rsp"], "bits_txnID")
            rxrsp_low = rxrsp_txn & 0xFF
            matched = rxrsp_txn in self._txreq_txn_ids or any(
                (txn & 0xFF) == rxrsp_low for txn in self._txreq_txn_ids
            )
            if matched:
                rxrsp_event = (
                    "matching_error"
                    if _bit(snaps["rx_rsp"], "bits_respErr") != 0
                    else "matching_success"
                )
                self._sample(
                    "FG-CHI-RX",
                    {"rxrsp_event": rxrsp_event, "rx_flow": "accepted"},
                    action=f"rxrsp_{rxrsp_event}",
                )
                for progress in self._d_progress.values():
                    progress["rxrsp"] = True
        if flags["rx_dat"]:
            data_id = _bit(snaps["rx_dat"], "bits_dataID")
            event = (
                "first_beat"
                if data_id == 0
                else "last_beat"
                if data_id == 2
                else "middle_beat"
            )
            self._sample(
                "FG-CHI-RX",
                {"rxdat_event": event, "rx_flow": "accepted"},
                action="rxdat_accept",
            )
            self._sample(
                "FG-HIT-MISS",
                {"refill_event": event, "memory_flow": "in_progress"},
                action=f"refill_{event}",
            )
            for progress in self._d_progress.values():
                progress["refill"] = True

        l1hint_valid = bool(_bit(snaps["l1hint_output"], "valid"))
        l1hint_ready = bool(_bit(snaps["l1hint_ready"], "value"))
        if l1hint_valid and not l1hint_ready:
            self._l1hint_backpressure_seen = True
            self._sample(
                "FG-PF-HINT-STATS",
                {
                    "l1hint_event": "backpressure_wait",
                    "stat_flow": "waiting",
                },
                action="l1hint_backpressure",
            )
        if flags["l1hint"]:
            self._sample(
                "FG-PF-HINT-STATS",
                {"l1hint_event": "delivered", "stat_flow": "delivered"},
                action="l1hint_delivery",
            )
            if self._l1hint_backpressure_seen:
                self._sample(
                    "FG-PF-HINT-STATS",
                    {
                        "l1hint_event": "backpressure_recovered",
                        "stat_flow": "delivered",
                    },
                    action="l1hint_backpressure_recovered",
                )
                self._l1hint_backpressure_seen = False

        if bool(_bit(snaps["prefetch_train"], "valid")):
            train_hit = bool(_bit(snaps["prefetch_train"], "bits_hit"))
            self._sample(
                "FG-PF-HINT-STATS",
                {
                    "pftrain_event": "hit_training" if train_hit else "miss_training",
                    "stat_flow": "asserted",
                },
                action="prefetch_train",
            )
        if bool(_bit(snaps["cdp_triggers"], "valid")):
            cdp_hit = bool(_bit(snaps["cdp_triggers"], "bits_isHit"))
            self._sample(
                "FG-PF-HINT-STATS",
                {
                    "pftrain_event": (
                        "cdp_hit_trigger" if cdp_hit else "cdp_refill_trigger"
                    ),
                    "stat_flow": "asserted",
                },
                action="cdp_trigger",
            )

        pfresp_valid = bool(_bit(snaps["prefetch_resp"], "valid"))
        pfresp_ready = bool(_bit(snaps["prefetch_resp_ready"], "value"))
        if pfresp_valid and not pfresp_ready:
            self._pfresp_backpressure_seen = True
            self._sample(
                "FG-PF-HINT-STATS",
                {
                    "pfresp_event": "backpressure_wait",
                    "stat_flow": "waiting",
                },
                action="prefetch_resp_backpressure",
            )
            outstanding_pf = sum(
                1
                for record in self.model.outstanding.values()
                if record.channel == "prefetch_req"
                and record.route == "prefetch_resp"
            )
            if outstanding_pf >= 10:
                self._pfresp_pressure_active = True
                self._sample(
                    "FG-PF-HINT-STATS",
                    {
                        "pfresp_event": "queue_pressure",
                        "stat_flow": "asserted",
                    },
                    action="prefetch_resp_queue_pressure",
                )
        if flags["prefetch_resp"]:
            self._sample(
                "FG-PF-HINT-STATS",
                {
                    "pfresp_event": "from_l2pft_delivered",
                    "stat_flow": "delivered",
                },
                action="prefetch_resp_delivery",
            )
            if self._pfresp_pressure_active:
                self._sample(
                    "FG-PF-HINT-STATS",
                    {
                        "pfresp_event": "queue_recovered",
                        "stat_flow": "delivered",
                    },
                    action="prefetch_resp_queue_recovered",
                )
                self._pfresp_pressure_active = False
            self._pfresp_backpressure_seen = False
            if self._non_l2_pf_watch:
                self._non_l2_pf_watch.pop(0)
        for accepted_tick in list(self._non_l2_pf_watch):
            if tick - accepted_tick >= 64:
                self._non_l2_pf_watch.remove(accepted_tick)
                self._sample(
                    "FG-PF-HINT-STATS",
                    {
                        "pfresp_event": "non_l2pft_kept_off_channel",
                        "stat_flow": "cleared",
                    },
                    action="pfresp_non_l2pft_absent",
                )

        status = snaps["status_output"]
        error_valid = bool(_bit(status, "error_valid"))
        l2miss = bool(_bit(status, "l2miss"))
        if error_valid:
            self._sample(
                "FG-PF-HINT-STATS",
                {
                    "status_perf_event": "error_event",
                    "stat_flow": "asserted",
                },
                action="status_error",
            )
        if l2miss and not self._prev_l2miss:
            self._sample(
                "FG-PF-HINT-STATS",
                {
                    "status_perf_event": "l2miss_asserted",
                    "stat_flow": "asserted",
                },
                action="status_l2miss_assert",
            )
        elif self._prev_l2miss and not l2miss:
            self._sample(
                "FG-PF-HINT-STATS",
                {
                    "status_perf_event": "l2miss_cleared",
                    "stat_flow": "cleared",
                },
                action="status_l2miss_clear",
            )
        self._prev_l2miss = 1 if l2miss else 0
        self._prev_error_valid = 1 if error_valid else 0
        if bool(_bit(status, "datarefill_valid")):
            self._sample(
                "FG-PF-HINT-STATS",
                {
                    "status_perf_event": "data_refill_event",
                    "stat_flow": "delivered",
                },
                action="status_refill",
            )
            self._sample(
                "FG-HIT-MISS",
                {
                    "refill_event": "data_refill_observed",
                    "memory_flow": "completed",
                },
                action="data_refill_observed",
            )
            self._perf_refill_pending_tick = tick
        perf_snapshot = snaps["perf"]
        perf_values = tuple(
            _bit(perf_snapshot, name) for name in sorted(perf_snapshot)
        )
        if (
            self._perf_refill_pending_tick is not None
            and tick >= self._perf_refill_pending_tick + 4
            and self._prev_perf is not None
            and perf_values != self._prev_perf
        ):
            self._sample(
                "FG-PF-HINT-STATS",
                {
                    "status_perf_event": "perf_delayed_event",
                    "stat_flow": "delivered",
                },
                action="status_perf_delayed",
            )
            self._perf_refill_pending_tick = None
        self._prev_perf = perf_values

        bist = snaps["bore_children_input"]
        bist_ack = bool(_bit(snaps["bore_children_output"], "ack"))
        bist_outdata = _bit(snaps["bore_children_output"], "outdata")
        if bool(_bit(bist, "req")):
            array = _bit(bist, "array")
            all_selected = bool(_bit(bist, "all"))
            if all_selected:
                self._bist_selected_kind = "mbist_all"
                self._sample(
                    "FG-BIST",
                    {
                        "bist_select_event": "mbist_all",
                        "bist_phase": "selected",
                    },
                    action="bist_select_all",
                )
                self._sample(
                    "FG-BIST",
                    {
                        "bist_pipeline_event": "request_sampled",
                        "bist_phase": "pending",
                    },
                    action="bist_request_sampled_all",
                )
            elif 0x11 <= array <= 0x1A:
                self._bist_selected_kind = "pipe0_array"
                self._sample(
                    "FG-BIST",
                    {
                        "bist_select_event": "pipe0_array",
                        "bist_pipeline_event": "request_sampled",
                        "bist_phase": "pending",
                    },
                    action="bist_select_pipe0",
                )
            elif 0x1B <= array <= 0x22:
                self._bist_selected_kind = "pipe1_array"
                self._sample(
                    "FG-BIST",
                    {
                        "bist_select_event": "pipe1_array",
                        "bist_pipeline_event": "request_sampled",
                        "bist_phase": "pending",
                    },
                    action="bist_select_pipe1",
                )
            else:
                self._bist_selected_kind = "nonselected"
                self._sample(
                    "FG-BIST",
                    {
                        "bist_select_event": "nonselected",
                        "bist_pipeline_event": "idle_unselected",
                        "bist_phase": "idle",
                    },
                    action="bist_nonselected",
                )
        if bist_ack:
            ack_record: dict[str, Any] = {
                "bist_pipeline_event": "ack_returned",
                "bist_phase": "acknowledged",
            }
            if self._bist_selected_kind in {"pipe0_array", "pipe1_array", "mbist_all"}:
                ack_record["bist_select_event"] = self._bist_selected_kind
            self._sample(
                "FG-BIST",
                ack_record,
                action="bist_ack",
            )
            self._bist_selected_kind = None
        if (
            self._prev_bore_outdata is not None
            and bist_outdata != self._prev_bore_outdata
        ):
            self._sample(
                "FG-BIST",
                {
                    "bist_pipeline_event": "outdata_updated",
                    "bist_phase": "acknowledged",
                },
                action="bist_outdata",
            )
        self._prev_bore_outdata = bist_outdata

    def release_inputs(self) -> None:
        """Restore all externally driven inputs to zero after drivers close."""
        if self.released:
            return
        for spec in PORT_SPECS.values():
            if spec.direction == "in" and spec.port != "clock":
                self.ports.pin(spec.port).Set(0)
        self.released = True


__all__ = [
    "AcceptedTransaction",
    "CycleObservation",
    "SliceEnv",
    "_formal_coverage",
]
