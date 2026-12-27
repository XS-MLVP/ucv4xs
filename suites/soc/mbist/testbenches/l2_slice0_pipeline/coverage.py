"""Toffee coverage of the compared L2Slice MBIST leaf-port behavior.

The P-*, CK-* and SC-* identifiers below refer to the current L2Slice specs.
Only the local two-state observations have bins. The product-level OPEN
items in the verification spec still require independent evidence.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef


def _point(name, values, description):
    return CoverPointDef(
        name, {str(value): Bin.values(value) for value in values}, description=description
    )


def _cross(name, axes, description):
    """Create the axis points and their native Toffee cross."""
    points = tuple(_point(f"{name}_{axis}", values, description) for axis, values in axes)
    return points, CrossDef(name, tuple(point.name for point in points), description=description)


def _group(name, points, crosses=()):
    return CoverGroupDef(
        name,
        (*points, *(point for axes, _ in crosses for point in axes)),
        crosses=tuple(cross for _, cross in crosses),
    )


ROUTES = ("0", "1")
DIRECTIONS = ("0-to-1", "1-to-0")
REGIONS = (*ROUTES, "outside")
HISTORY = ("single-0", "single-1", "broadcast-in", "broadcast-out")
SOURCES = ("request", "broadcast", "miss", "idle")
ENABLES = ("00", "01", "10", "11")
ACK_LEVELS = ("0", "1")

PAYLOAD_BITS = {
    "addr": (9, 10, 12),
    "addr_rd": (9, 10, 12),
    "be": (0, 1, 7),
    "indata": (136, 137, 147),
}
PAYLOAD_BASE = (0x16A5, 0x0D3C, 0xA5, (1 << 147) | (1 << 136) | 0x53)
PAYLOAD_ONES = tuple((1 << bits) - 1 for bits in (13, 13, 8, 148))
FLIPS = {
    tuple(value ^ (1 << bit) if index == target else value
          for index, value in enumerate(PAYLOAD_BASE)): f"{field}[{bit}]"
    for target, (field, bits) in enumerate(PAYLOAD_BITS.items())
    for bit in bits
}

SELECT = _group("G-SELECT", (
    CoverPointDef(
        "array_code", {f"0x{code:02x}": Bin.values(code) for code in range(64)},
        description="CK-SELECT",
    ),
    _point("array_transition", (
        "0x19-to-0x1a", "0x1a-to-0x1b", "0x1b-to-0x1c", "0x1c-to-0x1b",
        "0x1b-to-0x1a", "0x1f-to-0x20",
    ), "P-SELECT CK-SELECT SC-SELECT-RANGE. Consecutive qualified command edges."),
), (
    _cross("hold_history", (("qualification", HISTORY), ("source", ("no-edge", "miss", "idle"))),
           "P-SELECT CK-SELECT SC-SELECT-HOLD. Both routes compared against the established history."),
    _cross("broadcast_control", (("region", REGIONS), ("broadcast", ("off", "on"))),
           "P-SELECT CK-SELECT SC-SELECT-BROADCAST. Low request and distinguishable old single route."),
))

PAYLOAD = _group("G-PAYLOAD", (
    _point("zero_enable_switch", DIRECTIONS,
           "P-PAYLOAD CK-PAYLOAD CK-SELECT SC-PAYLOAD-ENABLE. Active 00 switches qualification while payload holds."),
    _point("payload_hold", ("no-edge",),
           "P-PAYLOAD CK-PAYLOAD SC-PAYLOAD-ENABLE. Payload changes alone between compared edges."),
    _point("width_vectors", ("base", *FLIPS.values(), "all-zero", "all-one", *HISTORY[:2]),
           "P-PAYLOAD CK-PAYLOAD CK-SELECT SC-PAYLOAD-WIDTH. Compared route projections from paired vectors."),
    _point("broadcast_truncation", ("array-0x11", "array-0x31"),
           "P-PAYLOAD CK-PAYLOAD CK-SELECT SC-PAYLOAD-WIDTH. Same low array bits; only DataStorage retains bit 5."),
), (
    _cross("source_enable", (("source", SOURCES), ("enables", ENABLES)), "CK-PAYLOAD"),
))

ACK = _group("G-ACK", (
    _point("ack_window", ("fall-to-00", "stable-high"),
           "P-ACK CK-ACK SC-ACK-QUAL. Compared ACK transitions or repeated stable reads without a clock edge."),
    _point("request_phase", ("withdraw-window", "withdraw-edge", "restore-window", "restore-edge", "low-ack-overwrite"),
           "P-ACK CK-ACK CK-SELECT CK-PAYLOAD SC-ACK-PHASE. Same ACK at window/edge or consecutive updates under low ACK."),
), (
    _cross("history_req_ack", (
        ("qualification", (*HISTORY, "reset-empty")), ("request", ACK_LEVELS), ("child_ack", ENABLES),
    ), "CK-ACK"),
))

RETURN = _group("G-RETURN", (
    _point("old_route_switch", DIRECTIONS, "CK-RETURN"),
    _point("return_hold", ("no-edge",),
           "P-RETURN CK-RETURN SC-RETURN-SWAP. Known read word and distinct changed child returns between edges."),
), (
    _cross("broadcast_read", (
        ("route", ROUTES), ("old_qualification", ("old-single", "old-broadcast")),
        ("current_source", ("request", "broadcast")),
    ), "P-RETURN CK-RETURN SC-RETURN-BROADCAST. Either old route, read/write 00 and distinct tagged returns."),
    _cross("wait_empty", (("route", ROUTES), ("result", ("hold", "load-outside", "empty"))), "CK-COVER-WAIT"),
))

RESET = _group("G-RESET", (
    _point("assert_phase", ("no-edge", "inactive-edge", "active-edge", "released-control"), "CK-RESET"),
), (
    _cross("recovery", (
        ("old_word", ("retained", "cleared")), ("milestone", ("release", "inactive", "first-0", "first-1", *DIRECTIONS)),
    ), "P-RESET CK-RESET SC-RESET-RECOVER. Low release, inactive edge and first/second activity from both read histories."),
))

GROUP_DEFINITIONS = (SELECT, PAYLOAD, ACK, RETURN, RESET)
DEFINITIONS_BY_NAME = {definition.name: definition for definition in GROUP_DEFINITIONS}
GROUP_DESCRIPTIONS = {
    "G-SELECT": "P-SELECT / CK-SELECT: compared command qualification, array interval, transition and hold snapshots.",
    "G-PAYLOAD": "P-PAYLOAD / CK-PAYLOAD: compared enable, payload hold and route-width projection snapshots.",
    "G-ACK": "P-ACK / CK-ACK: independent sampled request, live two-route ACK combination and phase snapshots.",
    "G-RETURN": "P-RETURN / CK-RETURN / CK-COVER-WAIT: compared SC-RETURN-SWAP, SC-RETURN-BROADCAST and SC-RETURN-WAIT-EMPTY pre-edge route selection, hold and empty-selection snapshots.",
    "G-RESET": "P-RESET / CK-RESET: compared SC-RESET-CLEAR asynchronous assertion and SC-RESET-RECOVER reset-high edge and release/recovery snapshots.",
}

CHILD_FIELDS = ("array", "all", "req", "writeen", "be", "addr", "indata", "readen", "addr_rd")
COMMAND_OUTPUTS = frozenset(
    f"toNextPipeline_{route}_{field}" for route in ROUTES for field in CHILD_FIELDS
)
REQUIRED_OUTPUTS = COMMAND_OUTPUTS | {"mbist_ack"}
OUTPUTS = REQUIRED_OUTPUTS | {"mbist_outdata"}
INPUTS = frozenset({
    "reset", "mbist_array", "mbist_all", "mbist_req", "mbist_readen", "mbist_writeen",
    *(f"mbist_{field}" for field in PAYLOAD_BITS),
    *(f"toNextPipeline_{route}_{field}" for route in ROUTES for field in ("ack", "outdata")),
})


def make_groups(*, capture=True):
    """Create one set of runtime groups for the checker or an isolated self-check."""
    return {
        definition.name: definition.instantiate(
            f"l2_slice0_pipeline.{definition.name}", capture=capture
        )
        for definition in GROUP_DEFINITIONS
    }


@dataclass(frozen=True)
class ComparedSnapshot:
    """An already discharged checker obligation for one native sample.

    Use the monitor's frozen E- inputs for E+ observations, and its stable
    inputs for no-edge windows. `phase` is "edge" or "window". `edge` is a
    monotonic count of physical rising edges, unchanged within windows.
    `obligation` is the checker's unique (variant, reset generation, edge,
    phase/occurrence) key. Call coverage only after successful comparison and
    discharge. The checker must withhold failed or incomplete observations.
    If the checker aborts before case completion, preserve its failing result.
    The initially unknown read word may be omitted from `compared`.
    """

    obligation: tuple
    edge: int
    phase: str
    inputs: Mapping[str, int]
    outputs: Mapping[str, int]
    compared: frozenset[str]

    def __post_init__(self):
        object.__setattr__(self, "inputs", MappingProxyType(dict(self.inputs)))
        object.__setattr__(self, "outputs", MappingProxyType(dict(self.outputs)))
        object.__setattr__(self, "compared", frozenset(self.compared))

    @property
    def word(self):
        return self.outputs["mbist_outdata"] if "mbist_outdata" in self.compared else None


def _route(array):
    if 0x11 <= array <= 0x1A:
        return "0"
    if 0x1B <= array <= 0x22:
        return "1"
    return "outside"


def _command_history(command):
    if command is None:
        return None
    array, broadcast = command
    route = _route(array)
    if broadcast:
        return "broadcast-out" if route == "outside" else "broadcast-in"
    return "reset-empty" if route == "outside" else f"single-{route}"


def _pair(inputs, name):
    return tuple(inputs[f"toNextPipeline_{route}_{name}"] for route in ROUTES)


def _payload(inputs):
    return tuple(inputs[f"mbist_{field}"] for field in PAYLOAD_BITS)


def _visible_payload(values):
    addr, addr_rd, be, indata = values
    return bool(addr & 0x3FF and addr_rd & 0x3FF and be & 1 and indata & ((1 << 137) - 1))


def _different_payload(before, after):
    return all(old != new for old, new in zip(before, after, strict=True))


def _changed_only(old, current, fields):
    changed = {key for key in INPUTS if old.inputs[key] != current.inputs[key]}
    return bool(changed) and changed <= fields


class FunctionalCoverage:
    """Consume consecutive compared native snapshots, including setup edges.

    One instance per independently reset testcase. Feed observed reset,
    rising-edge and no-edge obligations in chronological order. Required
    preconditions (e.g. prior activation, compared nonzero read and paired
    input changes) are established here using that stream. No scenario label,
    transaction stimulus object or model prediction is needed as a bin key.
    """

    def __init__(self, *, capture=True):
        self.groups = make_groups(capture=capture)
        self._seen = set()
        self._last = None
        self._last_edge = None
        self._last_data_edge = None
        self._command = None
        self._payload = (0, 0, 0, 0)
        self._width_baselines = set()
        self._outside_origin = None
        self._reset_control = False
        self._reset_prestate = False
        self._recovery = None
        self._inactive_recovery_edge = None
        self._first_recovery_edge = None

    def sample_compared(self, frame: ComparedSnapshot):
        """Sample once after the checker compared and discharged the observation."""
        if (
            frame.phase not in ("edge", "window")
            or not INPUTS <= frame.inputs.keys()
            or not REQUIRED_OUTPUTS <= frame.compared <= OUTPUTS
            or not frame.compared <= frame.outputs.keys()
        ):
            raise ValueError("coverage requires a complete compared stable snapshot")
        if frame.obligation in self._seen:
            raise ValueError(f"duplicate coverage obligation {frame.obligation!r}")
        if self._last is not None:
            expected_edge = self._last.edge + (frame.phase == "edge")
            if frame.edge != expected_edge:
                raise ValueError("coverage snapshots must preserve all observed rising edges")

        inputs = frame.inputs
        region = _route(inputs["mbist_array"])
        source = ("broadcast" if inputs["mbist_all"] else
                  "idle" if not inputs["mbist_req"] else
                  "miss" if region == "outside" else "request")
        active = source in ("broadcast", "request")
        enables = f'{inputs["mbist_readen"]}{inputs["mbist_writeen"]}'
        ack = _pair(inputs, "ack")
        old_history = _command_history(self._command)
        same_window = self._last is not None and self._last.edge == frame.edge
        released = not inputs["reset"]
        if released and old_history is not None:
            self._selection(frame, region, source, old_history)
            self._payload_points(frame, region, source, enables, ack, old_history)
            self._ack_points(frame, source, ack, old_history, same_window)
            self._return_points(frame, region, source, enables, ack, old_history, same_window)
        self._reset_points(frame, region, source, ack, active)

        if not released:
            self._command = (0, 0)
            self._payload = (0, 0, 0, 0)
            self._last_data_edge = None
            self._outside_origin = None
            self._width_baselines.clear()
        elif frame.phase == "edge" and active:
            self._command = (inputs["mbist_array"], inputs["mbist_all"])
            if enables != "00":
                self._payload = _payload(inputs)
                self._last_data_edge = frame
        if frame.phase == "edge":
            self._last_edge = frame
        self._seen.add(frame.obligation)
        self._last = frame

    def _sample(self, group, **cells):
        if cells:
            # An ineligible point gets no bin match. Toffee extracts every
            # point's source from the same sample mapping.
            definition = DEFINITIONS_BY_NAME[group]
            sample = {point.name: cells.get(point.name) for point in definition.points}
            for cross in definition.crosses:
                if cross.name in cells:
                    sample.update(zip(cross.points, cells[cross.name], strict=True))
            self.groups[group].sample(sample)

    def _selection(self, frame, region, source, history):
        # SC-SELECT-RANGE / HOLD / BROADCAST. Both command/addr paths and req
        # are in REQUIRED_OUTPUTS; capture from the same compared snapshot.
        inputs = frame.inputs
        old_array, _ = self._command
        cells = {}
        if frame.phase == "window":
            if (history in HISTORY and not self._last.inputs["reset"]
                    and _changed_only(self._last, frame, {"mbist_array", "mbist_all"})):
                cells["hold_history"] = (history, "no-edge")
        else:
            single = history in HISTORY[:2]
            array = inputs["mbist_array"]
            if (source in ("request", "miss") and single and history != f"single-{region}"
                    and (inputs["mbist_readen"] or inputs["mbist_writeen"])
                    and _visible_payload(_payload(inputs))):
                cells["array_code"] = array
            if (source == "request" and single and self._last_edge is not None
                    and self._last_edge.inputs["mbist_array"] == old_array
                    and self._last_edge.inputs["mbist_req"]):
                key = f"0x{old_array:02x}-to-0x{array:02x}"
                if (old_array, array) in (
                    (0x19, 0x1A), (0x1A, 0x1B), (0x1B, 0x1C), (0x1C, 0x1B),
                    (0x1B, 0x1A), (0x1F, 0x20),
                ):
                    cells["array_transition"] = key
            if (history in HISTORY and source in ("miss", "idle")
                    and array != old_array and self._last_edge is not None
                    and (inputs["mbist_readen"], inputs["mbist_writeen"])
                    != (self._last_edge.inputs["mbist_readen"], self._last_edge.inputs["mbist_writeen"])):
                cells["hold_history"] = (history, source)
            if single and array != old_array and not inputs["mbist_req"]:
                cells["broadcast_control"] = (region, "on" if inputs["mbist_all"] else "off")
        self._sample("G-SELECT", **cells)

    def _payload_points(self, frame, region, source, enables, ack, history):
        # SC-PAYLOAD-ENABLE / WIDTH. The checker compared both addresses,
        # masks and data along with both routes' qualification.
        values = _payload(frame.inputs)
        cells = {}
        if frame.phase == "window":
            if (all(self._payload) and not self._last.inputs["reset"]
                    and _changed_only(self._last, frame, {f"mbist_{field}" for field in PAYLOAD_BITS})):
                cells["payload_hold"] = "no-edge"
            self._sample("G-PAYLOAD", **cells)
            return

        active = source in ("request", "broadcast")
        if ack == (0, 0) and _visible_payload(self._payload) and _different_payload(self._payload, values):
            cells["source_enable"] = (source, enables)
            if (source == "request" and enables == "00" and history in HISTORY[:2]
                    and history != f"single-{region}"):
                cells["zero_enable_switch"] = f"{history[-1]}-to-{region}"
        if active and enables != "00":
            vector = self._width_vector(frame, region, source, values)
            if vector is not None:
                cells["width_vectors"] = vector
            if source == "broadcast" and values == PAYLOAD_BASE:
                array = frame.inputs["mbist_array"]
                if array in (0x11, 0x31):
                    cells["broadcast_truncation"] = f"array-0x{array:02x}"
        self._sample("G-PAYLOAD", **cells)

    def _width_vector(self, frame, region, source, values):
        if source == "broadcast":
            inputs = frame.inputs
            control = (inputs["mbist_array"], inputs["mbist_readen"], inputs["mbist_writeen"])
            if values == PAYLOAD_BASE:
                self._width_baselines.add(control)
                return "base"
            if control in self._width_baselines:
                if values == (0, 0, 0, 0):
                    return "all-zero"
                if values == PAYLOAD_ONES:
                    return "all-one"
                return FLIPS.get(values)
        elif _visible_payload(values):
            return f"single-{region}"
        return None

    def _ack_points(self, frame, source, ack, history, same_window):
        # SC-ACK-QUAL / PHASE. Use the compared downstream req, and require
        # an inactive edge to establish the request sample in the matrix.
        previous = self._last
        edge = self._last_edge
        req = frame.outputs["toNextPipeline_0_req"]
        pair = f"{ack[0]}{ack[1]}"
        cells = {}
        if frame.phase == "window" and same_window and edge is not None and not edge.inputs["reset"]:
            if (not edge.inputs["mbist_all"] and _route(edge.inputs["mbist_array"]) == "outside"
                    and all(edge.inputs[key] == frame.inputs[key]
                            for key in INPUTS - {"toNextPipeline_0_ack", "toNextPipeline_1_ack"})):
                cells["history_req_ack"] = (history, str(req), pair)
                if req and previous.outputs["mbist_ack"]:
                    if ack == (0, 0) and _changed_only(previous, frame, {
                        "toNextPipeline_0_ack", "toNextPipeline_1_ack",
                    }):
                        cells["ack_window"] = "fall-to-00"
                    elif ack != (0, 0) and all(previous.inputs[key] == frame.inputs[key] for key in INPUTS):
                        cells["ack_window"] = "stable-high"
            if (history in HISTORY[:2] and ack == (0, 1)
                    and _changed_only(previous, frame, {"mbist_req"}) and req != frame.inputs["mbist_req"]):
                cells["request_phase"] = "withdraw-window" if req else "restore-window"
        elif frame.phase == "edge":
            if (history in HISTORY[:2] and source in ("miss", "idle") and ack == (0, 1)
                    and previous.phase == "window" and not previous.inputs["reset"]
                    and _pair(previous.inputs, "ack") == ack
                    and previous.inputs["mbist_req"] == frame.inputs["mbist_req"]
                    and previous.outputs["toNextPipeline_0_req"] != req):
                cells["request_phase"] = "restore-edge" if req else "withdraw-edge"
            if (source in ("request", "broadcast") and self._last_data_edge is edge
                    and edge is not None and ack == _pair(edge.inputs, "ack") == (0, 0)
                    and (frame.inputs["mbist_readen"] or frame.inputs["mbist_writeen"])
                    and _different_payload(self._payload, _payload(frame.inputs))
                    and (frame.inputs["mbist_array"], frame.inputs["mbist_all"]) != self._command):
                cells["request_phase"] = "low-ack-overwrite"
        self._sample("G-ACK", **cells)

    def _return_points(self, frame, region, source, enables, ack, history, same_window):
        # SC-RETURN-SWAP / BROADCAST / WAIT-EMPTY. Both command qualification
        # and the full read word must be compared. Unknown or equal data cannot
        # satisfy a bin that needs to distinguish old, new, and retained reads.
        previous = self._last
        word = frame.word
        if word is None:
            return
        old_word = previous.word
        returns = _pair(frame.inputs, "outdata")
        cells = {}
        if frame.phase == "window":
            if (same_window and old_word and all(returns) and returns[0] != returns[1]
                    and word == old_word and word not in returns
                    and _changed_only(previous, frame, {"toNextPipeline_0_outdata", "toNextPipeline_1_outdata"})):
                cells["return_hold"] = "no-edge"
            self._sample("G-RETURN", **cells)
            return

        old_route = _route(self._command[0])
        active = source in ("request", "broadcast")
        distinct = all(returns) and returns[0] != returns[1]
        advancing = old_word is not None and distinct and word != old_word
        if active and old_route in ROUTES and distinct and word == returns[int(old_route)]:
            if (source == "request" and region != old_route and ack == (0, 0) and advancing
                    and returns[0] >> 137 and returns[1] & (1 << 136)):
                cells["old_route_switch"] = f"{old_route}-to-{region}"
            if (region in ROUTES and enables == "00"
                    and (returns[0] | returns[1]) not in returns
                    and (source == "request" or not frame.inputs["mbist_req"])):
                prior = "old-broadcast" if self._command[1] else "old-single"
                cells["broadcast_read"] = (old_route, prior, source)
        if ack == (0, 0) and distinct and old_word:
            if (history in HISTORY[:2] and source == "miss"
                    and word == old_word and returns[int(old_route)] != old_word):
                cells["wait_empty"] = (old_route, "hold")
            if (history in HISTORY[:2] and source == "broadcast" and region == "outside"
                    and advancing and word == returns[int(old_route)]):
                self._outside_origin = old_route
                cells["wait_empty"] = (old_route, "load-outside")
            if (history == "broadcast-out" and source == "request" and word == 0
                    and self._outside_origin is not None and self._last_edge is not None
                    and self._last_edge.inputs["mbist_all"]
                    and _route(self._last_edge.inputs["mbist_array"]) == "outside"):
                cells["wait_empty"] = (self._outside_origin, "empty")
        if active and not (source == "broadcast" and region == "outside" and "wait_empty" in cells):
            self._outside_origin = None
        self._sample("G-RETURN", **cells)

    def _reset_points(self, frame, region, source, ack, active):
        # SC-RESET-CLEAR / RECOVER. Stable reset transition windows and the
        # first two qualified edges are counted only from a nonzero control
        # history. Start-up reset and initially unverified read words give no credit.
        previous = self._last
        if previous is None:
            return
        word, old_word = frame.word, previous.word
        reset, was_reset = frame.inputs["reset"], previous.inputs["reset"]
        returns = _pair(frame.inputs, "outdata")
        distinct = all(returns) and returns[0] != returns[1]
        cells = {}
        if reset and not was_reset:
            self._reset_prestate = (
                frame.phase == "window" and self._command is not None
                and _route(self._command[0]) in ROUTES and self._command[1]
                and old_word is not None and old_word != 0 and word == old_word
                and previous.outputs["mbist_ack"] and any(ack)
                and all(previous.outputs[name] for name in COMMAND_OUTPUTS)
            )
            self._recovery = None
            self._inactive_recovery_edge = None
            self._first_recovery_edge = None
            if self._reset_prestate:
                cells["assert_phase"] = "no-edge"
                self._recovery = "retained"
        elif reset and self._reset_prestate and frame.phase == "edge" and any(ack):
            if not active and old_word and word == old_word:
                cells["assert_phase"] = "inactive-edge"
            if active and old_word and word == 0 and distinct:
                cells["assert_phase"] = "active-edge"
                self._recovery = "cleared"
        elif not reset and was_reset:
            if self._recovery and frame.phase == "window" and any(ack) and word == old_word:
                cells["recovery"] = (self._recovery, "release")
            else:
                self._recovery = None
        elif not reset and frame.phase == "edge":
            if self._recovery and any(ack) and word is not None:
                first = self._first_recovery_edge
                if source == "miss" and first is None and word == old_word:
                    cells["recovery"] = (self._recovery, "inactive")
                    self._inactive_recovery_edge = frame.edge
                elif source == "request" and distinct:
                    if first is None and self._inactive_recovery_edge == frame.edge - 1 and word == 0:
                        cells["recovery"] = (self._recovery, f"first-{region}")
                        self._first_recovery_edge = (frame.edge, region)
                    elif (first is not None and first[0] == frame.edge - 1
                          and region != first[1] and word == returns[int(first[1])]):
                        cells["recovery"] = (self._recovery, f"{first[1]}-to-{region}")
                        self._recovery = None
                    else:
                        self._recovery = None
                elif active:
                    self._recovery = None
            if (not self._recovery and self._first_recovery_edge is None and active and distinct and any(ack)
                    and old_word and word in returns and self._command is not None and self._command[1]
                    and _route(self._command[0]) in ROUTES
                    and word == returns[int(_route(self._command[0]))]
                    and all(previous.outputs[name] for name in COMMAND_OUTPUTS)):
                cells["assert_phase"] = "released-control"
        self._sample("G-RESET", **cells)
