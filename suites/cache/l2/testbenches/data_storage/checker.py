"""UID- and phase-scoped comparisons for public-9b0eeb0a5 / DefaultConfig.

DataStorage exports neither a response tag nor a response-valid signal. The
caller therefore supplies an independently derived expectation keyed by the
input UID and reset epoch. This checker verifies the accepted request's first
rising response window (cycle+1, tick+2), 512-bit raw payload, aggregate error
bit and rising sample phase. It tracks offered, rejected, accepted/awaiting,
completed and cancelled obligations; a failed comparison leaves the accepted
obligation live for explicit recovery or cancellation.
"""

from dataclasses import replace

from toffee import Scoreboard

from suites.cache.l2.testbenches.data_storage.coverage import Comparison, ComparisonOutcome, Stamp
from suites.cache.l2.testbenches.data_storage.transactions import ReadResponse, require_bool, require_uid, require_uint


class DataStorageChecker:
    """Compare supplied expectations and preserve accepted response obligations."""

    def __init__(self, coverage=None):
        # The agent is the sole consumer of both edge snapshots and passes its
        # observations here. A bound scoreboard would start a second consumer.
        self.scoreboard = Scoreboard("data_storage")
        self.coverage = coverage
        self._offered = set()
        self._accepted = {}
        self._awaiting_response = set()
        self._rejected = set()
        self._completed = set()
        self._cancelled = set()

    def offer(self, uid):
        require_uid(uid)
        if uid in self._offered:
            raise ValueError(f"reused transaction uid {uid!r}")
        self._offered.add(uid)

    def reject(self, uid):
        if uid not in self._offered or uid in self._accepted or uid in self._rejected:
            raise ValueError(f"transaction {uid!r} was not offered exactly once")
        self._rejected.add(uid)

    def accept(self, uid, stamp, *, response_required=True):
        if uid not in self._offered or uid in self._accepted or uid in self._rejected:
            raise ValueError(f"transaction {uid!r} was not offered exactly once")
        if stamp.uid != uid:
            raise ValueError("accepted transaction stamp must carry its input UID")
        self._accepted[uid] = stamp
        if response_required:
            self._awaiting_response.add(uid)

    def _record(self, stamp, checkpoint, obligation, outcome, basis, phase, slice_index=None):
        if self.coverage is None:
            return
        self.coverage.record_comparison(
            Comparison(
                stamp=stamp,
                checkpoint=checkpoint,
                obligation=obligation,
                outcome=outcome,
                independent_basis=basis,
                phase=phase,
                slice=slice_index,
            )
        )

    def check_inputs(self, uid, expected, actual, stamp):
        if stamp.uid != uid:
            raise ValueError("input comparison stamp must carry its input UID")
        try:
            self.scoreboard.check(expected=expected, actual=actual)
        except Exception:
            self._record(
                stamp,
                "ENV-DRIVER-INPUTS",
                uid,
                ComparisonOutcome.FAIL,
                "The issued transaction fields are compared with the same-edge immutable export snapshot.",
                "rising-sample",
            )
            raise
        self._record(
            stamp,
            "ENV-DRIVER-INPUTS",
            uid,
            ComparisonOutcome.PASS,
            "The issued transaction fields are compared with the same-edge immutable export snapshot.",
            "rising-sample",
        )

    def pending_stamp(self, uid):
        require_uid(uid)
        if uid not in self._awaiting_response:
            raise ValueError(f"transaction {uid!r} has no live completion obligation")
        return self._accepted[uid]

    def complete(self, uid, *, expected, actual, basis, checkpoint, phase,
                 slice_index=None, payload_mask=None):
        stamp = self.pending_stamp(uid)
        if type(expected) is not ReadResponse or type(actual) is not ReadResponse:
            raise TypeError("ordinary read completion requires ReadResponse values")
        if (expected.uid, expected.epoch, expected.cycle, expected.tick) != (
            uid, stamp.epoch, stamp.cycle + 1, stamp.tick + 2,
        ):
            raise ValueError("expected read identity and phase must describe the first response window")
        require_uint("expected read payload", expected.payload, 512)
        require_bool("expected read error", expected.error)
        if type(basis) is not str or not basis.strip():
            raise ValueError("comparison requires an independent basis")
        if type(checkpoint) is not str or not checkpoint.strip():
            raise ValueError("comparison requires a checkpoint")
        if phase != "rising-sample":
            raise ValueError("ordinary completion requires a settled rising sample")
        if slice_index is not None:
            require_uint("slice_index", slice_index, 3)
        observation = Stamp(actual.epoch, uid, actual.cycle, actual.tick)
        compared = actual
        if payload_mask is not None:
            require_uint("read payload mask", payload_mask, 512)
            if not payload_mask or expected.payload & ~payload_mask:
                raise ValueError("expected read payload must fit a nonempty comparison mask")
            require_uint("actual read payload", actual.payload, 512)
            compared = replace(actual, payload=actual.payload & payload_mask)
        self._check_sample(expected, compared, observation, basis, checkpoint, phase, slice_index)
        self._awaiting_response.remove(uid)
        self._completed.add(uid)

    def check_outputs(self, expected, actual, stamp, *, basis, checkpoint, phase="rising-sample"):
        """Compare published fields without settling a transaction obligation."""
        if type(basis) is not str or not basis.strip():
            raise ValueError("comparison requires an independent basis")
        if type(checkpoint) is not str or not checkpoint.strip():
            raise ValueError("comparison requires a checkpoint")
        self._check_sample(expected, actual, stamp, basis, checkpoint, phase)

    def _check_sample(self, expected, actual, stamp, basis, checkpoint, phase, slice_index=None):
        try:
            self.scoreboard.check(expected=expected, actual=actual)
        except Exception:
            self._record(stamp, checkpoint, stamp.uid, ComparisonOutcome.FAIL, basis, phase, slice_index)
            raise
        self._record(stamp, checkpoint, stamp.uid, ComparisonOutcome.PASS, basis, phase, slice_index)

    def cancel(self, uid):
        if uid not in self._awaiting_response:
            raise ValueError(f"transaction {uid!r} has no live cancellation obligation")
        self._awaiting_response.remove(uid)
        self._cancelled.add(uid)

    @property
    def outstanding(self):
        return frozenset(self._awaiting_response)

    def finish(self):
        unclassified = self._offered - self._accepted.keys() - self._rejected
        if unclassified:
            raise AssertionError(f"unclassified offered transaction UIDs: {sorted(unclassified)}")
        if self._awaiting_response:
            raise AssertionError(
                f"unsettled accepted transaction UIDs: {sorted(self._awaiting_response)}"
            )
