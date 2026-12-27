"""Toffee coverage for the public Slice 3 diagnostic contract.

See docs/spec/verification/l2_slice3_pipeline.md for the S-L2S3-* vectors,
legality boundary, and completion windows. The Monitor emits immutable port
snapshots. Its single consumer finishes the checker comparisons and passes
the resulting checkpoint observations to SliceCoverage.sample(). Coverage
does not drive, register a phase trigger, supply expected values, or decide
transaction completion. Production legality and independent product oracles
remain OPEN.
"""

from dataclasses import dataclass
from enum import Enum
from types import MappingProxyType
from typing import Iterable, Mapping

from toffee import Bin, CoverGroupDef, CoverPointDef


class Phase(str, Enum):
    BEFORE_EDGE = "before_edge"
    AFTER_EDGE = "after_edge"
    BETWEEN_EDGES = "between_edges"


@dataclass(frozen=True)
class Snapshot:
    """Stable public pin reads with a capture ordinal and completed-rise count."""

    ordinal: int
    rises: int
    phase: Phase
    pins: Mapping[str, int]

    def __post_init__(self):
        if self.ordinal < 0 or self.rises < 0 or not isinstance(self.phase, Phase):
            raise ValueError("invalid Monitor capture ordinal, completed-rise count or phase")
        pins = dict(self.pins)
        for pin, width in PIN_WIDTHS.items():
            value = pins.get(pin)
            if not isinstance(value, int) or not 0 <= value < 1 << width:
                raise ValueError(f"missing or invalid {width}-bit Monitor pin {pin}")
        object.__setattr__(self, "pins", MappingProxyType(pins))


@dataclass(frozen=True)
class ComparedSnapshot:
    """The checker supplies actual values of fields it compared and matched.

    Failed or skipped comparisons remain in the checker evidence. It must
    report failures independently of any coverage call. Each field key is the
    exact public pin name. A partial comparison cannot certify a whole field.
    """

    snapshot: Snapshot
    matched_fields: Mapping[str, int]

    def __post_init__(self):
        matched = dict(self.matched_fields)
        for pin, actual in matched.items():
            if self.snapshot.pins[pin] != actual:
                raise ValueError(f"comparison has a different actual value for {pin}")
        object.__setattr__(self, "matched_fields", MappingProxyType(matched))


@dataclass(frozen=True)
class CheckpointObservation:
    """One checkpoint's comparisons for a sample and its checked history.

    'previous' is the stable preceding observation for the comparison. At
    E+ it must be the paired E- with the same driven inputs. At I/E- it
    belongs to the same completed edge. 'reference' supplies a width or
    hold baseline, or the reset release snapshot. 'history' carries the
    earlier checked E+ snapshots for a multi-edge ACK wait.
    """

    checkpoint: str
    current: ComparedSnapshot
    previous: ComparedSnapshot
    reference: ComparedSnapshot | None = None
    history: tuple[ComparedSnapshot, ...] = ()


ROUTES = ("toNextPipeline_0_", "toNextPipeline_1_")
COMMAND = ("array", "all", "req", "readen", "writeen", "be", "addr", "addr_rd", "indata")
SELECTED = ("array", "all", "req", "readen", "writeen", "addr", "addr_rd")
PAYLOAD_FIELDS = ("be", "addr", "addr_rd", "indata")
RETURN_INPUTS = tuple(route + "outdata" for route in ROUTES)
ACK_INPUTS = tuple(route + "ack" for route in ROUTES)
INPUTS = ("reset",) + tuple("mbist_" + field for field in COMMAND) + ACK_INPUTS + RETURN_INPUTS
_UPSTREAM_WIDTHS = dict(zip(COMMAND, (7, 1, 1, 1, 1, 8, 13, 13, 148)))
PIN_WIDTHS = {
    "clock": 1, "reset": 1, "mbist_ack": 1, "mbist_outdata": 148,
    **{"mbist_" + field: width for field, width in _UPSTREAM_WIDTHS.items()},
    **dict(zip(ACK_INPUTS, (1, 1))),
    **dict(zip(RETURN_INPUTS, (148, 137))),
    **{ROUTES[0] + field: width for field, width in dict(_UPSTREAM_WIDTHS, addr=10, addr_rd=10).items()},
    **{ROUTES[1] + field: width for field, width in dict(_UPSTREAM_WIDTHS, be=1, indata=137).items()},
}


def _ports(fields):
    return frozenset(route + field for route in ROUTES for field in fields)


ROUTE_SELECT = _ports(("array", "all"))
ROUTE_REQ = _ports(("req",))
ROUTE_CMD = _ports(COMMAND)
ROUTE_VISIBLE = _ports(SELECTED)
ROUTE_PAYLOAD = _ports(PAYLOAD_FIELDS)
ACK_VISIBLE = ROUTE_REQ | ROUTE_SELECT | {"mbist_ack"}
RETURN_VISIBLE = ACK_VISIBLE | _ports(("readen", "writeen")) | {"mbist_outdata"}
ROUTE_WAIT = ROUTE_CMD | {"mbist_ack"}
RESET_COMMAND = ROUTE_CMD | {"mbist_ack"}

HISTORIES = ("empty", "route0", "route1", "full")
MISSES = (0x46, 0x59, 0x00, 0x7F)
RW = ("neither", "write", "read", "both")
FEEDBACK = ("neither", "route1", "route0", "both")
PAIRS = ("stay_0", "switch_0_to_1", "switch_1_to_0", "stay_1")
ADDRESS_VALUES = (0x000, 0x3FF, 0x400, 0x1FFF, 0x155, 0x555, 0x955, 0x1155)
WIDTH1_BITS = {
    "addr": (10, 11, 12),
    "addr_rd": (10, 11, 12),
    "be": tuple(range(8)),
    "indata": (0, 136, 137, 147),
}
RESET_PHASES = ("assertion", "held_edge", "release", "first_edge")
RESET_READ_PHASES = (
    "assertion", "held_inactive", "held_all_without_req", "held_id_with_req",
    "release", "first_edge", "second_edge",
)

