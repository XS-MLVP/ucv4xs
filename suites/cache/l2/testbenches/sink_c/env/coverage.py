"""Toffee coverage definitions for the SinkC leaf monitor.

The definitions trace each behavior family to the design requirements and to
the accepted verification scenarios. The monitor supplies contiguous pin
images and an independently prepared input history. A bin records the observed
result in that history; the checker still compares full fields and accounts
for UID and completion windows.
"""

from collections.abc import Callable
from dataclasses import dataclass
from types import MappingProxyType

from toffee import Bin, CoverGroupDef, CoverPointDef

from .coverage_snapshot import C_FIELDS, TASK_FIELDS, Edge, Pins, Window

Classifier = Callable[[Window], str | None]


BEHAVIOR_GROUPS = MappingProxyType({
    "BG-SC-INGRESS": (
        "SC-C-ADMIT", "SC-C-BEAT", "SC-C-STORE", "OPEN-SINKC-CONTRACT",
    ),
    "BG-SC-TASK": (
        "SC-TASK-FORM", "SC-TASK-FIELDS", "SC-TASK-SELECT",
        "OPEN-SINKC-CONTRACT", "SC-OPEN-TASK", "SC-OPEN-ADDR", "SC-OPEN-META",
    ),
    "BG-SC-PROBE": (
        "SC-PROBE", "OPEN-SINKC-CONTRACT", "SC-OPEN-ADDR", "SC-OPEN-DELIVERY",
    ),
    "BG-SC-RELEASE": (
        "SC-RELEASE", "OPEN-SINKC-CONTRACT", "SC-OPEN-DELIVERY",
    ),
    "BG-SC-READ": (
        "SC-READ-DATA", "SC-READ-FREE", "OPEN-SINKC-OBSERVE",
    ),
    "BG-SC-REFILL": (
        "SC-REFILL", "OPEN-SINKC-OBSERVE", "SC-OPEN-MSHR", "SC-OPEN-DELIVERY",
    ),
    "BG-SC-RESET": (
        "SC-RESET", "SC-OPEN-RESET",
    ),
})

FAMILIES = ("ingress", "task", "probe", "release", "read", "refill", "reset")
FAMILY_REQUIREMENTS = MappingProxyType({
    family: BEHAVIOR_GROUPS[f"BG-SC-{family.upper()}"] for family in FAMILIES
})
FAMILY_OBSERVATIONS = MappingProxyType({
    "ingress": "pre-edge io_c_* and io_task_* handshakes, occupancy history and 16-lane MSHR state",
    "task": "pre-edge io_task_valid/ready, all 98 payload fields, physical bufIdx and acceptance history",
    "probe": "same-cycle io_c_* and io_resp_valid/set/tag/opcode/param/last/denied/corrupt",
    "release": "same-cycle C history, io_resp_* and io_releaseBufWrite_valid/data",
    "read": "task-acceptance history and E+1 io_bufResp_data_0/1 plus subsequent C/T windows",
    "refill": "E-pre MSHR vector, accepted task/slot data and E+ io_refillBufWrite_valid/id/data",
    "reset": "asynchronous reset image, surrounding clock edges, cleared outputs and recovered generation",
})


@dataclass(frozen=True, slots=True)
class Point:
    family: str
    requirement: str
    checkpoint: str
    scenario: str
    bins: tuple[str, ...]
    classify: Classifier

    @property
    def name(self) -> str:
        return self.scenario.removeprefix("S-SC-").lower().replace("-", "_")

    def definition(self) -> CoverPointDef:
        return CoverPointDef(
            self.name,
            {name: Bin.values(index) for index, name in enumerate(self.bins)},
            description=f"{self.requirement} / {self.checkpoint} / {self.scenario}",
        )


def _admit_level(w: Window) -> str | None:
    pre = w.event.pre
    if w.occupancy is None or not pre["io_c_valid"]:
        return None
    result = "accept" if pre.accepts_c else "blocked"
    if w.history in ("mshr_hit", "mshr_miss"):
        if (pre.c("opcode"), pre.c("size")) != (7, 6):
            return None
        lanes = _matches(pre, (pre.c("address") >> 8) & 1023, pre.c("address") >> 18)
        if len(lanes) != int(w.history == "mshr_hit"):
            return None
        return f"{w.history}_occ{w.occupancy}_{result}"
    if pre.c("opcode") in (2, 6):
        return f"occ{w.occupancy}_{result}"
    return None


