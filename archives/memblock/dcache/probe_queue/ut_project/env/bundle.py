"""Toffee Bundle wrapper and unique port ownership for the ProbeQueue DUT.

This module is the single place that binds the real exported ProbeQueue ports
(see `ut_project/dut/ProbeQueue/__init__.py` and
`ut_project/ProbeQueue/ProbeQueue_top.sv`) to a Toffee
``toffee.Bundle``.  Every leaf declared here carries four facts that the
environment, drivers, monitors and checkers rely on:

* the exact native wrapper port name;
* the direction relative to the DUT (``in`` / ``out``);
* the bit width (Toffee convention: scalar ports are 1 bit even though XData
  reports ``W() == 0``);
* the single owner component allowed to use the port.

Binding goes through ``Bundle.bind(dut, schema)`` with
``Field(source, width=...)``.  A port missing from the DUT wrapper, a width
or direction mismatch, an unexpected extra export, a second owner claim or a
conflicting role raises ``PortBindingError``; nothing is ever guessed or
zero-filled.  The port table mirrors
`ut_project/docs/spec/design/ProbeQueue.md` (port inventory, observation
precision OP-01..OP-20) and keeps the checkpoint IDs traceable per channel.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from types import MappingProxyType
from typing import Any, Iterable, Iterator, Mapping

from toffee import Bundle, Field, Role


class PortBindingError(ValueError):
    """Base error for the ProbeQueue port map and ownership checks."""


class MissingPortError(PortBindingError):
    """A declared port is absent from the real DUT wrapper."""


class UnexpectedPortError(PortBindingError):
    """The DUT wrapper exports a leaf that the Bundle did not declare."""


class WidthMismatchError(PortBindingError):
    """The declared width does not match the real exported port width."""


class DirectionMismatchError(PortBindingError):
    """The declared direction does not match the real exported port direction."""


class OwnershipConflictError(PortBindingError):
    """A port is claimed more than once or left without an owner."""


class Direction(str, Enum):
    """Direction relative to the DUT."""

    INPUT = "in"
    OUTPUT = "out"


# Owner identifiers.  Each DUT leaf belongs to exactly one of these owners.
OWNER_CLOCK = "execution.clock"
OWNER_RESET = "env.reset"
OWNER_PROBE = "probe.producer"
OWNER_TAG_EVICT = "tag_evict.producer"
OWNER_DATA_EVICT = "data_evict.producer"
OWNER_MAINPIPE_REQ = "mainpipe_req.consumer"
OWNER_MAINPIPE_RESP = "mainpipe_resp.producer"
OWNER_LRSC = "lrsc.producer"
OWNER_EVICT_DONE = "evict_done.producer"
OWNER_PERF = "perf.monitor"

# Role each owner plays on its ready/valid (or sideband) interface.  These
# match ``toffee.Role`` semantics: PRODUCER drives valid+bits and observes
# ready, CONSUMER drives ready and observes valid+bits, MONITOR only reads DUT
# outputs.  The clock/reset leaves are DUT inputs driven by the framework and
# the reset API respectively.
OWNER_ROLES: Mapping[str, Role] = MappingProxyType(
    {
        OWNER_CLOCK: Role.PRODUCER,
        OWNER_RESET: Role.PRODUCER,
        OWNER_PROBE: Role.PRODUCER,
        OWNER_TAG_EVICT: Role.PRODUCER,
        OWNER_DATA_EVICT: Role.PRODUCER,
        OWNER_MAINPIPE_REQ: Role.CONSUMER,
        OWNER_MAINPIPE_RESP: Role.PRODUCER,
        OWNER_LRSC: Role.PRODUCER,
        OWNER_EVICT_DONE: Role.PRODUCER,
        OWNER_PERF: Role.MONITOR,
    }
)


@dataclass(frozen=True)
class PortSpec:
    """One exported ProbeQueue port with direction, width and sole owner."""

    name: str
    channel: str
    field: str
    direction: Direction
    width: int
    owner: str
    role: Role
    note: str = ""


def _port(
    name: str,
    channel: str,
    field: str,
    direction: Direction,
    width: int,
    owner: str,
    note: str = "",
) -> PortSpec:
    return PortSpec(
        name=name,
        channel=channel,
        field=field,
        direction=direction,
        width=width,
        owner=owner,
        role=OWNER_ROLES[owner],
        note=note,
    )


_IN = Direction.INPUT
_OUT = Direction.OUTPUT

_PORTS = (
    # Clock and reset ------------------------------------------------------
    _port("clock", "clock_reset", "clock", _IN, 1, OWNER_CLOCK,
          "single rising-edge clock driven by XCommClockBackend/Execution"),
    _port("reset", "clock_reset", "reset", _IN, 1, OWNER_RESET,
          "active-high asynchronous reset driven by env.reset"),
    # B-channel probe request ---------------------------------------------
    _port("io_mem_probe_valid", "mem_probe", "valid", _IN, 1, OWNER_PROBE,
          "legal ProbeBlock offered until valid&&ready edge"),
    _port("io_mem_probe_ready", "mem_probe", "ready", _OUT, 1, OWNER_PROBE,
          "combinational free-slot OR; observed on the accept edge"),
    _port("io_mem_probe_bits_param", "mem_probe", "param", _IN, 2, OWNER_PROBE,
          "B.param forwarded as probe_param"),
    _port("io_mem_probe_bits_address", "mem_probe", "address", _IN, 48, OWNER_PROBE,
          "B.address full 48-bit; block compare uses [47:6], vaddr uses [11:0]"),
    _port("io_mem_probe_bits_data", "mem_probe", "data", _IN, 256, OWNER_PROBE,
          "B.data; only bits [2:1] (vaddr alias) and [0] (need_data) are consumed (OP-02)"),
    # Tag evict request ----------------------------------------------------
    _port("io_tag_evict_valid", "tag_evict", "valid", _IN, 1, OWNER_TAG_EVICT),
    _port("io_tag_evict_ready", "tag_evict", "ready", _OUT, 1, OWNER_TAG_EVICT,
          "combinational state==0 indication; observed on the accept edge"),
    _port("io_tag_evict_bits_addr", "tag_evict", "addr", _IN, 48, OWNER_TAG_EVICT),
    _port("io_tag_evict_bits_vaddr", "tag_evict", "vaddr", _IN, 50, OWNER_TAG_EVICT),
    _port("io_tag_evict_bits_way_en", "tag_evict", "way_en", _IN, 4, OWNER_TAG_EVICT),
    _port("io_tag_evict_bits_clean_only", "tag_evict", "clean_only", _IN, 1, OWNER_TAG_EVICT),
    _port("io_tag_evict_bits_probe", "tag_evict", "probe", _IN, 1, OWNER_TAG_EVICT),
    _port("io_tag_evict_bits_probe_id", "tag_evict", "probe_id", _IN, 3, OWNER_TAG_EVICT),
    # Data evict request ---------------------------------------------------
    _port("io_data_evict_valid", "data_evict", "valid", _IN, 1, OWNER_DATA_EVICT),
    _port("io_data_evict_ready", "data_evict", "ready", _OUT, 1, OWNER_DATA_EVICT,
          "combinational state==0 indication; observed on the accept edge"),
    _port("io_data_evict_bits_addr", "data_evict", "addr", _IN, 48, OWNER_DATA_EVICT),
    _port("io_data_evict_bits_vaddr", "data_evict", "vaddr", _IN, 50, OWNER_DATA_EVICT),
    _port("io_data_evict_bits_way_en", "data_evict", "way_en", _IN, 4, OWNER_DATA_EVICT),
    _port("io_data_evict_bits_clean_only", "data_evict", "clean_only", _IN, 1, OWNER_DATA_EVICT),
    _port("io_data_evict_bits_probe", "data_evict", "probe", _IN, 1, OWNER_DATA_EVICT),
    _port("io_data_evict_bits_probe_id", "data_evict", "probe_id", _IN, 3, OWNER_DATA_EVICT),
    # MainPipe request channel --------------------------------------------
    _port("io_pipe_req_valid", "pipe_req", "valid", _OUT, 1, OWNER_MAINPIPE_REQ,
          "selected_req_valid & ~resvsetProbeBlock, registered output"),
    _port("io_pipe_req_ready", "pipe_req", "ready", _IN, 1, OWNER_MAINPIPE_REQ,
          "downstream backpressure driven by the MainPipe consumer"),
    _port("io_pipe_req_bits_local_evict", "pipe_req", "local_evict", _OUT, 1, OWNER_MAINPIPE_REQ,
          "probe=0; evict=1"),
    _port("io_pipe_req_bits_local_evict_tag", "pipe_req", "local_evict_tag", _OUT, 1, OWNER_MAINPIPE_REQ,
          "probe=0; evict=isTag"),
    _port("io_pipe_req_bits_local_evict_clean_only", "pipe_req", "local_evict_clean_only", _OUT, 1, OWNER_MAINPIPE_REQ,
          "probe=0; evict=req.clean_only"),
    _port("io_pipe_req_bits_local_evict_way_en", "pipe_req", "local_evict_way_en", _OUT, 4, OWNER_MAINPIPE_REQ,
          "probe=0; evict=req.way_en"),
    _port("io_pipe_req_bits_probe_param", "pipe_req", "probe_param", _OUT, 2, OWNER_MAINPIPE_REQ,
          "probe=req.param; evict=2'h2 (toN)"),
    _port("io_pipe_req_bits_probe_need_data", "pipe_req", "probe_need_data", _OUT, 1, OWNER_MAINPIPE_REQ,
          "probe=req.needData; evict=1"),
    _port("io_pipe_req_bits_cmd", "pipe_req", "cmd", _OUT, 5, OWNER_MAINPIPE_REQ,
          "probe=0; evict=5'h10 (M_FLUSH)"),
    _port("io_pipe_req_bits_vaddr", "pipe_req", "vaddr", _OUT, 50, OWNER_MAINPIPE_REQ,
          "probe={36'h0,data[2:1],addr[11:0]}; evict={req_vaddr[49:6],6'h0} (OP-03)"),
    _port("io_pipe_req_bits_addr", "pipe_req", "addr", _OUT, 48, OWNER_MAINPIPE_REQ,
          "probe=req.addr; evict={req_addr[47:6],6'h0} (OP-05)"),
    _port("io_pipe_req_bits_id", "pipe_req", "id", _OUT, 6, OWNER_MAINPIPE_REQ,
          "zero-extended {3'h0, 3-bit entry/probe id} (OP-07)"),
    # MainPipe response event ---------------------------------------------
    _port("io_pipe_resp_valid", "pipe_resp", "valid", _IN, 1, OWNER_MAINPIPE_RESP,
          "single-cycle response event consumed only in waiting state"),
    _port("io_pipe_resp_bits_id", "pipe_resp", "id", _IN, 3, OWNER_MAINPIPE_RESP,
          "3-bit response id compared with entry io_id"),
    _port("io_pipe_resp_bits_replay", "pipe_resp", "replay", _IN, 1, OWNER_MAINPIPE_RESP,
          "1=replay to request state, 0=release entry"),
    # LR/SC lock and reservation update -----------------------------------
    _port("io_lrsc_locked_block_valid", "lrsc", "locked_valid", _IN, 1, OWNER_LRSC),
    _port("io_lrsc_locked_block_bits", "lrsc", "locked_bits", _IN, 48, OWNER_LRSC,
          "block compare uses [47:6] only (OP-09)"),
    _port("io_update_resv_set", "lrsc", "update_resv_set", _IN, 1, OWNER_LRSC,
          "next-cycle resvsetProbeBlock blocks all selected requests"),
    # Evict done event -----------------------------------------------------
    _port("io_evict_done_valid", "evict_done", "valid", _IN, 1, OWNER_EVICT_DONE,
          "consumed only by a waiting evict entry"),
    _port("io_evict_done_bits", "evict_done", "bits", _IN, 1, OWNER_EVICT_DONE,
          "1=tag evict, 0=data evict (OP-10)"),
    # Perf event outputs ---------------------------------------------------
    _port("io_perf_0_value", "perf", "event0", _OUT, 6, OWNER_PERF,
          "{5'h0, fire event}, registered (OP-11)"),
    _port("io_perf_1_value", "perf", "event1", _OUT, 6, OWNER_PERF,
          "{5'h0, occupancy count 0..1}"),
    _port("io_perf_2_value", "perf", "event2", _OUT, 6, OWNER_PERF,
          "{5'h0, occupancy count 3..4}"),
    _port("io_perf_3_value", "perf", "event3", _OUT, 6, OWNER_PERF,
          "{5'h0, occupancy count 5..6}"),
    _port("io_perf_4_value", "perf", "event4", _OUT, 6, OWNER_PERF,
          "{5'h0, occupancy count 7..8}; count=2 hits no class (OPEN-004)"),
)

PORTS: Mapping[str, PortSpec] = MappingProxyType({spec.name: spec for spec in _PORTS})

if len(PORTS) != len(_PORTS):
    raise OwnershipConflictError("duplicate port declaration in ProbeQueue bundle table")

# Checkpoints covered by each channel; traceability back to the design and
# verification specs (design ProbeQueue.md checkpoint table).
CHANNEL_CHECKPOINTS: Mapping[str, tuple[str, ...]] = MappingProxyType(
    {
        "clock_reset": ("CP-RESET",),
        "mem_probe": ("CP-ACCEPT-ALLOC", "CP-VADDR", "CP-FIELDS"),
        "tag_evict": ("CP-EVICT",),
        "data_evict": ("CP-EVICT",),
        "pipe_req": ("CP-FIELDS", "CP-VADDR", "CP-LRSC", "CP-RESVSET", "CP-ARB-HOLD"),
        "pipe_resp": ("CP-RESP-REPLAY",),
        "lrsc": ("CP-LRSC", "CP-RESVSET"),
        "evict_done": ("CP-EVICT",),
        "perf": ("CP-PERF",),
    }
)

CHANNELS: Mapping[str, tuple[str, ...]] = MappingProxyType(
    {
        channel: tuple(spec.field for spec in _PORTS if spec.channel == channel)
        for channel in CHANNEL_CHECKPOINTS
    }
)


def owner_roles() -> Mapping[str, Role]:
    """Return the validated owner -> Toffee Role mapping."""

    return OWNER_ROLES


def build_schema() -> dict[str, dict[str, Field]]:
    """Build the nested Bundle.bind schema for all 48 exported ports."""

    schema: dict[str, dict[str, Field]] = {}
    for spec in _PORTS:
        channel = schema.setdefault(spec.channel, {})
        if spec.field in channel:
            raise OwnershipConflictError(
                f"duplicate field {spec.channel}.{spec.field} for {spec.name}"
            )
        channel[spec.field] = Field(spec.name, spec.width)
    return schema


def _is_leaf(value: Any) -> bool:
    return all(
        callable(getattr(value, name, None))
        for name in ("W", "IsInIO", "IsOutIO", "IsBiIO")
    )


def _leaf_width(value: Any) -> int:
    width = int(value.W())
    # XData reports a scalar as width 0; Toffee treats that as one bit.
    return 1 if width == 0 else width


def _leaf_direction(value: Any) -> str:
    if value.IsBiIO():
        return "inout"
    if value.IsInIO():
        return Direction.INPUT.value
    if value.IsOutIO():
        return Direction.OUTPUT.value
    return "unknown"


def actual_leaf_ports(dut: Any) -> dict[str, tuple[int, str]]:
    """Enumerate real exported leaf ports of the native DUT wrapper.

    Only XData-like leaves are considered; aggregate XPort aliases are not
    leaves and are deliberately excluded.
    """

    actual: dict[str, tuple[int, str]] = {}
    for name in dir(dut):
        if name.startswith("_"):
            continue
        value = getattr(dut, name)
        if _is_leaf(value):
            actual[name] = (_leaf_width(value), _leaf_direction(value))
    return actual


def validate_against_dut(dut: Any) -> None:
    """Check port presence, direction and width against the real DUT.

    Never silently fills or ignores ports: missing declarations, extra wrapper
    exports, width changes and direction changes all raise.
    """

    actual = actual_leaf_ports(dut)
    missing = sorted(set(PORTS) - set(actual))
    unexpected = sorted(set(actual) - set(PORTS))
    if missing:
        raise MissingPortError(
            "ProbeQueue DUT is missing declared port(s): " + ", ".join(missing)
        )
    if unexpected:
        raise UnexpectedPortError(
            "ProbeQueue DUT exports undeclared leaf port(s): " + ", ".join(unexpected)
        )

    problems: list[str] = []
    for name, spec in PORTS.items():
        width, direction = actual[name]
        if width != spec.width:
            problems.append(
                f"{name}: declared width {spec.width} != DUT width {width}"
            )
        if direction != spec.direction.value:
            problems.append(
                f"{name}: declared direction {spec.direction.value!r} "
                f"!= DUT direction {direction!r}"
            )
    if problems:
        raise PortBindingError(
            "ProbeQueue port declaration mismatch: " + "; ".join(problems)
        )


class OwnershipRegistry:
    """Single-owner claim table over declared ProbeQueue ports.

    A claim records which component owns a port.  Claiming an already owned
    port from another owner, declaring an unknown port, or leaving a declared
    port unclaimed raises ``OwnershipConflictError``.
    """

    def __init__(self, specs: Mapping[str, PortSpec] = PORTS) -> None:
        self._specs = specs
        self._owners: dict[str, str] = {}

    def claim(self, owner: str, ports: Iterable[str]) -> None:
        if not owner:
            raise OwnershipConflictError("owner identifier cannot be empty")
        port_list = list(ports)
        if not port_list:
            raise OwnershipConflictError(f"owner {owner} must claim at least one port")
        for port in port_list:
            if port not in self._specs:
                raise MissingPortError(f"cannot claim undeclared port: {port}")
            existing = self._owners.get(port)
            if existing is not None and existing != owner:
                raise OwnershipConflictError(
                    f"port {port} already claimed by {existing}; "
                    f"{owner} claim conflicts"
                )
            self._owners[port] = owner

    def owner_of(self, port: str) -> str:
        if port not in self._specs:
            raise MissingPortError(f"undeclared port: {port}")
        if port not in self._owners:
            raise OwnershipConflictError(f"port {port} has no owner claim")
        return self._owners[port]

    def verify_complete(self) -> None:
        unclaimed = sorted(set(self._specs) - set(self._owners))
        if unclaimed:
            raise OwnershipConflictError(
                "unclaimed ProbeQueue port(s): " + ", ".join(unclaimed)
            )
        for port, owner in self._owners.items():
            expected = self._specs[port].owner
            if owner != expected:
                raise OwnershipConflictError(
                    f"port {port} claimed by {owner} but declared owner is {expected}"
                )

    def claims(self) -> Mapping[str, str]:
        return MappingProxyType(dict(self._owners))


def declared_ownership() -> OwnershipRegistry:
    """Return the validated claims derived from the port table."""

    registry = OwnershipRegistry()
    per_owner: dict[str, list[str]] = {}
    for spec in _PORTS:
        per_owner.setdefault(spec.owner, []).append(spec.name)
    for owner in OWNER_ROLES:
        if owner not in per_owner:
            raise OwnershipConflictError(f"declared owner {owner} claims no port")
    for owner, ports in per_owner.items():
        if owner not in OWNER_ROLES:
            raise OwnershipConflictError(f"owner {owner} has no declared role")
        registry.claim(owner, ports)
    registry.verify_complete()
    # Direction/role consistency: a pure monitor cannot drive DUT inputs.
    for spec in _PORTS:
        if spec.role is Role.MONITOR and spec.direction is Direction.INPUT:
            raise DirectionMismatchError(
                f"{spec.name}: monitor {spec.owner} cannot own DUT input"
            )
    # Verify each declared role matches the owner role table.
    for spec in _PORTS:
        if spec.role is not OWNER_ROLES[spec.owner]:
            raise OwnershipConflictError(
                f"{spec.name}: role {spec.role} does not match owner "
                f"{spec.owner} role {OWNER_ROLES[spec.owner]}"
            )
    return registry


# Validate the table once at import time so any declaration conflict fails
# immediately instead of being noticed only when a scenario runs.
_OWNERSHIP = declared_ownership()


def verify_declared_ownership() -> OwnershipRegistry:
    """Re-run the complete ownership/role check and return the registry."""

    return declared_ownership()


def bind_probequeue(dut: Any) -> Bundle:
    """Validate the real DUT ports and return the bound Toffee Bundle.

    Raises on missing/extra/mismatched ports; never zero-fills a field.
    """

    validate_against_dut(dut)
    bundle = Bundle.bind(dut, build_schema(), path="probequeue")
    leaves = list(bundle.leaves())
    if len(leaves) != len(PORTS):
        raise PortBindingError(
            f"bound {len(leaves)} leaves but port table declares {len(PORTS)}"
        )
    return bundle


def channel_names() -> Iterator[str]:
    return iter(CHANNELS)


__all__ = [
    "Bundle",
    "CHANNELS",
    "CHANNEL_CHECKPOINTS",
    "Direction",
    "DirectionMismatchError",
    "MissingPortError",
    "OWNER_ROLES",
    "OwnershipConflictError",
    "OwnershipRegistry",
    "PORTS",
    "PortBindingError",
    "PortSpec",
    "UnexpectedPortError",
    "WidthMismatchError",
    "actual_leaf_ports",
    "bind_probequeue",
    "build_schema",
    "channel_names",
    "declared_ownership",
    "owner_roles",
    "validate_against_dut",
    "verify_declared_ownership",
]