REQ_BROADCAST = "C-L2S3-REQ-BROADCAST"
SEL_HIT = "C-L2S3-SEL-HIT"
SEL_ALL = "C-L2S3-SEL-ALL"
SEL_EMPTY = "C-L2S3-SEL-EMPTY"
SEL_HOLD = "C-L2S3-SEL-HOLD"
OP_SAMPLE = "C-L2S3-OP-SAMPLE"
PAY_SAMPLE = "C-L2S3-PAY-SAMPLE"
PAY_HOLD = "C-L2S3-PAY-HOLD"
PAY_WIDTH_0 = "C-L2S3-PAY-WIDTH-0"
PAY_WIDTH_1 = "C-L2S3-PAY-WIDTH-1"
ACK_LIVE = "C-L2S3-ACK-LIVE"
RETURN_PHASE = "C-L2S3-RETURN-PHASE"
RETURN_EMPTY = "C-L2S3-RETURN-EMPTY"
RETURN_HOLD = "C-L2S3-RETURN-HOLD"
RESET_CMD = "C-L2S3-RESET-CMD"
RESET_RETURN = "C-L2S3-RESET-RETURN"

# Deferred checkpoints retain the original scenario disposition in the spec.
# There is no public evidence here for a time-zero or product-level bin.
DEFERRED_CHECKPOINTS = {
    "C-L2S3-RESET-INIT": "effective build settings and observable time-zero reset",
    "C-L2S3-OPEN-CTRL-01": "production legal domain and actual acceptance",
    "C-L2S3-OPEN-ACK-01": "target acceptance, commit, completion and liveness",
    "C-L2S3-OPEN-RETURN-01": "valid, identity and consumer obligation",
    "C-L2S3-OPEN-RESET-01": "platform reset and in-flight obligations",
    "C-L2S3-OPEN-EXEC-01": "signed build and execution evidence",
}

# Stable trace anchors from the design/verification specifications. Formal
# samples happen only after the checker has matched the required public fields;
# otherwise the classifier still receives no coverage credit.
GROUP_TRACE = MappingProxyType({
    "G-L2S3-SELECT": MappingProxyType({
        "requirements": (
            "L2S3-SEL-HIT", "L2S3-SEL-ALL", "L2S3-SEL-EMPTY",
            "L2S3-SEL-HOLD", "OPEN-CTRL-01",
        ),
        "scenarios": (
            "S-L2S3-SEL-HIT", "S-L2S3-SEL-ALL",
            "S-L2S3-SEL-EMPTY", "S-L2S3-SEL-HOLD",
            "S-L2S3-OPEN-CTRL-01",
        ),
        "observation": "Both route selection, operation and gated-address outputs plus broadcast req.",
        "sampling_phase": "Monitor snapshots at I, E- and E+; edge and stable-pair classifiers.",
        "comparison": "_CHECKPOINT_SAMPLERS requires matched current and prior public fields.",
    }),
    "G-L2S3-PAYLOAD": MappingProxyType({
        "requirements": (
            "L2S3-OP-SAMPLE", "L2S3-PAY-SAMPLE", "L2S3-PAY-HOLD",
            "L2S3-PAY-WIDTH-0", "L2S3-PAY-WIDTH-1", "OPEN-CTRL-01",
        ),
        "scenarios": (
            "S-L2S3-OP-SAMPLE", "S-L2S3-PAY-SAMPLE", "S-L2S3-PAY-HOLD",
            "S-L2S3-PAY-WIDTH-0", "S-L2S3-PAY-WIDTH-1",
            "S-L2S3-OPEN-CTRL-01",
        ),
        "observation": "Both route operation, mask, address and write-data outputs.",
        "sampling_phase": "Pre-edge to post-edge pairs, stable input windows and an earlier width baseline.",
        "comparison": "Matched ROUTE_VISIBLE/ROUTE_CMD fields gate each payload bin.",
    }),
    "G-L2S3-ACK": MappingProxyType({
        "requirements": ("L2S3-REQ-BROADCAST", "L2S3-ACK-LIVE", "OPEN-ACK-01"),
        "scenarios": (
            "S-L2S3-REQ-BROADCAST", "S-L2S3-ACK-LIVE", "S-L2S3-OPEN-ACK-01",
        ),
        "observation": "Both route req outputs, sampled request history, route selection and mbist_ack.",
        "sampling_phase": "Stable low phases, rising-edge transitions and checked multi-edge waits.",
        "comparison": "Matched ACK_VISIBLE and ROUTE_WAIT fields gate feedback, withdrawal and wait bins.",
    }),
    "G-L2S3-RETURN": MappingProxyType({
        "requirements": (
            "L2S3-RETURN-PHASE", "L2S3-RETURN-EMPTY",
            "L2S3-RETURN-HOLD", "OPEN-RETURN-01",
        ),
        "scenarios": (
            "S-L2S3-RETURN-PHASE", "S-L2S3-RETURN-EMPTY",
            "S-L2S3-RETURN-HOLD", "S-L2S3-OPEN-RETURN-01",
        ),
        "observation": "mbist_outdata, both route feedback words and pre-edge selection history.",
        "sampling_phase": "I/E- stable windows, E- to E+ captures and non-active edge holds.",
        "comparison": "Matched RETURN_VISIBLE and ROUTE_CMD fields gate route, empty and hold bins.",
    }),
    "G-L2S3-RESET": MappingProxyType({
        "requirements": (
            "L2S3-RESET-CMD", "L2S3-RESET-RETURN",
            "L2S3-RESET-INIT", "OPEN-RESET-01",
        ),
        "scenarios": (
            "S-L2S3-RESET-CMD", "S-L2S3-RESET-RETURN", "S-L2S3-RESET-INIT",
            "S-L2S3-OPEN-RESET-01",
        ),
        "observation": "Both route command fields, mbist_ack, mbist_outdata and release history.",
        "sampling_phase": "Assertion, held edge, release and first/second post-release rising edges.",
        "comparison": "Matched RESET_COMMAND/ROUTE_SELECT fields plus a checked release reference.",
    }),
    "G-L2S3-EXEC": MappingProxyType({
        "requirements": ("OPEN-EXEC-01",),
        "scenarios": ("S-L2S3-OPEN-EXEC-01",),
        "observation": "Signed build, run, functional/native coverage and failure review evidence.",
        "sampling_phase": "No leaf functional bin; execution evidence is reviewed in later stages.",
        "comparison": "Deferred until real current-baseline runs exist; never synthesized by sampling.",
    }),
})

