"""Toffee functional coverage for compared L2Slice_1 pin windows.

The design and verification contracts in docs/spec define the checkpoint and
scenario IDs below. All samples describe local, known-value observations.
Finite crosses are enumerated explicitly where other combinations have no
contracted result (for example, the two arms of reset recovery).
"""

from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from toffee import Bin, CoverGroupDef, CoverPointDef, Iff


def _point(name, bins, checkpoints, scenarios):
    return CoverPointDef(
        name,
        {label: Bin.values(label) for label in bins},
        iff=Iff(name, (None,), invert=True),
        description=f"{' '.join(checkpoints)} | {' '.join(scenarios)}",
    )


SELECT = CoverGroupDef("select", (
    _point("stable_phase", ("rising", "between_edges", "reset_assert", "reset_release"),
           ("CK-STABLE",), ("S-DOMAINS", "S-MISS", "S-RECOVERY")),
    _point("single_domain", ("d0_first", "d0_middle", "d0_last",
                             "d1_first", "d1_middle", "d1_last"),
           ("CK-SELECT",), ("S-DOMAINS",)),
    _point("low_request_all", ("d0", "d1", "outside"),
           ("CK-SELECT",), ("S-ALL",)),
    _point("control", ("disabled_update", "between_edges_hold", "all_withdraw_between",
                       "all_withdraw_inactive", "all_replaced", "same_command_held",
                       "same_command_replaced"),
           ("CK-SELECT", "CK-MISS"), ("S-DOMAINS", "S-ALL", "S-IDLE")),
    _point("miss_window", tuple(f"{side}_{old}" for side in ("below", "above")
                                for old in ("empty", "single", "all")),
           ("CK-MISS",), ("S-MISS",)),
))

PAYLOAD = CoverGroupDef("payload", (
    _point("capture", ("read_only", "write_only", "both", "recapture"),
           ("CK-PAYLOAD",), ("S-PAYLOAD-CAPTURE", "S-PAYLOAD-HOLD")),
    _point("hold", ("between_edges", "active_disabled", "inactive_enabled"),
           ("CK-PAYLOAD",), ("S-PAYLOAD-HOLD",)),
    _point("address_contrast",
           ("write_high", "read_high", "write_low", "read_low", "10bit_boundary",
            "13bit_endpoints"),
           ("CK-PAYLOAD", "CK-WIDTH"), ("S-PAYLOAD-CAPTURE",)),
    _point("data_contrast",
           ("be_bit_0", "be_high", "data_low", "data_high", "complement"),
           ("CK-PAYLOAD", "CK-WIDTH"), ("S-PAYLOAD-CAPTURE",)),
    _point("data_boundary", ("bit_0", "bit_136", "bit_137", "bit_147"),
           ("CK-PAYLOAD", "CK-WIDTH"), ("S-PAYLOAD-CAPTURE",)),
    _point("retained_address_gate", ("d0_only", "d1_only"),
           ("CK-PAYLOAD", "CK-WIDTH"), ("S-PAYLOAD-HOLD",)),
))

REQUEST_ACK = CoverGroupDef("request_ack", (
    _point("request_sample", ("miss_high", "low_request_all", "rise", "fall"),
           ("CK-REQ",), ("S-REQ", "S-ACK")),
    _point("raw_request_between", ("rise", "fall"),
           ("CK-REQ",), ("S-REQ", "S-ACK")),
    _point("sampled_request_x_live_ack",
           tuple(f"req_{req}_ack_{ack}" for req in (0, 1) for ack in ("00", "01", "10", "11")),
           ("CK-REQ", "CK-ACK"), ("S-ACK",)),
    _point("ack_exchange", ("through_both_high", "through_both_low"),
           ("CK-ACK",), ("S-ACK",)),
    _point("ack_sources", ("only_unselected", "all_disabled_ack0", "all_disabled_ack1",
                           "all_enabled_ack0", "all_enabled_ack1"),
           ("CK-ACK",), ("S-ACK",)),
))

RETURN = CoverGroupDef("return", (
    _point("old_domain_read", ("d0_full", "d1_zero_extended"),
           ("CK-RETURN",), ("S-RETURN-SWITCH", "S-RETURN-GATES")),
    _point("return_history", ("d0_to_d1", "d1_to_d0", "after_switch", "current_all_low_req",
                              "old_all", "low_enables_low_ack", "high_ack_miss",
                              "data_only_between"),
           ("CK-RETURN",), ("S-RETURN-SWITCH", "S-RETURN-GATES")),
    _point("empty_write", ("hold_nonzero", "write_zero"),
           ("CK-EMPTY", "CK-COVER-EMPTY"), ("S-EMPTY",)),
    _point("selected_zero", ("d0", "d1"),
           ("CK-EMPTY",), ("S-RETURN-ZERO",)),
))

