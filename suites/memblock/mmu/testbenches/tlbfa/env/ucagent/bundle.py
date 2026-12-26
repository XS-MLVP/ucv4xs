"""Port binding for the real TLBFA Picker DUT.

All 102 exported ports from TLBFA/component_spec.md appendix A are described
with direction and width.  Binding validates presence, direction and width
against the actual generated DUT before creating channel-level Toffee Bundles;
a missing or mismatched field is an error and is never silently zero-filled.
"""

from __future__ import annotations

from dataclasses import dataclass

from toffee import Bundle, Field

from suites.memblock.mmu.testbenches.tlbfa.env.ucagent.transactions import (
    FILL_SCALAR_FIELDS,
    FILL_SCALAR_WIDTHS,
    G_PERM_FIELDS,
    PERM_FIELDS,
)


class BundleBindingError(RuntimeError):
    """Raised when the actual DUT does not match the interface contract."""


@dataclass(frozen=True)
class PortSpec:
    group: str
    field: str
    port: str
    direction: str
    width: int


def _build_port_specs() -> tuple[PortSpec, ...]:
    specs: list[PortSpec] = []

    def add(group, field, port, direction, width):
        specs.append(PortSpec(group, field, port, direction, width))

    add("timing", "clock", "clock", "in", 1)
    add("timing", "reset", "reset", "in", 1)

    for field, width in (
        ("satp_asid", 16),
        ("vsatp_asid", 16),
        ("hgatp_vmid", 16),
        ("mbmc_BME", 1),
        ("mbmc_CMODE", 1),
        ("priv_fenceVirt", 1),
        ("pfRefresh_enable", 1),
    ):
        add("context", field, f"io_csr_{field}", "in", width)

    add("lookup", "valid", "io_r_req_0_valid", "in", 1)
    add("lookup", "vpn", "io_r_req_0_bits_vpn", "in", 38)
    add("lookup", "s2xlate", "io_r_req_0_bits_s2xlate", "in", 2)

    add("sfence", "valid", "io_sfence_valid", "in", 1)
    add("sfence", "rs1", "io_sfence_bits_rs1", "in", 1)
    add("sfence", "rs2", "io_sfence_bits_rs2", "in", 1)
    add("sfence", "addr", "io_sfence_bits_addr", "in", 50)
    add("sfence", "id", "io_sfence_bits_id", "in", 16)
    add("sfence", "hv", "io_sfence_bits_hv", "in", 1)
    add("sfence", "hg", "io_sfence_bits_hg", "in", 1)

    add("pfclear", "pf_clear", "io_pfClear", "in", 1)

    add("fill", "valid", "io_w_valid", "in", 1)
    add("fill", "wayIdx", "io_w_bits_wayIdx", "in", 6)
    add("fill", "s2xlate", "io_w_bits_data_s2xlate", "in", 2)
    for field in FILL_SCALAR_FIELDS:
        add("fill", field, f"io_w_bits_data_{field}", "in", FILL_SCALAR_WIDTHS[field])
    for i in range(8):
        add("fill", f"s1_ppn_low_{i}", f"io_w_bits_data_s1_ppn_low_{i}", "in", 3)
        add("fill", f"s1_valididx_{i}", f"io_w_bits_data_s1_valididx_{i}", "in", 1)
        add("fill", f"s1_pteidx_{i}", f"io_w_bits_data_s1_pteidx_{i}", "in", 1)

    add("result", "hit", "io_r_resp_0_bits_hit", "out", 1)
    add("result", "ppn", "io_r_resp_0_bits_ppn_0", "out", 36)
    add("result", "pbmt", "io_r_resp_0_bits_pbmt_0", "out", 2)
    add("result", "g_pbmt", "io_r_resp_0_bits_g_pbmt_0", "out", 2)
    for name in PERM_FIELDS:
        add("result", f"perm_{name}", f"io_r_resp_0_bits_perm_0_{name}", "out", 1)
    for name in G_PERM_FIELDS:
        add("result", f"g_perm_{name}", f"io_r_resp_0_bits_g_perm_0_{name}", "out", 1)
    add("result", "s2xlate", "io_r_resp_0_bits_s2xlate_0", "out", 2)
    add("result", "multi_hit", "io_multiHit", "out", 1)

    add("touch", "valid", "io_access_0_touch_ways_valid", "out", 1)
    add("touch", "bits", "io_access_0_touch_ways_bits", "out", 6)
    return tuple(specs)