def _admit_full(w: Window) -> str | None:
    pre = w.event.pre
    if w.occupancy != 4 or not pre["io_c_valid"]:
        return None
    if w.history == "continuation":
        if not _c_pair(w.earlier, w.event, (3, 7)):
            return None
    elif w.history == "bypass":
        if pre.c("opcode") not in (4, 5):
            return None
    elif w.history == "new":
        if pre.c("opcode") not in (2, 3, 6, 7):
            return None
    else:
        return None
    return f"{w.history}_{'accept' if pre.accepts_c else 'blocked'}"


def _c_pair(first: Edge | None, last: Edge, opcodes: tuple[int, ...]) -> bool:
    if first is None or not first.pre.accepts_c or not last.pre.accepts_c:
        return False
    low, high = first.pre, last.pre
    return (low.c("opcode") in opcodes and low.c("size") == 6 and
            all(low.c(field) == high.c(field)
                for field in ("opcode", "size", "source", "address", "param", "corrupt")))


def _pack(low: int, high: int) -> int:
    return low | (high << 256)


def _beat(w: Window) -> str | None:
    pre, post = w.event.pre, w.event.post
    if w.history == "blocked":
        beats = w.paired_beats
        if not (pre["io_c_valid"] and not pre.accepts_c and beats and beats[0] == w.later):
            return None
        first, last = beats
        if (_c_pair(first, last, (7,)) and
                all(edge.pre["io_c_valid"] and not edge.pre.accepts_c and
                    all(edge.pre.c(field) == first.pre.c(field) for field in C_FIELDS)
                    for edge in w.edges[w.focus:w.follow]) and last.post["io_task_valid"]):
            return "blocked_then_paired"
        return None
    if not pre.accepts_c:
        return None
    op = pre.c("opcode")
    if pre.c("size") != 6 or op not in (1, 3, 5):
        return None
    if w.history == "first":
        if op in (1, 5):
            if pre["io_resp_valid"] and not pre["io_resp_respInfo_last"] and not pre["io_releaseBufWrite_valid"]:
                return f"op{op}_first"
        elif not post["io_task_valid"]:
            return "op3_first"
        return None
    if not _c_pair(w.earlier, w.event, (1, 3, 5)):
        return None
    assert w.prior is not None
    between = w.edges[w.prior + 1:w.focus]
    if between and any(edge.pre["io_c_valid"] or edge.pre["io_resp_valid"] or
                       edge.pre["io_releaseBufWrite_valid"] for edge in between):
        return None
    last_seen = (bool(pre["io_resp_valid"] and pre["io_resp_respInfo_last"]) if op != 3
                 else bool(post["io_task_valid"]))
    if last_seen and (op != 5 or pre["io_releaseBufWrite_valid"]):
        return f"op{op}_{'bubble' if between else 'continuous'}_last"
    return None


def _read_matches(w: Window, accepted: Edge | None, first: Edge | None,
                  last: Edge | None) -> bool:
    if accepted is None or not accepted.pre.accepts_task or first is None or last is None:
        return False
    if not first.cycle < last.cycle < accepted.cycle or not _c_pair(first, last, (3, 7)):
        return False
    # The caller proposes UID associations from its input ledger. Check the
    # visible identity before crediting matched data, including both full halves.
    task, c = accepted.pre, last.pre
    address = c.c("address")
    if (task.task("sourceId"), task.task("opcode"), task.task("param"), task.task("size"),
        task.task("tag"), task.task("set"), task.task("off")) != (
        c.c("source"), c.c("opcode"), c.c("param"), c.c("size"),
        address >> 18, (address >> 8) & 1023, address & 63,
    ):
        return False
    read = next((edge for edge in w.edges if edge.cycle == accepted.cycle + 1), None)
    if read is None or any(edge.pre["reset"] or edge.post["reset"]
                           for edge in w.edges if first.cycle <= edge.cycle <= read.cycle):
        return False
    return read.post.read_halves == (first.pre.c("data"), last.pre.c("data"))


def _store(w: Window) -> str | None:
    slot = w.event.pre.task("bufIdx")
    if w.expected_slot != slot or not _read_from_pair(w):
        return None
    first, last = w.paired_beats
    if w.history == "lower_slot_freed":
        lower = w.earlier
        if (slot == 1 and lower and first.cycle < lower.cycle < last.cycle
                and lower.pre.accepts_task and lower.pre.task("bufIdx") == 0):
            return "saved_slot1"
        return None
    if w.history.endswith("_guard"):
        guard = w.earlier
        if guard is None or guard.cycle <= first.cycle or guard == last:
            return None
        pins = guard.pre
        if w.history == "bubble_guard":
            return w.history if first.cycle < guard.cycle < last.cycle and not pins["io_c_valid"] else None
        if w.history == "blocked_guard":
            return w.history if pins["io_c_valid"] and not pins.accepts_c and pins.c("opcode") & 2 else None
        if w.history == "bypass_guard":
            return w.history if pins.accepts_c and not pins.c("opcode") & 2 else None
        if w.history == "even_guard":
            return w.history if pins.accepts_c and pins.c("opcode") in (2, 6) else None
        return None
    return f"slot{slot}_halves"


