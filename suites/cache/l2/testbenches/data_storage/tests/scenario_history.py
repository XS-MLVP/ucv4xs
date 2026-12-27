"""Bounded plans and comparisons shared by the native scenario tests."""

from dataclasses import replace

from suites.cache.l2.testbenches.data_storage.coverage import HoldWindow, ReadWindow as ReadObservation
from suites.cache.l2.testbenches.data_storage.model import SLICE_MASK, TargetEffect
from .test_data_storage_api import _History, _READ_BASIS, _read, _write
from suites.cache.l2.testbenches.data_storage.transactions import ReadResponse, SliceControls


_TARGET_BASIS = (
    "docs/spec/design/data_storage.md P-INGRESS/P-STORAGE/P-HOLD/P-READ "
    "(inferred) and stimulus history"
)
_DFT_BASIS = (
    "docs/spec/design/data_storage.md P-DFT-CLOCK/P-DFT-BYPASS (inferred), "
    "docs/spec/verification/data_storage.md S-DFT-GATE/S-DFT-AUX/S-DFT-BYPASS, "
    "and independent input history"
)


def bank_of(request):
    return request.set_index % 2


def local_address(request):
    return request.way * 512 + request.set_index // 2


def segment_of(slice_index):
    # Physical wrapper order is MSB first. DataStorageModel uses LSB-first
    # logical segment order. The monitor retains the physical slice index.
    return 3 - slice_index % 4


def row(uid, way, set_index, pattern):
    payload = sum(((pattern << 12) | (lane + 1) * 0x51 | (1 << (127 - lane)))
                  << (128 * lane) for lane in range(4))
    return _write(uid, way, set_index, payload)


def update(request, uid, pattern):
    return row(uid, request.way, request.set_index, pattern)


