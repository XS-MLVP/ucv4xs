"""Independent per-lane reference model for the WbDataPath register slice.

The model is driven only by the *edge-before input history* and the fixed lane
map from the independent design document; it never reads DUT outputs or DUT
internals to form an expected value.  Per lane it models three registers:

* ``wb0`` write enable: next = input ``wen`` on a non-reset rising edge; an
  asynchronous reset clears it immediately.
* ``wb0`` payload (``pdest``/``data``): updated only when input ``wen=1`` at the
  rising edge, otherwise held; reset does not clear it.
* ``wb1`` data: updated from the *pre-edge* ``wb0`` payload when the pre-edge
  ``wb0 wen`` is 1, otherwise held; reset does not clear it.

After reset the ``wb0`` payload and ``wb1`` data are undefined, so they stay
``None`` until a real capture makes them known.  ``None`` expectations are not
compared, avoiding a false zero expectation.
"""

from dataclasses import dataclass, field

from .bundle import LANES


@dataclass(frozen=True)
class LaneExpectation:
    wb0_wen: int
    wb0_pdest: "int | None"
    wb0_data: "int | None"
    wb1_data: "int | None"
    wb1_known: bool


@dataclass(frozen=True)
class CycleExpectation:
    phase: str
    lanes: tuple

    def lane(self, index: int) -> LaneExpectation:
        return self.lanes[index]


@dataclass
class _LaneState:
    wb0_wen: int = 0
    wb0_pdest: "int | None" = None
    wb0_data: "int | None" = None
    wb1_data: "int | None" = None
    pending_wb1: list = field(default_factory=list)

    @property
    def wb0_known(self) -> bool:
        return self.wb0_data is not None

    @property
    def wb1_known(self) -> bool:
        return self.wb1_data is not None


class WbDataPathReferenceModel:
    """Seven independent one-cycle/two-cycle lane models plus obligations."""

    def __init__(self):
        self._lanes = [_LaneState() for _ in LANES]
        self.reset_count = 0
        self.injected = [0] * len(LANES)
        self.checked_wb0 = [0] * len(LANES)
        self.checked_wb1 = [0] * len(LANES)
        self.cancelled = [0] * len(LANES)

    def assert_reset(self):
        """Apply the asynchronous reset-clear of the seven ``wb0`` enables."""

        self.reset_count += 1
        for index, lane in enumerate(self._lanes):
            if lane.wb0_wen and lane.pending_wb1:
                self.cancelled[index] += len(lane.pending_wb1)
                lane.pending_wb1.clear()
            lane.wb0_wen = 0

    def release_reset(self):
        """Record reset release; the next edge resumes normal sampling."""

    def step(self, requests, *, phase: str = "posedge", reset_asserted: bool = False):
        """Advance one rising edge and return the expected post-edge values.

        ``requests`` is the per-lane input tuple present *before* this edge.
        When ``reset_asserted`` is true the asynchronous reset already cleared
        every ``wb0`` enable, so the edge holds instead of capturing; legal
        stimulus keeps ``wen=0`` during reset (the contract is audited by the
        input-contract check, not silently repaired here).
        """

        expectations = []
        for index, request in enumerate(requests):
            state = self._lanes[index]
            pre_wen = state.wb0_wen
            pre_data = state.wb0_data

            if reset_asserted:
                new_wen = 0
                new_pdest = state.wb0_pdest
                new_data = state.wb0_data
            else:
                new_wen = request.wen
                if request.wen:
                    new_pdest = request.pdest
                    new_data = request.data
                    self.injected[index] += 1
                    state.pending_wb1.append(request.data)
                else:
                    new_pdest = state.wb0_pdest
                    new_data = state.wb0_data

            if pre_wen:
                if not state.pending_wb1:
                    raise AssertionError(
                        f"lane {LANES[index]} pre-edge wb0 wen=1 without a pending write"
                    )
                expected_wb1 = state.pending_wb1.pop(0)
                if pre_data is not None and expected_wb1 != pre_data:
                    raise AssertionError(
                        f"lane {LANES[index]} pending wb1 data {expected_wb1:#x} "
                        f"!= pre-edge wb0 data {pre_data:#x}"
                    )
                new_wb1 = expected_wb1
            else:
                expected_wb1 = None
                new_wb1 = state.wb1_data

            state.wb0_wen = new_wen
            state.wb0_pdest = new_pdest
            state.wb0_data = new_data
            state.wb1_data = new_wb1

            expectations.append(
                LaneExpectation(
                    wb0_wen=new_wen,
                    wb0_pdest=new_pdest,
                    wb0_data=new_data,
                    wb1_data=expected_wb1,
                    wb1_known=pre_wen,
                )
            )
        return CycleExpectation(phase=phase, lanes=tuple(expectations))

    def reset_expectation(self):
        """Expected post-assertion values without advancing a clock edge."""

        expectations = []
        for state in self._lanes:
            expectations.append(
                LaneExpectation(
                    wb0_wen=0,
                    wb0_pdest=state.wb0_pdest,
                    wb0_data=state.wb0_data,
                    wb1_data=state.wb1_data,
                    wb1_known=state.wb1_data is not None,
                )
            )
        return CycleExpectation(phase="reset_assert", lanes=tuple(expectations))

    def mark_checked(self, expectation: CycleExpectation):
        """Account compared obligations after a passing comparison."""

        for index, lane in enumerate(expectation.lanes):
            if lane.wb0_wen:
                self.checked_wb0[index] += 1
            if lane.wb1_known:
                self.checked_wb1[index] += 1

    def pending(self):
        return [len(lane.pending_wb1) for lane in self._lanes]

    def outstanding(self):
        """Writes captured at wb0 that have not yet reached/checked at wb1."""

        return sum(len(lane.pending_wb1) for lane in self._lanes)

    def assert_settled(self):
        """Raise unless every injected write reached wb1 or was reset-cancelled."""

        problems = []
        for index, lane_name in enumerate(LANES):
            if self.pending()[index]:
                problems.append(
                    f"{lane_name}: {self.pending()[index]} write(s) still pending at wb1"
                )
            accounted = self.checked_wb1[index] + self.cancelled[index]
            if accounted != self.injected[index]:
                problems.append(
                    f"{lane_name}: injected={self.injected[index]} "
                    f"wb1_checked={self.checked_wb1[index]} "
                    f"reset_cancelled={self.cancelled[index]}"
                )
            if self.checked_wb0[index] != self.injected[index]:
                problems.append(
                    f"{lane_name}: injected={self.injected[index]} "
                    f"wb0_checked={self.checked_wb0[index]} "
                    f"reset_cancelled={self.cancelled[index]}"
                )
        if problems:
            raise AssertionError("unsettled WbDataPath obligations: " + "; ".join(problems))

    def stats(self):
        return {
            "reset_count": self.reset_count,
            "injected": tuple(self.injected),
            "checked_wb0": tuple(self.checked_wb0),
            "checked_wb1": tuple(self.checked_wb1),
            "cancelled": tuple(self.cancelled),
            "pending": tuple(self.pending()),
        }
