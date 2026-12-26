"""Port bindings for the HPTW test environment.

Every physical port of the generated HPTW package is bound exactly once by
logical channel.  Widths are read from the current package; the specification
widths are kept separately so an independent width test can report a clipped
port without blocking the functional path.
"""

from __future__ import annotations

import json
from collections import OrderedDict

from toffee import Bundle


# name: (direction, specification width)
# Specification: HPTW/component_spec.md appendix A and HPTW/rtl/HPTW.sv:46-124.
SPEC_PORTS = OrderedDict(
    [
        ("clock", ("in", 1)),
        ("reset", ("in", 1)),
        ("io_sfence_valid", ("in", 1)),
        ("io_csr_satp_changed", ("in", 1)),
        ("io_csr_vsatp_changed", ("in", 1)),
        ("io_csr_hgatp_mode", ("in", 4)),
        ("io_csr_hgatp_vmid", ("in", 16)),
        ("io_csr_hgatp_ppn", ("in", 44)),
        ("io_csr_hgatp_changed", ("in", 1)),
        ("io_csr_mbmc_BME", ("in", 1)),
        ("io_csr_mbmc_CMODE", ("in", 1)),
        ("io_csr_priv_virtChanged", ("in", 1)),
        ("io_csr_mPBMTE", ("in", 1)),
        ("io_req_ready", ("out", 1)),
        ("io_req_valid", ("in", 1)),
        ("io_req_bits_source", ("in", 2)),
        ("io_req_bits_id", ("in", 3)),
        ("io_req_bits_gvpn", ("in", 38)),
        ("io_req_bits_ppn", ("in", 36)),
        ("io_req_bits_l3Hit", ("in", 1)),
        ("io_req_bits_l2Hit", ("in", 1)),
        ("io_req_bits_l1Hit", ("in", 1)),
        ("io_req_bits_bypassed", ("in", 1)),
        ("io_req_bits_bitmapCheck_jmp_bitmap_check", ("in", 1)),
        ("io_req_bits_bitmapCheck_pte", ("in", 64)),
        ("io_req_bits_bitmapCheck_ptes_0", ("in", 64)),
        ("io_req_bits_bitmapCheck_ptes_1", ("in", 64)),
        ("io_req_bits_bitmapCheck_ptes_2", ("in", 64)),
        ("io_req_bits_bitmapCheck_ptes_3", ("in", 64)),
        ("io_req_bits_bitmapCheck_ptes_4", ("in", 64)),
        ("io_req_bits_bitmapCheck_ptes_5", ("in", 64)),
        ("io_req_bits_bitmapCheck_ptes_6", ("in", 64)),
        ("io_req_bits_bitmapCheck_ptes_7", ("in", 64)),
        ("io_req_bits_bitmapCheck_hitway", ("in", 4)),
        ("io_req_bits_bitmapCheck_fromSP", ("in", 1)),
        ("io_req_bits_bitmapCheck_SPlevel", ("in", 2)),
        ("io_resp_ready", ("in", 1)),
        ("io_resp_valid", ("out", 1)),
        ("io_resp_bits_resp_entry_tag", ("out", 38)),
        ("io_resp_bits_resp_entry_vmid", ("out", 14)),
        ("io_resp_bits_resp_entry_n", ("out", 1)),
        ("io_resp_bits_resp_entry_pbmt", ("out", 2)),
        ("io_resp_bits_resp_entry_ppn", ("out", 38)),
        ("io_resp_bits_resp_entry_perm_d", ("out", 1)),
        ("io_resp_bits_resp_entry_perm_a", ("out", 1)),
        ("io_resp_bits_resp_entry_perm_x", ("out", 1)),
        ("io_resp_bits_resp_entry_perm_w", ("out", 1)),
        ("io_resp_bits_resp_entry_perm_r", ("out", 1)),
        ("io_resp_bits_resp_entry_level", ("out", 2)),
        ("io_resp_bits_resp_gpf", ("out", 1)),
        ("io_resp_bits_resp_gaf", ("out", 1)),
        ("io_resp_bits_id", ("out", 4)),
        ("io_mem_req_ready", ("in", 1)),
        ("io_mem_req_valid", ("out", 1)),
        ("io_mem_req_bits_addr", ("out", 48)),
        ("io_mem_req_bits_hptw_bypassed", ("out", 1)),
        ("io_mem_resp_valid", ("in", 1)),
        ("io_mem_resp_bits", ("in", 64)),
        ("io_mem_mask", ("in", 1)),
        ("io_refill_req_info_vpn", ("out", 38)),
        ("io_refill_req_info_source", ("out", 2)),
        ("io_refill_level", ("out", 2)),
        ("io_pmp_req_bits_addr", ("out", 48)),
        ("io_pmp_resp_ld", ("in", 1)),
        ("io_pmp_resp_mmio", ("in", 1)),
        ("io_bitmap_req_ready", ("in", 1)),
        ("io_bitmap_req_valid", ("out", 1)),
        ("io_bitmap_req_bits_bmppn", ("out", 36)),
        ("io_bitmap_req_bits_vpn", ("out", 38)),
        ("io_bitmap_req_bits_level", ("out", 2)),
        ("io_bitmap_req_bits_way_info", ("out", 4)),
        ("io_bitmap_req_bits_hptw_bypassed", ("out", 1)),
        ("io_bitmap_req_bits_n", ("out", 1)),
        ("io_bitmap_resp_ready", ("out", 1)),
        ("io_bitmap_resp_valid", ("in", 1)),
        ("io_bitmap_resp_bits_cf", ("in", 1)),
        ("io_l0_way_info", ("in", 4)),
    ]
)


