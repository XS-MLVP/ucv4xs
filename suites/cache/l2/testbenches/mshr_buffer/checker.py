"""Compare same-window fields and track write effects through real readbacks."""

from toffee import Scoreboard

from suites.cache.l2.testbenches.mshr_buffer.model import MSHRBufferModel
from suites.cache.l2.testbenches.mshr_buffer.env.transactions import (
    HALF_MASK, HALF_WIDTH, LINE_MASK, CycleRequest, MonitorSnapshot,
    ResponseBasis, ResponseObservation,
)


class ResponseMismatch(AssertionError):
    """A numerical response mismatch at a known-bit comparison point."""

    def __init__(self, snapshot, expected, known_mask, detail):
        self.snapshot = snapshot
        self.expected = expected
        self.known_mask = known_mask
        super().__init__(
            f"characterization io_resp_data_data edge={snapshot.edge} "
            f"phase={snapshot.phase.value} read_id=0x{snapshot.inputs.read.raw_id:02x} "
            f"expected=0x{expected:0128x} actual=0x{snapshot.response:0128x} "
            f"known_mask=0x{known_mask:0128x}: {detail}"
        )


class MSHRBufferChecker:
    """Apply input-history characterization to the same-window DUT snapshot.

    The model receives only the offered CycleRequest and prior input history.
    Actual output is passed only to the comparator, never used to form expected.
    A successful comparison therefore records agreement with an inferred
    design-derived characterization, not a confirmed product requirement.
    """

    def __init__(self):
        self._scoreboard = Scoreboard("mshr_buffer_characterization")
        self._model = MSHRBufferModel()
        self._pending: dict[tuple[int, int], str] = {}

    def compare_response(self, snapshot: MonitorSnapshot, expected: int, known_mask: int) -> None:
        """Shared field comparison for history expectations and fixed-answer controls."""
        if type(expected) is not int or not 0 <= expected <= LINE_MASK:
            raise ValueError("Response expectation must be an unsigned 512-bit integer")
        if not known_mask:
            raise ValueError("Response has no independently known bits to compare")
        try:
            self._scoreboard.check(
                expected={"io_resp_data_data": expected & known_mask},
                actual={"io_resp_data_data": snapshot.response & known_mask},
            )
        except AssertionError as error:
            raise ResponseMismatch(snapshot, expected, known_mask, error) from error

    def check(
        self, snapshot: MonitorSnapshot, offered: CycleRequest,
    ) -> ResponseObservation:
        # Inputs must match the offer before they can earn sampling credit.
        self._scoreboard.check(expected=offered, actual=snapshot.inputs)
        expected = self._model.response(offered, snapshot.phase)
        if expected.mask:
            self.compare_response(snapshot, expected.value, expected.mask)

        # A capture discharges only halves already known before this edge.
        # Held or reset-zero windows cannot discharge any write.
        if expected.basis is ResponseBasis.PRE_EDGE_SLOT:
            slot = self._model.read_slot(offered.read.raw_id)
            for half in (0, 1):
                if expected.mask & (HALF_MASK << (half * HALF_WIDTH)):
                    self._pending.pop((slot, half), None)

        for effect in self._model.commit(offered, snapshot.phase, expected):
            key = (effect.slot, effect.half)
            identity = f"edge {snapshot.edge} {effect.port} slot {effect.slot} half {effect.half}"
            if key in self._pending:
                raise AssertionError(f"{identity} overwrote unverified {self._pending[key]}")
            self._pending[key] = identity
        return ResponseObservation(
            snapshot=snapshot, basis=expected.basis, known_mask=expected.mask,
            expected=expected.value if expected.mask else None,
            compared_bits=expected.mask.bit_count(),
            comparison_passed=True if expected.mask else None,
        )

    def finish(self) -> None:
        if self._pending:
            raise AssertionError("Unverified write effects: " + ", ".join(self._pending.values()))
