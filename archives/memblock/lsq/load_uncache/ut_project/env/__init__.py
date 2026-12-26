"""LoadQueueUncache verification environment: port Bundle mapping and ownership.

The native DUT package ``dut/LoadQueueUncache/__init__.py`` already owns the
real Verilator pin objects.  This module does not duplicate or shadow those
bindings; it builds a :class:`toffee.Bundle` view over the actual exported
signals with explicit logical names, directions and widths.  A missing field,
an unmapped export, a width/direction mismatch or a duplicate channel claim
raises an error instead of silently padding or zero-filling any value.

This stage (8.2) only defines the Bundle port map and the unique-ownership
checks.  Drivers, monitors, the environment fixture and the independent
checker are added in the following stages and must consume these channel views
rather than touching raw DUT pins.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping

from toffee import (
    Bundle,
    ClockCycles,
    Execution,
    Field,
    RisingEdge,
    SamplingMonitor,
    SignalDriver,
)

from coverage_sampler import TransactionCoverageSampler
from checker import (
    AcceptanceTimeout,
    AgentBinding,
    AgentLedger,
    AgentLedgerError,
    BypassTimeout,
    CheckerIncompleteError,
    CompletionTimeout,
    IndependentOracle,
    ObligationError,
    ProtocolChecker,
    ProtocolViolation,
    TransactionTimeout,
    WakeupTimeout,
)
from transactions import (
    AcceptedRequest,
    BypassOutcome,
    BypassS0ReqPayload,
    CompletionRecord,
    CycleSnapshot,
    INPUT_DRIVER_CHANNELS,
    InputCycle,
    OfferedRequest,
    OUTPUT_MONITOR_CHANNELS,
    RedirectPayload,
    ReqLanePayload,
    RobPendingPayload,
    TransactionValidationError,
    UncacheIdRespPayload,
    UncacheRespPayload,
    WakeupEvent,
    make_minimal_redirect,
    make_minimal_request,
    make_rob_pending,
    parse_bypass_s0req,
    parse_req_lane,
    parse_redirect,
    parse_rob_pending,
    parse_uncache_id_resp,
    parse_uncache_resp,
)

__all__ = [
    "BundlePortError",
    "OwnershipConflict",
    "ChannelSpec",
    "PortSpec",
    "CHANNELS",
    "DECLARED_PORTS",
    "DUT_BUNDLE_SCHEMA",
    "PortOwnership",
    "validate_dut_ports",
    "bind_dut_bundle",
    "verify_bundle",
    "channel_signals",
    "channel_direction",
    "LoadQueueUncacheInputDriver",
    "AllChannelSamplingMonitor",
    "LoadQueueUncacheEnv",
    "AcceptedRequest",
    "BypassOutcome",
    "CompletionRecord",
    "OfferedRequest",
    "WakeupEvent",
    "IndependentOracle",
    "TransactionValidationError",
    "TransactionTimeout",
    "AcceptanceTimeout",
    "WakeupTimeout",
    "BypassTimeout",
    "CompletionTimeout",
    "ObligationError",
    "AgentLedgerError",
    "AgentBinding",
    "make_minimal_request",
    "make_minimal_redirect",
    "make_rob_pending",
]

BUNDLE_PATH = "LoadQueueUncache"


class BundlePortError(ValueError):
    """The real exported DUT ports do not match the declared Bundle map."""


class OwnershipConflict(RuntimeError):
    """A DUT channel or signal has duplicate or conflicting ownership."""


@dataclass(frozen=True)
class PortSpec:
    """Expected properties of one real exported DUT port."""

    port: str
    width: int
    direction: str  # "in" or "out" from the DUT point of view
    channel: str


@dataclass(frozen=True)
class ChannelSpec:
    """One direction-homogeneous channel mapped onto real DUT ports."""

    name: str
    direction: str
    owner_role: str
    schema: Mapping[str, Any]
    ports: Mapping[str, int]

    def field_names(self) -> tuple[str, ...]:
        return tuple(self.schema)


def _channel(
    name: str,
    direction: str,
    owner_role: str,
    fields: tuple[tuple[str, str, int], ...],
) -> ChannelSpec:
    if direction not in ("in", "out"):
        raise BundlePortError(f"channel {name!r} has invalid direction {direction!r}")
    schema: dict[str, Any] = {}
    ports: dict[str, int] = {}
    for logical, port, width in fields:
        if not logical.isidentifier() or logical.startswith("_"):
            raise BundlePortError(f"channel {name!r} has invalid logical field {logical!r}")
        if width <= 0:
            raise BundlePortError(f"channel {name!r} field {logical!r} has non-positive width")
        if logical in schema:
            raise BundlePortError(f"channel {name!r} maps logical field {logical!r} twice")
        if port in ports:
            raise BundlePortError(f"channel {name!r} maps port {port!r} twice")
        schema[logical] = Field(port, width=width)
        ports[port] = width
    if not schema:
        raise BundlePortError(f"channel {name!r} has no fields")
    return ChannelSpec(
        name=name,
        direction=direction,
        owner_role=owner_role,
        schema=MappingProxyType(schema),
        ports=MappingProxyType(ports),
    )


# ---------------------------------------------------------------------------
# Declarative port map (widths taken from the real generated DUT package).
# ---------------------------------------------------------------------------

_REQ_LANE_FIELDS = (
    ("valid", "valid", 1),
    ("bits_uop_exceptionVec_23", "bits_uop_exceptionVec_23", 1),
    ("bits_uop_exceptionVec_21", "bits_uop_exceptionVec_21", 1),
    ("bits_uop_exceptionVec_19", "bits_uop_exceptionVec_19", 1),
    ("bits_uop_exceptionVec_15", "bits_uop_exceptionVec_15", 1),
    ("bits_uop_exceptionVec_13", "bits_uop_exceptionVec_13", 1),
    ("bits_uop_exceptionVec_7", "bits_uop_exceptionVec_7", 1),
    ("bits_uop_exceptionVec_6", "bits_uop_exceptionVec_6", 1),
    ("bits_uop_exceptionVec_5", "bits_uop_exceptionVec_5", 1),
    ("bits_uop_exceptionVec_4", "bits_uop_exceptionVec_4", 1),
    ("bits_uop_exceptionVec_3", "bits_uop_exceptionVec_3", 1),
    ("bits_uop_isRVC", "bits_uop_isRVC", 1),
    ("bits_uop_ftqPtr_flag", "bits_uop_ftqPtr_flag", 1),
    ("bits_uop_ftqPtr_value", "bits_uop_ftqPtr_value", 6),
    ("bits_uop_ftqOffset", "bits_uop_ftqOffset", 5),
    ("bits_uop_robIdx_flag", "bits_uop_robIdx_flag", 1),
    ("bits_uop_robIdx_value", "bits_uop_robIdx_value", 8),
    ("bits_uop_robIdx_isFormer", "bits_uop_robIdx_isFormer", 1),
    ("bits_uop_lqIdx_flag", "bits_uop_lqIdx_flag", 1),
    ("bits_uop_lqIdx_value", "bits_uop_lqIdx_value", 7),
    ("bits_vaddr", "bits_vaddr", 50),
    ("bits_fullva", "bits_fullva", 64),
    ("bits_paddr", "bits_paddr", 48),
    ("bits_gpaddr", "bits_gpaddr", 64),
    ("bits_mask", "bits_mask", 16),
    ("bits_nc", "bits_nc", 1),
    ("bits_mmio", "bits_mmio", 1),
    ("bits_memBackTypeMM", "bits_memBackTypeMM", 1),
    ("bits_isHyper", "bits_isHyper", 1),
    ("bits_isForVSnonLeafPTE", "bits_isForVSnonLeafPTE", 1),
    ("bits_rep_info_need_rep", "bits_rep_info_need_rep", 1),
    ("bits_rep_info_cause_0", "bits_rep_info_cause_0", 1),
)

_BYPASS_S0REQ_FIELDS = (
    ("valid", "s0Req_valid", 1),
    ("bits_lqIdx_flag", "s0Req_bits_lqIdx_flag", 1),
    ("bits_lqIdx_value", "s0Req_bits_lqIdx_value", 7),
    ("bits_isNCReplay", "s0Req_bits_isNCReplay", 1),
    ("bits_isMMIOReplay", "s0Req_bits_isMMIOReplay", 1),
)

_BYPASS_S1RESP_FIELDS = (
    ("valid", "s1Resp_valid", 1),
    ("bits_paddr", "s1Resp_bits_paddr", 48),
)

_BYPASS_S2RESP_FIELDS = (
    ("valid", "s2Resp_valid", 1),
    ("bits_data", "s2Resp_bits_data", 128),
    ("bits_nderr", "s2Resp_bits_nderr", 1),
    ("bits_derr", "s2Resp_bits_derr", 1),
)

_REDIRECT_FIELDS = (
    ("valid", "io_redirect_valid", 1),
    ("bits_level", "io_redirect_bits_level", 1),
    ("bits_robIdx_flag", "io_redirect_bits_robIdx_flag", 1),
    ("bits_robIdx_value", "io_redirect_bits_robIdx_value", 8),
    ("bits_robIdx_isFormer", "io_redirect_bits_robIdx_isFormer", 1),
)

_ROB_PENDING_FIELDS = (
    ("flag", "io_rob_pendingPtr_flag", 1),
    ("value", "io_rob_pendingPtr_value", 8),
    ("isFormer", "io_rob_pendingPtr_isFormer", 1),
)

_MMIO_WAKEUP_FIELDS = (
    ("valid", "io_mmioWakeup_valid", 1),
    ("bits_flag", "io_mmioWakeup_bits_flag", 1),
    ("bits_value", "io_mmioWakeup_bits_value", 7),
)

_NC_WAKEUP_FIELDS = (
    ("valid", "io_ncWakeup_valid", 1),
    ("bits_flag", "io_ncWakeup_bits_flag", 1),
    ("bits_value", "io_ncWakeup_bits_value", 7),
)

_UNCACHE_REQ_FIELDS = (
    ("valid", "io_uncache_req_valid", 1),
    ("bits_robIdx_flag", "io_uncache_req_bits_robIdx_flag", 1),
    ("bits_robIdx_value", "io_uncache_req_bits_robIdx_value", 8),
    ("bits_robIdx_isFormer", "io_uncache_req_bits_robIdx_isFormer", 1),
    ("bits_cmd", "io_uncache_req_bits_cmd", 5),
    ("bits_addr", "io_uncache_req_bits_addr", 48),
    ("bits_vaddr", "io_uncache_req_bits_vaddr", 50),
    ("bits_data", "io_uncache_req_bits_data", 64),
    ("bits_mask", "io_uncache_req_bits_mask", 8),
    ("bits_id", "io_uncache_req_bits_id", 7),
    ("bits_nc", "io_uncache_req_bits_nc", 1),
    ("bits_memBackTypeMM", "io_uncache_req_bits_memBackTypeMM", 1),
)

_UNCACHE_ID_RESP_FIELDS = (
    ("valid", "io_uncache_idResp_valid", 1),
    ("bits_mid", "io_uncache_idResp_bits_mid", 7),
    ("bits_sid", "io_uncache_idResp_bits_sid", 4),
)

_UNCACHE_RESP_FIELDS = (
    ("valid", "io_uncache_resp_valid", 1),
    ("bits_data", "io_uncache_resp_bits_data", 64),
    ("bits_id", "io_uncache_resp_bits_id", 4),
    ("bits_error", "io_uncache_resp_bits_error", 1),
    ("bits_nderr", "io_uncache_resp_bits_nderr", 1),
)

_ROLLBACK_FIELDS = (
    ("valid", "io_rollback_valid", 1),
    ("bits_ftqIdx_flag", "io_rollback_bits_ftqIdx_flag", 1),
    ("bits_ftqIdx_value", "io_rollback_bits_ftqIdx_value", 6),
    ("bits_ftqOffset", "io_rollback_bits_ftqOffset", 5),
    ("bits_isRVC", "io_rollback_bits_isRVC", 1),
    ("bits_level", "io_rollback_bits_level", 1),
    ("bits_robIdx_flag", "io_rollback_bits_robIdx_flag", 1),
    ("bits_robIdx_value", "io_rollback_bits_robIdx_value", 8),
    ("bits_robIdx_isFormer", "io_rollback_bits_robIdx_isFormer", 1),
)

_EXCEPTION_INFO_FIELDS = (
    ("valid", "io_exceptionInfo_valid", 1),
    ("bits_robIdx_flag", "io_exceptionInfo_bits_robIdx_flag", 1),
    ("bits_robIdx_value", "io_exceptionInfo_bits_robIdx_value", 8),
    ("bits_robIdx_isFormer", "io_exceptionInfo_bits_robIdx_isFormer", 1),
    ("bits_exceptionVec_23", "io_exceptionInfo_bits_exceptionVec_23", 1),
    ("bits_exceptionVec_21", "io_exceptionInfo_bits_exceptionVec_21", 1),
    ("bits_exceptionVec_19", "io_exceptionInfo_bits_exceptionVec_19", 1),
    ("bits_exceptionVec_15", "io_exceptionInfo_bits_exceptionVec_15", 1),
    ("bits_exceptionVec_13", "io_exceptionInfo_bits_exceptionVec_13", 1),
    ("bits_exceptionVec_7", "io_exceptionInfo_bits_exceptionVec_7", 1),
    ("bits_exceptionVec_6", "io_exceptionInfo_bits_exceptionVec_6", 1),
    ("bits_exceptionVec_5", "io_exceptionInfo_bits_exceptionVec_5", 1),
    ("bits_exceptionVec_4", "io_exceptionInfo_bits_exceptionVec_4", 1),
    ("bits_exceptionVec_3", "io_exceptionInfo_bits_exceptionVec_3", 1),
    ("bits_vaddr", "io_exceptionInfo_bits_vaddr", 64),
    ("bits_isHyper", "io_exceptionInfo_bits_isHyper", 1),
    ("bits_gpaddr", "io_exceptionInfo_bits_gpaddr", 64),
    ("bits_isForVSnonLeafPTE", "io_exceptionInfo_bits_isForVSnonLeafPTE", 1),
)


def _req_channel(index: int) -> ChannelSpec:
    prefix = f"io_req_{index}_"
    fields = tuple(
        (logical, prefix + suffix, width)
        for logical, suffix, width in _REQ_LANE_FIELDS
    )
    return _channel(f"req_{index}", "in", "ldu", fields)


def _bypass_channels(index: int) -> tuple[ChannelSpec, ChannelSpec, ChannelSpec]:
    prefix = f"io_bypass_{index}_"
    s0 = _channel(
        f"bypass_{index}_s0req",
        "in",
        "ldu_bypass",
        tuple((logical, prefix + suffix, width) for logical, suffix, width in _BYPASS_S0REQ_FIELDS),
    )
    s1 = _channel(
        f"bypass_{index}_s1resp",
        "out",
        "output_monitor",
        tuple((logical, prefix + suffix, width) for logical, suffix, width in _BYPASS_S1RESP_FIELDS),
    )
    s2 = _channel(
        f"bypass_{index}_s2resp",
        "out",
        "output_monitor",
        tuple((logical, prefix + suffix, width) for logical, suffix, width in _BYPASS_S2RESP_FIELDS),
    )
    return s0, s1, s2


def _build_channel_list() -> tuple[ChannelSpec, ...]:
    channels: list[ChannelSpec] = [
        _channel("clock", "in", "harness", (("clock", "clock", 1),)),
        _channel("reset", "in", "harness", (("reset", "reset", 1),)),
        _channel("redirect", "in", "ldu_redirect", _REDIRECT_FIELDS),
        _channel("rob_pending", "in", "rob", _ROB_PENDING_FIELDS),
        _channel("mmio_busy", "out", "output_monitor", (("mmio_busy", "io_rob_mmioBusy", 1),)),
    ]
    channels.extend(_req_channel(index) for index in range(3))
    channels.extend(
        [
            _channel("mmio_wakeup", "out", "output_monitor", _MMIO_WAKEUP_FIELDS),
            _channel("nc_wakeup", "out", "output_monitor", _NC_WAKEUP_FIELDS),
            _channel(
                "uncache_req_ready",
                "in",
                "uncache_agent",
                (("uncache_req_ready", "io_uncache_req_ready", 1),),
            ),
            _channel("uncache_req", "out", "output_monitor", _UNCACHE_REQ_FIELDS),
            _channel("uncache_id_resp", "in", "uncache_agent", _UNCACHE_ID_RESP_FIELDS),
            _channel("uncache_resp", "in", "uncache_agent", _UNCACHE_RESP_FIELDS),
        ]
    )
    for index in range(3):
        channels.extend(_bypass_channels(index))
    channels.extend(
        [
            _channel("rollback", "out", "output_monitor", _ROLLBACK_FIELDS),
            _channel("exception_info", "out", "output_monitor", _EXCEPTION_INFO_FIELDS),
        ]
    )
    return tuple(channels)


def _build_declared_ports(channel_list: tuple[ChannelSpec, ...]) -> Mapping[str, PortSpec]:
    declared: dict[str, PortSpec] = {}
    for spec in channel_list:
        for port, width in spec.ports.items():
            if port in declared:
                raise BundlePortError(
                    f"port {port!r} is mapped by both {declared[port].channel!r} and {spec.name!r}"
                )
            declared[port] = PortSpec(port=port, width=width, direction=spec.direction, channel=spec.name)
    return MappingProxyType(declared)


def _top_level_entry(spec: ChannelSpec) -> Any:
    if len(spec.schema) == 1 and next(iter(spec.schema)) == spec.name:
        return next(iter(spec.schema.values()))
    return dict(spec.schema)


_CHANNEL_LIST = _build_channel_list()
CHANNELS: Mapping[str, ChannelSpec] = MappingProxyType({spec.name: spec for spec in _CHANNEL_LIST})
DECLARED_PORTS: Mapping[str, PortSpec] = _build_declared_ports(_CHANNEL_LIST)
DUT_BUNDLE_SCHEMA: Mapping[str, Any] = MappingProxyType(
    {spec.name: _top_level_entry(spec) for spec in _CHANNEL_LIST}
)


def _leaf_path_map() -> Mapping[str, PortSpec]:
    result: dict[str, PortSpec] = {}
    for spec in _CHANNEL_LIST:
        scalar = len(spec.schema) == 1 and next(iter(spec.schema)) == spec.name
        for logical, field in spec.schema.items():
            path = spec.name if scalar else f"{spec.name}.{logical}"
            result[path] = DECLARED_PORTS[field.source]
    return MappingProxyType(result)


_LEAF_PATH_MAP = _leaf_path_map()


def _signal_width(signal: Any) -> int:
    width = int(signal.W())
    return 1 if width == 0 else width


def _exported_signals(dut: Any) -> dict[str, Any]:
    signals: dict[str, Any] = {}
    for name, value in vars(dut).items():
        if name.startswith("_"):
            continue
        if callable(getattr(value, "IsOutIO", None)) and callable(getattr(value, "W", None)):
            signals[name] = value
    return signals


def validate_dut_ports(dut: Any) -> None:
    """Check that the real DUT exports exactly the declared fields/directions/widths.

    Missing fields, unmapped exports, wrong widths and wrong directions are
    reported together; nothing is silently zero-padded or ignored.
    """

    actual = _exported_signals(dut)
    problems: list[str] = []
    missing = sorted(set(DECLARED_PORTS) - set(actual))
    extra = sorted(set(actual) - set(DECLARED_PORTS))
    if missing:
        problems.append(f"missing exported ports: {missing}")
    if extra:
        problems.append(f"unmapped exported ports: {extra}")
    for port, expected in DECLARED_PORTS.items():
        signal = actual.get(port)
        if signal is None:
            continue
        width = _signal_width(signal)
        if width != expected.width:
            problems.append(f"{port}: width expected {expected.width}, actual {width}")
        is_output = bool(signal.IsOutIO())
        expected_output = expected.direction == "out"
        if is_output != expected_output:
            actual_dir = "out" if is_output else "in"
            problems.append(f"{port}: direction expected {expected.direction}, actual {actual_dir}")
    if problems:
        raise BundlePortError(
            "DUT exported ports do not match the declared Bundle map: " + "; ".join(problems)
        )


def verify_bundle(bundle: Bundle) -> None:
    """Verify a bound Bundle against the declared leaf map and unique ownership."""

    expected_paths = set(_LEAF_PATH_MAP)
    seen_paths: set[str] = set()
    seen_ports: dict[str, str] = {}
    problems: list[str] = []
    prefix = BUNDLE_PATH + "."
    for path, signal in bundle.leaves():
        logical_path = path[len(prefix):] if path.startswith(prefix) else path
        expected = _LEAF_PATH_MAP.get(logical_path)
        if expected is None:
            problems.append(f"unexpected Bundle leaf {logical_path!r}")
            continue
        if logical_path in seen_paths:
            problems.append(f"duplicate Bundle leaf path {logical_path!r}")
        seen_paths.add(logical_path)
        previous = seen_ports.get(expected.port)
        if previous is not None:
            problems.append(
                f"port {expected.port!r} owned by both {previous!r} and {logical_path!r}"
            )
        seen_ports[expected.port] = logical_path
        width = _signal_width(signal)
        if width != expected.width:
            problems.append(f"{logical_path}: width expected {expected.width}, actual {width}")
        is_output = bool(signal.IsOutIO())
        if is_output != (expected.direction == "out"):
            actual_dir = "out" if is_output else "in"
            problems.append(f"{logical_path}: direction expected {expected.direction}, actual {actual_dir}")
    missing_paths = sorted(expected_paths - seen_paths)
    if missing_paths:
        problems.append(f"missing Bundle leaves: {missing_paths}")
    if problems:
        raise BundlePortError("Bound Bundle failed port/ownership verification: " + "; ".join(problems))


def bind_dut_bundle(dut: Any) -> Bundle:
    """Bind and verify the single Bundle view over the real exported DUT ports."""

    validate_dut_ports(dut)
    bundle = Bundle.bind(dut, DUT_BUNDLE_SCHEMA, path=BUNDLE_PATH)
    verify_bundle(bundle)
    return bundle


def channel_direction(channel: str) -> str:
    spec = CHANNELS.get(channel)
    if spec is None:
        raise BundlePortError(f"unknown DUT channel {channel!r}")
    return spec.direction


def channel_signals(bundle: Bundle, channel: str) -> tuple[Any, ...]:
    """Return the real signal leaves owned by one channel (for driver/monitor claims).

    A driver must claim exactly these leaves through Toffee's Execution claim
    mechanism; a second driver claiming the same leaf is rejected by Toffee and
    by :class:`PortOwnership`.
    """

    spec = CHANNELS.get(channel)
    if spec is None:
        raise BundlePortError(f"unknown DUT channel {channel!r}")
    node = bundle[channel]
    if isinstance(node, Bundle):
        leaves = tuple(signal for _, signal in node.leaves())
    else:
        leaves = (node,)
    if len(leaves) != len(spec.ports):
        raise BundlePortError(
            f"channel {channel!r} expected {len(spec.ports)} leaves, bound {len(leaves)}"
        )
    return leaves


class PortOwnership:
    """Unique ownership registry for DUT channels.

    Each channel (input driver or output monitor consumer) can be claimed by
    exactly one owner.  Re-claiming an owned channel, claiming an unknown
    channel, or releasing another owner's channel raises OwnershipConflict.
    """

    def __init__(self, channels: Mapping[str, ChannelSpec] | None = None) -> None:
        self._channels = CHANNELS if channels is None else MappingProxyType(dict(channels))
        self._owners: dict[str, str] = {}

    @property
    def channels(self) -> Mapping[str, ChannelSpec]:
        return self._channels

    def claim(self, owner: str, channel: str) -> ChannelSpec:
        if not isinstance(owner, str) or not owner.strip():
            raise OwnershipConflict("claim owner must be a non-empty string")
        spec = self._channels.get(channel)
        if spec is None:
            raise OwnershipConflict(
                f"unknown DUT channel {channel!r}; declared channels: {tuple(self._channels)}"
            )
        previous = self._owners.get(channel)
        if previous is not None:
            raise OwnershipConflict(
                f"channel {channel!r} is already claimed by {previous!r}; "
                f"duplicate claim by {owner!r} rejected (unique ownership)"
            )
        self._owners[channel] = owner
        return spec

    def release(self, owner: str, channel: str) -> None:
        previous = self._owners.get(channel)
        if previous is None:
            raise OwnershipConflict(
                f"channel {channel!r} is not claimed; cannot release for {owner!r}"
            )
        if previous != owner:
            raise OwnershipConflict(
                f"channel {channel!r} is owned by {previous!r}, not {owner!r}"
            )
        del self._owners[channel]

    def owner_of(self, channel: str) -> str | None:
        if channel not in self._channels:
            raise OwnershipConflict(f"unknown DUT channel {channel!r}")
        return self._owners.get(channel)

    def claims(self) -> Mapping[str, str]:
        return MappingProxyType(dict(self._owners))

    def unclaimed(self) -> tuple[str, ...]:
        return tuple(name for name in self._channels if name not in self._owners)

    def validate_complete(self) -> None:
        missing = self.unclaimed()
        if missing:
            raise OwnershipConflict(f"unclaimed DUT channels: {missing}")


# ---------------------------------------------------------------------------
# Environment driver, monitor, coverage registration and single Execution.
# ---------------------------------------------------------------------------

class LoadQueueUncacheInputDriver(SignalDriver):
    """Unique driver owning every DUT input channel except clock and reset.

    SignalDriver claims the underlying DUT signals on the active Execution;
    a second driver attempting to claim the same leaf is rejected by Toffee's
    Reactor.  Each send() drives one complete InputCycle (all unmentioned
    channels receive their explicit idle payload), waits for the requested
    number of rising edges and then returns the inputs to idle.
    """

    def __init__(self, bundle: Bundle) -> None:
        self.bundle = bundle
        signals: list[Any] = []
        for channel in INPUT_DRIVER_CHANNELS:
            signals.extend(channel_signals(bundle, channel))
        super().__init__(signals, name="loadqueueuncache_input_driver")

    @property
    def clock(self) -> Any:
        return self.bundle.clock

    @staticmethod
    def _is_scalar(channel: str) -> bool:
        spec = CHANNELS[channel]
        return len(spec.schema) == 1 and next(iter(spec.schema)) == channel

    def _idle_payload(self, channel: str) -> Any:
        if self._is_scalar(channel):
            return 0
        return {name: 0 for name in CHANNELS[channel].schema}

    def _normalise_payload(self, channel: str, raw: Any) -> Any:
        spec = CHANNELS[channel]
        if raw is None:
            return self._idle_payload(channel)
        if hasattr(raw, "as_channel"):
            raw = raw.as_channel()
        if self._is_scalar(channel):
            if isinstance(raw, bool) or not isinstance(raw, int):
                raise ValueError(
                    f"channel {channel!r} requires an integer value, got {raw!r}"
                )
            width = next(iter(spec.ports.values()))
            if raw < 0 or raw >= (1 << width):
                raise ValueError(
                    f"channel {channel!r} value {raw} does not fit width {width}"
                )
            return raw
        if not isinstance(raw, Mapping):
            raise TypeError(
                f"channel {channel!r} requires a mapping payload, got {type(raw).__name__}"
            )
        expected = tuple(spec.schema)
        missing = tuple(name for name in expected if name not in raw)
        extra = tuple(name for name in raw if name not in spec.schema)
        if missing or extra:
            raise ValueError(
                f"channel {channel!r} payload shape mismatch: missing={missing}, extra={extra}"
            )
        return dict(raw)

    def _drive_channel(self, channel: str, payload: Any) -> None:
        node = self.bundle[channel]
        if self._is_scalar(channel):
            node.value = int(payload)
        else:
            node.drive(payload)

    async def send(self, cycle: InputCycle) -> Any:
        if not isinstance(cycle, InputCycle):
            raise TypeError(f"send expects InputCycle, got {type(cycle).__name__}")
        self._claim()
        payloads = {
            channel: self._normalise_payload(channel, cycle.payload_for(channel))
            for channel in INPUT_DRIVER_CHANNELS
        }
        for channel, payload in payloads.items():
            self._drive_channel(channel, payload)
        try:
            return await ClockCycles(self.clock, cycle.cycles)
        finally:
            for channel in INPUT_DRIVER_CHANNELS:
                self._drive_channel(channel, self._idle_payload(channel))


class AllChannelSamplingMonitor(SamplingMonitor):
    """Capture an immutable all-channel Bundle snapshot on every rising edge."""

    def __init__(self, bundle: Bundle, *, capacity: int = 256) -> None:
        self.bundle = bundle
        super().__init__(
            RisingEdge(bundle.clock),
            capture=lambda event: bundle.sample(),
            delivery="lossless",
            capacity=capacity,
        )


def _bind_signal_coverage(bundle: Bundle, clock: Any) -> tuple[Any, ...]:
    """Bind the seven direct signal groups to one shared Execution coverage list.

    The coverage sampling trigger must name the Execution backend's own XClock
    object (identity-checked by Toffee's coverage collector), not the Bundle's
    clock-pin view; the sampled fields still come from the real Bundle pins.
    """

    import coverage as coverage_model

    specs = (
        (
            coverage_model.REQ_SIGNAL_GROUP,
            "loadqueueuncache.req_signals",
            {
                "req0_valid": bundle.req_0.valid,
                "req1_valid": bundle.req_1.valid,
                "req2_valid": bundle.req_2.valid,
                "req0_nc": bundle.req_0.bits_nc,
                "req0_mmio": bundle.req_0.bits_mmio,
                "req1_nc": bundle.req_1.bits_nc,
                "req1_mmio": bundle.req_1.bits_mmio,
                "req2_nc": bundle.req_2.bits_nc,
                "req2_mmio": bundle.req_2.bits_mmio,
                "req0_need_rep": bundle.req_0.bits_rep_info_need_rep,
                "req0_cause_0": bundle.req_0.bits_rep_info_cause_0,
                "req0_rob_flag": bundle.req_0.bits_uop_robIdx_flag,
                "req0_rob_isFormer": bundle.req_0.bits_uop_robIdx_isFormer,
                "redirect_valid": bundle.redirect.valid,
                "redirect_level": bundle.redirect.bits_level,
            },
        ),
        (
            coverage_model.UNCACHE_REQ_SIGNAL_GROUP,
            "loadqueueuncache.uncache_req_signals",
            {
                "valid": bundle.uncache_req.valid,
                "ready": bundle.uncache_req_ready,
                "bits_nc": bundle.uncache_req.bits_nc,
                "bits_memBackTypeMM": bundle.uncache_req.bits_memBackTypeMM,
                "bits_robIdx_flag": bundle.uncache_req.bits_robIdx_flag,
                "bits_robIdx_isFormer": bundle.uncache_req.bits_robIdx_isFormer,
                "bits_id": bundle.uncache_req.bits_id,
            },
        ),
        (
            coverage_model.WAKEUP_SIGNAL_GROUP,
            "loadqueueuncache.wakeup_signals",
            {
                "mmio_valid": bundle.mmio_wakeup.valid,
                "nc_valid": bundle.nc_wakeup.valid,
                "mmio_flag": bundle.mmio_wakeup.bits_flag,
                "nc_flag": bundle.nc_wakeup.bits_flag,
            },
        ),
        (
            coverage_model.BYPASS_SIGNAL_GROUP,
            "loadqueueuncache.bypass_signals",
            {
                "bypass0_s0_valid": bundle.bypass_0_s0req.valid,
                "bypass1_s0_valid": bundle.bypass_1_s0req.valid,
                "bypass2_s0_valid": bundle.bypass_2_s0req.valid,
                "bypass0_s1_valid": bundle.bypass_0_s1resp.valid,
                "bypass1_s1_valid": bundle.bypass_1_s1resp.valid,
                "bypass2_s1_valid": bundle.bypass_2_s1resp.valid,
                "bypass0_s2_valid": bundle.bypass_0_s2resp.valid,
                "bypass1_s2_valid": bundle.bypass_1_s2resp.valid,
                "bypass2_s2_valid": bundle.bypass_2_s2resp.valid,
                "bypass0_s2_nderr": bundle.bypass_0_s2resp.bits_nderr,
                "bypass0_s2_derr": bundle.bypass_0_s2resp.bits_derr,
                "bypass0_s0_isNCReplay": bundle.bypass_0_s0req.bits_isNCReplay,
                "bypass0_s0_isMMIOReplay": bundle.bypass_0_s0req.bits_isMMIOReplay,
            },
        ),
        (
            coverage_model.ROLLBACK_SIGNAL_GROUP,
            "loadqueueuncache.rollback_signals",
            {
                "valid": bundle.rollback.valid,
                "ftqIdx_flag": bundle.rollback.bits_ftqIdx_flag,
                "isRVC": bundle.rollback.bits_isRVC,
                "level": bundle.rollback.bits_level,
                "robIdx_flag": bundle.rollback.bits_robIdx_flag,
                "robIdx_isFormer": bundle.rollback.bits_robIdx_isFormer,
            },
        ),
        (
            coverage_model.EXCEPTION_SIGNAL_GROUP,
            "loadqueueuncache.exception_signals",
            {
                "valid": bundle.exception_info.valid,
                "isHyper": bundle.exception_info.bits_isHyper,
                "isForVSnonLeafPTE": bundle.exception_info.bits_isForVSnonLeafPTE,
                "robIdx_flag": bundle.exception_info.bits_robIdx_flag,
                "robIdx_isFormer": bundle.exception_info.bits_robIdx_isFormer,
                "vec3": bundle.exception_info.bits_exceptionVec_3,
                "vec4": bundle.exception_info.bits_exceptionVec_4,
                "vec5": bundle.exception_info.bits_exceptionVec_5,
                "vec6": bundle.exception_info.bits_exceptionVec_6,
                "vec7": bundle.exception_info.bits_exceptionVec_7,
                "vec13": bundle.exception_info.bits_exceptionVec_13,
                "vec15": bundle.exception_info.bits_exceptionVec_15,
                "vec19": bundle.exception_info.bits_exceptionVec_19,
                "vec21": bundle.exception_info.bits_exceptionVec_21,
                "vec23": bundle.exception_info.bits_exceptionVec_23,
            },
        ),
        (
            coverage_model.IDLE_SIGNAL_GROUP,
            "loadqueueuncache.idle_signals",
            {
                "mmioBusy": bundle.mmio_busy,
                "uncache_req_valid": bundle.uncache_req.valid,
                "rollback_valid": bundle.rollback.valid,
                "exceptionInfo_valid": bundle.exception_info.valid,
            },
        ),
    )
    groups: list[Any] = []
    for group_def, name, fields in specs:
        group = group_def.instantiate(name)
        group.bind(trigger=RisingEdge(clock), fields=fields, strategy="auto")
        groups.append(group)
    return tuple(groups)


def _instantiate_transaction_coverage() -> Mapping[str, Any]:
    """Instantiate the behavior-family transaction groups for monitor sampling."""

    import coverage as coverage_model

    groups = {
        "loadqueueuncache.sort_filter": coverage_model.SORT_FILTER_GROUP,
        "loadqueueuncache.alloc_capacity": coverage_model.ALLOC_CAPACITY_GROUP,
        "loadqueueuncache.rollback": coverage_model.ROLLBACK_GROUP,
        "loadqueueuncache.arb_pipe": coverage_model.ARB_PIPE_GROUP,
        "loadqueueuncache.resp_route": coverage_model.RESP_ROUTE_GROUP,
        "loadqueueuncache.wake_bypass": coverage_model.WAKE_BYPASS_GROUP,
        "loadqueueuncache.exception_info": coverage_model.EXCEPTION_INFO_GROUP,
        "loadqueueuncache.reset_flush": coverage_model.RESET_FLUSH_GROUP,
        "loadqueueuncache.idle_observability": coverage_model.IDLE_OBSERVABILITY_GROUP,
        "loadqueueuncache.observability": coverage_model.OBSERVABILITY_GROUP,
    }
    return MappingProxyType(
        {
            name: coverage_model.instantiate_transaction_group(group_def, name)
            for name, group_def in groups.items()
        }
    )


class LoadQueueUncacheEnv:
    """Single-Execution transaction environment for LoadQueueUncache.

    The environment binds the real exported ports through one Bundle, claims
    every channel exactly once, registers the input driver, all-channel
    sampling monitor and direct signal coverage groups with one Execution, and
    exposes apply()/observe_cycles()/finish() transaction methods.  It never
    advances the DUT outside Execution and finish() never resets, flushes or
    synthesizes missing responses.
    """

    def __init__(self, dut: Any, backend: Any) -> None:
        self.dut = dut
        self.backend = backend
        self.bundle = bind_dut_bundle(dut)
        self.ownership = PortOwnership()
        self.ownership.claim("backend.clock", "clock")
        self.ownership.claim("env.reset", "reset")
        for channel in INPUT_DRIVER_CHANNELS:
            self.ownership.claim("env.driver", channel)
        for channel in OUTPUT_MONITOR_CHANNELS:
            self.ownership.claim("env.monitor", channel)
        self.ownership.validate_complete()
        self.driver = LoadQueueUncacheInputDriver(self.bundle)
        self.monitor = AllChannelSamplingMonitor(self.bundle)
        self.checker = ProtocolChecker()
        self.oracle = IndependentOracle()
        self._offered_counter = 0
        self._rob_pending: RobPendingPayload | None = None
        self.signal_coverage_groups = _bind_signal_coverage(self.bundle, backend.clock)
        self.transaction_coverage_groups = _instantiate_transaction_coverage()
        self._coverage_sampler = TransactionCoverageSampler(
            self.transaction_coverage_groups
        )
        self.execution = Execution(
            backend,
            drivers=[self.driver],
            monitors=[self.monitor],
            coverage=list(self.signal_coverage_groups),
        )
        self._entered = False
        self._snapshots = 0
        self._last_snapshot: CycleSnapshot | None = None

    async def __aenter__(self) -> "LoadQueueUncacheEnv":
        if self._entered:
            raise RuntimeError("LoadQueueUncacheEnv cannot be entered twice")
        await self.execution.__aenter__()
        self._entered = True
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        try:
            await self.execution.__aexit__(exc_type, exc, traceback)
        finally:
            self._entered = False

    def _require_entered(self) -> None:
        if not self._entered:
            raise RuntimeError("LoadQueueUncacheEnv is not entered; use async with env")

    def _consume_transfer(self, transfer: Any) -> CycleSnapshot:
        snapshot = CycleSnapshot(
            tick=transfer.event.tick,
            event=transfer.event,
            values=transfer.value,
        )
        self.checker.observe(snapshot.tick, snapshot.as_dict())
        self._coverage_sampler.observe(snapshot, self.checker)
        self._snapshots += 1
        self._last_snapshot = snapshot
        return snapshot

    async def apply(self, cycle: InputCycle | None = None) -> tuple[CycleSnapshot, ...]:
        """Drive one InputCycle and consume the matching same-edge snapshot(s)."""
        self._require_entered()
        if cycle is None:
            cycle = InputCycle()
        await self.driver.send(cycle)
        snapshots = []
        for _ in range(cycle.cycles):
            transfer = await self.monitor.recv()
            snapshots.append(self._consume_transfer(transfer))
        return tuple(snapshots)

    async def observe_cycles(self, cycles: int) -> tuple[CycleSnapshot, ...]:
        """Advance idle input for N rising edges and consume their snapshots."""
        self._require_entered()
        if not isinstance(cycles, int) or isinstance(cycles, bool) or cycles < 0:
            raise ValueError("cycles must be a non-negative integer")
        if cycles == 0:
            return ()
        await ClockCycles(self.bundle.clock, cycles)
        snapshots = []
        for _ in range(cycles):
            transfer = await self.monitor.recv()
            snapshots.append(self._consume_transfer(transfer))
        return tuple(snapshots)

    async def reset(
        self, active_cycles: int = 4, release_cycles: int = 2
    ) -> tuple[CycleSnapshot, ...]:
        """Drive the reset pin through Execution timing; never called by finish()."""
        self._require_entered()
        if (
            not isinstance(active_cycles, int)
            or isinstance(active_cycles, bool)
            or active_cycles < 1
        ):
            raise ValueError("active_cycles must be a positive integer")
        if (
            not isinstance(release_cycles, int)
            or isinstance(release_cycles, bool)
            or release_cycles < 0
        ):
            raise ValueError("release_cycles must be a non-negative integer")
        self.bundle.reset.value = 1
        await ClockCycles(self.bundle.clock, active_cycles)
        self.bundle.reset.value = 0
        if release_cycles:
            await ClockCycles(self.bundle.clock, release_cycles)
        snapshots = []
        for _ in range(active_cycles + release_cycles):
            transfer = await self.monitor.recv()
            snapshots.append(self._consume_transfer(transfer))
        return tuple(snapshots)

    async def finish(
        self, *, timeout_cycles: int = 20, observe_cycles: int = 0
    ) -> dict[str, Any]:
        """Settle and report obligations; no reset, flush or synthetic response."""
        self._require_entered()
        if (
            not isinstance(timeout_cycles, int)
            or isinstance(timeout_cycles, bool)
            or timeout_cycles <= 0
        ):
            raise ValueError("timeout_cycles must be a positive integer")
        if (
            not isinstance(observe_cycles, int)
            or isinstance(observe_cycles, bool)
            or observe_cycles < 0
        ):
            raise ValueError("observe_cycles must be a non-negative integer")
        try:
            self.checker.ledger.assert_settled()
        except Exception as error:
            raise CheckerIncompleteError(str(error)) from error
        if observe_cycles:
            await self.observe_cycles(observe_cycles)
        try:
            self.checker.ledger.assert_settled()
        except Exception as error:
            raise CheckerIncompleteError(str(error)) from error
        if self.checker.unexpected_events:
            raise ProtocolViolation(
                "unexpected DUT output events observed: "
                + repr(self.checker.unexpected_events)
            )
        status = self.checker.status()
        status.update(
            {
                "snapshots": self._snapshots,
                "timeout_cycles": timeout_cycles,
                "observe_cycles": observe_cycles,
                "last_tick": self._last_snapshot.tick if self._last_snapshot is not None else -1,
            }
        )
        return status

    @property
    def last_snapshot(self) -> CycleSnapshot | None:
        return self._last_snapshot

    def check(self, expected: Any, actual: Any, *, context: Any = None) -> None:
        self.checker.check(expected, actual, context=context)

    # ------------------------------------------------------------------
    # Stable transaction API (stage 9): request launch/offer, acceptance,
    # response, consumption and completion are explicit separate steps.
    # Tests call these methods only; no physical pin access or extra Step.
    # ------------------------------------------------------------------

    @staticmethod
    def minimal_request(**kwargs: Any) -> ReqLanePayload:
        """Construct one validated minimal legal request (see make_minimal_request)."""
        return make_minimal_request(**kwargs)

    @staticmethod
    def minimal_redirect(**kwargs: Any) -> RedirectPayload:
        return make_minimal_redirect(**kwargs)

    @staticmethod
    def rob_pending(**kwargs: Any) -> RobPendingPayload:
        return make_rob_pending(**kwargs)

    def set_rob_pending(
        self, flag: int = 0, value: int = 0, is_former: int = 0
    ) -> RobPendingPayload:
        """Persist the ROB pendingPtr permit driven on subsequent API cycles."""
        self._rob_pending = make_rob_pending(flag=flag, value=value, is_former=is_former)
        return self._rob_pending

    def clear_rob_pending(self) -> None:
        self._rob_pending = None

    def _resolved_rob_pending(self, rob_pending: Any) -> RobPendingPayload | None:
        if rob_pending is None:
            return self._rob_pending
        return parse_rob_pending(rob_pending)

    def _control_cycle(self, *, rob_pending: Any = None, **overrides: Any) -> InputCycle:
        kwargs: dict[str, Any] = {
            "rob_pending": self._resolved_rob_pending(rob_pending),
            "uncache_req_ready": 0,
        }
        kwargs.update(overrides)
        return InputCycle(**kwargs)

    async def advance(
        self,
        *,
        uncache_req_ready: int = 0,
        rob_pending: Any = None,
        cycles: int = 1,
    ) -> tuple[CycleSnapshot, ...]:
        """Advance idle inputs with explicit control for bounded observation."""
        self._require_entered()
        if isinstance(cycles, bool) or not isinstance(cycles, int) or cycles < 1:
            raise ValueError("cycles must be a positive integer")
        if isinstance(uncache_req_ready, bool) or uncache_req_ready not in (0, 1):
            raise ValueError("uncache_req_ready must be 0 or 1")
        cycle = self._control_cycle(
            uncache_req_ready=uncache_req_ready,
            rob_pending=rob_pending,
            cycles=cycles,
        )
        return await self.apply(cycle)

    async def offer_requests(
        self,
        requests: Any,
        *,
        start_lane: int = 0,
        redirect: Any = None,
        rob_pending: Any = None,
        uncache_req_ready: int = 0,
    ) -> tuple[OfferedRequest, ...]:
        """Launch/offer 1..3 request lanes on one input cycle.

        This only records the offered obligation and drives the request input
        edge.  Acceptance is a separate observation of the uncache_req
        valid&&ready handshake in accept_request().
        """
        self._require_entered()
        if isinstance(requests, (ReqLanePayload, Mapping)):
            request_list = [requests]
        else:
            request_list = list(requests)
        if not 1 <= len(request_list) <= 3:
            raise TransactionValidationError("offer_requests requires 1..3 request lanes")
        if (
            isinstance(start_lane, bool)
            or not isinstance(start_lane, int)
            or start_lane < 0
            or start_lane + len(request_list) > 3
        ):
            raise TransactionValidationError(
                f"invalid start_lane {start_lane!r} for {len(request_list)} request lanes"
            )
        if isinstance(uncache_req_ready, bool) or uncache_req_ready not in (0, 1):
            raise TransactionValidationError("uncache_req_ready must be 0 or 1")
        parsed = [parse_req_lane(request) for request in request_list]
        redir = parse_redirect(redirect) if redirect is not None else None
        for req in parsed:
            decision = self.oracle.classify(req, redirect=redir)
            if not decision.admitted:
                raise TransactionValidationError(
                    f"request is outside the active legal admitted domain: "
                    f"{decision.reason} ({decision.detail})"
                )
        offered_meta: list[tuple[int, int, ReqLanePayload]] = []
        for offset, req in enumerate(parsed):
            lane = start_lane + offset
            self._offered_counter += 1
            uid = self._offered_counter
            self.checker.register_offer(uid, lane, req, offered_tick=-1)
            offered_meta.append((uid, lane, req))
        cycle_fields = {
            f"req_{start_lane + offset}": req for offset, req in enumerate(parsed)
        }
        cycle = self._control_cycle(
            redirect=redir,
            rob_pending=rob_pending,
            uncache_req_ready=uncache_req_ready,
            **cycle_fields,
        )
        snapshots = await self.apply(cycle)
        tick = snapshots[0].tick if snapshots else -1
        result: list[OfferedRequest] = []
        for uid, lane, req in offered_meta:
            self.checker.set_offered_tick(uid, tick)
            result.append(
                OfferedRequest(uid=uid, lane=lane, request=req, offered_tick=tick)
            )
        return tuple(result)

    async def offer_request(
        self,
        request: Any,
        *,
        lane: int = 0,
        redirect: Any = None,
        rob_pending: Any = None,
        uncache_req_ready: int = 0,
    ) -> OfferedRequest:
        tickets = await self.offer_requests(
            [request],
            start_lane=lane,
            redirect=redirect,
            rob_pending=rob_pending,
            uncache_req_ready=uncache_req_ready,
        )
        return tickets[0]

    async def accept_request(
        self,
        uid: int | None = None,
        *,
        timeout_cycles: int = 20,
        rob_pending: Any = None,
        uncache_req_ready: int = 1,
    ) -> AcceptedRequest:
        """Observe the uncache_req valid&&ready handshake for an offered request."""
        self._require_entered()
        if (
            isinstance(timeout_cycles, bool)
            or not isinstance(timeout_cycles, int)
            or timeout_cycles < 1
        ):
            raise ValueError("timeout_cycles must be a positive integer")
        if uid is None:
            pending = [
                lifecycle
                for lifecycle in self.checker.requests.values()
                if lifecycle.state == "offered"
            ]
            if len(pending) != 1:
                raise ObligationError(
                    f"accept_request needs an explicit uid when {len(pending)} "
                    "offered requests exist"
                )
            lifecycle = pending[0]
        else:
            lifecycle = self.checker.requests.get(uid)
            if lifecycle is None:
                raise ObligationError(f"unknown request uid {uid!r}")

        def _result() -> AcceptedRequest:
            return AcceptedRequest(
                uid=lifecycle.uid,
                lane=lifecycle.lane,
                mid=int(lifecycle.mid),
                tick=int(lifecycle.accepted_tick),
                request=lifecycle.request,
                payload=dict(lifecycle.accepted_payload or {}),
            )

        if (
            lifecycle.state in ("accepted", "responded", "consumed", "completed")
            and lifecycle.accepted_tick is not None
        ):
            return _result()
        if lifecycle.state != "offered":
            raise ObligationError(
                f"request uid {uid!r} cannot be accepted from state {lifecycle.state!r}"
            )
        for _ in range(timeout_cycles):
            await self.advance(
                uncache_req_ready=uncache_req_ready, rob_pending=rob_pending
            )
            if lifecycle.state == "accepted":
                return _result()
        raise AcceptanceTimeout(
            f"uid {lifecycle.uid!r} was not accepted within {timeout_cycles} cycles; "
            f"state={lifecycle.state!r}"
        )

    async def bind_sid(self, mid: int, sid: int) -> AgentBinding:
        """Drive one idResp input binding the accepted request mid to sid."""
        self._require_entered()
        self.checker.agent.validate_bind(mid, sid)
        if mid > AgentLedger.LEGAL_MID_MAX:
            raise AgentLedgerError(
                f"mid {mid} is outside the legal entry range 0..15; "
                "use a controlled out-of-range scenario helper instead"
            )
        lifecycle = None
        for candidate in self.checker.requests.values():
            if candidate.mid == mid and candidate.state == "accepted":
                lifecycle = candidate
                break
        if lifecycle is None:
            raise ObligationError(
                f"no accepted request is awaiting idResp for mid {mid}"
            )
        cycle = self._control_cycle(
            uncache_id_resp=UncacheIdRespPayload(valid=1, bits_mid=mid, bits_sid=sid)
        )
        await self.apply(cycle)
        binding = self.checker.agent.binding_for_mid(mid)
        if binding is None:
            raise AgentLedgerError(
                f"idResp for mid {mid} was driven but no binding was recorded"
            )
        return binding

    async def return_response(
        self,
        sid: int,
        data: int,
        error: int = 0,
        nderr: int = 0,
    ) -> tuple[AgentBinding, ...]:
        """Drive one uncache resp input routed by sid to bound entries."""
        self._require_entered()
        self.checker.agent.validate_response(sid, data, error, nderr)
        targets = self.checker.agent.bindings_for_sid(sid)
        if not targets:
            raise ObligationError(f"no active idResp binding for sid {sid}")
        cycle = self._control_cycle(
            uncache_resp=UncacheRespPayload(
                valid=1,
                bits_data=data,
                bits_id=sid,
                bits_error=error,
                bits_nderr=nderr,
            )
        )
        await self.apply(cycle)
        updated = self.checker.agent.bindings_for_sid(sid)
        if not updated or any(
            binding.responded_tick is None for binding in updated
        ):
            raise AgentLedgerError(
                f"resp for sid {sid} was driven but the response was not recorded"
            )
        return updated

    def _first_wakeup_event(
        self, kind: str, start_tick: int
    ) -> dict[str, Any] | None:
        for event in self.checker.events:
            if (
                event.get("kind") == f"{kind}_wakeup"
                and event.get("tick", -1) >= start_tick
            ):
                return event
        return None

    async def await_wakeup(
        self,
        uid: int,
        *,
        kind: str | None = None,
        timeout_cycles: int = 20,
    ) -> WakeupEvent:
        """Wait for the first valid wakeup of the request's type and check identity."""
        self._require_entered()
        if (
            isinstance(timeout_cycles, bool)
            or not isinstance(timeout_cycles, int)
            or timeout_cycles < 1
        ):
            raise ValueError("timeout_cycles must be a positive integer")
        lifecycle = self.checker.requests.get(uid)
        if lifecycle is None:
            raise ObligationError(f"unknown request uid {uid!r}")
        if lifecycle.responded_tick is None:
            raise ObligationError(
                f"uid {uid!r} has no returned response yet; state={lifecycle.state!r}"
            )
        expected_kind = "mmio" if lifecycle.request.bits_mmio else "nc"
        if kind is not None and kind != expected_kind:
            raise TransactionValidationError(
                f"wakeup kind {kind!r} does not match request type {expected_kind!r}"
            )
        start_tick = lifecycle.responded_tick

        def _resolve(event: dict[str, Any]) -> WakeupEvent:
            if event.get("uid") != uid:
                raise ProtocolViolation(
                    f"first {expected_kind} wakeup after tick {start_tick} did not "
                    f"match uid {uid!r}: {event!r}"
                )
            if lifecycle.wakeup_tick is None:
                lifecycle.wakeup_tick = event["tick"]
            return WakeupEvent(
                uid=uid,
                kind=expected_kind,
                tick=event["tick"],
                flag=event["flag"],
                value=event["value"],
            )

        event = self._first_wakeup_event(expected_kind, start_tick)
        if event is not None:
            return _resolve(event)
        for _ in range(timeout_cycles):
            await self.advance()
            event = self._first_wakeup_event(expected_kind, start_tick)
            if event is not None:
                return _resolve(event)
        raise WakeupTimeout(
            f"uid {uid!r} produced no {expected_kind} wakeup within "
            f"{timeout_cycles} cycles after tick {start_tick}"
        )

    async def consume(
        self,
        uid: int,
        *,
        lane: int = 0,
        timeout_cycles: int = 20,
        require_wakeup: bool = True,
    ) -> BypassOutcome:
        """Drive bypass s0Req and observe/compare s1 paddr and s2 data/error."""
        self._require_entered()
        if (
            isinstance(timeout_cycles, bool)
            or not isinstance(timeout_cycles, int)
            or timeout_cycles < 1
        ):
            raise ValueError("timeout_cycles must be a positive integer")
        if isinstance(lane, bool) or not isinstance(lane, int) or lane not in (0, 1, 2):
            raise TransactionValidationError(f"bypass lane must be 0..2, got {lane!r}")
        lifecycle = self.checker.requests.get(uid)
        if lifecycle is None:
            raise ObligationError(f"unknown request uid {uid!r}")
        if lifecycle.state != "responded":
            raise ObligationError(
                f"uid {uid!r} must be in responded state before bypass consume; "
                f"state={lifecycle.state!r}"
            )
        if require_wakeup and lifecycle.wakeup_tick is None:
            raise ObligationError(
                f"uid {uid!r} wakeup was not observed before bypass consume"
            )
        if lifecycle.mid is None:
            raise ObligationError(f"uid {uid!r} has no accepted mid")
        binding = self.checker.agent.binding_for_mid(lifecycle.mid)
        if binding is None or binding.data is None:
            raise ObligationError(
                f"no returned response data for mid {lifecycle.mid}"
            )
        self.checker.register_bypass(
            uid,
            lane,
            lifecycle.request,
            data=binding.data,
            error=binding.error,
            nderr=binding.nderr,
        )
        s0 = BypassS0ReqPayload(
            valid=1,
            bits_lqIdx_flag=lifecycle.request.bits_uop_lqIdx_flag,
            bits_lqIdx_value=lifecycle.request.bits_uop_lqIdx_value,
            bits_isNCReplay=lifecycle.request.bits_nc,
            bits_isMMIOReplay=lifecycle.request.bits_mmio,
        )
        cycle = self._control_cycle(**{f"bypass_{lane}_s0req": s0})
        await self.apply(cycle)
        for _ in range(timeout_cycles):
            if lifecycle.consumed_tick is not None:
                break
            await self.advance()
        if lifecycle.consumed_tick is None:
            self.checker.finish_bypass(lane)
            raise BypassTimeout(
                f"uid {uid!r} lane {lane} produced no bypass s2 response "
                f"within {timeout_cycles} cycles"
            )
        pending = self.checker.finish_bypass(lane)
        return BypassOutcome(
            uid=uid,
            lane=lane,
            s0_tick=pending["s0_tick"],
            s1_tick=pending["s1_tick"],
            s2_tick=pending["s2_tick"],
            paddr=pending["paddr"],
            data=pending["data"],
            nderr=pending["nderr"],
            derr=pending["derr"],
        )

    async def complete(
        self, uid: int, *, timeout_cycles: int = 20
    ) -> CompletionRecord:
        """Close the consumed transaction after its exceptionInfo event."""
        self._require_entered()
        if (
            isinstance(timeout_cycles, bool)
            or not isinstance(timeout_cycles, int)
            or timeout_cycles < 1
        ):
            raise ValueError("timeout_cycles must be a positive integer")
        lifecycle = self.checker.requests.get(uid)
        if lifecycle is None:
            raise ObligationError(f"unknown request uid {uid!r}")
        if lifecycle.state == "completed":
            return CompletionRecord(
                uid=uid,
                tick=int(lifecycle.completed_tick),
                mid=lifecycle.mid,
                consumed_tick=lifecycle.consumed_tick,
                exception_tick=lifecycle.exception_tick,
            )
        if lifecycle.state != "consumed":
            raise ObligationError(
                f"uid {uid!r} must be consumed before complete; state={lifecycle.state!r}"
            )
        for _ in range(timeout_cycles):
            if lifecycle.exception_tick is not None:
                break
            await self.advance()
        if lifecycle.exception_tick is None:
            raise CompletionTimeout(
                f"uid {uid!r} produced no exceptionInfo event within "
                f"{timeout_cycles} cycles after consumption"
            )
        self.checker.ledger.complete(uid)
        lifecycle.state = "completed"
        lifecycle.completed_tick = lifecycle.exception_tick
        if lifecycle.mid is not None:
            self.checker.agent.release_mid(
                lifecycle.mid, tick=lifecycle.completed_tick
            )
        return CompletionRecord(
            uid=uid,
            tick=int(lifecycle.completed_tick),
            mid=lifecycle.mid,
            consumed_tick=lifecycle.consumed_tick,
            exception_tick=lifecycle.exception_tick,
        )
