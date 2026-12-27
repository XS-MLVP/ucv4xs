"""Declarative functional coverage for the L2Slice_2 leaf pipeline.

The model is bound to the current public-9b0eeb0a5 / DefaultConfig contract in
``ut_project/docs/spec/design/l2_slice2_pipeline.md`` and
``ut_project/docs/spec/verification/l2_slice2_pipeline.md``.  It covers the five
known-value dynamic checkpoints and keeps the static interface checkpoint and
the six OPEN checkpoints as explicit, non-credited dispositions.

Use the project-qualified entry point ``ut_project.coverage.l2_slice2_pipeline``.
The coverage directory is a namespace so the top-level Python ``coverage`` tool
keeps its regular package entry point.

Each positive-weight point uses Toffee's default goal and hit threshold.
Finite crosses are represented by points with one bin per eligible cell.  The
collector classifies a sample from observed pins and proven history, never from
a test or scenario label.  Formal groups are isolated in ``GROUPS``; no
capture-disabled self-test group is registered as DUT credit.

The fixtures and SC-*-KNOWN stimulus in the verification specification call
``L2SliceCoverage.sample(snapshot, comparisons)`` in the sole monitor consumer
immediately after that window's field comparisons.  Replays and checker
controls use ``native=False`` and therefore never hit formal bins.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from itertools import product
from types import MappingProxyType
from typing import Literal

from toffee import Bin, CoverGroupDef, CoverPointDef


INTERFACE = "CK-INTERFACE"
SELECT = "CK-SELECT"
PAYLOAD = "CK-PAYLOAD"
ACK = "CK-ACK"
RETURN = "CK-RETURN"
RESET = "CK-RESET"

# Dynamic checkpoints whose bins are sampled only after the matching physical
# output fields have been compared in the same monitor window.
CHECKPOINTS = MappingProxyType({
    SELECT: "SC-SELECT-KNOWN / P-SELECT / G-SELECT / COV-SELECT",
    PAYLOAD: "SC-PAYLOAD-KNOWN / P-PAYLOAD / G-PAYLOAD / COV-PAYLOAD",
    ACK: "SC-ACK-KNOWN / P-ACK / G-ACK / COV-ACK",
    RETURN: "SC-RETURN-KNOWN / P-RETURN / G-RETURN / COV-RETURN",
    RESET: "SC-RESET-KNOWN / P-RESET / G-RESET / COV-RESET",
})

STATIC_CHECKPOINTS = MappingProxyType({
    INTERFACE: "SC-INTERFACE-KNOWN / P-INTERFACE / G-INTERFACE",
})

# OPEN checkpoints are disposition records for the batch audit.  There is
# deliberately no diagnostic bin or product credit associated with them.
OPEN_CHECKPOINTS = MappingProxyType({
    "CK-OPEN-CTRL": "SC-CTRL-OPEN / OPEN-CTRL-01 / G-LIFECYCLE",
    "CK-OPEN-ACK": "SC-ACK-OPEN / OPEN-ACK-01 / G-LIFECYCLE",
    "CK-OPEN-DATA": "SC-DATA-OPEN / OPEN-DATA-01 / G-LIFECYCLE",
    "CK-OPEN-RESET": "SC-RESET-OPEN / OPEN-RESET-01 / G-LIFECYCLE",
    "CK-OPEN-X": "SC-X-OPEN / OPEN-X-01 / G-X",
    "CK-OPEN-EXEC": "SC-EXEC-OPEN / OPEN-EXEC-01 / G-EXEC",
})

COVERAGE_GROUPS = MappingProxyType({
    "G-INTERFACE": ("static", INTERFACE),
    "G-SELECT": ("formal", SELECT),
    "G-PAYLOAD": ("formal", PAYLOAD),
    "G-ACK": ("formal", ACK),
    "G-RETURN": ("formal", RETURN),
    "G-RESET": ("formal", RESET),
    "G-LIFECYCLE": ("deferred", "CK-OPEN-CTRL/CK-OPEN-ACK/CK-OPEN-DATA/CK-OPEN-RESET"),
    "G-X": ("deferred", "CK-OPEN-X"),
    "G-EXEC": ("deferred", "CK-OPEN-EXEC"),
})

# The project policy uses Toffee defaults for each positive-weight point and
# bin.  No point or bin is ignored, no weight is zeroed, and every cross is an
# explicit finite product with any exclusion justified at its definition.
COVERAGE_POLICY_NOTES = MappingProxyType({
    "goal": "Toffee default per positive-weight point; contract policy expects 100%",
    "hit_threshold": "Toffee default; no per-point override",
    "weight": "default positive weight for every Bin.values cell",
    "ignore": "none; no formal point or bin is ignored",
    "cross_scope": "explicit finite cells only; no unconstrained automatic cross",
    "sampling": "native monitor windows only after same-window candidate comparisons",
})

ROUTES = ("empty", "route0", "route1", "broadcast")
SELECTIONS = ROUTES[:3]
BITS = ("0", "1")
PAIRS = ("00", "01", "10", "11")
ALL_REQ_MODES = ("all0_req0", "all0_req1", "all1_req0", "all1_req1")
ARRAYS = tuple(f"0x{code:02x}" for code in range(128))
PHASES = ("POST", "MID")
ACTIVE = ("hold", "active")
READBACK = ("zero", "nonzero")
ADDRESS_VECTORS = ("zero", "max", "low_max", "high_start")
ADDRESS_CHANGES = ("high_only", "low_only")
BE_VECTORS = ("0x00", "0x01", "0x80", "0x81", "0xff")
DATA_BITS = (0, 136, 137, 147)
DATA_VECTORS = ("zero", "all_ones", *(f"bit{bit}" for bit in DATA_BITS))


class _Bins:
    """One integer code per diagnostic class or explicit cross cell."""

    def __init__(self, name, *axes, exclude=()):
        self.name = name
        self.axes = axes
        excluded = set(exclude)
        self.cells = {
            cell: code
            for code, cell in enumerate(product(*axes))
            if cell not in excluded
        }
        if not self.cells:
            raise ValueError(f"Coverage point {name} has no eligible bins")

    def definition(self, checkpoint):
        return CoverPointDef(
            self.name,
            {"__".join(cell): Bin.values(code) for cell, code in self.cells.items()},
            description=f"{checkpoint} / {CHECKPOINTS[checkpoint]} / {self.name}",
        )

    def encode(self, *cell):
        return self.cells[cell]


_SELECT = (
    _Bins("array_all_req_old_route", ARRAYS, BITS, BITS, ROUTES),
    _Bins("post_enables", PAIRS),
    _Bins("post_activity_ack", ACTIVE, ("dual_low", "any_high")),
    _Bins("mid_command_change", ROUTES),
    _Bins("all_without_req_active", ("active_broadcast",)),
)

_PAYLOAD = (
    _Bins("activity_enables", ACTIVE, PAIRS),
    _Bins("activity_all_req_enables", ALL_REQ_MODES, PAIRS),
    _Bins("all_without_req_payload", ("hold", "update")),
    _Bins("hold_route", ROUTES),
    _Bins("update_route_ack", ROUTES[1:], ("dual_low", "any_high")),
    _Bins("switch_route_without_enables", ROUTES[1:]),
    _Bins("write_address_vector", ROUTES[1:], ADDRESS_VECTORS),
    _Bins("read_address_vector", ROUTES[1:], ADDRESS_VECTORS),
    _Bins("write_address_change", ROUTES[1:], ADDRESS_CHANGES),
    _Bins("read_address_change", ROUTES[1:], ADDRESS_CHANGES),
    _Bins("mask_vector", ROUTES[1:], BE_VECTORS),
    _Bins("data_vector", ROUTES[1:], DATA_VECTORS),
    _Bins("mid_payload_change", ("addr", "addr_rd", "be", "indata")),
)

_ACK = (
    _Bins("sampled_req_child_ack_route", BITS, PAIRS, ROUTES),
    _Bins("mid_ack_transition", ("00_to_10", "10_to_11", "11_to_01", "01_to_00")),
    _Bins("req_withdrawal", ("before_mid_sampled",)),
    _Bins("dual_low_wait_length", ("one_edge", "three_edges")),
    _Bins("wait_with_command_payload_return", ("same_edge",)),
    _Bins("all_without_req_ack", ("sampled_q0",)),
)

_RETURN = (
    # An active POST cannot observe old->empty with current all=0: an empty
    # current array outside 0x35..0x46 makes activated false.  The excluded
    # cells are therefore unreachable rather than silently untested.
    _Bins(
        "old_new_selection_all",
        SELECTIONS,
        SELECTIONS,
        BITS,
        exclude=tuple((old, "empty", "0") for old in SELECTIONS),
    ),
    _Bins("hold_phase_old_selection", PHASES, SELECTIONS),
    _Bins("old_broadcast_selection", SELECTIONS),
    _Bins("first_active_empty", ("after_reset",)),
    _Bins("route1_high_11_zero", ("distinguishable",)),
    _Bins("ungated_transition", ("0_to_1", "1_to_0", "empty_to_empty")),
    _Bins("read_with_child_ack", ("route0", "route1")),
    _Bins("all_without_req_return", ("active",)),
)

_RESET = (
    _Bins("reset_activity_readback_history", BITS, ACTIVE, READBACK),
    _Bins("assert_with_live_command", ("nonzero",)),
    _Bins("release_with_activity", READBACK),
    _Bins("recovery", ("first_inactive", "first_active", "next_active")),
    _Bins("reset_all_without_req", ("observed",)),
)

_POINTS = MappingProxyType({
    SELECT: _SELECT,
    PAYLOAD: _PAYLOAD,
    ACK: _ACK,
    RETURN: _RETURN,
    RESET: _RESET,
})

# Formal groups only.  Their instances are what the Toffee runner reports in
# functional coverage JSON; auxiliary controls are intentionally not sampled
# through these groups.
FORMAL_GROUPS = MappingProxyType({
    SELECT: CoverGroupDef("select", tuple(p.definition(SELECT) for p in _SELECT)),
    PAYLOAD: CoverGroupDef("payload", tuple(p.definition(PAYLOAD) for p in _PAYLOAD)),
    ACK: CoverGroupDef("ack", tuple(p.definition(ACK) for p in _ACK)),
    RETURN: CoverGroupDef("return", tuple(p.definition(RETURN) for p in _RETURN)),
    RESET: CoverGroupDef("reset", tuple(p.definition(RESET) for p in _RESET)),
})

# Keep the legacy name used by the existing environment/checker integration.
GROUPS = FORMAL_GROUPS

# Explicit separation for optional capture=False local self-check groups.  The
# current contract has no such group because static interface and OPEN checks
# are completion dispositions, not dynamic functional bins.
AUXILIARY_GROUPS: Mapping[str, CoverGroupDef] = MappingProxyType({})


_PARENT_WIDTHS = {
    "clock": 1,
    "reset": 1,
    "mbist_array": 7,
    "mbist_all": 1,
    "mbist_req": 1,
    "mbist_writeen": 1,
    "mbist_readen": 1,
    "mbist_addr": 13,
    "mbist_addr_rd": 13,
    "mbist_be": 8,
    "mbist_indata": 148,
}
_CHILD_ACKS = ("toNextPipeline_0_ack", "toNextPipeline_1_ack")
_CHILD_WORDS = ("toNextPipeline_0_outdata", "toNextPipeline_1_outdata")
_INPUT_WIDTHS = _PARENT_WIDTHS | dict.fromkeys(_CHILD_ACKS, 1) | dict(zip(_CHILD_WORDS, (148, 137)))
_PARENT_PAYLOAD = ("mbist_addr", "mbist_addr_rd", "mbist_be", "mbist_indata")
_PARENT_COMMAND = ("mbist_array", "mbist_all", "mbist_writeen", "mbist_readen")
_STABLE_INPUTS = _INPUT_WIDTHS.keys() - {"clock"}


def _child_fields(*suffixes: str) -> tuple[str, ...]:
    return tuple(f"toNextPipeline_{route}_{field}" for route in range(2) for field in suffixes)


_ROUTE_FIELDS = _child_fields("array", "all")
_SELECT_FIELDS = _child_fields("array", "all", "writeen", "readen")
_ENABLE_FIELDS = _child_fields("writeen", "readen")
_ADDRESS_FIELDS = _child_fields("addr", "addr_rd")
_PAYLOAD_FIELDS = _child_fields("addr", "addr_rd", "be", "indata")
_REQ_FIELDS = _child_fields("req")
_ACK_FIELDS = (*_REQ_FIELDS, "mbist_ack")
_RETURN_FIELDS = ("mbist_outdata",)
_RESET_FIELDS = (*_SELECT_FIELDS, *_PAYLOAD_FIELDS, *_ACK_FIELDS, *_RETURN_FIELDS)
CHECK_FIELDS = MappingProxyType({
    SELECT: _SELECT_FIELDS,
    PAYLOAD: _PAYLOAD_FIELDS,
    ACK: _ACK_FIELDS,
    RETURN: _RETURN_FIELDS,
    RESET: _RESET_FIELDS,
})
_OUTPUT_WIDTHS = {"mbist_ack": 1, "mbist_outdata": 148}
for _route, _widths in enumerate(
    ((6, 1, 1, 1, 1, 10, 10, 8, 148), (7, 1, 1, 1, 1, 13, 13, 1, 137))
):
    for _suffix, _width in zip(
        ("array", "all", "req", "writeen", "readen", "addr", "addr_rd", "be", "indata"),
        _widths,
        strict=True,
    ):
        _OUTPUT_WIDTHS[f"toNextPipeline_{_route}_{_suffix}"] = _width
_PIN_WIDTHS = _INPUT_WIDTHS | _OUTPUT_WIDTHS
INTERFACE_PORTS = MappingProxyType({
    **{name: ("input", width) for name, width in _INPUT_WIDTHS.items()},
    **{name: ("output", width) for name, width in _OUTPUT_WIDTHS.items()},
})

# One explicit sampling or disposition route per design checkpoint.  Dynamic
# entries name the real monitor consumer and the physical fields compared in
# that same window; no entry grants product credit to an OPEN obligation.
SAMPLING_ENTRYPOINTS = MappingProxyType({
    INTERFACE: (
        "static build/export metadata comparison; no dynamic bin",
        tuple(INTERFACE_PORTS),
    ),
    SELECT: (
        "L2SliceCoverage.sample -> _sample_select; PRE/POST/MID monitor windows",
        _SELECT_FIELDS,
    ),
    PAYLOAD: (
        "L2SliceCoverage.sample -> _sample_payload; PRE/POST/MID monitor windows",
        _PAYLOAD_FIELDS,
    ),
    ACK: (
        "L2SliceCoverage.sample -> _sample_ack; PRE/POST/MID monitor windows",
        _ACK_FIELDS,
    ),
    RETURN: (
        "L2SliceCoverage.sample -> _sample_return; PRE/POST/MID monitor windows",
        _RETURN_FIELDS,
    ),
    RESET: (
        "L2SliceCoverage.sample -> _sample_reset; ASSERT/RELEASE and POST windows",
        _RESET_FIELDS,
    ),
    "CK-OPEN-CTRL": ("deferred; no legal producer contract or real launch witness", ()),
    "CK-OPEN-ACK": ("deferred; no acceptance, ownership, release or consumption witness", ()),
    "CK-OPEN-DATA": ("deferred; no storage commit, return identity or bit-semantics contract", ()),
    "CK-OPEN-RESET": ("deferred; no platform cancellation or recovery contract", ()),
    "CK-OPEN-X": ("deferred; no four-state preservation or initialization contract", ()),
    "CK-OPEN-EXEC": ("deferred; current signed build/run/full coverage evidence not yet acquired", ()),
})

# Point-level validity and comparison contract.  The collector applies these
# conditions before a bin can hit; the specification still owns the legal
# diagnostic history and the completion obligation.
POINT_VALIDITY = MappingProxyType({
    SELECT: (
        "SC-SELECT-KNOWN",
        ("POST", "MID"),
        "native window, reset=0, known inputs, and a previously proven command",
        "same-window SELECT comparison plus joint payload-address and ACK-req checks",
        "CHECK_FIELDS[CK-SELECT] / _sample_select",
    ),
    PAYLOAD: (
        "SC-PAYLOAD-KNOWN",
        ("POST", "MID"),
        "native window, reset=0, known inputs, proven SELECT enables, and known payload history when holding",
        "same-window PAYLOAD comparison plus joint SELECT enable/route checks",
        "CHECK_FIELDS[CK-PAYLOAD] / _sample_payload",
    ),
    ACK: (
        "SC-ACK-KNOWN",
        ("PRE", "POST", "MID"),
        "native window, reset=0, known parent req and child ACK pins, with a known sampled-q history",
        "same-window ACK comparison; post windows additionally require matching SELECT when deriving route",
        "CHECK_FIELDS[CK-ACK] / _sample_ack",
    ),
    RETURN: (
        "SC-RETURN-KNOWN",
        ("POST", "MID"),
        "native window, reset=0, known child words, proven old command, and known readback history for hold bins",
        "same-window RETURN comparison and joint SELECT match for active-source bins",
        "CHECK_FIELDS[CK-RETURN] / _sample_return",
    ),
    RESET: (
        "SC-RESET-KNOWN",
        ("ASSERT", "RELEASE", "POST"),
        "native reset transition or POST window with known prior command/readback history",
        "same-window RESET comparison of all 20 outputs; reset activity/readback bins also require known history",
        "CHECK_FIELDS[CK-RESET] / _sample_reset",
    ),
})


@dataclass(frozen=True)
class MonitorSnapshot:
    """One stable, all-channel read from the existing monitor.

    The adapter gives every observation a contiguous ordinal and a native
    timestamp.  PRE names the upcoming rising edge, POST names that same edge,
    and MID/ASSERT/RELEASE name the most recent rising edge.  Use
    ``native=False`` for replay, controls, and selftests.  Unknown pin values
    are ``None``.
    """

    ordinal: int
    edge: int
    timestamp: int
    phase: Literal["PRE", "POST", "MID", "ASSERT", "RELEASE"]
    pins: Mapping[str, int | None]
    native: bool

    def __post_init__(self):
        pins = dict(self.pins)
        missing = _PIN_WIDTHS.keys() - pins.keys()
        if missing:
            raise ValueError(f"Missing monitored L2Slice_2 pins: {sorted(missing)}")
        for name, width in _PIN_WIDTHS.items():
            value = pins[name]
            if value is None:
                continue
            if not isinstance(value, int) or not 0 <= value < 1 << width:
                raise ValueError(f"{name}={value!r} does not fit the observed {width}-bit port")
            pins[name] = int(value)
        if self.phase not in ("PRE", "POST", "MID", "ASSERT", "RELEASE"):
            raise ValueError(f"Unknown monitor phase: {self.phase}")
        object.__setattr__(self, "pins", MappingProxyType(pins))


@dataclass(frozen=True)
class FieldComparison:
    """Field results returned by the checker for this same object and window.

    ``results`` maps each actually compared pin to ``True`` (equal) or
    ``False`` (different).  A skipped field is absent.  Use
    ``basis='candidate'`` only for the known-value DUT comparison.  Replayed
    controls have ``basis='control'``.
    """

    snapshot: MonitorSnapshot
    checkpoint: str
    results: Mapping[str, bool]
    basis: Literal["candidate", "control"]

    def __post_init__(self):
        results = dict(self.results)
        if results.keys() - _OUTPUT_WIDTHS.keys() or any(
            type(value) is not bool for value in results.values()
        ):
            raise ValueError("Field comparisons must report Boolean results for physical output pins")
        object.__setattr__(self, "results", MappingProxyType(results))


@dataclass(frozen=True)
class CoverageObservation:
    reached: frozenset[str] = frozenset()
    checked: frozenset[str] = frozenset()
    matched: frozenset[str] = frozenset()
    sampled: frozenset[str] = frozenset()
    # No independently sourced product comparator is registered for this DUT.
    product_checked: frozenset[str] = frozenset()


def _known(snapshot: MonitorSnapshot, fields) -> bool:
    return all(snapshot.pins[name] is not None for name in fields)


def _tuple(snapshot: MonitorSnapshot, fields) -> tuple[int | None, ...]:
    return tuple(snapshot.pins[name] for name in fields)


def _pair(snapshot: MonitorSnapshot, fields) -> str:
    return "".join(str(snapshot.pins[name]) for name in fields)


def _selection(array: int) -> str:
    if 0x35 <= array <= 0x3E:
        return "route0"
    if 0x3F <= array <= 0x46:
        return "route1"
    return "empty"


def _active(snapshot: MonitorSnapshot) -> bool:
    return bool(snapshot.pins["mbist_all"]) or (
        bool(snapshot.pins["mbist_req"]) and _selection(snapshot.pins["mbist_array"]) != "empty"
    )


def _activity_mode(snapshot: MonitorSnapshot) -> str:
    return f"all{snapshot.pins['mbist_all']}_req{snapshot.pins['mbist_req']}"


def _route(command: MonitorSnapshot) -> str:
    pins = command.pins
    if pins["toNextPipeline_0_all"] == pins["toNextPipeline_1_all"] == 1:
        return "broadcast"
    if _selection(pins["toNextPipeline_0_array"]) == "route0":
        return "route0"
    if _selection(pins["toNextPipeline_1_array"]) == "route1":
        return "route1"
    return "empty"


def _old_selection(command: MonitorSnapshot) -> str:
    route = _route(command)
    if route == "broadcast":
        return _selection(command.pins["toNextPipeline_1_array"])
    return route


def _changed(before: MonitorSnapshot, after: MonitorSnapshot, fields) -> tuple[str, ...]:
    if not _known(before, fields) or not _known(after, fields):
        return ()
    return tuple(name for name in fields if before.pins[name] != after.pins[name])


class _Window:
    """Join actual checked fields and eligible bins within one observation."""

    def __init__(self, frame: MonitorSnapshot, comparisons):
        self.frame = frame
        self.comparisons = {}
        self.reached = set()
        self.sampleable = {}
        for result in comparisons:
            if result.snapshot is not frame:
                raise ValueError("Coverage comparison refers to a different monitored window")
            if result.basis != "candidate" or result.checkpoint not in CHECK_FIELDS:
                continue
            if result.checkpoint in self.comparisons:
                raise ValueError(f"Repeated {result.checkpoint} comparison for window {frame.ordinal}")
            self.comparisons[result.checkpoint] = result.results

    def matched(self, checkpoint, fields=None):
        required = CHECK_FIELDS[checkpoint] if fields is None else fields
        result = self.comparisons.get(checkpoint, {})
        return _known(self.frame, required) and all(result.get(name) is True for name in required)

    def proven(self, checkpoint):
        # Full reset-window comparison can establish history for later windows.
        return self.matched(checkpoint) or self.matched(RESET)

    def failed(self, *checkpoints):
        return any(False in self.comparisons.get(checkpoint, {}).values() for checkpoint in checkpoints)

    def add(self, checkpoint, point, *cell, joint=True):
        self.reached.add(checkpoint)
        if joint and self.matched(checkpoint):
            points = self.sampleable.setdefault(checkpoint, {})
            if point in points:
                raise ValueError(f"Repeated coverage point {point} in window {self.frame.ordinal}")
            points[point] = cell

    def report(self):
        checked = frozenset(
            checkpoint
            for checkpoint, fields in CHECK_FIELDS.items()
            if set(fields) <= self.comparisons.get(checkpoint, {}).keys()
            and _known(self.frame, fields)
        )
        return CoverageObservation(
            reached=frozenset(self.reached),
            checked=checked,
            matched=frozenset(
                checkpoint
                for checkpoint in checked
                if all(self.comparisons[checkpoint][name] for name in CHECK_FIELDS[checkpoint])
            ),
            sampled=frozenset(self.sampleable),
        )


class L2SliceCoverage:
    """Per-DUT collector called from the monitor's sole comparison consumer.

    The environment calls ``sample`` once per real monitored window after field
    comparison, including on a mismatch so the original checker failure is
    preserved.  Only candidate matches hit formal bins.  The scoreboard
    separately owns planned-window completion and product evidence.  The
    collector observes the same stream without advancing the clock or calling
    ``recv``.
    """

    def __init__(self):
        self.groups = {
            checkpoint: definition.instantiate(f"l2_slice2_pipeline.{definition_name}")
            for (checkpoint, definition), definition_name in zip(
                FORMAL_GROUPS.items(), ("select", "payload", "ack", "return", "reset"), strict=True
            )
        }
        self._last = None
        self._last_q = None
        self._command = None
        self._payload = None
        self._readback = None
        self._last_edge = None
        self._waiting = 0
        self._withdrawal = False
        self._recovery = None

    def sample(
        self, frame: MonitorSnapshot, comparisons: Iterable[FieldComparison]
    ) -> CoverageObservation:
        if not frame.native:
            return CoverageObservation()

        previous = self._last
        if previous is not None:
            if frame.ordinal <= previous.ordinal or frame.timestamp < previous.timestamp:
                raise ValueError("Coverage windows must be consumed once in monitor order")
            if frame.ordinal != previous.ordinal + 1:
                self._lose_history()
                previous = None

        window = _Window(frame, comparisons)
        known = _known(frame, _INPUT_WIDTHS)
        post = (
            known
            and frame.phase == "POST"
            and frame.pins["clock"] == 1
            and previous is not None
            and previous.phase == "PRE"
            and previous.edge == frame.edge
            and previous.pins["clock"] == 0
            and previous.timestamp < frame.timestamp
            and _known(previous, _STABLE_INPUTS)
            and _tuple(previous, _STABLE_INPUTS) == _tuple(frame, _STABLE_INPUTS)
        )
        if frame.phase == "POST" and (
            not post
            or (self._last_edge is not None and frame.edge != self._last_edge + 1)
        ):
            self._lose_history()
            post = False
        stable_low = known and frame.phase != "POST" and frame.pins["clock"] == 0
        same_edge = frame.edge == self._last_edge
        mid = stable_low and frame.phase == "MID" and same_edge
        reset_event = (
            stable_low
            and frame.phase in ("ASSERT", "RELEASE")
            and previous is not None
            and previous.edge == frame.edge
            and previous.pins["clock"] == 0
            and previous.timestamp < frame.timestamp
            and _changed(previous, frame, _INPUT_WIDTHS) == ("reset",)
            and previous.pins["reset"] == (frame.phase == "RELEASE")
            and frame.pins["reset"] == (frame.phase == "ASSERT")
        )
        reset_changed = previous is not None and "reset" in _changed(previous, frame, ("reset",))
        if reset_changed and not reset_event:
            self._lose_history()
            post = mid = False

        enabled = known and not frame.pins["reset"]
        if enabled and (post or mid):
            self._sample_select(window, previous, post)
            self._sample_payload(window, previous, post)
            self._sample_return(window, previous, post)
        if enabled and (post or mid or (stable_low and frame.phase == "PRE")):
            self._sample_ack(window, previous, post)
        if post or reset_event:
            self._sample_reset(window, reset_event)
            self._remember(window, post, reset_event)
        elif frame.phase in ("ASSERT", "RELEASE") or not known:
            self._lose_history()

        # A recorded field mismatch invalidates dependent history while leaving
        # the actual comparison and reached-window evidence intact.
        if window.failed(SELECT, RESET):
            self._command = None
            self._recovery = None
        if window.failed(PAYLOAD, RESET):
            self._payload = None
        if window.failed(ACK, RESET):
            self._last_q = None
            self._waiting = 0
            self._withdrawal = False
        if window.failed(RETURN, RESET):
            self._readback = None

        self._last = frame
        for checkpoint, cells in window.sampleable.items():
            # Out-of-domain sentinel matches no bin of unselected points.
            values = {
                point.name: point.encode(*cells[point.name]) if point.name in cells else -1
                for point in _POINTS[checkpoint]
            }
            self.groups[checkpoint].sample(values)
        return window.report()

    def _lose_history(self):
        self._last_q = self._command = self._payload = self._readback = self._last_edge = None
        self._waiting = 0
        self._withdrawal = False
        self._recovery = None

    def _sample_select(self, window, previous, post):
        if self._command is None:
            return
        frame = window.frame
        old = _route(self._command)
        joint = window.matched(PAYLOAD, _ADDRESS_FIELDS) and window.matched(ACK, _REQ_FIELDS)
        if post:
            pins = frame.pins
            window.add(
                SELECT,
                "array_all_req_old_route",
                f"0x{pins['mbist_array']:02x}",
                str(pins["mbist_all"]),
                str(pins["mbist_req"]),
                old,
                joint=joint,
            )
            window.add(
                SELECT,
                "post_enables",
                _pair(frame, ("mbist_writeen", "mbist_readen")),
                joint=joint,
            )
            window.add(
                SELECT,
                "post_activity_ack",
                ACTIVE[_active(frame)],
                _ack_state(frame),
                joint=joint,
            )
            if frame.pins["mbist_all"] == 1 and frame.pins["mbist_req"] == 0:
                window.add(SELECT, "all_without_req_active", "active_broadcast", joint=joint)
        elif previous is not None and _changed(previous, frame, _PARENT_COMMAND):
            window.add(SELECT, "mid_command_change", old, joint=joint)

    def _sample_payload(self, window, previous, post):
        frame = window.frame
        joint = window.matched(SELECT, _ENABLE_FIELDS)
        if not post:
            if self._payload is not None and previous is not None:
                changes = _changed(previous, frame, _PARENT_PAYLOAD)
                if len(changes) == 1:
                    window.add(
                        PAYLOAD,
                        "mid_payload_change",
                        changes[0].removeprefix("mbist_"),
                        joint=joint,
                    )
            return
        active = _active(frame)
        enables = _pair(frame, ("mbist_writeen", "mbist_readen"))
        updating = active and enables != "00"
        if self._payload is None and not updating:
            return
        if not _known(frame, _SELECT_FIELDS):
            return
        route = _route(frame)
        window.add(PAYLOAD, "activity_enables", ACTIVE[active], enables, joint=joint)
        window.add(
            PAYLOAD,
            "activity_all_req_enables",
            _activity_mode(frame),
            enables,
            joint=joint,
        )
        # Route-specific bins also require the observed route qualification.
        joint = joint and window.matched(SELECT, _ROUTE_FIELDS)
        if frame.pins["mbist_all"] == 1 and frame.pins["mbist_req"] == 0 and route == "broadcast":
            window.add(
                PAYLOAD,
                "all_without_req_payload",
                "update" if updating else "hold",
                joint=joint,
            )
        if not updating:
            window.add(PAYLOAD, "hold_route", route, joint=joint)
            if (
                active
                and self._command is not None
                and route != "empty"
                and route != _route(self._command)
                and any(self._payload[:2])
            ):
                window.add(PAYLOAD, "switch_route_without_enables", route, joint=joint)
            return
        if route == "empty":
            return
        window.add(PAYLOAD, "update_route_ack", route, _ack_state(frame), joint=joint)
        inputs = _tuple(frame, _PARENT_PAYLOAD)
        changes = ()
        if self._payload is not None:
            changes = tuple(
                i
                for i, (old, current) in enumerate(zip(self._payload, inputs, strict=True))
                if old != current
            )
        for i, name in enumerate(("write_address", "read_address")):
            vector = _ADDRESS_SIGNATURES.get(inputs[i])
            if vector is not None:
                window.add(PAYLOAD, f"{name}_vector", route, vector, joint=joint)
            if changes == (i,):
                delta = inputs[i] ^ self._payload[i]
                if not delta & 0x03FF:
                    window.add(PAYLOAD, f"{name}_change", route, "high_only", joint=joint)
                elif not delta & 0x1C00:
                    window.add(PAYLOAD, f"{name}_change", route, "low_only", joint=joint)
        mask = f"0x{inputs[2]:02x}"
        if mask in BE_VECTORS:
            window.add(PAYLOAD, "mask_vector", route, mask, joint=joint)
        vector = _DATA_SIGNATURES.get(inputs[3])
        if vector is None and changes == (3,):
            vector = _DATA_BIT_SIGNATURES.get(inputs[3] ^ self._payload[3])
        if vector is not None:
            window.add(PAYLOAD, "data_vector", route, vector, joint=joint)

    def _sample_ack(self, window, previous, post):
        frame = window.frame
        route_frame = frame if post and _active(frame) else self._command
        old_q = self._last_q
        q = frame.pins["mbist_req"] if post else old_q
        if q is None or route_frame is None or not _known(route_frame, _SELECT_FIELDS):
            self._waiting = 0
            self._withdrawal = False
            return
        ack = _pair(frame, _CHILD_ACKS)
        window.add(
            ACK,
            "sampled_req_child_ack_route",
            str(q),
            ack,
            _route(route_frame),
            joint=(route_frame is not frame or window.matched(SELECT)),
        )
        if (
            post
            and q == 0
            and frame.pins["mbist_all"] == 1
            and frame.pins["mbist_req"] == 0
            and _route(route_frame) == "broadcast"
        ):
            window.add(ACK, "all_without_req_ack", "sampled_q0")
        if previous is not None and _known(previous, _CHILD_ACKS) and frame.phase == "MID":
            transition = f"{_pair(previous, _CHILD_ACKS)}_to_{ack}"
            if q == 1 and transition in _ACK_TRANSITIONS:
                window.add(ACK, "mid_ack_transition", transition)

        ack_passed = window.matched(ACK)
        if q != 1 or ack != "00":
            length = {1: "one_edge", 3: "three_edges"}.get(self._waiting)
            if length is not None:
                window.add(ACK, "dual_low_wait_length", length)
            self._waiting = 0
        elif not ack_passed:
            self._waiting = 0
        elif post:
            self._waiting += 1
            if (
                self._command is not None
                and _route(self._command) == "route0"
                and window.matched(SELECT)
                and _route(frame) == "route1"
                and frame.pins["mbist_writeen"] == 1
                and self._payload is not None
                and _tuple(frame, _PARENT_PAYLOAD) != self._payload
                and window.matched(PAYLOAD)
                and window.matched(RETURN)
                and self._readback is not None
                and frame.pins["mbist_outdata"] != self._readback.pins["mbist_outdata"]
                and _distinct_child_data(frame)
            ):
                window.add(ACK, "wait_with_command_payload_return", "same_edge")

        if ack_passed and ack != "00" and q == 1:
            if frame.pins["mbist_req"] == 1:
                self._withdrawal = True
            elif frame.phase == "MID" and self._withdrawal:
                self._withdrawal = "mid"
        elif (
            post
            and q == 0
            and ack_passed
            and self._withdrawal == "mid"
            and ack != "00"
        ):
            window.add(ACK, "req_withdrawal", "before_mid_sampled")
            self._withdrawal = False
        else:
            self._withdrawal = False

    def _sample_return(self, window, previous, post):
        if self._command is None:
            return
        frame = window.frame
        old = _old_selection(self._command)
        if not post or not _active(frame):
            changed = previous is not None and _changed(previous, frame, _CHILD_WORDS)
            if self._readback is not None:
                held_word = self._readback.pins["mbist_outdata"]
                alternate = (
                    0
                    if old == "empty"
                    else frame.pins[_CHILD_WORDS[old == "route1"]]
                )
                if held_word != alternate and (post or changed):
                    window.add(RETURN, "hold_phase_old_selection", frame.phase, old)
            return
        if not _distinct_child_data(frame):
            return
        new = _selection(frame.pins["mbist_array"])
        joint = window.matched(SELECT)
        window.add(
            RETURN,
            "old_new_selection_all",
            old,
            new,
            str(frame.pins["mbist_all"]),
            joint=joint,
        )
        if (
            frame.pins["mbist_all"] == 1
            and frame.pins["mbist_req"] == 0
        ):
            window.add(RETURN, "all_without_req_return", "active", joint=joint)
        if _route(self._command) == "broadcast" and window.matched(RETURN):
            route0, route1 = _tuple(frame, _CHILD_WORDS)
            if frame.pins["mbist_outdata"] != (route0 | route1):
                window.add(RETURN, "old_broadcast_selection", old, joint=joint)
        if self._recovery in ("released", "first_inactive") and old == "empty":
            window.add(RETURN, "first_active_empty", "after_reset", joint=joint)
        if old == "route1" and frame.pins[_CHILD_WORDS[0]] >> 137:
            window.add(RETURN, "route1_high_11_zero", "distinguishable", joint=joint)
        if (
            _ack_state(frame) == "dual_low"
            and _pair(frame, ("mbist_writeen", "mbist_readen")) == "00"
        ):
            transition = {
                ("route0", "route1"): "0_to_1",
                ("route1", "route0"): "1_to_0",
                ("empty", "empty"): "empty_to_empty",
            }.get((old, new))
            if transition is not None:
                window.add(RETURN, "ungated_transition", transition, joint=joint)
        if (
            old != "empty"
            and frame.pins["mbist_readen"] == 1
            and frame.pins["mbist_writeen"] == 0
        ):
            if _ack_state(frame) == "any_high":
                window.add(RETURN, "read_with_child_ack", old, joint=joint)

    def _sample_reset(self, window, reset_event):
        if self._readback is None:
            return
        frame = window.frame
        history = READBACK[bool(self._readback.pins["mbist_outdata"])]
        active = _active(frame)
        if reset_event:
            if frame.phase == "ASSERT":
                old = self._last
                if (
                    history == "nonzero"
                    and old is not None
                    and _known(old, _RESET_FIELDS)
                    and _route(old) == "broadcast"
                    and old.pins["mbist_ack"] == 1
                    and any(old.pins[name] for name in _PAYLOAD_FIELDS)
                ):
                    window.add(RESET, "assert_with_live_command", history)
            elif active and self._recovery == "asserted":
                window.add(RESET, "release_with_activity", history)
        else:
            window.add(
                RESET,
                "reset_activity_readback_history",
                str(frame.pins["reset"]),
                ACTIVE[active],
                history,
            )
            if (
                frame.pins["reset"] == 1
                and frame.pins["mbist_all"] == 1
                and frame.pins["mbist_req"] == 0
            ):
                window.add(RESET, "reset_all_without_req", "observed")
            recovery = None
            if not frame.pins["reset"]:
                if self._recovery == "released" and not active:
                    recovery = "first_inactive"
                elif self._recovery in ("released", "first_inactive") and active:
                    recovery = "first_active"
                elif (
                    self._recovery == "first_active"
                    and active
                    and _distinct_child_data(frame)
                ):
                    recovery = "next_active"
            if recovery is not None:
                window.add(RESET, "recovery", recovery)

    def _remember(self, window, post, reset_event):
        frame = window.frame
        reset = frame.pins["reset"]
        active = _active(frame)
        if reset_event and reset:
            self._waiting = 0
            self._withdrawal = False
            self._last_q = 0 if window.proven(ACK) else None
            self._command = frame if window.proven(SELECT) else None
            self._payload = (
                _tuple(frame, _PAYLOAD_FIELDS[:4]) if window.proven(PAYLOAD) else None
            )
            if not window.proven(RETURN):
                self._readback = None
            self._recovery = "asserted" if self._command is not None else None
        elif reset_event:
            self._recovery = (
                "released"
                if self._recovery == "asserted" and window.proven(SELECT)
                else None
            )
            if not window.proven(RETURN):
                self._readback = None
        elif post:
            old_command = self._command
            self._last_edge = frame.edge
            self._last_q = (
                (0 if reset else frame.pins["mbist_req"])
                if window.proven(ACK)
                else None
            )
            if reset or active:
                self._command = frame if window.proven(SELECT) else None
            if reset:
                self._payload = (
                    _tuple(frame, _PAYLOAD_FIELDS[:4])
                    if window.proven(PAYLOAD)
                    else None
                )
            elif active and (
                frame.pins["mbist_writeen"] or frame.pins["mbist_readen"]
            ):
                self._payload = (
                    _tuple(frame, _PARENT_PAYLOAD) if window.proven(PAYLOAD) else None
                )
            if active:
                self._readback = (
                    frame
                    if old_command is not None and window.proven(RETURN)
                    else None
                )
            if (
                not reset
                and active
                and self._recovery in ("released", "first_inactive", "first_active")
            ):
                self._recovery = (
                    "first_active"
                    if self._recovery != "first_active" and window.proven(RETURN)
                    else None
                )
            elif (
                not reset
                and not active
                and self._recovery == "released"
            ):
                self._recovery = "first_inactive" if window.proven(SELECT) else None


_ACK_TRANSITIONS = {"00_to_10", "10_to_11", "11_to_01", "01_to_00"}
_ADDRESS_SIGNATURES = {
    0: "zero",
    0x1FFF: "max",
    0x03FF: "low_max",
    0x0400: "high_start",
}
_DATA_BIT_SIGNATURES = {1 << bit: f"bit{bit}" for bit in DATA_BITS}
_DATA_SIGNATURES = {0: "zero", (1 << 148) - 1: "all_ones"}


def _ack_state(frame: MonitorSnapshot) -> str:
    return "any_high" if any(_tuple(frame, _CHILD_ACKS)) else "dual_low"


def _distinct_child_data(frame: MonitorSnapshot) -> bool:
    route0, route1 = _tuple(frame, _CHILD_WORDS)
    return bool(route0 and route1 and route0 != route1)


def validate_coverage_contract() -> None:
    """Check local traceability and bin coverage without running the DUT.

    This is a structural self-check only.  It does not establish that a DUT
    comparison passed, that a bin was reached in a native run, or that any
    OPEN product obligation is closed.
    """

    expected_dynamic = {SELECT, PAYLOAD, ACK, RETURN, RESET}
    if set(CHECK_FIELDS) != expected_dynamic or set(_POINTS) != expected_dynamic:
        raise AssertionError("Dynamic checkpoint sets must match the five formal groups")
    if set(FORMAL_GROUPS) != expected_dynamic or AUXILIARY_GROUPS:
        raise AssertionError("Formal and auxiliary coverage groups are not isolated")
    if set(POINT_VALIDITY) != expected_dynamic:
        raise AssertionError("Every formal group needs explicit phase, validity, and comparison metadata")
    for checkpoint, record in POINT_VALIDITY.items():
        if len(record) != 5 or not all(record):
            raise AssertionError(f"Point validity metadata is incomplete for {checkpoint}")
        if not set(record[1]) <= {"PRE", "POST", "MID", "ASSERT", "RELEASE"}:
            raise AssertionError(f"Unknown sampling phase for {checkpoint}")
    if set(COVERAGE_POLICY_NOTES) != {
        "goal",
        "hit_threshold",
        "weight",
        "ignore",
        "cross_scope",
        "sampling",
    }:
        raise AssertionError("Coverage policy semantics are incomplete")
    if set(STATIC_CHECKPOINTS) != {INTERFACE}:
        raise AssertionError("The static interface checkpoint must remain outside formal bins")
    if len(OPEN_CHECKPOINTS) != 6:
        raise AssertionError("All six OPEN checkpoints must remain explicit dispositions")
    expected_checkpoints = expected_dynamic | {INTERFACE} | set(OPEN_CHECKPOINTS)
    if set(SAMPLING_ENTRYPOINTS) != expected_checkpoints:
        raise AssertionError("Every design checkpoint needs one explicit sampling or disposition route")
    for checkpoint, (route, fields) in SAMPLING_ENTRYPOINTS.items():
        if not route:
            raise AssertionError(f"Checkpoint {checkpoint} has an empty sampling route")
        if checkpoint in expected_dynamic and set(fields) != set(CHECK_FIELDS[checkpoint]):
            raise AssertionError(f"Checkpoint {checkpoint} sampling fields do not match its comparison")
        if checkpoint in OPEN_CHECKPOINTS and fields:
            raise AssertionError(f"OPEN checkpoint {checkpoint} must not carry functional bins")
    if set(COVERAGE_GROUPS) != {
        "G-INTERFACE",
        "G-SELECT",
        "G-PAYLOAD",
        "G-ACK",
        "G-RETURN",
        "G-RESET",
        "G-LIFECYCLE",
        "G-X",
        "G-EXEC",
    }:
        raise AssertionError("Coverage groups must trace all current behavior families")

    for checkpoint, points in _POINTS.items():
        if not points:
            raise AssertionError(f"{checkpoint} has no coverage points")
        names = set()
        for point in points:
            if point.name in names:
                raise AssertionError(f"Duplicate coverage point {point.name} in {checkpoint}")
            names.add(point.name)
            if len(set(point.cells.values())) != len(point.cells):
                raise AssertionError(f"Duplicate bin code in {checkpoint}.{point.name}")

    if {cell[0] for cell in _SELECT[0].cells} != set(ARRAYS):
        raise AssertionError("The 128-code array domain is incomplete")
    if set(_PAYLOAD[1].axes[0]) != set(ALL_REQ_MODES):
        raise AssertionError("The all/req activity mode domain is incomplete")
    for checkpoint in expected_dynamic:
        description = f"{checkpoint} / {CHECKPOINTS[checkpoint]}"
        if "SC-" not in description or "P-" not in description:
            raise AssertionError(f"Checkpoint description lacks scenario or requirement ID: {checkpoint}")

    input_count = sum(1 for direction, _ in INTERFACE_PORTS.values() if direction == "input")
    output_count = sum(1 for direction, _ in INTERFACE_PORTS.values() if direction == "output")
    if len(INTERFACE_PORTS) != 35 or (input_count, output_count) != (15, 20):
        raise AssertionError("The static interface inventory does not match the 35-port contract")


validate_coverage_contract()
