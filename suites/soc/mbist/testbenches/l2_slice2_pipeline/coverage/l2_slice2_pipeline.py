"""L2Slice_2 known-value diagnosis coverage (design D240–244).

Use the project-qualified entry point ut_project.coverage.l2_slice2_pipeline.
The coverage directory is a namespace so the top-level Python coverage tool
keeps its regular package entry point.

Each positive-weight point uses Toffee's default goal and hit threshold.
Finite crosses are represented by points with one bin per eligible cell.
Names in the descriptions identify obligations. Samples are classified from
observed pins and history, independently of the scenario label.

Use the fixtures and SC-*-KNOWN stimulus described in the verification
specification. Insert L2SliceCoverage.sample(snapshot, comparisons) in the
monitor consumer immediately after the window's comparisons. Keep the
workspace root on the test import path for the qualified package entry.
Use one collector per case and preserve each window's ordinal, edge, time
and phase in the scoreboard. Replays and checker controls use native=False.

SELECT uses the PRE/POST input pair and a proven old command. MID requires
a command change without a rising edge. PAYLOAD uses observed parent
input changes and the same-window SELECT qualification. ACK consumes a
sampled req and settled child ACK pins. RETURN uses the proven old
command and last checked return word. RESET requires a low-phase reset
transition or a paired rising edge, and known preceding return data.

CHECK_FIELDS lists the physical outputs to compare at each checkpoint.
The route/enable, address and req dependencies are checked in the same
window. Distinguishing samples in SC-*-KNOWN define the legal diagnostic
histories. Product requirements and their closure remain in the six
OPEN rows of the verification contract.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from itertools import product
from types import MappingProxyType
from typing import Literal

from toffee import Bin, CoverGroupDef, CoverPointDef


SELECT = "CK-SELECT"
PAYLOAD = "CK-PAYLOAD"
ACK = "CK-ACK"
RETURN = "CK-RETURN"
RESET = "CK-RESET"

CHECKPOINTS = {
    SELECT: "SC-SELECT-KNOWN / P-SELECT / COV-SELECT",
    PAYLOAD: "SC-PAYLOAD-KNOWN / P-PAYLOAD / COV-PAYLOAD",
    ACK: "SC-ACK-KNOWN / P-ACK / COV-ACK",
    RETURN: "SC-RETURN-KNOWN / P-RETURN / COV-RETURN",
    RESET: "SC-RESET-KNOWN / P-RESET / COV-RESET",
}

ROUTES = ("empty", "route0", "route1", "broadcast")
SELECTIONS = ROUTES[:3]
BITS = ("0", "1")
PAIRS = ("00", "01", "10", "11")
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
        excluded = set(exclude)
        self.cells = {
            cell: code
            for code, cell in enumerate(product(*axes))
            if cell not in excluded
        }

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
)

_PAYLOAD = (
    _Bins("activity_enables", ACTIVE, PAIRS),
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
)

_RETURN = (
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
)

_RESET = (
    _Bins("reset_activity_readback_history", BITS, ACTIVE, READBACK),
    _Bins("assert_with_live_command", ("nonzero",)),
    _Bins("release_with_activity", READBACK),
    _Bins("recovery", ("first_inactive", "first_active", "next_active")),
)

_POINTS = {
    SELECT: _SELECT,
    PAYLOAD: _PAYLOAD,
    ACK: _ACK,
    RETURN: _RETURN,
    RESET: _RESET,
}

SELECT_COVERAGE = CoverGroupDef("select", tuple(p.definition(SELECT) for p in _SELECT))
PAYLOAD_COVERAGE = CoverGroupDef("payload", tuple(p.definition(PAYLOAD) for p in _PAYLOAD))
ACK_COVERAGE = CoverGroupDef("ack", tuple(p.definition(ACK) for p in _ACK))
RETURN_COVERAGE = CoverGroupDef("return", tuple(p.definition(RETURN) for p in _RETURN))
RESET_COVERAGE = CoverGroupDef("reset", tuple(p.definition(RESET) for p in _RESET))

GROUPS = {
    SELECT: SELECT_COVERAGE,
    PAYLOAD: PAYLOAD_COVERAGE,
    ACK: ACK_COVERAGE,
    RETURN: RETURN_COVERAGE,
    RESET: RESET_COVERAGE,
}



# OPEN checkpoints are disposition records for the batch audit. There is
# deliberately no diagnostic bin or product credit associated with them.
# Owner, missing evidence, and closing action are specified in the verification
# contract under "OPEN 缺口、责任与关闭动作".
OPEN_CHECKPOINTS = {
    "CK-OPEN-CTRL": "SC-CTRL-OPEN / OPEN-CTRL-01 / producer and integration evidence",
    "CK-OPEN-ACK": "SC-ACK-OPEN / OPEN-ACK-01 / independent lifecycle and identity events",
    "CK-OPEN-DATA": "SC-DATA-OPEN / OPEN-DATA-01 / storage semantics and commit/return events",
    "CK-OPEN-RESET": "SC-RESET-OPEN / OPEN-RESET-01 / platform and cancellation/recovery events",
    "CK-OPEN-X": "SC-X-OPEN / OPEN-X-01 / four-state preservation and initialization evidence",
    "CK-OPEN-EXEC": "SC-EXEC-OPEN / OPEN-EXEC-01 / signed run and separate specialist evidence",
}

_PARENT_WIDTHS = {
    "clock": 1, "reset": 1,
    "mbist_array": 7, "mbist_all": 1, "mbist_req": 1,
    "mbist_writeen": 1, "mbist_readen": 1,
    "mbist_addr": 13, "mbist_addr_rd": 13, "mbist_be": 8, "mbist_indata": 148,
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
    SELECT: _SELECT_FIELDS, PAYLOAD: _PAYLOAD_FIELDS, ACK: _ACK_FIELDS,
    RETURN: _RETURN_FIELDS, RESET: _RESET_FIELDS,
})
_OUTPUT_WIDTHS = {"mbist_ack": 1, "mbist_outdata": 148}
for _route, _widths in enumerate(((6, 1, 1, 1, 1, 10, 10, 8, 148), (7, 1, 1, 1, 1, 13, 13, 1, 137))):
    for _suffix, _width in zip(("array", "all", "req", "writeen", "readen", "addr", "addr_rd", "be", "indata"), _widths):
        _OUTPUT_WIDTHS[f"toNextPipeline_{_route}_{_suffix}"] = _width
_PIN_WIDTHS = _INPUT_WIDTHS | _OUTPUT_WIDTHS


@dataclass(frozen=True)
class MonitorSnapshot:
    """One stable, all-channel read from the existing monitor.

    The adapter gives every observation a contiguous ordinal and a native
    timestamp. PRE names the upcoming rising edge, POST names that same edge,
    and MID/ASSERT/RELEASE name the most recent rising edge. Use native=False
    for replay, controls, and selftests. Unknown pin values are None.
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

    results maps each actually compared pin to True (equal) or False
    (different). A skipped field is absent. Use basis='candidate' only for
    the known-value DUT comparison. Replayed controls have basis='control'.
    """

    snapshot: MonitorSnapshot
    checkpoint: str
    results: Mapping[str, bool]
    basis: Literal["candidate", "control"]

    def __post_init__(self):
        results = dict(self.results)
        if results.keys() - _OUTPUT_WIDTHS.keys() or any(type(v) is not bool for v in results.values()):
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
    if 0x35 <= array <= 0x3e:
        return "route0"
    if 0x3f <= array <= 0x46:
        return "route1"
    return "empty"


def _active(snapshot: MonitorSnapshot) -> bool:
    return bool(snapshot.pins["mbist_all"]) or (
        bool(snapshot.pins["mbist_req"]) and _selection(snapshot.pins["mbist_array"]) != "empty"
    )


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
            checkpoint for checkpoint, fields in CHECK_FIELDS.items()
            if set(fields) <= self.comparisons.get(checkpoint, {}).keys() and _known(self.frame, fields)
        )
        return CoverageObservation(
            reached=frozenset(self.reached),
            checked=checked,
            matched=frozenset(
                checkpoint for checkpoint in checked
                if all(self.comparisons[checkpoint][name] for name in CHECK_FIELDS[checkpoint])
            ),
            sampled=frozenset(self.sampleable),
        )


class L2SliceCoverage:
    """Per-DUT collector called from the monitor's sole comparison consumer.

    The environment calls sample once per real monitored window after field
    comparison, also on a mismatch (preserve the original checker failure).
    Only candidate matches hit formal bins. The scoreboard separately owns
    planned-window completion and product evidence. The coverage collector
    observes the same stream without advancing the clock or calling recv.
    """

    def __init__(self):
        self.groups = {
            checkpoint: definition.instantiate(f"l2_slice2_pipeline.{definition_name}")
            for (checkpoint, definition), definition_name in zip(
                GROUPS.items(), ("select", "payload", "ack", "return", "reset"), strict=True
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

    def sample(self, frame: MonitorSnapshot, comparisons: Iterable[FieldComparison]) -> CoverageObservation:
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
            known and frame.phase == "POST" and frame.pins["clock"] == 1
            and previous is not None and previous.phase == "PRE" and previous.edge == frame.edge
            and previous.pins["clock"] == 0 and previous.timestamp < frame.timestamp
            and _known(previous, _STABLE_INPUTS)
            and _tuple(previous, _STABLE_INPUTS) == _tuple(frame, _STABLE_INPUTS)
        )
        if frame.phase == "POST" and (not post or (
            self._last_edge is not None and frame.edge != self._last_edge + 1
        )):
            self._lose_history()
            post = False
        stable_low = known and frame.phase != "POST" and frame.pins["clock"] == 0
        same_edge = frame.edge == self._last_edge
        mid = stable_low and frame.phase == "MID" and same_edge
        reset_event = (
            stable_low and frame.phase in ("ASSERT", "RELEASE")
            and previous is not None and previous.edge == frame.edge
            and previous.pins["clock"] == 0 and previous.timestamp < frame.timestamp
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
        if enabled and (post or mid or stable_low and frame.phase == "PRE"):
            self._sample_ack(window, previous, post)
        if post or reset_event:
            self._sample_reset(window, reset_event)
            self._remember(window, post, reset_event)
        elif frame.phase in ("ASSERT", "RELEASE") or not known:
            self._lose_history()

        # A recorded field mismatch invalidates dependent history, while
        # leaving the actual comparison and reached-window evidence intact.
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
            window.add(SELECT, "array_all_req_old_route", f"0x{pins['mbist_array']:02x}",
                       str(pins["mbist_all"]), str(pins["mbist_req"]), old, joint=joint)
            window.add(SELECT, "post_enables", _pair(frame, ("mbist_writeen", "mbist_readen")), joint=joint)
            window.add(SELECT, "post_activity_ack", ACTIVE[_active(frame)], _ack_state(frame), joint=joint)
        elif previous is not None and _changed(previous, frame, _PARENT_COMMAND):
            window.add(SELECT, "mid_command_change", old, joint=joint)

    def _sample_payload(self, window, previous, post):
        frame = window.frame
        joint = window.matched(SELECT, _ENABLE_FIELDS)
        if not post:
            if self._payload is not None and previous is not None:
                changes = _changed(previous, frame, _PARENT_PAYLOAD)
                if len(changes) == 1:
                    window.add(PAYLOAD, "mid_payload_change", changes[0].removeprefix("mbist_"), joint=joint)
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
        # Route-specific bins also require the observed route qualification.
        joint = joint and window.matched(SELECT, _ROUTE_FIELDS)
        if not updating:
            window.add(PAYLOAD, "hold_route", route, joint=joint)
            if (
                active and self._command is not None and route != "empty"
                and route != _route(self._command) and any(self._payload[:2])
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
                i for i, (old, current) in enumerate(zip(self._payload, inputs, strict=True))
                if old != current
            )
        for i, name in enumerate(("write_address", "read_address")):
            vector = _ADDRESS_SIGNATURES.get(inputs[i])
            if vector is not None:
                window.add(PAYLOAD, f"{name}_vector", route, vector, joint=joint)
            if changes == (i,):
                delta = inputs[i] ^ self._payload[i]
                if not delta & 0x03ff:
                    window.add(PAYLOAD, f"{name}_change", route, "high_only", joint=joint)
                elif not delta & 0x1c00:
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
        window.add(ACK, "sampled_req_child_ack_route", str(q), ack, _route(route_frame),
                   joint=(route_frame is not frame or window.matched(SELECT)))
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
                self._command is not None and _route(self._command) == "route0"
                and window.matched(SELECT) and _route(frame) == "route1"
                and frame.pins["mbist_writeen"] == 1
                and self._payload is not None and _tuple(frame, _PARENT_PAYLOAD) != self._payload
                and window.matched(PAYLOAD) and window.matched(RETURN)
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
        elif post and q == 0 and ack_passed and self._withdrawal == "mid" and ack != "00":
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
                alternate = 0 if old == "empty" else frame.pins[_CHILD_WORDS[old == "route1"]]
                if held_word != alternate and (post or changed):
                    window.add(RETURN, "hold_phase_old_selection", frame.phase, old)
            return
        if not _distinct_child_data(frame):
            return
        new = _selection(frame.pins["mbist_array"])
        joint = window.matched(SELECT)
        window.add(RETURN, "old_new_selection_all", old, new, str(frame.pins["mbist_all"]), joint=joint)
        if _route(self._command) == "broadcast" and window.matched(RETURN):
            route0, route1 = _tuple(frame, _CHILD_WORDS)
            if frame.pins["mbist_outdata"] != (route0 | route1):
                window.add(RETURN, "old_broadcast_selection", old, joint=joint)
        if self._recovery in ("released", "first_inactive") and old == "empty":
            window.add(RETURN, "first_active_empty", "after_reset", joint=joint)
        if old == "route1" and frame.pins[_CHILD_WORDS[0]] >> 137:
            window.add(RETURN, "route1_high_11_zero", "distinguishable", joint=joint)
        if _ack_state(frame) == "dual_low" and _pair(frame, ("mbist_writeen", "mbist_readen")) == "00":
            transition = {
                ("route0", "route1"): "0_to_1",
                ("route1", "route0"): "1_to_0",
                ("empty", "empty"): "empty_to_empty",
            }.get((old, new))
            if transition is not None:
                window.add(RETURN, "ungated_transition", transition, joint=joint)
        if old != "empty" and frame.pins["mbist_readen"] == 1 and frame.pins["mbist_writeen"] == 0:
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
                    history == "nonzero" and _known(old, _RESET_FIELDS) and _route(old) == "broadcast"
                    and old.pins["mbist_ack"] == 1 and any(old.pins[name] for name in _PAYLOAD_FIELDS)
                ):
                    window.add(RESET, "assert_with_live_command", history)
            elif active and self._recovery == "asserted":
                window.add(RESET, "release_with_activity", history)
        else:
            window.add(RESET, "reset_activity_readback_history", str(frame.pins["reset"]),
                       ACTIVE[active], history)
            recovery = None
            if not frame.pins["reset"]:
                if self._recovery == "released" and not active:
                    recovery = "first_inactive"
                elif self._recovery in ("released", "first_inactive") and active:
                    recovery = "first_active"
                elif self._recovery == "first_active" and active and _distinct_child_data(frame):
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
            self._payload = _tuple(frame, _PAYLOAD_FIELDS[:4]) if window.proven(PAYLOAD) else None
            if not window.proven(RETURN):
                self._readback = None
            self._recovery = "asserted" if self._command is not None else None
        elif reset_event:
            self._recovery = "released" if self._recovery == "asserted" and window.proven(SELECT) else None
            if not window.proven(RETURN):
                self._readback = None
        elif post:
            old_command = self._command
            self._last_edge = frame.edge
            self._last_q = (0 if reset else frame.pins["mbist_req"]) if window.proven(ACK) else None
            if reset or active:
                self._command = frame if window.proven(SELECT) else None
            if reset:
                self._payload = _tuple(frame, _PAYLOAD_FIELDS[:4]) if window.proven(PAYLOAD) else None
            elif active and (frame.pins["mbist_writeen"] or frame.pins["mbist_readen"]):
                self._payload = _tuple(frame, _PARENT_PAYLOAD) if window.proven(PAYLOAD) else None
            if active:
                self._readback = frame if old_command is not None and window.proven(RETURN) else None
            if not reset and active and self._recovery in ("released", "first_inactive", "first_active"):
                self._recovery = (
                    "first_active" if self._recovery != "first_active" and window.proven(RETURN) else None
                )
            elif not reset and not active and self._recovery == "released":
                self._recovery = "first_inactive" if window.proven(SELECT) else None


_ACK_TRANSITIONS = {"00_to_10", "10_to_11", "11_to_01", "01_to_00"}
_ADDRESS_SIGNATURES = {0: "zero", 0x1fff: "max", 0x03ff: "low_max", 0x0400: "high_start"}
_DATA_BIT_SIGNATURES = {1 << bit: f"bit{bit}" for bit in DATA_BITS}
_DATA_SIGNATURES = {0: "zero", (1 << 148) - 1: "all_ones"}


def _ack_state(frame: MonitorSnapshot) -> str:
    return "any_high" if any(_tuple(frame, _CHILD_ACKS)) else "dual_low"


def _distinct_child_data(frame: MonitorSnapshot) -> bool:
    route0, route1 = _tuple(frame, _CHILD_WORDS)
    return bool(route0 and route1 and route0 != route1)
