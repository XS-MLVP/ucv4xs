"""Per-edge checker for WbDataPath.

The checker owns the independent reference model and compares every sampled
``posedge`` cycle, all seven lanes at once, against it.  ``wb0`` write enable is
compared every edge; ``wb0`` payload is compared whenever a value is known
(captured or held), and ``wb1`` data only on the edge where the pre-edge
``wb0 wen`` selects an update.  ``wb1`` has no dedicated valid/pdest port, so no
field is fabricated for it.

Input-contract violations (``wen=1`` while reset is asserted, or an unstable
edge) are stimulus errors and are reported as such; they do not become a DUT
functional failure.
"""

from toffee import Scoreboard

from .bundle import LANES
from .model import WbDataPathReferenceModel
from .transactions import requests_from_snapshot


class InputContractError(AssertionError):
    """The stimulus violated R-INPUT-CONTRACT; the sample is invalid."""


class WbDataPathChecker:
    """All-lane per-cycle checker backed by a Toffee ``Scoreboard``."""

    def __init__(self):
        self.model = WbDataPathReferenceModel()
        self.scoreboard = Scoreboard("WbDataPathCycle", compare=self._compare)
        self.input_contract_violations = 0

    def _audit_input_contract(self, snapshot) -> None:
        if snapshot.reset and any(snapshot.req_wen):
            self.input_contract_violations += 1
            raise InputContractError(
                f"R-INPUT-CONTRACT violation at tick {snapshot.tick} "
                f"({snapshot.phase}): wen asserted during reset "
                f"{snapshot.req_wen}"
            )

    def check_cycle(self, snapshot, *, reset_asserted=None):
        """Compare one rising-edge snapshot and account its obligations."""

        self._audit_input_contract(snapshot)
        if reset_asserted is None:
            reset_asserted = bool(snapshot.reset)
        expected = self.model.step(
            requests_from_snapshot(snapshot),
            phase=snapshot.phase,
            reset_asserted=reset_asserted,
        )
        self.scoreboard.check(expected=expected, actual=snapshot)
        self.model.mark_checked(expected)
        return expected

    def check_reset_assert(self, snapshot):
        """Compare the immediate asynchronous-reset observation (no clock edge)."""

        self._audit_input_contract(snapshot)
        self.model.assert_reset()
        expected = self.model.reset_expectation()
        self.scoreboard.check(expected=expected, actual=snapshot)
        return expected

    def finish(self):
        """Raise unless every injected write is settled (or reset-cancelled)."""

        if self.input_contract_violations:
            raise InputContractError(
                f"{self.input_contract_violations} input-contract violation(s) "
                "invalidated this run"
            )
        self.model.assert_settled()

    def _compare(self, expected, actual) -> None:
        if len(expected.lanes) != len(LANES):
            raise AssertionError("expectation lane count mismatch")
        for index, lane_name in enumerate(LANES):
            lane = expected.lanes[index]
            if actual.wb0_wen[index] != lane.wb0_wen:
                raise AssertionError(
                    f"{lane_name} wb0 wen mismatch at tick {actual.tick} "
                    f"({expected.phase}): expected={lane.wb0_wen} "
                    f"actual={actual.wb0_wen[index]}"
                )
            if lane.wb0_data is not None:
                if actual.wb0_pdest[index] != lane.wb0_pdest:
                    raise AssertionError(
                        f"{lane_name} wb0 pdest mismatch at tick {actual.tick} "
                        f"({expected.phase}): expected={lane.wb0_pdest:#x} "
                        f"actual={actual.wb0_pdest[index]:#x}"
                    )
                if actual.wb0_data[index] != lane.wb0_data:
                    raise AssertionError(
                        f"{lane_name} wb0 data mismatch at tick {actual.tick} "
                        f"({expected.phase}): expected={lane.wb0_data:#x} "
                        f"actual={actual.wb0_data[index]:#x}"
                    )
            if lane.wb1_known and lane.wb1_data is not None:
                if actual.wb1_data[index] != lane.wb1_data:
                    raise AssertionError(
                        f"{lane_name} wb1 data mismatch at tick {actual.tick} "
                        f"({expected.phase}): expected={lane.wb1_data:#x} "
                        f"actual={actual.wb1_data[index]:#x}"
                    )

    def stats(self):
        return dict(self.model.stats())