RESET = CoverGroupDef("reset", (
    _point("async_assert", ("clear_forward_hold_return",),
           ("CK-RESET",), ("S-RECOVERY",)),
    _point("held_high", ("inactive_hold_nonzero", "active_write_zero"),
           ("CK-RESET",), ("S-RECOVERY",)),
    _point("release_x_recovery",
           tuple(f"{arm}_{window}" for arm in ("preserve", "clear")
                 for window in ("release", "inactive", "first_active", "second_active")),
           ("CK-RECOVERY",), ("S-RECOVERY",)),
))

GROUP_DEFINITIONS = (SELECT, PAYLOAD, REQUEST_ACK, RETURN, RESET)


# These checkpoint dispositions do not create Toffee bins or coverage credit.
# See the same IDs in the design contract and the stage-5 static review.
UNSAMPLED = {
    "CK-OPEN-SPEC": ("S-OPEN-SPEC", "open", "Production issue domain and target precision"),
    "CK-OPEN-PROTO": ("S-OPEN-PROTO", "open", "Acceptance, commit, timing and read consumption"),
    "CK-OPEN-LOOP": ("S-OPEN-LOOP", "open", "Real parent feedback and convergence"),
    "CK-OPEN-OBS": ("S-OPEN-OBS", "open", "Target effects, return identity/validity and consumption"),
    "CK-OPEN-RESET": ("S-OPEN-RESET", "open", "Startup, coincident edges and recovery consumption"),
    "CK-OPEN-XSTATE": ("S-OPEN-XSTATE", "open", "Four-state propagation and initial history"),
    "CK-OPEN-VERIFY": ("S-OPEN-VERIFY", "open", "Current DUT execution and signed evidence"),
    "S-BOUNDARY-COMMIT": ("CK-OPEN-OBS", "out-of-domain", "Target and consumer integration"),
    "S-BOUNDARY-FEEDBACK": ("CK-OPEN-LOOP", "out-of-domain", "Closed-loop parent timing"),
    "STATIC-ACK-ASSOCIATION": ("CK-OPEN-PROTO", "unconfirmed", "S-ACK checks leaf levels only"),
    "STATIC-RETURN-BEFORE-VALID": ("CK-OPEN-OBS", "unconfirmed", "S-RECOVERY checks leaf values only"),
}


_INPUT_WIDTHS = {
    "reset": 1, "mbist_array": 6, "mbist_all": 1, "mbist_req": 1,
    "mbist_writeen": 1, "mbist_readen": 1, "mbist_addr": 13,
    "mbist_addr_rd": 13, "mbist_be": 8, "mbist_indata": 148,
    "toNextPipeline_0_ack": 1, "toNextPipeline_1_ack": 1,
    "toNextPipeline_0_outdata": 148, "toNextPipeline_1_outdata": 137,
}
_CONTROL = ("array", "all", "writeen", "readen")
_PAYLOAD = ("addr", "addr_rd", "be", "indata")
_ACK = ("toNextPipeline_0_ack", "toNextPipeline_1_ack")
_RETURN_DATA = ("toNextPipeline_0_outdata", "toNextPipeline_1_outdata")
_OUTDATA = "mbist_outdata"


def _port(lane, field):
    return f"toNextPipeline_{lane}_{field}"


def _lanes(fields):
    return frozenset(_port(lane, field) for lane in (0, 1) for field in fields)


_CONTROL_PORTS = _lanes(_CONTROL)
_PAYLOAD_PORTS = _lanes(_PAYLOAD)
_REQ_PORTS = _lanes(("req",))
_FORWARD_PORTS = _CONTROL_PORTS | _PAYLOAD_PORTS | _REQ_PORTS
_ACK_PORTS = _REQ_PORTS | {"mbist_ack"}
_RETURN_PORTS = _CONTROL_PORTS | _ACK_PORTS | {_OUTDATA}
_OUTPUT_WIDTHS = {
    **{
        _port(lane, field): width
        for lane, payload_widths in enumerate(((10, 10, 8, 148), (13, 13, 1, 137)))
        for field, width in zip((*_CONTROL, "req", *_PAYLOAD), (6, 1, 1, 1, 1, *payload_widths))
    },
    "mbist_ack": 1,
    _OUTDATA: 148,
}
_ALL_OUTPUTS = frozenset(_OUTPUT_WIDTHS)
_PIN_WIDTHS = {"clock": 1, **_INPUT_WIDTHS, **_OUTPUT_WIDTHS}
_INPUT_PAYLOAD = frozenset(f"mbist_{field}" for field in _PAYLOAD)
_DOMAIN_EXAMPLES = {
    0x23: "d0_first", 0x28: "d0_middle", 0x2C: "d0_last",
    0x2D: "d1_first", 0x30: "d1_middle", 0x34: "d1_last",
}
_MISSES = {0x22: "below", 0x35: "above"}
_LOW_137 = (1 << 137) - 1


