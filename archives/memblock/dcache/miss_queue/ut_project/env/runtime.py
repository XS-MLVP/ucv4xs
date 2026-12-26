"""MissQueue transaction environment assembled around one Toffee Execution.

`MissQueueEnv` is the only object tests talk to.  It owns:

* the root XCommClockBackend and single Execution (no direct DUT Step);
* one `QueryPortDriver` per queryMQ port and one `InputBundleDriver` per
  responder/passive input bundle (each physical input claimed once);
* SamplingMonitors for query acceptance, Acquire, Grant, MainPipe install,
  Finish, RefillInfo and CMO handshakes, consumed by exactly one stream each;
* an independent `ProtocolChecker` recording per-uid obligations and
  comparing captured snapshots against independent expectations;
* coverage.py sampling through the single compare-and-sample path.

Lifecycle vocabulary used by the transaction API: emission (offer/emit),
acceptance (QueryAccept from the req_valid&&ready fire), response
(wait_response/wait_acquire/wait_install/wait_finish/wait_refill_info) and end
obligations (pending_obligations/finish/end).  Tests only call these methods;
they never write pins or call DUT Step directly.
"""

from __future__ import annotations

import asyncio
from collections import defaultdict
from types import MappingProxyType
from typing import Any, Callable, Mapping

from toffee import (
    Bundle,
    ClockCycles,
    DriveStable,
    Execution,
    MonitorClosedError,
    RisingEdge,
    SamplingMonitor,
    Value,
    XCommClockBackend,
)

from coverage import COVERAGE_GROUPS, instantiate_group, manual_sample

from .checker import (
    AcquireEvent,
    CheckerError,
    FinishEvent,
    InstallEvent,
    ProtocolChecker,
    RefillEvent,
)
from .components import (
    EnvLifecycleError,
    EnvTimeoutError,
    InputBundleDriver,
    QueryPortDriver,
    bundle_snapshot,
    drive_level,
    ensure_falling,
    make_fire_monitor,
    pulse_input,
    write_pin_level,
)
from .transactions import (
    CmoRequest,
    GrantBeat,
    MainPipeResponse,
    ProbeRequest,
    QueryAccept,
    QueryRequest,
    S2Info,
    S3Info,
    StoreBlockRequest,
    TransactionValidationError,
    snapshot_to_ints,
)


# Named bin codes for every functional coverage point (must match coverage.py).
_COV_BIN_CODES: dict[str, dict[str, int]] = {
    "req_ready_outcome": {"not_ready": 0, "ready": 1},
    "acquire_req_kind": {"load": 0, "store_partial": 1, "store_full": 2, "amo": 3},
    "acquire_channel": {"channel0": 0, "channel1": 1},
    "alloc_mode": {
        "single": 0,
        "consecutive": 1,
        "same_cycle": 2,
        "after_free": 3,
        "not_applicable": 99,
    },
    "alloc_slot": {
        "slot0": 0,
        "slot1": 1,
        "slot_mid": 2,
        "slot_high": 3,
        "not_applicable": 99,
    },
    "alloc_accept": {"rejected": 0, "accepted": 1},
    "merge_hit_kind": {"load_hit": 0, "store_hit": 1, "not_applicable": 99},
    "merge_miss_kind": {
        "alias_miss": 0,
        "block_miss": 1,
        "amo_nomerge": 2,
        "window_closed": 3,
        "not_applicable": 99,
    },
    "merge_multi_kind": {
        "leader_follower": 0,
        "incompatible_nomerge": 1,
        "port0_accounting": 2,
        "not_applicable": 99,
    },
    "store_perm_kind": {
        "full_overwrite_perm": 0,
        "partial_block": 1,
        "coh_pair_change": 2,
        "not_applicable": 99,
    },
    "store_data_kind": {
        "single_partial": 0,
        "full_mask": 1,
        "cross_beat": 2,
        "second_merge": 3,
        "not_applicable": 99,
    },
    "amo_btot_kind": {"amo_fields": 0, "btot_way": 1, "not_applicable": 99},
    "refill_behaviour": {
        "two_beat_assembly": 0,
        "backpressure": 1,
        "incomplete_hold": 2,
        "replay": 3,
        "not_applicable": 99,
    },
    "refill_info_outcome": {
        "hit": 0,
        "s2_miss": 1,
        "not_last_beat": 2,
        "invalid_entry": 3,
        "not_applicable": 99,
    },
    "refill_info_field": {
        "store_data": 0,
        "store_mask_all_ones": 1,
        "miss_param": 2,
        "error_bits": 3,
        "refill_latency_zero": 4,
        "not_applicable": 99,
    },
    "refill_error_kind": {
        "denied": 0,
        "corrupt": 1,
        "or_combo": 2,
        "nodata_grant": 3,
        "not_applicable": 99,
    },
    "finish_outcome": {
        "sink_same_channel": 0,
        "backpressure": 1,
        "single_finish": 2,
        "not_applicable": 99,
    },
    "finish_channel": {"channel0": 0, "channel1": 1, "not_applicable": 99},
    "release_control": {
        "finish_only": 0,
        "ack_miss_queue_only": 1,
        "s3_refill_resp_only": 2,
        "subset_combo": 3,
        "amo_vs_non_amo": 4,
        "not_applicable": 99,
    },
    "reuse_outcome": {
        "consensus_release": 0,
        "all_free_id0": 1,
        "middle_slot_reuse": 2,
        "not_applicable": 99,
    },
    "release_state": {"in_flight": 0, "released": 1, "not_applicable": 99},
    "probe_replace_case": {
        "before_first_beat": 0,
        "after_first_beat": 1,
        "in_pipe_reg": 2,
        "alias_mismatch": 3,
        "block_mismatch": 4,
    },
    "probe_block_out": {"deasserted": 0, "asserted": 1},
    "replace_block_out": {"deasserted": 0, "asserted": 1},
    "store_block_case": {
        "block_match": 0,
        "block_match_diff_alias": 1,
        "block_mismatch": 2,
        "pipe_reg_match": 3,
    },
    "store_block_out": {"deasserted": 0, "asserted": 1},
    "cmo_opcode": {"clean": 0, "flush": 1, "inval": 2, "not_applicable": 99},
    "cmo_channel": {"channel0": 0, "channel1": 1, "not_applicable": 99},
    "cmo_ack_error": {
        "none": 0,
        "denied": 1,
        "corrupt": 2,
        "both": 3,
        "not_applicable": 99,
    },
    "cmo_backpressure_kind": {
        "a_channel_bp": 0,
        "resp_bp": 1,
        "serial_reject": 2,
        "not_applicable": 99,
    },
    "store_flag_value": {"empty": 0, "busy": 1, "not_applicable": 99},
    "store_flag_transition": {
        "empty_to_busy": 0,
        "busy_to_empty": 1,
        "load_no_change": 2,
        "not_applicable": 99,
    },
    "store_flag_edge": {
        "pipe_reg_accept": 0,
        "entry_after_pipe": 1,
        "multi_release_first": 2,
        "multi_release_last": 3,
        "not_applicable": 99,
    },
    "reset_cancel_case": {
        "reset_inflight_entry": 0,
        "reset_pipe_reg": 1,
        "reset_cmo": 2,
        "cancel_idle": 3,
        "cancel_with_owner": 4,
        "not_applicable": 99,
    },
    "reset_contract_state": {"observed_open": 0, "contract_confirmed": 1},
    "full_boundary": {
        "not_full": 0,
        "alloc_boundary": 1,
        "full_16": 2,
        "after_release": 3,
        "not_applicable": 99,
    },
    "occupy_case": {
        "btot_entry": 0,
        "btot_pipe_reg": 1,
        "occupy_set_present": 2,
        "not_applicable": 99,
    },
    "occupy_fail_out": {"not_failed": 0, "failed": 1, "not_applicable": 99},
    "oos_bypass_group": {
        "spec_query": 0,
        "spec_fabric": 1,
        "forward": 2,
        "forward_stdata": 3,
        "l2_hint": 4,
        "wfi": 5,
        "l2_pf_store_only": 6,
        "prefetch_stat": 7,
        "perf": 8,
    },
    "oos_monitor_scope": {"monitored_only": 0, "main_path_observed": 1},
}


