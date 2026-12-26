"""DCacheWrapper transaction environment.

The environment owns the single Execution/backend pair for a native DUT,
binds every channel through the validated Toffee Bundles, creates one owner
driver per input group, monitors accepted ready/valid beats and valid-only
events, and exposes transaction methods plus a same-edge snapshot monitor.
"""

from __future__ import annotations

from typing import Any, Mapping

from toffee import (
    ClockCycles,
    Execution,
    ReadyValid,
    RisingEdge,
    Role,
    XCommClockBackend,
)

import coverage as functional_coverage
from checker import DCacheWrapperChecker
from env.api import TransactionHandle, contract_for
from env.bundle import DCacheWrapperBundles, bind_bundles
from env.driver import (
    BundleLevelDriver,
    L2ChannelPeerDriver,
    LoadRequestDriver,
    ReadyLevelDriver,
    ReadyValidProducerDriver,
    ResetDriver,
)
from env.monitor import (
    dict_decoder,
    make_ready_valid_monitor,
    make_snapshot_monitor,
    make_valid_event_monitor,
)
from transactions import (
    AtomicRequest,
    CmoRequest,
    L2BRequest,
    L2DRequest,
    LoadRequest,
    PrefetchRequest,
    StoreRequest,
)

SNAPSHOT_BUNDLE_NAMES = (
    "l2_ch0_monitor",
    "l2_ch1_monitor",
    "load_0_monitor",
    "load_1_monitor",
    "load_2_monitor",
    "store_monitor",
    "atomics_monitor",
    "cmo_req_monitor",
    "cmo_resp_monitor",
    "error_monitor",
    "spec_fabric_monitor",
    "prefetch_monitor",
    "wfi_monitor",
    "lsu_events_monitor",
)