INPUT_GROUPS = OrderedDict(
    [
        (
            "ctl",
            OrderedDict(
                [
                    ("reset", "reset"),
                    ("sfence_valid", "io_sfence_valid"),
                    ("csr_satp_changed", "io_csr_satp_changed"),
                    ("csr_vsatp_changed", "io_csr_vsatp_changed"),
                    ("csr_hgatp_changed", "io_csr_hgatp_changed"),
                    ("csr_priv_virtChanged", "io_csr_priv_virtChanged"),
                ]
            ),
        ),
        (
            "cfg",
            OrderedDict(
                [
                    ("hgatp_mode", "io_csr_hgatp_mode"),
                    ("hgatp_vmid", "io_csr_hgatp_vmid"),
                    ("hgatp_ppn", "io_csr_hgatp_ppn"),
                    ("mbmc_BME", "io_csr_mbmc_BME"),
                    ("mbmc_CMODE", "io_csr_mbmc_CMODE"),
                    ("mPBMTE", "io_csr_mPBMTE"),
                ]
            ),
        ),
        (
            "req",
            OrderedDict(
                [
                    ("valid", "io_req_valid"),
                    ("source", "io_req_bits_source"),
                    ("id", "io_req_bits_id"),
                    ("gvpn", "io_req_bits_gvpn"),
                    ("ppn", "io_req_bits_ppn"),
                    ("l3Hit", "io_req_bits_l3Hit"),
                    ("l2Hit", "io_req_bits_l2Hit"),
                    ("l1Hit", "io_req_bits_l1Hit"),
                    ("bypassed", "io_req_bits_bypassed"),
                    ("jump", "io_req_bits_bitmapCheck_jmp_bitmap_check"),
                    ("pte", "io_req_bits_bitmapCheck_pte"),
                    ("ptes_0", "io_req_bits_bitmapCheck_ptes_0"),
                    ("ptes_1", "io_req_bits_bitmapCheck_ptes_1"),
                    ("ptes_2", "io_req_bits_bitmapCheck_ptes_2"),
                    ("ptes_3", "io_req_bits_bitmapCheck_ptes_3"),
                    ("ptes_4", "io_req_bits_bitmapCheck_ptes_4"),
                    ("ptes_5", "io_req_bits_bitmapCheck_ptes_5"),
                    ("ptes_6", "io_req_bits_bitmapCheck_ptes_6"),
                    ("ptes_7", "io_req_bits_bitmapCheck_ptes_7"),
                    ("hitway", "io_req_bits_bitmapCheck_hitway"),
                    ("fromSP", "io_req_bits_bitmapCheck_fromSP"),
                    ("SPlevel", "io_req_bits_bitmapCheck_SPlevel"),
                ]
            ),
        ),
        ("resp_ready", OrderedDict([("ready", "io_resp_ready")])),
        (
            "mem",
            OrderedDict(
                [
                    ("req_ready", "io_mem_req_ready"),
                    ("resp_valid", "io_mem_resp_valid"),
                    ("resp_bits", "io_mem_resp_bits"),
                    ("mask", "io_mem_mask"),
                ]
            ),
        ),
        (
            "pmp",
            OrderedDict(
                [
                    ("resp_ld", "io_pmp_resp_ld"),
                    ("resp_mmio", "io_pmp_resp_mmio"),
                ]
            ),
        ),
        (
            "bitmap",
            OrderedDict(
                [
                    ("req_ready", "io_bitmap_req_ready"),
                    ("resp_valid", "io_bitmap_resp_valid"),
                    ("resp_cf", "io_bitmap_resp_bits_cf"),
                ]
            ),
        ),
        ("way", OrderedDict([("l0_way_info", "io_l0_way_info")])),
    ]
)


