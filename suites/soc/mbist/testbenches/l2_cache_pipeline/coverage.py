"""Formal Toffee bins for the fixed L2Cache port cut (100% goal).

The verification spec owns scenarios and their independent comparison criteria.
Each point below lists the scenarios that can exercise it. Joint bins encode
planned combinations explicitly without generating a Cartesian product of
unrelated observations. Use the monitor consumer as the sole sampling path.
"""

from dataclasses import astuple, dataclass
from functools import reduce
from operator import or_

from toffee import Bin, CoverGroupDef, CoverPointDef


LANE_LIMITS = ((0x00, 0x10), (0x11, 0x22), (0x23, 0x34), (0x35, 0x46), (0x47, 0x58))
ENDPOINTS = tuple(f"{code:02x}" for pair in LANE_LIMITS for code in pair)
ACK_PATTERNS = ("zero", "lane0", "lane1", "lane2", "lane3", "lane4", "multi", "all")


def point(name, bins, checkpoint, scenarios):
    return CoverPointDef(
        name, {label: Bin.values(label) for label in bins},
        description=f"{checkpoint}: {' '.join(scenarios)}",
    )


INGRESS = CoverGroupDef("COV-INGRESS", (
    point("control_and_req", (
        "single_capture", "hit_idle_hold", "miss_req_rise", "all_req_low_capture",
    ), "CK-INGRESS", ("S-INGRESS-HIT", "S-INGRESS-MISS", "S-INGRESS-ALL")),
    point("clock_phase", ("interedge_hold", "fall_hold", "rise_update"),
          "CK-INPUT-KNOWN", ("S-CLOCK-PHASE",)),
))

PAYLOAD = CoverGroupDef("COV-PAYLOAD", (
    point("enable_and_effect", ("read_capture", "write_capture", "both_capture",
                               "idle_hold", "inactive_both_hold"),
          "CK-PAYLOAD", ("S-PAYLOAD-SINGLE", "S-PAYLOAD-DOUBLE", "S-PAYLOAD-HOLD")),
    point("adjacent_capture", ("adjacent",), "CK-PAYLOAD", ("S-PAYLOAD-DOUBLE",)),
))

NOACK = CoverGroupDef("COV-NOACK", (
    point("window", ("first", "second", "break_hold", "restart"),
          "CK-NOACK", ("S-NOACK-OVERWRITE", "S-NOACK-BREAK")),
))

DISPATCH = CoverGroupDef("COV-DISPATCH", (
    point("endpoint", ENDPOINTS, "CK-DISPATCH", ("S-DISPATCH-EDGE",)),
    point("alias_decode", ("11", "51"), "CK-DISPATCH", ("S-DISPATCH-EDGE",)),
    point("code_and_mode", ("59_hold", "59_broadcast", "7f_hold", "7f_broadcast"),
          "CK-DISPATCH", ("S-DISPATCH-59", "S-DISPATCH-7F")),
    point("broadcast_req", ("req0", "req1"), "CK-DISPATCH", ("S-DISPATCH-ALL",)),
    point("visible_slices", ("nonselected", "addr_bit8", "addr_bit9", "be_bit7",
                             "be_bit8", "data_bit147", "data_bit148", "array_bit6"),
          "CK-DISPATCH", ("S-DISPATCH-EDGE", "S-DISPATCH-ALL")),
))

ACK = CoverGroupDef("COV-ACK", (
    point("req_and_feedback", tuple(f"req{req}_{pattern}" for req in (0, 1)
                                    for pattern in ACK_PATTERNS),
          "CK-ACK", ("S-ACK-OR",)),
    point("history", ("nonselected_single", "broadcast_single", "feedback_rise",
                      "feedback_fall", "current_req_low", "captured_req_low",
                      "inactive_gate_open", "no_enables"),
          "CK-ACK", ("S-ACK-HISTORY", "S-ACK-OR")),
))

RETURN = CoverGroupDef("COV-RETURN", (
    point("old_lane_and_width", ("wide0", "narrow1", "narrow2", "narrow3", "narrow4"),
          "CK-RETURN", ("S-RETURN-OLD",)),
    point("old_to_new", ("wide0_to_narrow1", "narrow1_to_wide0"),
          "CK-RETURN", ("S-RETURN-OLD",)),
    point("history_and_gate", ("broadcast_uses_old_lane", "no_read_or_ack_capture",
                               "inactive_ack_high_hold", "interedge_hold"),
          "CK-RETURN", ("S-RETURN-OLD", "S-RETURN-ALL", "S-RETURN-HOLD")),
))

