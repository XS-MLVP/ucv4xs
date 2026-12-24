"""Independent checker for the PipelineConnectPipe transaction environment.

The checker derives what the output must present from the *driver's independent
input history* and the documented one-stage behaviour.  It never reads a DUT
internal register and never uses the actual output to build the expected value.
"""

from dataclasses import dataclass

from suites.backend.ctrl.testbenches.pipeline_connect_pipe.transactions import PAYLOAD_NAMES, CycleSnapshot


class CheckError(AssertionError):
    """A DUT-side mismatch or an unproven observation."""


class EnvironmentViolation(CheckError):
    """An illegal stimulus combination supplied by the environment itself."""


class UnsupportedObservation(CheckError):
    """The sampled value contains X and cannot be judged as a definite result."""


@dataclass
class CheckerStatus:
    offered: int
    accepted: int
    completed: int
    cancelled: int
    outstanding: int
    presented: int


class PipelineChecker:
    """Track obligations and compare each presented transaction independently."""

    def __init__(self, name="PipelineConnectPipe.checker"):
        self.name = name
        self._expected_valid = 0
        self._expected_fields = None
        self._expected_uid = None
        self._offered_uids = []
        self._presented_uids = set()
        self._accepted_uids = []
        self._completed_uids = []
        self._cancelled_uids = []
        self._prev = None
        self._cycles = 0
        self._last_accept = None
        self._last_presented = None

    def _raise(self, message):
        raise CheckError("%s: %s" % (self.name, message))

    def _check_ready_coupling(self, snapshot):
        if snapshot.in_ready != snapshot.out_ready:
            self._raise(
                "C-READY-COUPLE mismatch at cycle %d: io_in_ready=%d io_out_ready=%d"
                % (snapshot.cycle, snapshot.in_ready, snapshot.out_ready)
            )

    def _check_offer_consistency(self, snapshot):
        if snapshot.offered is None:
            return
        if not snapshot.in_valid:
            return
        self._compare_fields(
            snapshot.offered.fields,
            snapshot.in_fields,
            snapshot.in_xmask,
            "offered input uid=%d at cycle %d" % (snapshot.offered.uid, snapshot.cycle),
        )

    def _check_environment_fire(self, snapshot):
        if snapshot.right_out_fire and not (snapshot.out_valid and snapshot.out_ready):
            raise EnvironmentViolation(
                "%s: C-ENV-FIRE violated at cycle %d: io_rightOutFire=1 while "
                "io_out_valid=%d io_out_ready=%d"
                % (self.name, snapshot.cycle, snapshot.out_valid, snapshot.out_ready)
            )

    def _check_environment_hold(self, snapshot):
        previous = self._prev
        if previous is None:
            return
        if not previous.in_valid or previous.in_ready:
            return
        if previous.is_flush or previous.reset:
            return
        if not snapshot.in_valid:
            raise EnvironmentViolation(
                "%s: C-ENV-HOLD violated at cycle %d: io_in_valid dropped while blocked"
                % (self.name, snapshot.cycle)
            )
        self._compare_fields(
            previous.in_fields,
            snapshot.in_fields,
            snapshot.in_xmask,
            "C-ENV-HOLD held input at cycle %d" % snapshot.cycle,
        )

    def _compare_fields(self, expected, actual, xmask, context):
        bad = [name for name in PAYLOAD_NAMES if int(xmask.get(name, 0)) != 0]
        if bad:
            raise UnsupportedObservation(
                "%s: X on payload fields %s in %s" % (self.name, bad[:5], context)
            )
        mismatches = []
        for name in PAYLOAD_NAMES:
            if expected[name] != actual[name]:
                mismatches.append((name, expected[name], actual[name]))
                if len(mismatches) >= 8:
                    break
        if mismatches:
            self._raise(
                "payload comparison failed in %s: %s"
                % (context, ", ".join("%s expected=%#x actual=%#x" % item for item in mismatches))
            )

    def _check_prediction(self, snapshot):
        if snapshot.reset:
            if snapshot.out_valid:
                self._raise(
                    "C-RESET/C-RESET-DATA: io_out_valid=%d while reset=1 at cycle %d"
                    % (snapshot.out_valid, snapshot.cycle)
                )
            return
        if self._expected_valid:
            if not snapshot.out_valid:
                self._raise(
                    "C-LATENCY/C-HOLD: expected presented transaction uid=%s at cycle %d "
                    "but io_out_valid=0"
                    % (self._expected_uid, snapshot.cycle)
                )
            self._compare_fields(
                self._expected_fields,
                snapshot.out_fields,
                snapshot.out_xmask,
                "presented output uid=%s at cycle %d" % (self._expected_uid, snapshot.cycle),
            )
            self._presented_uids.add(self._expected_uid)
            self._last_presented = self._expected_uid
        else:
            if snapshot.out_valid:
                self._raise(
                    "C-LATENCY/C-RELEASE-DRAIN: unexpected io_out_valid=1 with no "
                    "outstanding transaction at cycle %d" % snapshot.cycle
                )

    def observe(self, snapshot):
        """Check one rising-edge sample and advance the expected history."""
        self._cycles += 1
        if (
            snapshot.offered is not None
            and snapshot.in_valid
            and snapshot.offered.uid not in self._offered_uids
        ):
            self._offered_uids.append(snapshot.offered.uid)
        self._check_ready_coupling(snapshot)
        self._check_environment_fire(snapshot)
        self._check_environment_hold(snapshot)
        self._check_offer_consistency(snapshot)
        self._check_prediction(snapshot)

        accept = (
            bool(snapshot.in_valid)
            and bool(snapshot.out_ready)
            and not snapshot.is_flush
            and not snapshot.reset
        )
        consume = bool(snapshot.out_valid) and bool(snapshot.right_out_fire)
        accepted_txn = snapshot.offered if accept else None

        if accept and accepted_txn is None:
            self._raise(
                "C-ACCEPT-LATCH: accepted input at cycle %d has no independent "
                "offered transaction snapshot" % snapshot.cycle
            )

        if snapshot.reset:
            self._cancel_outstanding("reset")
            self._expected_valid = 0
            self._expected_fields = None
            self._expected_uid = None
        elif snapshot.is_flush:
            self._cancel_outstanding("flush")
            self._expected_valid = 0
            self._expected_fields = None
            self._expected_uid = None
        elif consume and accept:
            self._complete_presented("C-B2B")
            self._accept(accepted_txn, snapshot.cycle)
        elif consume:
            self._complete_presented("C-RELEASE-DRAIN")
            self._expected_valid = 0
            self._expected_fields = None
            self._expected_uid = None
            self._expected_uid = None
        elif accept:
            self._accept(accepted_txn, snapshot.cycle)
            self._expected_valid = 1
            self._expected_fields = accepted_txn.fields
            self._expected_uid = accepted_txn.uid

        if accept and consume:
            self._expected_valid = 1
            self._expected_fields = accepted_txn.fields
            self._expected_uid = accepted_txn.uid

        self._prev = snapshot

    def _accept(self, transaction, cycle):
        if transaction.uid in self._accepted_uids:
            self._raise(
                "C-ACCEPT-LATCH: uid=%d accepted twice (cycle %d)"
                % (transaction.uid, cycle)
            )
        self._accepted_uids.append(transaction.uid)
        self._last_accept = transaction.uid

    def _complete_presented(self, checkpoint):
        if self._expected_uid is None:
            self._raise(
                "%s: consumption at a sample without a predicted transaction "
                "at cycle %d" % (checkpoint, self._prev.cycle if self._prev else -1)
            )
        if self._expected_uid in self._completed_uids:
            self._raise(
                "%s: uid=%s consumed twice" % (checkpoint, self._expected_uid)
            )
        self._completed_uids.append(self._expected_uid)

    def _cancel_outstanding(self, reason):
        for uid in self._accepted_uids:
            if uid not in self._completed_uids and uid not in self._cancelled_uids:
                self._cancelled_uids.append(uid)

    def observe_reset(self, snapshot):
        """Check an asynchronous reset sample taken between clock edges."""
        self._cycles += 1
        self._check_ready_coupling(snapshot)
        if not snapshot.reset:
            self._raise("observe_reset called with reset=0 at cycle %d" % snapshot.cycle)
        if snapshot.out_valid:
            self._raise(
                "C-RESET/C-RESET-DATA: io_out_valid=%d while reset=1 at cycle %d"
                % (snapshot.out_valid, snapshot.cycle)
            )
        self._cancel_outstanding("reset")
        self._expected_valid = 0
        self._expected_fields = None
        self._expected_uid = None
        self._prev = snapshot

    def require_accepted(self, uid):
        """Raise when a transaction that the stimulus required was not accepted."""
        if uid not in self._accepted_uids:
            self._raise("expected transaction uid=%d was never accepted" % uid)

    def require_completed(self, uid):
        if uid not in self._completed_uids:
            self._raise("expected transaction uid=%d was never consumed" % uid)

    def was_accepted(self, uid):
        """True once the given identity has actually been accepted."""
        return uid in self._accepted_uids

    def was_completed(self, uid):
        """True once the given identity has been consumed or cancelled."""
        return uid in self._completed_uids or uid in self._cancelled_uids

    def status(self):
        completed = len(self._completed_uids)
        cancelled = len(self._cancelled_uids)
        accepted = len(self._accepted_uids)
        outstanding = len(
            [
                uid
                for uid in self._accepted_uids
                if uid not in self._completed_uids and uid not in self._cancelled_uids
            ]
        )
        return CheckerStatus(
            offered=len(self._offered_uids),
            accepted=accepted,
            completed=completed,
            cancelled=cancelled,
            outstanding=outstanding,
            presented=len(self._presented_uids),
        )

    def finish(self):
        """Require every accepted transaction to be completed or cancelled."""
        status = self.status()
        if self._expected_valid:
            self._raise(
                "C-HOLD/C-LATENCY: transaction uid=%s accepted but never consumed "
                "(outstanding=%d)" % (self._expected_uid, status.outstanding)
            )
        if status.outstanding:
            self._raise(
                "transaction conservation failed: accepted=%d completed=%d "
                "cancelled=%d outstanding=%d"
                % (status.accepted, status.completed, status.cancelled, status.outstanding)
            )
        return status


def compare_payload(expected, actual, xmask=None, context="payload"):
    """Standalone field comparison used by checker and facility self-tests."""
    xmask = xmask or {}
    bad = [name for name in PAYLOAD_NAMES if int(xmask.get(name, 0)) != 0]
    if bad:
        raise UnsupportedObservation("X on payload fields %s in %s" % (bad[:5], context))
    mismatches = []
    for name in PAYLOAD_NAMES:
        if expected[name] != actual[name]:
            mismatches.append((name, expected[name], actual[name]))
    if mismatches:
        raise CheckError(
            "payload comparison failed in %s: %s"
            % (context, ", ".join("%s expected=%#x actual=%#x" % item for item in mismatches[:8]))
        )
    return True


__all__ = [
    "CycleSnapshot",
    "CheckerStatus",
    "CheckError",
    "EnvironmentViolation",
    "UnsupportedObservation",
    "PipelineChecker",
    "compare_payload",
]
