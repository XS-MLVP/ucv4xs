"""Functional coverage for checked, stable PrefetchReceiver windows.

The groups follow the known two-state leaf interface described in the
design and verification specifications. The default Toffee goals apply.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef

# Keep these names importable for the existing coverage callers.
from .transactions import StableWindow, WindowOutputs


# Traceability for deferred scenarios, with closure criteria in the specifications.
DEFERRED_CHECKPOINTS = {
    "CK-OPEN-CONTRACT": "CASE-OPEN-CONTRACT",
    "CK-OPEN-PARENT": "CASE-OPEN-PARENT",
    "CK-OPEN-X": "CASE-OPEN-X",
    "CK-OPEN-EXEC": "CASE-OPEN-EXEC",
}


_CONTROL_BINS = {pair: Bin.values(pair) for pair in ("00", "01", "10", "11")}
_ADDRESS_VECTORS = {
    "zero": 0,
    "ones": (1 << 64) - 1,
    **{f"bit_{bit}": 1 << bit for bit in range(64)},
}
_ADDRESS_BINS = {name: Bin.values(value) for name, value in _ADDRESS_VECTORS.items()}
_ADDRESS_VALUES = frozenset(_ADDRESS_VECTORS.values())
_SOURCE_BINS = {f"source_{code:02d}": Bin.values(code) for code in range(32)}
_TRANSITIONS = ("11_to_01", "01_to_11", "11_to_10", "10_to_11")


VALID_COVERAGE = CoverGroupDef(
    "COV-VALID",
    (
        CoverPointDef(
            "control",
            _CONTROL_BINS,
            description="CK-VALID",
        ),
    ),
    description="CASE-VALID / P-VALID: applied control pair",
)

ADDRESS_COVERAGE = CoverGroupDef(
    "COV-ADDRESS",
    (
        CoverPointDef(
            "address",
            _ADDRESS_BINS,
            description="CK-ADDRESS",
        ),
        CoverPointDef("control", _CONTROL_BINS),
    ),
    crosses=(
        CrossDef(
            "address_by_control",
            ("address", "control"),
            description="CK-ADDRESS / CASE-ADDRESS: 66 address vectors by four controls",
        ),
    ),
    description="CASE-ADDRESS / P-ADDRESS: applied address vector",
)

SOURCE_COVERAGE = CoverGroupDef(
    "COV-SOURCE",
    (
        CoverPointDef(
            "source",
            _SOURCE_BINS,
            description="CK-SOURCE",
        ),
        CoverPointDef("control", _CONTROL_BINS),
    ),
    crosses=(
        CrossDef(
            "source_by_control",
            ("source", "control"),
            description="CK-SOURCE / CASE-SOURCE: 32 source encodings by four controls",
        ),
    ),
    description="CASE-SOURCE / P-SOURCE: applied five-bit code",
)

CONCURRENT_COVERAGE = CoverGroupDef(
    "COV-CONCURRENT",
    (
        CoverPointDef(
            "transition",
            {name: Bin.values(name) for name in _TRANSITIONS},
            description="CK-COVER-CONCURRENT",
        ),
    ),
    description=(
        "CASE-CONCURRENT / P-VALID / P-ADDRESS / P-SOURCE: adjacent control transitions "
        "with all three payloads changed"
    ),
)


def _known_value(value: int, width: int) -> bool:
    return type(value) in (int, bool) and 0 <= value < 1 << width


class PrefetchReceiverCoverage:
    """Own one set of manual Toffee groups for a single monitor stream."""

    def __init__(self, *, capture: bool = True):
        self._groups = {
            definition.name: definition.instantiate(definition.name, capture=capture)
            for definition in (
                VALID_COVERAGE, ADDRESS_COVERAGE, SOURCE_COVERAGE, CONCURRENT_COVERAGE
            )
        }
        self._last_index = -1
        self._previous = None

    def sample_checked_window(self, window: StableWindow, *, expected: WindowOutputs) -> None:
        """Sample once in the monitor consumer, after all four fields are compared.

        The consumer supplies the captured applied inputs and outputs together,
        with expected values calculated independently of the observed outputs.
        Allocate an index at every stable observation, including failed windows,
        so an omitted comparison leaves a gap. Keep one instance per stream.
        """
        if type(window.index) is not int or window.index <= self._last_index:
            raise ValueError(f"Repeated or out-of-order stable window {window.index!r}")

        previous = self._previous if window.index == self._last_index + 1 else None
        self._last_index = window.index
        self._previous = None

        for field, width in (("enable", 1), ("recv_valid", 1), ("address", 64), ("source", 5)):
            value = getattr(window, field)
            if not _known_value(value, width):
                raise ValueError(f"Window {window.index} input {field} is not a known {width}-bit value")

        for field, width in (("valid", 1), ("tag", 32), ("set_index", 10), ("source", 5)):
            actual = getattr(window.observed, field)
            predicted = getattr(expected, field)
            if not _known_value(predicted, width):
                raise ValueError(f"Window {window.index} expected {field} exceeds the known {width}-bit domain")
            if not _known_value(actual, width) or actual != predicted:
                raise AssertionError(
                    f"Window {window.index} output {field}: expected {predicted:#x}, got {actual!r}"
                )

        control = f"{int(window.enable)}{int(window.recv_valid)}"
        self._groups["COV-VALID"].sample({"control": control})
        if window.address in _ADDRESS_VALUES:
            self._groups["COV-ADDRESS"].sample({"address": window.address, "control": control})
        self._groups["COV-SOURCE"].sample({"source": window.source, "control": control})

        # Bin eligibility uses the candidate address layout and applied inputs.
        payload = ((window.address >> 16) & 0xFFFFFFFF, (window.address >> 6) & 0x3FF, window.source)
        if previous is not None:
            prior_control, prior_payload = previous
            transition = f"{prior_control}_to_{control}"
            if transition in _TRANSITIONS and all(
                old != new for old, new in zip(prior_payload, payload, strict=True)
            ):
                self._groups["COV-CONCURRENT"].sample({"transition": transition})
        self._previous = (control, payload)

    def report(self) -> dict:
        """Read each group's local Toffee report."""
        return {name: group.report() for name, group in self._groups.items()}
