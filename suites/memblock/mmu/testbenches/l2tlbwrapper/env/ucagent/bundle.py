"""Bundle wrappers binding L2TLBWrapper channels to the real DUT ports.

The wrapper records, per channel, the actual DUT port name, expected direction
and specification width.  Binding validates port presence, direction and single
driver ownership.  Actual readable widths are read from sampled LogicValues and
compared with the specification widths separately, so a width difference is
reported instead of being baked into initialization assumptions.
"""

from dataclasses import dataclass

from toffee import Bundle


@dataclass(frozen=True)
class PortSpec:
    field: str
    port: str
    direction: str
    width: int


def _p(field, port, direction, width):
    return PortSpec(field, port, direction, width)


def _response_payload(prefix):
    specs = [
        _p("s2xlate", prefix + "s2xlate", "out", 2),
        _p("s1_entry_tag", prefix + "s1_entry_tag", "out", 35),
        _p("s1_entry_asid", prefix + "s1_entry_asid", "out", 16),
        _p("s1_entry_vmid", prefix + "s1_entry_vmid", "out", 14),
        _p("s1_entry_n", prefix + "s1_entry_n", "out", 1),
        _p("s1_entry_pbmt", prefix + "s1_entry_pbmt", "out", 2),
        _p("s1_entry_perm_d", prefix + "s1_entry_perm_d", "out", 1),
        _p("s1_entry_perm_a", prefix + "s1_entry_perm_a", "out", 1),
        _p("s1_entry_perm_g", prefix + "s1_entry_perm_g", "out", 1),
        _p("s1_entry_perm_u", prefix + "s1_entry_perm_u", "out", 1),
        _p("s1_entry_perm_x", prefix + "s1_entry_perm_x", "out", 1),
        _p("s1_entry_perm_w", prefix + "s1_entry_perm_w", "out", 1),
        _p("s1_entry_perm_r", prefix + "s1_entry_perm_r", "out", 1),
        _p("s1_entry_level", prefix + "s1_entry_level", "out", 2),
        _p("s1_entry_v", prefix + "s1_entry_v", "out", 1),
        _p("s1_entry_ppn", prefix + "s1_entry_ppn", "out", 41),
        _p("s1_addr_low", prefix + "s1_addr_low", "out", 3),
    ]
    for i in range(8):
        specs.append(_p(f"s1_ppn_low_{i}", prefix + f"s1_ppn_low_{i}", "out", 3))
    for i in range(8):
        specs.append(_p(f"s1_valididx_{i}", prefix + f"s1_valididx_{i}", "out", 1))
    for i in range(8):
        specs.append(_p(f"s1_pteidx_{i}", prefix + f"s1_pteidx_{i}", "out", 1))
    specs.extend(
        [
            _p("s1_pf", prefix + "s1_pf", "out", 1),
            _p("s1_af", prefix + "s1_af", "out", 1),
            _p("s2_entry_tag", prefix + "s2_entry_tag", "out", 38),
            _p("s2_entry_vmid", prefix + "s2_entry_vmid", "out", 14),
            _p("s2_entry_n", prefix + "s2_entry_n", "out", 1),
            _p("s2_entry_pbmt", prefix + "s2_entry_pbmt", "out", 2),
            _p("s2_entry_ppn", prefix + "s2_entry_ppn", "out", 38),
            _p("s2_entry_perm_d", prefix + "s2_entry_perm_d", "out", 1),
            _p("s2_entry_perm_a", prefix + "s2_entry_perm_a", "out", 1),
            _p("s2_entry_perm_x", prefix + "s2_entry_perm_x", "out", 1),
            _p("s2_entry_perm_w", prefix + "s2_entry_perm_w", "out", 1),
            _p("s2_entry_perm_r", prefix + "s2_entry_perm_r", "out", 1),
            _p("s2_entry_level", prefix + "s2_entry_level", "out", 2),
            _p("s2_gpf", prefix + "s2_gpf", "out", 1),
            _p("s2_gaf", prefix + "s2_gaf", "out", 1),
        ]
    )
    return specs