CHECKPOINT_TRACE = MappingProxyType({
    checkpoint: MappingProxyType({
        "requirement": (
            checkpoint[len("C-L2S3-"):]
            if checkpoint.startswith("C-L2S3-OPEN-")
            else checkpoint[2:]
        ),
        "scenario": "S-" + checkpoint[2:],
    })
    for checkpoint in (
        REQ_BROADCAST, SEL_HIT, SEL_ALL, SEL_EMPTY, SEL_HOLD,
        OP_SAMPLE, PAY_SAMPLE, PAY_HOLD, PAY_WIDTH_0, PAY_WIDTH_1,
        ACK_LIVE, RETURN_PHASE, RETURN_EMPTY, RETURN_HOLD,
        RESET_CMD, RESET_RETURN, *DEFERRED_CHECKPOINTS,
    )
})


def _named(labels):
    return {label: value for value, label in enumerate(labels)}


def _point(name, checkpoint, labels):
    return (name, checkpoint, _named(labels))


# Each cross is a CoverPointDef whose mutually exclusive bins enumerate the
# named combinations. Sparse crosses contain the applicable scenario arms.
# ACK truth deliberately enumerates the full 4 x 2 x 4 contract.
_GROUP_POINTS = {
    "G-L2S3-SELECT": (
        _point("hit_id", SEL_HIT, (f"id_{code:02x}" for code in range(0x47, 0x59))),
        _point("switch_direction", SEL_HIT, (PAIRS[1], PAIRS[2])),
        _point("hit_phase", SEL_HIT, ("input_changed_before_edge", "captured")),
        _point("all_id_x_req", SEL_ALL,
               (f"{id_class}_req{req}" for id_class in ("hit", "miss") for req in (0, 1))),
        _point("all_history", SEL_ALL, ("no_req_single_hold", "entry", "held", "exit")),
        _point("empty_miss", SEL_EMPTY, (f"id_{code:02x}" for code in MISSES)),
        _point("held_history_x_input", SEL_HOLD,
               (f"{route}_{cause}" for route in HISTORIES[1:]
                for cause in (*(f"id_{code:02x}" for code in MISSES), "hit_no_req"))),
    ),
    "G-L2S3-PAYLOAD": (
        _point("active_rw", OP_SAMPLE, RW),
        _point("op_phase", OP_SAMPLE, ("before_edge_hold", "inactive_edge_hold", "active_00_switch")),
        _point("load_mode_x_rw", PAY_SAMPLE,
               ("full_req0_write", "full_req0_read", "full_req0_both",
                "full_req1_write", "full_req1_read", "single_write")),
        _point("hold_direction_x_step", PAY_HOLD,
               (f"to_{lane}_{step}" for lane in (0, 1)
                for step in ("active_00", "inactive_rw", "qualified_update"))),
        _point("width0_address_x_pattern", PAY_WIDTH_0,
               (f"{field}_{value:04x}" for field in ("addr", "addr_rd") for value in ADDRESS_VALUES)),
        _point("width0_closed", PAY_WIDTH_0, ("payload_visible",)),
        _point("width1_field_x_bit", PAY_WIDTH_1,
               (f"{field}_{bit}" for field, bits in WIDTH1_BITS.items() for bit in bits)),
        _point("width1_closed", PAY_WIDTH_1, ("payload_visible",)),
    ),
    "G-L2S3-ACK": (
        _point("request_history_x_phase", REQ_BROADCAST,
               (f"{route}_{event}" for route in HISTORIES
                for event in ("rise_before_edge", "rise_after_edge",
                              "fall_before_edge", "fall_after_edge", "all_with_req_low"))),
        _point("feedback", ACK_LIVE, FEEDBACK),
        _point("truth_history_x_req_x_ack", ACK_LIVE,
               (f"{route}_req{req}_{feedback}" for route in HISTORIES
                for req in (0, 1) for feedback in FEEDBACK)),
        _point("withdrawal_phase", ACK_LIVE,
               ("ack_withdrawn_between_edges", "req_low_before_edge", "req_low_after_edge")),
        _point("wait_route_x_mode_x_edge", ACK_LIVE,
               (f"route{lane}_{mode}_{edge}" for lane in (0, 1)
                for mode in ("hold", "update") for edge in ("first", "third"))),
    ),
    "G-L2S3-RETURN": (
        _point("active_route_pair", RETURN_PHASE, PAIRS),
        _point("return_word_boundary", RETURN_PHASE,
               ("route0_high_word", "route1_bit136_low", "route1_bit136_high")),
        *(
            _point("old_route_x_" + axis, RETURN_PHASE,
                   (f"route{lane}_{arm}" for lane in (0, 1) for arm in arms))
            for axis, arms in {
                "old_all": ("single", "full"),
                "old_req": ("req0", "req1"),
                "old_rw": ("rw00", "rw10"),
                "current_all": ("single", "full"),
                "current_req": ("req0", "req1"),
                "current_rw": ("rw00", "rw10"),
                "current_ack": ("ack00", "ack11"),
            }.items()
        ),
        _point("old_route_x_bypass_controls", RETURN_PHASE, ("route0", "route1")),
        _point("empty_source", RETURN_EMPTY,
               ("empty_to_single", "empty_to_full", "miss_full_to_single", "selected_control")),
        _point("return_hold_route_x_phase", RETURN_HOLD,
               (f"route{lane}_{event}" for lane in (0, 1)
                for event in ("feedback_word_change", "ack_assertion", "ack_withdrawal", "miss_edge",
                              "no_req_edge", "refresh_edge"))),
    ),
    "G-L2S3-RESET": (
        _point("command_phase", RESET_CMD, RESET_PHASES),
        _point("read_phase_x_activity", RESET_RETURN, RESET_READ_PHASES),
    ),
}

