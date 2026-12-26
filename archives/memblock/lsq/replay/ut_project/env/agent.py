"""Transaction-level environment for the LoadQueueReplay DUT.

The environment owns the Toffee Execution, the cycle driver, reset driver and
rising-edge monitor.  Tests describe allocation, enqueue/feedback, replay
responses and completion through the transaction API; they never write pins or
advance clocks directly.  Every cycle snapshot goes through the single monitor
consumer into `LqrEnvironmentChecker` and the independent
`LqrTransactionLedger`, which validates protocol invariants and tracks
offered/accepted/responded/completed/cancelled/outstanding obligations.
"""

from __future__ import annotations

from types import MappingProxyType
from typing import Any, Mapping, Sequence

from toffee import Execution, XCommClockBackend

from checker import LqrEnvironmentChecker
from coverage import (
    build_reset_coverage_group,
    build_status_coverage_group,
    instantiate_transaction_groups,
)

from .bundle import (
    CHANNELS,
    bind_dut_bundle,
    driver_port_specs,
    flat_schema,
)
from .coverage_observer import TransactionCoverageObserver
from .driver import LqrCycleDriver, LqrResetDriver
from .monitor import CycleSample, LqrCycleMonitor
from .transactions import (
    AllocEvent,
    AllocOutcome,
    AllocRequest,
    CAUSE_DR,
    CycleOutcome,
    EnqEvent,
    EnqOutcome,
    EnqRequest,
    LqrTransactionLedger,
    RepInfo,
    ReplayResponse,
    TransactionDomainError,
    TransactionFieldError,
    TransactionSequenceError,
    TransactionTimeoutError,
    Uid,
    assert_replay_payload,
    coerce_record,
    expected_replay_payload,
    minimal_alloc,
    minimal_direct_enq,
)
from toffee import Bundle


def _enq_channel_values(request: EnqRequest) -> dict[str, int]:
    """Map one strict EnqRequest onto the real enq lane input ports."""
    prefix = f"io_enq_{request.lane}_"
    uop = request.uop
    rep = request.rep_info
    values = {
        "valid": request.valid,
        "bits_uop_exceptionVec_23": uop.exception_vec_23,
        "bits_uop_exceptionVec_19": uop.exception_vec_19,
        "bits_uop_exceptionVec_15": uop.exception_vec_15,
        "bits_uop_exceptionVec_7": uop.exception_vec_7,
        "bits_uop_exceptionVec_6": uop.exception_vec_6,
        "bits_uop_isRVC": uop.is_rvc,
        "bits_uop_ftqPtr_flag": uop.ftq_ptr_flag,
        "bits_uop_ftqPtr_value": uop.ftq_ptr_value,
        "bits_uop_ftqOffset": uop.ftq_offset,
        "bits_uop_fuOpType": uop.fu_op_type,
        "bits_uop_rfWen": uop.rf_wen,
        "bits_uop_fpWen": uop.fp_wen,
        "bits_uop_vecWen": uop.vec_wen,
        "bits_uop_v0Wen": uop.v0_wen,
        "bits_uop_pdest": uop.pdest,
        "bits_uop_robIdx_flag": request.rob_idx.flag,
        "bits_uop_robIdx_value": request.rob_idx.value,
        "bits_uop_robIdx_isFormer": request.rob_idx.is_former,
        "bits_uop_storeSetHit": uop.store_set_hit,
        "bits_uop_waitSqIdx_first_flag": uop.wait_sq_idx.first_flag,
        "bits_uop_waitSqIdx_second_flag": uop.wait_sq_idx.second_flag,
        "bits_uop_waitSqIdx_value": uop.wait_sq_idx.value,
        "bits_uop_loadWaitBit": uop.load_wait_bit,
        "bits_uop_loadWaitStrict": uop.load_wait_strict,
        "bits_uop_lqIdx_flag": request.lq_idx.flag,
        "bits_uop_lqIdx_value": request.lq_idx.value,
        "bits_uop_sqIdx_first_flag": uop.sq_idx.first_flag,
        "bits_uop_sqIdx_second_flag": uop.sq_idx.second_flag,
        "bits_uop_sqIdx_value": uop.sq_idx.value,
        "bits_vaddr": request.vaddr,
        "bits_mask": request.mask,
        "bits_nc": request.nc,
        "bits_specialModeRequest": request.special_mode_request,
        "bits_isvec": request.isvec,
        "bits_alignedType": request.aligned_type,
        "bits_isLoadReplay": request.is_load_replay,
        "bits_handledByMSHR": request.handled_by_mshr,
        "bits_schedIndex": request.sched_index,
        "bits_rep_info_mshr_id": rep.mshr_id,
        "bits_rep_info_data_inv_sq_idx_first_flag": rep.data_inv_sq_idx.first_flag,
        "bits_rep_info_data_inv_sq_idx_second_flag": rep.data_inv_sq_idx.second_flag,
        "bits_rep_info_data_inv_sq_idx_value": rep.data_inv_sq_idx.value,
        "bits_rep_info_addr_inv_sq_idx_first_flag": rep.addr_inv_sq_idx.first_flag,
        "bits_rep_info_addr_inv_sq_idx_second_flag": rep.addr_inv_sq_idx.second_flag,
        "bits_rep_info_addr_inv_sq_idx_value": rep.addr_inv_sq_idx.value,
        "bits_rep_info_last_beat": rep.last_beat,
        "bits_rep_info_need_rep": rep.need_rep,
        "bits_rep_info_tlb_id": rep.tlb_id,
        "bits_rep_info_tlb_full": rep.tlb_full,
        "bits_rep_info_rep_from_unalign_head": rep.rep_from_unalign_head,
    }
    for idx in range(13):
        values[f"bits_rep_info_cause_{idx}"] = 1 if rep.cause == idx else 0
    return {prefix + suffix: value for suffix, value in values.items()}