class ScenarioHistory(_History):
    def __init__(self, data_storage_env, model):
        super().__init__(data_storage_env, model)
        self.last = None
        self.previous_request = None
        self.previous_ingress = None
        self.previous_targets = None
        self.last_read_observation = None
        self.controls = {}
        self.suppressed = {}

    def stage(self, controls):
        self.env.controls(controls)
        self.controls[controls.slice_index] = controls

    def compare(self, sample, expected, actual, uid, checkpoint, basis=_TARGET_BASIS):
        self.env.compare_observation(sample, expected, actual, uid=uid,
                                     basis=basis, checkpoint=checkpoint)

    def check_targets(self, interval, uid, *, expected, basis=_TARGET_BASIS,
                      checkpoint="C-STORAGE-COMMIT", command=None, auxiliary_slice=None):
        events = self.env.observe_targets(
            interval, uid, command=command, suppressed=self.suppressed,
            auxiliary_slice=auxiliary_slice,
            auxiliary_previous=interval.before if auxiliary_slice is not None else None,
        )
        for event, before, after, falling in zip(
            events, interval.before.fabric.slices, interval.rising.fabric.slices,
            interval.falling.fabric.slices, strict=True,
        ):
            operation, address, word, mask = expected.get(event.slice, ("blocked", None, None, 0))
            wanted = {
                "operation": operation,
                "latched_address": address if operation in ("read", "write") else before.latched_address,
                "trailing_clock": False,
            }
            actual = {"operation": event.operation, "latched_address": after.latched_address,
                      "trailing_clock": falling.clock}
            if address is not None:
                wanted["address"] = address
                actual["address"] = event.address
            if word is not None:
                wanted["wdata"] = word
                actual["wdata"] = event.wdata & mask
                wanted["committed_word"] = word
                actual["committed_word"] = after.latched_word & mask
                wanted["full_word_transferred"] = True
                actual["full_word_transferred"] = after.latched_word == event.wdata
            elif operation in ("blocked", "clock_only"):
                wanted["latched_word_unchanged"] = True
                actual["latched_word_unchanged"] = after.latched_word == before.latched_word
            self.compare(interval.rising, wanted, actual, f"{uid}/s{event.slice}", checkpoint, basis)
            if (event.operation == "clock_only" and event.ram_hold and event.ingress
                    and event.ingress.write and event.ingress.accepted_banks == 1 << (event.slice // 4)):
                self.suppressed[event.slice] = event
        return events

    def _ordinary_targets(self, request, accepted):
        expected = {}
        effects = [TargetEffect.NO_EDGE] * 4
        for index in range(8):
            signal = self.controls.get(index, SliceControls(index))
            addressed = accepted and bank_of(request) == index // 4
            clock = not signal.auxiliary_clock_bypass and (
                signal.clock_generate_enable or (addressed and not signal.memory_clock_hold)
            )
            operation, address, word, mask = "clock_only", None, None, 0
            if clock and addressed and (not request.write or not signal.hold):
                operation = "write" if request.write else "read"
                address = local_address(request)
                if request.write:
                    word = request.payload >> (128 * segment_of(index)) & SLICE_MASK
                    mask = SLICE_MASK
                effects[segment_of(index)] = TargetEffect.ACCESS
            elif addressed and clock:
                effects[segment_of(index)] = TargetEffect.SUPPRESSED
            if clock:
                expected[index] = operation, address, word, mask
        return expected, tuple(effects)

    def _hold(self, observed, current, ingress, uid):
        if self.last is None:
            return
        before, after = observed.before, observed.rising

        def check(bank, sample, request, accepting, holding):
            state = sample.fabric.banks[bank]
            actual = dict(accepting=state.accepting, holding=state.holding,
                          read=state.read, write=state.write)
            expected = dict(accepting=accepting, holding=holding,
                            read=request is not None and not request.write,
                            write=request is not None and request.write)
            if request is not None:
                expected["address"] = local_address(request)
                actual["address"] = state.address
                if request.write:
                    expected["payload"] = request.payload
                    actual["payload"] = sum((state.wdata >> (137 * physical) & SLICE_MASK)
                                            << (128 * segment_of(physical))
                                            for physical in range(4))
            checkpoint = "C-HOLD-PRIORITY" if prior is not None and current is not None else "C-HOLD-LIFETIME"
            self.compare(sample, expected, actual, f"{uid}/bank{bank}", checkpoint)
            return request is not None

        prior = self.previous_request
        for bank in range(2):
            a = prior if prior is not None and bank_of(prior) == bank else None
            b = current if current is not None and bank_of(current) == bank else None
            check(bank, before, b or a, b is not None, a is not None)
            check(bank, after, b, b is not None, b is not None)

        if prior is not None:
            bank = bank_of(prior)
            old, new = before.fabric.banks[bank], after.fabric.banks[bank]
            old_visible = (old.address, old.write, old.read) == (
                local_address(prior), prior.write, not prior.write,
            )
            new_visible = (new.address, new.write, new.read) == (
                local_address(prior), prior.write, not prior.write,
            )
            new_visible_now = False
            if current is not None:
                current_bank = before.fabric.banks[bank_of(current)]
                new_visible_now = (current_bank.address, current_bank.write, current_bank.read) == (
                    local_address(current), current.write, not current.write,
                )
            self.env.sample_coverage(HoldWindow(
                stamp=replace(self.previous_ingress.stamp, cycle=after.cycle, tick=after.tick),
                prior=self.previous_ingress, current=ingress if current is not None else None,
                prior_visible_before=old_visible, prior_visible_after=new_visible,
                current_visible_before=new_visible_now,
            ))

    def _check_read_window(self, planned, observed, origin, targets, checkpoint,
                           diagnostic_response, payload_mask, diagnostic_basis):
        sample = observed.rising
        if diagnostic_response is None:
            response = self._check_window(planned, sample, checkpoint)
        else:
            assert planned.uid is not None
            if type(diagnostic_response) is int:
                diagnostic_response = (diagnostic_response, False)
            response = self.env.check_read_response(
                ReadResponse(planned.uid, planned.epoch, planned.cycle,
                             self.tick_origin + planned.tick, *diagnostic_response),
                basis=diagnostic_basis or (_READ_BASIS + " and independently planned leaf diagnostic accesses"),
                checkpoint=checkpoint, payload_mask=payload_mask,
            )
        if self.previous_ingress is not None:
            previous = self.previous_ingress
            read_events = [event for event in self.previous_targets if event.operation == "read"]
            prior = self.previous_request
            selected_mask = 0 if prior is None else 0xF << (4 * bank_of(prior))
            read_mask = sum(1 << event.slice for event in read_events)
            overtaker = None
            if prior is not None and not prior.write:
                overtaker = next((event for event in targets if event.slice // 4 == bank_of(prior)
                                  and event.operation in ("read", "write")), None)
            observation = ReadObservation(
                stamp=replace(origin.stamp, uid=planned.uid or origin.stamp.uid),
                request=previous if planned.uid is not None else None, producer=previous,
                bank_mask=sample.fabric.response_mask, data=sample.outputs.payload,
                error=sample.outputs.error, read_slices=read_mask,
                blocked_slices=selected_mask & ~read_mask, adjacent_input=origin,
                overtaking_access=overtaker, known_clean_writes=planned.error is False,
            )
            self.env.sample_coverage(observation)
            if response is not None:
                self.last_read_observation = observation
        return response

    async def step(self, request=None, *, read_checkpoint="C-READ-WINDOW",
                   diagnostic=False, diagnostic_response=None, auxiliary_access=None,
                   payload_mask=None, diagnostic_basis=None):
        accepted = request is not None and request.enable and request.valid
        expected, effects = self._ordinary_targets(request, accepted)
        if auxiliary_access is not None:
            effects = tuple(TargetEffect.ACCESS if i == segment_of(auxiliary_access) else effect
                            for i, effect in enumerate(effects))
        plan = self.model.step(*self._edge(), request, diagnostic=diagnostic,
                               target_effects=effects if accepted else None)
        if request is None:
            observed = await self._observe(self.env.advance())
        else:
            observed = await self._observe(self.env.request(request, diagnostic=diagnostic))
            assert (observed.uid, observed.accepted, observed.accepted_bank) == (
                plan.offered_uid, accepted, plan.ingress_bank,
            )
        if self.tick_origin is None:
            self.tick_origin = observed.rising.tick
        uid = request.uid if request is not None else f"idle-{self.cycle}"
        active = request if accepted else None
        ingress = self.env.observe_ingress(uid, observed.rising)
        if observed.before is not None:
            targets = self.check_targets(observed, uid, expected=expected)
            self._hold(observed, active, ingress, uid)
        else:
            assert not accepted and self.last is None
            targets = ()
        previous = self.previous_request
        tags = (
            0 if active is None or active.write else 1 << bank_of(active),
            0 if previous is None or previous.write else 1 << bank_of(previous),
        )
        self.compare(observed.rising, tags, (observed.rising.fabric.pending_read_mask,
                                            observed.rising.fabric.response_mask),
                     uid, "C-READ-WINDOW")
        response = self._check_read_window(
            plan.window, observed, ingress, targets, read_checkpoint,
            diagnostic_response, payload_mask, diagnostic_basis,
        )
        if request is not None:
            hit = [f"s{event.slice}:{event.operation}@{event.address}" for event in targets if event.edge]
            self.events.append(f"{uid} c{self.cycle}/t{observed.rising.tick} "
                               f"ingress={plan.ingress_bank} targets={','.join(hit)}")
        self.last = observed
        self.previous_ingress = ingress
        self.previous_request = active
        self.previous_targets = targets
        return response

    async def initialize(self, *rows):
        for written in rows:
            await self.step(written)
            await self.step()

    async def verify_rows(self, prefix, *rows, checkpoint="C-READ-WINDOW"):
        for index, written in enumerate(rows):
            response = await self.readback(f"{prefix}-{index}", written, checkpoint=checkpoint)
            assert response.payload == written.payload and not response.error