_CSR_SPECS = [
    _p("satp_mode", "io_csr_tlb_satp_mode", "in", 4),
    _p("satp_asid", "io_csr_tlb_satp_asid", "in", 16),
    _p("satp_ppn", "io_csr_tlb_satp_ppn", "in", 44),
    _p("satp_changed", "io_csr_tlb_satp_changed", "in", 1),
    _p("vsatp_mode", "io_csr_tlb_vsatp_mode", "in", 4),
    _p("vsatp_asid", "io_csr_tlb_vsatp_asid", "in", 16),
    _p("vsatp_ppn", "io_csr_tlb_vsatp_ppn", "in", 44),
    _p("vsatp_changed", "io_csr_tlb_vsatp_changed", "in", 1),
    _p("hgatp_mode", "io_csr_tlb_hgatp_mode", "in", 4),
    _p("hgatp_vmid", "io_csr_tlb_hgatp_vmid", "in", 16),
    _p("hgatp_ppn", "io_csr_tlb_hgatp_ppn", "in", 44),
    _p("hgatp_changed", "io_csr_tlb_hgatp_changed", "in", 1),
    _p("mbmc_BME", "io_csr_tlb_mbmc_BME", "in", 1),
    _p("mbmc_CMODE", "io_csr_tlb_mbmc_CMODE", "in", 1),
    _p("mbmc_BCLEAR", "io_csr_tlb_mbmc_BCLEAR", "in", 1),
    _p("mbmc_BMA", "io_csr_tlb_mbmc_BMA", "in", 58),
    _p("priv_mxr", "io_csr_tlb_priv_mxr", "in", 1),
    _p("priv_sum", "io_csr_tlb_priv_sum", "in", 1),
    _p("priv_vmxr", "io_csr_tlb_priv_vmxr", "in", 1),
    _p("priv_vsum", "io_csr_tlb_priv_vsum", "in", 1),
    _p("priv_virt", "io_csr_tlb_priv_virt", "in", 1),
    _p("priv_virtChanged", "io_csr_tlb_priv_virtChanged", "in", 1),
    _p("priv_fenceVirt", "io_csr_tlb_priv_fenceVirt", "in", 1),
    _p("priv_spvp", "io_csr_tlb_priv_spvp", "in", 1),
    _p("priv_imode", "io_csr_tlb_priv_imode", "in", 2),
    _p("priv_dmode", "io_csr_tlb_priv_dmode", "in", 2),
    _p("priv_debug", "io_csr_tlb_priv_debug", "in", 1),
    _p("mPBMTE", "io_csr_tlb_mPBMTE", "in", 1),
    _p("hPBMTE", "io_csr_tlb_hPBMTE", "in", 1),
    _p("pfRefresh_enable", "io_csr_tlb_pfRefresh_enable", "in", 1),
    _p("pmm_mseccfg", "io_csr_tlb_pmm_mseccfg", "in", 2),
    _p("pmm_menvcfg", "io_csr_tlb_pmm_menvcfg", "in", 2),
    _p("pmm_henvcfg", "io_csr_tlb_pmm_henvcfg", "in", 2),
    _p("pmm_hstatus", "io_csr_tlb_pmm_hstatus", "in", 2),
    _p("pmm_senvcfg", "io_csr_tlb_pmm_senvcfg", "in", 2),
    _p("distributeCsr_w_valid", "io_csr_distributeCsr_w_valid", "in", 1),
    _p("distributeCsr_w_bits_addr", "io_csr_distributeCsr_w_bits_addr", "in", 12),
    _p("distributeCsr_w_bits_data", "io_csr_distributeCsr_w_bits_data", "in", 64),
]