EMPTY = CoverGroupDef("COV-EMPTY", (
    point("activation_and_result", ("inactive_nonzero_hold", "active_zero"),
          "CK-EMPTY", ("S-EMPTY-HOLD", "S-EMPTY-ZERO")),
))

RESET = CoverGroupDef("COV-RESET", (
    point("phase_and_activation", ("async_clear", "high_inactive_hold", "high_active_lane0",
                                   "release_hold", "first_rise_capture"),
          "CK-RESET", ("S-RESET-ASSERT", "S-RESET-HIGH", "S-RESET-RELEASE")),
    point("first_rise_ack", ("quiet", "residual_high"), "CK-RESET", ("S-RESET-RELEASE",)),
))

# Observable surfaces and owning requirements used by the coverage model.
GROUP_TRACEABILITY = {
    "COV-INGRESS": ("L2MB-CLOCK L2MB-INGRESS",
                    "clock/reset, upstream command, five lane controls, mbist_ack and outdata"),
    "COV-PAYLOAD": ("L2MB-PAYLOAD",
                    "upstream payload and five visible lane BE/address/data fields"),
    "COV-NOACK": ("L2MB-NOACK",
                  "five feedback ack bits, ingress controls and visible payload"),
    "COV-DISPATCH": ("L2MB-DISPATCH",
                     "all upstream command fields and all 45 visible lane command fields"),
    "COV-ACK": ("L2MB-ACK",
                "captured lane req, five live feedback ack bits and mbist_ack"),
    "COV-RETURN": ("L2MB-RETURN",
                   "captured lane history, five feedback data words and mbist_outdata"),
    "COV-EMPTY": ("L2MB-EMPTY",
                  "out-of-range broadcast history and mbist_outdata"),
    "COV-RESET": ("L2MB-RESET",
                  "clock, reset, ingress history and response at every reset phase"),
}

BEHAVIOR_GROUPS = {
    "G-CAPTURE": ("COV-INGRESS", "COV-PAYLOAD", "COV-NOACK"),
    "G-DISPATCH": ("COV-DISPATCH",),
    "G-ACK": ("COV-ACK",),
    "G-RETURN": ("COV-RETURN", "COV-EMPTY"),
    "G-RESET": ("COV-RESET",),
    "G-BINDING": (),
    "G-VERIFY": (),
}

GROUP_DEFS = {
    "COV-INGRESS": INGRESS,
    "COV-PAYLOAD": PAYLOAD,
    "COV-NOACK": NOACK,
    "COV-DISPATCH": DISPATCH,
    "COV-ACK": ACK,
    "COV-RETURN": RETURN,
    "COV-EMPTY": EMPTY,
    "COV-RESET": RESET,
}


# These entries are dispositions, not hit targets or runtime comparison claims.
OBSERVATION_GAPS = {
    "CK-INIT": ("L2MB-INIT", "S-INIT-ISOLATE", "Isolate initial writer before any external edge."),
    "CK-DOMAIN": ("OPEN-DOMAIN-01", "S-DOMAIN-EFFECT", "Obtain producer encoding and target effects."),
    "CK-HANDSHAKE": ("OPEN-HANDSHAKE-01", "S-HANDSHAKE-EVENT S-HANDSHAKE-LIMIT",
                     "Obtain acceptance, per-target terminals, release and measurement contract."),
    "CK-RESPONSE": ("OPEN-RESPONSE-01", "S-RESPONSE-DELIVER S-RESPONSE-TERMINAL",
                    "Obtain validity, result identity and actual consumption events."),
    "CK-RESET-PROTOCOL": ("OPEN-RESET-01", "S-RESET-PROTOCOL", "Observe old identities and first valid result."),
    "CK-BINDING": ("OPEN-BINDING-01", "S-BINDING-PROOF S-BINDING-VARIANTS",
                   "Obtain original generation and current parent/target wiring evidence."),
    "CK-VERIFY": ("OPEN-VERIFY-01", "S-VERIFY-EVIDENCE", "Obtain independent authority and current run evidence."),
}