OUTPUT_GROUPS = OrderedDict(
    [
        ("req_ready", OrderedDict([("ready", "io_req_ready")])),
        (
            "mem_req",
            OrderedDict(
                [
                    ("valid", "io_mem_req_valid"),
                    ("addr", "io_mem_req_bits_addr"),
                    ("hptw_bypassed", "io_mem_req_bits_hptw_bypassed"),
                ]
            ),
        ),
        (
            "refill",
            OrderedDict(
                [
                    ("vpn", "io_refill_req_info_vpn"),
                    ("source", "io_refill_req_info_source"),
                    ("level", "io_refill_level"),
                ]
            ),
        ),
        ("pmp_req", OrderedDict([("addr", "io_pmp_req_bits_addr")])),
        (
            "bitmap_req",
            OrderedDict(
                [
                    ("valid", "io_bitmap_req_valid"),
                    ("bmppn", "io_bitmap_req_bits_bmppn"),
                    ("vpn", "io_bitmap_req_bits_vpn"),
                    ("level", "io_bitmap_req_bits_level"),
                    ("way_info", "io_bitmap_req_bits_way_info"),
                    ("hptw_bypassed", "io_bitmap_req_bits_hptw_bypassed"),
                    ("n", "io_bitmap_req_bits_n"),
                ]
            ),
        ),
        ("bitmap_resp_ready", OrderedDict([("ready", "io_bitmap_resp_ready")])),
        (
            "resp",
            OrderedDict(
                [
                    ("valid", "io_resp_valid"),
                    ("tag", "io_resp_bits_resp_entry_tag"),
                    ("vmid", "io_resp_bits_resp_entry_vmid"),
                    ("n", "io_resp_bits_resp_entry_n"),
                    ("pbmt", "io_resp_bits_resp_entry_pbmt"),
                    ("ppn", "io_resp_bits_resp_entry_ppn"),
                    ("perm_d", "io_resp_bits_resp_entry_perm_d"),
                    ("perm_a", "io_resp_bits_resp_entry_perm_a"),
                    ("perm_x", "io_resp_bits_resp_entry_perm_x"),
                    ("perm_w", "io_resp_bits_resp_entry_perm_w"),
                    ("perm_r", "io_resp_bits_resp_entry_perm_r"),
                    ("level", "io_resp_bits_resp_entry_level"),
                    ("gpf", "io_resp_bits_resp_gpf"),
                    ("gaf", "io_resp_bits_resp_gaf"),
                    ("id", "io_resp_bits_id"),
                ]
            ),
        ),
    ]
)


class PortBindingError(RuntimeError):
    """Raised when the bound wrapper does not match the real DUT ports."""


def _flatten_groups(groups):
    flat = OrderedDict()
    for group, fields in groups.items():
        for logical, physical in fields.items():
            flat[f"{group}.{logical}"] = physical
    return flat


