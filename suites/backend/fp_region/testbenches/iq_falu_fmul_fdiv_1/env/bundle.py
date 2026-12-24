"""Channel-to-port Bundle layout for the real IssueQueueFaluFmulFdiv_1 DUT.

This module is the single mapping between the DUT's real exported ports and the
transaction channels used by the environment.  It has four jobs:

* declare every channel field with its expected direction and width, using the
  port names of the real generated wrapper (``dut/IssueQueueFaluFmulFdiv_1``);
* bind Toffee ``Bundle`` objects to those real ``XData`` leaves so drivers and
  monitors read and write immutable snapshots instead of scattering pin strings;
* prove at build time that no exported port is missing, no port is claimed by
  two channels (repeated drive/claim conflict), and every declared width and
  direction matches the generated port; and
* record who owns each channel (upstream driver, harness or output monitor).

Missing fields, width/direction mismatches and duplicate claims raise instead of
silently zero-filling.  ``build_bundles`` never writes a pin; ownership only
records which component may drive or sample the channel.

Evidence scope: this is structural contract checking against the frozen wrapper
(``dut/IssueQueueFaluFmulFdiv_1/__init__.py``), not a functional DUT result.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterator, Mapping

from toffee import Bundle, Field

from suites.backend.fp_region.testbenches.shared.env.native import lazy_xspcomm as _ucv_load_xspcomm
xsp = _ucv_load_xspcomm('iq_falu_fmul_fdiv_1')

DUT = "IssueQueueFaluFmulFdiv_1"
VARIANT = "FltRegionModule/fp_region/iq_falu_fmul_fdiv_1"
RTL_BASELINE = "a0c2a26cb"

IN_DIRECTION = int(xsp.XData.In)
OUT_DIRECTION = int(xsp.XData.Out)

DRIVER = "driver"
MONITOR = "monitor"
HARNESS = "harness"


class BundleContractError(ValueError):
    """Base error for a bundle contract violation against the real DUT."""


class MissingPortError(BundleContractError):
    """A declared field has no matching exported port on the DUT."""


class DirectionMismatchError(BundleContractError):
    """A channel declares a direction that does not match the real port."""


class WidthMismatchError(BundleContractError):
    """A declared field width does not match the exported port width."""


class DuplicateClaimError(BundleContractError):
    """The same physical port is claimed by more than one channel or field."""


class UnclaimedPortError(BundleContractError):
    """An exported DUT port is not mapped by any channel (silent gap)."""


@dataclass(frozen=True)
class PortSpec:
    """One leaf: real port name plus the width the design requires."""

    port: str
    width: int


@dataclass(frozen=True)
class ChannelSpec:
    """A transaction channel bound to a group of real ports."""

    name: str
    role: str
    direction: str
    tree: Mapping[str, Any]


def _p(port: str, width: int) -> PortSpec:
    return PortSpec(port=port, width=width)


def _enq_tree(channel: int) -> dict[str, Any]:
    base = f"in_enq_{channel}"
    return {
        "valid": _p(f"{base}_valid", 1),
        "bits": {
            "fuType": _p(f"{base}_bits_fuType", 32),
            "opcode": _p(f"{base}_bits_opcode", 12),
            "src12Rev": _p(f"{base}_bits_src12Rev", 1),
            "srcType_0": _p(f"{base}_bits_srcType_0", 4),
            "srcType_1": _p(f"{base}_bits_srcType_1", 4),
            "srcType_2": _p(f"{base}_bits_srcType_2", 4),
            "uopIdx": _p(f"{base}_bits_uopIdx", 3),
            "lastUop": _p(f"{base}_bits_lastUop", 1),
            "fpWen": _p(f"{base}_bits_fpWen", 1),
            "frm": _p(f"{base}_bits_frm", 3),
            "fflagsWen": _p(f"{base}_bits_fflagsWen", 1),
            "latency": _p(f"{base}_bits_latency", 3),
            "robIdx": {
                "flag": _p(f"{base}_bits_robIdx_flag", 1),
                "value": _p(f"{base}_bits_robIdx_value", 8),
                "isFormer": _p(f"{base}_bits_robIdx_isFormer", 1),
            },
            "chanelIdx": _p(f"{base}_bits_chanelIdx", 3),
            "psrc_0": _p(f"{base}_bits_psrc_0", 8),
            "psrc_1": _p(f"{base}_bits_psrc_1", 8),
            "psrc_2": _p(f"{base}_bits_psrc_2", 8),
            "pdest": _p(f"{base}_bits_pdest", 8),
            "srcState_0": _p(f"{base}_bits_srcState_0", 1),
            "srcState_1": _p(f"{base}_bits_srcState_1", 1),
            "srcState_2": _p(f"{base}_bits_srcState_2", 1),
            "srcLoadDependency": {
                f"load_{src}_{slot}": _p(
                    f"{base}_bits_srcLoadDependency_{src}_{slot}", 2
                )
                for src in range(3)
                for slot in range(3)
            },
        },
    }


def _resps_tree(prefix: str) -> dict[str, Any]:
    base = f"in_resps_{prefix}_0"
    return {
        "fail": _p(f"{base}_fail", 1),
        "success": _p(f"{base}_success", 1),
        "srcCancel": {
            f"src{i}": _p(f"{base}_srcCancel_{i}", 1) for i in range(3)
        },
    }


def _wakeup_m4_tree(lane: int) -> dict[str, Any]:
    base = f"in_wakeup_fpWbM4Vec_{lane}"
    return {
        "wen": _p(f"{base}_wen", 1),
        "pdest": _p(f"{base}_pdest", 8),
        "isLoad": _p(f"{base}_isLoad", 1),
    }


def _wakeup_m2_tree(kind: str, lane: int) -> dict[str, Any]:
    base = f"in_wakeup_fpWb{kind}Vec_{lane}"
    return {
        "wen": _p(f"{base}_wen", 1),
        "pdest": _p(f"{base}_pdest", 8),
        "loadDependency": {
            f"load_{slot}": _p(f"{base}_loadDependency_{slot}", 2)
            for slot in range(3)
        },
    }


def _deq_tree() -> dict[str, Any]:
    base = "out_deq_0_bits"
    bits: dict[str, Any] = {
        "fuType": _p(f"{base}_fuType", 32),
        "opcode": _p(f"{base}_opcode", 12),
        "robIdx": {
            "flag": _p(f"{base}_robIdx_flag", 1),
            "value": _p(f"{base}_robIdx_value", 8),
            "isFormer": _p(f"{base}_robIdx_isFormer", 1),
        },
        "chanelIdx": _p(f"{base}_chanelIdx", 3),
        "uopIdx": _p(f"{base}_uopIdx", 3),
        "gpRen_0": _p(f"{base}_gpRen_0", 1),
        "gpRen_1": _p(f"{base}_gpRen_1", 1),
        "gpRen_2": _p(f"{base}_gpRen_2", 1),
        "fpRen_0": _p(f"{base}_fpRen_0", 1),
        "fpRen_1": _p(f"{base}_fpRen_1", 1),
        "fpRen_2": _p(f"{base}_fpRen_2", 1),
        "vpRen_0": _p(f"{base}_vpRen_0", 1),
        "vpRen_1": _p(f"{base}_vpRen_1", 1),
        "vpRen_2": _p(f"{base}_vpRen_2", 1),
        "psrc_0": _p(f"{base}_psrc_0", 8),
        "psrc_1": _p(f"{base}_psrc_1", 8),
        "psrc_2": _p(f"{base}_psrc_2", 8),
        "bypassDelay_0": _p(f"{base}_bypassDelay_0", 2),
        "bypassDelay_1": _p(f"{base}_bypassDelay_1", 2),
        "bypassDelay_2": _p(f"{base}_bypassDelay_2", 2),
        "bypassSource_0_idx": _p(f"{base}_bypassSource_0_idx", 4),
        "bypassSource_1_idx": _p(f"{base}_bypassSource_1_idx", 4),
        "bypassSource_2_idx": _p(f"{base}_bypassSource_2_idx", 4),
        "fmaSrc3Wait": _p(f"{base}_fmaSrc3Wait", 2),
        "fmaSrc3LoadM4": _p(f"{base}_fmaSrc3LoadM4", 1),
        "fpWen": _p(f"{base}_fpWen", 1),
        "pdest": _p(f"{base}_pdest", 8),
        "fflagsWen": _p(f"{base}_fflagsWen", 1),
        "latency": _p(f"{base}_latency", 3),
        "src12Rev": _p(f"{base}_src12Rev", 1),
        "frm": _p(f"{base}_frm", 3),
        "loadDependency": {
            f"load_{src}_{slot}": _p(f"{base}_loadDependency_{src}_{slot}", 2)
            for src in range(3)
            for slot in range(3)
        },
    }
    return {"valid": _p("out_deq_0_valid", 1), "bits": bits}


def _build_channel_specs() -> tuple[ChannelSpec, ...]:
    channels: list[ChannelSpec] = [
        ChannelSpec(
            "control",
            HARNESS,
            "in",
            {"clock": _p("clock", 1), "reset": _p("reset", 1)},
        ),
        ChannelSpec(
            "flush",
            DRIVER,
            "in",
            {
                "valid": _p("in_flush_valid", 1),
                "bits": {
                    "level": _p("in_flush_bits_level", 1),
                    "robIdx": {
                        "flag": _p("in_flush_bits_robIdx_flag", 1),
                        "value": _p("in_flush_bits_robIdx_value", 8),
                        "isFormer": _p("in_flush_bits_robIdx_isFormer", 1),
                    },
                },
            },
        ),
        ChannelSpec("enq_0", DRIVER, "in", _enq_tree(0)),
        ChannelSpec("enq_1", DRIVER, "in", _enq_tree(1)),
    ]
    for prefix in ("is0", "is1", "ex0", "ex1"):
        channels.append(ChannelSpec(f"resps_{prefix}", DRIVER, "in", _resps_tree(prefix)))
    channels.append(
        ChannelSpec(
            "ex0_resp_fail_lat1",
            DRIVER,
            "in",
            {f"lane_{i}": _p(f"in_resps_ex0RespFailLat1_{i}", 1) for i in range(4)},
        )
    )
    channels.append(
        ChannelSpec(
            "busy_read",
            DRIVER,
            "in",
            {
                "fpWbFuBusyTableRead_0": _p(
                    "in_fromWbFuBusyTable_fpWbFuBusyTableRead_0", 12
                ),
                "fpCtrlBlockRead_0": {
                    "normalFuBlock": _p(
                        "in_fromWbFuBusyTable_fpCtrlBlockRead_0_normalFuBlock", 1
                    ),
                    "nonFixedLatFuBlock": _p(
                        "in_fromWbFuBusyTable_fpCtrlBlockRead_0_nonFixedLatFuBlock", 1
                    ),
                },
            },
        )
    )
    channels.append(
        ChannelSpec(
            "wakeup_m4",
            DRIVER,
            "in",
            {f"lane_{lane}": _wakeup_m4_tree(lane) for lane in range(7)},
        )
    )
    channels.append(
        ChannelSpec(
            "wakeup_m2",
            DRIVER,
            "in",
            {f"lane_{lane}": _wakeup_m2_tree("M2", lane) for lane in range(7)},
        )
    )
    channels.append(
        ChannelSpec(
            "wakeup_m2d1",
            DRIVER,
            "in",
            {f"lane_{lane}": _wakeup_m2_tree("M2D1", lane) for lane in range(7)},
        )
    )
    channels.append(
        ChannelSpec(
            "ld_cancel",
            DRIVER,
            "in",
            {f"src{i}": _p(f"in_ldCancel_{i}_ld2Cancel", 1) for i in range(3)},
        )
    )
    channels.append(ChannelSpec("deq", MONITOR, "out", _deq_tree()))
    channels.append(
        ChannelSpec(
            "busy_out",
            MONITOR,
            "out",
            {
                "valid": _p(
                    "out_toWbFuBusyTable_fpWbFuBusyTableIn_fromIssueQueue_0_valid", 1
                ),
                "bits": _p(
                    "out_toWbFuBusyTable_fpWbFuBusyTableIn_fromIssueQueue_0_bits", 4
                ),
                "nonFixedLatFu": _p(
                    "out_toWbFuBusyTable_fpWbFuBusyTableIn_fromIssueQueueNonFixedLatFu_0",
                    1,
                ),
            },
        )
    )
    channels.append(
        ChannelSpec(
            "status",
            MONITOR,
            "out",
            {"canAccept": _p("out_canAccept", 1), "validNum": _p("out_validNum", 5)},
        )
    )
    return tuple(channels)


CHANNELS: tuple[ChannelSpec, ...] = _build_channel_specs()
CHANNEL_BY_NAME: Mapping[str, ChannelSpec] = {c.name: c for c in CHANNELS}
DRIVABLE_CHANNELS: tuple[str, ...] = tuple(
    c.name for c in CHANNELS if c.role in (DRIVER, HARNESS)
)
MONITORED_CHANNELS: tuple[str, ...] = tuple(
    c.name for c in CHANNELS if c.role == MONITOR
)


def _leaves(tree: Mapping[str, Any], prefix: str = "") -> Iterator[tuple[str, PortSpec]]:
    for key, value in tree.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(value, PortSpec):
            yield path, value
        elif isinstance(value, Mapping):
            yield from _leaves(value, path)
        else:
            raise BundleContractError(f"{path}: leaf must be PortSpec, got {type(value)!r}")


def _actual_width(port: Any) -> int:
    raw = int(port.mWidth)
    return raw if raw > 0 else 1


def _exported_xdata(dut: Any) -> dict[str, Any]:
    found: dict[str, Any] = {}
    for name, value in vars(dut).items():
        if isinstance(value, xsp.XData):
            found[name] = value
    return found


def validate_contract(
    dut: Any, *, channels: tuple[ChannelSpec, ...] | None = None
) -> dict[str, Any]:
    """Check every declared channel against the real exported ports.

    Raises a ``BundleContractError`` subclass on the first structural problem.
    On success returns a report with the claimed ports, ownership map and counts.
    ``channels`` defaults to the canonical ``CHANNELS``; the override exists only
    so negative-control self-checks can inject a broken layout.
    """
    active = CHANNELS if channels is None else channels
    claims: dict[str, tuple[str, PortSpec]] = {}
    ownership: dict[str, dict[str, str]] = {}
    channel_report: dict[str, int] = {}
    for channel in active:
        expected_dir = IN_DIRECTION if channel.direction == "in" else OUT_DIRECTION
        if channel.role == MONITOR and channel.direction != "out":
            raise DirectionMismatchError(
                f"{channel.name}: monitor channel must be an output direction"
            )
        if channel.role in (DRIVER, HARNESS) and channel.direction != "in":
            raise DirectionMismatchError(
                f"{channel.name}: {channel.role} channel must be an input direction"
            )
        count = 0
        for path, spec in _leaves(channel.tree):
            full_path = f"{channel.name}.{path}"
            if not hasattr(dut, spec.port):
                raise MissingPortError(
                    f"{full_path}: exported port '{spec.port}' is missing on {DUT}"
                )
            port = getattr(dut, spec.port)
            actual_dir = int(port.mIOType)
            if actual_dir != expected_dir:
                raise DirectionMismatchError(
                    f"{full_path}: port '{spec.port}' direction={actual_dir} "
                    f"but channel expects {expected_dir}"
                )
            actual_width = _actual_width(port)
            if actual_width != spec.width:
                raise WidthMismatchError(
                    f"{full_path}: port '{spec.port}' width={actual_width} "
                    f"but declared {spec.width}"
                )
            if spec.port in claims:
                other_channel, _ = claims[spec.port]
                raise DuplicateClaimError(
                    f"{full_path}: port '{spec.port}' already claimed by "
                    f"channel '{other_channel}'"
                )
            claims[spec.port] = (channel.name, spec)
            ownership.setdefault(spec.port, {})["channel"] = channel.name
            ownership[spec.port]["role"] = channel.role
            ownership[spec.port]["direction"] = channel.direction
            count += 1
        channel_report[channel.name] = count

    exported = _exported_xdata(dut)
    unclaimed = sorted(set(exported) - set(claims))
    if unclaimed:
        raise UnclaimedPortError(
            "exported ports not mapped by any channel: " + ", ".join(unclaimed)
        )
    stale = sorted(set(claims) - set(exported))
    if stale:
        raise MissingPortError(
            "claimed ports not exported by the DUT: " + ", ".join(stale)
        )
    return {
        "dut": DUT,
        "variant": VARIANT,
        "rtl_baseline": RTL_BASELINE,
        "exported_ports": len(exported),
        "claimed_ports": len(claims),
        "inputs": sum(1 for name in exported if int(exported[name].mIOType) == IN_DIRECTION),
        "outputs": sum(1 for name in exported if int(exported[name].mIOType) == OUT_DIRECTION),
        "channels": channel_report,
        "ownership": ownership,
    }


def _materialize(dut: Any, tree: Mapping[str, Any]) -> dict[str, Any]:
    materialized: dict[str, Any] = {}
    for key, value in tree.items():
        if isinstance(value, PortSpec):
            materialized[key] = Field(getattr(dut, value.port), width=value.width)
        elif isinstance(value, Mapping):
            materialized[key] = _materialize(dut, value)
        else:
            raise BundleContractError(f"{key}: unsupported leaf {type(value)!r}")
    return materialized


def build_bundles(dut: Any, *, include_control: bool = False) -> dict[str, Any]:
    """Validate the contract and bind one Toffee Bundle per channel.

    ``include_control`` adds the harness clock/reset bundle; it is normally
    excluded because the fixture and Execution own those pins.
    """
    validate_contract(dut)
    bundles: dict[str, Any] = {}
    for channel in CHANNELS:
        if channel.name == "control" and not include_control:
            continue
        bundles[channel.name] = Bundle.bind(
            dut,
            _materialize(dut, channel.tree),
            path=channel.name,
        )
    return bundles


def leaves_of(channel_name: str) -> tuple[tuple[str, PortSpec], ...]:
    """Return the (dotted_path, PortSpec) leaves of a named channel."""
    try:
        spec = CHANNEL_BY_NAME[channel_name]
    except KeyError as exc:
        raise BundleContractError(f"unknown channel '{channel_name}'") from exc
    return tuple(_leaves(spec.tree))


def owner_of(channel_name: str) -> str:
    try:
        return CHANNEL_BY_NAME[channel_name].role
    except KeyError as exc:
        raise BundleContractError(f"unknown channel '{channel_name}'") from exc


def _zero_from_spec(tree: Mapping[str, Any]) -> dict[str, Any]:
    value: dict[str, Any] = {}
    for key, node in tree.items():
        value[key] = 0 if isinstance(node, PortSpec) else _zero_from_spec(node)
    return value


def zero_value(channel_name: str) -> dict[str, Any]:
    """Return the all-zero idle value for a channel (nested dict)."""
    return _zero_from_spec(CHANNEL_BY_NAME[channel_name].tree)


def _assign(
    spec_tree: Mapping[str, Any],
    value_tree: dict[str, Any],
    parts,
    raw,
    full: str,
) -> None:
    if parts[0] not in spec_tree:
        raise BundleContractError(f"unknown field '{full}'")
    node = spec_tree[parts[0]]
    if len(parts) == 1:
        if not isinstance(node, PortSpec):
            raise BundleContractError(f"field '{full}' selects a group, not a leaf")
        number = int(raw)
        if number < 0 or number >= (1 << node.width):
            raise BundleContractError(
                f"field '{full}' value {number} does not fit {node.width} bits"
            )
        value_tree[parts[0]] = number
        return
    if not isinstance(node, Mapping):
        raise BundleContractError(f"field '{full}' descends into a leaf port")
    _assign(node, value_tree[parts[0]], parts[1:], raw, full)


def encode(channel_name: str, fields: Mapping[str, Any]) -> dict[str, Any]:
    """Build a full channel value from dotted field overrides over idle zeros.

    Every field omitted from ``fields`` is zero, matching the idle drive.  Values
    that do not fit the declared port width, or paths that do not exist in the
    channel, raise instead of being silently truncated or dropped.
    """
    try:
        spec = CHANNEL_BY_NAME[channel_name]
    except KeyError as exc:
        raise BundleContractError(f"unknown channel '{channel_name}'") from exc
    value = _zero_from_spec(spec.tree)
    for dotted, raw in fields.items():
        _assign(spec.tree, value, dotted.split("."), raw, dotted)
    return value
