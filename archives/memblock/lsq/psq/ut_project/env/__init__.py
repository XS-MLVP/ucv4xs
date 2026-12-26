"""Environment package for the PhysicalStoreQueue Toffee UT project.

The environment owns the real-DUT port Bundle, the unique channel driver, the
rising-edge sampling monitor, one Toffee Execution, the transaction layer and
the independent snapshot checker.  Tests use environment transaction methods
and never drive or poll physical pins directly.  The Execution is the only
clock advancer; the monitor stream has one consumer task that feeds the checker
and the transaction ledger with the same immutable snapshot used for
comparison and later coverage sampling.
"""

from __future__ import annotations

import asyncio
from typing import Any, Mapping

from toffee.backend import XCommClockBackend
from toffee.execution import Execution
from toffee.triggers import ClockCycles, RisingEdge

from .bundle import (
    CLOCK_OWNER,
    BundleDirectionError,
    BundleOwnershipError,
    BundlePayloadError,
    BundlePortError,
    BundleSample,
    ChannelSample,
    ChannelSpec,
    PhysicalStoreQueueBundle,
    PortSpec,
)
from .driver import ChannelRequest, DriveReceipt, PhysicalStoreQueueDriver
from .monitor import PhysicalStoreQueueMonitor, PhysicalStoreQueueSnapshot

from checker import (
    CheckerContractError,
    CheckerError,
    CheckerIncompleteError,
    PhysicalStoreQueueChecker,
)

from coverage import get_shared_groups
from functional_coverage import FunctionalCoverageSampler

from transactions import (
    DownstreamControl,
    ForwardQueryTxn,
    ForwardStage1Txn,
    OutstandingTransactionError,
    StoreAddressAttrTxn,
    StoreAddressTxn,
    StoreDataTxn,
    SqPtr,
    TransactionBatchReceipt,
    TransactionError,
    TransactionFieldError,
    TransactionLedger,
    TransactionReceipt,
    TransactionSequenceError,
    TransactionTicket,
    TransactionTimeoutError,
    UnalignQueueRequestTxn,
    VsqPointerState,
)


def _observed_input(snapshot: PhysicalStoreQueueSnapshot, channel: str, field: str) -> int:
    value = snapshot.input(channel, field)
    if not value.is_known:
        raise TransactionSequenceError(
            f"sampled input {channel}.{field} is unknown value={value.value} x_mask={value.x_mask}"
        )
    return int(value.value)


def _observed_output(snapshot: PhysicalStoreQueueSnapshot, channel: str, field: str) -> int:
    value = snapshot.output(channel, field)
    if not value.is_known:
        raise TransactionSequenceError(
            f"sampled output {channel}.{field} is unknown value={value.value} x_mask={value.x_mask}"
        )
    return int(value.value)