_BORE_GROUP_SPECS = {
    "bore": {
        "array": 6,
        "all": 1,
        "req": 1,
        "ack": 1,
        "writeen": 1,
        "be": 2,
        "addr": 6,
        "indata": 90,
        "readen": 1,
        "addr_rd": 6,
        "outdata": 90,
    },
    "bore_1": {
        "array": 6,
        "all": 1,
        "req": 1,
        "ack": 1,
        "writeen": 1,
        "be": 1,
        "addr": 3,
        "indata": 131,
        "readen": 1,
        "addr_rd": 3,
        "outdata": 131,
    },
    "bore_2": {
        "array": 7,
        "all": 1,
        "req": 1,
        "ack": 1,
        "writeen": 1,
        "be": 2,
        "addr": 7,
        "indata": 114,
        "readen": 1,
        "addr_rd": 7,
        "outdata": 114,
    },
}

_SRAM_SIDEBAND_FIELDS = (
    "ram_hold",
    "ram_bypass",
    "ram_bp_clken",
    "ram_aux_clk",
    "ram_aux_ckbp",
    "ram_mcp_hold",
    "cgen",
)


def _bore_in_specs():
    specs = []
    for group, widths in _BORE_GROUP_SPECS.items():
        prefix = "boreChildrenBd_" + group + "_"
        for field, width in widths.items():
            if field in ("ack", "outdata"):
                continue
            specs.append(_p(f"{group}_{field}", prefix + field, "in", width))
    return specs


def _bore_out_specs():
    specs = []
    for group, widths in _BORE_GROUP_SPECS.items():
        prefix = "boreChildrenBd_" + group + "_"
        for field in ("ack", "outdata"):
            specs.append(_p(f"{group}_{field}", prefix + field, "out", widths[field]))
    return specs


def _sram_in_specs():
    specs = []
    for group in range(21):
        prefix = "sigFromSrams_bore" + ("" if group == 0 else f"_{group}") + "_"
        for field in _SRAM_SIDEBAND_FIELDS:
            specs.append(_p(f"bore{group}_{field}", prefix + field, "in", 1))
    specs.append(_p("cg_bore_cgen", "cg_bore_cgen", "in", 1))
    specs.append(_p("cg_bore_1_cgen", "cg_bore_1_cgen", "in", 1))
    return specs


CHANNEL_SPECS = {
    "clock_in": [
        _p("clock", "clock", "in", 1),
    ],
    "reset_in": [
        _p("reset", "reset", "in", 1),
    ],
    "q0_in": [
        _p("valid", "io_tlb_0_req_0_valid", "in", 1),
        _p("vpn", "io_tlb_0_req_0_bits_vpn", "in", 38),
        _p("s2xlate", "io_tlb_0_req_0_bits_s2xlate", "in", 2),
    ],
    "q0_out": [
        _p("ready", "io_tlb_0_req_0_ready", "out", 1),
    ],
    "q1_in": [
        _p("valid", "io_tlb_1_req_0_valid", "in", 1),
        _p("vpn", "io_tlb_1_req_0_bits_vpn", "in", 38),
        _p("s2xlate", "io_tlb_1_req_0_bits_s2xlate", "in", 2),
    ],
    "q1_out": [
        _p("ready", "io_tlb_1_req_0_ready", "out", 1),
    ],
    "a_in": [
        _p("ready", "auto_out_a_ready", "in", 1),
    ],
    "a_out": [
        _p("valid", "auto_out_a_valid", "out", 1),
        _p("source", "auto_out_a_bits_source", "out", 4),
        _p("address", "auto_out_a_bits_address", "out", 48),
    ],
    "d_in": [
        _p("valid", "auto_out_d_valid", "in", 1),
        _p("opcode", "auto_out_d_bits_opcode", "in", 4),
        _p("size", "auto_out_d_bits_size", "in", 3),
        _p("source", "auto_out_d_bits_source", "in", 4),
        _p("data", "auto_out_d_bits_data", "in", 256),
    ],
    "r0_in": [
        _p("resp_ready", "io_tlb_0_resp_ready", "in", 1),
    ],
    "r0_out": [
        _p("resp_valid", "io_tlb_0_resp_valid", "out", 1),
    ]
    + _response_payload("io_tlb_0_resp_bits_"),
    "r1_out": [
        _p("resp_valid", "io_tlb_1_resp_valid", "out", 1),
    ]
    + _response_payload("io_tlb_1_resp_bits_"),
    "f_in": [
        _p("valid", "io_sfence_valid", "in", 1),
        _p("rs1", "io_sfence_bits_rs1", "in", 1),
        _p("rs2", "io_sfence_bits_rs2", "in", 1),
        _p("addr", "io_sfence_bits_addr", "in", 50),
        _p("id", "io_sfence_bits_id", "in", 16),
        _p("hv", "io_sfence_bits_hv", "in", 1),
        _p("hg", "io_sfence_bits_hg", "in", 1),
    ],
    "w_in": [
        _p("wfiReq", "io_wfi_wfiReq", "in", 1),
    ],
    "w_out": [
        _p("wfiSafe", "io_wfi_wfiSafe", "out", 1),
    ],
    "c_in": _CSR_SPECS,
    "p_out": [_p(f"perf_{i}", f"io_perf_{i}_value", "out", 6) for i in range(19)],
    "b_in": _bore_in_specs(),
    "b_out": _bore_out_specs(),
    "s_in": _sram_in_specs(),
}


