"""Compare real same-edge RXREQ observations and settle leaf UID obligations."""

from toffee import Scoreboard

from .coverage import EdgeSnapshot, ResetPhase, RxreqCoverage
from .model import chi_identity, task_fields
from .transactions import Handoff, LeafDrive, PortSnapshot, WriteBackFullWitness


class RxreqChecker:
    def __init__(self, *, bank: int, capture: bool):
        self.bank = bank
        self.coverage = RxreqCoverage(bank=bank, capture=capture)
        self._scoreboard = Scoreboard("rxreq")
        self._pending = None
        self._stalls = 0
        self._accepts = 0
        self._offered = {}
        self._accepted = []
        self._completed = []
        self._unchecked_accepts: dict[int, int] = {}
        self._identity_checked = []
        self._previous_payload = None
        self._previous_diagnostic = None
        self._reset_sequence = False
        self._awaiting_first = False

    def _check(self, label, expected, actual):
        self._scoreboard.check(expected={label: expected}, actual={label: actual})

    def validate_drive(self, drive: LeafDrive):
        if self._pending is not None and drive.request != self._pending:
            raise ValueError(f"outstanding UID {self._pending.uid} must hold through acceptance")
        if drive.request is None:
            return
        request = drive.request
        if drive.reset or drive.diagnostic:
            raise ValueError("ordinary UID requires a deasserted reset and ordinary drive")
        if request.uid in self._offered and request != self._pending:
            raise ValueError(f"duplicate offered UID {request.uid}")
        if (request.payload.addr // 64) % 4 != self.bank:
            raise ValueError(f"UID {request.uid} does not route to Slice bank {self.bank}")

    def _levels(self, sample, drive):
        valid = drive.payload is not None
        self._check("reset", drive.reset, sample.reset)
        self._check("request valid", valid, sample.req_valid)
        self._check("task ready", drive.ready, sample.task_ready)
        self._check("candidate request ready", drive.ready, sample.req_ready)
        self._check("candidate task valid", valid, sample.task_valid)
        if valid:
            self._check("request payload at DUT", drive.payload.values(), sample.request.values())

    @staticmethod
    def prepare_chi_identity(drive: LeafDrive) -> dict[str, int] | None:
        """Build the expectation from the offered UID before the monitor reads the task."""
        request = drive.request
        if request is None or drive.reset or not (
            request.production_supported and request.txn_id_applicable
        ):
            return None
        payload = request.expected_payload if isinstance(request, WriteBackFullWitness) else request.payload
        return chi_identity(payload)

    def _task(self, sample, drive, count):
        if drive.payload is None:
            return
        payload = drive.payload
        label = "candidate task fields"
        if isinstance(drive.request, WriteBackFullWitness):
            payload = drive.request.expected_payload
            label = f"candidate task fields for UID {drive.request.uid}"
        self._check(label, task_fields(payload, count), dict(sample.task))
        reconstructed = (
            ((sample.task["tag"] * 8192 + sample.task["set"]) * 4 + sample.task["bank"])
            * 64 + sample.task["off"]
        )
        self._check("reconstructed byte address", payload.addr, reconstructed)

    @staticmethod
    def _edge(cycle, sample, drive):
        return EdgeSnapshot(
            cycle, sample.reset, sample.req_valid, sample.req_ready,
            sample.task_valid, sample.task_ready, drive.diagnostic,
        )

    def check_startup(self, sample: PortSnapshot, drive: LeafDrive):
        """The initial unreset count is unspecified. Only reset establishes zero."""
        self._check("startup clock", 0, sample.clock)
        self._levels(sample, drive)
        self._check("startup inputs quiet", 0, sum(sample.request.values().values()))
        if drive.reset:
            self._check("startup reset ID", 0, sample.task["reqID"])

    def check_stable(self, cycle: int, sample: PortSnapshot, drive: LeafDrive):
        """Check a settled, no-rising-edge diagnostic or reset level."""
        self._check("stable clock level", 0, sample.clock)
        self._levels(sample, drive)
        count = 0 if drive.reset else self._accepts
        self._check("stable local ID", count % 512, sample.low_id)
        self._task(sample, drive, count)
        edge = self._edge(cycle, sample, drive)
        if drive.diagnostic and drive.payload is not None:
            values = drive.payload.values()
            if drive.reset:
                changed = self._previous_diagnostic != drive
                self.coverage.record_reset_interface_checked(edge, stable_inputs_changed=changed, rising=False)
            else:
                previous_addr = self._previous_diagnostic.payload.addr if (
                    self._previous_diagnostic is not None and self._previous_diagnostic.payload is not None
                ) else None
                self.coverage.record_bitpattern_checked(
                    address=drive.payload.addr, reference_address=previous_addr,
                    payload=values, identity=chi_identity(drive.payload), task_ready=drive.ready,
                )
            self._previous_diagnostic = drive

    def reset_asserted(self, previous: PortSnapshot):
        if self._accepts:
            self._check("pre-reset clock level", 0, previous.clock)
            self._check("pre-reset deasserted", False, previous.reset)
            self._check("pre-reset local ID", self._accepts % 512, previous.low_id)
        self._reset_sequence = self._accepts % 512 != 0
        self._awaiting_first = False
        if self._reset_sequence:
            self.coverage.record_reset_checked(ResetPhase.BEFORE_ASSERTION, low_id=previous.low_id)
        self._accepts = 0
        self._previous_payload = None
        self.coverage.observe_reset_asserted()

    def reset_level_checked(self, sample: PortSnapshot, asserted: bool):
        if self._reset_sequence:
            phase = ResetPhase.ASSERTED_OFF_EDGE if asserted else ResetPhase.RELEASED_STABLE
            self.coverage.record_reset_checked(phase, low_id=sample.low_id)
            self._awaiting_first = not asserted

    def check_edge(
        self, cycle: int, pre: PortSnapshot, post: PortSnapshot, drive: LeafDrive,
        *, expected_identity: dict[str, int] | None,
    ):
        """Check the first sampled response and the post-edge counter on the same edge."""
        self._check("pre-edge clock level", 0, pre.clock)
        self._check("post-edge clock level", 1, post.clock)
        edge = self._edge(cycle, pre, drive)
        request = drive.request
        advances = edge.ordinary_accept
        if request is not None and advances:
            # The physical transfer has already happened, even if comparison fails.
            self._unchecked_accepts[cycle] = request.uid
        self.coverage.observe_ordinary_edge(edge)
        self._levels(pre, drive)
        if drive.idle_payload is not None:
            self._levels(post, drive)
            for sample in (pre, post):
                self._check("invalid input bits", drive.idle_payload.values(), sample.request.values())
        expected_fire = drive.payload is not None and drive.ready
        self._check("source edge fire", expected_fire, edge.request_fire)
        self._check("task edge fire", expected_fire, edge.task_fire)
        count = 0 if drive.reset else self._accepts
        self._check("pre-edge local ID", count % 512, pre.low_id)
        check_identity = edge.ordinary_accept and expected_identity is not None
        if check_identity:
            actual_identity = {field: pre.task[field] for field in ("tgtID", "srcID", "txnID")}
            self._check(f"accepted CHI identity for UID {request.uid}", expected_identity, actual_identity)
        self._task(pre, drive, count)
        self._check("post-edge request fire", edge.request_fire, post.req_valid and post.req_ready)
        self._check("post-edge task fire", edge.task_fire, post.task_valid and post.task_ready)
        next_count = count + int(advances)
        self._check("post-edge local ID", next_count % 512, post.low_id)
        if drive.diagnostic:
            self._levels(post, drive)
            self._task(post, drive, next_count)
        self._accepts = next_count

        if drive.reset:
            if self._reset_sequence:
                phase = (ResetPhase.HIGH_RISING_EDGE_WITH_FIRES if expected_fire
                         else ResetPhase.HIGH_RISING_EDGE_NO_FIRE)
                self.coverage.record_reset_checked(phase, low_id=post.low_id)
            self.coverage.record_reset_interface_checked(edge, stable_inputs_changed=False, rising=True)
        if request is None:
            if not expected_fire:
                self.coverage.record_hold_checked(edge, before=pre.low_id, after=post.low_id)
            return None

        self._offered[request.uid] = None
        if not edge.request_fire:
            self._pending = request
            self._stalls += 1
            self.coverage.record_hold_checked(edge, before=pre.low_id, after=post.low_id)
            return None

        self._accepted.append(request.uid)
        self._completed.append(request.uid)
        self._pending = None
        self.coverage.record_handoff_checked(edge, uid=request.uid, waited_edges=self._stalls)
        self._stalls = 0
        address = request.payload.addr
        self.coverage.record_address_checked(edge, request=request)
        self.coverage.record_local_id_checked(
            edge, uid=request.uid, ordinal=next_count, address=address,
            req_id_before=pre.task["reqID"], low_after=post.low_id,
        )
        if check_identity:
            self._identity_checked.append(request.uid)
            self.coverage.record_chi_identity_checked(
                edge, address=address, identity=expected_identity,
                production_supported=request.production_supported, txn_id_applicable=request.txn_id_applicable,
            )
        if request.production_supported:
            payload = request.payload.values()
            self.coverage.record_payload_checked(
                edge, address=address, payload=payload, reference_payload=self._previous_payload,
            )
            self._previous_payload = payload
        if self._awaiting_first:
            self.coverage.record_reset_checked(ResetPhase.FIRST_ACCEPT_BEFORE_EDGE, low_id=pre.low_id)
            self.coverage.record_reset_checked(ResetPhase.FIRST_ACCEPT_AFTER_EDGE, low_id=post.low_id)
            self._awaiting_first = False
        handoff = Handoff(request.uid, cycle, pre.task)
        del self._unchecked_accepts[cycle]
        return handoff

    @property
    def delivered_uids(self) -> tuple[int, ...]:
        return tuple(self._completed)

    @property
    def identity_checked_uids(self) -> tuple[int, ...]:
        return tuple(self._identity_checked)

    def finish(self):
        self._check(
            "all accepted UIDs checked and handed off in order",
            [], list(self._unchecked_accepts.items()),
        )
        if self._pending is not None:
            raise AssertionError(f"outstanding RXREQ UID {self._pending.uid} was never accepted")
        self._check("all offered UIDs accepted in order", list(self._offered), self._accepted)
        self._check("all accepted UIDs handed off in order", self._accepted, self._completed)


class IsolatedLedger:
    """One reset window of leaf-only probes, never routed to ordinary coverage."""

    def __init__(self, checker: RxreqChecker, offers, *, first_cycle, reset_window):
        self._checker = checker
        self._offers = offers
        self._next_cycle = first_cycle
        self._window = reset_window
        self._held = None
        self.accepted = []

    def observe(self, edge, drive: LeafDrive):
        if drive.request is not None or drive.reset or (drive.payload is not None and not drive.diagnostic):
            raise ValueError("isolated edges require reset low and no ordinary request")
        check = self._checker._check
        check("isolated cycle", self._next_cycle, edge.cycle)
        check("isolated window", self._window, edge.reset_window)
        before = len(self.accepted)
        if self._held is not None:
            check("isolated held input", self._held, drive.payload)
        if drive.payload is not None:
            if before >= len(self._offers):
                raise AssertionError("extra isolated offer")
            check("isolated offer order", self._offers[before].payload, drive.payload)

        fire = drive.payload is not None and drive.ready
        after = before + int(fire)
        for phase, sample, clock, count in (
            ("pre", edge.pre, 0, before), ("post", edge.post, 1, after),
        ):
            check(f"isolated {phase} clock", clock, sample.clock)
            self._checker._levels(sample, drive)
            check(f"isolated {phase} source fire", fire, sample.req_valid and sample.req_ready)
            check(f"isolated {phase} task fire", fire, sample.task_valid and sample.task_ready)
            check(f"isolated {phase} low ID", count % 512, sample.low_id)
            self._checker._task(sample, drive, count)

        # Advance only after both channels, the full mapping and the state agree.
        if fire:
            self.accepted.append(edge)
        self._held = None if fire else drive.payload
        self._next_cycle += 1

    def finish(self):
        self._checker._check("isolated pending", None, self._held)
        self._checker._check("isolated accepted count", len(self._offers), len(self.accepted))
        self._checker._check("isolated delivery leak", (), self._checker.delivered_uids)
        self._checker._check("isolated identity leak", (), self._checker.identity_checked_uids)
        self._checker.finish()
