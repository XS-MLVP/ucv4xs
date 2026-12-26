"""Independent cycle checker for TLBFA.

Expected values come only from TLBFAReferenceModel.  Observed values are
decoded from the DUT monitor snapshot; the checker never feeds DUT outputs
back into the model.  Each compared field is checked separately so the first
mismatch identifies a concrete output field and cycle context.
"""

from __future__ import annotations

from toffee import Scoreboard

from suites.memblock.mmu.testbenches.tlbfa.env.ucagent.model import ExpectedOutputs
from suites.memblock.mmu.testbenches.tlbfa.env.ucagent.transactions import OUTPUT_WIDTHS, PAYLOAD_FIELDS


class TLBFAChecker:
    """Compare independent expected outputs with decoded DUT snapshots."""

    def __init__(self, ut_check=None):
        self.ut_check = ut_check
        self._scoreboards: dict[str, Scoreboard] = {}

    def _unit_for(self, units, field: str, group: str):
        if not units:
            return None
        if field in units:
            return units[field]
        if group in units:
            return units[group]
        if group in ("payload", "read"):
            return units.get("read")
        return None

    def _check_field(self, units, field: str, expected, actual, group: str):
        unit = self._unit_for(units, field, group)
        if unit is not None and self.ut_check is not None:
            self.ut_check(unit, expected=expected, actual=actual)
            return
        scoreboard = self._scoreboards.get(field)
        if scoreboard is None:
            scoreboard = Scoreboard(f"TLBFA-{field}")
            self._scoreboards[field] = scoreboard
        scoreboard.check(expected=expected, actual=actual)

    def _check_width(self, field: str, expected_width: int, sampled_width):
        name = f"TLBFA-{field}-width"
        scoreboard = self._scoreboards.get(name)
        if scoreboard is None:
            scoreboard = Scoreboard(name)
            self._scoreboards[name] = scoreboard
        scoreboard.check(expected=expected_width, actual=sampled_width)

    def check_cycle(
        self,
        expected: ExpectedOutputs,
        actual: dict[str, int],
        units=None,
        sampled_widths: dict[str, int] | None = None,
    ):
        """Check one post-edge cycle against the model prediction.

        - every sampled output field must match its specification width when
          sampled_widths is supplied; width failure is kept separate from value
          comparison and expected values retain specification precision;
        - multi_hit is checked every active cycle (must be 0 without a valid
          read in the previous cycle);
        - hit and payload are checked for every valid read (payload only on hit);
        - touch_valid is checked every cycle and touch_bits only when announced.
        """
        if sampled_widths is not None:
            for field, spec_width in OUTPUT_WIDTHS.items():
                self._check_width(field, spec_width, sampled_widths.get(field))
        self._check_field(
            units, "multi_hit", expected.multi_hit, actual["multi_hit"], "read"
        )
        if expected.read_valid:
            self._check_field(units, "hit", expected.hit, actual["hit"], "read")
            if expected.hit == 1:
                for field in PAYLOAD_FIELDS:
                    self._check_field(
                        units,
                        field,
                        getattr(expected, field),
                        actual[field],
                        "payload",
                    )
        self._check_field(
            units, "touch_valid", expected.touch_valid, actual["touch_valid"], "touch"
        )
        if expected.touch_valid == 1:
            self._check_field(
                units, "touch_bits", expected.touch_bits, actual["touch_bits"], "touch"
            )
