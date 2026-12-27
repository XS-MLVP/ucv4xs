"""Transaction-only interface composed from the driver, monitor and checker."""

import asyncio
from contextlib import asynccontextmanager

from .driver import slice_fields
from suites.cache.l2.testbenches.data_storage.coverage import SliceWindow
from suites.cache.l2.testbenches.data_storage.transactions import (
    CycleResult, MainRequest, MbistCommand, MbistResult, ReadResponse, RequestResult,
    ResetResult, SliceControls, require_bool, require_uid, require_uint,
)


class DataStorageAgent:
    def __init__(self, driver, monitor, checker):
        self.driver = driver
        self.monitor = monitor
        self.checker = checker
        self._operation_lock = asyncio.Lock()
        self._last_cycle = None
        self._last_ingress = None
        self._mbist = None
        self._controls = {}

    def _require_idle_agent(self):
        if self._operation_lock.locked():
            raise RuntimeError("another DataStorage operation is in progress")

    @asynccontextmanager
    async def _operation(self):
        self._require_idle_agent()
        async with self._operation_lock:
            yield

    async def _cycle_result(self, event=None, *, command_uid=None):
        if event is None:
            self.monitor.prepare_edge()
        before = self.monitor.before
        rising = await self.monitor.rising_snapshot()
        if event is not None and event.tick != rising.tick:
            raise AssertionError(
                f"driver event tick {event.tick} does not match rising sample {rising.tick}"
            )
        falling = await self.monitor.falling_snapshot(rising)
        self._last_cycle = CycleResult(rising=rising, falling=falling, before=before)
        self.monitor.record_dispatch(rising, command_uid, before)
        return self._last_cycle

    def _validate_request_domain(self, transaction, diagnostic):
        require_bool("diagnostic", diagnostic)
        if diagnostic:
            return
        if transaction.enable != transaction.valid:
            raise ValueError("mixed ordinary qualification requires diagnostic=True")
        if not transaction.valid:
            return
        if self._mbist is not None and (
            self._mbist.request or self._mbist.all_slices or self._mbist.read or self._mbist.write
        ):
            raise ValueError("ordinary traffic overlapping MBIST requires diagnostic=True")
        if self._controls:
            raise ValueError("ordinary traffic with active DFT controls requires diagnostic=True")

        previous = self._last_ingress
        if previous is not None and previous.rising is self._last_cycle.rising:
            if previous.accepted_bank == transaction.set_index % 2:
                raise ValueError("adjacent same-bank ordinary traffic requires diagnostic=True")

    async def request(self, transaction: MainRequest, *, diagnostic: bool = False) -> RequestResult:
        """Present one ordinary request and return its sampled leaf ingress."""
        async with self._operation():
            return await self._request(transaction, diagnostic=diagnostic)

    async def _request(self, transaction, *, diagnostic):
        expected = self.driver.request_values(transaction)
        self._validate_request_domain(transaction, diagnostic)
        self.checker.offer(transaction.uid)

        event = await self.driver.send(transaction)
        cycle = await self._cycle_result(event)
        self.driver.idle_functional()
        sample = cycle.rising
        stamp = self.monitor.stamp(transaction.uid, sample)
        self.checker.check_inputs(
            transaction.uid, expected, self._sample_fields(sample, expected), stamp,
        )
        ingress = self.monitor.record_ingress(transaction.uid, sample)
        accepted = bool(ingress.accepted_banks)
        bank = None
        if accepted:
            bank = ingress.accepted_banks.bit_length() - 1
            # The write has no leaf ACK. The caller checks target events and
            # readback for any required memory side effects.
            self.checker.accept(transaction.uid, ingress.stamp, response_required=not ingress.write)
        else:
            self.checker.reject(transaction.uid)
        result = RequestResult(
            uid=transaction.uid, accepted=accepted, accepted_bank=bank, diagnostic=diagnostic,
            rising=sample, falling=cycle.falling, before=cycle.before,
        )
        if accepted:
            self._last_ingress = result
        return result

    @staticmethod
    def _sample_fields(sample, fields):
        return {field: sample[field] for field in fields}

    async def write(self, transaction: MainRequest, *, diagnostic: bool = False) -> RequestResult:
        """Require a qualified write and return only the ingress result."""
        self.driver.request_values(transaction)
        if not (transaction.enable and transaction.valid and transaction.write):
            raise ValueError("write requires a qualified ordinary write request")
        result = await self.request(transaction, diagnostic=diagnostic)
        if not result.accepted:
            raise AssertionError(f"write {transaction.uid!r} did not reach ordinary ingress")
        return result

    @staticmethod
    def _validate_read_expectation(payload, error, basis):
        require_uint("expected_payload", payload, 512)
        require_bool("expected_error", error)
        if type(basis) is not str:
            raise TypeError("comparison basis must be a string")
        if not basis.strip():
            raise ValueError("comparison requires an independent basis")

    async def read(
        self, transaction: MainRequest, *, expected_payload: int, expected_error: bool, basis: str
    ) -> ReadResponse:
        """Issue an isolated read and compare its first settled N+1 response."""
        async with self._operation():
            self.driver.request_values(transaction)
            self._validate_read_expectation(expected_payload, expected_error, basis)
            if transaction.write or not (transaction.enable and transaction.valid):
                raise ValueError("read requires a qualified ordinary read request")
            if self.outstanding:
                raise ValueError("isolated read requires no outstanding read obligations")

            request = await self._request(transaction, diagnostic=False)
            if not request.accepted:
                raise AssertionError(f"read {transaction.uid!r} did not reach ordinary ingress")
            await self._cycle_result()
            return self._check_read(
                request.uid, expected_payload=expected_payload, expected_error=expected_error,
                basis=basis, checkpoint="ENV-READ-WINDOW",
            )

    def check_read(
        self, uid: str, *, expected_payload: int, expected_error: bool, basis: str,
        checkpoint: str = "ENV-READ-WINDOW",
    ) -> ReadResponse:
        """Check a read from the latest cycle, including during a pipelined sequence."""
        self._require_idle_agent()
        return self._check_read(
            uid, expected_payload=expected_payload, expected_error=expected_error,
            basis=basis, checkpoint=checkpoint,
        )

    def _check_read(self, uid, *, expected_payload, expected_error, basis, checkpoint):
        self._validate_read_expectation(expected_payload, expected_error, basis)
        stamp = self.checker.pending_stamp(uid)
        expected = ReadResponse(
            uid=uid, epoch=stamp.epoch, cycle=stamp.cycle + 1, tick=stamp.tick + 2,
            payload=expected_payload, error=expected_error,
        )
        return self._compare_read_response(expected, basis, checkpoint)

    def check_read_response(self, expected: ReadResponse, *, basis: str, checkpoint: str,
                            payload_mask: int | None = None):
        """Settle a first-window read; a mask limits only the exact payload comparison."""
        self._require_idle_agent()
        return self._compare_read_response(expected, basis, checkpoint, payload_mask=payload_mask)

    def _compare_read_response(self, expected, basis, checkpoint, *, payload_mask=None):
        self.checker.pending_stamp(expected.uid)
        actual = self.monitor.read_response(expected.uid, self._last_cycle.rising)
        self.checker.complete(
            expected.uid, expected=expected, actual=actual, basis=basis,
            checkpoint=checkpoint, phase="rising-sample", payload_mask=payload_mask,
        )
        return actual

    def compare_observation(self, sample, expected, actual, *, uid, basis, checkpoint):
        """Compare semantic fields decoded from a supplied interval sample."""
        self._require_idle_agent()
        self.checker.check_outputs(
            expected, actual, self.monitor.stamp(uid, sample), basis=basis,
            checkpoint=checkpoint, phase=f"{sample.phase}-sample",
        )

    def observe_targets(self, interval, uid, *, command=None, suppressed=None,
                        auxiliary_slice=None, auxiliary_previous=None):
        """Return and sample actual target transitions for one measured interval."""
        self._require_idle_agent()
        pre, post = interval.before, interval.rising
        if pre is None or pre.fabric is None or post.fabric is None:
            raise ValueError("target observation requires a settled pre and post sample")
        if (post.epoch != pre.epoch or post.tick != pre.tick + 1) and auxiliary_slice is None:
            raise ValueError("main target observation requires adjacent low and rising samples")
        if auxiliary_slice is not None and (pre.tick != post.tick or post.fabric.main_clock
                                            or pre.fabric.main_clock):
            raise ValueError("auxiliary target observation requires one low main-clock interval")
        events = []
        origin = self.monitor.ingress(uid, post)
        for index, (old, new) in enumerate(zip(pre.fabric.slices, post.fabric.slices, strict=True)):
            controls = slice_fields(index)
            values = {field: bool(pre[port]) for port, field in controls.items()}
            before_aux = values["auxiliary_clock"]
            after_aux = next(bool(post[port]) for port, field in controls.items()
                             if field == "auxiliary_clock")
            event = SliceWindow(
                stamp=self.monitor.stamp(uid, post), slice=index,
                edge=not old.clock and new.clock, enabled=old.enabled,
                write=old.write, address=old.address, wdata=old.wdata,
                mbist_ack=old.acknowledge, ingress=origin, command=command,
                ram_hold=values["hold"], suppressed_write=(suppressed or {}).get(index),
                main_edge=auxiliary_slice is None,
                functional_enable=pre.fabric.banks[index // 4].accepting or
                                  (old.acknowledge and (old.read_start or old.write_start)),
                mcp_hold=values["memory_clock_hold"], cgen=values["clock_generate_enable"],
                aux_selected=values["auxiliary_clock_bypass"],
                aux_edge=not before_aux and after_aux,
                aux_selection_at_low=(
                    auxiliary_previous is not None
                    and not auxiliary_previous.fabric.main_clock
                    and not before_aux and index == auxiliary_slice
                ),
                wrapper_bypass=old.bypass, wrapper_bp_clken=old.bypass_clock_enable,
            )
            self.monitor.sample(event)
            events.append(event)
        return tuple(events)

    def sample_coverage(self, observation):
        self._require_idle_agent()
        self.monitor.sample(observation)

    def observe_ingress(self, uid, sample):
        return self.monitor.ingress(uid, sample)

    def check_outputs(self, sample, *, basis, checkpoint, uid=None, **expected):
        """Compare named semantic outputs from one returned rising snapshot."""
        self._require_idle_agent()
        if sample.phase != "rising" or not expected:
            raise ValueError("an output comparison requires a rising sample and expected fields")
        outputs = sample.outputs
        actual = {field: getattr(outputs, field) for field in expected}
        stamp = self.monitor.stamp(uid if uid is not None else f"edge-{sample.cycle}", sample)
        self.checker.check_outputs(expected, actual, stamp, basis=basis, checkpoint=checkpoint)

    async def command(self, transaction: MbistCommand) -> MbistResult:
        """Sample one MBIST input level. The level persists until changed or reset."""
        async with self._operation():
            expected = self.driver.command_values(transaction)
            self.checker.offer(transaction.uid)
            event = await self.driver.command(transaction)
            self._mbist = transaction
            cycle = await self._cycle_result(event, command_uid=transaction.uid)
            sample = cycle.rising
            stamp = self.monitor.stamp(transaction.uid, sample)
            self.checker.check_inputs(
                transaction.uid, expected, self._sample_fields(sample, expected), stamp,
            )
            # This records command-level sampling only. Neither ACK nor a
            # selected output word certifies a target access or fresh capture.
            self.checker.accept(transaction.uid, stamp, response_required=False)
            return MbistResult(
                uid=transaction.uid, rising=sample, falling=cycle.falling, before=cycle.before,
            )

    async def sample_mbist_ack(self, transaction: MbistCommand) -> bool:
        """Return the first settled leaf ACK after command sampling."""
        return (await self.command(transaction)).ack

    def controls(self, transaction: SliceControls) -> None:
        """Stage one slice's controls after a sampled main-clock falling edge."""
        self._require_idle_agent()
        self.driver.control_values(transaction)
        if self._last_cycle is None:
            raise ValueError("controls require a sampled falling edge; call advance first")
        index = transaction.slice_index
        idle = SliceControls(index)
        previous = self._controls.get(index, idle)
        if previous.auxiliary_clock_bypass != transaction.auxiliary_clock_bypass:
            if previous.auxiliary_clock or transaction.auxiliary_clock:
                raise ValueError("auxiliary clock selection requires both sources low")
        self.driver.controls(transaction)
        if transaction == idle:
            self._controls.pop(index, None)
        else:
            self._controls[index] = transaction

    def observed_controls(self, slice_index: int) -> SliceControls:
        """Return one slice's inputs from the latest settled rising sample."""
        self._require_idle_agent()
        fields = slice_fields(slice_index)
        if self._last_cycle is None:
            raise ValueError("no settled cycle has been sampled")
        sample = self._last_cycle.rising
        return SliceControls(
            slice_index, **{field: bool(sample[port]) for port, field in fields.items()},
        )

    async def pulse_auxiliary(self, slice_index, request=None):
        """Issue one auxiliary-only low/high/low pulse through the driver."""
        require_uint("slice_index", slice_index, 3)
        async with self._operation():
            if self._last_cycle is None:
                raise ValueError("auxiliary pulse requires a sampled low main-clock interval")
            control = self._controls.get(slice_index, SliceControls(slice_index))
            if control.auxiliary_clock:
                raise ValueError("auxiliary pulse must begin low")
            if request is not None:
                self.driver.stage_request(request)
            pulse = self._pulse_auxiliary(control)
            if request is not None:
                self.driver.idle_functional()
                self.monitor.settled_low()
            return pulse

    def _pulse_auxiliary(self, controls):
        before = self.monitor.settled_low()
        self.driver.pulse_level(controls, True)
        raised = self.monitor.settled_low()
        self.driver.pulse_level(controls, False)
        lowered = self.monitor.settled_low()
        return CycleResult(rising=raised, falling=lowered, before=before)

    async def advance(self) -> CycleResult:
        """Observe one more cycle with ordinary ingress idle and other levels held."""
        async with self._operation():
            result = await self._cycle_result()
            self.monitor.record_ingress(f"edge-{result.rising.cycle}", result.rising)
            return result

    async def reset(self, *, cancel_read_uids: tuple[str, ...] = (),
                    after_rising=False, qualified_probe=None, auxiliary_slice=None) -> ResetResult:
        """Assert reset with a quiet default and explicit ordered leaf probes."""
        if type(cancel_read_uids) is not tuple:
            raise TypeError("cancel_read_uids must be a tuple of transaction UIDs")
        for uid in cancel_read_uids:
            require_uid(uid)
        cancelled = frozenset(cancel_read_uids)
        if len(cancelled) != len(cancel_read_uids):
            raise ValueError("duplicate read UID in reset cancellation")
        require_bool("after_rising", after_rising)
        if after_rising and cancelled:
            raise ValueError("after-rise reset cannot cancel a read that reaches its window")
        if sum((after_rising, qualified_probe is not None, auxiliary_slice is not None)) > 1:
            raise ValueError("reset probes must be isolated")
        if qualified_probe is not None:
            self.driver.request_values(qualified_probe)
            if not qualified_probe.enable or not qualified_probe.valid or qualified_probe.write:
                raise ValueError("the asserted qualification probe requires a qualified read")
        if auxiliary_slice is not None:
            require_uint("slice_index", auxiliary_slice, 3)
        async with self._operation():
            if cancelled != self.outstanding:
                raise ValueError("reset requires explicit cancellation of all live reads")
            if any(controls.auxiliary_clock for controls in self._controls.values()):
                raise ValueError("quiet reset requires auxiliary clocks low")
            previous = self._last_cycle
            for uid in cancelled:
                origin = self.checker.pending_stamp(uid)
                if (origin.epoch, origin.cycle) != (previous.rising.epoch, previous.rising.cycle):
                    raise ValueError(f"reset cannot cancel read {uid!r} after its response window")
            if previous is None:
                previous = await self._cycle_result()

            before_assertion = self.monitor.settled_low()
            prior_rising = None
            if after_rising:
                prior_rising = await self.monitor.rising_snapshot()
                self.monitor.record_dispatch(prior_rising, None, before_assertion)

            self.driver.set_reset(True)
            if prior_rising is None:
                assertion = self.monitor.settled_low()
            else:
                assertion = self.monitor.settled_high(prior_rising)
                await self.monitor.falling_snapshot(prior_rising, expected_epoch=assertion.epoch)
            for uid in cancelled:
                self.checker.cancel(uid)
            self._mbist = None
            self._controls.clear()
            self._last_ingress = None

            auxiliary = None
            if auxiliary_slice is not None:
                controls = SliceControls(auxiliary_slice, auxiliary_clock_bypass=True)
                self.driver.controls(controls)
                auxiliary = self._pulse_auxiliary(controls)
                self.driver.controls(SliceControls(auxiliary_slice))
            if qualified_probe is not None:
                self.driver.stage_request(qualified_probe)
            asserted = await self._cycle_result()
            if asserted.rising["reset"] != 1 or asserted.rising.epoch != previous.rising.epoch + 1:
                raise AssertionError("reset did not establish a new sampled epoch")

            self.driver.idle_functional()
            self.driver.set_reset(False)
            released = await self._cycle_result()
            if released.rising["reset"] != 0 or released.rising.epoch != asserted.rising.epoch:
                raise AssertionError("reset release did not preserve the new epoch")
            return ResetResult(
                asserted=asserted, released=released, cancelled_uids=cancelled,
                before_assertion=before_assertion, assertion=assertion,
                prior_rising=prior_rising, auxiliary=auxiliary,
            )

    def complete(self, uid, *, expected, actual, basis, checkpoint, phase, slice_index=None):
        """Compare an explicitly decoded response from the latest sampled cycle."""
        self._require_idle_agent()
        self.checker.pending_stamp(uid)
        if actual != self.monitor.read_response(uid, self._last_cycle.rising):
            raise ValueError("actual read must come from the latest settled observation")
        self.checker.complete(
            uid,
            expected=expected,
            actual=actual,
            basis=basis,
            checkpoint=checkpoint,
            phase=phase,
            slice_index=slice_index,
        )

    @property
    def outstanding(self):
        return self.checker.outstanding

    def finish(self):
        self._require_idle_agent()
        self.checker.finish()
