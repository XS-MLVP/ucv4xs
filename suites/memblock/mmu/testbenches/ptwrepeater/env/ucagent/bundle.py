"""Explicit Bundle wrappers for the PTWRepeaterNB top-level ports.

Every field names its real Picker port and its specification width. Binding is
checked against the generated port metadata and against each pin's direction so
that a missing, renamed, truncated or direction-flipped port fails at setup
rather than silently defaulting to zero.
"""

from __future__ import annotations

import json

from toffee import Bundle, Field


RESPONSE_FIELDS = (
    ("s2xlate", 2),
    ("s1_entry_tag", 35),
    ("s1_entry_asid", 16),
    ("s1_entry_vmid", 14),
    ("s1_entry_n", 1),
    ("s1_entry_pbmt", 2),
    ("s1_entry_perm_d", 1),
    ("s1_entry_perm_a", 1),
    ("s1_entry_perm_g", 1),
    ("s1_entry_perm_u", 1),
    ("s1_entry_perm_x", 1),
    ("s1_entry_perm_w", 1),
    ("s1_entry_perm_r", 1),
    ("s1_entry_level", 2),
    ("s1_entry_v", 1),
    ("s1_entry_ppn", 41),
    ("s1_addr_low", 3),
    ("s1_ppn_low_0", 3),
    ("s1_ppn_low_1", 3),
    ("s1_ppn_low_2", 3),
    ("s1_ppn_low_3", 3),
    ("s1_ppn_low_4", 3),
    ("s1_ppn_low_5", 3),
    ("s1_ppn_low_6", 3),
    ("s1_ppn_low_7", 3),
    ("s1_valididx_0", 1),
    ("s1_valididx_1", 1),
    ("s1_valididx_2", 1),
    ("s1_valididx_3", 1),
    ("s1_valididx_4", 1),
    ("s1_valididx_5", 1),
    ("s1_valididx_6", 1),
    ("s1_valididx_7", 1),
    ("s1_pteidx_0", 1),
    ("s1_pteidx_1", 1),
    ("s1_pteidx_2", 1),
    ("s1_pteidx_3", 1),
    ("s1_pteidx_4", 1),
    ("s1_pteidx_5", 1),
    ("s1_pteidx_6", 1),
    ("s1_pteidx_7", 1),
    ("s1_pf", 1),
    ("s1_af", 1),
    ("s2_entry_tag", 38),
    ("s2_entry_vmid", 14),
    ("s2_entry_n", 1),
    ("s2_entry_pbmt", 2),
    ("s2_entry_ppn", 38),
    ("s2_entry_perm_d", 1),
    ("s2_entry_perm_a", 1),
    ("s2_entry_perm_x", 1),
    ("s2_entry_perm_w", 1),
    ("s2_entry_perm_r", 1),
    ("s2_entry_level", 2),
    ("s2_gpf", 1),
    ("s2_gaf", 1),
)

RESPONSE_WIDTHS = dict(RESPONSE_FIELDS)

INV_FIELDS = (
    ("sfence", "io_sfence_valid"),
    ("satp", "io_csr_satp_changed"),
    ("vsatp", "io_csr_vsatp_changed"),
    ("hgatp", "io_csr_hgatp_changed"),
    ("privvirt", "io_csr_priv_virtChanged"),
)

INV_NAMES = tuple(name for name, _ in INV_FIELDS)

RESPONSE_BITS = 268


def _resp_port_map(prefix: str) -> dict[str, str]:
    return {name: prefix + name for name, _ in RESPONSE_FIELDS}


def input_ports() -> dict[str, object]:
    return {
        "reset": "reset",
        "inv": {name: port for name, port in INV_FIELDS},
        "qi": {
            "valid": "io_tlb_req_0_valid",
            "vpn": "io_tlb_req_0_bits_vpn",
            "s2xlate": "io_tlb_req_0_bits_s2xlate",
        },
        "ri": {
            "valid": "io_ptw_resp_valid",
            **_resp_port_map("io_ptw_resp_bits_"),
        },
        "sink": {
            "qo_ready": "io_ptw_req_0_ready",
            "ro_ready": "io_tlb_resp_ready",
        },
    }