PORT_SPECS: tuple[PortSpec, ...] = _build_port_specs()
EXPECTED_PORT_COUNT = 102

DRIVE_GROUPS = ("reset", "context", "lookup", "fill", "sfence", "pfclear")
SAMPLE_GROUPS = ("context", "lookup", "fill", "sfence", "pfclear")
OUTPUT_GROUPS = ("result", "touch")


@dataclass(frozen=True)
class BoundPorts:
    reset: Bundle
    context: Bundle
    lookup: Bundle
    fill: Bundle
    sfence: Bundle
    pfclear: Bundle
    result: Bundle
    touch: Bundle

    def sample_inputs(self) -> dict[str, object]:
        return {
            group: getattr(self, group).sample()
            for group in SAMPLE_GROUPS
        }


def _validate_pin(dut, spec: PortSpec):
    if not hasattr(dut, spec.port):
        raise BundleBindingError(
            f"missing TLBFA port {spec.port!r} for field {spec.group}.{spec.field}"
        )
    pin = getattr(dut, spec.port)
    is_in = getattr(pin, "IsInIO", None)
    is_out = getattr(pin, "IsOutIO", None)
    width_fn = getattr(pin, "W", None)
    if is_in is None or is_out is None or width_fn is None:
        raise BundleBindingError(
            f"TLBFA port {spec.port!r} exposes no direction/width metadata"
        )
    actual_in = bool(is_in())
    actual_out = bool(is_out())
    if spec.direction == "in" and not actual_in:
        raise BundleBindingError(f"port {spec.port!r} must be an input")
    if spec.direction == "out" and not actual_out:
        raise BundleBindingError(f"port {spec.port!r} must be an output")
    raw_width = int(getattr(pin, "mWidth", width_fn()))
    actual_width = raw_width + 1 if raw_width == 0 else raw_width
    if actual_width != spec.width:
        raise BundleBindingError(
            f"port {spec.port!r} width mismatch: expected {spec.width}, "
            f"got raw={raw_width} interpreted={actual_width}"
        )
    return pin


def _schema_for(group: str) -> dict[str, object]:
    specs = [spec for spec in PORT_SPECS if spec.group == group]
    if group == "reset":
        specs = [spec for spec in PORT_SPECS if spec.group == "timing" and spec.field == "reset"]
    return {spec.field: Field(spec.port, width=spec.width) for spec in specs}


def bind_ports(dut) -> BoundPorts:
    """Validate all 102 ports and bind the channel-level Bundles."""
    if len(PORT_SPECS) != EXPECTED_PORT_COUNT:
        raise BundleBindingError(
            f"internal port schema has {len(PORT_SPECS)} entries, expected {EXPECTED_PORT_COUNT}"
        )
    ports = [spec.port for spec in PORT_SPECS]
    if len(set(ports)) != len(ports):
        raise BundleBindingError("internal port schema contains duplicate port names")
    for spec in PORT_SPECS:
        _validate_pin(dut, spec)

    bundles = {}
    for group in DRIVE_GROUPS:
        bundles[group] = Bundle.bind(dut, _schema_for(group), path=f"tlbfa.{group}")
    for group in OUTPUT_GROUPS:
        bundles[group] = Bundle.bind(dut, _schema_for(group), path=f"tlbfa.{group}")
    return BoundPorts(**bundles)


def report_port_summary() -> dict[str, int]:
    counts: dict[str, int] = {}
    for spec in PORT_SPECS:
        counts[spec.group] = counts.get(spec.group, 0) + 1
    return counts