class DCacheWrapperEnv:
    """Single-Execution environment around one native DCacheWrapper."""

    def __init__(self, dut: Any, *, coverage_enabled: bool = True) -> None:
        self.dut = dut
        self.bundles: DCacheWrapperBundles = bind_bundles(dut)
        self.clock = dut.clock
        dut.InitClock("clock")
        self.backend = XCommClockBackend(dut.GetXClock())
        self.checker = DCacheWrapperChecker()
        self.interfaces: dict[str, ReadyValid] = {}
        self.drivers: dict[str, Any] = {}
        self.monitors: dict[str, Any] = {}
        self._driver_list: list[Any] = []
        self._monitor_list: list[Any] = []
        self._coverage: list[Any] = []
        self._spec_ready_state = [0, 0, 0]
        self._handles: dict[int, TransactionHandle] = {}
        self._next_uid = 1

        self._build_interfaces()
        self._build_drivers()
        self._build_monitors()
        if coverage_enabled:
            self._build_reset_idle_coverage()

        self.execution = Execution(
            self.backend,
            drivers=self._driver_list,
            monitors=self._monitor_list,
            coverage=self._coverage,
        )

    async def __aenter__(self) -> "DCacheWrapperEnv":
        try:
            await self.execution.__aenter__()
        except BaseException:
            self.backend.close()
            raise
        return self

    async def __aexit__(self, exc_type, exc, traceback) -> None:
        try:
            await self.execution.__aexit__(exc_type, exc, traceback)
        finally:
            self.backend.close()

    # ------------------------------------------------------------------
    # construction helpers
    # ------------------------------------------------------------------
    def _rv(
        self,
        name: str,
        *,
        valid: Any,
        ready: Any,
        bits: Any,
        role: Role,
    ) -> ReadyValid:
        return ReadyValid(
            clock=self.clock,
            valid=valid,
            ready=ready,
            bits=bits,
            role=role,
            name=name,
        )

    def _build_interfaces(self) -> None:
        b = self.bundles
        for lane in range(3):
            drive = b[f"load_{lane}_drive"]
            monitor = b[f"load_{lane}_monitor"]
            self.interfaces[f"load_{lane}_req"] = self._rv(
                f"load_{lane}_req",
                valid=drive.req.valid,
                ready=monitor.req.ready,
                bits=drive.req.bits,
                role=Role.PRODUCER,
            )

        drive = b["store_drive"]
        monitor = b["store_monitor"]
        self.interfaces["store_req"] = self._rv(
            "store_req",
            valid=drive.req.valid,
            ready=monitor.req.ready,
            bits=drive.req.bits,
            role=Role.PRODUCER,
        )

        drive = b["atomics_drive"]
        monitor = b["atomics_monitor"]
        self.interfaces["atomics_req"] = self._rv(
            "atomics_req",
            valid=drive.req.valid,
            ready=monitor.req.ready,
            bits=drive.req.bits,
            role=Role.PRODUCER,
        )

        drive = b["cmo_req_drive"]
        monitor = b["cmo_req_monitor"]
        self.interfaces["cmo_req"] = self._rv(
            "cmo_req",
            valid=drive.valid,
            ready=monitor.ready,
            bits=drive.bits,
            role=Role.PRODUCER,
        )

        drive = b["cmo_resp_drive"]
        monitor = b["cmo_resp_monitor"]
        self.interfaces["cmo_resp"] = self._rv(
            "cmo_resp",
            valid=monitor.valid,
            ready=drive.ready,
            bits=monitor.bits,
            role=Role.CONSUMER,
        )

        drive = b["prefetch_drive"]
        monitor = b["prefetch_monitor"]
        self.interfaces["prefetch_req"] = self._rv(
            "prefetch_req",
            valid=drive.valid,
            ready=monitor.ready,
            bits=drive.bits,
            role=Role.PRODUCER,
        )

        for ch in (0, 1):
            drive = b[f"l2_ch{ch}_drive"]
            monitor = b[f"l2_ch{ch}_monitor"]
            for channel, role in (
                ("a", Role.CONSUMER),
                ("b", Role.PRODUCER),
                ("c", Role.CONSUMER),
                ("d", Role.PRODUCER),
                ("e", Role.CONSUMER),
            ):
                if role is Role.PRODUCER:
                    valid = getattr(drive, channel).valid
                    ready = getattr(monitor, channel).ready
                    bits = getattr(drive, channel).bits
                else:
                    valid = getattr(monitor, channel).valid
                    ready = getattr(drive, channel).ready
                    bits = getattr(monitor, channel).bits
                self.interfaces[f"l2_ch{ch}_{channel}"] = self._rv(
                    f"l2_ch{ch}_{channel}",
                    valid=valid,
                    ready=ready,
                    bits=bits,
                    role=role,
                )

        spec_drive = b["spec_fabric_drive"]
        spec_monitor = b["spec_fabric_monitor"]
        for index in range(3):
            self.interfaces[f"spec_candidate_{index}"] = self._rv(
                f"spec_candidate_{index}",
                valid=getattr(spec_monitor, f"candidate_{index}").valid,
                ready=getattr(spec_drive, f"candidate_{index}").ready,
                bits=getattr(spec_monitor, f"candidate_{index}").bits,
                role=Role.CONSUMER,
            )

    def _add_driver(self, key: str, driver: Any, group: str) -> None:
        self.drivers[key] = driver
        self._driver_list.append(driver)
        self.bundles.claim_driver(driver.name, group)

    def _build_drivers(self) -> None:
        b = self.bundles
        reset_driver = ResetDriver(self.clock, self.dut.reset, name="reset_driver")
        self._add_driver("reset", reset_driver, "clock_reset_drive")

        for lane in range(3):
            drive_bundle = b[f"load_{lane}_drive"]
            side_fields = {
                name: getattr(drive_bundle, name)
                for name in (
                    "is128Req",
                    "s1_kill",
                    "s2_kill",
                    "s1_paddr_dup_lsu",
                    "s1_paddr_dup_dcache",
                )
            }
            driver = LoadRequestDriver(
                lane,
                self.interfaces[f"load_{lane}_req"],
                side_fields,
                name=f"load_{lane}_driver",
            )
            self._add_driver(f"load_{lane}", driver, f"load_{lane}_drive")

        driver = ReadyValidProducerDriver(
            self.interfaces["store_req"], name="store_driver"
        )
        self._add_driver("store", driver, "store_drive")

        driver = ReadyValidProducerDriver(
            self.interfaces["atomics_req"], name="atomics_driver"
        )
        self._add_driver("atomics", driver, "atomics_drive")

        driver = ReadyValidProducerDriver(
            self.interfaces["cmo_req"], name="cmo_req_driver"
        )
        self._add_driver("cmo_req", driver, "cmo_req_drive")

        driver = ReadyLevelDriver(
            self.clock, b["cmo_resp_drive"].ready, name="cmo_resp_ready_driver"
        )
        self._add_driver("cmo_resp_ready", driver, "cmo_resp_drive")

        driver = ReadyValidProducerDriver(
            self.interfaces["prefetch_req"], name="prefetch_driver"
        )
        self._add_driver("prefetch", driver, "prefetch_drive")

        for ch in (0, 1):
            driver = L2ChannelPeerDriver(
                ch,
                b[f"l2_ch{ch}_drive"],
                self.interfaces[f"l2_ch{ch}_b"],
                self.interfaces[f"l2_ch{ch}_d"],
                name=f"l2_ch{ch}_driver",
            )
            self._add_driver(f"l2_ch{ch}", driver, f"l2_ch{ch}_drive")

        driver = BundleLevelDriver(
            b["spec_fabric_drive"], name="spec_fabric_ready_driver"
        )
        self._add_driver("spec_fabric_ready", driver, "spec_fabric_drive")

        for group in (
            "l2_hint_0_drive",
            "l2_hint_1_drive",
            "pf_store_only_drive",
            "wfi_drive",
            "forward_d_drive",
            "forward_mshr_drive",
            "forward_mshr_stdata_drive",
            "bore_drive",
            "sram_drive",
        ):
            driver = BundleLevelDriver(b[group], name=f"{group}_driver")
            self._add_driver(group, driver, group)

    def _add_monitor(self, key: str, monitor: Any) -> None:
        self.monitors[key] = monitor
        self._monitor_list.append(monitor)

    def _build_monitors(self) -> None:
        b = self.bundles
        for key, interface in self.interfaces.items():
            self._add_monitor(
                f"{key}_monitor",
                make_ready_valid_monitor(
                    interface,
                    name=f"{key}_monitor",
                    decoder=dict_decoder,
                ),
            )

        store_monitor = b["store_monitor"]
        self._add_monitor(
            "store_hit_resp_monitor",
            make_valid_event_monitor(
                self.clock,
                store_monitor.main_pipe_hit_resp.valid,
                lambda: store_monitor.main_pipe_hit_resp.sample().as_dict(),
                name="store_hit_resp_monitor",
            ),
        )
        self._add_monitor(
            "store_replay_resp_monitor",
            make_valid_event_monitor(
                self.clock,
                store_monitor.replay_resp.valid,
                lambda: store_monitor.replay_resp.sample().as_dict(),
                name="store_replay_resp_monitor",
            ),
        )

        atomics_monitor = b["atomics_monitor"]
        self._add_monitor(
            "atomics_resp_monitor",
            make_valid_event_monitor(
                self.clock,
                atomics_monitor.resp.valid,
                lambda: atomics_monitor.sample().as_dict(),
                name="atomics_resp_monitor",
            ),
        )

        spec_monitor = b["spec_fabric_monitor"]
        for index in range(3):
            resolve = getattr(spec_monitor, f"resolve_{index}")
            self._add_monitor(
                f"spec_resolve_{index}_monitor",
                make_valid_event_monitor(
                    self.clock,
                    resolve.valid,
                    capture=lambda resolve=resolve: resolve.sample().as_dict(),
                    name=f"spec_resolve_{index}_monitor",
                ),
            )

        error_monitor = b["error_monitor"]
        self._add_monitor(
            "error_monitor",
            make_valid_event_monitor(
                self.clock,
                error_monitor.valid,
                lambda: error_monitor.sample().as_dict(),
                name="error_monitor",
            ),
        )

        for index in (0, 1):
            wakeup = b[f"wakeup_{index}_monitor"]
            self._add_monitor(
                f"wakeup_{index}_monitor",
                make_valid_event_monitor(
                    self.clock,
                    wakeup.valid,
                    capture=lambda wakeup=wakeup: wakeup.sample().as_dict(),
                    name=f"wakeup_{index}_monitor",
                ),
            )

        release = b["release_monitor"]
        self._add_monitor(
            "release_monitor",
            make_valid_event_monitor(
                self.clock,
                release.valid,
                lambda: release.sample().as_dict(),
                name="release_monitor",
            ),
        )

        snapshot_bundles = {name: b[name] for name in SNAPSHOT_BUNDLE_NAMES}
        self._add_monitor(
            "same_edge_snapshot",
            make_snapshot_monitor(
                self.clock,
                snapshot_bundles,
                name="same_edge_snapshot",
                delivery="latest",
                capacity=8,
            ),
        )

    def _build_reset_idle_coverage(self) -> None:
        pins = {}
        for port_name in functional_coverage.RESET_IDLE_PIN_FIELDS.values():
            if port_name not in self.bundles.actual_ports:
                raise KeyError(
                    f"RESET_IDLE pin {port_name!r} is not an exported DUT port"
                )
            pins[port_name] = getattr(self.dut, port_name)
        fields = {
            field_name: pins[port_name]
            for field_name, port_name in functional_coverage.RESET_IDLE_PIN_FIELDS.items()
        }
        group = functional_coverage.RESET_IDLE.instantiate(
            "dcachewrapper.reset_idle"
        )
        group.bind(
            trigger=RisingEdge(self.backend.clock),
            fields=fields,
            strategy="auto",
            contract="C-RESET-SCRUB-IDLE",
        )
        self._coverage.append(group)

    # ------------------------------------------------------------------
    # transaction API and observation helpers
    # ------------------------------------------------------------------
    def _discard_monitor_events(self) -> None:
        """Discard queued events captured before/during a reset.

        Several DCache output valid registers are reset asynchronously on a
        later edge than the initial sample; events queued before reset release
        cannot belong to post-reset transactions.
        """
        for monitor in self._monitor_list:
            queue = getattr(monitor, "_queue", None)
            if queue is None:
                continue
            while not queue.empty():
                queue.get_nowait()

    async def reset(self, assert_cycles: int = 2, release_cycles: int = 1) -> None:
        await self.drivers["reset"].pulse(assert_cycles, release_cycles)
        self._discard_monitor_events()

    async def wait_cycles(self, cycles: int) -> None:
        await ClockCycles(self.clock, cycles)

    def _register_offer(self, channel: str, request: Any) -> TransactionHandle:
        uid = self._next_uid
        self._next_uid += 1
        handle = TransactionHandle(uid=uid, channel=channel, request=request)
        self._handles[uid] = handle
        self.checker.ledger(channel).offer(uid)
        return handle

    async def _submit(self, channel: str, request: Any, send_factory):
        handle = self._register_offer(channel, request)
        try:
            event = await send_factory()
        except BaseException as exc:
            if handle.outstanding and not handle.accepted:
                self.cancel(
                    handle, reason=f"driver failed before acceptance: {exc!r}"
                )
            raise
        handle.mark_accepted(event)
        self.checker.ledger(channel).accept(handle.uid)
        return handle

    async def send_load(self, lane: int, request: LoadRequest):
        if lane not in (0, 1, 2):
            raise ValueError(f"load lane must be 0, 1 or 2, got {lane}")
        if not isinstance(request, LoadRequest):
            raise TypeError(
                f"send_load requires LoadRequest, got {type(request).__name__}"
            )
        if request.lane != lane:
            raise ValueError(
                f"request lane {request.lane} does not match send_load lane {lane}"
            )
        return await self._submit(
            f"load_{lane}",
            request,
            lambda: self.drivers[f"load_{lane}"].send(request),
        )

    async def send_store(self, request: StoreRequest):
        if not isinstance(request, StoreRequest):
            raise TypeError(
                f"send_store requires StoreRequest, got {type(request).__name__}"
            )
        return await self._submit(
            "store", request, lambda: self.drivers["store"].send(request)
        )

    async def send_atomic(self, request: AtomicRequest):
        if not isinstance(request, AtomicRequest):
            raise TypeError(
                f"send_atomic requires AtomicRequest, got {type(request).__name__}"
            )
        return await self._submit(
            "atomics", request, lambda: self.drivers["atomics"].send(request)
        )

    async def send_cmo_request(self, request: CmoRequest):
        if not isinstance(request, CmoRequest):
            raise TypeError(
                f"send_cmo_request requires CmoRequest, got {type(request).__name__}"
            )
        return await self._submit(
            "cmo_req", request, lambda: self.drivers["cmo_req"].send(request)
        )

    async def send_prefetch(self, request: PrefetchRequest):
        if not isinstance(request, PrefetchRequest):
            raise TypeError(
                f"send_prefetch requires PrefetchRequest, got {type(request).__name__}"
            )
        return await self._submit(
            "prefetch", request, lambda: self.drivers["prefetch"].send(request)
        )

    async def send_l2_b(self, channel: int, request: L2BRequest):
        if channel not in (0, 1):
            raise ValueError(f"L2 channel must be 0 or 1, got {channel}")
        if not isinstance(request, L2BRequest):
            raise TypeError(
                f"send_l2_b requires L2BRequest, got {type(request).__name__}"
            )
        return await self._submit(
            f"l2_ch{channel}_b",
            request,
            lambda: self.drivers[f"l2_ch{channel}"].send_b(request),
        )

    async def send_l2_d(self, channel: int, request: L2DRequest):
        if channel not in (0, 1):
            raise ValueError(f"L2 channel must be 0 or 1, got {channel}")
        if not isinstance(request, L2DRequest):
            raise TypeError(
                f"send_l2_d requires L2DRequest, got {type(request).__name__}"
            )
        return await self._submit(
            f"l2_ch{channel}_d",
            request,
            lambda: self.drivers[f"l2_ch{channel}"].send_d(request),
        )

    def set_l2_ready(self, channel: int, side: str, level: int) -> None:
        if channel not in (0, 1):
            raise ValueError(f"L2 channel must be 0 or 1, got {channel}")
        self.drivers[f"l2_ch{channel}"].set_ready(side, level)

    async def set_cmo_resp_ready(self, level: int) -> None:
        await self.drivers["cmo_resp_ready"].send(level)

    async def set_spec_ready(self, index: int, level: int) -> None:
        if index not in (0, 1, 2):
            raise ValueError(f"spec candidate index must be 0, 1 or 2, got {index}")
        if level not in (0, 1):
            raise ValueError(f"ready level must be 0 or 1, got {level}")
        self._spec_ready_state[index] = level
        await self.drivers["spec_fabric_ready"].send(
            {
                f"candidate_{i}": {"ready": self._spec_ready_state[i]}
                for i in range(3)
            }
        )

    async def recv(self, monitor_name: str):
        return await self.monitors[monitor_name].recv()

    async def snapshot(self):
        return await self.monitors["same_edge_snapshot"].recv()

    async def receive_response(
        self, handle: TransactionHandle, monitor_name: str | None = None
    ):
        if not isinstance(handle, TransactionHandle):
            raise TypeError(
                f"receive_response requires TransactionHandle, got {type(handle).__name__}"
            )
        contract = contract_for(handle.channel)
        monitor = monitor_name or contract.response_monitor
        if monitor is None:
            raise ValueError(
                f"{handle.channel}: no default response monitor; "
                "specify monitor_name explicitly"
            )
        if not handle.accepted:
            raise AssertionError(
                f"{handle.channel} uid={handle.uid}: response requested before acceptance"
            )
        event = await self.monitors[monitor].recv()
        handle.mark_responded(event, monitor)
        return event

    def record_response(
        self, handle: TransactionHandle, event: Any, *, monitor_name: str | None = None
    ):
        if not isinstance(handle, TransactionHandle):
            raise TypeError(
                f"record_response requires TransactionHandle, got {type(handle).__name__}"
            )
        handle.mark_responded(event, monitor_name)
        return event

    def complete(
        self, handle: TransactionHandle, *, response_required: bool | None = None
    ) -> None:
        if not isinstance(handle, TransactionHandle):
            raise TypeError(
                f"complete requires TransactionHandle, got {type(handle).__name__}"
            )
        contract = contract_for(handle.channel)
        required = (
            contract.response_required
            if response_required is None
            else response_required
        )
        if required and not handle.responded:
            raise AssertionError(
                f"{handle.channel} uid={handle.uid}: response required before completion"
            )
        handle.mark_completed()
        self.checker.ledger(handle.channel).complete(handle.uid)

    def cancel(
        self,
        handle: TransactionHandle,
        *,
        reason: str,
        allow_accepted: bool = False,
    ) -> None:
        if not isinstance(handle, TransactionHandle):
            raise TypeError(
                f"cancel requires TransactionHandle, got {type(handle).__name__}"
            )
        if not reason:
            raise ValueError("cancel reason must be non-empty")
        if handle.accepted and not allow_accepted:
            raise AssertionError(
                f"{handle.channel} uid={handle.uid}: refusing to cancel an "
                "accepted transaction without allow_accepted=True"
            )
        handle.mark_cancelled(reason)
        self.checker.ledger(handle.channel).cancel(handle.uid)

    def handle(self, uid: int) -> TransactionHandle:
        try:
            return self._handles[uid]
        except KeyError:
            raise KeyError(f"unknown transaction uid {uid}") from None

    def outstanding_handles(self) -> tuple[TransactionHandle, ...]:
        return tuple(h for h in self._handles.values() if h.outstanding)

    def check(self, *, expected: Any, actual: Any) -> None:
        self.checker.check(expected=expected, actual=actual)

    async def finish(
        self, *, timeout_cycles: int = 0, observe_cycles: int = 0
    ) -> Any:
        """Reject unpaid obligations; never reset or fabricate responses."""
        if not isinstance(timeout_cycles, int) or timeout_cycles < 0:
            raise ValueError("timeout_cycles must be a non-negative integer")
        if not isinstance(observe_cycles, int) or observe_cycles < 0:
            raise ValueError("observe_cycles must be a non-negative integer")
        if timeout_cycles > 0:
            for _ in range(timeout_cycles):
                if not self.outstanding_handles():
                    break
                await ClockCycles(self.clock, 1)
        if observe_cycles > 0:
            await ClockCycles(self.clock, observe_cycles)
        outstanding = self.outstanding_handles()
        if outstanding:
            details = ", ".join(
                f"{h.channel}#{h.uid}:{h.state}" for h in outstanding[:8]
            )
            raise AssertionError(f"unsettled transaction handles: {details}")
        self.checker.assert_settled()
        return self.checker.status


__all__ = ["DCacheWrapperEnv", "SNAPSHOT_BUNDLE_NAMES"]
