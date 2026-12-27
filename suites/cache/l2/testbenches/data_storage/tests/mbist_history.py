"""Planned MBIST command and per-target obligations for native leaf diagnostics."""

from dataclasses import dataclass, replace

from suites.cache.l2.testbenches.data_storage.coverage import Capture, MbistCommand as CommandObservation, MbistResult, ResetPhase, ResetWindow, Stamp
from suites.cache.l2.testbenches.data_storage.model import RAW_BITS, TargetEffect
from .scenario_history import ScenarioHistory, bank_of, local_address, segment_of
from suites.cache.l2.testbenches.data_storage.transactions import CycleResult, MbistCommand, SliceControls


_RAW_MASK = (1 << RAW_BITS) - 1
_MBIST_BASIS = (
    "docs/spec/design/data_storage.md P-MBIST-SELECT/P-MBIST-TARGET (inferred), "
    "docs/spec/verification/data_storage.md S-MBIST-*, and independently written raw words"
)
_IDS = range(0x1B, 0x23)
_IDLE = MbistCommand("mbist-idle", False, False, 0, False, False, 0, 0, False, 0)


def command(uid, slice_index, address, *, read=False, write=False, data=0, **options):
    fields = dict(request=True, all_slices=False, array=0x1B + slice_index,
                  read=read, write=write, address=address, read_address=address,
                  byte_enable=True, data=data)
    fields.update(options)
    return MbistCommand(uid, **fields)


def mark_word(index, discriminator):
    return (1 << 136) | (discriminator << 112) | ((index + 1) << 65) | (discriminator << 16) | (index + 0xA1)


def _observation(level):
    return CommandObservation(level.request, level.all_slices, level.array, level.read,
                              level.write, level.address, level.read_address,
                              level.byte_enable, level.data)


@dataclass(frozen=True)
class CaptureObligation:
    index: int
    stamp: Stamp
    old_word: int | None
    actual_target: bool
    mbist: bool