CHECKPOINT_REQUIREMENTS = {
    "CK-INPUT-KNOWN": "L2MB-CLOCK",
    "CK-INGRESS": "L2MB-INGRESS",
    "CK-PAYLOAD": "L2MB-PAYLOAD",
    "CK-NOACK": "L2MB-NOACK",
    "CK-DISPATCH": "L2MB-DISPATCH",
    "CK-ACK": "L2MB-ACK",
    "CK-RETURN": "L2MB-RETURN",
    "CK-EMPTY": "L2MB-EMPTY",
    "CK-RESET": "L2MB-RESET",
    **{ck: gap[0] for ck, gap in OBSERVATION_GAPS.items()},
}


@dataclass(frozen=True)
class Command:
    """One actual nine-field port tuple, upstream or one downstream lane."""

    array: int
    all: int
    req: int
    writeen: int
    readen: int
    be: int
    addr: int
    indata: int
    addr_rd: int

    @property
    def ctrl(self):
        return (self.array, self.all, self.writeen, self.readen)


@dataclass(frozen=True)
class Snapshot:
    """One stable read of the fixed port cut in lane order 0..4."""

    clock: int
    reset: int
    incoming: Command
    lanes: tuple[Command, ...]
    feedback_ack: tuple[int, ...]
    feedback_data: tuple[int, ...]
    ack: int
    data: int

    @property
    def req(self):
        bits = {lane.req for lane in self.lanes}
        return next(iter(bits)) if len(bits) == 1 else None

    @property
    def routed_array(self):
        """Reconstruct from visible lane fields only, including broadcast full-width lanes."""
        if all(lane.all for lane in self.lanes):
            return self.lanes[3].array if self.lanes[3].array == self.lanes[4].array else None
        if any(lane.all for lane in self.lanes):
            return None
        selected = [i for i, lane in enumerate(self.lanes)
                    if any((*lane.ctrl, lane.addr, lane.addr_rd))]
        if len(selected) != 1:
            return None
        index = selected[0]
        code = self.lanes[index].array
        return code if lane_for(code) == index else None

    def validate(self):
        # Missing, unknown, malformed or out-of-width observations cannot enter history.
        top = (7, 1, 1, 1, 1, 64, 13, 256, 13)
        if not (len(self.lanes) == len(self.feedback_ack) == len(self.feedback_data) == 5):
            raise ValueError("expected five simultaneous lanes")
        _bits((self.clock, self.reset, self.ack, self.data), (1, 1, 1, 256))
        _bits(astuple(self.incoming), top)
        for index, lane in enumerate(self.lanes):
            width = (256, 148, 148, 148, 148)[index]
            _bits(astuple(lane), ((5, 6, 6, 7, 7)[index], 1, 1, 1, 1,
                                  64 if index == 0 else 8, 9 if index == 0 else 13,
                                  width, 9 if index == 0 else 13))
            _bits((self.feedback_ack[index], self.feedback_data[index]), (1, width))


def _bits(values, widths):
    if any(type(value) not in (int, bool) or not 0 <= value < 1 << width
           for value, width in zip(values, widths, strict=True)):
        raise ValueError("expected known unsigned pin values at declared widths")


def lane_for(code):
    if code is None:
        return None
    return next((i for i, (low, high) in enumerate(LANE_LIMITS) if low <= code <= high), None)


def active(command):
    return bool(command.all or (command.req and lane_for(command.array) is not None))


def capture_payload(command):
    return active(command) and bool(command.readen or command.writeen)


def control(snapshot):
    return tuple(lane.ctrl for lane in snapshot.lanes)


def payload(snapshot):
    return tuple((lane.be, lane.addr, lane.indata, lane.addr_rd) for lane in snapshot.lanes)


def quiet(snapshot):
    return not (snapshot.reset or snapshot.ack or any(snapshot.feedback_ack)) and snapshot.req == 1


def ack_pattern(bits):
    count = sum(bits)
    if count <= 1:
        return f"lane{bits.index(1)}" if count else "zero"
    return "all" if count == 5 else "multi"