def output_ports() -> dict[str, object]:
    return {
        "qi_ready": "io_tlb_req_0_ready",
        "qo": {
            "valid": "io_ptw_req_0_valid",
            "vpn": "io_ptw_req_0_bits_vpn",
            "s2xlate": "io_ptw_req_0_bits_s2xlate",
        },
        "ri_ready": "io_ptw_resp_ready",
        "ro": {
            "valid": "io_tlb_resp_valid",
            **_resp_port_map("io_tlb_resp_bits_"),
        },
    }


INPUT_WIDTHS = {
    "reset": 1,
    "io_sfence_valid": 1,
    "io_csr_satp_changed": 1,
    "io_csr_vsatp_changed": 1,
    "io_csr_hgatp_changed": 1,
    "io_csr_priv_virtChanged": 1,
    "io_tlb_req_0_valid": 1,
    "io_tlb_req_0_bits_vpn": 38,
    "io_tlb_req_0_bits_s2xlate": 2,
    "io_ptw_req_0_ready": 1,
    "io_tlb_resp_ready": 1,
    "io_ptw_resp_valid": 1,
    **{f"io_ptw_resp_bits_{name}": width for name, width in RESPONSE_FIELDS},
}

OUTPUT_WIDTHS = {
    "io_tlb_req_0_ready": 1,
    "io_ptw_req_0_valid": 1,
    "io_ptw_req_0_bits_vpn": 38,
    "io_ptw_req_0_bits_s2xlate": 2,
    "io_ptw_resp_ready": 1,
    "io_tlb_resp_valid": 1,
    **{f"io_tlb_resp_bits_{name}": width for name, width in RESPONSE_FIELDS},
}


def _ports_to_schema(ports: dict[str, object], widths: dict[str, int]) -> dict[str, object]:
    schema = {}
    for key, value in ports.items():
        if isinstance(value, dict):
            schema[key] = _ports_to_schema(value, widths)
        else:
            schema[key] = Field(value, width=widths[value])
    return schema


def input_schema() -> dict[str, object]:
    """All testbench-driven pins, including reset and INV sources."""
    return _ports_to_schema(input_ports(), INPUT_WIDTHS)


def output_schema() -> dict[str, object]:
    """All DUT-driven pins, including both ready signals and output payloads."""
    return _ports_to_schema(output_ports(), OUTPUT_WIDTHS)


def _walk_ports(schema: dict[str, object], path: str = ""):
    for key, value in schema.items():
        name = f"{path}.{key}" if path else key
        if isinstance(value, dict):
            yield from _walk_ports(value, name)
        else:
            yield name, value


def response_values(fields: dict[str, int] | None = None) -> dict[str, int]:
    """Build a complete response payload dict with explicit widths."""
    values = {name: 0 for name, _ in RESPONSE_FIELDS}
    if fields:
        unknown = set(fields) - set(values)
        if unknown:
            raise ValueError(f"unknown response fields: {sorted(unknown)}")
        values.update(fields)
    for name, width in RESPONSE_FIELDS:
        value = values[name]
        if type(value) is not int or not 0 <= value < (1 << width):
            raise ValueError(f"invalid response {name}={value!r} for width {width}")
    return values


def inv_values(mask: int = 0, **selected) -> dict[str, int]:
    values = {name: (mask >> i) & 1 for i, name in enumerate(INV_NAMES)}
    for name, value in selected.items():
        if name not in values:
            raise ValueError(f"unknown INV source {name!r}")
        if value not in (0, 1):
            raise ValueError(f"invalid INV {name}={value!r}")
        values[name] = value
    return values