@dataclass(frozen=True)
class PinSnapshot:
    """One Monitor read of the public pins after settling.

    rises counts observed clock rises since this Monitor started, including
    rises outside covered windows. Both reads include all 35 exported pins,
    even when only a subset of the outputs has a defined comparison. The
    mapping is copied so a later read cannot rewrite the retained evidence.
    """

    rises: int
    pins: Mapping[str, int]

    def __post_init__(self):
        object.__setattr__(self, "pins", MappingProxyType(dict(self.pins)))

    def __getitem__(self, port):
        return self.pins[port]


@dataclass(frozen=True)
class ComparedWindow:
    """Receipt published by the Checker after comparing the Monitor pair.

    Serial is the Monitor window ordinal (including unchecked windows).
    matched contains the discharged checkpoint IDs. compared_outputs contains
    physical output fields actually compared at 'after'. CK-STABLE certifies
    the observed phase, input legality/stability and matching drive record.
    Failed windows must not issue a receipt. Tests supply neither field.
    """

    serial: int
    before: PinSnapshot
    after: PinSnapshot
    matched: frozenset[str]
    compared_outputs: frozenset[str]

    def __post_init__(self):
        object.__setattr__(self, "matched", frozenset(self.matched))
        object.__setattr__(self, "compared_outputs", frozenset(self.compared_outputs))

    def checked(self, outputs, *checkpoints):
        return outputs <= self.compared_outputs and self.matched.issuperset(checkpoints)


def _phase(window):
    before, after = window.before, window.after
    for snapshot in (before, after):
        for port, width in _PIN_WIDTHS.items():
            value = snapshot.pins.get(port)
            if type(value) is not int or not 0 <= value < 1 << width:
                return None
    if not window.compared_outputs <= _ALL_OUTPUTS:
        return None
    delta = after.rises - before.rises
    if delta == 1 and (before["clock"], after["clock"]) == (0, 1):
        return "rising" if all(before[p] == after[p] for p in _INPUT_WIDTHS) else None
    if delta == 0:
        if before["reset"] == after["reset"]:
            return "between_edges"
        if before["clock"] == after["clock"]:
            return "reset_assert" if after["reset"] else "reset_release"
    return None


def _domain(array):
    if 0x23 <= array <= 0x2C:
        return 0
    if 0x2D <= array <= 0x34:
        return 1
    return None


def _enabled(pins):
    return pins["mbist_writeen"], pins["mbist_readen"]


def _acks(pins):
    return tuple(pins[port] for port in _ACK)


def _returns(pins):
    return tuple(pins[port] for port in _RETURN_DATA)


def _input_changes(before, after):
    return {port for port in _INPUT_WIDTHS if before[port] != after[port]}


def _output_changes(before, after, outputs):
    return {port for port in outputs if before[port] != after[port]}


@dataclass(frozen=True)
class _Selection:
    """Identity and all bit of the last observed checked capture or reset."""

    array: int | None
    all: int

    @property
    def domain(self):
        return None if self.array is None else _domain(self.array)

    @property
    def kind(self):
        return "all" if self.all else "empty" if self.domain is None else "single"