class PhysicalStoreQueueEnv:
    """Own the real DUT bundle, driver, monitor, Execution, checker and ledger."""

    def __init__(self, dut: Any):
        self.dut = dut
        self.bundle = PhysicalStoreQueueBundle.bind(dut)
        self.bundle.claim_drive(CLOCK_OWNER, ["clock"])
        self.driver = PhysicalStoreQueueDriver(self.bundle, clock=dut.clock)
        self.monitor = PhysicalStoreQueueMonitor(self.bundle, clock=dut.clock)
        self.checker = PhysicalStoreQueueChecker(name="psq_checker")
        self.ledger = TransactionLedger()
        self.backend: XCommClockBackend | None = None
        self.execution: Execution | None = None
        self.functional_coverage: FunctionalCoverageSampler | None = None
        self.last_snapshot: PhysicalStoreQueueSnapshot | None = None
        self._consumer_task: asyncio.Task[Any] | None = None
        self._consumer_error: BaseException | None = None
        self._consumer_error_delivered = False
        self._received = 0
        self._triggered_edges = 0
        self._received_event = asyncio.Event()
        self._started = False
        self._closed = False
        self._channel_defaults: dict[str, dict[str, int]] = {
            channel: {
                field_name: 0
                for field_name in self.bundle.channel_spec(channel).input_fields
            }
            for channel in self.bundle.driver_channels()
        }
        self._channel_payloads: dict[str, dict[str, int]] = {
            channel: dict(payload)
            for channel, payload in self._channel_defaults.items()
        }

    @property
    def started(self) -> bool:
        return self._started

    @property
    def closed(self) -> bool:
        return self._closed

    @property
    def received_snapshots(self) -> int:
        return self._received

    @property
    def cycle(self) -> int:
        """Rising-edge snapshot cycle index (same numbering as checker)."""
        return self._received

    def _require_started(self) -> None:
        if not self._started or self.execution is None:
            raise RuntimeError("environment Execution is not active")

    def _record_channel_state(self, channel: str, payload: Mapping[str, Any]) -> None:
        spec = self.bundle.channel_spec(channel)
        clean: dict[str, int] = {}
        for field_name in spec.input_fields:
            value = payload[field_name]
            if isinstance(value, bool):
                value = int(value)
            clean[field_name] = value
        self._channel_payloads[channel] = clean

    def _initialize_inputs(self) -> None:
        for channel, payload in self._channel_defaults.items():
            self.driver.drive(channel, payload)
            self._channel_payloads[channel] = dict(payload)

    def _compose_payload(
        self, channel: str, overlay: Mapping[str, int] | None = None
    ) -> dict[str, int]:
        if channel not in self._channel_defaults:
            raise TransactionFieldError(
                f"channel {channel}", missing=(), unknown=()
            )
        base = dict(self._channel_defaults[channel])
        if overlay:
            unknown = sorted(set(overlay) - set(base))
            if unknown:
                raise TransactionFieldError(channel, missing=(), unknown=unknown)
            base.update(overlay)
        return base

    def _drive_idle(self, channel: str) -> None:
        payload = dict(self._channel_defaults[channel])
        self.driver.drive(channel, payload)
        self._channel_payloads[channel] = dict(payload)

    def _drive_channels(self, payloads: Mapping[str, Mapping[str, int]]) -> None:
        for channel, payload in payloads.items():
            self.drive(channel, payload)

    async def _consume(self) -> None:
        try:
            while True:
                transfer = await self.monitor.recv()
                snapshot = transfer.value
                self.last_snapshot = snapshot
                self.checker.observe(snapshot)
                self._received += 1
                self.ledger.observe_snapshot(self._received, snapshot)
                if self.functional_coverage is not None:
                    self.functional_coverage.observe(
                        self._received, snapshot, self.ledger
                    )
                self._received_event.set()
        except asyncio.CancelledError:
            raise
        except BaseException as exc:  # pragma: no cover - propagated to caller
            self._consumer_error = exc
            self._received_event.set()
            raise

    def _raise_consumer_error(self) -> None:
        if self._consumer_error is not None:
            self._consumer_error_delivered = True
            raise self._consumer_error

    async def _wait_received(self, target: int) -> None:
        while self._received < target:
            self._raise_consumer_error()
            self._received_event.clear()
            await self._received_event.wait()
        self._raise_consumer_error()

    async def __aenter__(self) -> "PhysicalStoreQueueEnv":
        if self._started:
            raise RuntimeError("environment Execution is already active")
        if self._closed:
            raise RuntimeError("environment is closed")
        self.coverage_groups = get_shared_groups()
        self.functional_coverage = FunctionalCoverageSampler(
            dut_type=type(self.dut).__name__,
            dut_module=type(self.dut).__module__,
        )
        self.backend = XCommClockBackend(self.dut.GetXClock())
        self.execution = Execution(
            self.backend,
            drivers=[self.driver],
            monitors=[self.monitor],
            default_sample=RisingEdge(self.dut.clock),
        )
        await self.execution.__aenter__()
        self._started = True
        try:
            self._initialize_inputs()
            self.bundle.assert_all_owned()
            self._consumer_task = asyncio.create_task(
                self._consume(), name="psq-monitor-consumer"
            )
        except BaseException:
            await self.__aexit__(None, None, None)
            raise
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        errors: list[BaseException] = []
        task = self._consumer_task
        self._consumer_task = None
        if task is not None:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
            except BaseException as task_exc:  # pragma: no cover - consumer failure
                if not (
                    self._consumer_error_delivered
                    and task_exc is self._consumer_error
                ):
                    errors.append(task_exc)
        if (
            self._consumer_error is not None
            and exc is None
            and not self._consumer_error_delivered
        ):
            errors.append(self._consumer_error)
        execution = self.execution
        self.execution = None
        self._started = False
        if execution is not None:
            try:
                await execution.__aexit__(exc_type, exc, traceback)
            except BaseException as exec_exc:  # pragma: no cover - cleanup failure
                errors.append(exec_exc)
        self.finish()
        if exc is None and errors:
            raise errors[0]

    async def wait_cycles(self, cycles: int = 1) -> PhysicalStoreQueueSnapshot | None:
        """Advance the single Execution by rising-edge cycles and wait for snapshots."""
        self._require_started()
        if cycles <= 0:
            raise ValueError("cycles must be positive")
        target = self._triggered_edges + cycles
        self._triggered_edges = target
        await ClockCycles(self.dut.clock, cycles)
        await self._wait_received(target)
        return self.last_snapshot

    async def send(
        self, channel: str, payload: Mapping[str, Any]
    ) -> PhysicalStoreQueueSnapshot | None:
        """Drive a complete channel payload and await the next rising edge."""
        self._require_started()
        await self.driver.send_channel(channel, payload)
        self._record_channel_state(channel, payload)
        target = self._triggered_edges + 1
        self._triggered_edges = target
        await self._wait_received(target)
        return self.last_snapshot

    async def reset(self, cycles: int = 4) -> PhysicalStoreQueueSnapshot | None:
        """Apply active-high reset via the unique driver and advance the Execution."""
        self._require_started()
        self.drive("reset", {"reset": 1})
        await self.wait_cycles(max(1, cycles))
        self.drive("reset", {"reset": 0})
        return await self.wait_cycles(1)

    def drive(self, channel: str, payload: Mapping[str, Any]) -> None:
        self.driver.drive(channel, payload)
        self._record_channel_state(channel, payload)

    def withdraw(self, channel: str) -> None:
        self.driver.withdraw(channel)
        self._channel_payloads[channel] = dict(self._channel_defaults[channel])

    def withdraw_all(self) -> None:
        self.driver.withdraw_all()
        for channel in self._channel_defaults:
            self._channel_payloads[channel] = dict(self._channel_defaults[channel])

    def snapshot_current(
        self, *, tick: int = 0, phase: str = "manual"
    ) -> PhysicalStoreQueueSnapshot:
        return self.monitor.snapshot_current(tick=tick, phase=phase)

    def configure_downstream(self, control: DownstreamControl) -> None:
        """Apply persistent downstream ready/response inputs before the next edge."""
        if not isinstance(control, DownstreamControl):
            raise TypeError(
                f"configure_downstream requires DownstreamControl, got {type(control).__name__}"
            )
        for channel, overlay in control.channel_payloads().items():
            self.drive(channel, self._compose_payload(channel, overlay))

    def set_vsq_pointers(self, state: VsqPointerState) -> None:
        """Apply persistent VSQ pointer inputs before the next rising edge."""
        if not isinstance(state, VsqPointerState):
            raise TypeError(
                f"set_vsq_pointers requires VsqPointerState, got {type(state).__name__}"
            )
        channel = "virtual_store_queue"
        self.drive(channel, self._compose_payload(channel, state.to_payload()))

    def clear_vsq_pointers(self) -> None:
        self._drive_idle("virtual_store_queue")

    def complete_transaction(
        self,
        ticket: int | TransactionTicket,
        *,
        reason: str | None = None,
        payload: Mapping[str, Any] | None = None,
    ) -> None:
        """Settle an accepted transaction as completed at the current cycle."""
        self.ledger.mark_completed(
            ticket, self._received, reason=reason, payload=payload
        )

    def cancel_transaction(
        self,
        ticket: int | TransactionTicket,
        *,
        reason: str = "manual",
    ) -> None:
        """Settle a non-terminal transaction as cancelled at the current cycle."""
        self.ledger.mark_cancelled(ticket, self._received, reason=reason)

    def outstanding_transactions(self) -> tuple[TransactionTicket, ...]:
        return self.ledger.outstanding()

    def transaction_summary(self) -> dict[str, Any]:
        return self.ledger.summary()

    def finish_obligations(self, **kwargs: Any) -> dict[str, Any]:
        allow_outstanding = bool(kwargs.get("allow_outstanding", False))
        status = self.checker.finish(**kwargs)
        pending = self.ledger.outstanding()
        if pending and not allow_outstanding:
            raise OutstandingTransactionError(pending)
        result = dict(status)
        result["transactions"] = self.ledger.summary()
        if self.functional_coverage is not None:
            self.functional_coverage.note_finish(result)
        return result

    def checker_status(self) -> dict[str, Any]:
        return self.checker.status()

    def finish(self) -> None:
        """Release component ownership; the native_dut fixture owns DUT Finish."""
        if self._closed:
            return
        self._closed = True
        self.driver.close()
        self.monitor.release_observation()
        self.bundle.release_drive(CLOCK_OWNER, ["clock"])


    async def offer_store_addr(
        self, *txns: StoreAddressTxn
    ) -> TransactionBatchReceipt:
        """Offer one or both lane STA S1 transactions on the same rising edge."""
        self._require_started()
        if not txns:
            raise TransactionError("offer_store_addr requires at least one transaction")
        validated: list[StoreAddressTxn] = []
        lanes: set[int] = set()
        slots: dict[int, int] = {}
        for txn in txns:
            if not isinstance(txn, StoreAddressTxn):
                raise TypeError(
                    f"offer_store_addr requires StoreAddressTxn, got {type(txn).__name__}"
                )
            if txn.lane in lanes:
                raise TransactionSequenceError(
                    f"duplicate STA lane {txn.lane} in one cycle"
                )
            if txn.sq_idx in slots:
                raise TransactionSequenceError(
                    f"two STA lanes in the same cycle must not write the same sq_idx "
                    f"slot {txn.sq_idx} (lane {slots[txn.sq_idx]} and {txn.lane})"
                )
            lanes.add(txn.lane)
            slots[txn.sq_idx] = txn.lane
            validated.append(txn)

        offered_cycle = self._received + 1
        tickets: list[tuple[StoreAddressTxn, TransactionTicket]] = []
        for txn in validated:
            ticket = self.ledger.create(
                "store_address",
                txn.channel,
                lane=txn.lane,
                attributes={
                    "sq_idx": txn.sq_idx,
                    "vaddr": txn.vaddr,
                    "paddr": txn.paddr,
                    "size": txn.size,
                    "tlb_miss": txn.tlb_miss,
                    "is_last_request": txn.is_last_request,
                    "cross16_effective": txn.cross16_effective,
                },
            )
            self.ledger.mark_offered(ticket, offered_cycle)
            tickets.append((txn, ticket))

        payloads = {
            f"store_addr_{lane}": self._compose_payload(f"store_addr_{lane}")
            for lane in (0, 1)
        }
        for txn, _ticket in tickets:
            payloads[txn.channel] = self._compose_payload(
                txn.channel, txn.to_payload()
            )
        self._drive_channels(payloads)
        snapshot = await self.wait_cycles(1)
        for lane in (0, 1):
            self._drive_idle(f"store_addr_{lane}")

        receipts: list[TransactionReceipt] = []
        for txn, ticket in tickets:
            if _observed_input(snapshot, txn.channel, "valid") != 1:
                self.ledger.mark_cancelled(ticket, self._received, "input_not_sampled")
                raise TransactionSequenceError(
                    f"STA valid on {txn.channel} was not sampled at rising edge"
                )
            self.ledger.mark_accepted(
                ticket, self._received, detail="valid-only input sampled"
            )
            receipts.append(
                TransactionReceipt(
                    ticket=ticket,
                    cycle=self._received,
                    accepted=True,
                    snapshot=snapshot,
                )
            )
        return TransactionBatchReceipt(receipts=tuple(receipts), snapshot=snapshot)

    async def offer_store_data(
        self, *txns: StoreDataTxn
    ) -> TransactionBatchReceipt:
        """Offer one or both lane STD data transactions on the same rising edge."""
        self._require_started()
        if not txns:
            raise TransactionError("offer_store_data requires at least one transaction")
        validated: list[StoreDataTxn] = []
        lanes: set[int] = set()
        slots: dict[int, int] = {}
        for txn in txns:
            if not isinstance(txn, StoreDataTxn):
                raise TypeError(
                    f"offer_store_data requires StoreDataTxn, got {type(txn).__name__}"
                )
            if txn.lane in lanes:
                raise TransactionSequenceError(
                    f"duplicate STD lane {txn.lane} in one cycle"
                )
            if txn.sq_idx in slots:
                raise TransactionSequenceError(
                    f"two STD lanes in the same cycle must not write the same sq_idx "
                    f"slot {txn.sq_idx} (lane {slots[txn.sq_idx]} and {txn.lane})"
                )
            lanes.add(txn.lane)
            slots[txn.sq_idx] = txn.lane
            validated.append(txn)

        offered_cycle = self._received + 1
        tickets: list[tuple[StoreDataTxn, TransactionTicket]] = []
        for txn in validated:
            ticket = self.ledger.create(
                "store_data",
                txn.channel,
                lane=txn.lane,
                attributes={
                    "sq_idx": txn.sq_idx,
                    "fu_op_type": txn.fu_op_type,
                    "data_low64": txn.data & ((1 << 64) - 1),
                },
            )
            self.ledger.mark_offered(ticket, offered_cycle)
            tickets.append((txn, ticket))

        payloads = {
            f"store_data_{lane}": self._compose_payload(f"store_data_{lane}")
            for lane in (0, 1)
        }
        for txn, _ticket in tickets:
            payloads[txn.channel] = self._compose_payload(
                txn.channel, txn.to_payload()
            )
        self._drive_channels(payloads)
        snapshot = await self.wait_cycles(1)
        for lane in (0, 1):
            self._drive_idle(f"store_data_{lane}")

        receipts: list[TransactionReceipt] = []
        for txn, ticket in tickets:
            if _observed_input(snapshot, txn.channel, "valid") != 1:
                self.ledger.mark_cancelled(ticket, self._received, "input_not_sampled")
                raise TransactionSequenceError(
                    f"STD valid on {txn.channel} was not sampled at rising edge"
                )
            self.ledger.mark_accepted(
                ticket, self._received, detail="valid-only input sampled"
            )
            receipts.append(
                TransactionReceipt(
                    ticket=ticket,
                    cycle=self._received,
                    accepted=True,
                    snapshot=snapshot,
                )
            )
        return TransactionBatchReceipt(receipts=tuple(receipts), snapshot=snapshot)


    async def offer_store_same_cycle(
        self, addr: StoreAddressTxn, data: StoreDataTxn
    ) -> TransactionBatchReceipt:
        """Offer one STA S1 and one STD payload on the same rising edge."""
        self._require_started()
        if not isinstance(addr, StoreAddressTxn):
            raise TypeError(
                f"offer_store_same_cycle requires StoreAddressTxn, got {type(addr).__name__}"
            )
        if not isinstance(data, StoreDataTxn):
            raise TypeError(
                f"offer_store_same_cycle requires StoreDataTxn, got {type(data).__name__}"
            )
        offered_cycle = self._received + 1
        addr_ticket = self.ledger.create(
            "store_address",
            addr.channel,
            lane=addr.lane,
            attributes={
                "sq_idx": addr.sq_idx,
                "vaddr": addr.vaddr,
                "paddr": addr.paddr,
                "size": addr.size,
                "tlb_miss": addr.tlb_miss,
                "is_last_request": addr.is_last_request,
                "cross16_effective": addr.cross16_effective,
            },
        )
        self.ledger.mark_offered(addr_ticket, offered_cycle)
        data_ticket = self.ledger.create(
            "store_data",
            data.channel,
            lane=data.lane,
            attributes={
                "sq_idx": data.sq_idx,
                "fu_op_type": data.fu_op_type,
                "data_low64": data.data & ((1 << 64) - 1),
            },
        )
        self.ledger.mark_offered(data_ticket, offered_cycle)
        payloads = {
            "store_addr_0": self._compose_payload("store_addr_0"),
            "store_addr_1": self._compose_payload("store_addr_1"),
            "store_data_0": self._compose_payload("store_data_0"),
            "store_data_1": self._compose_payload("store_data_1"),
        }
        payloads[addr.channel] = self._compose_payload(
            addr.channel, addr.to_payload()
        )
        payloads[data.channel] = self._compose_payload(
            data.channel, data.to_payload()
        )
        self._drive_channels(payloads)
        snapshot = await self.wait_cycles(1)
        for lane in (0, 1):
            self._drive_idle(f"store_addr_{lane}")
            self._drive_idle(f"store_data_{lane}")
        receipts: list[TransactionReceipt] = []
        for txn, ticket, kind in (
            (addr, addr_ticket, "STA"),
            (data, data_ticket, "STD"),
        ):
            if _observed_input(snapshot, txn.channel, "valid") != 1:
                self.ledger.mark_cancelled(ticket, self._received, "input_not_sampled")
                raise TransactionSequenceError(
                    f"{kind} valid on {txn.channel} was not sampled at rising edge"
                )
            self.ledger.mark_accepted(
                ticket, self._received, detail="same-cycle valid-only input sampled"
            )
            receipts.append(
                TransactionReceipt(
                    ticket=ticket,
                    cycle=self._received,
                    accepted=True,
                    snapshot=snapshot,
                )
            )
        return TransactionBatchReceipt(receipts=tuple(receipts), snapshot=snapshot)

    async def offer_store_addr_attr(
        self, *attrs: StoreAddressAttrTxn, require_pairing: bool = True
    ) -> TransactionBatchReceipt:
        """Offer one or both lane STA S2 attribute payloads on the same edge.

        Producer contract: an S2 attribute is effective only for a lane whose
        previous rising edge sampled STA valid with tlbMiss=0.  With
        require_pairing=True (default) an unpaired offer is rejected before
        driving.  Passing require_pairing=False sends an explicit negative
        probe; the ledger records it as offered-not-accepted.
        """
        self._require_started()
        if not attrs:
            raise TransactionError(
                "offer_store_addr_attr requires at least one transaction"
            )
        validated: list[StoreAddressAttrTxn] = []
        lanes: set[int] = set()
        for attr in attrs:
            if not isinstance(attr, StoreAddressAttrTxn):
                raise TypeError(
                    "offer_store_addr_attr requires StoreAddressAttrTxn, "
                    f"got {type(attr).__name__}"
                )
            if attr.lane in lanes:
                raise TransactionSequenceError(
                    f"duplicate STA S2 attr lane {attr.lane} in one cycle"
                )
            lanes.add(attr.lane)
            validated.append(attr)

        pairing: dict[int, tuple[bool, int, int]] = {}
        for attr in validated:
            prev_valid = 0
            prev_tlb = 0
            if self.last_snapshot is not None:
                prev_valid = _observed_input(
                    self.last_snapshot, f"store_addr_{attr.lane}", "valid"
                )
                prev_tlb = _observed_input(
                    self.last_snapshot, f"store_addr_{attr.lane}", "tlbMiss"
                )
            paired = prev_valid == 1 and prev_tlb == 0
            pairing[attr.lane] = (paired, prev_valid, prev_tlb)
            if require_pairing and not paired:
                raise TransactionSequenceError(
                    f"S2 attr lane {attr.lane} requires previous-cycle same-lane STA "
                    f"valid with tlbMiss=0 (PSQ-STAGE-001); previous edge had "
                    f"valid={prev_valid}, tlbMiss={prev_tlb}"
                )

        offered_cycle = self._received + 1
        tickets: list[tuple[StoreAddressAttrTxn, TransactionTicket, bool]] = []
        for attr in validated:
            paired, prev_valid, prev_tlb = pairing[attr.lane]
            ticket = self.ledger.create(
                "store_address_attr",
                attr.channel,
                lane=attr.lane,
                attributes={
                    "nc": attr.nc,
                    "mmio": attr.mmio,
                    "mem_back_type_mm": attr.mem_back_type_mm,
                    "has_exception": attr.has_exception,
                    "is_last_request": attr.is_last_request,
                    "memory_type_candidate": attr.memory_type_candidate,
                    "memory_type_open": attr.memory_type_open,
                    "paired": paired,
                    "previous_sta_valid": prev_valid,
                    "previous_sta_tlb_miss": prev_tlb,
                },
            )
            self.ledger.mark_offered(ticket, offered_cycle)
            tickets.append((attr, ticket, paired))

        payloads = {
            f"store_addr_re_{lane}": self._compose_payload(f"store_addr_re_{lane}")
            for lane in (0, 1)
        }
        for attr, _ticket, _paired in tickets:
            payloads[attr.channel] = self._compose_payload(
                attr.channel, attr.to_payload()
            )
        self._drive_channels(payloads)
        snapshot = await self.wait_cycles(1)
        for lane in (0, 1):
            self._drive_idle(f"store_addr_re_{lane}")

        receipts: list[TransactionReceipt] = []
        for attr, ticket, paired in tickets:
            if paired:
                self.ledger.mark_accepted(
                    ticket,
                    self._received,
                    detail="paired with previous-cycle STA",
                )
                ticket.attributes["effective_attribute_update"] = bool(
                    attr.is_last_request == 1
                )
                receipts.append(
                    TransactionReceipt(
                        ticket=ticket,
                        cycle=self._received,
                        accepted=True,
                        snapshot=snapshot,
                    )
                )
            else:
                ticket.attributes["effective_attribute_update"] = False
                receipts.append(
                    TransactionReceipt(
                        ticket=ticket,
                        cycle=self._received,
                        accepted=False,
                        snapshot=snapshot,
                        reason="unpaired_s2_no_previous_sta",
                    )
                )
        return TransactionBatchReceipt(receipts=tuple(receipts), snapshot=snapshot)


    async def offer_forward_query(
        self, *queries: ForwardQueryTxn
    ) -> TransactionBatchReceipt:
        """Offer one or more lane forward S0 queries on the same rising edge."""
        self._require_started()
        if not queries:
            raise TransactionError(
                "offer_forward_query requires at least one transaction"
            )
        validated: list[ForwardQueryTxn] = []
        lanes: set[int] = set()
        for query in queries:
            if not isinstance(query, ForwardQueryTxn):
                raise TypeError(
                    "offer_forward_query requires ForwardQueryTxn, "
                    f"got {type(query).__name__}"
                )
            if query.lane in lanes:
                raise TransactionSequenceError(
                    f"duplicate forward query lane {query.lane} in one cycle"
                )
            lanes.add(query.lane)
            validated.append(query)

        offered_cycle = self._received + 1
        tickets: list[tuple[ForwardQueryTxn, TransactionTicket]] = []
        for query in validated:
            ticket = self.ledger.create(
                "forward_query",
                query.channel,
                lane=query.lane,
                attributes={
                    "vaddr": query.vaddr,
                    "sq_idx": query.sq_idx.value,
                    "size": query.size,
                    "load_wait_bit": query.load_wait_bit,
                    "load_wait_strict": query.load_wait_strict,
                    "wait_sq_idx": query.wait_sq_idx.value,
                },
            )
            self.ledger.mark_offered(ticket, offered_cycle)
            tickets.append((query, ticket))

        payloads = {
            f"forward_{lane}": self._compose_payload(f"forward_{lane}")
            for lane in (0, 1, 2)
        }
        for query, _ticket in tickets:
            payloads[query.channel] = self._compose_payload(
                query.channel, query.to_payload()
            )
        self._drive_channels(payloads)
        snapshot = await self.wait_cycles(1)
        for lane in (0, 1, 2):
            self._drive_idle(f"forward_{lane}")

        receipts: list[TransactionReceipt] = []
        for query, ticket in tickets:
            if _observed_input(snapshot, query.channel, "s0Req_valid") != 1:
                self.ledger.mark_cancelled(ticket, self._received, "input_not_sampled")
                raise TransactionSequenceError(
                    f"forward s0Req_valid on {query.channel} was not sampled"
                )
            self.ledger.mark_accepted(
                ticket,
                self._received,
                detail="valid-only s0Req sampled; response due at cycle "
                f"{self._received + 2}",
            )
            receipts.append(
                TransactionReceipt(
                    ticket=ticket,
                    cycle=self._received,
                    accepted=True,
                    snapshot=snapshot,
                )
            )
        return TransactionBatchReceipt(receipts=tuple(receipts), snapshot=snapshot)

    async def offer_forward_stage1(
        self, *stages: ForwardStage1Txn, require_pairing: bool = True
    ) -> TransactionBatchReceipt:
        """Offer forward S1 paddr/kill for queries launched on the previous edge.

        The producer contract pairs S1 at T+1 with the same lane's S0 query at
        T (PSQ-FORWARD-001).  With require_pairing=True an unpaired S1 is
        rejected before driving; require_pairing=False sends a negative probe
        recorded as offered-not-accepted.  kill=1 cancels the paired query
        ticket in the ledger; the response is due two cycles after S0.
        """
        self._require_started()
        if not stages:
            raise TransactionError(
                "offer_forward_stage1 requires at least one transaction"
            )
        validated: list[ForwardStage1Txn] = []
        lanes: set[int] = set()
        for stage in stages:
            if not isinstance(stage, ForwardStage1Txn):
                raise TypeError(
                    "offer_forward_stage1 requires ForwardStage1Txn, "
                    f"got {type(stage).__name__}"
                )
            if stage.lane in lanes:
                raise TransactionSequenceError(
                    f"duplicate forward S1 lane {stage.lane} in one cycle"
                )
            lanes.add(stage.lane)
            validated.append(stage)

        pairing: dict[int, bool] = {}
        for stage in validated:
            prev_s0 = 0
            if self.last_snapshot is not None:
                prev_s0 = _observed_input(
                    self.last_snapshot, f"forward_{stage.lane}", "s0Req_valid"
                )
            paired = prev_s0 == 1
            pairing[stage.lane] = paired
            if require_pairing and not paired:
                raise TransactionSequenceError(
                    f"forward S1 lane {stage.lane} requires previous-cycle same-lane "
                    f"s0Req_valid=1 (PSQ-FORWARD-001); previous edge had "
                    f"s0Req_valid={prev_s0}"
                )

        previous_cycle = self._received
        offered_cycle = self._received + 1
        tickets: list[tuple[ForwardStage1Txn, TransactionTicket, bool]] = []
        for stage in validated:
            ticket = self.ledger.create(
                "forward_stage1",
                stage.channel,
                lane=stage.lane,
                attributes={
                    "paddr": stage.paddr,
                    "kill": stage.kill,
                    "paired": pairing[stage.lane],
                },
            )
            self.ledger.mark_offered(ticket, offered_cycle)
            tickets.append((stage, ticket, pairing[stage.lane]))

        payloads = {
            f"forward_{lane}": self._compose_payload(f"forward_{lane}")
            for lane in (0, 1, 2)
        }
        for stage, _ticket, _paired in tickets:
            payloads[stage.channel] = self._compose_payload(
                stage.channel, stage.to_payload()
            )
        self._drive_channels(payloads)
        snapshot = await self.wait_cycles(1)
        for lane in (0, 1, 2):
            self._drive_idle(f"forward_{lane}")

        receipts: list[TransactionReceipt] = []
        for stage, ticket, paired in tickets:
            if not paired:
                ticket.attributes["effective"] = False
                receipts.append(
                    TransactionReceipt(
                        ticket=ticket,
                        cycle=self._received,
                        accepted=False,
                        snapshot=snapshot,
                        reason="unpaired_forward_stage1",
                    )
                )
                continue
            self.ledger.mark_accepted(
                ticket, self._received, detail="paired with previous-cycle s0Req"
            )
            self.ledger.mark_completed(
                ticket, self._received, reason="forward_stage1_sampled"
            )
            if stage.kill == 1:
                for record in self.ledger.tickets():
                    if (
                        record.kind == "forward_query"
                        and record.lane == stage.lane
                        and record.accepted_cycle == previous_cycle
                        and record.outstanding
                    ):
                        self.ledger.mark_cancelled(
                            record, self._received, "s1Kill"
                        )
            receipts.append(
                TransactionReceipt(
                    ticket=ticket,
                    cycle=self._received,
                    accepted=True,
                    snapshot=snapshot,
                )
            )
        return TransactionBatchReceipt(receipts=tuple(receipts), snapshot=snapshot)

    async def offer_unalign_queue_req(
        self,
        *txns: UnalignQueueRequestTxn,
        wait_for_ready: bool = True,
        max_wait_cycles: int = 64,
    ) -> TransactionBatchReceipt:
        """Offer one or both lane UnalignQueue requests (Decoupled input).

        offered is recorded at the first driven edge.  accepted is recorded
        only on a rising edge where valid&&ready (output ready sampled 1).  If
        wait_for_ready is True the request payload/valid is held stable until
        accepted or TransactionTimeoutError after max_wait_cycles.  If
        wait_for_ready is False exactly one cycle is offered and rejected lanes
        remain offered-not-accepted/outstanding for caller settlement.
        """
        self._require_started()
        if not txns:
            raise TransactionError(
                "offer_unalign_queue_req requires at least one transaction"
            )
        validated: list[UnalignQueueRequestTxn] = []
        lanes: set[int] = set()
        ptrs: dict[tuple[int, int, int], int] = {}
        for txn in txns:
            if not isinstance(txn, UnalignQueueRequestTxn):
                raise TypeError(
                    "offer_unalign_queue_req requires UnalignQueueRequestTxn, "
                    f"got {type(txn).__name__}"
                )
            if txn.lane in lanes:
                raise TransactionSequenceError(
                    f"duplicate unalignQueueReq lane {txn.lane} in one cycle"
                )
            key = (
                txn.sq_idx.first_flag,
                txn.sq_idx.second_flag,
                txn.sq_idx.value,
            )
            if key in ptrs:
                raise TransactionSequenceError(
                    f"two unalignQueueReq lanes in one cycle target the same sqIdx "
                    f"pointer (lanes {ptrs[key]} and {txn.lane})"
                )
            lanes.add(txn.lane)
            ptrs[key] = txn.lane
            validated.append(txn)
        if max_wait_cycles < 1:
            raise ValueError("max_wait_cycles must be positive")

        offered_cycle = self._received + 1
        tickets: list[tuple[UnalignQueueRequestTxn, TransactionTicket]] = []
        for txn in validated:
            ticket = self.ledger.create(
                "unalign_queue_req",
                txn.channel,
                lane=txn.lane,
                attributes={
                    "sq_idx": txn.sq_idx.to_fields("sqIdx"),
                    "paddr": txn.paddr,
                },
            )
            self.ledger.mark_offered(ticket, offered_cycle)
            tickets.append((txn, ticket))

        pending: list[tuple[UnalignQueueRequestTxn, TransactionTicket]] = list(tickets)
        receipts: list[TransactionReceipt] = []
        attempts = max_wait_cycles if wait_for_ready else 1
        timed_out: list[UnalignQueueRequestTxn] = []
        for attempt in range(attempts):
            payloads = {
                f"unalign_queue_req_{lane}": self._compose_payload(
                    f"unalign_queue_req_{lane}"
                )
                for lane in (0, 1)
            }
            for txn, _ticket in pending:
                payloads[txn.channel] = self._compose_payload(
                    txn.channel, txn.to_payload()
                )
            self._drive_channels(payloads)
            snapshot = await self.wait_cycles(1)
            still_pending: list[tuple[UnalignQueueRequestTxn, TransactionTicket]] = []
            for txn, ticket in pending:
                ready = _observed_output(snapshot, txn.channel, "ready")
                valid = _observed_input(snapshot, txn.channel, "valid")
                if valid != 1:
                    self.ledger.mark_cancelled(
                        ticket, self._received, "input_not_sampled"
                    )
                    raise TransactionSequenceError(
                        f"unalignQueueReq valid on {txn.channel} was not sampled"
                    )
                if ready == 1:
                    self.ledger.mark_accepted(
                        ticket,
                        self._received,
                        detail=f"fire on cycle {self._received}",
                    )
                    receipts.append(
                        TransactionReceipt(
                            ticket=ticket,
                            cycle=self._received,
                            accepted=True,
                            snapshot=snapshot,
                        )
                    )
                elif wait_for_ready and attempt + 1 < attempts:
                    still_pending.append((txn, ticket))
                else:
                    if wait_for_ready:
                        timed_out.append(txn)
                    receipts.append(
                        TransactionReceipt(
                            ticket=ticket,
                            cycle=self._received,
                            accepted=False,
                            snapshot=snapshot,
                            reason="ready=0",
                        )
                    )
            pending = still_pending
            if not pending:
                break

        for lane in (0, 1):
            self._drive_idle(f"unalign_queue_req_{lane}")
        if wait_for_ready and timed_out:
            raise TransactionTimeoutError(
                f"unalignQueueReq not accepted within {attempts} cycles for lanes "
                f"{[txn.lane for txn in timed_out]}"
            )
        ordered = {id(item[1]): item for item in tickets}
        receipt_map = {id(r.ticket): r for r in receipts}
        ordered_receipts = tuple(receipt_map[id(t)] for _txn, t in tickets)
        return TransactionBatchReceipt(receipts=ordered_receipts, snapshot=snapshot)


__all__ = [
    "CLOCK_OWNER",
    "BundleDirectionError",
    "BundleOwnershipError",
    "BundlePayloadError",
    "BundlePortError",
    "BundleSample",
    "ChannelRequest",
    "ChannelSample",
    "ChannelSpec",
    "CheckerContractError",
    "CheckerError",
    "CheckerIncompleteError",
    "DownstreamControl",
    "DriveReceipt",
    "ForwardQueryTxn",
    "ForwardStage1Txn",
    "OutstandingTransactionError",
    "PhysicalStoreQueueBundle",
    "PhysicalStoreQueueChecker",
    "PhysicalStoreQueueDriver",
    "PhysicalStoreQueueEnv",
    "PhysicalStoreQueueMonitor",
    "PhysicalStoreQueueSnapshot",
    "PortSpec",
    "SqPtr",
    "StoreAddressAttrTxn",
    "StoreAddressTxn",
    "StoreDataTxn",
    "TransactionBatchReceipt",
    "TransactionError",
    "TransactionFieldError",
    "TransactionLedger",
    "TransactionReceipt",
    "TransactionSequenceError",
    "TransactionTicket",
    "TransactionTimeoutError",
    "UnalignQueueRequestTxn",
    "VsqPointerState",
]