def _read_from_pair(w: Window) -> bool:
    beats = w.paired_beats
    return beats is not None and _read_matches(w, w.event, *beats)


def _form(w: Window) -> str | None:
    pre, post = w.event.pre, w.event.post
    if pre.accepts_c and pre.c("opcode") in (2, 3, 6, 7):
        op = pre.c("opcode")
        if op & 1 and w.history == "first" and not pre["io_task_valid"] and not post["io_task_valid"]:
            return "first_quiet"
        if (op & 1 and not _c_pair(w.earlier, w.event, (3, 7))) or w.later is None:
            return None
        later = w.later.pre
        if not post["io_task_valid"] or not later.accepts_task or (later.task("opcode"), later.task("sourceId")) != (op, pre.c("source")):
            return None
        if pre.accepts_task and later.task("bufIdx") != pre.task("bufIdx"):
            return "other_slot_handoff"
        return f"op{op}_registered"
    if not pre["io_task_valid"] and not post["io_task_valid"]:
        if pre.accepts_c and pre.c("opcode") in (0, 1, 4, 5):
            return "bypass_quiet"
        if not pre.accepts_c:
            return "no_accept_quiet"
    return None


def _fields(w: Window) -> str | None:
    task = w.event.pre
    if not task.accepts_task or w.earlier is None or not w.earlier.pre.accepts_c:
        return None
    c = w.earlier.pre
    op, error = c.c("opcode"), c.c("corrupt")
    addr = c.c("address")
    if op not in (2, 3, 6, 7) or (op & 1 and c.c("size") != 6):
        return None
    if w.expected_slot is None:
        return None
    if op & 1:
        beats = w.paired_beats
        if not beats or beats[1] != w.earlier or not _c_pair(*beats, (3, 7)):
            return None
    projected = dict(channel=4, opcode=op, set=(addr >> 8) & 1023, tag=addr >> 18,
                     off=addr & 63, param=c.c("param"), size=c.c("size"), sourceId=c.c("source"),
                     bufIdx=w.expected_slot, wayMask=255,
                     denied=int(op == 6 and error), corrupt=int(op == 7 and error))
    if any(task.task(name) != projected.get(name, 0) for name in TASK_FIELDS):
        return None
    if w.history == "address_change" and addr != task.c("address"):
        return "latched_address"
    if w.history in ("zero", "max", "mixed"):
        tag, set_id, off = task.task("tag"), task.task("set"), task.task("off")
        if (tag, set_id, off) == (0, 0, 0):
            return "projection_zero"
        if (tag, set_id, off) == ((1 << 30) - 1, 1023, 63):
            return "projection_max"
        return "projection_mixed"
    return f"op{op}_error{error}"


def _free_full(w: Window) -> str | None:
    edge, after, after_two = w.event, w.offset(1), w.offset(2)
    if not edge.pre.accepts_task or after is None or after_two is None or w.occupancy != 4:
        return None
    if (not edge.pre["io_c_valid"] or edge.pre.c("opcode") not in (2, 6)
            or after.pre["io_task_ready"]):
        return None
    carry = bool(edge.pre.task("opcode") & 1)
    held = (edge.post, after.pre)
    if carry:
        if after_two.pre["io_task_ready"]:
            return None
        held += (after.post, after_two.pre)
    stimulus = tuple(edge.pre.c(field) for field in C_FIELDS)
    if any(not pins["io_c_valid"] or tuple(pins.c(field) for field in C_FIELDS) != stimulus for pins in held):
        return None
    ready = (edge.pre["io_c_ready"], edge.post["io_c_ready"],
             after.pre["io_c_ready"], after.post["io_c_ready"])
    if not carry and ready[:3] == (0, 1, 1) and after.pre.accepts_c:
        return "no_data_accept_e1"
    if carry and ready == (0, 0, 0, 1) and after_two.pre.accepts_c:
        return "data_accept_e2"
    return None


def _free_reuse(w: Window) -> str | None:
    old, new = w.event.pre, w.later
    if not old.accepts_task or new is None or w.follow is None:
        return None
    offset = 0 if w.history == "other" else 1 if w.history == "adjacent" else 2
    first = w.offset(offset)
    last = w.offset(offset + 1)
    if first is None or last is None or not _read_matches(w, new, first, last):
        return None
    same_slot = old.task("bufIdx") == new.pre.task("bufIdx")
    if w.history == "other" and not same_slot:
        return "other_slot_data"
    if (w.history in ("adjacent", "delayed") and same_slot and not old.task("opcode") & 1
            and w.occupancy == 4 and not old["io_c_ready"] and w.event.post["io_c_ready"]):
        return f"{w.history}_same_slot_data"
    return None