GROUP_NAMES = {family: family.rsplit("-", 1)[1].lower() for family in _GROUP_POINTS}

FORMAL_DEFINITIONS = {
    family: CoverGroupDef(GROUP_NAMES[family], tuple(
        CoverPointDef(name, {label: Bin.values(value) for label, value in bins.items()},
                      description=checkpoint)
        for name, checkpoint, bins in points
    ))
    for family, points in _GROUP_POINTS.items()
}

_SELFTEST = CoverGroupDef("selftest", (
    CoverPointDef("probe", {"seen": Bin.values(1)}, description="Auxiliary sampling"),
))


def make_selftest_group():
    """Isolated group for report() assertions in the later environment selftest."""
    return _SELFTEST.instantiate("l2_slice3_pipeline.coverage_selftest", capture=False)


def _checked(sample, fields):
    return sample is not None and fields <= sample.matched_fields.keys()


def _rw(pins, prefix="mbist_"):
    return 2 * pins[prefix + "readen"] + pins[prefix + "writeen"]


def _history(pins):
    id0, id1 = (pins[route + "array"] for route in ROUTES)
    all0, all1 = (pins[route + "all"] for route in ROUTES)
    if all0 == all1 == 1 and id0 == id1:
        return "full"
    if all0 or all1:
        return None
    if 0x47 <= id0 <= 0x50 and id1 == 0:
        return "route0"
    if 0x51 <= id1 <= 0x58 and id0 == 0:
        return "route1"
    return "empty" if id0 == id1 == 0 else None


def _id_lane(code):
    if 0x47 <= code <= 0x50:
        return 0
    if 0x51 <= code <= 0x58:
        return 1
    return None


def _picked_lane(pins):
    route = _history(pins)
    if route == "full":
        return _id_lane(pins[ROUTES[0] + "array"])
    return {"route0": 0, "route1": 1}.get(route)


def _activity(pins):
    if pins["mbist_all"]:
        return "all"
    if pins["mbist_req"] and _id_lane(pins["mbist_array"]) is not None:
        return "hit"
    return None


def _req(pins):
    req0, req1 = (pins[route + "req"] for route in ROUTES)
    return req0 if req0 == req1 else None


def _bits(pins, fields):
    left, right = (pins[field] for field in fields)
    return 2 * left + right


def _same(left, right, fields):
    return all(left[field] == right[field] for field in fields)


def _edge_pair(current, previous):
    return (current.phase == Phase.AFTER_EDGE and previous.phase == Phase.BEFORE_EDGE
            and current.rises == previous.rises + 1
            and _same(current.pins, previous.pins, INPUTS))


def _stable_pair(current, previous):
    return (current.phase in (Phase.BETWEEN_EDGES, Phase.BEFORE_EDGE)
            and previous.rises == current.rises
            and current.pins["clock"] == 0)


def _label(name, value):
    return {name: value}


def _select_hit(obs):
    old, now = obs.previous.snapshot, obs.current.snapshot
    p, q = old.pins, now.pins
    lane = _id_lane(q["mbist_array"])
    if lane is None or q["reset"] or q["mbist_all"] or not q["mbist_req"]:
        return {}
    if (_stable_pair(now, old) and p["mbist_array"] != q["mbist_array"]
            and _same(p, q, ROUTE_SELECT)):
        return _label("hit_phase", "input_changed_before_edge")
    if not _edge_pair(now, old) or _history(q) != f"route{lane}":
        return {}
    if q[ROUTES[lane] + "array"] != q["mbist_array"]:
        return {}
    samples = {"hit_id": f"id_{q['mbist_array']:02x}", "hit_phase": "captured"}
    old_lane = _picked_lane(p)
    if _history(p) in HISTORIES[1:3] and old_lane != lane:
        old_id = p[ROUTES[old_lane] + "array"]
        if (old_id, q["mbist_array"]) in ((0x50, 0x51), (0x51, 0x50)):
            samples["switch_direction"] = PAIRS[2 * old_lane + lane]
    return samples


def _select_all(obs):
    old, now = obs.previous.snapshot, obs.current.snapshot
    p, q = old.pins, now.pins
    if not _edge_pair(now, old) or q["reset"]:
        return {}
    before, after = _history(p), _history(q)
    samples = {}
    if q["mbist_all"] and after == "full" and q[ROUTES[0] + "array"] == q["mbist_array"]:
        kind = "hit" if _id_lane(q["mbist_array"]) is not None else "miss"
        samples["all_id_x_req"] = f"{kind}_req{q['mbist_req']}"
        if before in HISTORIES[1:3]:
            samples["all_history"] = "entry"
    elif before == "full":
        if after == "full" and not _activity(q):
            samples["all_history"] = "held"
        elif after in HISTORIES[1:3] and _activity(q) == "hit":
            samples["all_history"] = "exit"
    elif before in HISTORIES[1:3] and before == after and not _activity(q):
        if not q["mbist_req"] and _id_lane(q["mbist_array"]) is not None:
            samples["all_history"] = "no_req_single_hold"
    return samples


