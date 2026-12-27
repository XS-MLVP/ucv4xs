"""Check planned leaf observation windows against explicit input-side expectations."""

from collections import deque
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from toffee import Scoreboard

from .coverage.l2_slice2_pipeline import (
    CHECK_FIELDS,
    INTERFACE_PORTS,
    FieldComparison,
    MonitorSnapshot,
)
from .model import window_clock_position
from .transactions import Phase, TransactionContractError

_OUTPUT_FIELDS = frozenset(
    name for name, (direction, _) in INTERFACE_PORTS.items() if direction == "output"
)
_INPUT_FIELDS = frozenset(
    name
    for name, (direction, _) in INTERFACE_PORTS.items()
    if direction == "input" and name != "clock"
)


@dataclass(frozen=True)
class WindowPlan:
    phase: Phase
    inputs: Mapping[str, int]
    outputs: Mapping[str, int | None]

    def __post_init__(self):
        if self.phase not in ("PRE", "POST", "MID", "ASSERT", "RELEASE"):
            raise TransactionContractError(f"Unknown observation phase: {self.phase!r}")
        if self.outputs.keys() != _OUTPUT_FIELDS:
            missing = sorted(_OUTPUT_FIELDS - self.outputs.keys())
            extra = sorted(self.outputs.keys() - _OUTPUT_FIELDS)
            raise TransactionContractError(
                f"Window expectation must account for every declared output field "
                f"(missing={missing}, extra={extra})"
            )
        if self.inputs.keys() != _INPUT_FIELDS:
            missing = sorted(_INPUT_FIELDS - self.inputs.keys())
            extra = sorted(self.inputs.keys() - _INPUT_FIELDS)
            raise TransactionContractError(
                f"Window expectation must account for every driven input field "
                f"(missing={missing}, extra={extra})"
            )
        if any(value is None for name, value in self.outputs.items() if name != "mbist_outdata"):
            raise TransactionContractError("Only the initial readback word can be left unspecified")
        for group in (self.inputs, self.outputs):
            for name, value in group.items():
                if value is None and name == "mbist_outdata":
                    continue
                width = INTERFACE_PORTS[name][1]
                if type(value) is not int or not 0 <= value < 1 << width:
                    raise TransactionContractError(f"{name}={value!r} does not fit {width} bits")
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
        self._checked_windows = 0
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
            expected=inputs,
            actual={name: frame.pins[name] for name in inputs},
        )
        if frame.phase == "POST":
            self._scoreboard.check(
                expected={name: previous.pins[name] for name in plan.inputs},
                actual={name: frame.pins[name] for name in plan.inputs},
            )

        outputs = {name: value for name, value in plan.outputs.items() if value is not None}
        # The accepted static design allows power-up readback to remain
        # unspecified until an active edge (design lines 139-144 and 197).
        active = inputs["mbist_all"] or (
            inputs["mbist_req"] and 0x35 <= inputs["mbist_array"] <= 0x46
        )
        require_readback = self._known_readback or (frame.phase == "POST" and active)
        if require_readback and "mbist_outdata" not in outputs:
            raise AssertionError("A known-history window requires an explicit readback comparison")
        actual = {name: frame.pins[name] for name in outputs}
        comparisons = tuple(
            FieldComparison(
                frame,
                checkpoint,
                {
                    name: actual[name] == outputs[name]
                    for name in fields
                    if name in outputs
                },
                "candidate",
            )
            for checkpoint, fields in CHECK_FIELDS.items()
        )

        # Preserve the checker's first mismatch while still recording the same
        # window's reached/checked coverage disposition.
        comparison_error = None
        try:
            self._scoreboard.check(expected=outputs, actual=actual)
        except AssertionError as error:
            comparison_error = error
        if self._coverage is not None:
            try:
                self._coverage.sample(frame, comparisons)
            except Exception:
                if comparison_error is None:
                    raise
        if comparison_error is not None:
            raise comparison_error

        self._pending.popleft()
        self._last = frame
        self._known_readback = "mbist_outdata" in outputs
        self._checked_windows += 1

    def finish(self) -> int:
        """Seal the ledger and return the number of compared windows.

        This count is observation completion only.  It is not a count of
        accepted, responded, or completed product transactions.
        """
        if self.failed:
            raise AssertionError("Cannot finish the window checker after a failed comparison")
        if self._pending:
            phases = ", ".join(window.phase for window in self._pending)
            raise AssertionError(f"Unobserved planned windows: {phases}")
        if self._last is None:
            raise AssertionError("No observation windows were checked")
        self._sealed = True
        return self._checked_windows