def _matches(pre: Pins, set_id: int, tag: int) -> tuple[int, ...]:
    return tuple(lane for lane in range(16) if pre.mshr(lane) == (1, 1, set_id, tag))


def point(family: str, requirement: str, checkpoint: str, scenario: str,
          bins: str, classify: Classifier) -> Point:
    return Point(family, requirement, checkpoint, scenario, tuple(bins.split()), classify)


FIRST_POINTS = (
    point("ingress", "SC-C-ADMIT", "CP-SC-ADMIT", "S-SC-ADMIT-LEVEL",
          "occ0_accept occ1_accept occ2_accept occ3_accept occ4_blocked "
          "mshr_hit_occ3_accept mshr_miss_occ3_accept mshr_hit_occ4_blocked mshr_miss_occ4_blocked", _admit_level),
    point("ingress", "SC-C-ADMIT", "CP-SC-ADMIT", "S-SC-ADMIT-FULL-PATH", "continuation_accept bypass_accept new_blocked", _admit_full),
    point("ingress", "SC-C-BEAT", "CP-SC-BEAT", "S-SC-BEAT-HISTORY",
          "op1_first op3_first op5_first op1_continuous_last op3_continuous_last op5_continuous_last "
          "op1_bubble_last op3_bubble_last op5_bubble_last blocked_then_paired", _beat),
    point("ingress", "SC-C-STORE", "CP-SC-STORE", "S-SC-STORE-HALVES",
          "slot0_halves slot1_halves slot2_halves slot3_halves saved_slot1 bypass_guard bubble_guard even_guard blocked_guard", _store),
    point("task", "SC-TASK-FORM", "CP-SC-FORM", "S-SC-FORM-HANDOFF",
          "op2_registered op3_registered op6_registered op7_registered first_quiet bypass_quiet no_accept_quiet other_slot_handoff", _form),
    point("task", "SC-TASK-FIELDS", "CP-SC-FIELDS", "S-SC-FIELDS-PROJECTION",
          "op2_error0 op2_error1 op3_error0 op3_error1 op6_error0 op6_error1 op7_error0 op7_error1 "
          "latched_address projection_zero projection_max projection_mixed", _fields),
    point("read", "SC-READ-FREE", "CP-SC-FREE", "S-SC-FREE-FULL", "no_data_accept_e1 data_accept_e2", _free_full),
    point("read", "SC-READ-FREE", "CP-SC-FREE", "S-SC-FREE-OTHER", "other_slot_data", _free_reuse),
    point("read", "SC-READ-FREE", "CP-SC-FREE", "S-SC-FREE-REUSE", "adjacent_same_slot_data delayed_same_slot_data", _free_reuse),
)

# These mappings preserve the eight OPEN checkpoints and their deferred or
# out-of-domain scenarios. They intentionally have no Toffee bins or sampler.
GAPS = MappingProxyType({
    "CP-SC-INPUT-CONTRACT": ("S-SC-INPUT-CONTRACT", "S-SC-SHORT-TASK", "S-SC-SHORT-RELEASE"),
    "CP-SC-TASK-CONTRACT": ("S-SC-TASK-CONTRACT",),
    "CP-SC-ADDR-CONTRACT": ("S-SC-ADDR-CONTRACT",),
    "CP-SC-META-CONTRACT": ("S-SC-META-CONTRACT",),
    "CP-SC-OBSERVE-CONTRACT": ("S-SC-OBSERVE-CONTRACT", "S-SC-SAME-DESC", "S-SC-SAME-BEAT"),
    "CP-SC-MSHR-CONTRACT": ("S-SC-MSHR-CONTRACT", "S-SC-MULTI-HIT"),
    "CP-SC-DELIVERY-CONTRACT": ("S-SC-DELIVERY-CONTRACT",),
    "CP-SC-RESET-CONTRACT": ("S-SC-RESET-CONTRACT", "S-SC-RESET-DRIVEN", "S-SC-SYSTEM-TERMINAL"),
})


def _group_definitions(points: tuple[Point, ...]) -> tuple[CoverGroupDef, ...]:
    return tuple(
        CoverGroupDef(
            f"sink_c.{family}",
            tuple(item.definition() for item in points if item.family == family),
        )
        for family in FAMILIES
    )


