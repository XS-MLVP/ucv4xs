"""Transaction and cycle records for the PTWFilter_1 interface.

The records carry units, field widths and legal domains declared in
docs/spec/design/PTWFilter_1.md and component_spec.md. They do not encode
expected DUT behaviour; the independent oracle lives outside this module.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, Optional, Tuple

VPN_WIDTH = 38
MODE_WIDTH = 2
LANE_COUNT = 9


def _check_int(name: str, value: int, width: int) -> None:
    if type(value) is not int:
        raise TypeError(f"{name} must be an int, got {type(value).__name__}")
    if not 0 <= value < (1 << width):
        raise ValueError(f"{name}={value!r} does not fit in {width} bits")


def _reply_widths() -> Dict[str, int]:
    widths: Dict[str, int] = {
        "valid": 1,
        "s2xlate": 2,
        "s1_entry_tag": 35,
        "s1_entry_asid": 16,
        "s1_entry_vmid": 14,
        "s1_entry_n": 1,
        "s1_entry_pbmt": 2,
        "s1_entry_perm_d": 1,
        "s1_entry_perm_a": 1,
        "s1_entry_perm_g": 1,
        "s1_entry_perm_u": 1,
        "s1_entry_perm_x": 1,
        "s1_entry_perm_w": 1,
        "s1_entry_perm_r": 1,
        "s1_entry_level": 2,
        "s1_entry_v": 1,
        "s1_entry_ppn": 41,
        "s1_addr_low": 3,
        "s1_pf": 1,
        "s1_af": 1,
        "s2_entry_tag": 38,
        "s2_entry_vmid": 14,
        "s2_entry_n": 1,
        "s2_entry_pbmt": 2,
        "s2_entry_ppn": 38,
        "s2_entry_perm_d": 1,
        "s2_entry_perm_a": 1,
        "s2_entry_perm_x": 1,
        "s2_entry_perm_w": 1,
        "s2_entry_perm_r": 1,
        "s2_entry_level": 2,
        "s2_gpf": 1,
        "s2_gaf": 1,
    }
    for index in range(8):
        widths[f"s1_ppn_low_{index}"] = 3
        widths[f"s1_valididx_{index}"] = 1
        widths[f"s1_pteidx_{index}"] = 1
    return widths


REPLY_FIELD_WIDTHS = _reply_widths()
FILL_DATA_FIELD_WIDTHS = dict(REPLY_FIELD_WIDTHS)
FILL_DATA_FIELD_WIDTHS.pop("valid")
FILL_DATA_FIELD_WIDTHS["fromHwPrefetch"] = 1

_INDEXED_REPLY_PREFIXES = ("s1_ppn_low_", "s1_valididx_", "s1_pteidx_")
OPTIONAL_REPLY_FIELDS = tuple(
    name for name in REPLY_FIELD_WIDTHS if name.startswith(_INDEXED_REPLY_PREFIXES)
)
REQUIRED_REPLY_FIELDS = tuple(
    name for name in REPLY_FIELD_WIDTHS if name not in OPTIONAL_REPLY_FIELDS
)

SUBMIT_FIELD_WIDTHS = {
    "vpn": VPN_WIDTH,
    "s2xlate": MODE_WIDTH,
    "getGpa": 1,
    "fromHwPrefetch": 1,
}
CTX_FIELD_WIDTHS = {
    "satp_asid": 16,
    "vsatp_asid": 16,
    "hgatp_vmid": 16,
    "sfence_valid": 1,
    "satp_changed": 1,
    "vsatp_changed": 1,
    "hgatp_changed": 1,
    "priv_virt_changed": 1,
}

WALK_RESPONSE_WIDTHS = {"valid": 1, "vpn": VPN_WIDTH, "s2xlate": MODE_WIDTH}
FILL_RESPONSE_WIDTHS = {
    "valid": 1,
    "vector_0": 1,
    "vector_4": 1,
    "vector_6": 1,
    "getGpa_0": 1,
    "getGpa_4": 1,
    "getGpa_6": 1,
}
FILL_RESPONSE_WIDTHS.update(FILL_DATA_FIELD_WIDTHS)
HINT_RESPONSE_WIDTHS = {"valid": 1, "id": 4, "replay_all": 1}
FAST_HINT_RESPONSE_WIDTHS = {"valid": 1, "id": 4}

RESPONSE_SPEC_WIDTHS = {
    "walk": WALK_RESPONSE_WIDTHS,
    "fill": FILL_RESPONSE_WIDTHS,
    "hint_resp": HINT_RESPONSE_WIDTHS,
    "fast_hint": FAST_HINT_RESPONSE_WIDTHS,
}
RESPONSE_CHANNELS = tuple(RESPONSE_SPEC_WIDTHS)


@dataclass(frozen=True)
class SubmitRequest:
    """One TLB submit lane for one cycle (no ready; sampled on the rising edge)."""

    lane: int
    vpn: int
    mode: int
    get_gpa: int = 0
    from_hw_prefetch: int = 0

    def __post_init__(self) -> None:
        _check_int("lane", self.lane, 4)
        if not 0 <= self.lane < LANE_COUNT:
            raise ValueError(f"submit lane must be 0..{LANE_COUNT - 1}, got {self.lane}")
        _check_int("vpn", self.vpn, VPN_WIDTH)
        _check_int("mode", self.mode, MODE_WIDTH)
        _check_int("get_gpa", self.get_gpa, 1)
        _check_int("from_hw_prefetch", self.from_hw_prefetch, 1)


class Reply:
    """One PTW reply payload; ``valid`` defaults to 0 and must be set explicitly."""

    WIDTHS = REPLY_FIELD_WIDTHS

    def __init__(self, **values: int) -> None:
        unknown = set(values) - set(self.WIDTHS)
        if unknown:
            raise ValueError(f"unknown reply fields: {sorted(unknown)}")
        missing = [name for name in REQUIRED_REPLY_FIELDS if name not in values]
        if missing:
            raise ValueError(f"missing reply fields: {missing}")
        merged = {name: 0 for name in OPTIONAL_REPLY_FIELDS}
        merged.update(values)
        for name, value in merged.items():
            _check_int(f"reply.{name}", value, self.WIDTHS[name])
        self._values = merged

    @classmethod
    def active(cls, **values: int) -> "Reply":
        values = dict(values)
        values["valid"] = 1
        return cls(**values)

    def __getattr__(self, name: str) -> int:
        try:
            return self.__getattribute__("_values")[name]
        except KeyError as exc:
            raise AttributeError(name) from exc

    def to_drive_dict(self) -> Dict[str, int]:
        return dict(self._values)

    def __repr__(self) -> str:
        active = {k: v for k, v in self._values.items() if v}
        return f"Reply({active})"


@dataclass(frozen=True)
class CtxInput:
    """Control-plane identifiers (live) and clear events (sampled on the edge)."""

    satp_asid: int = 0
    vsatp_asid: int = 0
    hgatp_vmid: int = 0
    sfence_valid: int = 0
    satp_changed: int = 0
    vsatp_changed: int = 0
    hgatp_changed: int = 0
    priv_virt_changed: int = 0

    def __post_init__(self) -> None:
        _check_int("ctx.satp_asid", self.satp_asid, 16)
        _check_int("ctx.vsatp_asid", self.vsatp_asid, 16)
        _check_int("ctx.hgatp_vmid", self.hgatp_vmid, 16)
        for name in (
            "sfence_valid",
            "satp_changed",
            "vsatp_changed",
            "hgatp_changed",
            "priv_virt_changed",
        ):
            _check_int(f"ctx.{name}", getattr(self, name), 1)

    @property
    def has_event(self) -> bool:
        return bool(
            self.sfence_valid
            or self.satp_changed
            or self.vsatp_changed
            or self.hgatp_changed
            or self.priv_virt_changed
        )

    def to_drive_dict(self) -> Dict[str, int]:
        return {
            "sfence_valid": self.sfence_valid,
            "satp_asid": self.satp_asid,
            "satp_changed": self.satp_changed,
            "vsatp_asid": self.vsatp_asid,
            "vsatp_changed": self.vsatp_changed,
            "hgatp_vmid": self.hgatp_vmid,
            "hgatp_changed": self.hgatp_changed,
            "priv_virt_changed": self.priv_virt_changed,
        }


@dataclass(frozen=True)
class CycleInputs:
    """All DUT inputs for one rising edge (excluding backend-owned clock)."""

    submits: Tuple[SubmitRequest, ...] = ()
    reply: Optional[Reply] = None
    ctx: CtxInput = field(default_factory=CtxInput)
    walk_ready: int = 0
    reset: int = 0

    def __post_init__(self) -> None:
        _check_int("walk_ready", self.walk_ready, 1)
        _check_int("reset", self.reset, 1)
        lanes = [request.lane for request in self.submits]
        if len(set(lanes)) != len(lanes):
            raise ValueError(f"duplicate submit lane in one cycle: {lanes}")
        if self.reply is not None and not isinstance(self.reply, Reply):
            raise TypeError("reply must be a Reply instance or None")

    def to_bundle_values(self) -> Dict[str, Any]:
        submit_values = {
            f"lane{lane}": {
                "valid": 0,
                "vpn": 0,
                "s2xlate": 0,
                "getGpa": 0,
                "fromHwPrefetch": 0,
            }
            for lane in range(LANE_COUNT)
        }
        for request in self.submits:
            submit_values[f"lane{request.lane}"] = {
                "valid": 1,
                "vpn": request.vpn,
                "s2xlate": request.mode,
                "getGpa": request.get_gpa,
                "fromHwPrefetch": request.from_hw_prefetch,
            }
        reply_values = (
            self.reply.to_drive_dict()
            if self.reply is not None
            else {name: 0 for name in Reply.WIDTHS}
        )
        return {
            "reset": self.reset,
            "ctx": self.ctx.to_drive_dict(),
            "submit": submit_values,
            "walk": {"ready": self.walk_ready},
            "reply": reply_values,
        }


@dataclass(frozen=True)
class FillObservation:
    valid: int
    data: Dict[str, int]
    vector_a: int
    vector_b: int
    vector_c: int
    get_gpa_a: int
    get_gpa_b: int
    get_gpa_c: int

    @property
    def vector_mask(self) -> int:
        return (self.vector_a << 2) | (self.vector_b << 1) | self.vector_c


@dataclass(frozen=True)
class WalkObservation:
    valid: int
    vpn: int
    s2xlate: int


@dataclass(frozen=True)
class HintObservation:
    req_id: Tuple[int, int, int]
    req_full: Tuple[int, int, int]
    resp_valid: int
    resp_id: int
    resp_replay_all: int
    fast_valid: int
    fast_id: int


@dataclass(frozen=True)
class CycleSnapshot:
    """Immutable pre-edge output snapshot paired with the inputs of that edge."""

    cycle: int
    inputs: CycleInputs
    fill: FillObservation
    walk: WalkObservation
    hint: HintObservation
    raw: Any = None
    widths: Dict[str, int] = field(default_factory=dict)


def _validate_field_mapping(
    name: str,
    mapping: Any,
    widths: Dict[str, int],
    *,
    complete: bool,
    required: Tuple[str, ...] = ("valid",),
) -> None:
    if not isinstance(mapping, dict):
        raise TypeError(f"{name} must be a dict, got {type(mapping).__name__}")
    unknown = sorted(set(mapping) - set(widths))
    if unknown:
        raise ValueError(f"unknown {name} fields: {unknown}")
    missing = sorted(set(widths) - set(mapping)) if complete else [
        key for key in required if key not in mapping
    ]
    if missing:
        raise ValueError(f"missing {name} fields: {missing}")
    for field_name, value in mapping.items():
        if value is None:
            if complete:
                raise ValueError(f"{name}.{field_name} must be an int, got None")
            continue
        _check_int(f"{name}.{field_name}", value, widths[field_name])


@dataclass(frozen=True)
class Response:
    """One sampled response; ``widths`` records the actual sampled bit width."""

    channel: str
    cycle: int
    values: Dict[str, int]
    widths: Dict[str, int]
    snapshot: CycleSnapshot

    def __post_init__(self) -> None:
        spec = RESPONSE_SPEC_WIDTHS.get(self.channel)
        if spec is None:
            raise ValueError(
                f"unknown response channel {self.channel!r}; expected one of {RESPONSE_CHANNELS}"
            )
        if type(self.cycle) is not int or self.cycle < 0:
            raise ValueError(f"response cycle must be a non-negative int, got {self.cycle!r}")
        if not isinstance(self.snapshot, CycleSnapshot):
            raise TypeError("response snapshot must be a CycleSnapshot")
        _validate_field_mapping(
            f"response[{self.channel}].values", self.values, spec, complete=True
        )
        if not isinstance(self.widths, dict):
            raise TypeError("response widths must be a dict")
        if set(self.widths) != set(spec):
            raise ValueError(
                "response widths must cover the same fields as the channel: "
                f"expected={sorted(spec)} got={sorted(self.widths)}"
            )
        for field_name, width in self.widths.items():
            if type(width) is not int or width < 1:
                raise ValueError(
                    f"response.width[{field_name}] must be a positive int, got {width!r}"
                )
            _check_int(
                f"response[{self.channel}].{field_name}",
                self.values[field_name],
                width,
            )
        if self.values["valid"] not in (0, 1):
            raise ValueError(f"response valid must be 0 or 1, got {self.values['valid']}")

    @property
    def valid(self) -> int:
        return self.values["valid"]

    def value(self, name: str) -> int:
        if name not in self.values:
            raise ValueError(f"unknown channel field {name!r} for {self.channel}")
        return self.values[name]

    def width(self, name: str) -> int:
        if name not in self.widths:
            raise ValueError(f"unknown channel field {name!r} for {self.channel}")
        return self.widths[name]

    def spec_width(self, name: str) -> int:
        spec = RESPONSE_SPEC_WIDTHS[self.channel]
        if name not in spec:
            raise ValueError(f"unknown channel field {name!r} for {self.channel}")
        return spec[name]

    def width_deficits(self) -> Dict[str, Tuple[int, int]]:
        """Return {field: (spec_width, sampled_width)} when sampling is narrower."""
        return {
            name: (self.spec_width(name), width)
            for name, width in self.widths.items()
            if width < self.spec_width(name)
        }


@dataclass(frozen=True)
class ExpectedResponse:
    """Independent expectation at specification precision, never sampled width."""

    channel: str
    values: Dict[str, Optional[int]]
    complete: bool = False
    spec_widths: Dict[str, int] = field(default_factory=dict)

    def __post_init__(self) -> None:
        spec = RESPONSE_SPEC_WIDTHS.get(self.channel)
        if spec is None:
            raise ValueError(
                f"unknown expected channel {self.channel!r}; expected one of {RESPONSE_CHANNELS}"
            )
        if not self.spec_widths:
            object.__setattr__(self, "spec_widths", dict(spec))
        elif dict(self.spec_widths) != dict(spec):
            raise ValueError(
                "an independent expectation must retain the specification field widths; "
                f"expected={spec} got={self.spec_widths}"
            )
        _validate_field_mapping(
            f"expected[{self.channel}].values",
            self.values,
            spec,
            complete=self.complete,
        )

    @classmethod
    def exact(cls, channel: str, **values: int) -> "ExpectedResponse":
        return cls(channel=channel, values=values, complete=True)

    @classmethod
    def partial(cls, channel: str, **values: Optional[int]) -> "ExpectedResponse":
        return cls(channel=channel, values=values, complete=False)

    @property
    def compared_fields(self) -> Tuple[str, ...]:
        return tuple(name for name, value in self.values.items() if value is not None)


@dataclass(frozen=True)
class SubmitReceipt:
    """One issued submit request on an edge; submission has no ready signal."""

    request: SubmitRequest
    cycle: int
    snapshot: CycleSnapshot

    def __post_init__(self) -> None:
        if not isinstance(self.request, SubmitRequest):
            raise TypeError("submit receipt request must be a SubmitRequest")
        if not isinstance(self.snapshot, CycleSnapshot):
            raise TypeError("submit receipt snapshot must be a CycleSnapshot")
        if type(self.cycle) is not int or self.cycle < 0:
            raise ValueError(f"submit receipt cycle must be non-negative, got {self.cycle!r}")


@dataclass(frozen=True)
class ReplyReceipt:
    """One issued PTW reply sampled on edge r; fill is observed at r+1."""

    reply: Reply
    cycle: int
    snapshot: CycleSnapshot

    def __post_init__(self) -> None:
        if not isinstance(self.reply, Reply):
            raise TypeError("reply receipt must carry a Reply")
        if self.reply.valid != 1:
            raise ValueError("reply receipt must carry an active reply (valid=1)")
        if not isinstance(self.snapshot, CycleSnapshot):
            raise TypeError("reply receipt snapshot must be a CycleSnapshot")
        if type(self.cycle) is not int or self.cycle < 0:
            raise ValueError(f"reply receipt cycle must be non-negative, got {self.cycle!r}")


@dataclass(frozen=True)
class WalkAcceptance:
    """Walk offered versus accepted on one edge (accepted == offered && ready)."""

    cycle: int
    offered: int
    ready: int
    accepted: int
    vpn: int
    s2xlate: int
    widths: Dict[str, int]
    snapshot: CycleSnapshot

    def __post_init__(self) -> None:
        for name in ("cycle", "offered", "ready", "accepted", "vpn", "s2xlate"):
            if type(getattr(self, name)) is not int:
                raise TypeError(f"walk acceptance {name} must be an int")
        if self.cycle < 0:
            raise ValueError("walk acceptance cycle must be non-negative")
        for name in ("offered", "ready", "accepted"):
            if getattr(self, name) not in (0, 1):
                raise ValueError(f"walk acceptance {name} must be 0 or 1")
        expected = self.offered & self.ready
        if self.accepted != expected:
            raise ValueError(
                "accepted must equal offered && ready; "
                f"offered={self.offered} ready={self.ready} accepted={self.accepted}"
            )
        _check_int("walk.vpn", self.vpn, VPN_WIDTH)
        _check_int("walk.s2xlate", self.s2xlate, MODE_WIDTH)
        if not isinstance(self.widths, dict) or set(self.widths) != set(WALK_RESPONSE_WIDTHS):
            raise ValueError("walk acceptance widths must cover all walk response fields")
        for name, width in self.widths.items():
            if type(width) is not int or width < 1:
                raise ValueError(f"walk acceptance width for {name} must be positive")
        if not isinstance(self.snapshot, CycleSnapshot):
            raise TypeError("walk acceptance snapshot must be a CycleSnapshot")


@dataclass(frozen=True)
class QuietWindow:
    """Bounded idle observation window used for end/silence checks."""

    snapshots: Tuple[CycleSnapshot, ...]

    def __post_init__(self) -> None:
        if not isinstance(self.snapshots, tuple) or not self.snapshots:
            raise ValueError("quiet window requires at least one CycleSnapshot")
        for snapshot in self.snapshots:
            if not isinstance(snapshot, CycleSnapshot):
                raise TypeError("quiet window entries must be CycleSnapshot instances")

    @property
    def cycles(self) -> Tuple[int, ...]:
        return tuple(snapshot.cycle for snapshot in self.snapshots)

    @property
    def indicators(self) -> Tuple[Tuple[int, int, int, int], ...]:
        return tuple(
            (
                snapshot.fill.valid,
                snapshot.walk.valid,
                snapshot.hint.resp_valid,
                snapshot.hint.fast_valid,
            )
            for snapshot in self.snapshots
        )

    @property
    def quiet(self) -> bool:
        return all(all(value == 0 for value in row) for row in self.indicators)