def _select_reject(obs):
    old, now = obs.previous.snapshot, obs.current.snapshot
    p, q = old.pins, now.pins
    if not _edge_pair(now, old) or q["reset"] or _activity(q):
        return {}
    route = _history(p)
    if route != _history(q) or not _same(p, q, ROUTE_CMD - ROUTE_REQ):
        return {}
    code = q["mbist_array"]
    miss = code in MISSES and q["mbist_req"] and _rw(q) == 3
    if obs.checkpoint == SEL_EMPTY:
        if route == "empty" and miss and not any(p[field] for field in ROUTE_PAYLOAD):
            return _label("empty_miss", f"id_{code:02x}")
    elif route in HISTORIES[1:] and miss:
        return _label("held_history_x_input", f"{route}_id_{code:02x}")
    elif route in HISTORIES[1:] and not q["mbist_req"] and _id_lane(code) is not None:
        return _label("held_history_x_input", f"{route}_hit_no_req")
    return {}


def _op_sample(obs):
    old, now = obs.previous.snapshot, obs.current.snapshot
    p, q = old.pins, now.pins
    if q["reset"]:
        return {}
    if (_stable_pair(now, old) and _rw(p) != _rw(q)
            and _same(p, q, _ports(("readen", "writeen")))):
        return _label("op_phase", "before_edge_hold")
    if not _edge_pair(now, old):
        return {}
    if not _activity(q):
        return (_label("op_phase", "inactive_edge_hold")
                if _same(p, q, _ports(("readen", "writeen"))) else {})
    samples = _label("active_rw", RW[_rw(q)])
    if _rw(q) == 0 and _picked_lane(p) != _picked_lane(q) and _picked_lane(q) is not None:
        samples["op_phase"] = "active_00_switch"
    return samples


def _all_payload_changed(p, q, lane):
    return all(p[ROUTES[lane] + field] != q[ROUTES[lane] + field] for field in PAYLOAD_FIELDS)


def _payload_sample(obs):
    old, now = obs.previous.snapshot, obs.current.snapshot
    p, q = old.pins, now.pins
    activity, op = _activity(q), _rw(q)
    if not _edge_pair(now, old) or q["reset"] or not activity or not op:
        return {}
    if activity == "all" and _history(q) == "full" and _all_payload_changed(p, q, 1):
        if q["mbist_req"] == 0 or op != 3:
            return _label("load_mode_x_rw", f"full_req{q['mbist_req']}_{RW[op]}")
    lane = _picked_lane(q)
    if activity == "hit" and op == 1 and lane is not None and _all_payload_changed(p, q, lane):
        return _label("load_mode_x_rw", "single_write")
    return {}


def _payload_hold(obs):
    old, now = obs.previous.snapshot, obs.current.snapshot
    p, q = old.pins, now.pins
    base = obs.reference
    if not _edge_pair(now, old) or q["reset"] or not _checked(base, ROUTE_CMD):
        return {}
    if base.snapshot.phase != Phase.AFTER_EDGE:
        return {}
    lane = _picked_lane(q)
    baseline = base.snapshot.pins
    if lane is None or _history(q) != f"route{lane}" or _history(baseline) != f"route{1 - lane}":
        return {}
    activity, op = _activity(q), _rw(q)
    continuous_payload = _ports(("be", "indata"))
    if (activity == "hit" and op == 0 and _history(p) == f"route{1 - lane}"
            and _same(baseline, q, continuous_payload)):
        return _label("hold_direction_x_step", f"to_{lane}_active_00")
    if _history(p) != _history(q):
        return {}
    if not activity and op and _same(p, q, ROUTE_PAYLOAD):
        return _label("hold_direction_x_step", f"to_{lane}_inactive_rw")
    if activity == "hit" and op and _all_payload_changed(p, q, lane):
        return _label("hold_direction_x_step", f"to_{lane}_qualified_update")
    return {}


def _width_closed(p, q, lane):
    return (_history(p) == "full" and _history(q) == f"route{1 - lane}"
            and _activity(q) == "hit" and _rw(q) == 0
            and all(q[ROUTES[lane] + field] for field in ("be", "indata"))
            and _same(p, q, (ROUTES[lane] + field for field in ("be", "indata"))))


def _width0(obs):
    old, now = obs.previous.snapshot, obs.current.snapshot
    p, q = old.pins, now.pins
    if not _edge_pair(now, old) or q["reset"]:
        return {}
    if _width_closed(p, q, 0):
        return _label("width0_closed", "payload_visible")
    if not q["mbist_all"] or _history(q) != "full" or _rw(q) != 3:
        return {}
    for field, other in (("addr", "addr_rd"), ("addr_rd", "addr")):
        value = q["mbist_" + field]
        if value in ADDRESS_VALUES and q["mbist_" + other] == 0x2A6:
            return _label("width0_address_x_pattern", f"{field}_{value:04x}")
    return {}


def _width1(obs):
    old, now = obs.previous.snapshot, obs.current.snapshot
    p, q = old.pins, now.pins
    if not _edge_pair(now, old) or q["reset"]:
        return {}
    if _width_closed(p, q, 1):
        return _label("width1_closed", "payload_visible")
    base = obs.reference
    if not _checked(base, ROUTE_CMD) or _history(q) != "full" or _rw(q) != 3:
        return {}
    baseline = base.snapshot
    reference = baseline.pins
    if (baseline.phase != Phase.AFTER_EDGE or _history(reference) != "full"
            or not reference["mbist_all"] or _rw(reference) != 3 or not q["mbist_all"]):
        return {}
    delta = {
        field: reference["mbist_" + field] ^ q["mbist_" + field]
        for field in WIDTH1_BITS
        if reference["mbist_" + field] != q["mbist_" + field]
    }
    if len(delta) == 1:
        field, mask = next(iter(delta.items()))
        for bit in WIDTH1_BITS[field]:
            if mask == 1 << bit:
                return _label("width1_field_x_bit", f"{field}_{bit}")
    return {}