def _select_eligibility(w: Window) -> str | None:
    pre = w.event.pre
    if w.history == "empty" and pre["io_task_ready"] and not pre["io_task_valid"]:
        return "empty_invalid"
    first = w.earlier
    if first is None or not first.pre.accepts_c or first.pre.c("opcode") != 7 or first.pre.c("size") != 6:
        return None
    address = first.pre.c("address")
    lanes = _matches(pre, (address >> 8) & 1023, address >> 18)
    if len(lanes) > 1:
        return None
    suffix = "match" if lanes else "miss"
    if (w.history == "first_only" and not pre["io_task_valid"] and pre["io_task_ready"]
            and w.prior is not None and not any(edge.pre.accepts_c for edge in w.edges[w.prior + 1:w.focus])):
        return f"first_only_{suffix}"
    beats = w.paired_beats
    if (w.history == "registered" and beats and beats[0] == first
            and pre.task("bufIdx") == w.expected_slot and _read_matches(w, w.event, *beats)):
        return f"registered_{suffix}"
    return None


def _slots(w: Window) -> tuple[int, ...]:
    end = w.follow if w.follow is not None else w.focus
    return tuple(edge.pre.task("bufIdx") for edge in w.edges[:end + 1] if edge.pre.accepts_task)


_SELECT_LOCAL = MappingProxyType({
    "low_present": (0, 1), "low_arrives": (0, 0),
    "high_present": (2, 0, 3), "high_arrives": (2, 0, 2),
    "other_group": (2, 0, 3, 1),
})
_SELECT_GLOBAL = MappingProxyType({
    "reset_three": (2,), "low_before_three": (0, 0), "reset_full": (2, 0, 3, 1),
})


def _select_local(w: Window) -> str | None:
    expected = _SELECT_LOCAL.get(w.history)
    if expected is not None and w.event.pre.accepts_task and _slots(w) == expected:
        return w.history
    return None


def _select_global(w: Window) -> str | None:
    expected = _SELECT_GLOBAL.get(w.history)
    if expected is not None and w.event.pre.accepts_task and _slots(w) == expected:
        return w.history
    return None


def _wait(w: Window) -> str | None:
    pre = w.event.pre
    if w.history == "new_candidate":
        older = w.earlier
        if (older and not pre["io_task_ready"] and not older.pre["io_task_ready"] and
                pre["io_task_valid"] and older.pre["io_task_valid"] and
                (older.pre.task("bufIdx"), pre.task("bufIdx")) == (0, 2)):
            return "selection_changes_waiting"
        return None
    kind, separator, variant = w.history.partition("_")
    first_slot = {"local": 0, "global": 2, "empty": 0}.get(kind)
    if not separator or first_slot is None or variant not in ("control", "extra"):
        return None
    if w.later is None or not w.later.pre.accepts_task or w.later.pre.task("bufIdx") != first_slot:
        return None
    if w.follow is None or any(edge.pre.accepts_task for edge in w.edges[w.focus:w.follow]):
        return None
    if variant == "extra" and not (pre["io_task_valid"], pre["io_task_ready"]) == (
        (0, 1) if kind == "empty" else (1, 0)
    ):
        return None
    return w.history


def _probe(w: Window) -> str | None:
    pre = w.event.pre
    valid = pre["io_resp_valid"]
    if not pre["io_c_valid"]:
        return None if valid else "invalid_quiet"
    op, error, addr = pre.c("opcode"), pre.c("corrupt"), pre.c("address")
    if op in (2, 3, 6, 7):
        return None if valid else "task_quiet"
    if not pre.accepts_c or not valid or w.occupancy not in (0, 4):
        return None
    if op & 1 and pre.c("size") != 6:
        return None
    last = pre["io_resp_respInfo_last"]
    if op & 1:
        if w.earlier is None:
            if w.history != "first" or last:
                return None
        elif not last or not _c_pair(w.earlier, w.event, (1, 5)):
            return None
    elif not last:
        return None
    if (pre["io_resp_set"], pre["io_resp_tag"], pre["io_resp_respInfo_opcode"],
        pre["io_resp_respInfo_param"], pre["io_resp_respInfo_denied"], pre["io_resp_respInfo_corrupt"]) != (
        (addr >> 8) & 1023, addr >> 18, op, pre.c("param"), int(op == 4 and error), int(op == 5 and error),
    ):
        return None
    beat = "last" if last else "first"
    return f"op{op}_error{error}_occ{w.occupancy}_{beat}"


