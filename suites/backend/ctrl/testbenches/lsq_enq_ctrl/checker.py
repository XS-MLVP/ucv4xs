"""Independent cycle checker for the LsqEnqCtrl environment.

The checker keeps its own register-level reference model built from the
delivered specification and compares it against the immutable same-edge output
snapshot.  It never reads a DUT internal and never derives an expectation from
the actual output it is checking.

Sampling phase
--------------
The environment samples at the rising edge with a pre-edge view: the snapshot
taken in `step(drive)` shows the registers written by the *previous* drive
plus combinational outputs of the *current* drive.  The checker therefore
models the register file directly:

    observation(drive_n) := registers_after(edge_{n-1}) combined with drive_n

and then advances the modelled registers with drive_n for the next step.
This is exactly the documented phase (design spec table 140-147):
  * registered outputs enqLsq.req / enqLsq.needAlloc / dispatch.recoverStall
    were written at edge_{n-1}, so they answer drive_{n-1};
  * rename.startPtr/endPtr and rename.canAccept are combinational from the
    pre-edge tail / state registers plus the current drive;
  * toDispatch.headPtr is the pre-edge head register (deq reaches it after
    two edges because lqDeq/sqDeq are registered first).

What is checked every cycle
---------------------------
* structure: exactly the 168 declared output leaves, known, inside their width;
* enqLsq.req.valid: the register holds do_enq(previous drive, previous
  redirect, recoverStall register), computed from the model only;
* enqLsq.needAlloc: unconditional pass-through of the previous drive;
* enqLsq.req payload identity: an accepted lane carries the driven payload of
  its own lane (never a neighbour or a zero fill);
* Rename preview: independent 120/64-ring prefix model from the pre-edge tail;
* dispatch.recoverStall: the model register state | redirectUpdate(previous);
* rename.canAccept: ~state;
* toDispatch.headPtr: the model head register.

dispatch.canAccept is intentionally not asserted here: its SQ non-full
threshold is undefined in the delivered spec (OPEN-SQFULL-01), so a value
comparison would invent a contract.  It is recorded structurally only.

Bookkeeping (not a completion shortcut)
---------------------------------------
offered (valid dispatch lanes over all drives), accepted (do_enq over the same
drives) and forwarded (accepted lanes that appeared on enqLsq) are separated.
Because acceptance is registered, a test must drain one idle cycle before
:meth:`finish` so the last accepted request becomes observable; `finish`
then only checks conservation.  It never resets the DUT, re-drives an input, or
fabricates a response to erase an obligation.
"""

from __future__ import annotations

from toffee import Scoreboard

from suites.backend.ctrl.testbenches.lsq_enq_ctrl.env.bundle import EXPECTED_WIDTHS, OUTPUT_NAMES
from suites.backend.ctrl.testbenches.lsq_enq_ctrl import model
import suites.backend.ctrl.testbenches.lsq_enq_ctrl.transactions as tx


class CheckError(AssertionError):
    """A checker invariant or ledger obligation was violated."""


def _ptr_dict(ptrs: tx.LanePtrs) -> dict:
    return {
        "lq_flag": ptrs.lq.flag,
        "lq_value": ptrs.lq.value,
        "sq_first_flag": ptrs.sq.first_flag,
        "sq_second_flag": ptrs.sq.second_flag,
        "sq_value": ptrs.sq.value,
    }


def _lane_ptr_dict(ptrs: tx.LanePtrs) -> dict:
    return _ptr_dict(ptrs)


def _zero_payload() -> dict:
    return tx.DispatchLane().payload()