class _MonitorStream:
    """Single-consumer background reader for one SamplingMonitor."""

    def __init__(
        self,
        env: "MissQueueEnv",
        name: str,
        monitor: SamplingMonitor[Any],
        handler: Callable[[Any], None],
    ) -> None:
        self.env = env
        self.name = name
        self.monitor = monitor
        self.handler = handler
        self.task: asyncio.Task[None] | None = None

    def start(self, execution: Execution) -> None:
        if self.task is not None:
            raise EnvLifecycleError(f"monitor stream {self.name} already started")
        self.task = execution.external_task(self._run(), name=f"env.monitor.{self.name}")

    async def _run(self) -> None:
        try:
            while True:
                transfer = await self.monitor.recv()
                if self.env._async_error is not None:
                    continue
                try:
                    self.handler(transfer)
                except BaseException as error:
                    self.env._record_async_failure(error)
        except asyncio.CancelledError:
            raise
        except MonitorClosedError:
            return
        except BaseException as error:
            self.env._record_async_failure(error)

    async def stop(self) -> None:
        task = self.task
        self.task = None
        if task is None:
            return
        if not task.done():
            task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass


class MissQueueEnv:
    """Transaction environment for the real MissQueue DUT."""

    def __init__(
        self,
        dut: Any,
        bundles: Any,
        *,
        default_timeout_cycles: int = 32,
        coverage_capture: bool = True,
    ) -> None:
        if default_timeout_cycles <= 0:
            raise ValueError("default_timeout_cycles must be positive")
        self.dut = dut
        self.bundles = bundles
        self.clock = dut.clock
        self.backend = XCommClockBackend(dut.GetXClock())
        self.default_timeout_cycles = int(default_timeout_cycles)
        self.checker = ProtocolChecker()
        self._coverage_capture = bool(coverage_capture)
        self._coverage_groups = {
            key: instantiate_group(definition, key, capture=self._coverage_capture)
            for key, definition in COVERAGE_GROUPS.items()
        }

        self._port_locks = {port: asyncio.Lock() for port in range(4)}
        self._grant_locks = {channel: asyncio.Lock() for channel in (0, 1)}
        self._query_drivers: dict[int, QueryPortDriver] = {}
        self._input_drivers: dict[str, InputBundleDriver] = {}
        self._query_monitors: dict[int, SamplingMonitor[dict[str, int]]] = {}
        self._streams: list[_MonitorStream] = []
        self._monitors: list[SamplingMonitor[Any]] = []
        self._drivers: list[Any] = []

        self._acquires_by_channel: dict[int, list[AcquireEvent]] = {0: [], 1: []}
        self._acquire_cursor: dict[int, int] = {0: 0, 1: 0}
        self._installs: list[InstallEvent] = []
        self._install_cursor = 0
        self._finishes: list[FinishEvent] = []
        self._finish_cursor = 0
        self._refills: list[RefillEvent] = []
        self._refill_cursor = 0
        self._cmo_reqs: list[dict[str, int]] = []
        self._cmo_resps: list[dict[str, int]] = []
        self._cmo_resp_cursor = 0

        self._active_s2_miss_id: int | None = None
        self._wbq_blocked = {port: 0 for port in range(4)}
        self._async_error: BaseException | None = None
        self._execution: Execution | None = None
        self._started = False
        self._finished = False

        self._build_components()

    # ------------------------------------------------------------------
    # Construction.
    # ------------------------------------------------------------------
    def _build_components(self) -> None:
        for port in range(4):
            driver = QueryPortDriver(
                port=port,
                clock=self.clock,
                backend=self.backend,
                request_bundle=self.bundles[f"query_req_{port}"],
                out_bundle=self.bundles[f"query_out_{port}"],
                name=f"driver.queryMQ_{port}",
            )
            self._query_drivers[port] = driver
            self._drivers.append(driver)
            req = self.bundles[f"query_req_{port}"]
            out = self.bundles[f"query_out_{port}"]
            payload = {name: signal for name, signal in req.items() if name != "valid"}
            if port >= 1:
                payload["resp_id"] = out["resp_id"]
                payload["resp_handled"] = out["resp_handled"]
            monitor = make_fire_monitor(
                clock=self.clock,
                valid=req["valid"],
                ready=out["ready"],
                payload_fields=payload,
                name=f"query_accept_{port}",
            )
            self._query_monitors[port] = monitor
            self._monitors.append(monitor)

        for name in self.bundles.input_bundles:
            if name == "control" or name.startswith("query_req_"):
                continue
            driver = InputBundleDriver(
                bundle=self.bundles[name],
                clock=self.clock,
                backend=self.backend,
                name=f"driver.{name}",
            )
            self._input_drivers[name] = driver
            self._drivers.append(driver)

        # Acquire channel monitors.
        for channel in (0, 1):
            acquire = self.bundles[f"acquire_out_{channel}"]
            ready = self.bundles[f"acquire_ready_in_{channel}"]["ready"]
            payload = {name: signal for name, signal in acquire.items()}
            payload["ready"] = ready
            monitor = make_fire_monitor(
                clock=self.clock,
                valid=acquire["valid"],
                ready=ready,
                payload_fields=payload,
                name=f"acquire_{channel}",
            )
            self._add_stream(
                f"acquire_{channel}",
                monitor,
                lambda transfer, ch=channel: self._on_acquire(ch, transfer),
            )

        # Grant acceptance observations (env-driven D-channel input).
        for channel in (0, 1):
            grant = self.bundles[f"grant_in_{channel}"]
            ready = self.bundles[f"grant_ready_out_{channel}"]["ready"]
            payload = {name: signal for name, signal in grant.items()}
            payload["ready"] = ready
            monitor = make_fire_monitor(
                clock=self.clock,
                valid=grant["valid"],
                ready=ready,
                payload_fields=payload,
                name=f"grant_accept_{channel}",
            )
            self._add_stream(
                f"grant_accept_{channel}",
                monitor,
                lambda transfer, ch=channel: self._on_grant(ch, transfer),
            )

        # Finish channel monitors.
        for channel in (0, 1):
            finish = self.bundles[f"finish_out_{channel}"]
            ready = self.bundles[f"finish_ready_in_{channel}"]["ready"]
            payload = {
                "valid": finish["valid"],
                "ready": ready,
                "sink": finish["sink"],
            }
            monitor = make_fire_monitor(
                clock=self.clock,
                valid=finish["valid"],
                ready=ready,
                payload_fields=payload,
                name=f"finish_{channel}",
            )
            self._add_stream(
                f"finish_{channel}",
                monitor,
                lambda transfer, ch=channel: self._on_finish(ch, transfer),
            )

        # MainPipe install request monitor.
        install = self.bundles["main_pipe_req_out"]
        install_ready = self.bundles["main_pipe_req_ready_in"]["ready"]
        install_payload = {name: signal for name, signal in install.items()}
        install_payload["ready"] = install_ready
        self._add_stream(
            "main_pipe_req",
            make_fire_monitor(
                clock=self.clock,
                valid=install["valid"],
                ready=install_ready,
                payload_fields=install_payload,
                name="main_pipe_req",
            ),
            self._on_install,
        )

        # refill_info valid pulse monitor (shared with active s2 context).
        refill = self.bundles["refill_info_out"]
        refill_fields = Bundle({name: signal for name, signal in refill.items()})

        def capture_refill(event: Any) -> tuple[int | None, dict[str, int]]:
            return (
                self._active_s2_miss_id,
                bundle_snapshot(refill_fields),
            )

        refill_monitor = SamplingMonitor(
            Value(refill["valid"], 1, sample=DriveStable(self.clock)),
            capture=capture_refill,
            delivery="lossless",
            capacity=256,
        )
        self._add_stream("refill_info", refill_monitor, self._on_refill)

        # CMO handshake monitors.
        cmo_req = self.bundles["cmo_req_in"]
        cmo_req_ready = self.bundles["cmo_req_out"]["ready"]
        cmo_req_payload = {
            "valid": cmo_req["valid"],
            "ready": cmo_req_ready,
            "opcode": cmo_req["opcode"],
            "address": cmo_req["address"],
        }
        self._add_stream(
            "cmo_req",
            make_fire_monitor(
                clock=self.clock,
                valid=cmo_req["valid"],
                ready=cmo_req_ready,
                payload_fields=cmo_req_payload,
                name="cmo_req",
            ),
            lambda transfer: self._cmo_reqs.append(dict(transfer.value)),
        )
        cmo_resp = self.bundles["cmo_resp_out"]
        cmo_resp_ready = self.bundles["cmo_resp_in"]["ready"]
        cmo_resp_payload = {
            "valid": cmo_resp["valid"],
            "ready": cmo_resp_ready,
            "denied": cmo_resp["denied"],
            "corrupt": cmo_resp["corrupt"],
        }
        self._add_stream(
            "cmo_resp",
            make_fire_monitor(
                clock=self.clock,
                valid=cmo_resp["valid"],
                ready=cmo_resp_ready,
                payload_fields=cmo_resp_payload,
                name="cmo_resp",
            ),
            lambda transfer: self._cmo_resps.append(dict(transfer.value)),
        )

    def _add_stream(
        self,
        name: str,
        monitor: SamplingMonitor[Any],
        handler: Callable[[Any], None],
    ) -> None:
        self._monitors.append(monitor)
        self._streams.append(_MonitorStream(self, name, monitor, handler))

    # ------------------------------------------------------------------
    # Monitor handlers (single consumer path: check + sample).
    # ------------------------------------------------------------------
    def _on_acquire(self, channel: int, transfer: Any) -> None:
        snapshot = dict(transfer.value)
        event = self.checker.record_acquire(
            channel, snapshot, tick=int(transfer.event.tick)
        )
        self._acquires_by_channel[channel].append(event)
        self._sample_acquire_coverage(event)

    def _on_grant(self, channel: int, transfer: Any) -> None:
        self.checker.record_grant(
            channel, dict(transfer.value), tick=int(transfer.event.tick)
        )

    def _on_finish(self, channel: int, transfer: Any) -> None:
        event = self.checker.record_finish(
            channel, dict(transfer.value), tick=int(transfer.event.tick)
        )
        self._finishes.append(event)

    def _on_install(self, transfer: Any) -> None:
        event = self.checker.record_install(
            dict(transfer.value), tick=int(transfer.event.tick)
        )
        self._installs.append(event)

    def _on_refill(self, transfer: Any) -> None:
        s2_miss_id, snapshot = transfer.value
        event = self.checker.record_refill_info(
            s2_miss_id, snapshot, tick=int(transfer.event.tick)
        )
        self._refills.append(event)

    # ------------------------------------------------------------------
    # Lifecycle.
    # ------------------------------------------------------------------
    async def __aenter__(self) -> "MissQueueEnv":
        if self._started:
            raise EnvLifecycleError("MissQueueEnv cannot be entered twice")
        self._execution = Execution(
            self.backend,
            drivers=self._drivers,
            monitors=self._monitors,
        )
        await self._execution.__aenter__()
        self._started = True
        try:
            for stream in self._streams:
                stream.start(self._execution)
            await self._initialize_inputs()
        except BaseException:
            await self.aclose()
            raise
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> bool:
        await self.aclose(exc_type=exc_type, exc=exc, tb=tb)
        return False

    async def aclose(
        self,
        *,
        exc_type: Any = None,
        exc: Any = None,
        tb: Any = None,
    ) -> None:
        if not self._started:
            return
        self._started = False
        cleanup_errors: list[BaseException] = []
        for stream in reversed(self._streams):
            try:
                await stream.stop()
            except BaseException as error:
                cleanup_errors.append(error)
        primary = exc if exc_type is not None else self._async_error
        if exc_type is None and primary is None and not self._finished:
            pending = self.checker.pending_obligations()
            if pending:
                details = "; ".join(
                    f"{kind}: {', '.join(items)}" for kind, items in pending.items()
                )
                primary = CheckerError(f"unsettled checker obligations at teardown: {details}")
        try:
            if self._execution is not None:
                await self._execution.__aexit__(exc_type, exc, tb)
        except BaseException as error:
            if primary is None:
                primary = error
            else:
                cleanup_errors.append(error)
        finally:
            try:
                self.backend.close()
            finally:
                self._execution = None
        if exc_type is None and primary is not None:
            raise primary
        if exc_type is None and cleanup_errors:
            raise cleanup_errors[0]

    async def _initialize_inputs(self) -> None:
        """Drive every non-clock input to neutral idle values at falling stable."""
        await ensure_falling(self.clock, self.backend)
        for name in self.bundles.input_bundles:
            if name == "control":
                continue
            spec = self.bundles.spec(name)
            values = {field.name: 0 for field in spec.fields}
            await drive_level(self.clock, self.backend, self.bundles[name], values)

    def _record_async_failure(self, error: BaseException) -> None:
        if self._async_error is None:
            self._async_error = error

    def _raise_if_failed(self) -> None:
        if self._async_error is not None:
            raise self._async_error

    async def _let_consumers_run(self, turns: int = 3) -> None:
        for _ in range(turns):
            await asyncio.sleep(0)

    # ------------------------------------------------------------------
    # Reset / cycle stepping.
    # ------------------------------------------------------------------
    async def reset(self, *, hold_cycles: int = 4, release_cycles: int = 2) -> None:
        self._raise_if_failed()
        pending = self.checker.pending_obligations()
        if pending:
            raise EnvLifecycleError(
                f"cannot reset with unsettled obligations: {pending}"
            )
        if hold_cycles <= 0 or release_cycles < 0:
            raise ValueError("hold_cycles must be positive and release_cycles non-negative")
        await write_pin_level(self.clock, self.backend, self.dut.reset, 1, "reset")
        await ClockCycles(self.clock, hold_cycles)
        await write_pin_level(self.clock, self.backend, self.dut.reset, 0, "reset")
        if release_cycles:
            await ClockCycles(self.clock, release_cycles)
        self.sample_reset_cancel(case=None, state="observed_open")

    async def step(self, cycles: int = 1) -> None:
        if not isinstance(cycles, int) or cycles <= 0:
            raise ValueError("cycles must be a positive integer")
        self._raise_if_failed()
        await ClockCycles(self.clock, cycles)
        await self._let_consumers_run()

    # ------------------------------------------------------------------
    # Query port transactions.
    # ------------------------------------------------------------------
    async def offer(
        self,
        request: QueryRequest,
        *,
        timeout_cycles: int | None = None,
        require_accept: bool = True,
    ) -> QueryAccept | None:
        """Emit one query request and return its acceptance event.

        Driving req_valid is only request emission; the returned QueryAccept is
        created solely from the req_valid && ready rising-edge fire and its
        same-cycle monitor snapshot.  With require_accept=False a bounded
        rejection is recorded and None is returned; it never fabricates an
        acceptance.  Port 0 has no exported io_resp_0, so its resp_id/handled
        remain None rather than being guessed.
        """
        self._raise_if_failed()
        if not isinstance(request, QueryRequest):
            raise TypeError(f"offer expects QueryRequest, got {type(request).__name__}")
        timeout = self.default_timeout_cycles if timeout_cycles is None else int(timeout_cycles)
        uid = self.checker.new_offer(request)
        driver = self._query_drivers[request.port]
        async with self._port_locks[request.port]:
            try:
                rising = await driver.send(request, timeout_cycles=timeout)
            except EnvTimeoutError as error:
                self.checker.record_reject(uid, f"no acceptance within {timeout} cycles: {error}")
                self._sample_reject_coverage(request.port)
                if require_accept:
                    raise
                return None
            self.checker.note_driver_accept(uid)
            monitor = self._query_monitors[request.port]
            try:
                transfer = await asyncio.wait_for(monitor.recv(), timeout=2.0)
            except asyncio.TimeoutError as error:
                raise EnvTimeoutError(
                    f"query port {request.port} uid={uid}: driver observed acceptance "
                    "but monitor delivered no same-cycle response snapshot"
                ) from error
        snapshot = dict(transfer.value)
        accept = self.checker.record_accept(
            uid, snapshot, tick=int(getattr(transfer.event, "tick", getattr(rising, "tick", -1)))
        )
        self._sample_accept_coverage(accept)
        return accept

    async def offer_many(
        self,
        requests: list[QueryRequest],
        *,
        timeout_cycles: int | None = None,
    ) -> list[QueryAccept]:
        results = await asyncio.gather(
            *(self.offer(request, timeout_cycles=timeout_cycles) for request in requests)
        )
        # require_accept is True by default; any None would have raised first.
        return [result for result in results if result is not None]

    async def emit(
        self,
        request: QueryRequest,
        *,
        timeout_cycles: int | None = None,
        require_accept: bool = True,
    ) -> QueryAccept | None:
        """Explicit request-emission entry point (same contract as offer)."""
        return await self.offer(
            request,
            timeout_cycles=timeout_cycles,
            require_accept=require_accept,
        )

    async def accept(
        self,
        request: QueryRequest,
        *,
        timeout_cycles: int | None = None,
    ) -> QueryAccept:
        """Emit a request and require its real acceptance event."""
        accept = await self.offer(
            request,
            timeout_cycles=timeout_cycles,
            require_accept=True,
        )
        if accept is None:
            raise EnvLifecycleError("accept returned no acceptance event")
        return accept

    # ------------------------------------------------------------------
    # L2 D-channel / finish / MainPipe responder inputs.
    # ------------------------------------------------------------------
    async def set_acquire_ready(self, channel: int, ready: int) -> None:
        self._check_channel(channel)
        value = self._bit("ready", ready)
        await self._input_drivers[f"acquire_ready_in_{channel}"].drive({"ready": value})

    async def set_finish_ready(self, channel: int, ready: int) -> None:
        self._check_channel(channel)
        value = self._bit("ready", ready)
        await self._input_drivers[f"finish_ready_in_{channel}"].drive({"ready": value})

    async def set_main_pipe_ready(self, ready: int) -> None:
        value = self._bit("ready", ready)
        await self._input_drivers["main_pipe_req_ready_in"].drive({"ready": value})

    async def send_grant(
        self,
        channel: int,
        beat: GrantBeat,
        *,
        timeout_cycles: int | None = None,
        require_accept: bool = True,
    ) -> Any:
        self._raise_if_failed()
        self._check_channel(channel)
        if not isinstance(beat, GrantBeat):
            raise TypeError(f"send_grant expects GrantBeat, got {type(beat).__name__}")
        if beat.channel != channel:
            raise TransactionValidationError(
                f"GrantBeat channel {beat.channel} does not match send_grant channel {channel}"
            )
        timeout = self.default_timeout_cycles if timeout_cycles is None else int(timeout_cycles)
        async with self._grant_locks[channel]:
            self.checker.note_grant_sent(channel, beat)
            driver = self._input_drivers[f"grant_in_{channel}"]
            ready_signal = self.bundles[f"grant_ready_out_{channel}"]["ready"]
            try:
                return await driver.send_handshake(
                    beat.bundle_values(),
                    ready_signal=ready_signal,
                    timeout_cycles=timeout,
                    what=f"grant channel {channel} source={beat.source} sink={beat.sink}",
                )
            except EnvTimeoutError:
                self.checker.cancel_last_grant(channel)
                if require_accept:
                    raise
                return None

    async def send_main_pipe_resp(
        self,
        miss_id: int,
        *,
        ack_miss_queue: int = 1,
    ) -> Any:
        self._raise_if_failed()
        response = MainPipeResponse(
            miss_id=miss_id, ack_miss_queue=ack_miss_queue, valid=1
        )
        driver = self._input_drivers["main_pipe_resp_in"]
        return await driver.pulse(
            response.bundle_values(), what=f"main_pipe_resp miss_id={miss_id}"
        )

    async def send_s2_info(
        self,
        info: S2Info | None = None,
        *,
        miss_id: int | None = None,
        replay_to_mq: int = 0,
        evict_btot_way: int = 0,
        next_evict_way: int = 0,
    ) -> Any:
        self._raise_if_failed()
        if info is None:
            if miss_id is None:
                raise ValueError("send_s2_info requires S2Info or miss_id")
            info = S2Info(
                miss_id=miss_id,
                replay_to_mq=replay_to_mq,
                evict_btot_way=evict_btot_way,
                next_evict_way=next_evict_way,
            )
        driver = self._input_drivers["mainpipe_info_s2_in"]
        self.checker.note_s2_probe(info)
        self._active_s2_miss_id = info.miss_id
        try:
            return await driver.pulse(
                info.bundle_values(), what=f"mainpipe_info_s2 miss_id={info.miss_id}"
            )
        finally:
            self._active_s2_miss_id = None

    async def send_s3_info(
        self,
        info: S3Info | None = None,
        *,
        miss_id: int | None = None,
        refill_resp: int = 1,
        replay_to_mq: int = 0,
    ) -> Any:
        self._raise_if_failed()
        if info is None:
            if miss_id is None:
                raise ValueError("send_s3_info requires S3Info or miss_id")
            info = S3Info(
                miss_id=miss_id,
                refill_resp=refill_resp,
                replay_to_mq=replay_to_mq,
            )
        driver = self._input_drivers["mainpipe_info_s3_in"]
        self.checker.note_s3_probe(info)
        return await driver.pulse(
            info.bundle_values(), what=f"mainpipe_info_s3 miss_id={info.miss_id}"
        )

    # ------------------------------------------------------------------
    # CMO and auxiliary inputs.
    # ------------------------------------------------------------------
    async def send_cmo_request(
        self,
        request: CmoRequest,
        *,
        timeout_cycles: int | None = None,
        require_accept: bool = True,
    ) -> Any:
        self._raise_if_failed()
        if not isinstance(request, CmoRequest):
            raise TypeError("send_cmo_request expects CmoRequest")
        timeout = self.default_timeout_cycles if timeout_cycles is None else int(timeout_cycles)
        driver = self._input_drivers["cmo_req_in"]
        ready_signal = self.bundles["cmo_req_out"]["ready"]
        try:
            return await driver.send_handshake(
                request.bundle_values(),
                ready_signal=ready_signal,
                timeout_cycles=timeout,
                what=f"cmo request opcode={request.opcode}",
            )
        except EnvTimeoutError:
            if require_accept:
                raise
            return None

    async def set_cmo_resp_ready(self, ready: int) -> None:
        value = self._bit("ready", ready)
        await self._input_drivers["cmo_resp_in"].drive({"ready": value})

    async def set_probe(self, addr: int, vaddr: int = 0) -> None:
        request = ProbeRequest(kind="probe", addr=addr, vaddr=vaddr)
        await self._input_drivers["probe_in"].drive(request.bundle_values())

    async def set_replace(self, addr: int, vaddr: int = 0) -> None:
        request = ProbeRequest(kind="replace", addr=addr, vaddr=vaddr)
        await self._input_drivers["replace_in"].drive(request.bundle_values())

    async def set_store_block(self, valid: int, addr: int) -> None:
        request = StoreBlockRequest(valid=valid, addr=addr)
        await self._input_drivers["store_block_in"].drive(request.bundle_values())

    async def set_wbq_block(self, port: int, blocked: int) -> None:
        if port not in (0, 1, 2, 3):
            raise ValueError(f"port must be 0..3, got {port}")
        value = self._bit("blocked", blocked)
        self._wbq_blocked[port] = value
        values = {
            f"wbq_block_miss_req_{index}": self._wbq_blocked[index]
            for index in range(4)
        }
        await self._input_drivers["wbq_block_in"].drive(values)

    async def set_capacity(
        self,
        *,
        evict_set: int = 0,
        occupy_sets: tuple[int, int, int] = (0, 0, 0),
    ) -> None:
        if len(occupy_sets) != 3:
            raise ValueError("occupy_sets must contain 3 set values")
        values = {
            "evict_set": int(evict_set),
            "occupy_set_0": int(occupy_sets[0]),
            "occupy_set_1": int(occupy_sets[1]),
            "occupy_set_2": int(occupy_sets[2]),
        }
        await self._input_drivers["capacity_in"].drive(values)

    # ------------------------------------------------------------------
    # Observation / waiting APIs.
    # ------------------------------------------------------------------
    def observe(self, bundle_name: str) -> dict[str, int]:
        """Return an immutable snapshot of one validated bundle (env API)."""
        self._raise_if_failed()
        return bundle_snapshot(self.bundles[bundle_name])

    async def wait_until(
        self,
        predicate: Callable[[], bool],
        *,
        timeout_cycles: int | None = None,
        what: str = "condition",
    ) -> None:
        timeout = self.default_timeout_cycles if timeout_cycles is None else int(timeout_cycles)
        if timeout <= 0:
            raise ValueError("timeout_cycles must be positive")
        for _ in range(timeout):
            self._raise_if_failed()
            await self._let_consumers_run()
            if predicate():
                return
            await RisingEdge(self.clock)
        self._raise_if_failed()
        await self._let_consumers_run()
        if predicate():
            return
        raise EnvTimeoutError(f"{what}: not satisfied within {timeout} cycles")

    async def wait_acquire(
        self,
        channel: int | None = None,
        *,
        timeout_cycles: int | None = None,
    ) -> AcquireEvent:
        self._check_channel(channel) if channel is not None else None
        if channel is None:
            # Earliest unseen across both channels.
            pending_channels = [
                ch
                for ch in (0, 1)
                if self._acquire_cursor[ch] < len(self._acquires_by_channel[ch])
            ]
            if pending_channels:
                event = min(
                    (self._acquires_by_channel[ch][self._acquire_cursor[ch]] for ch in pending_channels),
                    key=lambda item: (item.tick, item.channel),
                )
                self._acquire_cursor[event.channel] += 1
                return event
            await self.wait_until(
                lambda: any(
                    self._acquire_cursor[ch] < len(self._acquires_by_channel[ch])
                    for ch in (0, 1)
                ),
                timeout_cycles=timeout_cycles,
                what="Acquire handshake",
            )
            return await self.wait_acquire(None, timeout_cycles=timeout_cycles)
        cursor = self._acquire_cursor[channel]
        await self.wait_until(
            lambda: self._acquire_cursor[channel] < len(self._acquires_by_channel[channel]),
            timeout_cycles=timeout_cycles,
            what=f"Acquire channel {channel}",
        )
        event = self._acquires_by_channel[channel][self._acquire_cursor[channel]]
        self._acquire_cursor[channel] += 1
        return event

    async def wait_response(
        self,
        channel: int | None = None,
        *,
        timeout_cycles: int | None = None,
    ) -> AcquireEvent:
        """Wait for the next contractual L2 Acquire response handshake.

        Acceptance and response completion are distinct: the QueryAccept
        snapshot is captured at request fire, while this waits for the later
        io_mem_acquire valid&&ready fire.  Later completion events use
        wait_install/wait_finish/wait_refill_info.
        """
        return await self.wait_acquire(channel, timeout_cycles=timeout_cycles)

    async def response(
        self,
        channel: int | None = None,
        *,
        timeout_cycles: int | None = None,
    ) -> AcquireEvent:
        """Alias of wait_response for explicit request/response lifecycle naming."""
        return await self.wait_acquire(channel, timeout_cycles=timeout_cycles)

    async def wait_install(
        self, *, timeout_cycles: int | None = None
    ) -> InstallEvent:
        await self.wait_until(
            lambda: self._install_cursor < len(self._installs),
            timeout_cycles=timeout_cycles,
            what="main_pipe_req install handshake",
        )
        event = self._installs[self._install_cursor]
        self._install_cursor += 1
        return event

    async def wait_finish(
        self, *, timeout_cycles: int | None = None
    ) -> FinishEvent:
        await self.wait_until(
            lambda: self._finish_cursor < len(self._finishes),
            timeout_cycles=timeout_cycles,
            what="Finish handshake",
        )
        event = self._finishes[self._finish_cursor]
        self._finish_cursor += 1
        return event

    async def wait_refill_info(
        self, *, timeout_cycles: int | None = None
    ) -> RefillEvent:
        await self.wait_until(
            lambda: self._refill_cursor < len(self._refills),
            timeout_cycles=timeout_cycles,
            what="refill_info valid pulse",
        )
        event = self._refills[self._refill_cursor]
        self._refill_cursor += 1
        return event

    async def wait_cmo_resp(
        self, *, timeout_cycles: int | None = None
    ) -> dict[str, int]:
        """Return the next CMO response valid&&ready fire snapshot."""
        await self.wait_until(
            lambda: self._cmo_resp_cursor < len(self._cmo_resps),
            timeout_cycles=timeout_cycles,
            what="CMO response handshake",
        )
        event = dict(self._cmo_resps[self._cmo_resp_cursor])
        self._cmo_resp_cursor += 1
        return event

    # ------------------------------------------------------------------
    # Coverage sampling entry points.
    # ------------------------------------------------------------------
    def coverage_group(self, group_key: str) -> Any:
        if group_key not in self._coverage_groups:
            raise KeyError(f"unknown coverage group {group_key!r}")
        return self._coverage_groups[group_key]

    def sample_coverage(
        self,
        group_key: str,
        values: Mapping[str, Any],
        *,
        metadata: Mapping[str, Any] | None = None,
    ) -> Any:
        group = self.coverage_group(group_key)
        return manual_sample(group, dict(values), metadata=metadata)

    # ------------------------------------------------------------------
    # Named functional-coverage sampling helpers (single compare-and-sample
    # path).  Tests call these only after observing/comparing the real DUT
    # snapshot; named values map onto the exact coverage.py bins and the
    # "not_applicable" sentinel is an ignored bin used when a cover point does
    # not apply to that event.
    # ------------------------------------------------------------------
    @staticmethod
    def _cov_code(point: str, value: Any) -> int:
        mapping = _COV_BIN_CODES[point]
        if value is None:
            if "not_applicable" not in mapping:
                raise EnvLifecycleError(
                    f"coverage point {point!r} requires an explicit value"
                )
            value = "not_applicable"
        if isinstance(value, str):
            if value not in mapping:
                raise EnvLifecycleError(
                    f"coverage point {point!r} has no bin {value!r}"
                )
            return mapping[value]
        if isinstance(value, bool) or not isinstance(value, int):
            raise EnvLifecycleError(
                f"coverage point {point!r} requires bin name or int, got {value!r}"
            )
        if value not in mapping.values():
            raise EnvLifecycleError(
                f"coverage point {point!r} value {value} is not a declared bin code"
            )
        return value

    def sample_idle_handshake_controls(self, ports: tuple[int, ...] = (0, 1, 2, 3)) -> None:
        """Sample same-cycle ready with req_valid=0 on idle control ports."""
        for port in ports:
            request = self.observe(f"query_req_{port}")
            output = self.observe(f"query_out_{port}")
            if int(request["valid"]) != 0:
                raise EnvLifecycleError(
                    f"idle handshake control requires req_valid=0 on port {port}"
                )
            resp_handled = int(output.get("resp_handled", 0))
            self.sample_coverage(
                "miss_queue.req_handshake",
                {
                    "req_ready_outcome": int(output["ready"]),
                    "req_port": port,
                    "resp_handled": resp_handled,
                    "wbq_block_boundary": 1 if self._wbq_blocked.get(port, 0) else 0,
                },
                metadata={"idle_control": True, "port": port},
            )

    def sample_alloc(self, *, mode: Any = None, slot: Any = None, accept: str) -> None:
        self.sample_coverage(
            "miss_queue.alloc",
            {
                "alloc_mode": self._cov_code("alloc_mode", mode),
                "alloc_slot": self._cov_code("alloc_slot", slot),
                "alloc_accept": self._cov_code("alloc_accept", accept),
            },
        )

    def sample_acquire_backpressure_hold(self, *, channel: int, kind: str) -> None:
        self.sample_coverage(
            "miss_queue.acquire",
            {
                "acquire_req_kind": self._cov_code("acquire_req_kind", kind),
                "acquire_handshake": 0,
                "acquire_dup_window": 0,
                "acquire_channel": self._cov_code("acquire_channel", f"channel{channel}"),
            },
            metadata={"held_while_ready_low": True},
        )

    def sample_acquire_post_hold(self, *, channel: int, kind: str) -> None:
        self.sample_coverage(
            "miss_queue.acquire",
            {
                "acquire_req_kind": self._cov_code("acquire_req_kind", kind),
                "acquire_handshake": 1,
                "acquire_dup_window": 1,
                "acquire_channel": self._cov_code("acquire_channel", f"channel{channel}"),
            },
            metadata={"post_acquire_quiet_window": True},
        )

    def sample_merge(self, *, hit: Any = None, miss: Any = None, multi: Any = None) -> None:
        self.sample_coverage(
            "miss_queue.merge",
            {
                "merge_hit_kind": self._cov_code("merge_hit_kind", hit),
                "merge_miss_kind": self._cov_code("merge_miss_kind", miss),
                "merge_multi_kind": self._cov_code("merge_multi_kind", multi),
            },
        )

    def sample_store_amo(self, *, perm: Any = None, data: Any = None, amo_btot: Any = None) -> None:
        self.sample_coverage(
            "miss_queue.store_amo",
            {
                "store_perm_kind": self._cov_code("store_perm_kind", perm),
                "store_data_kind": self._cov_code("store_data_kind", data),
                "amo_btot_kind": self._cov_code("amo_btot_kind", amo_btot),
            },
        )

    def sample_refill_install(self, *, behaviour: Any = None, outcome: Any = None, field: Any = None) -> None:
        self.sample_coverage(
            "miss_queue.refill_install",
            {
                "refill_behaviour": self._cov_code("refill_behaviour", behaviour),
                "refill_info_outcome": self._cov_code("refill_info_outcome", outcome),
                "refill_info_field": self._cov_code("refill_info_field", field),
            },
        )

    def sample_refill_error_finish(self, *, error: Any = None, finish_outcome: Any = None, finish_channel: Any = None) -> None:
        self.sample_coverage(
            "miss_queue.refill_error_finish",
            {
                "refill_error_kind": self._cov_code("refill_error_kind", error),
                "finish_outcome": self._cov_code("finish_outcome", finish_outcome),
                "finish_channel": self._cov_code("finish_channel", finish_channel),
            },
        )

    def sample_release_reuse(self, *, control: Any = None, reuse: Any = None, state: Any = None) -> None:
        self.sample_coverage(
            "miss_queue.release_reuse",
            {
                "release_control": self._cov_code("release_control", control),
                "reuse_outcome": self._cov_code("reuse_outcome", reuse),
                "release_state": self._cov_code("release_state", state),
            },
        )

    def sample_cmo(self, *, opcode: Any = None, channel: Any = None, ack: Any = None, backpressure: Any = None) -> None:
        if channel is not None and isinstance(channel, int):
            channel = f"channel{channel}"
        self.sample_coverage(
            "miss_queue.cmo",
            {
                "cmo_opcode": self._cov_code("cmo_opcode", opcode),
                "cmo_channel": self._cov_code("cmo_channel", channel),
                "cmo_ack_error": self._cov_code("cmo_ack_error", ack),
                "cmo_backpressure_kind": self._cov_code("cmo_backpressure_kind", backpressure),
            },
        )

    def sample_store_flag(self, *, value: Any = None, transition: Any = None, edge: Any = None) -> None:
        self.sample_coverage(
            "miss_queue.store_flag",
            {
                "store_flag_value": self._cov_code("store_flag_value", value),
                "store_flag_transition": self._cov_code("store_flag_transition", transition),
                "store_flag_edge": self._cov_code("store_flag_edge", edge),
            },
        )

    def sample_reset_cancel(self, *, case: Any = None, state: Any = "observed_open") -> None:
        self.sample_coverage(
            "miss_queue.reset_cancel",
            {
                "reset_cancel_case": self._cov_code("reset_cancel_case", case),
                "reset_contract_state": self._cov_code("reset_contract_state", state),
            },
        )

    def sample_probe_replace(self, *, case: str, probe_block: int, replace_block: int) -> None:
        self.sample_coverage(
            "miss_queue.probe_replace",
            {
                "probe_replace_case": self._cov_code("probe_replace_case", case),
                "probe_block_out": self._cov_code(
                    "probe_block_out", "asserted" if int(probe_block) else "deasserted"
                ),
                "replace_block_out": self._cov_code(
                    "replace_block_out", "asserted" if int(replace_block) else "deasserted"
                ),
            },
            metadata={"probe_block": int(probe_block), "replace_block": int(replace_block)},
        )

    def sample_store_block(self, *, case: str, block_out: int) -> None:
        self.sample_coverage(
            "miss_queue.store_block",
            {
                "store_block_case": self._cov_code("store_block_case", case),
                "store_block_out": self._cov_code(
                    "store_block_out", "asserted" if int(block_out) else "deasserted"
                ),
            },
            metadata={"store_block_block": int(block_out)},
        )

    def sample_capacity(self, *, full: Any = None, occupy: Any = None, occupy_fail: Any = None) -> None:
        self.sample_coverage(
            "miss_queue.capacity_occupy",
            {
                "full_boundary": self._cov_code("full_boundary", full),
                "occupy_case": self._cov_code("occupy_case", occupy),
                "occupy_fail_out": self._cov_code("occupy_fail_out", occupy_fail),
            },
        )

    def sample_bypass(self, *, group: str, scope: str) -> None:
        self.sample_coverage(
            "miss_queue.oos_bypass",
            {
                "oos_bypass_group": self._cov_code("oos_bypass_group", group),
                "oos_monitor_scope": self._cov_code("oos_monitor_scope", scope),
            },
        )

    def _sample_bypass_observation(self) -> None:
        """Sample neutral bypass inputs/outputs monitored during a real build."""
        input_bundles = {
            "spec_query": [f"spec_query_req_in_{i}" for i in range(3)],
            "spec_fabric": [f"spec_fabric_candidate_ready_in_{i}" for i in range(3)],
            "forward": [f"forward_in_{i}" for i in range(3)],
            "forward_stdata": [f"forward_stdata_in_{i}" for i in range(3)],
            "l2_hint": [f"l2_hint_in_{i}" for i in (0, 1)],
            "wfi": ["wfi_wfi_req_in"],
            "l2_pf_store_only": ["l2_pf_store_only_in"],
            "prefetch_stat": ["wfi_wfi_req_in"],
            "perf": ["wfi_wfi_req_in"],
        }
        for group, bundles in input_bundles.items():
            neutral = True
            for bundle_name in bundles:
                snapshot = self.observe(bundle_name)
                if any(int(value) != 0 for value in snapshot.values()):
                    neutral = False
                    break
            if not neutral:
                continue
            for scope in ("monitored_only", "main_path_observed"):
                self.sample_bypass(group=group, scope=scope)

    def _sample_accept_coverage(self, accept: QueryAccept) -> None:
        values = {
            "req_ready_outcome": 1 if accept.ready else 0,
            "req_port": accept.port,
            "resp_handled": int(accept.resp_handled) if accept.resp_handled is not None else 0,
            "wbq_block_boundary": 1 if self._wbq_blocked.get(accept.port, 0) else 0,
        }
        self.sample_coverage(
            "miss_queue.req_handshake",
            values,
            metadata={"uid": accept.uid, "port": accept.port},
        )

    def _sample_reject_coverage(self, port: int) -> None:
        self.sample_coverage(
            "miss_queue.req_handshake",
            {
                "req_ready_outcome": 0,
                "req_port": port,
                "resp_handled": 0,
                "wbq_block_boundary": 1 if self._wbq_blocked.get(port, 0) else 0,
            },
            metadata={"rejected": True, "port": port},
        )
        self.sample_alloc(mode=None, slot=None, accept="rejected")

    def _sample_acquire_coverage(self, event: AcquireEvent) -> None:
        if event.source == 17:
            return
        values = {
            "acquire_req_kind": event.kind_code,
            "acquire_handshake": 1,
            "acquire_dup_window": 0,
            "acquire_channel": event.channel,
        }
        self.sample_coverage(
            "miss_queue.acquire",
            values,
            metadata={"source": event.source, "address": event.address},
        )

    # ------------------------------------------------------------------
    # Transaction lifecycle accessors and completion obligations.
    # ------------------------------------------------------------------
    def pending_obligations(self) -> dict[str, list[str]]:
        """Return a copy of unsettled end obligations without clearing them."""
        self._raise_if_failed()
        return {
            kind: list(items)
            for kind, items in self.checker.pending_obligations().items()
        }

    def accepted(self, uid: int) -> QueryAccept:
        """Return the recorded acceptance for one offered transaction uid."""
        self._raise_if_failed()
        if uid not in self.checker.accepted:
            raise EnvLifecycleError(f"uid={uid} has no recorded acceptance")
        return self.checker.accepted[uid]

    def rejected(self, uid: int) -> str:
        """Return the bounded rejection reason recorded for one offered uid."""
        self._raise_if_failed()
        if uid not in self.checker.rejected:
            raise EnvLifecycleError(f"uid={uid} has no recorded rejection")
        return self.checker.rejected[uid]

    async def finish(
        self,
        *,
        timeout_cycles: int = 32,
        observe_cycles: int = 0,
    ) -> dict[str, Any]:
        self._raise_if_failed()
        if timeout_cycles <= 0:
            raise ValueError("timeout_cycles must be positive")
        if observe_cycles < 0:
            raise ValueError("observe_cycles must be non-negative")
        for _ in range(timeout_cycles):
            await self._let_consumers_run()
            if not self.checker.pending_obligations():
                break
            await RisingEdge(self.clock)
        await self._let_consumers_run()
        self._raise_if_failed()
        self.checker.require_clean()
        baseline = self.checker.event_count
        if observe_cycles:
            await ClockCycles(self.clock, observe_cycles)
            await self._let_consumers_run()
            self._raise_if_failed()
            if self.checker.event_count != baseline:
                raise CheckerError(
                    f"unexpected transaction event during {observe_cycles}-cycle quiet tail: "
                    f"event_count {baseline} -> {self.checker.event_count}"
                )
            self.checker.require_clean()
        if self._coverage_capture:
            self._sample_bypass_observation()
        self._finished = True
        return self.checker.summary()

    async def end(
        self,
        *,
        timeout_cycles: int = 32,
        observe_cycles: int = 0,
    ) -> dict[str, Any]:
        """Explicit end-obligation check (same contract as finish).

        Waits only for already-existing obligations and an optional quiet
        window; it never fabricates responses, resets the DUT or clears debt.
        """
        return await self.finish(
            timeout_cycles=timeout_cycles,
            observe_cycles=observe_cycles,
        )

    def assert_clean(self) -> None:
        self._raise_if_failed()
        self.checker.require_clean()

    # ------------------------------------------------------------------
    # Small validation helpers.
    # ------------------------------------------------------------------
    @staticmethod
    def _check_channel(channel: int) -> None:
        if channel not in (0, 1) or isinstance(channel, bool):
            raise ValueError(f"channel must be 0 or 1, got {channel!r}")

    @staticmethod
    def _bit(name: str, value: int) -> int:
        if isinstance(value, bool) or value not in (0, 1):
            raise ValueError(f"{name} must be 0 or 1, got {value!r}")
        return int(value)
