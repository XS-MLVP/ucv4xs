"""Port bundles for the Rob DUT.

The module maps only exported ``clock``/``reset``/``io_*`` ports of the real
``DUTRob`` package into Toffee :class:`Bundle` views.  Each physical port is
owned by exactly one channel: missing ports, direction mismatches, width
mismatches and duplicate claims raise instead of being silently padded or
dropped.  ``tests`` drive transactions through these bundles; the bundle layer
never generates expected values or substitutes a Python DUT.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from toffee import Bundle, Field

INPUT = "input"
OUTPUT = "output"


class BundlePortError(ValueError):
    """Base error for port-map and ownership violations."""


class MissingPortError(BundlePortError):
    """A declared port is absent from the real DUT package."""


class DirectionMismatchError(BundlePortError):
    """A declared port direction disagrees with the exported port."""


class WidthMismatchError(BundlePortError):
    """A declared port width disagrees with the exported port."""


class OwnershipConflictError(BundlePortError):
    """One physical port was claimed by more than one owner."""


PORT_WIDTH_SPEC: Mapping[str, int] = {
    "clock": 1,
    "reset": 1,
    "in_hartId": 6,
    "in_snpt_snptSelect": 2,
    "out_exception_bits_gpaddr": 64,
    "out_exception_bits_trigger": 4,
    "out_readGPAMemData_gpaddr": 56,
    "out_csr_vstart_bits": 64,
    "out_csr_perfinfo_retiredInstr": 7,
    "out_flushOut_bits_ftqOffset": 5,
    "out_flushPcInfo_formerLen": 6,
    "out_commits_info_0_ftqIdx_value": 6,
    "out_commits_info_7_ftqIdx_value": 6,
    "out_commits_robIdx_0_value": 8,
    "out_commits_robIdx_7_value": 8,
    "out_flushOut_bits_ftqIdx_value": 6,
    "out_flushOut_bits_robIdx_value": 8,
}


def _expected_width(port: str) -> int | None:
    if port in PORT_WIDTH_SPEC:
        return PORT_WIDTH_SPEC[port]
    if port.endswith("_robIdx_value"):
        return 8
    if port.endswith("_ftqIdx_value") or port.endswith("_ftqPtr_value"):
        return 6
    if port.endswith("_ftqOffset"):
        return 5
    if port.endswith("_trigger"):
        return 4
    if port.startswith("out_perfEvents_"):
        return 6
    if port.endswith("_ldest"):
        return 6
    if port.endswith("_pdest"):
        return 8
    if port.endswith("_pdestVl"):
        return 5
    return None


def _all_ports(dut: Any) -> tuple[str, ...]:
    names = []
    for name, value in vars(dut).items():
        if name in {"clock", "reset"} or name.startswith(("in_", "out_")):
            if callable(getattr(value, "IsOutIO", None)):
                names.append(name)
    if not names:
        raise MissingPortError("DUT exposes no clock/reset/in_*/out_* leaf ports")
    return tuple(sorted(names))


def _signal(dut: Any, port: str) -> Any:
    try:
        return getattr(dut, port)
    except AttributeError as error:
        raise MissingPortError(f"missing DUT port {port!r}") from error


def _signal_width(signal: Any) -> int:
    width_getter = getattr(signal, "W", None)
    if callable(width_getter):
        width = int(width_getter())
        return 1 if width == 0 else width
    width = getattr(signal, "width", None)
    if width is None:
        raise WidthMismatchError(f"cannot determine width of {signal!r}")
    width = int(width)
    if width <= 0:
        raise WidthMismatchError(f"invalid width {width} of {signal!r}")
    return width


def _is_output(signal: Any) -> bool:
    getter = getattr(signal, "IsOutIO", None)
    if not callable(getter):
        raise BundlePortError(f"cannot determine direction of {signal!r}")
    return bool(getter())


def _check_direction(dut: Any, port: str, direction: str) -> None:
    actual = OUTPUT if _is_output(_signal(dut, port)) else INPUT
    if actual != direction:
        raise DirectionMismatchError(
            f"port {port!r} is {actual}, expected {direction}"
        )


def _check_width(dut: Any, port: str) -> int:
    actual = _signal_width(_signal(dut, port))
    expected = _expected_width(port)
    if expected is not None and actual != expected:
        raise WidthMismatchError(
            f"port {port!r} width is {actual}, expected {expected}"
        )
    return actual


class PortOwnership:
    """Records the single owner of every claimed physical port."""

    def __init__(self) -> None:
        self._owners: dict[str, str] = {}

    def claim(self, owner: str, ports: Iterable[str]) -> tuple[str, ...]:
        if not isinstance(owner, str) or not owner.strip():
            raise BundlePortError("owner must be a non-empty string")
        claimed = []
        for port in ports:
            previous = self._owners.get(port)
            if previous is not None:
                raise OwnershipConflictError(
                    f"port {port!r} already claimed by {previous!r}, "
                    f"cannot claim for {owner!r}"
                )
            self._owners[port] = owner
            claimed.append(port)
        return tuple(claimed)

    def owner_of(self, port: str) -> str | None:
        return self._owners.get(port)

    def as_dict(self) -> dict[str, str]:
        return dict(self._owners)


@dataclass(frozen=True)
class ChannelSpec:
    name: str
    owner: str
    direction: str
    prefixes: tuple[str, ...] = ()
    explicit: tuple[str, ...] = ()
    exclude: tuple[str, ...] = ()

    def ports(self, dut: Any) -> tuple[str, ...]:
        available = _all_ports(dut)
        selected: set[str] = set()
        for prefix in self.prefixes:
            matched = {name for name in available if name.startswith(prefix)}
            if not matched:
                raise MissingPortError(
                    f"channel {self.name!r} prefix {prefix!r} matches no DUT port"
                )
            selected.update(matched)
        for port in self.explicit:
            if port not in available:
                raise MissingPortError(
                    f"channel {self.name!r} missing explicit port {port!r}"
                )
            selected.add(port)
        selected.difference_update(self.exclude)
        if not selected:
            raise MissingPortError(f"channel {self.name!r} has no ports")
        return tuple(sorted(selected))


@dataclass
class BoundChannel:
    spec: ChannelSpec
    bundle: Bundle
    ports: tuple[str, ...]
    widths: Mapping[str, int]
    port_of_field: Mapping[str, str] = field(default_factory=dict)

    @property
    def name(self) -> str:
        return self.spec.name

    @property
    def direction(self) -> str:
        return self.spec.direction

    def drive(self, values: Mapping[str, Any]) -> None:
        if self.direction != INPUT:
            raise BundlePortError(f"channel {self.name!r} is not an input channel")
        unknown = set(values) - set(self.port_of_field)
        if unknown:
            raise BundlePortError(
                f"channel {self.name!r} got unknown fields: {sorted(unknown)}"
            )
        self.bundle.drive(dict(values))

    def sample(self):
        if self.direction != OUTPUT:
            raise BundlePortError(f"channel {self.name!r} is not an output channel")
        return self.bundle.sample()


def _build_channel(dut: Any, spec: ChannelSpec, ownership: PortOwnership) -> BoundChannel:
    ports = spec.ports(dut)
    for port in ports:
        _check_direction(dut, port, spec.direction)
    widths = {port: _check_width(dut, port) for port in ports}
    ownership.claim(spec.owner, ports)
    schema = {
        port: Field(port, widths[port] if _expected_width(port) is not None else None)
        for port in ports
    }
    bundle = Bundle.bind(dut, schema, path=f"rob.{spec.name}")
    return BoundChannel(
        spec=spec,
        bundle=bundle,
        ports=ports,
        widths=widths,
        port_of_field={port: port for port in ports},
    )


def channel_specs() -> tuple[ChannelSpec, ...]:
    specs: list[ChannelSpec] = [
        ChannelSpec("clock", "clock_source", INPUT, explicit=("clock",)),
        ChannelSpec("control", "control", INPUT, explicit=("reset",)),
        ChannelSpec("redirect", "redirect", INPUT, prefixes=("in_redirect_",)),
        ChannelSpec("enq_accept", "enq_monitor", OUTPUT,
                    explicit=("in_enq_canAccept", "in_enq_canAcceptForDispatch", "in_enq_isEmpty")),
        ChannelSpec("commits", "commit_monitor", OUTPUT, prefixes=("out_commits_",)),
        ChannelSpec("flush", "flush_monitor", OUTPUT,
                    prefixes=("out_flushOut_", "out_flushPcInfo_")),
        ChannelSpec("exception", "exception_monitor", OUTPUT, prefixes=("out_exception_",)),
        ChannelSpec("snpt", "snpt", INPUT, prefixes=("in_snpt_",)),
        ChannelSpec("wfi_input", "wfi_driver", INPUT,
                    explicit=("out_wfi_safeFromMem", "out_wfi_safeFromFrontend", "in_wfiEnable")),
        ChannelSpec("wfi_output", "wfi_monitor", OUTPUT,
                    explicit=("out_wfi_wfiReq", "out_cpuWfi")),
        ChannelSpec("csr_input", "csr_driver", INPUT, prefixes=("in_csr_",)),
        ChannelSpec("csr_output", "csr_monitor", OUTPUT, prefixes=("out_csr_",)),
        ChannelSpec("trace_input", "trace_driver", INPUT, explicit=("out_trace_blockCommit",)),
        ChannelSpec("trace_output", "trace_monitor", OUTPUT,
                    prefixes=("out_trace_traceCommitInfo_",)),
        ChannelSpec("misc_input", "misc_driver", INPUT,
                    explicit=("in_hartId", "out_lsq_mmioBusy", "in_fromVecExcpMod_busy",
                              "in_vstartIsZero", "in_commitStuckCheckEnable",
                              "out_readGPAMemData_gpaddr", "out_readGPAMemData_isForVSnonLeafPTE")),
        ChannelSpec("readGPAMemAddr", "readGPAMem_monitor", OUTPUT,
                    prefixes=("out_readGPAMemAddr_",)),
        ChannelSpec("rab_commits", "rab_monitor", OUTPUT, prefixes=("out_rabCommits_",)),
        ChannelSpec("vl_commits", "vl_monitor", OUTPUT, prefixes=("out_vlCommits_",)),
        ChannelSpec("diff_rat", "diff_rat_monitor", OUTPUT,
                    prefixes=("out_diffRatCommitRobIdx_", "out_diffRatCommitRobIdxVec_")),
        ChannelSpec("lsq", "lsq_monitor", OUTPUT, prefixes=("out_lsq_",),
                    exclude=("out_lsq_mmioBusy",)),
        ChannelSpec("to_decode", "to_decode_monitor", OUTPUT, prefixes=("out_toDecode_",)),
        ChannelSpec("to_vec_excp_mod", "to_vec_excp_mod_monitor", OUTPUT,
                    prefixes=("out_toVecExcpMod_",)),
        ChannelSpec("perf", "perf_monitor", OUTPUT, prefixes=("out_perfEvents_",)),
        ChannelSpec("error", "error_monitor", OUTPUT, explicit=("out_criticalErrors_0",)),
        ChannelSpec("rob_deq_ptr", "rob_deq_ptr_monitor", OUTPUT, prefixes=("out_robDeqPtr_",)),
        ChannelSpec("diff_commit_trap", "diff_commit_trap_monitor", OUTPUT,
                    explicit=("out_diffCommitForTrap",)),
    ]
    for index in range(8):
        specs.append(ChannelSpec(f"enq_req_{index}", "enq_driver", INPUT,
                                 prefixes=(f"in_enq_req_{index}_",)))
    for index in range(29):
        specs.append(ChannelSpec(f"writeback_{index}", "writeback_driver", INPUT,
                                 prefixes=(f"in_writeback_{index}_",)))
    return tuple(specs)


def build_channels(dut: Any, *, ownership: PortOwnership | None = None,
                   names: Iterable[str] | None = None) -> dict[str, BoundChannel]:
    """Bind every declared channel to the real DUT with unique ownership."""
    registry = ownership if ownership is not None else PortOwnership()
    selected = None if names is None else set(names)
    channels: dict[str, BoundChannel] = {}
    for spec in channel_specs():
        if selected is not None and spec.name not in selected:
            continue
        channels[spec.name] = _build_channel(dut, spec, registry)
    missing = set() if selected is None else selected - set(channels)
    if missing:
        raise BundlePortError(f"unknown channels requested: {sorted(missing)}")
    return channels


def validate_bundle_model(dut: Any) -> dict[str, Any]:
    """Build all channels and return the verified ownership/width inventory."""
    ownership = PortOwnership()
    channels = build_channels(dut, ownership=ownership)
    owners = ownership.as_dict()
    ports = sorted({port for channel in channels.values() for port in channel.ports})
    if len(ports) != len(owners):
        raise BundlePortError("ownership registry lost a physical port")
    return {
        "channels": {
            name: {
                "owner": channel.spec.owner,
                "direction": channel.direction,
                "ports": list(channel.ports),
                "widths": dict(channel.widths),
            }
            for name, channel in channels.items()
        },
        "port_count": len(ports),
        "owners": owners,
    }


__all__ = [
    "BundlePortError",
    "BoundChannel",
    "ChannelSpec",
    "DirectionMismatchError",
    "INPUT",
    "MissingPortError",
    "OUTPUT",
    "OwnershipConflictError",
    "PORT_WIDTH_SPEC",
    "PortOwnership",
    "WidthMismatchError",
    "build_channels",
    "channel_specs",
    "validate_bundle_model",
]
