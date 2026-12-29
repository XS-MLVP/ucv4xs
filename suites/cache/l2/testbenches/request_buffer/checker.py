"""Compare one stable RequestBuffer edge against the input-side model."""

from dataclasses import asdict

from toffee import Scoreboard

from suites.cache.l2.testbenches.request_buffer.coverage import EdgeObservation, Slot, State
from suites.cache.l2.testbenches.request_buffer.env.monitor import SLOT_WIDTHS
from suites.cache.l2.testbenches.request_buffer.model import ALL_DEPENDENCIES, DependencyExpectation, EdgePlan, RequestBufferModel
from suites.cache.l2.testbenches.request_buffer.transactions import Expect, Window


MERGE_FIELDS = ("off", "alias", "vaddr", "isKeyword", "opcode", "param", "sourceId")


def check_dependency_mask(expected: DependencyExpectation, observed: int) -> None:
    """Compare waitMS at the independently chosen UID and observation window."""
    if not 0 <= observed <= ALL_DEPENDENCIES:
        raise AssertionError(f"waitMS outside 16 bits: {observed}")
    if observed & expected.known_bits != expected.value:
        raise AssertionError(
            f"waitMS: expected {expected.value:#06x} on {expected.known_bits:#06x}, "
            f"observed {observed:#06x}"
        )


def _one_hot_slot(value):
    if value not in (1, 2, 4, 8):
        raise AssertionError(f"invalid native candidate one-hot {value:#06b}")
    return value.bit_length() - 1


def _state(raw, identities):
    values = raw or {}
    slots = None
    observed = []
    for index in range(4):
        prefix = f"buffer_{index}_"
        if any(prefix + field not in values for field in SLOT_WIDTHS):
            break
        if not values[prefix + "valid"]:
            observed.append(Slot())
            continue
        key = tuple(values[prefix + "task_" + field] for field in ("sourceId", "set", "tag", "opcode"))
        matches = [uid for uid, request in identities.items()
                   if (request.sourceId, request.set, request.tag, request.opcode) == key]
        if len(matches) != 1:
            raise AssertionError(f"native slot {index} carries unbound identity {key}: {matches}")
        uid = matches[0]
        observed.append(Slot(identities[uid].task(uid), bool(values[prefix + "rdy"]),
                             values[prefix + "waitMS"], values[prefix + "waitMP"]))
    if len(observed) == 4:
        slots = tuple(observed)
    candidate = None
    if "_chosenQ_io_deq_valid" in values:
        if not values["_chosenQ_io_deq_valid"]:
            candidate = -1
        elif "_chosenQ_io_deq_bits_idOH" in values:
            candidate = _one_hot_slot(values["_chosenQ_io_deq_bits_idOH"])
    congested = values.get("pfThrottleByMSHR")
    s3_valid = values.get("canFlow_sameSet_s3_REG")
    return State(slots, candidate, None if congested is None else bool(congested),
                 None if s3_valid is None else bool(s3_valid))


def _queue_events(raw):
    values = raw or {}
    enqueued = None
    dequeued = None
    enq = ("_issueArb_io_out_valid", "_chosenQ_io_enq_ready", "_issueArb_io_chosenOH")
    deq = ("_chosenQ_io_deq_valid", "chosenQ_io_deq_ready")
    if all(signal in values for signal in enq):
        enqueued = _one_hot_slot(values[enq[2]]) if values[enq[0]] and values[enq[1]] else -1
    if all(signal in values for signal in deq):
        dequeued = bool(values[deq[0]] and values[deq[1]])
    return enqueued, dequeued


class Ledger:
    """Checker and public observation book used by the existing agent."""

    def __init__(self):
        self.model = RequestBufferModel()
        self.first_valid = {}
        self.board = Scoreboard("request_buffer")

    @property
    def in_reset(self):
        return self.model.in_reset

    @property
    def completed(self):
        return self.model.completed

    def compare(self, label, expected, actual):
        if expected != actual:
            raise AssertionError(f"{label}: expected {expected}, observed {actual}")
        self.board.check(expected=expected, actual=actual)

    def _ordinary(self, pins, plan: EdgePlan, expected: Expect):
        source = pins["io_out_bits_sourceId"]
        matches = [uid for uid in plan.pending if uid[1] == source]
        if len(matches) != 1:
            raise AssertionError(f"orphan or ambiguous source {source}: {matches}")
        uid = matches[0]
        if expected.target is not None:
            self.compare("identity", expected.target, uid)
        if uid not in plan.permitted:
            raise AssertionError(f"blocked UID {uid}")
        request = plan.pending[uid]
        for field, value in (*asdict(request).items(), *expected.metadata):
            self.compare("output." + field, value, pins["io_out_bits_" + field])
        return uid

    def check(self, frame, window: Window, expected: Expect):
        pins = frame.pins
        request = window.request
        payload = request or window.idle_payload
        expected_address = (payload.set, payload.tag) if payload is not None else (0, 0)
        address = (pins["io_in_bits_set"], pins["io_in_bits_tag"])
        mirror = (pins["io_ASet"], pins["io_ATag"])
        self.compare("mirror", expected_address, mirror)
        ready = bool(pins["io_in_ready"])
        accepted = request is not None and ready and not window.reset
        valid = bool(pins["io_out_valid"])
        notice = bool(pins["io_aMergeTask_valid"])
        mask = pins["io_aMergeTask_bits_idOH"]
        target = None
        transferred = None

        if not window.reset and expected.accept is not None:
            self.compare("accept", expected.accept, accepted)
        plan = self.model.predict(window, expected, ingress_accepted=accepted)
        if not window.reset:
            if expected.output is not None:
                self.compare("output.valid", expected.output, valid)
            self.compare("merge.valid", bool(expected.merge_mask), notice)
            if notice:
                self.compare("merge.mask", expected.merge_mask, mask)
                if not accepted:
                    raise AssertionError("unaccepted merge")
                for field in MERGE_FIELDS:
                    self.compare("merge." + field, getattr(request, field),
                                 pins["io_aMergeTask_bits_task_" + field])
            if expected.target is not None:
                self.compare("target.valid", True, valid)
            if valid:
                uid = self._ordinary(pins, plan, expected)
                target = plan.pending[uid].task(uid)
                self.first_valid.setdefault(uid, frame.cycle)
                if window.ready:
                    transferred = uid
        identities = self.model.live if window.reset else plan.pending
        before = _state(frame.internal_before, identities)
        after = _state(frame.internal_after, identities)
        enqueued, dequeued = _queue_events(frame.internal_before)
        self.model.record(window, plan, cycle=frame.cycle, transferred=transferred)

        return EdgeObservation(
            cycle=frame.cycle, epoch=self.model.epoch, reset=window.reset,
            before=before, after=after,
            offered=request.task(plan.offered) if plan.offered is not None else None,
            ingress_ready=ready, ingress_address=address,
            ingress_opcode=pins["io_in_bits_opcode"], ingress_param=pins["io_in_bits_param"],
            mirror_address=mirror, target=target, target_ready=window.ready,
            merge_valid=notice, merge_mask=mask, feedback=window.feedback,
            pipe_valid=window.pipes, mainpipe_block=window.blocks, s1_set=window.s1,
            s2=window.s2, enqueued=enqueued, dequeued=dequeued,
        )

    def reset_snapshot(self, raw):
        return _state(raw, self.model.live)

    def finish(self, minimum=1):
        self.model.finish(minimum)