def _release(w: Window) -> str | None:
    pre = w.event.pre
    valid = pre["io_releaseBufWrite_valid"]
    if not pre["io_c_valid"]:
        return None if valid or pre["io_resp_valid"] else "bubble_quiet"
    if pre.accepts_c and pre.c("opcode") == 7:
        return None if valid else "task7_quiet"
    if not pre.accepts_c or pre.c("opcode") != 5 or pre.c("size") != 6 or pre.accepts_task:
        return None
    if not pre["io_resp_valid"]:
        return None
    first = w.earlier
    if first is None:
        return "first_quiet" if not valid and not pre["io_resp_respInfo_last"] else None
    if (not _c_pair(first, w.event, (5,)) or not valid or not pre["io_resp_respInfo_last"]
            or first.pre["io_releaseBufWrite_valid"] or not first.pre["io_resp_valid"]
            or first.pre["io_resp_respInfo_last"]):
        return None
    if pre["io_releaseBufWrite_bits_data_data"] != _pack(first.pre.c("data"), pre.c("data")):
        return None
    if w.occupancy not in (0, 4) or w.prior is None:
        return None
    between = w.edges[w.prior + 1:w.focus]
    if any(edge.pre["io_c_valid"] or edge.pre["io_releaseBufWrite_valid"] for edge in between):
        return None
    return f"occ{w.occupancy}_{'bubble' if between else 'adjacent'}_dual"


def _read_data(w: Window) -> str | None:
    if not _read_from_pair(w):
        return None
    previous = w.offset(-1)
    after = w.offset(1)
    if after is None:
        return None
    if w.history == "interleaved_even" and previous is not None:
        if previous.pre.accepts_task and previous.pre.task("opcode") in (2, 6):
            return "after_even"
    if w.history == "hold" and not after.pre.accepts_task:
        tail = w.offset(2)
        if (tail is not None and not (tail.pre["reset"] or tail.post["reset"])
                and tail.post.read_halves == after.post.read_halves):
            return "holds_across_gap"
    earlier_beats = w.other_paired_beats
    if not earlier_beats:
        return None
    if w.history == "adjacent" and _read_matches(w, previous, *earlier_beats):
        if w.event.post.read_halves != after.post.read_halves:
            return "adjacent_distinct"
    if w.history == "prior_data" and w.earlier and w.earlier.cycle < w.event.cycle - 1:
        if (_read_matches(w, w.earlier, *earlier_beats) and
                w.event.post.read_halves == tuple(beat.pre.c("data") for beat in earlier_beats) and
                w.event.post.read_halves != after.post.read_halves):
            return "updates_on_e1"
    return None


def _task_lanes(pins: Pins, selected: Pins) -> tuple[int, ...]:
    return _matches(pins, selected.task("set"), selected.task("tag"))


def _refill_data(w: Window, edge: Edge, lane: int, *, second: bool = False) -> bool:
    post = edge.post
    if not (post["io_refillBufWrite_valid"] and post["io_refillBufWrite_bits_id"] == lane):
        return False
    beats = w.other_paired_beats if second else w.paired_beats
    return (beats is not None and _read_matches(w, edge, *beats) and
            post["io_refillBufWrite_bits_data_data"] == _pack(*(beat.pre.c("data") for beat in beats)))


def _refill_live(w: Window) -> str | None:
    edge = w.event
    pre, post, changed = edge.pre, edge.post, edge.post_mshr_change
    if pre["io_task_valid"] and not pre["io_task_ready"] and pre.task("opcode") == 7:
        if len(_task_lanes(pre, pre)) == 1 and not post["io_refillBufWrite_valid"]:
            return "matched_wait_no_write"
    prior = w.earlier
    if not (pre.accepts_task and pre.task("opcode") == 7 and prior and changed):
        return None
    if w.prior is None or not any(
        item.pre["io_task_valid"] and not item.pre["io_task_ready"]
        and all(item.pre.task(field) == pre.task(field)
                for field in ("opcode", "bufIdx", "set", "tag", "sourceId"))
        and len(_task_lanes(item.pre, pre)) == 1 and not item.post["io_refillBufWrite_valid"]
        for item in w.edges[w.prior:w.focus]
    ):
        return None
    if tuple(changed.mshr(lane) for lane in range(16)) == tuple(post.mshr(lane) for lane in range(16)):
        return None
    old_lanes, lanes, new_lanes = (_task_lanes(image, pre) for image in (prior.pre, pre, changed))
    valid, id_pin = "io_refillBufWrite_valid", "io_refillBufWrite_bits_id"
    if not old_lanes and lanes == (0,) and len(new_lanes) == 1 and new_lanes != lanes:
        if _refill_data(w, edge, 0) and changed[valid] and changed[id_pin] == 0:
            return "miss_to_lane0_latched"
    if old_lanes == (0,) and not lanes and len(new_lanes) == 1 and not post[valid] and not changed[valid]:
        if w.paired_beats and _read_matches(w, edge, *w.paired_beats):
            return "lane0_to_miss_latched"
    return None