def _request_broadcast(obs):
    old, now = obs.previous.snapshot, obs.current.snapshot
    p, q = old.pins, now.pins
    route = _history(p)
    before, after, driven = _req(p), _req(q), q["mbist_req"]
    if route is None or q["reset"] or before is None or after is None:
        return {}
    if _stable_pair(now, old) and before == after != driven and not q["mbist_all"]:
        direction = "rise" if driven else "fall"
        return _label("request_history_x_phase", f"{route}_{direction}_before_edge")
    if not _edge_pair(now, old):
        return {}
    if before != after == driven and not q["mbist_all"] and _history(q) == route:
        direction = "rise" if driven else "fall"
        return _label("request_history_x_phase", f"{route}_{direction}_after_edge")
    if before == after == driven == 0 and q["mbist_all"] and _history(q) == "full":
        return _label("request_history_x_phase", f"{route}_all_with_req_low")
    return {}


def _ack_wait_sample(snapshot, route):
    q = snapshot.pins
    lane = _picked_lane(q)
    return (snapshot.phase == Phase.AFTER_EDGE and not q["reset"]
            and _history(q) == route and lane is not None and _rw(q, ROUTES[lane])
            and _req(q) == 1 and _bits(q, ACK_INPUTS) == 0)


def _wait_bin(obs, route):
    old, now = obs.previous.snapshot, obs.current.snapshot
    p, q = old.pins, now.pins
    if route not in HISTORIES[1:3] or not _checked(obs.previous, ROUTE_WAIT):
        return None
    if not _checked(obs.current, ROUTE_WAIT) or not _ack_wait_sample(now, route):
        return None
    if _history(p) != route or _req(p) != 1 or not _rw(p, ROUTES[_picked_lane(q)]):
        return None
    mode = "update" if _activity(q) else "hold"
    if mode == "update" and (not _rw(q) or not _all_payload_changed(p, q, _picked_lane(q))):
        return None
    if mode == "hold" and not _same(p, q, ROUTE_CMD):
        return None
    if not obs.history:
        return f"{route}_{mode}_first"
    if len(obs.history) != 2:
        return None
    for index, earlier in enumerate(obs.history):
        snap = earlier.snapshot
        if (snap.rises != now.rises - 2 + index or not _checked(earlier, ROUTE_WAIT)
                or not _ack_wait_sample(snap, route)):
            return None
        earlier_mode = "update" if _activity(snap.pins) else "hold"
        if earlier_mode != mode:
            return None
    return f"{route}_{mode}_third"


def _ack_live(obs):
    old, now = obs.previous.snapshot, obs.current.snapshot
    p, q = old.pins, now.pins
    route = _history(q)
    req, old_req = _req(q), _req(p)
    feedback, before = _bits(q, ACK_INPUTS), _bits(p, ACK_INPUTS)
    if route is None or route != _history(p) or req is None or q["reset"]:
        return {}
    samples = {}
    if _stable_pair(now, old) and req == old_req:
        if now.phase == Phase.BETWEEN_EDGES and q["mbist_req"] == req:
            samples["feedback"] = FEEDBACK[feedback]
            samples["truth_history_x_req_x_ack"] = f"{route}_req{req}_{FEEDBACK[feedback]}"
            if req and before and not feedback:
                samples["withdrawal_phase"] = "ack_withdrawn_between_edges"
        if req and not q["mbist_req"] and feedback in (1, 2):
            samples["withdrawal_phase"] = "req_low_before_edge"
    elif _edge_pair(now, old):
        if old_req == 1 and req == q["mbist_req"] == 0 and feedback in (1, 2):
            samples["withdrawal_phase"] = "req_low_after_edge"
        waiting = _wait_bin(obs, route)
        if waiting is not None:
            samples["wait_route_x_mode_x_edge"] = waiting
    return samples


def _distinct_feedback(pins):
    data0, data1 = (pins[pin] for pin in RETURN_INPUTS)
    return data0 != data1 and data0 >> 137 != 0


def _return_phase(obs):
    old, now = obs.previous.snapshot, obs.current.snapshot
    p, q = old.pins, now.pins
    first, next_lane = _picked_lane(p), _picked_lane(q)
    if (not _edge_pair(now, old) or q["reset"] or not _activity(q)
            or first is None or next_lane is None or not _distinct_feedback(p)):
        return {}
    samples = {}
    if _history(p) in HISTORIES[1:3] and _history(q) in HISTORIES[1:3]:
        samples["active_route_pair"] = PAIRS[2 * first + next_lane]
    data1 = p[RETURN_INPUTS[1]]
    word_class = "route0_high_word" if first == 0 else (
        "route1_bit136_high" if data1 & (1 << 136) else "route1_bit136_low"
    )
    samples["return_word_boundary"] = word_class
    route = f"route{first}"
    old_all = "full" if _history(p) == "full" else "single"
    current_all = "full" if q["mbist_all"] else "single"
    samples["old_route_x_old_all"] = f"{route}_{old_all}"
    samples["old_route_x_current_all"] = f"{route}_{current_all}"
    old_req = _req(p)
    if old_req is not None:
        samples["old_route_x_old_req"] = f"{route}_req{old_req}"
    samples["old_route_x_current_req"] = f"{route}_req{q['mbist_req']}"
    for axis, op in (("old", _rw(p, ROUTES[first])), ("current", _rw(q))):
        if op in (0, 2):
            samples[f"old_route_x_{axis}_rw"] = f"{route}_rw{op:02b}"
    ack = _bits(q, ACK_INPUTS)
    if ack in (0, 3):
        samples["old_route_x_current_ack"] = f"{route}_ack{ack:02b}"
    if q["mbist_all"] and not any((q["mbist_req"], _rw(q), ack)):
        samples["old_route_x_bypass_controls"] = route
    return samples