def _alloc_channel_values(request: AllocRequest) -> dict[str, int]:
    prefix = f"io_alloc_{request.lane}_"
    return {
        prefix + "valid": request.valid,
        prefix + "bits_robIdx_flag": request.rob_idx.flag,
        prefix + "bits_robIdx_value": request.rob_idx.value,
        prefix + "bits_robIdx_isFormer": request.rob_idx.is_former,
        prefix + "bits_lqIdx_flag": request.lq_idx.flag,
        prefix + "bits_lqIdx_value": request.lq_idx.value,
    }


class LoadQueueReplayEnv:
    """Cycle-accurate environment fixture for one native LoadQueueReplay DUT."""

    def __init__(
        self,
        dut: Any,
        backend: XCommClockBackend,
        *,
        checker: LqrEnvironmentChecker | None = None,
    ) -> None:
        self.dut = dut
        self.backend = backend
        self.clock = dut.clock
        self.bound = bind_dut_bundle(dut)
        self.checker = checker or LqrEnvironmentChecker()
        self.ledger = LqrTransactionLedger()

        driver_specs = driver_port_specs()
        self._driver_widths = {spec.port: spec.width for spec in driver_specs}
        self._state: dict[str, int] = {spec.port: 0 for spec in driver_specs}
        self.input_bundle = Bundle.bind(
            dut, flat_schema(driver_specs), path="lqr.driver.inputs"
        )
        self.cycle_driver = LqrCycleDriver(
            self.clock, self.input_bundle, name="lqr_cycle_driver"
        )
        self.reset_driver = LqrResetDriver(
            dut.reset, name="lqr_reset_driver"
        )
        self.monitor = LqrCycleMonitor(dut, self.clock, capacity=256)

        # Toffee coverage collectors require the trigger clock to be the
        # Execution backend's clock object (not the raw DUT pin XData).
        self.coverage_groups = (
            build_reset_coverage_group(dut, backend.clock),
            build_status_coverage_group(dut, backend.clock),
        )
        self.transaction_coverage = instantiate_transaction_groups(capture=True)
        self.coverage_observer = TransactionCoverageObserver(
            self.transaction_coverage, self.ledger
        )

        self.execution = Execution(
            backend,
            drivers=[self.reset_driver, self.cycle_driver],
            monitors=[self.monitor],
            coverage=self.coverage_groups,
        )
        self._started = False
        self._closed = False
        self._cycle = 0
        self.latest_sample: CycleSample | None = None
        self._replay_ready = [1, 1, 1]
        self._offer_ports = tuple(
            spec.port
            for channel in CHANNELS
            if channel.role == "driver"
            and channel.name in (
                "alloc_0", "alloc_1", "alloc_2",
                "enq_0", "enq_1", "enq_2",
            )
            for spec in channel.ports
        )
        self._validate_channel_mapping()

    def _validate_channel_mapping(self) -> None:
        """Fail fast if the transaction mapping and declared channels diverge."""
        enq_ports = {
            spec.port
            for channel in CHANNELS
            if channel.name == "enq_0"
            for spec in channel.ports
        }
        alloc_ports = {
            spec.port
            for channel in CHANNELS
            if channel.name == "alloc_0"
            for spec in channel.ports
        }
        sample_enq = _enq_channel_values(minimal_direct_enq(slot=0))
        if set(sample_enq) != enq_ports:
            missing = sorted(enq_ports - set(sample_enq))
            extra = sorted(set(sample_enq) - enq_ports)
            raise TransactionFieldError(
                f"enq transaction mapping mismatch: missing={missing}, extra={extra}"
            )
        sample_alloc = _alloc_channel_values(minimal_alloc())
        if set(sample_alloc) != alloc_ports:
            missing = sorted(alloc_ports - set(sample_alloc))
            extra = sorted(set(sample_alloc) - alloc_ports)
            raise TransactionFieldError(
                f"alloc transaction mapping mismatch: missing={missing}, extra={extra}"
            )

    # -- lifecycle ---------------------------------------------------------

    async def start(self) -> "LoadQueueReplayEnv":
        if self._started:
            raise RuntimeError("environment is already started")
        if self._closed:
            raise RuntimeError("environment is closed")
        await self.execution.__aenter__()
        self._started = True
        return self

    async def close(self) -> None:
        if self._closed:
            return
        try:
            if self._started:
                await self.execution.__aexit__(None, None, None)
        finally:
            self._started = False
            self._closed = True

    async def __aenter__(self) -> "LoadQueueReplayEnv":
        return await self.start()

    async def __aexit__(self, exc_type, exc, traceback) -> None:
        await self.close()

    # -- raw state helpers (environment internals / env self-checks) --------

    def state(self) -> Mapping[str, int]:
        return MappingProxyType(dict(self._state))

    def set_inputs(self, **values: Any) -> None:
        if not values:
            return
        unknown = sorted(set(values) - set(self._driver_widths))
        if unknown:
            raise KeyError(f"unknown or non-driver DUT input ports: {unknown}")
        updated = dict(self._state)
        for port, value in values.items():
            if isinstance(value, bool):
                value = int(value)
            if not isinstance(value, int):
                raise TypeError(f"value for {port!r} must be int")
            width = self._driver_widths[port]
            if value < 0 or value >= (1 << width):
                raise ValueError(
                    f"value for {port!r} out of range: value={value}, width={width}"
                )
            updated[port] = value
        self._state = updated

    def set_channel(self, channel_name: str, values: Mapping[str, Any]) -> None:
        channel = next(
            (item for item in CHANNELS if item.name == channel_name), None
        )
        if channel is None:
            raise KeyError(f"unknown channel: {channel_name!r}")
        if channel.name in ("clock", "reset"):
            raise ValueError(
                f"channel {channel_name!r} is driven through env.reset()/clock backend"
            )
        if channel.role != "driver":
            raise ValueError(
                f"channel {channel_name!r} is a monitor-owned output channel"
            )
        allowed = {spec.port for spec in channel.ports}
        unknown = sorted(set(values) - allowed)
        if unknown:
            raise KeyError(
                f"ports not owned by channel {channel_name!r}: {unknown}"
            )
        missing = sorted(allowed - set(values))
        if missing:
            raise ValueError(
                f"channel {channel_name!r} mapping missing ports: {missing}"
            )
        self.set_inputs(**values)

    def clear_inputs(self) -> None:
        self._state = {port: 0 for port in self._driver_widths}

    def _clear_offer_channels(self) -> None:
        self.set_inputs(**{port: 0 for port in self._offer_ports})

    # -- stepping ----------------------------------------------------------

    async def _step_once(
        self,
        *,
        enq_requests: Mapping[int, EnqRequest] | None = None,
    ) -> CycleSample:
        await self.cycle_driver.send(self._state)
        transfer = await self.monitor.recv()
        sample = self.checker.observe(transfer.value)
        self.ledger.observe(sample, enq_requests=enq_requests)
        self.coverage_observer.observe(sample)
        self.latest_sample = sample
        self._cycle = sample.cycle + 1
        return sample

    async def step(self, cycles: int = 1) -> CycleSample | None:
        if cycles < 1:
            raise ValueError("step requires cycles >= 1")
        if not self._started:
            raise RuntimeError("environment must be started before stepping")
        last: CycleSample | None = None
        for _ in range(cycles):
            last = await self._step_once()
        return last

    async def reset(self, high_cycles: int = 2, low_cycles: int = 1) -> CycleSample | None:
        if high_cycles < 1:
            raise ValueError("reset high_cycles must be >= 1")
        self._clear_offer_channels()
        self.reset_driver.set_level(1)
        await self.step(high_cycles)
        self.reset_driver.set_level(0)
        if low_cycles < 1:
            return self.latest_sample
        return await self.step(low_cycles)

    # -- transaction API ---------------------------------------------------

    async def drive_cycle(
        self,
        *,
        allocs: Sequence[AllocRequest | Mapping[str, Any]] = (),
        enqs: Sequence[EnqRequest | Mapping[str, Any]] = (),
        ready: Sequence[int] | None = None,
    ) -> CycleOutcome:
        """Offer one cycle of transactions and return sampled outcomes.

        Offers are presented on exactly one rising edge and cleared afterwards,
        so a request is never silently repeated on a later cycle.
        """
        alloc_reqs = tuple(coerce_record(item, AllocRequest) for item in allocs)
        enq_reqs = tuple(coerce_record(item, EnqRequest) for item in enqs)
        alloc_lanes = [item.lane for item in alloc_reqs]
        enq_lanes = [item.lane for item in enq_reqs]
        if len(set(alloc_lanes)) != len(alloc_lanes):
            raise TransactionSequenceError(
                f"duplicate alloc lanes in one cycle: {alloc_lanes}"
            )
        if len(set(enq_lanes)) != len(enq_lanes):
            raise TransactionSequenceError(
                f"duplicate enq lanes in one cycle: {enq_lanes}"
            )
        levels = tuple(self._replay_ready) if ready is None else tuple(ready)
        if len(levels) != 3 or any(level not in (0, 1) for level in levels):
            raise TransactionFieldError(
                f"replay ready must be three 0/1 levels, got {levels!r}"
            )
        self._clear_offer_channels()
        for request in alloc_reqs:
            self.set_inputs(**_alloc_channel_values(request))
        for request in enq_reqs:
            self.set_inputs(**_enq_channel_values(request))
        for lane, level in enumerate(levels):
            self.set_inputs(**{f"io_replay_{lane}_ready": int(level)})
        self._replay_ready = [int(level) for level in levels]
        enq_map = {item.lane: item for item in enq_reqs if item.valid}
        sample = await self._step_once(enq_requests=enq_map)
        self._clear_offer_channels()

        last = self.ledger.last_events
        alloc_events = []
        for request in alloc_reqs:
            event = last["alloc"].get(request.lane)
            if event is None:
                alloc_events.append(
                    AllocEvent(
                        cycle=sample.cycle,
                        lane=request.lane,
                        offered=bool(request.valid),
                        accepted=False,
                        slot=None,
                        uid=Uid.from_ptrs(request.rob_idx, request.lq_idx),
                        request=request,
                    )
                )
            else:
                if event.request is None:
                    event = AllocEvent(
                        cycle=event.cycle,
                        lane=event.lane,
                        offered=event.offered,
                        accepted=event.accepted,
                        slot=event.slot,
                        uid=event.uid,
                        request=request,
                    )
                alloc_events.append(event)
        enq_events = []
        for request in enq_reqs:
            event = last["enq"].get(request.lane)
            if event is None:
                enq_events.append(
                    EnqEvent(
                        cycle=sample.cycle,
                        lane=request.lane,
                        offered=bool(request.valid),
                        accepted=False,
                        slot=request.sched_index,
                        uid=Uid.from_ptrs(request.rob_idx, request.lq_idx),
                        kind="not_offered",
                        request=request,
                    )
                )
            else:
                enq_events.append(event)
        return CycleOutcome(
            cycle=sample.cycle,
            sample=sample,
            alloc_events=tuple(alloc_events),
            enq_events=tuple(enq_events),
            responses=tuple(last["fires"]),
        )

    async def alloc(self, *requests: AllocRequest | Mapping[str, Any]) -> AllocOutcome:
        if not requests:
            raise TransactionFieldError("alloc requires at least one request")
        outcome = await self.drive_cycle(allocs=requests)
        return AllocOutcome(
            cycle=outcome.cycle,
            sample=outcome.sample,
            events=outcome.alloc_events,
            responses=outcome.responses,
        )

    async def offer(self, *requests: EnqRequest | Mapping[str, Any]) -> EnqOutcome:
        if not requests:
            raise TransactionFieldError("offer requires at least one request")
        outcome = await self.drive_cycle(enqs=requests)
        return EnqOutcome(
            cycle=outcome.cycle,
            sample=outcome.sample,
            events=outcome.enq_events,
            responses=outcome.responses,
        )

    async def complete(self, slot: int, *, lane: int = 0) -> EnqOutcome:
        """Send one legal completion feedback (isLoadReplay=1, need_rep=0)."""
        record = self.ledger.slot_record(slot)
        if record.last_enq is None:
            raise TransactionSequenceError(
                f"slot {slot} has no accepted enqueue record to complete"
            )
        base = record.last_enq
        request = EnqRequest(
            lane=lane,
            valid=1,
            sched_index=slot,
            rob_idx=base.rob_idx,
            lq_idx=base.lq_idx,
            is_load_replay=1,
            uop=base.uop,
            vaddr=base.vaddr,
            mask=base.mask,
            nc=base.nc,
            special_mode_request=base.special_mode_request,
            isvec=base.isvec,
            aligned_type=base.aligned_type,
            handled_by_mshr=base.handled_by_mshr,
            rep_info=RepInfo(
                mshr_id=base.rep_info.mshr_id,
                data_inv_sq_idx=base.rep_info.data_inv_sq_idx,
                addr_inv_sq_idx=base.rep_info.addr_inv_sq_idx,
                last_beat=base.rep_info.last_beat,
                need_rep=0,
                cause=None,
                tlb_id=base.rep_info.tlb_id,
                tlb_full=base.rep_info.tlb_full,
                rep_from_unalign_head=base.rep_info.rep_from_unalign_head,
            ),
        )
        return await self.offer(request)

    async def receive(
        self,
        *,
        lane: int | None = None,
        timeout_cycles: int = 8,
        ready: Sequence[int] | None = None,
    ) -> ReplayResponse:
        """Wait for the first replay fire inside a bounded cycle window.

        The first fire is returned without filtering on payload values.  Fires
        on every lane are recorded by the single ledger consumer each cycle.
        """
        if timeout_cycles < 1:
            raise ValueError("timeout_cycles must be >= 1")
        if lane is not None and lane not in (0, 1, 2):
            raise TransactionFieldError(f"lane must be 0..2 or None, got {lane!r}")
        wait_ready = (1, 1, 1) if ready is None else tuple(ready)
        for _ in range(timeout_cycles):
            outcome = await self.drive_cycle(ready=wait_ready)
            fires = sorted(outcome.responses, key=lambda item: item.lane)
            if lane is not None:
                fires = [item for item in fires if item.lane == lane]
            if fires:
                return fires[0]
        raise TransactionTimeoutError(
            f"no replay fire within {timeout_cycles} cycles "
            f"(lane={lane}, ready={wait_ready})"
        )

    async def backpressure(
        self,
        cycles: int = 1,
        lanes: Sequence[int] = (0, 1, 2),
    ) -> CycleOutcome:
        if cycles < 1:
            raise ValueError("backpressure cycles must be >= 1")
        selected = tuple(lanes)
        if len(set(selected)) != len(selected) or any(
            lane not in (0, 1, 2) for lane in selected
        ):
            raise TransactionFieldError(
                f"backpressure lanes must be unique 0..2, got {lanes!r}"
            )
        levels = tuple(0 if lane in selected else 1 for lane in range(3))
        outcome: CycleOutcome | None = None
        for _ in range(cycles):
            outcome = await self.drive_cycle(ready=levels)
        assert outcome is not None
        return outcome

    def set_replay_ready(self, levels: Sequence[int]) -> None:
        """Set the persistent replay ready levels used by later cycles."""
        values = tuple(levels)
        if len(values) != 3 or any(value not in (0, 1) for value in values):
            raise TransactionFieldError(
                f"replay ready must be three 0/1 levels, got {values!r}"
            )
        self._replay_ready = [int(value) for value in values]
        for lane, level in enumerate(self._replay_ready):
            self.set_inputs(**{f"io_replay_{lane}_ready": level})

    def obligations(self) -> dict[str, Any]:
        return self.ledger.summary()

    def expected_replay(self, slot: int) -> dict[str, int]:
        record = self.ledger.slot_record(slot)
        if record.last_enq is None:
            raise TransactionSequenceError(
                f"slot {slot} has no accepted need_rep=1 enqueue record"
            )
        return expected_replay_payload(
            record.last_enq, slot, stored_mshr_id=record.mshr_id
        )

    def check_replay(
        self,
        response: Any,
        *,
        slot: int | None = None,
        expected: Mapping[str, int] | None = None,
    ) -> None:
        if expected is None:
            if slot is None:
                slot = response.replay_queue_idx
            expected = self.expected_replay(slot)
        if slot is None:
            slot = response.replay_queue_idx
        assert_replay_payload(
            response, expected, slot=slot, lane=slot % 3
        )

    async def finish(
        self,
        *,
        observe_cycles: int = 0,
        require_settled: bool = False,
    ) -> Mapping[str, Any]:
        """Advance only the explicitly requested observation window.

        No reset is issued, no response is synthesized and no pending
        obligation is cleared here.  With `require_settled=True` any still
        outstanding ledger entry fails the finish instead of being auto-cleared.
        """
        if observe_cycles:
            await self.step(observe_cycles)
        if require_settled:
            outstanding = self.ledger.outstanding_slots()
            if outstanding:
                raise TransactionSequenceError(
                    f"unsettled ledger obligations at finish: slots={list(outstanding)}"
                )
        summary = self.checker.finish()
        return {
            **summary.as_dict(),
            "ledger": self.ledger.summary(),
            "latest_cycle": self.latest_sample.cycle if self.latest_sample else None,
            "observation_cycles": observe_cycles,
        }

    @property
    def cycle(self) -> int:
        return self._cycle