class L2TLBWrapperBundle:
    """Bundled view of every L2TLBWrapper port with direction/ownership checks."""

    def __init__(self, dut):
        self.dut = dut
        self.input_owner = {}
        self.output_owner = {}
        self.spec_widths = {}
        self.actual_widths = {}
        self.bundles = {}
        for channel, specs in CHANNEL_SPECS.items():
            self.bundles[channel] = self._bind_channel(channel, specs)
            setattr(self, channel, self.bundles[channel])

    def _bind_channel(self, channel, specs):
        schema = {}
        for spec in specs:
            if not hasattr(self.dut, spec.port):
                raise AttributeError(
                    f"L2TLBWrapper port {spec.port!r} for {channel}.{spec.field} is missing"
                )
            pin = getattr(self.dut, spec.port)
            is_in = bool(pin.IsInIO())
            is_out = bool(pin.IsOutIO())
            if is_in and not is_out:
                actual = "in"
            elif is_out and not is_in:
                actual = "out"
            else:
                actual = "bi"
            if actual != spec.direction:
                raise ValueError(
                    f"port {spec.port!r} for {channel}.{spec.field} has direction "
                    f"{actual!r}, expected {spec.direction!r}"
                )
            owner = f"{channel}.{spec.field}"
            registry = self.input_owner if spec.direction == "in" else self.output_owner
            if spec.port in registry:
                raise ValueError(
                    f"port {spec.port!r} already owned by {registry[spec.port]!r}; "
                    f"duplicate claim by {owner!r}"
                )
            registry[spec.port] = owner
            self.spec_widths[spec.port] = spec.width
            schema[spec.field] = spec.port
        return Bundle.bind(self.dut, schema, path=channel)

    def sample_widths(self):
        """Read the actual LogicValue width of every bound field."""
        widths = {}
        for channel, bundle in self.bundles.items():
            snapshot = bundle.sample()
            for spec in CHANNEL_SPECS[channel]:
                value = snapshot[spec.field]
                actual = int(value.width)
                widths[spec.port] = actual
                self.actual_widths[spec.port] = actual
        return widths

    def width_mismatches(self):
        """Return {port: (spec_width, actual_width)} for readable-width differences."""
        widths = self.sample_widths()
        return {
            port: (self.spec_widths[port], actual)
            for port, actual in widths.items()
            if self.spec_widths[port] != actual
        }

    def input_ports(self):
        return tuple(self.input_owner)

    def output_ports(self):
        return tuple(self.output_owner)


def bind_wrapper(dut):
    """Bind and return the complete L2TLBWrapper channel bundle wrapper."""
    return L2TLBWrapperBundle(dut)