# The monitor publishes an ordered stream of stable snapshots from the same DUT.
# Start with a baseline, then publish every clock/reset edge and every stable pin
# change, including feedback pulses between rises. Call discard() after a gap.
_PHASES = {
    (0, 0): "interedge", (1, 0): "rise", (-1, 0): "fall",
    (0, 1): "assert", (0, -1): "release",
}
_LOCAL_CHECKS = CHECKPOINT_REQUIREMENTS.keys() - OBSERVATION_GAPS.keys()


class CoverageObserver:
    """Connect the monitor consumer to Toffee runtime groups, once per DUT case.

    The same consumer first compares the required fields with its independent
    expected values and logs the verdict against the exact snapshot pair. It
    then passes only checkpoints fully compared and matched for that pair to
    observe(). Publish every boundary even with an empty checked set so window
    arithmetic uses physical observations. Never supply a scenario, counter,
    expected value or UID as a coverage input.
    """

    def __init__(self, *, capture=True):
        self._groups = {name: definition.instantiate(f"l2_cache_pipeline.{name}", capture=capture)
                        for name, definition in GROUP_DEFS.items()}
        self.discard()

    @property
    def groups(self):
        """Runtime groups for lifetime/report registration. Leave them unbound."""
        return tuple(self._groups.values())

    def discard(self):
        """Invalidate chronology after an unknown sample or a monitor gap."""
        self._previous = None
        self._previous_payload_capture = False
        self._previous_dispatch_rise = None
        self._noack_state = None
        self._released = False

    def _sample(self, group, point_name, label):
        self._pending.setdefault(group, {}).setdefault(point_name, []).append(label)

    def _publish(self):
        for group, hits in self._pending.items():
            # Toffee extracts every point source. Supply an unbinned value for
            # points with no observation at this phase, without excluding bins.
            for i in range(max(map(len, hits.values()))):
                sample = {point.name: "" for point in GROUP_DEFS[group].points}
                sample.update({name: values[i] for name, values in hits.items() if i < len(values)})
                self._groups[group].sample(sample)

    def observe(self, current: Snapshot, *, checked=()):
        self._pending = {}
        self._observe(current, checked)
        self._publish()

    def _observe(self, current: Snapshot, checked):
        """Consume one stable snapshot after the corresponding checker observation."""
        checked = frozenset(checked)
        if not checked <= _LOCAL_CHECKS:
            raise ValueError(f"no local coverage for {sorted(checked - _LOCAL_CHECKS)}")
        try:
            current.validate()
        except ValueError:
            self.discard()
            raise
        previous = self._previous
        self._previous = current
        if previous is None:
            if checked:
                raise ValueError("a baseline snapshot must precede the first comparison")
            return
        phase = _PHASES.get((current.clock - previous.clock, current.reset - previous.reset))
        same_inputs = (previous.incoming == current.incoming
                       and previous.feedback_ack == current.feedback_ack
                       and previous.feedback_data == current.feedback_data)
        if phase is None or (phase != "interedge" and not same_inputs):
            self.discard()
            raise ValueError("clock/reset transitions need their own stable snapshot pair")

        if "CK-INPUT-KNOWN" in checked:
            self._clock(previous, current, phase)
        if "CK-ACK" in checked:
            self._ack(previous, current, phase)
        if "CK-RESET" in checked:
            self._reset(previous, current, phase)
        self._noack(previous, current, phase, "CK-NOACK" in checked)
        if phase == "release":
            self._released = True
        elif phase in ("rise", "assert"):
            self._released = False
        if current.reset:
            self._previous_payload_capture = False
            self._previous_dispatch_rise = None
            return
        if "CK-RETURN" in checked:
            self._return(previous, current, phase)
        if phase == "rise":
            if "CK-INGRESS" in checked:
                self._ingress(previous, current)
            if "CK-PAYLOAD" in checked:
                self._payload(previous, current)
            self._previous_payload_capture = ("CK-PAYLOAD" in checked and self._payload_changed(previous, current)
                                              and capture_payload(previous.incoming))
            if "CK-DISPATCH" in checked:
                self._dispatch(previous, current)
                self._previous_dispatch_rise = (previous.incoming, current)
            else:
                self._previous_dispatch_rise = None
            if "CK-EMPTY" in checked:
                self._empty(previous, current)

    def _clock(self, pre, post, phase):
        if pre.reset or post.reset:
            return
        unchanged = pre.lanes == post.lanes and pre.data == post.data
        if (phase == "interedge" and unchanged
                and (pre.incoming != post.incoming or pre.feedback_data != post.feedback_data)):
            self._sample("COV-INGRESS", "clock_phase", "interedge_hold")
        elif phase == "fall" and unchanged:
            self._sample("COV-INGRESS", "clock_phase", "fall_hold")
        elif phase == "rise" and pre.lanes != post.lanes and pre.data != post.data:
            self._sample("COV-INGRESS", "clock_phase", "rise_update")

    def _ingress(self, pre, post):
        cmd = pre.incoming
        hit = lane_for(cmd.array) is not None
        changed = control(pre) != control(post)
        if not cmd.all and hit and changed and post.req == 1 and cmd.req:
            label = "single_capture"
        elif not cmd.all and hit and not changed and not cmd.req and pre.req == 1 and post.req == 0:
            label = "hit_idle_hold"
        elif not cmd.all and not hit and not changed and cmd.req and pre.req == 0 and post.req == 1:
            label = "miss_req_rise"
        elif cmd.all and not cmd.req and changed and post.req == 0 and all(l.all for l in post.lanes):
            label = "all_req_low_capture"
        else:
            return
        self._sample("COV-INGRESS", "control_and_req", label)

    @staticmethod
    def _payload_changed(pre, post):
        # Visible BE/data and both visible address columns must distinguish the
        # sample. The independent checker additionally checks history and masks.
        return all(x != y for x, y in zip(zip(*payload(pre)), zip(*payload(post))))

    @staticmethod
    def _payload_hold_distinguished(cmd, post):
        # The hold control must offer a different value for each visible field.
        selected = lane_for(post.routed_array)
        for index, lane in enumerate(post.lanes):
            if index != selected and not lane.all:
                continue
            be_bits, addr_bits, data_bits = (64, 9, 256) if index == 0 else (8, 13, 148)
            fields = (
                (cmd.be, lane.be, be_bits),
                (cmd.addr, lane.addr, addr_bits),
                (cmd.indata, lane.indata, data_bits),
                (cmd.addr_rd, lane.addr_rd, addr_bits),
            )
            if all((offered & ((1 << width) - 1)) != held for offered, held, width in fields):
                return True
        return False

    def _payload(self, pre, post):
        cmd = pre.incoming
        if capture_payload(cmd) and self._payload_changed(pre, post):
            label = {(1, 0): "read_capture", (0, 1): "write_capture",
                     (1, 1): "both_capture"}[cmd.readen, cmd.writeen]
            self._sample("COV-PAYLOAD", "enable_and_effect", label)
            if self._previous_payload_capture:
                self._sample("COV-PAYLOAD", "adjacent_capture", "adjacent")
        elif (payload(pre) == payload(post) and cmd.readen == cmd.writeen
              and self._payload_hold_distinguished(cmd, post)):
            if active(cmd) and not cmd.readen:
                self._sample("COV-PAYLOAD", "enable_and_effect", "idle_hold")
            elif not active(cmd) and cmd.readen:
                self._sample("COV-PAYLOAD", "enable_and_effect", "inactive_both_hold")

    def _noack(self, pre, post, phase, checked):
        if not (quiet(pre) and quiet(post) and pre.incoming.req and post.incoming.req):
            self._noack_state = None
            return
        if phase != "rise":
            return
        cmd = pre.incoming
        eligible = capture_payload(cmd)
        if checked and eligible and control(pre) != control(post) and self._payload_changed(pre, post):
            if self._noack_state != "second_or_later":
                label = {None: "first", "first": "second", "break": "restart"}[self._noack_state]
                self._sample("COV-NOACK", "window", label)
            self._noack_state = ("first" if self._noack_state in (None, "break") else "second_or_later")
        elif (checked and not active(cmd) and control(pre) == control(post)
              and payload(pre) == payload(post) and self._noack_state in ("first", "second_or_later")):
            self._sample("COV-NOACK", "window", "break_hold")
            self._noack_state = "break"
        else:
            self._noack_state = None

    def _dispatch(self, pre, post):
        cmd = pre.incoming
        broadcast = all(lane.all for lane in post.lanes)
        lane = lane_for(post.routed_array)
        if (not cmd.all and cmd.req and lane is not None and not broadcast
                and post.routed_array == cmd.array and post.req == 1):
            code = f"{cmd.array:02x}"
            if code in ENDPOINTS:
                self._sample("COV-DISPATCH", "endpoint", code)
            if code in ("11", "51"):
                self._sample("COV-DISPATCH", "alias_decode", code)
            others = [out for i, out in enumerate(post.lanes) if i != lane]
            if all(not any((*out.ctrl, out.addr, out.addr_rd)) for out in others):
                if all(out.req for out in others) and any(out.be and out.indata for out in others):
                    self._sample("COV-DISPATCH", "visible_slices", "nonselected")
        code = f"{cmd.array:02x}"
        if code in ("59", "7f"):
            if (not cmd.all and not cmd.req and pre.req == 1 and post.req == 0
                    and lane_for(pre.routed_array) is not None and not any(out.all for out in pre.lanes)
                    and control(pre) == control(post) and payload(pre) == payload(post)):
                self._sample("COV-DISPATCH", "code_and_mode", f"{code}_hold")
            if (broadcast and cmd.all and capture_payload(cmd) and post.routed_array == cmd.array
                    and not any(out.all for out in pre.lanes) and self._payload_changed(pre, post)):
                self._sample("COV-DISPATCH", "code_and_mode", f"{code}_broadcast")
        if broadcast and cmd.all and lane_for(cmd.array) is not None and post.req is not None:
            self._sample("COV-DISPATCH", "broadcast_req", f"req{post.req}")
        if broadcast and self._previous_dispatch_rise is not None:
            self._slices(cmd, post, *self._previous_dispatch_rise)

    def _slices(self, cmd, post, old_cmd, old_post):
        if not (old_cmd.all and cmd.all and capture_payload(old_cmd) and capture_payload(cmd)
                and all(out.all for out in old_post.lanes)):
            return
        fields = (
            ("addr_bit8", ("addr", "addr_rd"), 8, {0, 1, 2, 3, 4}),
            ("addr_bit9", ("addr", "addr_rd"), 9, {1, 2, 3, 4}),
            ("be_bit7", ("be",), 7, {0, 1, 2, 3, 4}),
            ("be_bit8", ("be",), 8, {0}),
            ("data_bit147", ("indata",), 147, {0, 1, 2, 3, 4}),
            ("data_bit148", ("indata",), 148, {0}),
            ("array_bit6", ("array",), 6, {3, 4}),
        )
        for label, names, bit, visible in fields:
            delta = 1 << bit
            if all(getattr(cmd, field) ^ getattr(old_cmd, field) == delta for field in names):
                if all(getattr(current, field) ^ getattr(previous, field) == (delta if i in visible else 0)
                       for i, (previous, current) in enumerate(zip(old_post.lanes, post.lanes))
                       for field in names):
                    self._sample("COV-DISPATCH", "visible_slices", label)

    def _ack(self, pre, post, phase):
        if post.reset or phase not in ("interedge", "rise") or post.req is None:
            return
        pattern = ack_pattern(post.feedback_ack)
        if phase == "interedge" and pre.req == post.req:
            self._sample("COV-ACK", "req_and_feedback", f"req{post.req}_{pattern}")
            if pre.feedback_ack != post.feedback_ack and pre.ack != post.ack:
                self._sample("COV-ACK", "history", "feedback_rise" if post.ack else "feedback_fall")
        if sum(post.feedback_ack) != 1:
            return
        if post.req and post.ack:
            lane = lane_for(post.routed_array)
            if all(out.all for out in post.lanes):
                self._sample("COV-ACK", "history", "broadcast_single")
            elif lane is not None and not post.feedback_ack[lane]:
                self._sample("COV-ACK", "history", "nonselected_single")
            if phase == "interedge" and pre.incoming.req and not post.incoming.req and pre.ack:
                self._sample("COV-ACK", "history", "current_req_low")
            if not active(post.incoming):
                self._sample("COV-ACK", "history", "inactive_gate_open")
            if not post.incoming.readen and not post.incoming.writeen:
                self._sample("COV-ACK", "history", "no_enables")
        elif phase == "rise" and pre.req == 1 and pre.ack and not post.ack and not post.req:
            self._sample("COV-ACK", "history", "captured_req_low")

    def _return(self, pre, post, phase):
        if phase == "interedge" and pre.data == post.data and pre.feedback_data != post.feedback_data:
            self._sample("COV-RETURN", "history_and_gate", "interedge_hold")
        if phase != "rise":
            return
        cmd = pre.incoming
        if not active(cmd):
            if pre.ack and pre.data and pre.data == post.data and pre.data not in pre.feedback_data:
                self._sample("COV-RETURN", "history_and_gate", "inactive_ack_high_hold")
            return
        old_lane = lane_for(pre.routed_array)
        if old_lane is None or not distinguishes_feedback(pre, post):
            return
        source_value = pre.feedback_data[old_lane]
        if post.data != source_value:
            return
        if (old_lane == 0 and post.data >> 148) or (old_lane != 0 and source_value >> 147):
            label = "wide0" if old_lane == 0 else f"narrow{old_lane}"
            self._sample("COV-RETURN", "old_lane_and_width", label)
        new_lane = lane_for(post.routed_array)
        transition = {(0, 1): "wide0_to_narrow1", (1, 0): "narrow1_to_wide0"}.get((old_lane, new_lane))
        if transition and pre.feedback_data[0] >> 148 and pre.feedback_data[1] >> 147:
            self._sample("COV-RETURN", "old_to_new", transition)
        if all(out.all for out in pre.lanes):
            combined = reduce(or_, pre.feedback_data, 0)
            if combined != post.data:
                self._sample("COV-RETURN", "history_and_gate", "broadcast_uses_old_lane")
        if not (cmd.readen or pre.ack or any(pre.feedback_ack)):
            self._sample("COV-RETURN", "history_and_gate", "no_read_or_ack_capture")

    def _empty(self, pre, post):
        code = pre.routed_array
        if (code is None or lane_for(code) is not None or not all(out.all for out in pre.lanes)
                or not pre.data or pre.ack or post.ack or any(pre.feedback_ack)
                or len(set(pre.feedback_data)) != 5 or not all(pre.feedback_data)):
            return
        if not active(pre.incoming) and post.data == pre.data:
            self._sample("COV-EMPTY", "activation_and_result", "inactive_nonzero_hold")
        elif active(pre.incoming) and post.data == 0:
            self._sample("COV-EMPTY", "activation_and_result", "active_zero")

    def _reset(self, pre, post, phase):
        clear = not post.ack and all(not any(astuple(lane)) for lane in post.lanes)
        cmd = pre.incoming
        label = None
        if (phase == "assert" and clear and pre.ack and pre.data == post.data and pre.data
                and any(any(astuple(lane)) for lane in pre.lanes)):
            label = "async_clear"
        elif phase == "rise" and post.reset and clear:
            if not active(cmd) and pre.data and pre.data == post.data:
                label = "high_inactive_hold"
            elif (active(cmd) and lane_for(cmd.array) in (1, 2, 3, 4)
                  and distinguishes_feedback(pre, post) and post.data == pre.feedback_data[0]):
                label = "high_active_lane0"
        elif phase == "release" and clear and pre.lanes == post.lanes and pre.data == post.data and pre.data:
            label = "release_hold"
        elif (phase == "rise" and not post.reset and self._released and capture_payload(cmd)
              and post.req == 1 and post.lanes != pre.lanes and self._payload_changed(pre, post)
              and distinguishes_feedback(pre, post) and post.data == pre.feedback_data[0]):
            label = "first_rise_capture"
            if not post.ack and not any(post.feedback_ack):
                self._sample("COV-RESET", "first_rise_ack", "quiet")
            elif post.ack and not pre.ack and any(post.feedback_ack):
                self._sample("COV-RESET", "first_rise_ack", "residual_high")
        if label is not None:
            self._sample("COV-RESET", "phase_and_activation", label)


def distinguishes_feedback(pre, post):
    return (pre.data != post.data and all(pre.feedback_data)
            and len(set(pre.feedback_data)) == len(pre.feedback_data))
