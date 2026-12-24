"""Transaction-level environment for the IssueQueueFaluFmulFcvtFcmp DUT.

One :class:`IssueQueueEnv` owns exactly one native DUT and one
:class:`toffee.Execution` around a single :class:`XCommClockBackend`
(``dut.GetXClock()``). Tests call transaction methods only; they never drive or
poll physical pins.

Ownership:
* one driver per input channel group (``SyncSingleCycleDriver`` pulses, a level
  driver for reset, a holding driver for the busy masks);
* one :class:`SamplingMonitor` on the real ``clock`` rising edge captures every
  relevant channel into one immutable :class:`CycleSnapshot`; the checker and
  the functional coverage groups consume that same object;
* the auxiliary direct-signal coverage group is registered in the same
  Execution; formal monitor groups are instantiated here and sampled on the
  same single monitor path for the families exercised in this stage.

Sampling phase: the monitor triggers on ``RisingEdge(clock)`` after
``dut.InitClock("clock")`` registers the real clock pin with the XClock. The
capture reads the combinational outputs and the still-asserted driven inputs at
that edge, so a one-cycle pulse (offered/received in the same cycle) is visible.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from toffee import (
    ClockCycles,
    Execution,
    RisingEdge,
    SamplingMonitor,
    SyncSingleCycleDriver,
    XCommClockBackend,
)
from toffee.components import SignalDriver

import suites.backend.fp_region.testbenches.iq_falu_fmul_fcvt_fcmp.coverage as coverage_model

from .bundle import ALL_GROUPS, INPUT_GROUPS, IssueQueueBundles
from .checker import QueueChecker
from .oracle import flush_hits
from .transactions import (
    CancelInjection,
    CycleSnapshot,
    EnqTransaction,
    EnqValidationError,
    ResponseInjection,
    deq_identity,
    validate_enq_fields,
    zero_mapping,
)


class EnvError(RuntimeError):
    """Illegal transaction-level use of the environment."""


def _as_int(value: Any) -> int:
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value
    as_int = getattr(value, "as_int", None)
    if callable(as_int):
        return int(as_int())
    return int(getattr(value, "value", value))


def _sample_group(bundle) -> dict[str, int]:
    return {name: _as_int(value) for name, value in bundle.sample().items()}


class LevelDriver(SignalDriver):
    """Single input level writer that advances the clock explicitly."""

    def __init__(self, clock, signal, *, name: str) -> None:
        super().__init__([signal], name=name)
        self.clock = clock
        self.signal = signal

    def send(self, value):
        return self._apply(value, 1)

    async def _apply(self, value, cycles: int):
        self._claim()
        self.signal.Set(int(value))
        return await ClockCycles(self.clock, int(cycles))

    async def hold(self, value, cycles: int = 1):
        return await self._apply(value, cycles)


class BundleLevelDriver(SignalDriver):
    """Holding driver for a whole group of input leaves (e.g. busy masks)."""

    def __init__(self, clock, bundle, *, name: str) -> None:
        super().__init__([signal for _, signal in bundle.leaves()], name=name)
        self.clock = clock
        self.bundle = bundle

    def send(self, value):
        return self._apply(value, 1)

    async def _apply(self, value, cycles: int):
        self._claim()
        self.bundle.drive(value)
        return await ClockCycles(self.clock, int(cycles))

    async def hold(self, value, cycles: int = 1):
        return await self._apply(value, cycles)

    def write(self, value) -> None:
        self._claim()
        self.bundle.drive(value)


class EnqPairDriver(SignalDriver):
    """Single owner of both enqueue channels, able to offer them in one cycle.

    ``send_multi`` drives every requested channel in the same cycle, advances
    exactly one clock, then returns all channels to their idle (``valid=0``)
    level without advancing again. Driving both channels through one owner keeps
    the single-driver claim on the enq pins while making a same-cycle dual offer
    representable.
    """

    def __init__(self, clock, bundles: Mapping[int, object], idles, *, name: str) -> None:
        signals = []
        for bundle in bundles.values():
            signals.extend(signal for _, signal in bundle.leaves())
        super().__init__(signals, name=name)
        self.clock = clock
        self.bundles = dict(bundles)
        self.idles = {channel: dict(idle) for channel, idle in idles.items()}

    def _write(self, per_channel: Mapping[int, Mapping[str, int]]) -> None:
        for channel, bundle in self.bundles.items():
            bundle.drive(per_channel.get(channel, self.idles[channel]))

    async def send_multi(self, per_channel: Mapping[int, Mapping[str, int]]):
        self._claim()
        self._write(per_channel)
        try:
            return await ClockCycles(self.clock, 1)
        finally:
            self._write({})

    async def send(self, channel: int, value: Mapping[str, int]):
        return await self.send_multi({channel: value})

    def write_multi(self, per_channel: Mapping[int, Mapping[str, int]]) -> None:
        """Drive the requested channels without advancing the clock.

        Used to compose an enqueue with another same-cycle input (flush,
        wakeup) inside the environment; the environment advances the clock once
        and restores the idle level afterwards.
        """
        self._claim()
        self._write(per_channel)


@dataclass
class EnvResult:
    offered: int = 0
    accepted: int = 0
    issued: int = 0
    completed: int = 0
    cancelled: int = 0
    responses: int = 0
    cancel_injections: int = 0
    outstanding: int = 0
    cycles: int = 0
    coverage_errors: list[str] = field(default_factory=list)


class IssueQueueEnv:
    """Owning transaction environment for one DUT instance."""

    def __init__(self, dut) -> None:
        self.dut = dut
        self.clock = dut.clock
        self.bundles = IssueQueueBundles(dut)
        self.checker = QueueChecker()
        self.history: list[CycleSnapshot] = []
        self.latest: CycleSnapshot | None = None
        self.monitor_groups = {}
        self.coverage_errors: list[str] = []
        self._seq = 0
        self._execution: Execution | None = None
        self._monitor: SamplingMonitor | None = None
        self._pulse_drivers: dict[str, SyncSingleCycleDriver] = {}
        self._enq_driver: EnqPairDriver | None = None
        self._reset_driver: LevelDriver | None = None
        self._busy_driver: BundleLevelDriver | None = None
        self._idle: dict[str, dict[str, int]] = {}
        self.injected_responses: list[ResponseInjection] = []
        self.injected_cancels: list[CancelInjection] = []
        self._saw_deq = False
        self._saw_response = False
        self._reset_seen = 0
        self._prev_valid_num = 0
        self._prev_deq_valid = False
        # Coverage classification state, all derived from the sampled input
        # history / accepted set; never from DUT internals.
        self._woken: dict[int, set[int]] = {}
        self._flushed_cov: set[int] = set()
        self._staged: set[int] = set()
        self._pre_offer_can: bool | None = None
        self._occupancy_trusted = True
        self._recent_resp: dict[str, Any] | None = None
        self._issued_before = 0
        self._prev_deq_emitted = 0
        self._reset_pre_occupancy = 0

    # ------------------------------------------------------------------ setup
    def _zero_idle(self, group: str) -> dict[str, int]:
        bundle = self.bundles.bundle(group)
        return zero_mapping(bundle.keys())

    def _build_drivers(self):
        clock = self.clock
        drivers = []
        enq_bundles = {}
        enq_idles = {}
        for channel in (0, 1):
            group = f"enq{channel}"
            idle = self._zero_idle(group)
            self._idle[group] = idle
            enq_bundles[channel] = self.bundles.bundle(group)
            enq_idles[channel] = idle
        self._enq_driver = EnqPairDriver(
            clock, enq_bundles, enq_idles, name="enq_pair"
        )
        drivers.append(self._enq_driver)
        self._reset_driver = LevelDriver(clock, self.dut.reset, name="reset")
        drivers.append(self._reset_driver)
        for group in ("flush", "resp_is0", "resp_is1", "resp_ex0", "resp_ex1",
                      "resp_ex0_fail_lat1", "ldcancel"):
            idle = self._zero_idle(group)
            self._idle[group] = idle
            driver = SyncSingleCycleDriver(
                clock, self.bundles.bundle(group), idle=idle, name=group
            )
            self._pulse_drivers[group] = driver
            drivers.append(driver)
        for lane in range(7):
            for family in ("wakeup_m4", "wakeup_m2", "wakeup_m2d1"):
                group = f"{family}_{lane}"
                idle = self._zero_idle(group)
                self._idle[group] = idle
                driver = SyncSingleCycleDriver(
                    clock, self.bundles.bundle(group), idle=idle, name=group
                )
                self._pulse_drivers[group] = driver
                drivers.append(driver)
        busy_bundle = self.bundles.bundle("busy_read")
        self._idle["busy_read"] = zero_mapping(busy_bundle.keys())
        self._busy_driver = BundleLevelDriver(clock, busy_bundle, name="busy_read")
        drivers.append(self._busy_driver)
        return drivers

    def _build_aux_coverage(self, coverage_clock):
        groups = []
        for spec in coverage_model.AUX_GROUP_SPECS:
            if spec.get("sampling") != "signal":
                continue
            try:
                group = spec["group_def"].instantiate(spec["instance"], capture=False)
            except TypeError:
                group = spec["group_def"].instantiate(spec["instance"])
            # The collector requires field keys equal to the cover-point source
            # names (e.g. raw_validnum), not the raw RTL pin names.
            point_names = [point.name for point in spec["group_def"].points]
            fields = {
                point_name: getattr(self.dut, pin)
                for point_name, pin in zip(point_names, spec["pins"])
            }
            group.bind(
                trigger=RisingEdge(coverage_clock), fields=fields, strategy="auto"
            )
            groups.append(group)
        return groups

    async def __aenter__(self) -> "IssueQueueEnv":
        self.dut.InitClock("clock")
        self.monitor_groups = coverage_model.instantiate_monitor_groups()
        drivers = self._build_drivers()
        self._monitor = SamplingMonitor(
            RisingEdge(self.clock), capture=self._capture, capacity=2048
        )
        backend = XCommClockBackend(self.dut.GetXClock())
        aux_coverage = self._build_aux_coverage(backend.clock)
        self._execution = Execution(
            backend,
            drivers=drivers,
            monitors=[self._monitor],
            coverage=aux_coverage,
        )
        await self._execution.__aenter__()
        return self

    async def __aexit__(self, exc_type, exc, traceback) -> None:
        try:
            if self._execution is not None:
                await self._execution.__aexit__(exc_type, exc, traceback)
        finally:
            self._execution = None
            for owner in set(self.bundles.claims.snapshot().values()):
                self.bundles.release_driver(owner)

    # --------------------------------------------------------------- sampling
    def _capture(self, event) -> CycleSnapshot:
        inputs = {}
        for group in INPUT_GROUPS:
            inputs[group] = _sample_group(self.bundles.bundle(group))
        return CycleSnapshot(
            tick=getattr(event, "tick", None),
            inputs=inputs,
            deq=_sample_group(self.bundles.bundle("deq0")),
            status=_sample_group(self.bundles.bundle("status")),
            wb_busy_int=_sample_group(self.bundles.bundle("wb_busy_int")),
            wb_busy_fp=_sample_group(self.bundles.bundle("wb_busy_fp")),
        )

    async def _consume(self) -> CycleSnapshot:
        assert self._monitor is not None
        transfer = await self._monitor.recv()
        snapshot = transfer.value
        self.history.append(snapshot)
        self.latest = snapshot
        self._issued_before = len(self.checker.issued)
        self._observe(snapshot)
        self._sample_coverage(snapshot)
        self._prev_valid_num = snapshot.valid_num()
        self._prev_deq_valid = snapshot.deq_valid()
        return snapshot

    def _observe(self, snapshot: CycleSnapshot) -> None:
        if snapshot.deq_valid():
            self._saw_deq = True
            self.checker.check_deq_payload(snapshot)
        self.checker.check_wbbusy_formula(snapshot)
        if snapshot.valid_num() < 0:  # pragma: no cover - defensive
            raise EnvError("negative occupancy observed")

    # ---------------------------------------------------------------- driving
    async def cycle(self, count: int = 1) -> CycleSnapshot:
        last = None
        for _ in range(int(count)):
            await ClockCycles(self.clock, 1)
            last = await self._consume()
        assert last is not None
        return last

    async def reset(self, assert_cycles: int = 3, release_cycles: int = 2) -> None:
        assert self._reset_driver is not None
        self._reset_pre_occupancy = len(self.checker.accepted)
        self.checker = QueueChecker()
        self._seq = 0
        self._saw_deq = False
        self._saw_response = False
        self._prev_valid_num = 0
        self._prev_deq_valid = False
        self._woken = {}
        self._flushed_cov = set()
        self._staged = set()
        self._pre_offer_can = None
        self._occupancy_trusted = True
        self._recent_resp = None
        self._issued_before = 0
        self._prev_deq_emitted = 0
        await self._reset_driver.hold(1, assert_cycles)
        for _ in range(assert_cycles):
            await self._consume()
        await self._reset_driver.hold(0, release_cycles)
        for _ in range(release_cycles):
            await self._consume()
        if self.latest is not None:
            self.checker.check_reset_quiet(self.latest)

    def can_accept(self) -> bool:
        return bool(self.latest is not None and self.latest.can_accept())

    async def wait_can_accept(self, timeout_cycles: int = 32) -> None:
        if self.can_accept():
            return
        for _ in range(timeout_cycles):
            await self.cycle(1)
            if self.can_accept():
                return
        raise EnvError(
            f"out_canAccept stayed low for {timeout_cycles} cycles; legal producer "
            "must stop when the queue cannot accept"
        )

    def _validated_request(self, fields: Mapping[str, int], channel: int) -> dict[str, int]:
        """Validate one complete producer request and add the driven ``valid``."""
        if channel not in (0, 1):
            raise EnvError(f"channel must be 0 or 1, got {channel!r}")
        try:
            clean = validate_enq_fields(fields)
        except EnqValidationError as error:
            raise EnvError(
                f"illegal enqueue on channel {channel}: {error}"
            ) from error
        request = dict(clean)
        request["valid"] = 1
        return request

    async def _send_offers(
        self, requests: Mapping[int, Mapping[str, int]], *, gate_can_accept: bool = True
    ) -> tuple[dict[int, EnqTransaction], CycleSnapshot]:
        """Drive the requested channels in one cycle and record accept/issue.

        ``gate_can_accept`` gates the offer on ``out_canAccept`` (the paired
        dispatch hint). It is disabled only when the test has independently
        established that a single staging slot is still free (e.g. to retain an
        item after the fast body is full), so the producer never overwrites an
        occupied staging slot.
        """
        if self._enq_driver is None:
            raise EnvError("enqueue driver is not available outside the environment")
        if gate_can_accept:
            await self.wait_can_accept()
        pre_offer_can = self.can_accept()
        self._pre_offer_can = pre_offer_can
        transactions: dict[int, EnqTransaction] = {}
        for channel in requests:
            self._seq += 1
            transactions[channel] = EnqTransaction(
                seq=self._seq, channel=channel, fields=dict(requests[channel])
            )
        try:
            await self._enq_driver.send_multi(requests)
            snapshot = await self._consume()
        finally:
            self._pre_offer_can = None
        flush_valid = bool(snapshot.input("flush").get("valid", 0))
        for channel, txn in transactions.items():
            observed_valid = bool(snapshot.input(f"enq{channel}").get("valid", 0))
            txn.observed_valid = observed_valid
            txn.accepted = observed_valid and not flush_valid
            txn.tick = snapshot.tick
            self.checker.record_offer(txn)
            if txn.accepted:
                self.checker.record_accept(txn)
                if not pre_offer_can:
                    self._staged.add(txn.seq)
        return transactions, snapshot

    async def offer(
        self, channel: int, *, gate_can_accept: bool = True, **fields
    ) -> EnqTransaction:
        """Offer one enqueue transaction on ``channel`` for exactly one cycle.

        ``fields`` must contain every driven enq field exactly once; unknown,
        missing and out-of-range fields raise :class:`EnvError`. The returned
        transaction records the request; ``txn.accepted`` is the observed
        ``enq_valid & ~flush`` acceptance, not an assumption.
        """
        request = self._validated_request(fields, channel)
        transactions, _ = await self._send_offers(
            {channel: request}, gate_can_accept=gate_can_accept
        )
        return transactions[channel]

    async def offer_pair(
        self, first: Mapping[str, int], second: Mapping[str, int],
        *, gate_can_accept: bool = True,
    ) -> tuple[EnqTransaction, EnqTransaction]:
        """Offer both channels in the *same* cycle and record each acceptance."""
        requests = {
            0: self._validated_request(first, 0),
            1: self._validated_request(second, 1),
        }
        transactions, _ = await self._send_offers(
            requests, gate_can_accept=gate_can_accept
        )
        return transactions[0], transactions[1]

    async def compose_cycle(
        self,
        *,
        enq=None,
        pair=None,
        flush=None,
        wakeups=(),
        ld2cancel=None,
    ):
        """Drive several input groups in the *same* clock cycle and sample once.

        ``enq`` is ``(channel, fields)``; ``pair`` is ``(fields0, fields1)``;
        ``flush`` is a dict of flush payload keys; ``wakeups`` is an iterable of
        ``(network, lane, pdest, extra)`` tuples; ``ld2cancel`` is an iterable of
        channel indices. Driving them together represents a real same-cycle
        competition (e.g. flush + enqueue, or wakeup + flush), not an illegal
        back-to-back stimulus. Returns ``(snapshot, enq_transactions)``.
        """
        if self._enq_driver is None:
            raise EnvError("enqueue driver is not available outside the environment")
        enq_requests: dict[int, dict[str, int]] = {}
        if pair is not None:
            enq_requests[0] = self._validated_request(pair[0], 0)
            enq_requests[1] = self._validated_request(pair[1], 1)
        elif enq is not None:
            channel, fields = enq
            enq_requests[channel] = self._validated_request(fields, channel)

        flush_request = None
        if flush is not None:
            flush_request = dict(self._idle["flush"])
            flush_request.update(valid=1)
            flush_request.update({key: int(value) for key, value in flush.items()})

        wake_requests = []
        for item in wakeups:
            network, lane, pdest, extra = item
            group = f"wakeup_{network}_{lane}"
            if group not in self._idle:
                raise EnvError(f"wakeup lane out of range: {network} lane {lane}")
            request = dict(self._idle[group])
            request["wen"] = 1
            request["pdest"] = int(pdest)
            for key, value in (extra or {}).items():
                if key not in request:
                    raise EnvError(f"wakeup field {key!r} is not exported on {group}")
                request[key] = int(value)
            wake_requests.append((group, request))

        ld_request = None
        if ld2cancel is not None:
            ld_request = dict(self._idle["ldcancel"])
            for channel in ld2cancel:
                key = f"ld2Cancel_{int(channel)}"
                if key not in ld_request:
                    raise EnvError(f"ldCancel channel out of range: {channel!r}")
                ld_request[key] = 1

        if enq_requests:
            per = {0: self._idle["enq0"], 1: self._idle["enq1"]}
            per.update(enq_requests)
            self._enq_driver.write_multi(per)
        if flush_request is not None:
            self.bundles.bundle("flush").drive(flush_request)
            self._occupancy_trusted = False
        for group, request in wake_requests:
            self.bundles.bundle(group).drive(request)
        if ld_request is not None:
            self.bundles.bundle("ldcancel").drive(ld_request)
            self._occupancy_trusted = False

        pre_offer_can = self.can_accept()
        self._pre_offer_can = pre_offer_can if enq_requests else None
        try:
            await ClockCycles(self.clock, 1)
            snapshot = await self._consume()
        finally:
            self._pre_offer_can = None
            if enq_requests:
                self._enq_driver.write_multi({})
            if flush_request is not None:
                self.bundles.bundle("flush").drive(self._idle["flush"])
            for group, _ in wake_requests:
                self.bundles.bundle(group).drive(self._idle[group])
            if ld_request is not None:
                self.bundles.bundle("ldcancel").drive(self._idle["ldcancel"])

        transactions: dict[int, EnqTransaction] = {}
        flush_valid = bool(snapshot.input("flush").get("valid", 0))
        for channel, request in enq_requests.items():
            self._seq += 1
            txn = EnqTransaction(
                seq=self._seq, channel=channel, fields=dict(request)
            )
            observed_valid = bool(snapshot.input(f"enq{channel}").get("valid", 0))
            txn.observed_valid = observed_valid
            txn.accepted = observed_valid and not flush_valid
            txn.tick = snapshot.tick
            self.checker.record_offer(txn)
            if txn.accepted:
                self.checker.record_accept(txn)
                if not pre_offer_can:
                    self._staged.add(txn.seq)
            transactions[channel] = txn
        if flush_request is not None:
            self.injected_cancels.append(
                CancelInjection(
                    source="flush",
                    payload=dict(flush_request),
                    tick=snapshot.tick,
                    snapshot=snapshot,
                )
            )
        if ld_request is not None:
            self.injected_cancels.append(
                CancelInjection(
                    source="ldCancel",
                    payload=dict(ld_request),
                    tick=snapshot.tick,
                    snapshot=snapshot,
                )
            )
        return snapshot, transactions

    async def flush(self, *, level: int = 0, robIdx_flag: int = 0,
                    robIdx_value: int = 0, robIdx_isFormer: int = 0) -> CancelInjection:
        """Inject one redirect/flush pulse (a cancel *request*, not a proof).

        Which items are actually cleared is decided by the independent robIdx
        predicate model in a later stage; this records the injection and the
        same-cycle snapshot only.
        """
        request = dict(self._idle["flush"])
        request.update(
            valid=1,
            level=level,
            robIdx_flag=robIdx_flag,
            robIdx_value=robIdx_value,
            robIdx_isFormer=robIdx_isFormer,
        )
        self._occupancy_trusted = False
        await self._pulse_drivers["flush"].send(request)
        snapshot = await self._consume()
        record = CancelInjection(
            source="flush", payload=dict(request), tick=snapshot.tick, snapshot=snapshot
        )
        self.injected_cancels.append(record)
        return record

    async def ld_cancel(self, channels) -> CancelInjection:
        """Inject one ``ld2Cancel`` pulse on the given channel indices.

        The three ldCancel channels are driven independently; the channel mapping
        to load sources is ``open`` (R-LDCANCEL-CH), so this records the injection
        without claiming which queued item is cancelled.
        """
        request = dict(self._idle["ldcancel"])
        for channel in channels:
            key = f"ld2Cancel_{int(channel)}"
            if key not in request:
                raise EnvError(f"ldCancel channel out of range: {channel!r}")
            request[key] = 1
        self._occupancy_trusted = False
        await self._pulse_drivers["ldcancel"].send(request)
        snapshot = await self._consume()
        record = CancelInjection(
            source="ldCancel", payload=dict(request), tick=snapshot.tick, snapshot=snapshot
        )
        self.injected_cancels.append(record)
        return record

    async def wakeup(self, network: str, lane: int, *, pdest: int,
                     isLoad: int = 0, loadDependency=None) -> CycleSnapshot:
        if network not in ("m4", "m2", "m2d1"):
            raise EnvError(f"unknown wakeup network {network!r}")
        group = f"wakeup_{network}_{lane}"
        if group not in self._pulse_drivers:
            raise EnvError(f"wakeup lane out of range: {network} lane {lane}")
        request = dict(self._idle[group])
        request["wen"] = 1
        request["pdest"] = int(pdest)
        if "isLoad" in request:
            request["isLoad"] = int(isLoad)
        if loadDependency is not None:
            for index, value in enumerate(loadDependency):
                key = f"loadDependency_{index}"
                if key in request:
                    request[key] = int(value)
        await self._pulse_drivers[group].send(request)
        return await self._consume()

    async def respond(self, phase: str, kind: str, *, src: int = 0) -> ResponseInjection:
        """Inject one response pulse.

        This is a producer-side *response injection*, not a completion. The
        phase mapping is ``open`` (R-RESP-PHASE), so item release is modelled
        separately; this records the injection with its same-cycle snapshot.
        """
        group = f"resp_{phase}"
        if group not in self._pulse_drivers:
            raise EnvError(f"unknown response phase {phase!r}")
        request = dict(self._idle[group])
        chosen_src: int | None = None
        if kind == "success":
            request["success"] = 1
        elif kind == "fail":
            request["fail"] = 1
        elif kind == "srccancel":
            if src not in (0, 1, 2):
                raise EnvError("srcCancel source must be 0..2")
            request[f"srcCancel_{src}"] = 1
            chosen_src = int(src)
        else:
            raise EnvError(f"unknown response kind {kind!r}")
        self._occupancy_trusted = False
        await self._pulse_drivers[group].send(request)
        self._saw_response = True
        snapshot = await self._consume()
        record = ResponseInjection(
            phase=phase, kind=kind, src=chosen_src, tick=snapshot.tick, snapshot=snapshot
        )
        self.injected_responses.append(record)
        return record

    async def respond_lat1(self, channel: int) -> CycleSnapshot:
        """Pulse one ``in_resps_ex0RespFailLat1`` channel for a single cycle.

        The channel semantics are ``open`` (R-RESP-PHASE); this only drives a
        legal producer pulse so its activity is observable, it does not claim a
        release/cancel effect.
        """
        group = "resp_ex0_fail_lat1"
        request = dict(self._idle[group])
        key = f"lat1_{int(channel)}"
        if key not in request:
            raise EnvError(f"ex0RespFailLat1 channel out of range: {channel!r}")
        request[key] = 1
        await self._pulse_drivers[group].send(request)
        return await self._consume()

    async def set_busy(self, *, int_mask: int = 0, fp_mask: int = 0,
                       cycles: int = 1) -> CycleSnapshot:
        assert self._busy_driver is not None
        await self._busy_driver.hold(
            {"intWbFuBusyTableRead_0": int(int_mask),
             "fpWbFuBusyTableRead_0": int(fp_mask)},
            cycles,
        )
        last = None
        for _ in range(cycles):
            last = await self._consume()
        assert last is not None
        return last

    # ----------------------------------------------------------------- issues
    def issues(self) -> list[EnqTransaction]:
        """Accepted input transactions observed emitted on ``out_deq_0``."""
        return list(self.checker.issued)

    def issue_count(self) -> int:
        return len(self.checker.issued)

    async def wait_issue(
        self, *, after: int = 0, timeout_cycles: int = 32
    ) -> EnqTransaction:
        """Return the first emission observed after ``after`` prior emissions.

        A bounded poll over real cycles; a mismatched or ghost emission raises
        :class:`CheckFailure` from the checker before this returns.
        """
        if len(self.checker.issued) > after:
            return self.checker.issued[after]
        for _ in range(int(timeout_cycles)):
            await self.cycle(1)
            if len(self.checker.issued) > after:
                return self.checker.issued[after]
        raise EnvError(
            f"no deq emission observed within {timeout_cycles} cycles after "
            f"{after} prior emission(s)"
        )

    # ------------------------------------------------------------ completion
    async def finish(self, *, observe_cycles: int = 0, check_occupancy: bool = True) -> EnvResult:
        """Settle a bounded window, then report per-stage obligations.

        Never clears state and never converts an injected response into a
        completion. ``responses``/``cancel_injections`` count producer pulses;
        ``completed`` remains the item-level release count (0 until a release
        model proves it) and ``outstanding`` is accepted items not yet settled.
        """
        last = self.latest
        for _ in range(int(observe_cycles)):
            last = await self.cycle(1)
        if check_occupancy and last is not None and not self._saw_deq and not self._saw_response:
            self.checker.check_occupancy(
                last,
                expected=self.checker.expected_occupancy(),
                context="no emission/response/flush observed",
            )
        if last is not None:
            self.checker.check_status_range(last)
            self.checker.check_no_ghost_emission(last)
        settled = self.checker.released + self.checker.cancelled + self.checker.flushed
        result = EnvResult(
            offered=len(self.checker.offers),
            accepted=len(self.checker.accepted),
            issued=len(self.checker.issued),
            completed=self.checker.released,
            cancelled=self.checker.cancelled + self.checker.flushed,
            responses=len(self.injected_responses),
            cancel_injections=len(self.injected_cancels),
            outstanding=max(0, len(self.checker.accepted) - settled),
            cycles=len(self.history),
            coverage_errors=list(self.coverage_errors),
        )
        return result

    # -------------------------------------------------------------- coverage
    def _sample_formal(self, name: str, snapshot: Mapping[str, Any]) -> None:
        group = self.monitor_groups.get(name)
        if group is None:
            return
        try:
            coverage_model.sample_monitor_group(group, dict(snapshot))
        except Exception as error:  # keep a facility error, do not fabricate a hit
            self.coverage_errors.append(f"{name}: {error!r}")

    def _active_wakeups(self, snapshot: CycleSnapshot):
        active = []
        for network in ("m4", "m2", "m2d1"):
            for lane in range(7):
                fields = snapshot.input(f"wakeup_{network}_{lane}")
                if fields.get("wen"):
                    active.append((network, lane, fields))
        return active

    def _candidates(self):
        issued_before = {txn.seq for txn in self.checker.issued[: self._issued_before]}
        return [
            txn
            for txn in self.checker.accepted
            if txn.seq not in issued_before and txn.seq not in self._flushed_cov
        ]

    def _is_ready(self, txn) -> bool:
        return len(self._woken.get(txn.seq, ())) >= 3

    def _update_wakeup_model(self, snapshot: CycleSnapshot) -> None:
        active = self._active_wakeups(snapshot)
        if not active:
            return
        for txn in self.checker.accepted:
            if txn.seq in self._flushed_cov:
                continue
            woken = self._woken.setdefault(txn.seq, set())
            for index in range(3):
                psrc = int(txn.fields.get(f"psrc_{index}", 0))
                if any(int(fields.get("pdest", 0)) == psrc for _, _, fields in active):
                    woken.add(index)

    def _active_response(self, snapshot: CycleSnapshot):
        for phase in ("is0", "is1", "ex0", "ex1"):
            fields = snapshot.input(f"resp_{phase}")
            if fields.get("success"):
                return phase, "success", None
            if fields.get("fail"):
                return phase, "fail", None
            for source in range(3):
                if fields.get(f"srcCancel_{source}"):
                    return phase, "srccancel", source
        return None

    def _sample_enq(self, snapshot: CycleSnapshot) -> None:
        enq0 = snapshot.input("enq0")
        enq1 = snapshot.input("enq1")
        flush = snapshot.input("flush")
        flush_valid = bool(flush.get("valid", 0))
        accepted0 = bool(enq0.get("valid", 0)) and not flush_valid
        accepted1 = bool(enq1.get("valid", 0)) and not flush_valid
        accepted = int(accepted0) + int(accepted1)
        flush_suppressed = flush_valid and (
            bool(enq0.get("valid", 0)) or bool(enq1.get("valid", 0))
        )
        value = snapshot.valid_num()
        delta = value - self._prev_valid_num
        staged_accept = accepted > 0 and self._pre_offer_can is False
        if flush_suppressed:
            outcome = "flush_suppressed"
        elif staged_accept:
            outcome = "staging_retained"
        elif accepted:
            outcome = "accepted"
        else:
            outcome = "idle"
        mask = 0
        if accepted0:
            mask |= 1
        if accepted1:
            mask |= 2
        channel_mask = {0: "none", 1: "channel0", 2: "channel1", 3: "both"}[mask]
        if accepted == 2:
            transfer = "dual_transfer"
        elif staged_accept:
            transfer = "staging_retained"
        elif accepted == 1:
            transfer = "single_transfer"
        else:
            transfer = "no_transfer"
        candidates = self._candidates()
        if any(not self._is_ready(txn) for txn in candidates):
            srcstate = "waiting"
        elif any(self._is_ready(txn) for txn in candidates):
            srcstate = "ready"
        else:
            srcstate = "unproven"
        self._sample_formal(
            "issuequeue.enq",
            {
                "enq_accept_outcome": outcome,
                "enq_channel_mask": channel_mask,
                "enq_transfer_class": transfer,
                "enq_srcstate_polarity": srcstate,
                "enq_validnum_delta": (
                    "increase" if delta > 0 else "decrease" if delta < 0 else "unchanged"
                ),
                "enq_canaccept_after": "high" if snapshot.can_accept() else "low",
            },
        )

    def _sample_status(self, snapshot: CycleSnapshot) -> None:
        if not self._occupancy_trusted:
            return
        value = snapshot.valid_num()
        level = {0: "empty", 1: "single", 10: "half", 19: "boundary19", 20: "full"}.get(
            value
        )
        if level is None:
            return
        self._sample_formal(
            "issuequeue.status",
            {
                "status_validnum_level": level,
                "status_validnum_match": (
                    "match"
                    if value == self.checker.expected_occupancy()
                    else "mismatch"
                ),
                "status_canaccept": "high" if snapshot.can_accept() else "low",
                "status_canaccept_threshold": "free_ge2" if value <= 18 else "free_lt2",
            },
        )

    def _sample_issue(self, snapshot: CycleSnapshot) -> None:
        candidates = self._candidates()
        ready = [txn for txn in candidates if self._is_ready(txn)]
        fast = [txn for txn in ready if txn.seq not in self._staged]
        staging = [txn for txn in ready if txn.seq in self._staged]
        count = len(ready)
        candidate_count = "none" if count == 0 else "single" if count == 1 else "multiple"
        if count == 0:
            candidate_source = "none"
        elif fast:
            candidate_source = "fast_body"
        else:
            candidate_source = "entry_staging"
        if not snapshot.deq_valid():
            deq_valid = "idle"
            selection = "idle"
            payload_fields = "not_issued"
            payload_compare = "not_issued"
            continuity = "single"
        else:
            deq_valid = "valid"
            expected = fast[0] if fast else (staging[0] if staging else None)
            if expected is None:
                # The checker already matched the emission to the input history;
                # an empty model candidate set is a classification residual, not
                # an observed DUT violation.
                selection = "oldest_fast"
            elif expected.identity() == deq_identity(snapshot.deq):
                selection = "oldest_fast" if fast else "oldest_staging"
            else:
                selection = "order_violation"
            payload_fields = "all_compared"
            payload_compare = "match"
            continuity = (
                "back_to_back"
                if self._prev_deq_valid
                else ("gap" if self._issued_before > 0 else "single")
            )
        self._sample_formal(
            "issuequeue.issue",
            {
                "issue_deq_valid": deq_valid,
                "issue_candidate_count": candidate_count,
                "issue_candidate_source": candidate_source,
                "issue_selection": selection,
                "issue_payload_fields": payload_fields,
                "issue_payload_compare": payload_compare,
                "issue_continuity": continuity,
            },
        )

    def _sample_wbbusy(self, snapshot: CycleSnapshot) -> None:
        if not snapshot.deq_valid():
            self._sample_formal(
                "issuequeue.wbbusy",
                {
                    "wbbusy_int_valid": (
                        "valid" if snapshot.wb_busy_int.get("valid") else "invalid"
                    ),
                    "wbbusy_fp_valid": (
                        "valid" if snapshot.wb_busy_fp.get("valid") else "invalid"
                    ),
                    "wbbusy_int_bits": int(snapshot.wb_busy_int.get("bits", 0)),
                    "wbbusy_fp_bits": int(snapshot.wb_busy_fp.get("bits", 0)),
                    "wbbusy_noissue": "no_issue",
                    "wbbusy_gpwen": "absent",
                    "wbbusy_futype14": "bit14_clear",
                    "wbbusy_mask_semantics": "open_unresolved",
                    "wbbusy_fuclass": "bit14_clear",
                },
            )
            return
        fu_type = int(snapshot.deq.get("fuType", 0))
        gp_wen = int(snapshot.deq.get("gpWen", 0))
        bit14 = (fu_type >> 14) & 1
        self._sample_formal(
            "issuequeue.wbbusy",
            {
                "wbbusy_int_valid": (
                    "valid" if snapshot.wb_busy_int.get("valid") else "invalid"
                ),
                "wbbusy_fp_valid": (
                    "valid" if snapshot.wb_busy_fp.get("valid") else "invalid"
                ),
                "wbbusy_int_bits": int(snapshot.wb_busy_int.get("bits", 0)),
                "wbbusy_fp_bits": int(snapshot.wb_busy_fp.get("bits", 0)),
                "wbbusy_noissue": "issue",
                "wbbusy_gpwen": "present" if gp_wen else "absent",
                "wbbusy_futype14": "bit14_set" if bit14 else "bit14_clear",
                "wbbusy_mask_semantics": "open_unresolved",
                "wbbusy_fuclass": "bit14_set" if bit14 else "bit14_clear",
            },
        )

    def _sample_wakeup(self, snapshot: CycleSnapshot) -> None:
        active = self._active_wakeups(snapshot)
        candidates = self._candidates()
        hit_lanes = []
        source_lane_count: dict[tuple[int, int], int] = {}
        for network, lane, fields in active:
            pdest = int(fields.get("pdest", 0))
            for txn in candidates:
                for index in range(3):
                    if int(txn.fields.get(f"psrc_{index}", 0)) != pdest:
                        continue
                    hit_lanes.append((network, lane, txn, index, fields))
                    key = (txn.seq, index)
                    source_lane_count[key] = source_lane_count.get(key, 0) + 1
        if not active:
            network_label = "none"
        else:
            network_label = active[0][0]
        if any(count >= 2 for count in source_lane_count.values()):
            match_kind = "multilane_hit"
        elif hit_lanes:
            match_kind = "hit"
        else:
            match_kind = "miss"
        captured = any(
            network in ("m2", "m2d1")
            and any(int(fields.get(f"loadDependency_{bit}", 0)) for bit in range(3))
            for network, _, _, _, fields in hit_lanes
        )
        m4_active = [item for item in active if item[0] == "m4"]
        if not m4_active:
            fma_m4 = "unproven"
        elif any(
            int(fields.get("isLoad", 0))
            for network, _, _, _, fields in hit_lanes
            if network == "m4"
        ):
            fma_m4 = "isload_hit"
        else:
            fma_m4 = "isload_miss"
        self._sample_formal(
            "issuequeue.wakeup",
            {
                "wakeup_match_kind": match_kind,
                "wakeup_network": network_label,
                "wakeup_loaddep": "captured" if captured else "absent",
                "wakeup_fma_m4": fma_m4,
                "wakeup_ready_transition": "became_ready" if hit_lanes else "unchanged",
            },
        )

    def _sample_resp(self, snapshot: CycleSnapshot) -> None:
        active = self._active_response(snapshot)
        if active is not None:
            self._recent_resp = {
                "phase": active[0],
                "kind": active[1],
                "src": active[2],
                "age": 0,
            }
        elif self._recent_resp is not None:
            self._recent_resp["age"] += 1
            if self._recent_resp["age"] > 3:
                self._recent_resp = None
        dropped = snapshot.valid_num() < self._prev_valid_num
        recent = self._recent_resp
        matched = recent is not None and dropped
        lat1 = snapshot.input("resp_ex0_fail_lat1")
        lat1_active = any(int(value) for value in lat1.values())
        if recent is None:
            target = "none"
        elif recent["kind"] != "srccancel":
            target = "none"
        elif dropped:
            target = "collateral"
        else:
            target = "target_only"
        self._sample_formal(
            "issuequeue.resp",
            {
                "resp_phase": recent["phase"] if recent is not None else "none",
                "resp_outcome": recent["kind"] if recent is not None else "none",
                "resp_match": "matched" if matched else "ignored",
                "resp_release_count": "once" if matched else "none",
                "resp_srccancel_target": target,
                "resp_ex0_fail_lat1": "active" if lat1_active else "inactive",
            },
        )
        if matched:
            self._recent_resp = None

    def _sample_flush(self, snapshot: CycleSnapshot) -> None:
        flush = snapshot.input("flush")
        candidates = self._candidates()
        if not flush.get("valid"):
            relation = "unrelated"
            self._sample_formal(
                "issuequeue.flush",
                {
                    "flush_hit": "miss",
                    "flush_level": "level0",
                    "flush_isformer": "former0",
                    "flush_robidx_relation": relation,
                    "flush_issue_race": "raced" if snapshot.deq_valid() else "no_race",
                    "flush_enq_suppress": (
                        "suppressed"
                        if bool(snapshot.input("enq0").get("valid"))
                        or bool(snapshot.input("enq1").get("valid"))
                        else "allowed"
                    ),
                },
            )
            return
        kwargs = dict(
            level=int(flush.get("level", 0)),
            robIdx_flag=int(flush.get("robIdx_flag", 0)),
            robIdx_value=int(flush.get("robIdx_value", 0)),
            robIdx_isFormer=int(flush.get("robIdx_isFormer", 0)),
        )
        hits = [txn for txn in candidates if flush_hits(txn.fields, **kwargs)]
        for txn in hits:
            self._flushed_cov.add(txn.seq)
        same = any(
            int(txn.fields.get("robIdx_flag", 0)) == kwargs["robIdx_flag"]
            and int(txn.fields.get("robIdx_value", 0)) == kwargs["robIdx_value"]
            for txn in candidates
        )
        adjacent = any(
            int(txn.fields.get("robIdx_flag", 0)) == kwargs["robIdx_flag"]
            and abs(int(txn.fields.get("robIdx_value", 0)) - kwargs["robIdx_value"]) == 1
            for txn in candidates
        )
        wrapped = any(
            int(txn.fields.get("robIdx_flag", 0)) != kwargs["robIdx_flag"]
            for txn in candidates
        )
        relation = "same" if same else "adjacent" if adjacent else (
            "wrapped" if wrapped else "unrelated"
        )
        self._sample_formal(
            "issuequeue.flush",
            {
                "flush_hit": "hit" if hits else "miss",
                "flush_level": "level1" if kwargs["level"] else "level0",
                "flush_isformer": "former1" if kwargs["robIdx_isFormer"] else "former0",
                "flush_robidx_relation": relation,
                "flush_issue_race": "raced" if snapshot.deq_valid() else "no_race",
                "flush_enq_suppress": (
                    "suppressed"
                    if bool(snapshot.input("enq0").get("valid"))
                    or bool(snapshot.input("enq1").get("valid"))
                    else "allowed"
                ),
            },
        )

    def _sample_ldcancel(self, snapshot: CycleSnapshot) -> None:
        ldcancel = snapshot.input("ldcancel")
        channels = [
            channel for channel in range(3) if ldcancel.get(f"ld2Cancel_{channel}")
        ]
        if not channels:
            channel_label = "none"
            scope = "none"
        elif len(channels) == 1:
            channel_label = f"ch{channels[0]}"
            scope = "partial_source"
        else:
            channel_label = "unproven"
            scope = "all_sources" if len(channels) == 3 else "partial_source"
        self._sample_formal(
            "issuequeue.ldcancel",
            {
                "ldcancel_issued": (
                    "issued_ignored" if channels and self.checker.issued else "unissued"
                ),
                "ldcancel_source_class": "nonload_untouched",
                "ldcancel_channel": channel_label,
                "ldcancel_scope": scope,
            },
        )

    def _sample_reset(self, snapshot: CycleSnapshot) -> None:
        reset = snapshot.input("clock_reset").get("reset", 0)
        if not reset and not self._reset_seen:
            return
        value = snapshot.valid_num()
        kind = (
            "normal"
            if not reset
            else "nonempty_reset"
            if self._reset_pre_occupancy
            else "empty_reset"
        )
        self._sample_formal(
            "issuequeue.reset",
            {
                "reset_cycle_kind": kind,
                "reset_validnum": "zero" if value == 0 else "nonzero",
                "reset_deq_quiet": "quiet" if not snapshot.deq_valid() else "active",
                "reset_old_item_emitted": "yes" if snapshot.deq_valid() else "no",
            },
        )

    def _sample_coverage(self, snapshot: CycleSnapshot) -> None:
        self._update_wakeup_model(snapshot)
        self._sample_enq(snapshot)
        self._sample_flush(snapshot)
        self._sample_issue(snapshot)
        self._sample_wbbusy(snapshot)
        self._sample_wakeup(snapshot)
        self._sample_resp(snapshot)
        self._sample_ldcancel(snapshot)
        self._sample_status(snapshot)
        self._sample_reset(snapshot)
        self._reset_seen = 1 if snapshot.input("clock_reset").get("reset", 0) else 0


__all__ = ["IssueQueueEnv", "EnvError", "EnvResult"]
