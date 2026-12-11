"""Check planned leaf observation windows against explicit input-side expectations."""

from collections import deque
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from toffee import Scoreboard

from .coverage.l2_slice2_pipeline import CHECK_FIELDS, FieldComparison, MonitorSnapshot
from .model import window_clock_position
from .transactions import Phase


@dataclass(frozen=True)
class WindowPlan:
    phase: Phase
    inputs: Mapping[str, int]
    outputs: Mapping[str, int | None]

    def __post_init__(self):
        fields = {field for group in CHECK_FIELDS.values() for field in group}
        if self.outputs.keys() != fields:
            raise ValueError("Window expectation must account for every declared output field")
        if any(value is None for name, value in self.outputs.items() if name != "mbist_outdata"):
            raise ValueError("Only the initial readback word can be left unspecified")
        object.__setattr__(self, "inputs", MappingProxyType(dict(self.inputs)))
        object.__setattr__(self, "outputs", MappingProxyType(dict(self.outputs)))


class WindowChecker:
    """The only consumer of frames, with exactly one comparison per obligation.

    The contract does not expose true target acceptance or response identity.
    The units of completion here are planned observation windows.
    """

    def __init__(self, scoreboard: Scoreboard, coverage=None):
        self._scoreboard = scoreboard
        self._coverage = coverage
        self._pending: deque[WindowPlan] = deque()
        self._last: MonitorSnapshot | None = None
        self._known_readback = False
        self._sealed = False
        self.failed = False

    def plan(self, *windows: WindowPlan) -> None:
        if self._sealed or self.failed:
            raise RuntimeError("The window checker is closed")
        if self._pending:
            raise RuntimeError("An observation operation already has pending windows")
        if not windows:
            raise ValueError("An observation operation needs a window plan")
        self._pending.extend(windows)

    def consume(self, frame: MonitorSnapshot) -> None:
        try:
            self._consume(frame)
        except Exception:
            self.failed = True
            raise

    def _consume(self, frame: MonitorSnapshot) -> None:
        if not self._pending:
            raise AssertionError(f"Unexpected observation {frame.ordinal} ({frame.phase})")
        plan = self._pending[0]
        if frame.phase != plan.phase:
            raise AssertionError(f"Window {frame.ordinal} expected {plan.phase}, observed {frame.phase}")
        previous = self._last
        if previous is None:
            if frame.ordinal != 1 or frame.phase == "POST":
                raise AssertionError("The first observation must start a low-phase window")
        elif frame.ordinal != previous.ordinal + 1 or frame.timestamp <= previous.timestamp:
            raise AssertionError(f"Window {frame.ordinal} is duplicate, missing or out of order")
        elif frame.phase == "POST":
            if (
                previous.phase != "PRE"
                or frame.edge != previous.edge
                or (frame.timestamp >> 32) != (previous.timestamp >> 32) + 1
            ):
                raise AssertionError("POST must be the first rising edge after its PRE")
        elif previous.phase == "PRE":
            raise AssertionError("Missing POST for the previous PRE")
        elif frame.edge != previous.edge + (frame.phase == "PRE"):
            raise AssertionError("Unexpected clock edge between low-phase windows")

        half_tick = frame.timestamp >> 32
        expected_edge, expected_clock = window_clock_position(plan.phase, half_tick)
        if frame.edge != expected_edge:
            raise AssertionError(
                f"{plan.phase} at native half-tick {half_tick} expected edge "
                f"{expected_edge}, observed {frame.edge}"
            )
        inputs = dict(plan.inputs, clock=expected_clock)
        if inputs.keys() != frame.pins.keys() - plan.outputs.keys():
            raise AssertionError("Window plan does not account for every monitored input")
        self._scoreboard.check(
            expected=inputs, actual={name: frame.pins[name] for name in inputs},
        )
        if frame.phase == "POST":
            self._scoreboard.check(
                expected={name: previous.pins[name] for name in plan.inputs},
                actual={name: frame.pins[name] for name in plan.inputs},
            )

        outputs = {name: value for name, value in plan.outputs.items() if value is not None}
        # The accepted static design allows power-up readback to remain
        # unspecified until an active edge (document lines 157–169, 175–189).
        active = inputs["mbist_all"] or (
            inputs["mbist_req"] and 0x35 <= inputs["mbist_array"] <= 0x46
        )
        require_readback = self._known_readback or (frame.phase == "POST" and active)
        if require_readback and "mbist_outdata" not in outputs:
            raise AssertionError("A known-history window requires an explicit readback comparison")
        actual = {name: frame.pins[name] for name in outputs}
        comparisons = tuple(
            FieldComparison(
                frame, checkpoint, {name: actual[name] == outputs[name] for name in fields if name in outputs},
                "candidate",
            )
            for checkpoint, fields in CHECK_FIELDS.items()
        )
        self._scoreboard.check(expected=outputs, actual=actual)
        if self._coverage is not None:
            self._coverage.sample(frame, comparisons)

        self._pending.popleft()
        self._last = frame
        self._known_readback = "mbist_outdata" in outputs

    def finish(self) -> None:
        if self._pending:
            phases = ", ".join(window.phase for window in self._pending)
            raise AssertionError(f"Unobserved planned windows: {phases}")
        if self._last is None:
            raise AssertionError("No observation windows were checked")
        self._sealed = True