def _return_empty(obs):
    old, now = obs.previous.snapshot, obs.current.snapshot
    p, q = old.pins, now.pins
    before, after = _history(p), _history(q)
    first = _picked_lane(p)
    if (not _edge_pair(now, old) or q["reset"] or not _activity(q)
            or not _distinct_feedback(p) or not p[RETURN_INPUTS[1]]
            or _req(p) != 1 or _req(q) != 1 or _bits(q, ACK_INPUTS)
            or p["mbist_ack"] or q["mbist_ack"]):
        return {}
    if before == "empty" and after in HISTORIES[1:3]:
        return _label("empty_source", "empty_to_single")
    if before == "empty" and after == "full":
        return _label("empty_source", "empty_to_full")
    if before == "full" and first is None and after in HISTORIES[1:3]:
        return _label("empty_source", "miss_full_to_single")
    if before in HISTORIES[1:3] and before == after:
        return _label("empty_source", "selected_control")
    return {}


def _return_hold(obs):
    old, now = obs.previous.snapshot, obs.current.snapshot
    p, q = old.pins, now.pins
    route = _history(p)
    if route not in HISTORIES[1:3] or _history(q) != route or q["reset"]:
        return {}
    event = None
    if (_stable_pair(now, old) and now.phase == Phase.BETWEEN_EDGES
            and p["mbist_outdata"] == q["mbist_outdata"]):
        old_ack, ack = _bits(p, ACK_INPUTS), _bits(q, ACK_INPUTS)
        if old_ack == ack and not _same(p, q, RETURN_INPUTS):
            event = "feedback_word_change"
        elif old_ack != ack and _same(p, q, RETURN_INPUTS):
            event = "ack_assertion" if ack else "ack_withdrawal"
    elif _edge_pair(now, old):
        if _activity(q) and p["mbist_outdata"] != q["mbist_outdata"]:
            event = "refresh_edge"
        elif not _activity(q) and p["mbist_outdata"] == q["mbist_outdata"]:
            event = "miss_edge" if q["mbist_req"] else "no_req_edge"
    return _label("return_hold_route_x_phase", f"{route}_{event}") if event else {}


def _reset_phase(obs):
    old, now = obs.previous.snapshot, obs.current.snapshot
    p, q = old.pins, now.pins
    if _stable_pair(now, old) and now.phase == Phase.BETWEEN_EDGES and not p["clock"]:
        if p["reset"] == 0 and q["reset"] == 1:
            return "assertion"
        if p["reset"] == 1 and q["reset"] == 0:
            return "release"
    if not _edge_pair(now, old):
        return None
    if q["reset"]:
        return "held_edge"
    release = obs.reference
    if not _checked(release, ROUTE_SELECT):
        return None
    anchor = release.snapshot
    if (anchor.phase != Phase.BETWEEN_EDGES or anchor.pins["reset"] or anchor.pins["clock"]
            or _history(anchor.pins) != "empty" or not _activity(q)):
        return None
    offset = now.rises - anchor.rises
    if offset == 1 and _history(p) == "empty":
        return "first_edge"
    if offset == 2 and _history(p) in HISTORIES[1:3]:
        return "second_edge"
    return None


def _reset_cmd(obs):
    phase = _reset_phase(obs)
    p, q = obs.previous.snapshot.pins, obs.current.snapshot.pins
    if phase == "assertion" and not all(p[field] for field in RESET_COMMAND):
        return {}
    if phase in ("held_edge", "first_edge") and (not _activity(q) or not _bits(q, ACK_INPUTS)):
        return {}
    if phase == "first_edge" and (_history(q) != "full" or _req(q) != 1 or not q["mbist_ack"]):
        return {}
    if phase in ("assertion", "held_edge", "release") and any(q[field] for field in RESET_COMMAND):
        return {}
    if phase in RESET_PHASES:
        return _label("command_phase", phase)
    return {}


def _reset_return(obs):
    phase = _reset_phase(obs)
    p, q = obs.previous.snapshot.pins, obs.current.snapshot.pins
    before, after = p["mbist_outdata"], q["mbist_outdata"]
    if phase in ("assertion", "held_edge") and not before:
        return {}
    if phase in ("assertion", "release") and before != after:
        return {}
    if phase == "held_edge":
        activity = _activity(q)
        if not activity and _rw(q) and not q["mbist_req"] and before == after:
            phase = "held_inactive"
        elif activity == "all" and not q["mbist_req"] and not after:
            phase = "held_all_without_req"
        elif activity == "hit" and not after:
            phase = "held_id_with_req"
        else:
            return {}
    if (phase == "first_edge" and after) or (phase == "second_edge" and not after):
        return {}
    if phase in RESET_READ_PHASES:
        return _label("read_phase_x_activity", phase)
    return {}


# The keys are checker obligations that exist in the design spec. These
# mandatory field comparisons certify the whole event, including the previous
# snapshot. Each classifier then checks which event and value bins it reaches.
_CHECKPOINT_SAMPLERS = {
    SEL_HIT: (ROUTE_VISIBLE, _select_hit),
    SEL_ALL: (ROUTE_VISIBLE, _select_all),
    SEL_EMPTY: (ROUTE_CMD | {"mbist_ack"}, _select_reject),
    SEL_HOLD: (ROUTE_CMD, _select_reject),
    OP_SAMPLE: (ROUTE_VISIBLE, _op_sample),
    PAY_SAMPLE: (ROUTE_CMD | {"mbist_ack"}, _payload_sample),
    PAY_HOLD: (ROUTE_CMD, _payload_hold),
    PAY_WIDTH_0: (ROUTE_CMD, _width0),
    PAY_WIDTH_1: (ROUTE_CMD, _width1),
    REQ_BROADCAST: (ACK_VISIBLE, _request_broadcast),
    ACK_LIVE: (ACK_VISIBLE, _ack_live),
    RETURN_PHASE: (RETURN_VISIBLE, _return_phase),
    RETURN_EMPTY: (RETURN_VISIBLE | _ports(("addr", "addr_rd")), _return_empty),
    RETURN_HOLD: (RETURN_VISIBLE, _return_hold),
    RESET_CMD: (RESET_COMMAND, _reset_cmd),
    RESET_RETURN: (ROUTE_SELECT | {"mbist_outdata"}, _reset_return),
}