def _refill_qual(w: Window) -> str | None:
    edge, pre = w.event, w.event.pre
    if not pre.accepts_task or pre.task("opcode") not in (3, 7):
        return None
    lanes = _task_lanes(pre, pre)
    if pre.task("opcode") == 7 and len(lanes) == 1 and _refill_data(w, edge, lanes[0]):
        return f"lane{lanes[0]}"
    if edge.post["io_refillBufWrite_valid"] or not w.paired_beats or not _read_matches(w, edge, *w.paired_beats):
        return None
    if pre.task("opcode") == 3:
        return "non7_no_write" if len(lanes) == 1 else None
    if lanes:
        return None
    expected = (1, 1, pre.task("set"), pre.task("tag"))
    differs = [index for index, (got, want) in enumerate(zip(pre.mshr(15), expected)) if got != want]
    if any(pre.mshr(lane)[0] for lane in range(15)):
        return None
    if w.history == "zero" and all(not pre.mshr(lane)[0] for lane in range(16)):
        return "zero_no_write"
    if len(differs) == 1:
        return ("valid_no_write", "block_no_write", "set_no_write", "tag_no_write")[differs[0]]
    return None


def _refill_stream(w: Window) -> str | None:
    edge, next_edge, tail = w.event, w.offset(1), w.offset(2)
    if next_edge is None or tail is None:
        return None
    if w.c_pair is None or w.other_c_pair is None or set(w.c_pair) & set(w.other_c_pair):
        return None
    for second, accepted in enumerate((edge, next_edge)):
        pre = accepted.pre
        lanes = _task_lanes(pre, pre)
        if not (pre.accepts_task and pre.task("opcode") == 7 and len(lanes) == 1 and
                _refill_data(w, accepted, lanes[0], second=bool(second))):
            return None
    if edge.post["io_refillBufWrite_bits_id"] == next_edge.post["io_refillBufWrite_bits_id"]:
        return None
    if edge.post["io_refillBufWrite_bits_data_data"] == next_edge.post["io_refillBufWrite_bits_data_data"]:
        return None
    if not tail.pre.accepts_task and not tail.post["io_refillBufWrite_valid"]:
        return "adjacent_writes_then_clear"
    return None


def _reset(w: Window) -> str | None:
    asynchronous = w.async_reset
    after = w.offset(1)
    pre, post = w.event.pre, w.event.post
    if asynchronous is None or after is None or pre["reset"] or post["reset"]:
        return None
    for pins in (asynchronous, after.pre, after.post):
        if (not pins["reset"] or pins["io_c_valid"] or pins["io_task_ready"] or
                any(pins.mshr(lane)[0] for lane in range(16)) or
                not pins["io_c_ready"] or any(pins[valid] for valid in (
                    "io_task_valid", "io_resp_valid", "io_releaseBufWrite_valid", "io_refillBufWrite_valid",
                ))):
            return None
    if w.later is None or w.follow is None:
        return None
    if w.history in ("idle", "queued"):
        t_slots = tuple(item.pre.task("bufIdx") for item in w.edges[w.focus + 2:w.follow + 1] if item.pre.accepts_task)
        if post["io_task_valid"] == int(w.history == "queued") and t_slots == (2, 0, 3, 1):
            return f"{w.history}_recovered"
    elif w.history == "inflight" and pre.accepts_task and post["io_refillBufWrite_valid"]:
        new = w.later
        if w.paired_beats and _read_matches(w, new, *w.paired_beats):
            valid = new.post["io_refillBufWrite_valid"]
            lanes = _task_lanes(new.pre, new.pre)
            if not lanes and not valid:
                return "inflight_recovered_miss"
            if len(lanes) == 1 and _refill_data(w, new, lanes[0]):
                return "inflight_recovered_hit"
    elif w.history in ("task_half", "release_half") and w.paired_beats:
        first, last = w.paired_beats
        if first.cycle <= after.cycle or w.earlier is None or not w.earlier.pre.accepts_c:
            return None
        op = w.earlier.pre.c("opcode")
        allowed = (3, 7) if w.history == "task_half" else (5,)
        if (op not in allowed or w.earlier.pre.c("size") != 6 or
                first.pre.c("opcode") != op or not _c_pair(first, last, allowed)):
            return None
        if w.history == "task_half" and not first.post["io_task_valid"] and _read_matches(w, w.later, first, last):
            return "task_half_recovered"
        if (op == 5 and first.pre["io_resp_valid"] and not first.pre["io_resp_respInfo_last"] and
                not first.pre["io_releaseBufWrite_valid"] and last.pre["io_resp_valid"] and last.pre["io_resp_respInfo_last"] and
                last.pre["io_releaseBufWrite_valid"] and
                last.pre["io_releaseBufWrite_bits_data_data"] == _pack(first.pre.c("data"), last.pre.c("data"))):
            return "release_half_recovered"
    return None