class FunctionalCoverage:
    """One sampler per Monitor/Checker stream.

    The environment calls sample() with the completed receipt after its real
    field checks and window accounting. It can register groups with Execution
    for managed reporting without binding a second sampling trigger. Auxiliary
    instances for fixture/checker self-tests use capture=False.
    """

    def __init__(self, *, capture=True):
        definitions = dict(zip(("select", "payload", "request_ack", "return", "reset"),
                               GROUP_DEFINITIONS))
        self._groups = {
            name: definition.instantiate(f"l2_slice1_pipeline.{name}", capture=capture)
            for name, definition in definitions.items()
        }
        self._point_names = {
            name: tuple(point.name for point in definition.points)
            for name, definition in definitions.items()
        }
        self.groups = tuple(self._groups.values())
        self._last_serial = None
        self._forget_history()

    def _forget_history(self):
        self._last = None
        self._selection = None
        self._sampled_req = None
        self._return_word = None
        self._payload_known = False
        self._capture = None
        self._saw_payload_hold = False
        self._withdraw = None
        self._idle = None
        self._miss = None
        self._request_transition = None
        self._ack_exchange = ()
        self._last_switch = None
        self._reset_history = None

    def sample(self, window: ComparedWindow):
        """Classify a compared window; return the Toffee point/value pairs sent.

        A duplicate/out-of-order receipt is a caller error. A skipped or
        unverified window breaks history, so it cannot qualify a later
        sequence. The environment remains responsible for reporting all
        missing/failed comparisons and enforcing completion.
        """
        if self._last_serial is not None and window.serial <= self._last_serial:
            raise ValueError("coverage receipts must be ordered and unique")
        if self._last is not None and (
            window.serial != self._last.serial + 1
            or window.before.rises != self._last.after.rises
            or window.before["reset"] != self._last.after["reset"]
        ):
            self._forget_history()
        self._last_serial = window.serial
        phase = _phase(window)
        if phase is None or "CK-STABLE" not in window.matched:
            self._forget_history()
            return {}

        before, after = window.before, window.after
        events = defaultdict(lambda: defaultdict(list))

        def emit(group, point, label):
            labels = events[group][point]
            if label not in labels:
                labels.append(label)

        emit("select", "stable_phase", phase)
        selection = self._selection
        domain = _domain(before["mbist_array"])
        active = bool(before["mbist_all"] or (before["mbist_req"] and domain is not None))
        if not after["reset"] and phase in ("rising", "between_edges"):
            self._select(window, phase, domain, active, selection, emit)
            self._payload(window, phase, domain, active, selection, emit)
            self._request_ack(window, phase, domain, selection, emit)
            self._return(window, phase, domain, active, selection, emit)
        self._reset(window, phase, domain, active, selection, emit)
        self._advance(window, phase, active)
        self._last = window

        # Several distinct bins of a point can be witnessed by the same window.
        # Batch each pass across points and do not resubmit a label for a hit.
        for group, points in events.items():
            for index in range(max(map(len, points.values()))):
                # Toffee expects every field in the schema. A missing event
                # is gated before matching and supplies no coverage hit.
                sample = dict.fromkeys(self._point_names[group])
                sample.update({point: labels[index] for point, labels in points.items()
                               if index < len(labels)})
                self._groups[group].sample(sample)
        return {group: {point: tuple(labels) for point, labels in points.items()}
                for group, points in events.items()}

    def _has_prior_return(self, w):
        return self._return_word is not None and w.before[_OUTDATA] == self._return_word

    def _advance(self, w, phase, active):
        after = w.after
        if phase == "reset_assert" or (phase == "rising" and after["reset"]):
            self._selection = _Selection(None, 0) if w.checked(_CONTROL_PORTS) else None
            self._sampled_req = 0 if w.checked(_REQ_PORTS) else None
            self._payload_known = w.checked(_PAYLOAD_PORTS)
            self._capture = None
            self._saw_payload_hold = False
            self._withdraw = self._idle = self._miss = self._last_switch = None
            self._request_transition = None
            self._ack_exchange = ()
            if phase == "rising" and active:
                self._return_word = (
                    after[_OUTDATA] if self._selection is not None and w.checked({_OUTDATA}) else None
                )
            elif not self._has_prior_return(w) or after[_OUTDATA] != self._return_word:
                self._return_word = None
            return

        if phase == "rising":
            if active:
                old_selection = self._selection
                self._return_word = (
                    after[_OUTDATA] if old_selection is not None and w.checked({_OUTDATA}) else None
                )
                self._selection = (
                    _Selection(after["mbist_array"], after["mbist_all"])
                    if w.checked(_CONTROL_PORTS) else None
                )
                if any(_enabled(after)):
                    self._payload_known = w.checked(_PAYLOAD_PORTS)
            elif not self._has_prior_return(w) or after[_OUTDATA] != self._return_word:
                self._return_word = None
            self._sampled_req = after["mbist_req"] if w.checked(_REQ_PORTS) else None
        elif not self._has_prior_return(w) or after[_OUTDATA] != self._return_word:
            self._return_word = None


    def _select(self, w, phase, domain, active, old, emit):
        b, a = w.before, w.after
        request, array = b["mbist_req"], b["mbist_array"]
        all_ = b["mbist_all"]
        if w.checked(_CONTROL_PORTS, "CK-SELECT"):
            if phase == "rising":
                if not all_ and request and array in _DOMAIN_EXAMPLES:
                    emit("select", "single_domain", _DOMAIN_EXAMPLES[array])
                if all_ and not request:
                    emit("select", "low_request_all", ("outside" if domain is None else f"d{domain}"))
                if active and not any(_enabled(b)) and old is not None and any(
                    b[_port(lane, enable)] for lane in (0, 1) for enable in ("writeen", "readen")
                ):
                    emit("select", "control", "disabled_update")
            elif old is not None and _input_changes(b, a) & {
                "mbist_array", "mbist_all", "mbist_writeen", "mbist_readen"
            }:
                emit("select", "control", "between_edges_hold")

        if old is not None and w.checked(_CONTROL_PORTS) and w.matched & {"CK-SELECT", "CK-MISS"}:
            if phase == "between_edges" and old.all and b["mbist_all"] and not a["mbist_all"]:
                self._withdraw = "between"
                emit("select", "control", "all_withdraw_between")
            if phase == "rising":
                if self._withdraw == "between" and old.all and not active:
                    self._withdraw = "inactive"
                    emit("select", "control", "all_withdraw_inactive")
                elif active:
                    if self._withdraw == "inactive" and request and not all_:
                        emit("select", "control", "all_replaced")
                    self._withdraw = None
        else:
            self._withdraw = None

        self._idle_pair(w, phase, domain, old, emit)
        self._miss_window(w, phase, old, emit)

    def _idle_pair(self, w, phase, domain, old, emit):
        if not w.checked(_FORWARD_PORTS | {"mbist_ack"}) or not (
            w.matched & {"CK-SELECT", "CK-MISS"}
        ):
            self._idle = None
            return
        if phase != "rising":
            return
        b = w.before
        pending, self._idle = self._idle, None
        if old is None or b["mbist_all"] or domain is None or any(_acks(b)):
            return
        command = tuple(b[port] for port in sorted(
            _INPUT_PAYLOAD | {"mbist_array", "mbist_writeen", "mbist_readen"}
        ))
        if not b["mbist_req"] and old.domain is not None and old.domain != domain:
            if self._payload_known and any(_enabled(b)):
                self._idle = command
        elif b["mbist_req"] and pending == command:
            emit("select", "control", "same_command_held")
            emit("select", "control", "same_command_replaced")

    def _miss_window(self, w, phase, old, emit):
        a = w.after
        if (
            old is None or not self._has_prior_return(w) or not w.checked(_ALL_OUTPUTS, "CK-MISS")
            or a["mbist_array"] not in _MISSES or a["mbist_all"] or not a["mbist_req"]
            or any(_acks(a)) or not a[_OUTDATA]
        ):
            self._miss = None
            return
        key = (a["mbist_array"], old, a[_OUTDATA])
        prior = self._miss
        if phase == "between_edges":
            if prior is not None and prior[0] == key and a.rises == prior[1]:
                self._miss = (key, a.rises, True, prior[3])
        else:
            if (prior is not None and prior[:3] == (key, a.rises - 1, True)
                    and all(x != y for x, y in zip(prior[3], _returns(a)))):
                emit("select", "miss_window", f"{_MISSES[key[0]]}_{old.kind}")
            self._miss = (key, a.rises, False, _returns(a))

    def _payload(self, w, phase, domain, active, old, emit):
        b, a = w.before, w.after
        # Both lanes include req. A width witness also needs a checked ACK and return.
        coverage_ready = w.checked(_FORWARD_PORTS, "CK-PAYLOAD") and not any(_acks(b))
        width_ready = coverage_ready and w.checked(_ALL_OUTPUTS, "CK-WIDTH")
        changes = _input_changes(b, a)
        enabled = _enabled(b)

        if phase == "between_edges":
            if self._payload_known and coverage_ready and changes and changes <= _INPUT_PAYLOAD:
                emit("payload", "hold", "between_edges")
                self._saw_payload_hold = True
            return

        if active and any(enabled):
            if coverage_ready:
                enable_bin = {(0, 1): "read_only", (1, 0): "write_only", (1, 1): "both"}
                if b["mbist_all"] and b["mbist_addr"] != b["mbist_addr_rd"]:
                    emit("payload", "capture", enable_bin[enabled])
                if self._saw_payload_hold and _output_changes(b, a, _PAYLOAD_PORTS):
                    emit("payload", "capture", "recapture")
            if width_ready and b["mbist_all"]:
                if self._capture is not None and self._capture.rises == b.rises:
                    self._width_contrast(self._capture, a, emit)
                self._capture = a
            else:
                self._capture = None
            self._saw_payload_hold = False
        elif self._payload_known and coverage_ready:
            if active and not any(enabled):
                emit("payload", "hold", "active_disabled")
                self._saw_payload_hold = True
                if old is not None and (old.all or old.domain != domain):
                    self._address_gate(w, domain, width_ready, emit)
            elif not active and any(enabled):
                emit("payload", "hold", "inactive_enabled")
                self._saw_payload_hold = True
        elif not w.checked(_PAYLOAD_PORTS):
            self._saw_payload_hold = False

    @staticmethod
    def _address_gate(w, domain, width_ready, emit):
        b, a = w.before, w.after
        if not width_ready or b["mbist_all"] or domain is None:
            return
        hidden = 1 - domain
        addresses = ("addr", "addr_rd")
        data = ("be", "indata")
        if (
            all(a[_port(domain, f)] for f in addresses)
            and all(a[_port(hidden, f)] == 0 for f in addresses)
            and all(a[_port(hidden, f)] != 0 for f in data)
            and not _output_changes(b, a, _lanes(data))
        ):
            emit("payload", "retained_address_gate", f"d{domain}_only")

    @staticmethod
    def _width_contrast(old, new, emit):
        # Only payload may differ across adjacent captures. Endpoint and
        # complement pairs can change several payload fields together.
        if _input_changes(old, new) - _INPUT_PAYLOAD:
            return
        changed = {field for field in _PAYLOAD if old[f"mbist_{field}"] != new[f"mbist_{field}"]}
        for field, side in (("addr", "write"), ("addr_rd", "read")):
            if field not in changed:
                continue
            prior, current = old[f"mbist_{field}"], new[f"mbist_{field}"]
            diff = prior ^ current
            narrow = old[_port(0, field)] != new[_port(0, field)]
            wide = old[_port(1, field)] != new[_port(1, field)]
            if changed == {field} and wide:
                if not (diff & 0x3FF) and not narrow:
                    emit("payload", "address_contrast", f"{side}_high")
                if diff < 0x400 and narrow:
                    emit("payload", "address_contrast", f"{side}_low")
            if wide and narrow and {prior, current} == {0x3FF, 0x400}:
                emit("payload", "address_contrast", "10bit_boundary")
            if wide and narrow and {prior, current} == {0, 0x1FFF}:
                emit("payload", "address_contrast", "13bit_endpoints")

        for field, mask, low_bin, high_bin in (
            ("be", 1, "be_bit_0", "be_high"),
            ("indata", _LOW_137, "data_low", "data_high"),
        ):
            if changed != {field}:
                continue
            diff = old[f"mbist_{field}"] ^ new[f"mbist_{field}"]
            wide = old[_port(0, field)] != new[_port(0, field)]
            narrow = old[_port(1, field)] != new[_port(1, field)]
            if wide and narrow and not (diff & ~mask):
                emit("payload", "data_contrast", low_bin)
            if wide and not narrow and not (diff & mask):
                emit("payload", "data_contrast", high_bin)
            if field == "indata" and wide:
                for bit in (0, 136, 137, 147):
                    if diff == 1 << bit and narrow == (bit <= 136):
                        emit("payload", "data_boundary", f"bit_{bit}")

        if (
            {old["mbist_be"], new["mbist_be"]} == {0x08, 0xF7}
            and old["mbist_indata"] ^ new["mbist_indata"] == (1 << 148) - 1
            and all(old[p] != new[p] for p in _lanes(("be", "indata")))
        ):
            emit("payload", "data_contrast", "complement")


    def _request_ack(self, w, phase, domain, selection, emit):
        b, a = w.before, w.after
        req_ready = w.checked(_ACK_PORTS, "CK-REQ")
        if phase == "rising":
            if req_ready:
                request = a["mbist_req"]
                if request and not a["mbist_all"] and domain is None:
                    emit("request_ack", "request_sample", "miss_high")
                if not request and a["mbist_all"]:
                    emit("request_ack", "request_sample", "low_request_all")
                if self._request_transition == (b.rises, request, _acks(b)):
                    emit("request_ack", "request_sample", "rise" if request else "fall")
            self._request_transition = None
            self._ack_exchange = ()
            return

        if (_input_changes(b, a) == {"mbist_req"} and _acks(a) != (0, 0)
                and req_ready and self._sampled_req == b["mbist_req"]):
            request = a["mbist_req"]
            emit("request_ack", "raw_request_between", "rise" if request else "fall")
            self._request_transition = (a.rises, request, _acks(a))
        elif self._request_transition is not None and (
            (a.rises, a["mbist_req"], _acks(a)) != self._request_transition
            or not req_ready
        ):
            self._request_transition = None

        if self._sampled_req is None or not w.checked(_ACK_PORTS, "CK-ACK"):
            self._ack_exchange = ()
            return

        ack = _acks(a)
        if selection is not None and selection.kind == "single" and req_ready:
            emit("request_ack", "sampled_request_x_live_ack",
                 f"req_{self._sampled_req}_ack_{ack[0]}{ack[1]}")
        if self._sampled_req and ack in ((1, 0), (0, 1)):
            high_lane = ack.index(1)
            if selection is not None and selection.kind == "single" and high_lane != selection.domain:
                emit("request_ack", "ack_sources", "only_unselected")
            if selection is not None and selection.all and w.checked(_CONTROL_PORTS):
                enabled = tuple(a[_port(0, field)] for field in ("writeen", "readen"))
                if enabled in ((0, 0), (1, 1)):
                    mode = "enabled" if enabled[0] else "disabled"
                    emit("request_ack", "ack_sources", f"all_{mode}_ack{high_lane}")
        self._exchange_window(w, ack, emit)

    def _exchange_window(self, w, ack, emit):
        b, a = w.before, w.after
        if (not self._sampled_req or not self._has_prior_return(w) or not w.checked(_ALL_OUTPUTS)
                or _input_changes(b, a) - set(_ACK)):
            self._ack_exchange = ()
            return
        prior = self._ack_exchange
        if prior and (_acks(prior[-1]) != _acks(b)
                      or _input_changes(prior[-1], b) - set(_ACK)):
            prior = ()
        if prior and _acks(prior[-1]) == ack:
            return
        self._ack_exchange = (*prior[-2:], a)
        if len(self._ack_exchange) == 3:
            first, middle, last = map(_acks, self._ack_exchange)
            if {first, last} == {(1, 0), (0, 1)}:
                if middle == (1, 1):
                    emit("request_ack", "ack_exchange", "through_both_high")
                elif middle == (0, 0):
                    emit("request_ack", "ack_exchange", "through_both_low")

    def _return(self, w, phase, domain, active, selection, emit):
        b, a = w.before, w.after
        old = None if selection is None else selection.domain
        left, right = _returns(b)
        result = a.pins.get(_OUTDATA)
        return_ready = w.checked(_RETURN_PORTS, "CK-RETURN")
        if phase == "between_edges":
            changes = _input_changes(b, a)
            if (return_ready and self._has_prior_return(w) and changes
                    and changes <= set(_RETURN_DATA) and b[_OUTDATA] == result):
                emit("return", "return_history", "data_only_between")
            return

        previous_switch, self._last_switch = self._last_switch, None
        if return_ready and active and old is not None:
            selected, unselected = (left, right) if old == 0 else (right, left)
            if selected != unselected:
                if old == 0 and selected >> 137 and result >> 137:
                    emit("return", "old_domain_read", "d0_full")
                if old == 1 and selected & (1 << 136) and result >> 137 == 0:
                    emit("return", "old_domain_read", "d1_zero_extended")
                if domain is not None and domain != old:
                    emit("return", "return_history", f"d{old}_to_d{domain}")
                    self._last_switch = (domain, selected)
                if previous_switch is not None and previous_switch[0] == old and (
                    selected != previous_switch[1]
                ):
                    emit("return", "return_history", "after_switch")
                if not any(_enabled(b)) and not any(_acks(b)) and selected:
                    emit("return", "return_history", "low_enables_low_ack")
                if unselected & ~selected:
                    if b["mbist_all"] and not b["mbist_req"]:
                        emit("return", "return_history", "current_all_low_req")
                    if selection.all and not b["mbist_all"] and domain != old:
                        emit("return", "return_history", "old_all")
        if (return_ready and not active and b["mbist_req"] and domain is None
                and any(_acks(b)) and a["mbist_ack"] and self._has_prior_return(w)
                and b[_OUTDATA] == result and any(value != result for value in (left, right))):
            emit("return", "return_history", "high_ack_miss")

        if not (self._has_prior_return(w) and b[_OUTDATA] and selection is not None
                and w.checked(_CONTROL_PORTS | {_OUTDATA}, "CK-EMPTY")):
            return
        # CK-COVER-EMPTY is discharged by these two sampling events after
        # the Checker confirms CK-EMPTY on the corresponding real window.
        if old is None and selection.all and left and right and left != right and not any(_acks(b)):
            if active and b["mbist_all"] and domain is None and result == 0:
                emit("return", "empty_write", "write_zero")
            elif not active and result == b[_OUTDATA]:
                emit("return", "empty_write", "hold_nonzero")
        elif old is not None and active and result == 0:
            words = (left, right)
            if not words[old] and words[1 - old]:
                emit("return", "selected_zero", f"d{old}")

    def _reset(self, w, phase, domain, active, selection, emit):
        b, a = w.before, w.after
        reset_ready = w.checked(_ALL_OUTPUTS, "CK-RESET")
        recovery_ready = w.checked(_ALL_OUTPUTS, "CK-RECOVERY")

        if phase == "reset_assert":
            self._reset_history = None
            previous = self._last
            if (reset_ready and self._has_prior_return(w) and selection is not None and selection.all
                    and previous is not None and previous.checked(_ALL_OUTPUTS)
                    and not _output_changes(previous.after, b, _ALL_OUTPUTS)
                    and all(b[pin] for pin in _FORWARD_PORTS)
                    and b["mbist_ack"] and any(_acks(a)) and b[_OUTDATA]
                    and not any(a[pin] for pin in _FORWARD_PORTS | {"mbist_ack"})
                    and b[_OUTDATA] == a[_OUTDATA]):
                emit("reset", "async_assert", "clear_forward_hold_return")
                self._reset_history = ("preserve", "asserted", b[_OUTDATA])
            return

        history = self._reset_history
        if history is None:
            return
        arm, step, old_word = history
        if a["reset"] and phase == "rising":
            self._reset_history = None
            if not reset_ready or selection is None or selection.kind != "empty":
                return
            if any(a[pin] for pin in _FORWARD_PORTS | {"mbist_ack"}):
                return
            if (not active and arm == "preserve" and step in ("asserted", "held")
                    and a[_OUTDATA] == old_word):
                emit("reset", "held_high", "inactive_hold_nonzero")
                self._reset_history = ("preserve", "held", old_word)
            elif active and b["mbist_all"] and all(_returns(b)) and a[_OUTDATA] == 0:
                if arm == "preserve" and step == "held":
                    emit("reset", "held_high", "active_write_zero")
                    self._reset_history = ("clear", "held", 0)
            elif not active and arm == "clear" and b[_OUTDATA] == a[_OUTDATA] == 0:
                self._reset_history = history
            return

        if phase == "between_edges":
            if not w.checked(_ALL_OUTPUTS) or (
                step != "first_active" and a[_OUTDATA] != old_word
            ):
                self._reset_history = None
            return

        self._reset_history = None
        if not recovery_ready:
            return
        if phase == "reset_release":
            if (step == "held" and b[_OUTDATA] == a[_OUTDATA] == old_word
                    and all(p["mbist_all"] and p["mbist_req"] and any(_acks(p)) for p in (b, a))
                    and not any(a[p] for p in _FORWARD_PORTS | {"mbist_ack"})):
                emit("reset", "release_x_recovery", f"{arm}_release")
                self._reset_history = (arm, "released", old_word)
            return

        if step == "released" and not active and not b["mbist_req"] and a[_OUTDATA] == old_word:
            if not any(a[p] for p in _FORWARD_PORTS | {"mbist_ack"}):
                emit("reset", "release_x_recovery", f"{arm}_inactive")
                self._reset_history = (arm, "inactive", old_word)
        elif (step == "inactive" and active and domain is not None and b["mbist_req"]
              and any(_enabled(b)) and selection is not None and selection.kind == "empty"
              and any(a[p] for p in _PAYLOAD_PORTS) and a[_OUTDATA] == 0):
            emit("reset", "release_x_recovery", f"{arm}_first_active")
            self._reset_history = (arm, "first_active", _returns(b))
        elif (step == "first_active" and active and selection is not None
              and selection.domain is not None and a[_OUTDATA]
              and _returns(b)[selection.domain] != old_word[selection.domain]):
            emit("reset", "release_x_recovery", f"{arm}_second_active")