_POINT_LOOKUP = {
    name: (family, checkpoint, bins)
    for family, points in _GROUP_POINTS.items()
    for name, checkpoint, bins in points
}


def _assert_definition_consistency():
    """Check checkpoint, group, bin and sampler trace invariants."""
    declared = {checkpoint for _, checkpoint, _ in _POINT_LOOKUP.values()}
    all_checkpoints = declared | DEFERRED_CHECKPOINTS.keys()
    if declared != _CHECKPOINT_SAMPLERS.keys() or declared & DEFERRED_CHECKPOINTS.keys():
        raise ValueError("coverage checkpoint declarations and sampling paths disagree")
    if set(GROUP_TRACE) != set(_GROUP_POINTS) | {"G-L2S3-EXEC"}:
        raise ValueError("behavior-group trace does not match formal coverage groups")
    if set(CHECKPOINT_TRACE) != all_checkpoints:
        raise ValueError("checkpoint trace does not match executable and deferred checkpoints")
    if len(_POINT_LOOKUP) != sum(map(len, _GROUP_POINTS.values())):
        raise ValueError("duplicate functional coverage point")
    if any(not bins or len(set(bins.values())) != len(bins)
           for _, _, bins in _POINT_LOOKUP.values()):
        raise ValueError("functional coverage point has empty or duplicate-valued bins")
    traced_requirements = set()
    traced_scenarios = set()
    for group, trace in GROUP_TRACE.items():
        if not trace["requirements"] or not trace["scenarios"]:
            raise ValueError(f"{group} has no requirement or scenario trace")
        if any(not trace[key] for key in ("observation", "sampling_phase", "comparison")):
            raise ValueError(f"{group} has incomplete observation or comparison trace")
        traced_requirements.update(trace["requirements"])
        traced_scenarios.update(trace["scenarios"])
    if traced_requirements != {entry["requirement"] for entry in CHECKPOINT_TRACE.values()}:
        raise ValueError("group requirements disagree with checkpoint requirements")
    if traced_scenarios != {entry["scenario"] for entry in CHECKPOINT_TRACE.values()}:
        raise ValueError("group scenarios disagree with checkpoint scenarios")
    for checkpoint, trace in CHECKPOINT_TRACE.items():
        expected_requirement = (
            checkpoint[len("C-L2S3-"):]
            if checkpoint.startswith("C-L2S3-OPEN-")
            else checkpoint[2:]
        )
        if trace != {
            "requirement": expected_requirement,
            "scenario": "S-" + checkpoint[2:],
        }:
            raise ValueError(f"inconsistent checkpoint trace for {checkpoint}")


_assert_definition_consistency()


class SliceCoverage:
    """Own one functional group instance per behavior family for one Monitor.

    Call sample once per captured ordinal with all checkpoint comparison
    results for the event. No automatic binding or separate Driver sampling
    is needed. Use capture=False only for local environment controls.
    """

    def __init__(self, *, capture=True):
        self.groups = {
            family: definition.instantiate(
                f"l2_slice3_pipeline.{GROUP_NAMES[family]}", capture=capture
            )
            for family, definition in FORMAL_DEFINITIONS.items()
        }
        self._last_snapshot = None
        self._last_release = None

    def sample(self, snapshot: Snapshot, comparisons: Iterable[CheckpointObservation]):
        previous = self._last_snapshot
        if previous is not None and (snapshot.ordinal <= previous.ordinal
                                     or snapshot.rises < previous.rises):
            raise ValueError("DUT Monitor snapshots must be submitted once, in order")
        release = self._last_release
        if (previous is not None and snapshot.phase == Phase.BETWEEN_EDGES
                and _stable_pair(snapshot, previous) and not previous.pins["clock"]
                and previous.pins["reset"] and not snapshot.pins["reset"]):
            release = snapshot
        samples = {}
        seen = set()
        for observation in comparisons:
            checkpoint = observation.checkpoint
            if checkpoint in seen or observation.current.snapshot is not snapshot:
                raise ValueError("DUT comparison does not identify a unique current checkpoint")
            seen.add(checkpoint)
            if checkpoint in DEFERRED_CHECKPOINTS:
                raise ValueError(f"{checkpoint} requires evidence outside this sampling interface")
            required, classify = _CHECKPOINT_SAMPLERS[checkpoint]
            context = (observation.previous, *observation.history)
            if observation.reference is not None:
                context += (observation.reference,)
            if any(prior.snapshot.ordinal >= snapshot.ordinal for prior in context):
                raise ValueError("checkpoint history must precede the current snapshot")
            # The empty-return challenge can be the first observed
            # capture. Its prior read word has no cold-start oracle.
            prior_required = ACK_VISIBLE if checkpoint == RETURN_EMPTY else required
            if not (_checked(observation.current, required)
                    and _checked(observation.previous, prior_required)):
                continue
            if (checkpoint in (RESET_CMD, RESET_RETURN) and observation.reference is not None
                    and observation.reference.snapshot is not release):
                continue
            for name, label in classify(observation).items():
                family, owner, bins = _POINT_LOOKUP[name]
                if owner != checkpoint:
                    raise ValueError(f"inconsistent coverage point {name} for {checkpoint}")
                fields = samples.setdefault(family, {})
                fields[name] = bins[label]

        for family, fields in samples.items():
            # Preserve a single SDK sample for the group when several of its
            # checkpoint observations apply. Values outside the named bins
            # have no coverage meaning for points inapplicable to this sample.
            values = {name: -1 for name, _, _ in _GROUP_POINTS[family]}
            values.update(fields)
            self.groups[family].sample(values)
        self._last_snapshot = snapshot
        self._last_release = release