class EnvChecker:
    """Check every exported output against an independent register model."""

    def __init__(self, name: str = "LsqEnqCtrl") -> None:
        self.name = name
        self.board = Scoreboard(name + ".enqLsq")
        self.armed = False
        self.steps = 0
        self.prev: tx.OutputSnapshot | None = None
        # modelled registers, all anchored to the known post-reset baseline
        self.tail_lq = tx.LqPtr(0, 0)
        self.tail_sq = tx.SqPtr(0, 0, 0)
        self.head_lq = tx.LqPtr(0, 0)
        self.head_sq = tx.SqPtr(0, 0, 0)
        self.state = 0
        self.redirect_reg = 0
        self.recover_stall = 0
        self.lq_deq = 0
        self.sq_deq = 0
        self.enq_valid = [0] * tx.LANES
        self.enq_payload = [_zero_payload() for _ in range(tx.LANES)]
        self.need_alloc = [0] * tx.LANES
        # ledger
        self.offered = 0
        self.accepted = 0
        self.forwarded = 0

    # -- lifecycle -----------------------------------------------------
    def arm(self, snapshot: tx.OutputSnapshot) -> None:
        """Anchor the model to the documented post-reset baseline."""
        if self.armed:
            raise CheckError("checker was already armed")
        self._structural(snapshot)

        # The reset sequence leaves pointers/state/deq zero and drives idle.
        # OPEN-RESET-01/02 cover the very first edge; this arm point is after
        # release plus one idle edge, so the zero anchor is the documented
        # post-reset value, not an assumption about the first edge.
        self._expect("reset baseline rename.canAccept", 1, snapshot.can_accept)
        self._expect("reset baseline toDispatch LQ value",
                     0, snapshot.to_dispatch.lq.value)
        self._expect("reset baseline toDispatch LQ flag",
                     0, snapshot.to_dispatch.lq.flag)
        self._expect("reset baseline toDispatch SQ raw",
                     0, snapshot.to_dispatch.sq.raw)
        for lane in range(tx.LANES):
            self._expect("reset baseline enq valid lane %d" % lane,
                         0, snapshot.enq[lane].valid)
            self._expect("reset baseline needAlloc lane %d" % lane,
                         0, snapshot.enq[lane].need_alloc)

        self.tail_lq = tx.LqPtr(0, 0)
        self.tail_sq = tx.SqPtr(0, 0, 0)
        self.head_lq = tx.LqPtr(0, 0)
        self.head_sq = tx.SqPtr(0, 0, 0)
        self.state = 0
        self.redirect_reg = 0
        self.recover_stall = 0
        self.lq_deq = 0
        self.sq_deq = 0
        self.enq_valid = [0] * tx.LANES
        self.enq_payload = [_zero_payload() for _ in range(tx.LANES)]
        self.need_alloc = [0] * tx.LANES
        self.prev = snapshot
        self.steps = 0
        self.offered = 0
        self.accepted = 0
        self.forwarded = 0
        self.armed = True

    def step(self, drive: tx.CycleDrive, snapshot: tx.OutputSnapshot) -> None:
        """Check one sampled edge, then advance the reference registers."""
        if not self.armed or self.prev is None:
            raise CheckError("checker must be armed before a checked cycle")
        self._structural(snapshot)

        # 1. registered enqLsq outputs answer the previous drive
        for lane in range(tx.LANES):
            observed = snapshot.enq[lane]
            self._expect(
                "lane %d enqLsq.req.valid" % lane,
                self.enq_valid[lane], observed.valid)
            self._expect(
                "lane %d enqLsq.needAlloc" % lane,
                self.need_alloc[lane], observed.need_alloc)
            if self.enq_valid[lane]:
                try:
                    self.board.check(
                        expected=self.enq_payload[lane],
                        actual=snapshot.enq_payload(lane),
                    )
                except AssertionError as error:
                    raise CheckError(
                        "lane %d enqLsq payload identity: %s" % (lane, error)
                    ) from error

        self.forwarded += sum(1 for item in snapshot.enq if item.valid)

        # 2. combinational Rename preview from the pre-edge tail + current drive
        expected_preview = model.preview(self.tail_lq, self.tail_sq, drive.rename)
        for lane in range(tx.LANES):
            self._expect(
                "lane %d rename.startPtr" % lane,
                _lane_ptr_dict(expected_preview[lane].start),
                _lane_ptr_dict(snapshot.rename[lane].start),
            )
            self._expect(
                "lane %d rename.endPtr" % lane,
                _lane_ptr_dict(expected_preview[lane].end),
                _lane_ptr_dict(snapshot.rename[lane].end),
            )

        # 3. combinational head export and canAccept from the pre-edge registers
        self._expect(
            "toDispatch.headPtr",
            _ptr_dict(tx.LanePtrs(lq=self.head_lq, sq=self.head_sq)),
            _ptr_dict(snapshot.to_dispatch),
        )
        self._expect(
            "rename.canAccept", 1 - self.state, snapshot.can_accept)

        # 4. registered recoverStall output (state | previous redirectUpdate)
        self._expect(
            "dispatch.recoverStall",
            self.recover_stall, snapshot.dispatch_recover_stall)

        # 5. advance the independent registers using the current drive
        accepted = []
        for lane in range(tx.LANES):
            ok = model.do_enq(
                drive.dispatch[lane], drive.redirect, self.recover_stall)
            accepted.append(ok)
        self.offered += sum(1 for item in drive.dispatch if item.valid)
        self.accepted += sum(1 for ok in accepted if ok)

        # enqLsq registers: valid/payload latch on do_enq, needAlloc always
        for lane in range(tx.LANES):
            self.enq_valid[lane] = int(accepted[lane])
            self.need_alloc[lane] = int(drive.dispatch[lane].need_alloc)
            if accepted[lane]:
                self.enq_payload[lane] = drive.dispatch[lane].payload()

        # tail registers advance (or are overridden/frozen) on this drive
        self.tail_lq, self.tail_sq = model.tail_after(
            self.tail_lq, self.tail_sq, drive)
        # head consumes the deq counters registered by the previous edge
        next_head = model.head_after(
            self.head_lq, self.head_sq, self.lq_deq, self.sq_deq)
        self.head_lq, self.head_sq = next_head.lq, next_head.sq
        # deq counters latch the current drive
        self.lq_deq = drive.lq_deq_count
        self.sq_deq = drive.sq_deq_count
        # state uses the previous redirect register and current recover inputs;
        # recoverStall uses the pre-edge state and current redirectUpdate
        next_state = model.state_after(
            self.state, self.redirect_reg,
            drive.lq_recover_stall, drive.sq_recover_stall)
        next_recover = model.recover_stall_after(self.state, drive)
        self.redirect_reg = int(drive.redirect)
        self.state = next_state
        self.recover_stall = next_recover

        self.prev = snapshot
        self.steps += 1

    def finish(self) -> dict:
        """Check ledger conservation only; never reset or erase an obligation."""
        if not self.armed:
            raise CheckError("checker was never armed")
        if self.steps == 0:
            raise CheckError("no cycle was checked")
        if self.accepted > self.offered:
            raise CheckError(
                "enq ledger impossible: accepted=%d offered=%d"
                % (self.accepted, self.offered))
        if self.accepted != self.forwarded:
            raise CheckError(
                "enq ledger not drained: accepted=%d forwarded=%d "
                "(a registered acceptance must be observed; run one idle "
                "cycle after the last real drive before finish)"
                % (self.accepted, self.forwarded))
        status = self.board.status
        if status.failed:
            raise CheckError(
                "scoreboard recorded %d failed comparisons" % status.failed)
        return self.report()

    def report(self) -> dict:
        status = self.board.status
        return {
            "name": self.name,
            "armed": self.armed,
            "steps": self.steps,
            "checks": status.checked,
            "passed": status.passed,
            "failed": status.failed,
            "offered": self.offered,
            "accepted": self.accepted,
            "forwarded": self.forwarded,
            "state": self.state,
            "tail_lq": (self.tail_lq.flag, self.tail_lq.value),
            "tail_sq": (self.tail_sq.first_flag,
                        self.tail_sq.second_flag,
                        self.tail_sq.value),
        }

    # -- helpers -------------------------------------------------------
    def _structural(self, snapshot: tx.OutputSnapshot) -> None:
        actual = set(snapshot.raw)
        declared = set(OUTPUT_NAMES)
        missing = sorted(declared - actual)
        extra = sorted(actual - declared)
        if missing or extra:
            raise CheckError(
                "snapshot output leaves mismatch: missing=%r extra=%r"
                % (missing, extra))
        for name, value in snapshot.raw.items():
            width = EXPECTED_WIDTHS[name]
            if value < 0 or value >= (1 << width):
                raise CheckError(
                    "output %s=%d does not fit frozen width %d"
                    % (name, value, width))

    def _expect(self, label: str, expected, actual) -> None:
        try:
            self.board.check(expected=expected, actual=actual)
        except AssertionError as error:
            raise CheckError("%s: expected %r, actual %r (%s)"
                             % (label, expected, actual, error)) from error