SECOND_POINTS = (
    point("task", "SC-TASK-SELECT", "CP-SC-SELECT", "S-SC-SELECT-ELIGIBILITY",
          "empty_invalid first_only_match first_only_miss registered_match registered_miss", _select_eligibility),
    point("task", "SC-TASK-SELECT", "CP-SC-SELECT", "S-SC-SELECT-LOCAL", " ".join(_SELECT_LOCAL), _select_local),
    point("task", "SC-TASK-SELECT", "CP-SC-SELECT", "S-SC-SELECT-GLOBAL", " ".join(_SELECT_GLOBAL), _select_global),
    point("task", "SC-TASK-SELECT", "CP-SC-WAIT", "S-SC-WAIT-HISTORY",
          "local_control local_extra global_control global_extra empty_control empty_extra selection_changes_waiting", _wait),
    point("probe", "SC-PROBE", "CP-SC-PROBE", "S-SC-PROBE-PROJECTION",
          " ".join(f"op{op}_error{error}_occ{occ}_{beat}" for op in (0, 1, 4, 5) for error in (0, 1)
                   for occ in (0, 4) for beat in (("first", "last") if op & 1 else ("last",))) +
          " task_quiet invalid_quiet", _probe),
    point("release", "SC-RELEASE", "CP-SC-RELEASE", "S-SC-RELEASE-PAIR",
          "first_quiet bubble_quiet task7_quiet occ0_adjacent_dual occ0_bubble_dual occ4_adjacent_dual occ4_bubble_dual", _release),
    point("read", "SC-READ-DATA", "CP-SC-READ", "S-SC-READ-PIPE", "updates_on_e1 adjacent_distinct holds_across_gap after_even", _read_data),
    point("refill", "SC-REFILL", "CP-SC-REFILL", "S-SC-REFILL-LIVE",
          "matched_wait_no_write miss_to_lane0_latched lane0_to_miss_latched", _refill_live),
    point("refill", "SC-REFILL", "CP-SC-REFILL", "S-SC-REFILL-QUAL",
          " ".join(f"lane{lane}" for lane in range(16)) +
          " zero_no_write non7_no_write valid_no_write block_no_write set_no_write tag_no_write", _refill_qual),
    point("refill", "SC-REFILL", "CP-SC-REFILL", "S-SC-REFILL-STREAM", "adjacent_writes_then_clear", _refill_stream),
    point("reset", "SC-RESET", "CP-SC-RESET", "S-SC-RESET-QUEUE", "idle_recovered queued_recovered", _reset),
    point("reset", "SC-RESET", "CP-SC-RESET", "S-SC-RESET-HALF", "task_half_recovered release_half_recovered", _reset),
    point("reset", "SC-RESET", "CP-SC-RESET", "S-SC-RESET-INFLIGHT", "inflight_recovered_miss inflight_recovered_hit", _reset),
)

POINTS = FIRST_POINTS + SECOND_POINTS
GROUPS = _group_definitions(POINTS)
_POINT_NAMES = {
    family: tuple(item.name for item in POINTS if item.family == family)
    for family in FAMILIES
}


class CoverageSampler:
    """Case-local coverage consumer. The monitor owns capture and scheduling."""

    def __init__(self, *, capture: bool = True, prefix: str = "sink_c") -> None:
        self._groups = {
            family: group.instantiate(f"{prefix}.{family}", capture=capture)
            for family, group in zip(FAMILIES, GROUPS)
        }
        self._seen: set[tuple[str, int, int]] = set()

    def consume(self, scenario: str, window: Window) -> str | None:
        """Sample the observed outcome once for each scenario and focus edge."""
        item = BY_SCENARIO[scenario]
        key = (scenario, window.event.cycle, window.event.pre["reset"])
        if key in self._seen:
            raise ValueError(f"duplicate coverage window: {key}")
        result = item.classify(window)
        if result in item.bins:
            # The group API expects all sources. The sentinel has no bin and
            # leaves unrelated points unhit for this classified window.
            values = dict.fromkeys(_POINT_NAMES[item.family], -1)
            values[item.name] = item.bins.index(result)
            self._groups[item.family].sample(values)
            self._seen.add(key)
            return result
        return None

    def reports(self) -> dict[str, object]:
        return {family: group.report() for family, group in self._groups.items()}


BY_SCENARIO = MappingProxyType({item.scenario: item for item in POINTS})
