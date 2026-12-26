"""Toffee Bundle port map and ownership contract for BankedDataArray.

The schema below binds the real exported ports of the generated native DUT
(`ut_project/dut/BankedDataArray/__init__.py`, 563 ports) to one nested Toffee
Bundle.  Every field carries the exact source port name, expected direction and
bit width.  `bind_dut_bundle` refuses missing ports, unclaimed exported ports,
width/direction mismatches and duplicate ownership instead of silently padding
zeros or aliasing fields.  Port groups and widths follow
`ut_project/docs/spec/design/BankedDataArray.md` (interface table and the
clock/reset/direction/width audit); the generated top is the only port surface.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping

from toffee import Bundle, Field
from toffee.signals import signal_identity, signal_width


NUM_BANKS = 32
NUM_WAYS = 4
NUM_READ_PORTS = 3
NUM_SLOTS = 8
ADDR_WIDTH = 48
LQIDX_VALUE_WIDTH = 7


class BundleContractError(RuntimeError):
    """Raised when the real DUT ports do not match the declared Bundle contract."""


@dataclass(frozen=True)
class PortSpec:
    """Declared contract of one real DUT port claimed by the Bundle."""

    port: str
    width: int
    direction: str  # "in" or "out"
    owner: str


_SPECS: dict[str, PortSpec] = {}


def _field(port: str, width: int, direction: str, owner: str) -> Field:
    if port in _SPECS:
        raise BundleContractError(f"duplicate claim for DUT port {port!r}")
    if direction not in ("in", "out"):
        raise BundleContractError(f"invalid direction {direction!r} for {port!r}")
    _SPECS[port] = PortSpec(port=port, width=width, direction=direction, owner=owner)
    return Field(port, width)


def _build_schema() -> dict[str, Any]:
    schema: dict[str, Any] = {}

    # Clock and reset: the fixture/Execution owns the single clock; reset is
    # driven by the environment control path.
    schema["control"] = {
        "clock": _field("clock", 1, "in", "env_control"),
        "reset": _field("reset", 1, "in", "env_control"),
    }

    # Three load read request ports (8 fields each).
    read_ports = []
    for port in range(NUM_READ_PORTS):
        prefix = f"io_read_{port}_"
        read_ports.append(
            {
                "ready": _field(prefix + "ready", 1, "out", "read_monitor"),
                "valid": _field(prefix + "valid", 1, "in", f"read_driver_{port}"),
                "way_en": _field(prefix + "bits_way_en", 4, "in", f"read_driver_{port}"),
                "addr": _field(prefix + "bits_addr", ADDR_WIDTH, "in", f"read_driver_{port}"),
                "addr_dup": _field(prefix + "bits_addr_dup", ADDR_WIDTH, "in", f"read_driver_{port}"),
                "bank_mask": _field(prefix + "bits_bankMask", 32, "in", f"read_driver_{port}"),
                "lqidx_flag": _field(prefix + "bits_lqIdx_flag", 1, "in", f"read_driver_{port}"),
                "lqidx_value": _field(
                    prefix + "bits_lqIdx_value", LQIDX_VALUE_WIDTH, "in", f"read_driver_{port}"
                ),
            }
        )
    schema["read"] = read_ports

    # Whole-line read request (8 fields; 2-bit way index, no way_en port).
    schema["readline"] = {
        "ready": _field("io_readline_ready", 1, "out", "readline_monitor"),
        "valid": _field("io_readline_valid", 1, "in", "readline_driver"),
        "addr": _field("io_readline_bits_addr", ADDR_WIDTH, "in", "readline_driver"),
        "rmask": _field("io_readline_bits_rmask", 32, "in", "readline_driver"),
        "way": _field("io_readline_bits_way", 2, "in", "readline_driver"),
        "can_go": _field("io_readline_can_go", 1, "in", "readline_driver"),
        "stall": _field("io_readline_stall", 1, "in", "readline_driver"),
        "can_resp": _field("io_readline_can_resp", 1, "in", "readline_driver"),
    }

    # Main write port: valid + wmask + 32 per-bank data rows; no write ready port
    # is exported by this DUT (design spec OBS-WRITE-READY).
    schema["write"] = {
        "valid": _field("io_write_valid", 1, "in", "write_driver"),
        "wmask": _field("io_write_bits_wmask", 32, "in", "write_driver"),
        "data": [
            _field(f"io_write_bits_data_{bank}", 16, "in", "write_driver")
            for bank in range(NUM_BANKS)
        ],
    }

    # 32 per-bank write duplicate ports (valid + way_en + addr; no ready).
    schema["write_dup"] = [
        {
            "valid": _field(f"io_write_dup_{bank}_valid", 1, "in", "write_driver"),
            "way_en": _field(f"io_write_dup_{bank}_bits_way_en", 4, "in", "write_driver"),
            "addr": _field(f"io_write_dup_{bank}_bits_addr", ADDR_WIDTH, "in", "write_driver"),
        }
        for bank in range(NUM_BANKS)
    ]

    # Load read response: 3 ports x 8 slots, each 16-bit raw data.
    schema["read_resp"] = [
        [
            _field(f"io_read_resp_{port}_{slot}_raw_data", 16, "out", "read_monitor")
            for slot in range(NUM_SLOTS)
        ]
        for port in range(NUM_READ_PORTS)
    ]

    # Delayed per-port load ECC flags (two 1-bit flags per port).
    schema["read_ecc"] = [
        {
            "correctable_delayed": _field(
                f"io_read_correctable_delayed_{port}", 1, "out", "read_monitor"
            ),
            "uncorrectable_delayed": _field(
                f"io_read_uncorrectable_delayed_{port}", 1, "out", "read_monitor"
            ),
        }
        for port in range(NUM_READ_PORTS)
    ]

    # Read-read and read-line conflict slow flags per port.
    schema["conflict"] = [
        {
            "bank_conflict_slow": _field(
                f"io_bank_conflict_slow_{port}", 1, "out", "read_monitor"
            ),
            "rr_bank_conflict_slow": _field(
                f"io_rr_bank_conflict_slow_{port}", 1, "out", "read_monitor"
            ),
        }
        for port in range(NUM_READ_PORTS)
    ]

    # Whole-line read response: 32 absolute-bank raw data rows.
    schema["readline_resp"] = [
        _field(f"io_readline_resp_{bank}_raw_data", 16, "out", "readline_monitor")
        for bank in range(NUM_BANKS)
    ]

    # Whole-line read ECC: per-bank errorMask + correctable/uncorrectable.
    schema["readline_ecc"] = [
        {
            "error_mask": _field(f"io_readline_ecc_{bank}_errorMask", 16, "out", "readline_monitor"),
            "correctable": _field(f"io_readline_ecc_{bank}_correctable", 1, "out", "readline_monitor"),
            "uncorrectable": _field(
                f"io_readline_ecc_{bank}_uncorrectable", 1, "out", "readline_monitor"
            ),
        }
        for bank in range(NUM_BANKS)
    ]

    # MBIST/DFT sideband exported by the generated top; kept inactive by the
    # sideband control path until an independent contract defines its use.
    schema["mbist"] = {
        "bore_array": _field("boreChildrenBd_bore_array", 5, "in", "sideband_control"),
        "bore_all": _field("boreChildrenBd_bore_all", 1, "in", "sideband_control"),
        "bore_req": _field("boreChildrenBd_bore_req", 1, "in", "sideband_control"),
        "bore_ack": _field("boreChildrenBd_bore_ack", 1, "out", "sideband_control"),
        "bore_writeen": _field("boreChildrenBd_bore_writeen", 1, "in", "sideband_control"),
        "bore_be": _field("boreChildrenBd_bore_be", 88, "in", "sideband_control"),
        "bore_addr": _field("boreChildrenBd_bore_addr", 9, "in", "sideband_control"),
        "bore_indata": _field("boreChildrenBd_bore_indata", 88, "in", "sideband_control"),
        "bore_readen": _field("boreChildrenBd_bore_readen", 1, "in", "sideband_control"),
        "bore_addr_rd": _field("boreChildrenBd_bore_addr_rd", 9, "in", "sideband_control"),
        "bore_outdata": _field("boreChildrenBd_bore_outdata", 88, "out", "sideband_control"),
    }

    # SRAM macro sideband: bank 0 uses un-suffixed names, banks 1..31 use
    # `bore_<bank>_<field>` (design spec port inventory, 32 x 7 = 224 ports).
    sram_sideband = []
    for bank in range(NUM_BANKS):
        prefix = "sigFromSrams_bore_" if bank == 0 else f"sigFromSrams_bore_{bank}_"
        sram_sideband.append(
            {
                "ram_hold": _field(prefix + "ram_hold", 1, "in", "sideband_control"),
                "ram_bypass": _field(prefix + "ram_bypass", 1, "in", "sideband_control"),
                "ram_bp_clken": _field(prefix + "ram_bp_clken", 1, "in", "sideband_control"),
                "ram_aux_clk": _field(prefix + "ram_aux_clk", 1, "in", "sideband_control"),
                "ram_aux_ckbp": _field(prefix + "ram_aux_ckbp", 1, "in", "sideband_control"),
                "ram_mcp_hold": _field(prefix + "ram_mcp_hold", 1, "in", "sideband_control"),
                "cgen": _field(prefix + "cgen", 1, "in", "sideband_control"),
            }
        )
    schema["sram_sideband"] = sram_sideband
    return schema


_SCHEMA = _build_schema()
PORT_SPECS: Mapping[str, PortSpec] = MappingProxyType(_SPECS)


def _is_port(obj: Any) -> bool:
    return all(
        callable(getattr(obj, name, None))
        for name in ("IsInIO", "IsOutIO", "W", "BindNativeData")
    )


def discover_dut_ports(dut: Any) -> dict[str, Any]:
    """Return the real exported DUT ports keyed by their generated names."""
    ports: dict[str, Any] = {}
    for name, value in vars(dut).items():
        if _is_port(value):
            ports[name] = value
    if not ports:
        for name in dir(dut):
            if name.startswith("__"):
                continue
            value = getattr(dut, name, None)
            if _is_port(value):
                ports[name] = value
    return ports


def validate_ports(dut: Any) -> dict[str, Any]:
    """Check field existence, direction, width and unique claim against the DUT.

    Any missing expected port, unclaimed exported port, width/direction mismatch
    or duplicate port claim raises `BundleContractError`; nothing is padded or
    silently ignored.
    """
    actual = discover_dut_ports(dut)
    missing = sorted(set(PORT_SPECS) - set(actual))
    unclaimed = sorted(set(actual) - set(PORT_SPECS))
    problems: list[str] = []
    if missing:
        problems.append(f"missing exported DUT ports ({len(missing)}): {missing[:16]}")
    if unclaimed:
        problems.append(f"unclaimed exported DUT ports ({len(unclaimed)}): {unclaimed[:16]}")
    for name in sorted(set(actual) & set(PORT_SPECS)):
        spec = PORT_SPECS[name]
        port = actual[name]
        width = signal_width(port)
        if width != spec.width:
            problems.append(f"{name}: width expected={spec.width} actual={width}")
        if bool(port.IsOutIO()):
            direction = "out"
        elif bool(port.IsInIO()):
            direction = "in"
        else:
            direction = "unknown"
        if direction != spec.direction:
            problems.append(f"{name}: direction expected={spec.direction} actual={direction}")
    if problems:
        raise BundleContractError("; ".join(problems))
    return actual


def bind_dut_bundle(dut: Any) -> Bundle:
    """Bind all real DUT ports into one nested Toffee Bundle after validation."""
    validate_ports(dut)
    bundle = Bundle.bind(dut, _SCHEMA, path="bda")
    identities: dict[tuple[str, int], str] = {}
    leaves = list(bundle.leaves())
    for path, signal in leaves:
        identity = signal_identity(signal)
        if identity in identities:
            raise BundleContractError(
                f"duplicate ownership: {path} aliases {identities[identity]} "
                f"(identity={identity})"
            )
        identities[identity] = path
    if len(leaves) != len(PORT_SPECS):
        raise BundleContractError(
            f"bundle leaf count mismatch: expected={len(PORT_SPECS)} actual={len(leaves)}"
        )
    return bundle


def ownership_table() -> Mapping[str, str]:
    """Return port name -> single owning component role."""
    return MappingProxyType({name: spec.owner for name, spec in PORT_SPECS.items()})


def ports_owned_by(owner: str) -> list[str]:
    return sorted(name for name, spec in PORT_SPECS.items() if spec.owner == owner)
