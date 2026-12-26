"""Independent contract-ledger model and stimulus helpers for VirtualLoadQueue scenarios.

The model consumes only immutable rising-edge monitor snapshots (observed
inputs), never DUT internals or driver logs.  It derives the expected output
level from the contract in VirtualLoadQueue/design__virtual-load-queue.md:
two-phase completed-prefix release, mod-120 absolute serial pointer mapping,
WB completion gating, and N..N+3 redirect recovery.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple

from env import (
    LQ_SLOT_COUNT,
    build_dispatch_request,
    build_redirect_request,
    build_writeback_request,
    reset_baseline_expected_outputs,
)

DISPATCH_WIDTH = 8
WRITEBACK_WIDTH = 3
COMMIT_WIDTH = 8

ENQ_FIELDS = (
    "valid",
    "rob_flag",
    "rob_value",
    "is_former",
    "lq_flag",
    "lq_value",
    "num_ls_elem",
)
LDIN_FIELDS = ("valid", "lq_idx_value", "update_addr_valid", "need_rep")
REDIRECT_FIELDS_Q = ("valid", "level", "rob_flag", "rob_value", "is_former")


class StimulusError(ValueError):
    """Stimulus violates the documented legal input domain."""


def ptr_of(serial: int) -> Tuple[int, int]:
    """Absolute stream serial -> (flag, value) with flag=(serial//120)%2."""
    serial = int(serial)
    return (serial // LQ_SLOT_COUNT) % 2, serial % LQ_SLOT_COUNT


def _need_flush(slot_flag, slot_value, slot_former, redirect) -> bool:
    valid, level, red_flag, red_value, red_former = redirect
    if not valid:
        return False
    same = slot_flag == red_flag and slot_value == red_value
    same_former = same and slot_former == red_former
    circular_younger = bool(slot_flag ^ red_flag ^ int(slot_value > red_value))
    former_targets_latter = same and (not slot_former) and bool(red_former)
    return (bool(level) and same_former) or circular_younger or former_targets_latter


@dataclass
class Slot:
    uid: int
    serial: int
    rob_flag: int
    rob_value: int
    rob_former: int
    completed: bool = False


@dataclass
class Transition:
    expected: Dict[str, int]
    allocated_uids: Tuple[int, ...]
    allocated_serials: Tuple[int, ...]
    cancelled_uids: Tuple[int, ...]
    cancelled_serials: Tuple[int, ...]
    released_uids: Tuple[int, ...]
    released_serials: Tuple[int, ...]
    published_uids: Tuple[int, ...]
    published_serials: Tuple[int, ...]
    completed_targets: Tuple[int, ...]


class VLQLedgerModel:
    """Cycle-stepped independent ledger for the VirtualLoadQueue contract."""

    def __init__(self) -> None:
        self.abs_enq = 0
        self.abs_deq = 0
        self.slots: Dict[int, Slot] = {}
        self.prepared = 0
        self._prepared_slots: List[Tuple[int, int]] = []
        self.last_cycle_redirect = False
        self.last_last_cycle_redirect = False
        self.redirect_cancel_count = 0
        self.last_need_cancel_count = 0
        self.last_enq_cancel = 0
        self.redirect_out_flag = 0
        self.redirect_out_value = 0
        self._next_uid = 0
        self.allocated_streams = 0
        self.released_streams = 0
        self.cancelled_streams = 0
        self.cancelled_dispatch_streams = 0
        self._last_pre_stall = 0

    def live_count(self) -> int:
        return len(self.slots)

    def live_serials(self) -> List[int]:
        return sorted(slot.serial for slot in self.slots.values())

    def is_settled(self) -> bool:
        return (
            not self.slots
            and self.prepared == 0
            and not self._prepared_slots
            and self.abs_deq == self.abs_enq
            and not self.last_cycle_redirect
            and not self.last_last_cycle_redirect
        )

    def slot_for_serial(self, serial: int) -> Optional[Slot]:
        slot = self.slots.get(int(serial) % LQ_SLOT_COUNT)
        if slot is not None and slot.serial == serial:
            return slot
        return None

    def validate_dispatch_request(self, request: Sequence[Dict[str, int]]) -> None:
        """Stateless-plus-history legality check before driving the pins."""
        total = sum(int(lane["num_ls_elem"]) for lane in request if lane["valid"])
        if total > LQ_SLOT_COUNT or len(self.slots) + total > LQ_SLOT_COUNT:
            raise StimulusError(
                "dispatch would reserve %d streams on top of %d live slots"
                % (total, len(self.slots))
            )
        cursor = self.abs_enq
        for lane in request:
            if not lane["valid"]:
                continue
            expected_flag, expected_value = ptr_of(cursor)
            if (lane["lq_flag"], lane["lq_value"]) != (
                expected_flag,
                expected_value,
            ):
                raise StimulusError(
                    "dispatch lqIdx (%d,%d) != ledger start (%d,%d)"
                    % (
                        lane["lq_flag"],
                        lane["lq_value"],
                        expected_flag,
                        expected_value,
                    )
                )
            cursor += int(lane["num_ls_elem"])

    def consume(self, snapshot: Any) -> Transition:
        redirect = tuple(int(v) for v in snapshot.redirect)
        enq = [tuple(int(v) for v in lane) for lane in snapshot.enq]
        ldin = [tuple(int(v) for v in lane) for lane in snapshot.ldin]

        pre_abs_enq = self.abs_enq
        pre_abs_deq = self.abs_deq
        pre_prepared = self.prepared
        pre_last_cycle = self.last_cycle_redirect
        pre_last_last = self.last_last_cycle_redirect
        pre_cancel_count = self.redirect_cancel_count
        pre_slots = dict(self.slots)

        if pre_last_cycle:
            for lane in enq:
                if lane[0]:
                    raise StimulusError(
                        "no dispatch is legal on the cycle after a redirect input"
                    )

        cancelled_serials: List[int] = []
        for slot in pre_slots.values():
            if _need_flush(
                slot.rob_flag, slot.rob_value, slot.rob_former, redirect
            ):
                cancelled_serials.append(slot.serial)
        cancelled_set = set(cancelled_serials)

        valid_lanes = [lane for lane in enq if lane[0]]
        enq_advance = sum(lane[6] for lane in valid_lanes)
        enq_cancel_flow = 0
        if redirect[0]:
            for lane in valid_lanes:
                if _need_flush(lane[1], lane[2], lane[3], redirect):
                    enq_cancel_flow += lane[6]

        commit_serials: List[int] = []
        if not pre_slots:
            commit_serials = []
        for index in range(COMMIT_WIDTH):
            serial = pre_abs_deq + index
            if ptr_of(serial) == ptr_of(pre_abs_enq):
                break
            slot = pre_slots.get(serial % LQ_SLOT_COUNT)
            if slot is None or slot.serial != serial:
                break
            if serial in cancelled_set:
                break
            if not slot.completed:
                break
            commit_serials.append(serial)
        commit_count = len(commit_serials)

        new_abs_deq = pre_abs_deq + pre_prepared
        if pre_last_last:
            rewound = pre_abs_enq - pre_cancel_count
            new_abs_enq = max(rewound, new_abs_deq)
        else:
            new_abs_enq = pre_abs_enq + enq_advance

        deq_flag, deq_value = ptr_of(new_abs_deq)
        deq_valid = 1 if pre_prepared > 0 else 0
        deq_bits = pre_prepared if deq_valid else 0
        redirect_valid = 1 if pre_last_last else 0
        if redirect_valid:
            rflag, rvalue = ptr_of(new_abs_enq)
        else:
            rflag, rvalue = 0, 0
        stall = 1 if (redirect[0] or pre_last_cycle or pre_last_last) else 0

        expected = {
            "ld_wb_ptr_flag": deq_flag,
            "ld_wb_ptr_value": deq_value,
            "lq_deq_valid": deq_valid,
            "lq_deq_bits": deq_bits,
            "lq_redirect_valid": redirect_valid,
            "lq_redirect_flag": rflag,
            "lq_redirect_value": rvalue,
            "lq_recover_stall": stall,
        }

        published_slots = list(self._prepared_slots)
        if len(published_slots) != pre_prepared:
            raise AssertionError(
                "prepared batch size %d != prepared count %d"
                % (len(published_slots), pre_prepared)
            )
        published_uids = tuple(uid for uid, _ in published_slots)
        published_serials = tuple(serial for _, serial in published_slots)
        self.released_streams += len(published_uids)

        released_uids: List[int] = []
        released_serials: List[int] = []
        next_prepared_slots: List[Tuple[int, int]] = []
        for serial in commit_serials:
            slot = pre_slots[serial % LQ_SLOT_COUNT]
            released_uids.append(slot.uid)
            released_serials.append(serial)
            next_prepared_slots.append((slot.uid, serial))
            self.slots.pop(serial % LQ_SLOT_COUNT, None)

        cancelled_uids: List[int] = []
        for serial in cancelled_serials:
            slot = pre_slots[serial % LQ_SLOT_COUNT]
            cancelled_uids.append(slot.uid)
            self.slots.pop(serial % LQ_SLOT_COUNT, None)
            self.cancelled_streams += 1

        completed_targets: List[int] = []
        for entry in ldin:
            if not entry[0]:
                continue
            value = entry[1]
            if value >= LQ_SLOT_COUNT:
                raise StimulusError("writeback lq_idx_value out of range: %d" % value)
            slot = pre_slots.get(value)
            if slot is None:
                raise StimulusError("writeback targets unallocated slot %d" % value)
            if slot.completed:
                raise StimulusError(
                    "writeback targets already completed slot %d" % value
                )
            if not entry[3] and entry[2]:
                completed_targets.append(slot.serial)
                live = self.slots.get(value)
                if live is not None and live.uid == slot.uid:
                    live.completed = True

        allocated_uids: List[int] = []
        allocated_serials: List[int] = []
        cursor = pre_abs_enq
        for lane in enq:
            if not lane[0]:
                continue
            valid, rob_flag, rob_value, is_former, lq_flag, lq_value, num = lane
            expected_flag, expected_value = ptr_of(cursor)
            if (lq_flag, lq_value) != (expected_flag, expected_value):
                raise StimulusError(
                    "dispatch lqIdx (%d,%d) != ledger start (%d,%d)"
                    % (lq_flag, lq_value, expected_flag, expected_value)
                )
            cancelled_lane = redirect[0] and _need_flush(
                rob_flag, rob_value, is_former, redirect
            )
            if not cancelled_lane:
                for offset in range(num):
                    serial = cursor + offset
                    phys = serial % LQ_SLOT_COUNT
                    if phys in self.slots:
                        raise StimulusError(
                            "dispatch overlaps live physical slot %d" % phys
                        )
                    slot = Slot(
                        uid=self._next_uid,
                        serial=serial,
                        rob_flag=rob_flag,
                        rob_value=rob_value,
                        rob_former=is_former,
                        completed=False,
                    )
                    self._next_uid += 1
                    self.slots[phys] = slot
                    allocated_uids.append(slot.uid)
                    allocated_serials.append(serial)
                    self.allocated_streams += 1
            cursor += num

        if pre_last_cycle:
            self.redirect_cancel_count = (
                self.last_need_cancel_count + self.last_enq_cancel
            )
        self.last_need_cancel_count = len(cancelled_serials)
        self.last_enq_cancel = enq_cancel_flow
        self.cancelled_dispatch_streams += enq_cancel_flow
        if pre_last_last:
            self.redirect_out_flag, self.redirect_out_value = ptr_of(new_abs_enq)
        self.last_last_cycle_redirect = pre_last_cycle
        self.last_cycle_redirect = bool(redirect[0])
        self.abs_deq = new_abs_deq
        self.abs_enq = new_abs_enq
        self.prepared = commit_count
        self._prepared_slots = next_prepared_slots
        self._last_pre_stall = stall

        return Transition(
            expected=expected,
            allocated_uids=tuple(allocated_uids),
            allocated_serials=tuple(allocated_serials),
            cancelled_uids=tuple(cancelled_uids),
            cancelled_serials=tuple(cancelled_serials),
            released_uids=tuple(released_uids),
            released_serials=tuple(released_serials),
            published_uids=published_uids,
            published_serials=published_serials,
            completed_targets=tuple(completed_targets),
        )


class VLQScenario:
    """Real-DUT scenario driver that checks every edge against VLQLedgerModel."""

    def __init__(self, env: Any) -> None:
        self.env = env
        self.model = VLQLedgerModel()
        self.release_events: List[int] = []
        self.redirect_events: List[Tuple[int, int]] = []
        self.checked_edges = 0
        self.last_actual: Optional[Dict[str, int]] = None
        self._prev_stall = 0
        baseline = {
            "ld_wb_ptr_flag": 0,
            "ld_wb_ptr_value": 0,
            "lq_deq_valid": 0,
            "lq_deq_bits": 0,
            "lq_redirect_valid": 0,
            "lq_redirect_flag": 0,
            "lq_redirect_value": 0,
            "lq_recover_stall": 0,
        }
        # Monitor snapshots show registered outputs before this edge's update,
        # i.e. the outputs produced by the previous accepted edge.
        self._pending_expected = dict(baseline)

    def _baseline_outputs(self) -> Dict[str, int]:
        return {
            "ld_wb_ptr_flag": 0,
            "ld_wb_ptr_value": 0,
            "lq_deq_valid": 0,
            "lq_deq_bits": 0,
            "lq_redirect_valid": 0,
            "lq_redirect_flag": 0,
            "lq_redirect_value": 0,
            "lq_recover_stall": 0,
        }

    async def reset_mid_scenario(self, *, cycles: int = 6, settle_cycles: int = 3):
        """Hold reset with idle inputs, cancel old obligations and reset the ledger."""
        old_len = len(self.env.snapshots)
        obligations = self.env.checker.obligations
        for uid in sorted(obligations.outstanding(), key=repr):
            obligations.cancel(uid)
        snapshot = await self.env.reset(cycles=cycles, settle_cycles=settle_cycles)
        new_snapshots = list(self.env.snapshots)[old_len:]
        reset_edges = [edge for edge in new_snapshots if edge.reset == 1]
        if len(reset_edges) < cycles:
            raise AssertionError(
                "reset accepted %d edges, expected at least %d"
                % (len(reset_edges), cycles)
            )
        for edge in reset_edges:
            if edge.enq_valid_mask or edge.ldin_valid_mask or edge.redirect[0]:
                raise AssertionError("reset edges must keep all valid inputs idle")
        last_reset_index = max(
            index for index, edge in enumerate(new_snapshots) if edge.reset == 1
        )
        post_reset = new_snapshots[last_reset_index + 1 :]
        baseline = self._baseline_outputs()
        self.env.checker.check_outputs(baseline, snapshot.raw_output_dict())
        self.checked_edges += 1
        next_uid = self.model._next_uid
        self.model = VLQLedgerModel()
        self.model._next_uid = next_uid
        self._pending_expected = dict(baseline)
        self._prev_stall = 0
        self.last_actual = snapshot.raw_output_dict()
        return new_snapshots, post_reset

    async def start(self) -> "VLQScenario":
        snapshot = await self.env.reset(cycles=6, settle_cycles=1)
        baseline = {
            "ld_wb_ptr_flag": 0,
            "ld_wb_ptr_value": 0,
            "lq_deq_valid": 0,
            "lq_deq_bits": 0,
            "lq_redirect_valid": 0,
            "lq_redirect_flag": 0,
            "lq_redirect_value": 0,
            "lq_recover_stall": 0,
        }
        self.env.checker.check_outputs(baseline, snapshot.raw_output_dict())
        self.checked_edges += 1
        self.last_actual = snapshot.raw_output_dict()
        self._prev_stall = 0
        self._pending_expected = dict(baseline)
        return self

    def _check_emitted_inputs(self, snapshot, dispatch, writeback, redirect):
        for index in range(DISPATCH_WIDTH):
            lane = snapshot.enq[index]
            req = dispatch[index] if dispatch is not None else None
            if req is None:
                if lane[0] != 0:
                    raise AssertionError(
                        "idle dispatch driver still shows valid at lane %d" % index
                    )
                continue
            if lane[0] != req["valid"]:
                raise AssertionError("dispatch lane %d valid mismatch" % index)
            if req["valid"]:
                expected = tuple(int(req[name]) for name in ENQ_FIELDS)
                if tuple(lane) != expected:
                    raise AssertionError(
                        "dispatch lane %d emitted %r != %r"
                        % (index, tuple(lane), expected)
                    )
        for index in range(WRITEBACK_WIDTH):
            entry = snapshot.ldin[index]
            req = writeback[index] if writeback is not None else None
            if req is None:
                if entry[0] != 0:
                    raise AssertionError(
                        "idle writeback driver shows valid at entry %d" % index
                    )
                continue
            if entry[0] != req["valid"]:
                raise AssertionError("writeback entry %d valid mismatch" % index)
            if req["valid"]:
                expected = tuple(int(req[name]) for name in LDIN_FIELDS)
                if tuple(entry) != expected:
                    raise AssertionError(
                        "writeback entry %d emitted %r != %r"
                        % (index, tuple(entry), expected)
                    )
        if redirect is None:
            if snapshot.redirect[0] != 0:
                raise AssertionError("idle redirect driver shows valid")
        else:
            if snapshot.redirect[0] != redirect["valid"]:
                raise AssertionError("redirect valid mismatch")
            if redirect["valid"]:
                expected = tuple(int(redirect[name]) for name in REDIRECT_FIELDS_Q)
                if tuple(snapshot.redirect) != expected:
                    raise AssertionError(
                        "redirect emitted %r != %r"
                        % (tuple(snapshot.redirect), expected)
                    )

    def _apply_obligations(self, transition: Transition) -> None:
        tracker = self.env.checker.obligations
        for uid in transition.allocated_uids:
            tracker.offer(uid, meta={"source": "dispatch"})
            tracker.accept(uid)
        for uid in transition.cancelled_uids:
            tracker.cancel(uid)
        for uid in transition.published_uids:
            tracker.complete(uid)

    def _record_actual(self, actual: Dict[str, int]) -> None:
        if actual["lq_deq_valid"]:
            self.release_events.append(int(actual["lq_deq_bits"]))
        if actual["lq_redirect_valid"]:
            self.redirect_events.append(
                (int(actual["lq_redirect_flag"]), int(actual["lq_redirect_value"]))
            )

    async def step(
        self,
        *,
        dispatch=None,
        writeback=None,
        redirect=None,
    ):
        if dispatch is not None and self._prev_stall:
            raise StimulusError("dispatch is not legal while recover stall was observed")
        outcome = await self.env.emit_cycle(
            dispatch=dispatch, writeback=writeback, redirect=redirect
        )
        self._check_emitted_inputs(outcome.snapshot, dispatch, writeback, redirect)
        transition = self.model.consume(outcome.snapshot)
        actual = outcome.response.to_mapping()
        self.env.checker.check_outputs(self._pending_expected, actual)
        self._pending_expected = dict(transition.expected)
        self.checked_edges += 1
        self._apply_obligations(transition)
        self._record_actual(actual)
        self.last_actual = actual
        self._prev_stall = int(actual["lq_recover_stall"])
        return outcome, actual, transition

    def build_dispatch(self, specs):
        ordered = sorted(specs, key=lambda item: item["lane"])
        lanes = {}
        cursor = self.model.abs_enq
        plan = []
        for spec in ordered:
            lane = int(spec["lane"])
            num = int(spec.get("num_ls_elem", 1))
            rob_value = int(spec.get("rob_value", 0))
            rob_flag = int(spec.get("rob_flag", 0))
            is_former = int(spec.get("is_former", 0))
            flag, value = ptr_of(cursor)
            lanes[lane] = {
                "valid": 1,
                "rob_flag": rob_flag,
                "rob_value": rob_value,
                "is_former": is_former,
                "lq_flag": flag,
                "lq_value": value,
                "num_ls_elem": num,
            }
            plan.append((lane, cursor, num, rob_value))
            cursor += num
        request = build_dispatch_request(lanes)
        self.model.validate_dispatch_request(request)
        return request, plan

    async def dispatch(self, specs):
        request, plan = self.build_dispatch(specs)
        outcome, actual, transition = await self.step(dispatch=request)
        accepted_lanes = tuple(lane for lane, _, _, _ in plan)
        if outcome.accepted.dispatch_lanes != accepted_lanes:
            raise AssertionError(
                "accepted dispatch lanes %r != %r"
                % (outcome.accepted.dispatch_lanes, accepted_lanes)
            )
        if outcome.accepted.dispatch_streams != sum(num for _, _, num, _ in plan):
            raise AssertionError("accepted dispatch stream count mismatch")
        return outcome, actual, transition, plan

    def build_writeback(self, specs):
        entries = {}
        for spec in specs:
            entry = int(spec["entry"])
            if "serial" in spec:
                serial = int(spec["serial"])
                live = self.model.slot_for_serial(serial)
                if live is None:
                    raise StimulusError(
                        "writeback serial %d is not a live lifecycle" % serial
                    )
                if live.completed:
                    raise StimulusError(
                        "writeback serial %d is already completed" % serial
                    )
                value = serial % LQ_SLOT_COUNT
            else:
                value = int(spec["lq_idx_value"])
            entries[entry] = {
                "valid": 1,
                "lq_idx_value": value,
                "update_addr_valid": int(spec.get("update_addr_valid", 1)),
                "need_rep": int(spec.get("need_rep", 0)),
            }
        request = build_writeback_request(entries)
        return request

    async def writeback(self, specs):
        request = self.build_writeback(specs)
        outcome, actual, transition = await self.step(writeback=request)
        accepted = tuple(sorted(int(spec["entry"]) for spec in specs))
        if outcome.accepted.writeback_entries != accepted:
            raise AssertionError(
                "accepted writeback entries %r != %r"
                % (outcome.accepted.writeback_entries, accepted)
            )
        return outcome, actual, transition

    def build_redirect(self, *, level=0, rob_value=0, rob_flag=0, is_former=0, valid=1):
        return build_redirect_request(
            {
                "valid": int(valid),
                "level": int(level),
                "rob_flag": int(rob_flag),
                "rob_value": int(rob_value),
                "is_former": int(is_former),
            }
        )

    async def redirect(self, *, level=0, rob_value=0, rob_flag=0, is_former=0, valid=1):
        request = self.build_redirect(level=level, rob_value=rob_value, rob_flag=rob_flag, is_former=is_former, valid=valid)
        outcome, actual, transition = await self.step(redirect=request)
        if outcome.accepted.redirect is not bool(valid):
            raise AssertionError("redirect acceptance mismatch")
        return outcome, actual, transition

    async def idle(self, count: int = 1):
        outcomes = []
        for _ in range(count):
            outcomes.append(await self.step())
        return tuple(outcomes)

    async def wait_until(self, predicate, *, max_cycles: int = 96, desc: str = ""):
        for _ in range(max_cycles):
            if predicate(self.model):
                return
            await self.idle(1)
        raise AssertionError("bounded wait did not reach condition: %s" % desc)

    async def drain(self, *, max_cycles: int = 96):
        await self.wait_until(
            lambda m: m.is_settled(), max_cycles=max_cycles, desc="pipeline settle"
        )
        await self.idle(2)
        if not self.model.is_settled():
            raise AssertionError("ledger did not remain settled after idle drain")

    async def finish(
        self,
        *,
        expected_completed: int,
        expected_cancelled: int = 0,
        stable_idle: int = 2,
    ):
        if stable_idle:
            await self.idle(stable_idle)
        if self.model.slots:
            raise AssertionError(
                "ledger still has %d live slots at finish" % len(self.model.slots)
            )
        if self.model.abs_deq != self.model.abs_enq:
            raise AssertionError(
                "ledger pointer mismatch at finish: deq=%d enq=%d"
                % (self.model.abs_deq, self.model.abs_enq)
            )
        if self.model.allocated_streams != (
            self.model.released_streams
            + self.model.cancelled_streams
            + len(self.model.slots)
        ):
            raise AssertionError(
                "ledger conservation broken: alloc=%d release=%d cancel=%d live=%d"
                % (
                    self.model.allocated_streams,
                    self.model.released_streams,
                    self.model.cancelled_streams,
                    len(self.model.slots),
                )
            )
        counts = await self.env.finish(timeout_cycles=2, observe_cycles=0)
        if counts["completed"] != expected_completed:
            raise AssertionError(
                "obligation completed=%d != %d"
                % (counts["completed"], expected_completed)
            )
        if counts["cancelled"] != expected_cancelled:
            raise AssertionError(
                "obligation cancelled=%d != %d"
                % (counts["cancelled"], expected_cancelled)
            )
        if counts["outstanding"] != 0 or counts["offered"] != 0:
            raise AssertionError("unsettled obligations remain: %r" % (counts,))
        if counts["total"] != expected_completed + expected_cancelled:
            raise AssertionError("unexpected total obligations: %r" % (counts,))
        return counts