class HptwBundle:
    """Bind the real HPTW ports by logical channel and validate the binding."""

    def __init__(self, dut):
        self.dut = dut
        self.clock_pin = dut.clock
        self.metadata_raw = self._read_metadata(dut)

        self.inputs = OrderedDict(
            (group, Bundle.bind(dut, schema)) for group, schema in INPUT_GROUPS.items()
        )
        self.outputs = OrderedDict(
            (group, Bundle.bind(dut, schema)) for group, schema in OUTPUT_GROUPS.items()
        )
        for bundle in self.inputs.values():
            for leaf in bundle.values():
                leaf.AsImmWrite()

        self._input_ports = _flatten_groups(INPUT_GROUPS)
        self._output_ports = _flatten_groups(OUTPUT_GROUPS)
        self.actual_widths = OrderedDict()
        self.width_mismatches = OrderedDict()
        self._validate()

    @staticmethod
    def _read_metadata(dut):
        try:
            raw = dut.xcfg.Metadata("ports")
        except Exception as exc:  # pragma: no cover - diagnostic only
            return {"error": repr(exc)}
        if isinstance(raw, (str, bytes)):
            try:
                return json.loads(raw)
            except Exception:
                return raw if isinstance(raw, str) else raw.decode("utf-8", "replace")
        return raw

    def _validate(self):
        bound_physical = list(self._input_ports.values()) + list(
            self._output_ports.values()
        )
        if len(set(bound_physical)) != len(bound_physical):
            raise PortBindingError("a physical port is bound more than once")

        expected_physical = set(SPEC_PORTS)
        bound_set = set(bound_physical) | {"clock"}
        missing = expected_physical - bound_set
        extra = bound_set - expected_physical
        if missing:
            raise PortBindingError(f"unbound physical ports: {sorted(missing)}")
        if extra:
            raise PortBindingError(f"unknown bound ports: {sorted(extra)}")

        port_keys = set(self.dut.xport.GetKeys())
        key_missing = expected_physical - port_keys
        key_extra = port_keys - expected_physical
        if key_missing or key_extra:
            raise PortBindingError(
                f"real port keys differ: missing={sorted(key_missing)} extra={sorted(key_extra)}"
            )

        self._check_pin("clock", "clock", "in")
        for logical, physical in self._input_ports.items():
            self._check_pin(logical, physical, "in")
        for logical, physical in self._output_ports.items():
            self._check_pin(logical, physical, "out")

        if isinstance(self.metadata_raw, str):
            for physical in expected_physical:
                if physical not in self.metadata_raw:
                    raise PortBindingError(
                        f"port metadata does not mention physical port {physical}"
                    )
        elif isinstance(self.metadata_raw, dict) and "error" in self.metadata_raw:
            raise PortBindingError(
                f"cannot read Picker port metadata: {self.metadata_raw['error']}"
            )

    def _check_pin(self, logical, physical, direction):
        if not hasattr(self.dut, physical):
            raise PortBindingError(f"missing DUT attribute for {physical}")
        pin = getattr(self.dut, physical)
        if direction == "in" and not pin.IsInIO():
            raise PortBindingError(f"{physical} is not an input pin")
        if direction == "out" and not pin.IsOutIO():
            raise PortBindingError(f"{physical} is not an output pin")
        if pin.IsBiIO():
            raise PortBindingError(f"{physical} has bidirectional direction")

        width = int(pin.mWidth)
        self.actual_widths[physical] = width
        spec_dir, spec_width = SPEC_PORTS[physical]
        if spec_dir != direction:
            raise PortBindingError(
                f"{physical} direction mismatch: spec={spec_dir} binding={direction}"
            )
        if width != spec_width:
            self.width_mismatches[physical] = {
                "logical": logical,
                "spec_width": spec_width,
                "actual_width": width,
            }

    def sample_outputs(self):
        """Capture one immutable snapshot of every output channel at this phase."""
        return OrderedDict(
            (group, bundle.sample()) for group, bundle in self.outputs.items()
        )

    def width_report(self):
        return {
            "bound_ports": len(self.actual_widths),
            "spec_widths": {name: width for name, (_, width) in SPEC_PORTS.items()},
            "actual_widths": dict(self.actual_widths),
            "mismatches": dict(self.width_mismatches),
        }

    def drive_inputs(self, values):
        """Drive one complete input group mapping through Bundle.drive."""
        for group, fields in values.items():
            if group not in self.inputs:
                raise PortBindingError(f"unknown input group {group!r}")
            self.inputs[group].drive(fields)
