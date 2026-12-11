"""Compare stable TXSNP snapshots against caller-supplied plans."""

from dataclasses import asdict, dataclass

from suites.cache.llc.testbenches.txsnp.transactions import TXSNPSnapshot


@dataclass(frozen=True, slots=True)
class TXSNPCounts:
    offered: int
    sampled: int
    compared: int
    matched: int
    permission_snapshots: int


class TXSNPChecker:
    """Track one observation and comparison for every offered vector ordinal.

    The ordinal belongs to the verification plan. The response has no
    separately exported parent acceptance, cancellation, or completion event.
    """

    def __init__(self, scoreboard):
        self._scoreboard = scoreboard
        self._pending = None
        self._offered = 0
        self._sampled = 0
        self._compared = 0
        self._matched = 0
        self._permissions = 0

    def offer(self, request, expected):
        if self._pending is not None:
            raise AssertionError(f"TXSNP sample missing for vector {self._pending.ordinal}")
        self._offered += 1
        self._pending = TXSNPSnapshot(self._offered, request, expected)

    def _compare(self, phase, ordinal, expected, actual):
        expected_fields = asdict(expected)
        actual_fields = asdict(actual)
        try:
            result = self._scoreboard.check(expected=expected_fields, actual=actual_fields)
            if result is False:
                raise AssertionError("Scoreboard comparison failed")
        except AssertionError as error:
            fields = ", ".join(
                f"{field}: expected={value:#x}, actual={actual_fields[field]:#x}"
                for field, value in expected_fields.items()
                if actual_fields[field] != value
            )
            raise AssertionError(f"TXSNP vector {ordinal} {phase}: {fields}") from error

    def observe(self, snapshot):
        plan = self._pending
        if plan is None:
            raise AssertionError(f"TXSNP unexpected sample for vector {snapshot.ordinal}")
        if snapshot.ordinal != plan.ordinal:
            raise AssertionError(
                f"TXSNP sample order: expected vector {plan.ordinal}, got {snapshot.ordinal}"
            )

        self._pending = None
        self._sampled += 1
        self._compare("input readback", plan.ordinal, plan.request, snapshot.request)
        self._compared += 1
        self._compare("output mismatch", plan.ordinal, plan.output, snapshot.output)
        self._matched += 1
        self._permissions += int(snapshot.permitted)

    def finish(self, expected_count):
        """Check the finite plan without driving inputs or taking samples."""
        if self._pending is not None:
            raise AssertionError(f"TXSNP sample missing for vector {self._pending.ordinal}")
        counts = TXSNPCounts(
            self._offered, self._sampled, self._compared, self._matched, self._permissions,
        )
        if (
            counts.offered, counts.sampled, counts.compared, counts.matched,
        ) != (expected_count,) * 4:
            raise AssertionError(f"TXSNP expected {expected_count} complete vectors, got {counts}")
        return counts