class MbistHistory(ScenarioHistory):
    """Track planned commands, target pulses and subsequent captures separately."""

    def __init__(self, data_storage_env, model):
        super().__init__(data_storage_env, model)
        self.command_level = _IDLE
        self.selected = 0
        self.broadcast = False
        self.arguments = _IDLE
        self.read_offer = None
        self.write_offer = None
        self.last_addresses = {}
        self.clean_raw = {}
        self.captured = {}
        self.pending = {}
        self.last_targets = {}
        self.last_captures = {}
        self.last_capture_samples = {}
        self._ordinary_capture_due = {}
        self.reset_epoch = None

    async def step(self, request=None, **kwargs):
        response = await super().step(request, **kwargs)
        due = self._ordinary_capture_due.pop(self.cycle, ())
        for index in due:
            self.captured.pop(index, None)
        if request is not None and request.enable and request.valid and not request.write:
            # A clean ordinary read establishes the payload, but its captured
            # 137-bit word ceases to be independently known at R+2.
            first = 4 * bank_of(request)
            self._ordinary_capture_due[self.cycle + 2] = range(first, first + 4)
        return response

    @staticmethod
    def _age(cycle, offer):
        if offer is None:
            return 0
        return {0: 3, 1: 1}.get(cycle - offer, 0)

    def _compare_dispatch(self, observed, level):
        sample = observed.rising
        state = sample.fabric
        if level.all_slices or (level.request and level.array in _IDS):
            self.selected = level.array
            self.broadcast = level.all_slices
            if level.read or level.write:
                self.arguments = level
            if level.read:
                self.read_offer = self.cycle
            if level.write:
                self.write_offer = self.cycle
        ren, wen = self._age(self.cycle, self.read_offer), self._age(self.cycle, self.write_offer)
        self.compare(sample, (self.selected, ren, wen),
                     (state.selected_array, state.read_stretch, state.write_stretch), level.uid,
                     "C-MBIST-ACK", _MBIST_BASIS)
        args = self.arguments
        for index, leaf in enumerate(state.slices):
            selected = self.selected == 0x1B + index
            spread = self.broadcast or selected
            expected = (level.request, self.broadcast or not level.request or selected,
                        self.selected & (0x1F if index < 5 else 0x3F),
                        args.address if spread else 0, args.read_address if spread else 0,
                        args.data, args.byte_enable, bool(ren and spread), bool(wen and spread))
            actual = (leaf.acknowledge, leaf.selected, leaf.dispatch_array, leaf.dispatch_address,
                      leaf.dispatch_read_address, leaf.dispatch_data, leaf.dispatch_mask,
                      leaf.dispatch_read, leaf.dispatch_write)
            self.compare(sample, expected, actual, f"{level.uid}/s{index}", "C-MBIST-SELECT", _MBIST_BASIS)
        self.env.check_outputs(sample, basis=_MBIST_BASIS, checkpoint="C-MBIST-ACK",
                               uid=level.uid, mbist_ack=level.request)

    def _raw_at(self, index):
        if index not in self.last_addresses:
            return None
        address = self.last_addresses[index]
        raw = self.model.raw_word(index // 4, address, segment_of(index))
        return raw if raw is not None else self.clean_raw.get((index, address))

    def _finish_due(self, observed, prior, read_starts):
        sample, before = observed.rising, observed.before
        captures = {}
        expected_before = {key[1]: item for key, item in self.pending.items() if key[0] == self.cycle}
        for index, (old, new) in enumerate(zip(before.fabric.slices, sample.fabric.slices, strict=True)):
            item = expected_before.get(index)
            eligible = item is not None
            self.compare(sample, eligible, bool(old.capture_pipe & 1),
                         item.stamp.uid if item else f"idle-capture-{sample.cycle}/s{index}",
                         "C-MBIST-CAPTURE", _MBIST_BASIS)
            if item is None:
                self.compare(sample, old.captured, new.captured, f"stable-capture-{sample.cycle}/s{index}",
                             "C-MBIST-CAPTURE", _MBIST_BASIS)
                continue
            pre_address, planned_word = prior[index]
            assert planned_word is not None, f"{item.stamp.uid}/s{index} has no independent raw history"
            self.compare(before, (pre_address, planned_word), (old.latched_address, old.latched_word),
                         item.stamp.uid, "C-MBIST-CAPTURE", _MBIST_BASIS)
            self.compare(sample, planned_word, new.captured, item.stamp.uid, "C-MBIST-CAPTURE", _MBIST_BASIS)
            stamp = Stamp(sample.epoch, item.stamp.uid, sample.cycle, sample.tick)
            intervening = self.last_targets.get(index)
            event = Capture(stamp, index, item.stamp, True, True, old.latched_word, new.captured,
                            item.mbist, sample.outputs.mbist_ack, item.actual_target, intervening)
            self.env.sample_coverage(event)
            captures[index] = (event, item.old_word)
            self.captured[index] = planned_word
            self.last_captures[index] = event
            self.last_capture_samples[index] = sample
            del self.pending[self.cycle, index]
        selected = self.selected - 0x1B
        wanted = self.captured.get(selected) if self.selected in _IDS else 0
        if wanted is not None:
            event, old_word = captures.get(selected, (None, None))
            waiting_items = tuple(item for item in self.pending.values() if item.index == selected)
            waiting = bool(waiting_items) or selected in read_starts
            stamp = event.stamp if event is not None else Stamp(
                sample.epoch, self.command_level.uid, sample.cycle, sample.tick,
            )
            self.env.check_outputs(sample, basis=_MBIST_BASIS, checkpoint="C-MBIST-WAIT",
                                   uid=stamp.uid, mbist_data=wanted)
            previous_word = old_word if event is not None else (
                before.fabric.slices[selected].captured if waiting and 0 <= selected < 8 else None
            )
            self.env.sample_coverage(MbistResult(stamp, sample.outputs.mbist_ack,
                                                  sample.fabric.selected_array, sample.outputs.mbist_data,
                                                  waiting, previous_word, event))

    async def level(self, level=None, *, target_level=None, targets=None, read_starts=(), ordinary=None,
                    ordinary_known_raw=None):
        """Check one W/R phase using the scenario's predeclared target intervals."""
        if self.last is None:
            await self.step()
        cycle_number, tick = self._edge()
        assert not self._ordinary_capture_due, "drain ordinary captures before MBIST"
        previous = self.command_level
        offered = level if level is not None else previous
        if ordinary is not None and level is not None:
            raise ValueError("stage an overlapping ordinary request while a prior command is held")
        plan = self.model.step(
            cycle_number, tick, ordinary, diagnostic=ordinary is not None and previous.request,
            target_effects=(TargetEffect.NO_EDGE,) * 4 if ordinary is not None and previous.request else None,
        )
        if ordinary is not None:
            observed = await self._observe(self.env.request(ordinary, diagnostic=previous.request))
            assert observed.accepted and observed.accepted_bank == bank_of(ordinary)
        elif level is not None:
            observed = await self._observe(self.env.command(level))
            assert observed.uid == level.uid
        else:
            observed = await self._observe(self.env.advance())
        self.command_level = offered
        raw_pre = {index: (self.last_addresses.get(index), self._raw_at(index))
                   for index in range(8)}
        if ordinary_known_raw is not None:
            for index, (address, value) in ordinary_known_raw.items():
                self.clean_raw[index, address] = value
        expect = targets or {}
        owner = target_level or offered
        uid = ordinary.uid if ordinary is not None and target_level is None else owner.uid
        events = self.check_targets(observed, uid, expected=expect, checkpoint="C-MBIST-MODE",
                                    basis=_MBIST_BASIS,
                                    command=_observation(target_level) if target_level else None)
        self._compare_dispatch(observed, offered)

        sample, pre = observed.rising, observed.before
        for index, leaf in enumerate(pre.fabric.slices):
            self.compare(pre, index in read_starts, leaf.read_start, f"{uid}/s{index}",
                         "C-MBIST-CAPTURE", _MBIST_BASIS)
        self._finish_due(observed, raw_pre, read_starts)

        for index, (operation, address, _, _) in expect.items():
            if operation in ("read", "write"):
                self.last_addresses[index] = address
                self.last_targets[index] = events[index]
            if operation == "write" and target_level is not None:
                self.model.plan_raw_write(owner, bank=index // 4, address=address,
                                          slice_index=segment_of(index), effect=TargetEffect.ACCESS)
        for index in read_starts:
            origin = events[index].stamp
            self.pending[self.cycle + 2, index] = CaptureObligation(
                index, origin, self.captured.get(index), events[index].operation == "read",
                pre.fabric.slices[index].acknowledge,
            )
        self._check_window(plan.window, sample, "C-READ-WINDOW")
        self.last = observed
        self.previous_ingress = self.env.observe_ingress(ordinary.uid if ordinary else uid, sample)
        self.previous_request = ordinary
        self.previous_targets = events
        if level is not None or expect or read_starts:
            self.events.append(f"{uid} c{sample.cycle}/t{sample.tick} ack={sample.outputs.mbist_ack} "
                               f"target={[(i, events[i].operation, events[i].address) for i in expect]} "
                               f"capture-due={[self.cycle + 2, list(read_starts)]}")
        return observed

    def check_mode(self, interval, uid, *, reads=(), writes=(), read_starts=(), write_starts=()):
        """Check source qualification separately from each actual target pulse."""
        pre = interval.before
        for index, leaf in enumerate(pre.fabric.slices):
            self.compare(
                pre,
                (index in reads, index in writes, index in read_starts, index in write_starts),
                (leaf.read_qualified, leaf.write_qualified, leaf.read_start, leaf.write_start),
                f"{uid}/s{index}", "C-MBIST-MODE", _MBIST_BASIS,
            )

    async def ordinary_zero_capture(self, written, uid, *, old_word):
        """With ACK low, replace a selected nonzero capture by a known clean zero."""
        assert written.payload == 0 and not self.command_level.request
        address = local_address(written)
        first = 4 * bank_of(written)
        indexes = tuple(range(first, first + 4))
        selected = self.selected - 0x1B
        assert selected in indexes and old_word != 0
        assert self.captured[selected] == old_word
        self.env.check_outputs(self.last.rising, basis=_MBIST_BASIS, checkpoint="C-MBIST-WAIT",
                               uid=f"{uid}-old", mbist_ack=False, mbist_data=old_word)
        for index in indexes:
            assert self.model.slice_payload(bank_of(written), address, segment_of(index)) == 0
        read = replace(written, uid=uid, write=False)
        # The all-zero extended Hamming word is zero in any bit permutation.
        await self.level(ordinary=read, read_starts=indexes,
                         targets={index: ("read", address, None, 0) for index in indexes},
                         ordinary_known_raw={index: (address, 0) for index in indexes})
        await self.level()
        await self.level()
        self.env.check_outputs(self.last.rising, basis=_MBIST_BASIS, checkpoint="C-MBIST-CAPTURE",
                               uid=f"{uid}-new", mbist_ack=False, mbist_data=0)
        assert not self.pending
        self.events.append(f"{uid} selected s{selected}: ACK low, capture {old_word:#x} -> 0 at R+2")

    def target_plan(self, level, indexes, operation):
        effects = {}
        for index in indexes:
            address = level.read_address & 0xFFF
            data, mask = (level.data, _RAW_MASK) if operation == "write" else (None, 0)
            effects[index] = (operation, address, data, mask)
        return effects

    async def withdraw(self, uid):
        await self.level(MbistCommand(uid, False, False, 0, False, False, 0, 0, False, 0))

    async def single(self, level, indexes, *, blocked=(), hold_request=True):
        """M, target R, direction expiry, R+2 for an isolated diagnostic."""
        operation = "write" if level.write else "read"
        await self.level(level)
        settled = replace(level, uid=f"{level.uid}-hold", read=False, write=False, request=hold_request)
        starts = indexes if level.read else ()
        active = tuple(index for index in indexes if index not in blocked)
        await self.level(settled, target_level=level, targets=self.target_plan(level, active, operation),
                         read_starts=starts)
        await self.level()
        await self.level()
        if hold_request:
            await self.withdraw(f"{level.uid}-withdraw")

    @staticmethod
    def reset_outputs(sample):
        output = sample.outputs
        return output.payload, output.error, output.mbist_ack, output.mbist_data

    async def reset_verify(self, uid, *, cancel=(), after_rising=False,
                           qualified_probe=None, auxiliary_slice=None):
        """Prove cancellation or commitment on the applicable side of reset."""
        basis = (
            "docs/spec/design/data_storage.md P-RESET/P-READ (inferred), "
            "docs/spec/verification/data_storage.md S-RESET-CLEAR/S-RESET-EDGE, "
            "and the pre-reset input ledger"
        )
        prior_epoch = self.last.rising.epoch
        pending_ordinary = bool(cancel)
        pending_mbist = self.command_level.request and not self.pending
        pending_capture = bool(self.pending)
        result = await self._observe(self.env.reset(
            cancel_read_uids=cancel, after_rising=after_rising,
            qualified_probe=qualified_probe, auxiliary_slice=auxiliary_slice,
        ))
        assert result.cancelled_uids == set(cancel)
        assert not self.env.outstanding
        if after_rising:
            plan = self.model.step(*self._edge())
            prior = {index: (self.last_addresses.get(index), self._raw_at(index)) for index in range(8)}
            old_window = CycleResult(rising=result.prior_rising, falling=result.prior_rising,
                                     before=result.before_assertion)
            self._check_window(plan.window, result.prior_rising, "C-READ-WINDOW")
            self._finish_due(old_window, prior, ())
        self.pending.clear()
        self._ordinary_capture_due.clear()

        asserted = self.model.quiet_reset(*self._edge(), cancel_read_uids=cancel)
        released = self.model.step(*self._edge()).window
        self._check_window(asserted, result.asserted.rising, "C-RESET-CLEAR")
        self._check_window(released, result.released.rising, "C-RESET-CLEAR")

        sample = result.assertion
        before = result.before_assertion
        source = result.prior_rising or before
        assert sample.epoch == prior_epoch + 1
        assert bool(sample.fabric.main_clock) == after_rising
        assert sample.tick == source.tick and sample.substep > source.substep
        assert result.asserted.rising.tick > sample.tick
        for snapshot in (sample, result.asserted.rising, result.released.rising):
            self.compare(snapshot, (0, False, False, 0), self.reset_outputs(snapshot), uid,
                         "C-RESET-CLEAR", basis)
            fabric = snapshot.fabric
            self.compare(snapshot, (0, 0, 0, 0, 0),
                         (fabric.pending_read_mask, fabric.response_mask, fabric.selected_array,
                          fabric.read_stretch, fabric.write_stretch), uid, "C-RESET-CLEAR", basis)
            self.compare(snapshot, (False, False), tuple(bank.holding for bank in fabric.banks),
                         uid, "C-RESET-CLEAR", basis)
            for index, target in enumerate(fabric.slices):
                self.compare(snapshot, (0, source.fabric.slices[index].captured),
                             (target.capture_pipe, target.captured), f"{uid}/s{index}",
                             "C-RESET-CLEAR", basis)
        self.env.sample_coverage(ResetWindow(
            Stamp(sample.epoch, uid, sample.cycle, sample.tick, sample.substep),
            ResetPhase.ASSERT_SETTLED, prior_epoch, True, self.reset_outputs(sample),
            before_next_main=not after_rising, ordinary_pending=pending_ordinary,
            mbist_pending=pending_mbist, capture_pending=pending_capture,
        ))
        if after_rising or pending_capture:
            eligibility_sample = before if after_rising else result.asserted.before
            old_qualifies = any(leaf.capture_pipe & 1 for leaf in eligibility_sample.fabric.slices)
            if after_rising or any(leaf.capture_pipe & 1 for leaf in before.fabric.slices):
                assert old_qualifies == after_rising
                self.env.sample_coverage(ResetWindow(
                    Stamp(sample.epoch, uid, sample.cycle, sample.tick, sample.substep),
                    ResetPhase.SAME_TIME_EDGE, prior_epoch, True, self.reset_outputs(sample),
                    old_capture_eligible=old_qualifies,
                ))

        if qualified_probe is not None:
            index = bank_of(qualified_probe) * 4
            origin = self.env.observe_ingress(uid, result.asserted.before)
            assert origin.en and origin.valid
            # Probe the gate using a read-only stimulus under asserted reset.
            self.check_targets(result.asserted, uid, basis=basis, checkpoint="C-RESET-EDGE",
                               expected={i: ("read", local_address(qualified_probe), None, 0)
                                         for i in range(index, index + 4)})
            phase = result.asserted.rising
            self.env.sample_coverage(ResetWindow(
                Stamp(phase.epoch, uid, phase.cycle, phase.tick), ResetPhase.ASSERTED_TARGET,
                prior_epoch, True, self.reset_outputs(phase),
                ordinary_qualification=origin.en and origin.valid,
            ))
        if result.auxiliary:
            aux = result.auxiliary
            edges = self.check_targets(aux, uid, auxiliary_slice=auxiliary_slice,
                                       expected={auxiliary_slice: ("clock_only", None, None, 0)},
                                       basis=basis, checkpoint="C-RESET-EDGE")
            self.env.sample_coverage(ResetWindow(
                edges[auxiliary_slice].stamp, ResetPhase.ASSERTED_TARGET, prior_epoch,
                True, self.reset_outputs(aux.rising), target=edges[auxiliary_slice],
            ))
        if qualified_probe is None:
            self.check_targets(result.asserted, f"{uid}-asserted", expected={},
                               basis=basis, checkpoint="C-RESET-CLEAR")
        self.check_targets(result.released, f"{uid}-released", expected={},
                           basis=basis, checkpoint="C-RESET-CLEAR")
        self.reset_epoch = prior_epoch
        self.last = result.released
        self.previous_ingress = None
        self.previous_request = None
        self.previous_targets = ()
        self.controls.clear()
        self.last_captures.clear()
        self.last_capture_samples.clear()
        self.last_targets.clear()
        self.selected = 0
        self.command_level = self.arguments = _IDLE
        self.broadcast = False
        self.read_offer = self.write_offer = None
        self.events.append(f"{uid} reset low/pre c{before.cycle}/t{before.tick}:{before.substep}, "
                           f"assert {sample.phase} c{sample.cycle}/t{sample.tick}:{sample.substep}, "
                           f"cancelled={cancel}")

    def recovery_evidence(self, *, first_read=None, sample=None, slice_index=None):
        if slice_index is None:
            capture = None
            stamp = first_read.stamp
        else:
            capture = self.last_captures[slice_index]
            stamp = capture.stamp
            sample = self.last_capture_samples[slice_index]
        self.env.sample_coverage(ResetWindow(
            stamp, ResetPhase.RECOVERY, self.reset_epoch, False,
            self.reset_outputs(sample), first_read=first_read, first_capture=capture,
            committed_word_preserved=first_read is not None,
            suppressed_word_unchanged=first_read is not None,
        ))

    async def finish(self):
        assert not self.pending, self.pending
        assert not self.command_level.request
        await super().finish()