def input_values(
    *,
    reset: int = 0,
    inv: dict[str, int] | int = 0,
    qi: dict[str, int] | None = None,
    ri: dict[str, int] | None = None,
    qo_ready: int = 0,
    ro_ready: int = 0,
) -> dict[str, object]:
    """Build the complete input payload for one driven cycle."""
    qi_value = {"valid": 0, "vpn": 0, "s2xlate": 0}
    if qi is not None:
        unknown = set(qi) - set(qi_value)
        missing = set(qi_value) - set(qi)
        if unknown or missing:
            raise ValueError(
                f"qi fields must be complete; missing={sorted(missing)} unknown={sorted(unknown)}"
            )
        qi_value.update(qi)
    if type(qi_value["vpn"]) is not int or not 0 <= qi_value["vpn"] < (1 << 38):
        raise ValueError(f"invalid vpn: {qi_value['vpn']!r}")
    if type(qi_value["s2xlate"]) is not int or not 0 <= qi_value["s2xlate"] < 4:
        raise ValueError(f"invalid s2xlate: {qi_value['s2xlate']!r}")
    if type(qi_value["valid"]) is not int or qi_value["valid"] not in (0, 1):
        raise ValueError(f"invalid qi valid: {qi_value['valid']!r}")

    if ri is not None:
        expected_ri = {"valid", *RESPONSE_WIDTHS}
        unknown = set(ri) - expected_ri
        missing = expected_ri - set(ri)
        if unknown or missing:
            raise ValueError(
                f"ri fields must be complete; missing={sorted(missing)} unknown={sorted(unknown)}"
            )
        valid = ri["valid"]
        if type(valid) is not int or valid not in (0, 1):
            raise ValueError(f"invalid ri valid: {valid!r}")
        ri_fields = response_values({k: v for k, v in ri.items() if k != "valid"})
        ri_fields["valid"] = valid
    else:
        ri_fields = response_values()
        ri_fields["valid"] = 0

    if type(inv) is int:
        inv_map = inv_values(inv)
    elif isinstance(inv, dict):
        inv_map = inv_values(**inv)
    else:
        raise ValueError(f"invalid INV source: {inv!r}")
    for name, value in (("reset", reset), ("qo_ready", qo_ready), ("ro_ready", ro_ready)):
        if type(value) is not int or value not in (0, 1):
            raise ValueError(f"invalid control {name}: {value!r}")
    return {
        "reset": reset,
        "inv": inv_map,
        "qi": qi_value,
        "ri": ri_fields,
        "sink": {"qo_ready": qo_ready, "ro_ready": ro_ready},
    }


class PinMap:
    """Bind real pins by name, width and direction; never fill missing fields."""

    def __init__(self, dut):
        import xspcomm as xsp

        self.dut = dut
        self.clock = dut.clock
        self.inputs = Bundle.bind(dut, input_schema(), path="ptwrepeater.inputs")
        self.outputs = Bundle.bind(dut, output_schema(), path="ptwrepeater.outputs")
        self.reset = self.inputs.reset
        self.inv = self.inputs.inv
        self.qi = self.inputs.qi
        self.ri = self.inputs.ri
        self.sink = self.inputs.sink
        self.qo_ready = self.inputs.sink.qo_ready
        self.ro_ready = self.inputs.sink.ro_ready
        self.qi_ready = self.outputs.qi_ready
        self.qo = self.outputs.qo
        self.ri_ready = self.outputs.ri_ready
        self.ro = self.outputs.ro
        self._verify(xsp, input_ports(), xsp.XData.In)
        self._verify(xsp, output_ports(), xsp.XData.Out)
        self._verify_completeness()

    def use_immediate_writes(self) -> None:
        """Make driven inputs take effect at the drive call, not a later edge."""
        for _, port in _walk_ports(input_ports()):
            getattr(self.dut, port).AsImmWrite()

    def _verify(self, xsp, ports, expected_dir) -> None:
        for path, port in _walk_ports(ports):
            pin = getattr(self.dut, port, None)
            if pin is None:
                raise ValueError(f"port {port} for {path} is missing from {type(self.dut).__name__}")
            if pin.mIOType != expected_dir:
                raise ValueError(f"{path} binds {port} with wrong direction {pin.mIOType}")

    def _verify_completeness(self) -> None:
        bound = {"clock"}
        bound.update(port for _, port in _walk_ports(input_ports()))
        bound.update(port for _, port in _walk_ports(output_ports()))
        actual = set()
        try:
            metadata = json.loads(self.dut.xcfg.Metadata("ports"))
        except Exception:
            metadata = None
        if isinstance(metadata, dict):
            for item in metadata.get("ports", metadata.values()):
                if isinstance(item, dict) and "name" in item:
                    actual.add(item["name"])
        if not actual:
            try:
                actual = {str(name) for name in self.dut.GetXPort().GetKeys()}
            except Exception as exc:
                raise ValueError(f"cannot enumerate DUT port metadata: {exc}") from exc
        missing = actual - bound
        extra = bound - actual
        if missing or extra:
            raise ValueError(
                f"bundle port coverage mismatch: unbound={sorted(missing)} unknown={sorted(extra)}"
            )

    def snapshot(self):
        return self.outputs.sample()
