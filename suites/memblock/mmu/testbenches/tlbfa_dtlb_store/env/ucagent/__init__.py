"""Port binding layer for the TLBFA_2 DUT.

This module owns the mapping between logical bundle fields and the real
TLBFA_2 pins exposed by the compiled Picker package.  Direction and ownership
are validated from live signal metadata; specification widths are recorded
separately so a clipped output port does not become an initialization
precondition.
"""

from collections.abc import Mapping
from dataclasses import (
    MISSING,
    dataclass,
    field as dataclass_field,
    fields as dataclass_fields,
)
from types import MappingProxyType
from typing import Any, Optional

from toffee import (
    Bundle,
    CombStable,
    Execution,
    FallingEdge,
    RisingEdge,
    Scoreboard,
    XCommClockBackend,
)

# ---------------------------------------------------------------------------
# Physical port inventory (TLBFA_2/component_spec.md "当前 RTL 端口核对表")
# ---------------------------------------------------------------------------

CLOCK_PORTS = ("clock",)

SFENCE_INPUTS = (
    "io_sfence_valid",
    "io_sfence_bits_rs1",
    "io_sfence_bits_rs2",
    "io_sfence_bits_addr",
    "io_sfence_bits_id",
    "io_sfence_bits_hv",
    "io_sfence_bits_hg",
)

CSR_INPUTS = (
    "io_csr_satp_asid",
    "io_csr_vsatp_asid",
    "io_csr_hgatp_vmid",
    "io_csr_mbmc_BME",
    "io_csr_mbmc_CMODE",
    "io_csr_priv_fenceVirt",
    "io_csr_pfRefresh_enable",
)


def _req_inputs(port):
    return (
        f"io_r_req_{port}_valid",
        f"io_r_req_{port}_bits_vpn",
        f"io_r_req_{port}_bits_s2xlate",
        f"io_r_req_{port}_bits_fromHwPrefetch",
    )


WRITE_INPUTS = (
    "io_w_valid",
    "io_w_bits_wayIdx",
    "io_w_bits_data_s2xlate",
    "io_w_bits_data_s1_entry_tag",
    "io_w_bits_data_s1_entry_asid",
    "io_w_bits_data_s1_entry_vmid",
    "io_w_bits_data_s1_entry_n",
    "io_w_bits_data_s1_entry_pbmt",
    "io_w_bits_data_s1_entry_perm_d",
    "io_w_bits_data_s1_entry_perm_a",
    "io_w_bits_data_s1_entry_perm_g",
    "io_w_bits_data_s1_entry_perm_u",
    "io_w_bits_data_s1_entry_perm_x",
    "io_w_bits_data_s1_entry_perm_w",
    "io_w_bits_data_s1_entry_perm_r",
    "io_w_bits_data_s1_entry_level",
    "io_w_bits_data_s1_entry_v",
    "io_w_bits_data_s1_entry_ppn",
) + tuple(f"io_w_bits_data_s1_ppn_low_{i}" for i in range(8)) + tuple(
    f"io_w_bits_data_s1_valididx_{i}" for i in range(8)
) + tuple(
    f"io_w_bits_data_s1_pteidx_{i}" for i in range(8)
) + (
    "io_w_bits_data_s1_pf",
    "io_w_bits_data_s1_af",
    "io_w_bits_data_s2_entry_tag",
    "io_w_bits_data_s2_entry_vmid",
    "io_w_bits_data_s2_entry_n",
    "io_w_bits_data_s2_entry_pbmt",
    "io_w_bits_data_s2_entry_ppn",
    "io_w_bits_data_s2_entry_perm_d",
    "io_w_bits_data_s2_entry_perm_a",
    "io_w_bits_data_s2_entry_perm_x",
    "io_w_bits_data_s2_entry_perm_w",
    "io_w_bits_data_s2_entry_perm_r",
    "io_w_bits_data_s2_entry_level",
    "io_w_bits_data_s2_gpf",
    "io_w_bits_data_s2_gaf",
    "io_w_bits_data_fromHwPrefetch",
)

PREFETCH_INPUTS = ("io_pfClear",)

RESET_PORTS = ("reset",)

# Transaction inputs exclude the clock, which is owned by the Execution backend.
INPUT_PORTS = (
    CLOCK_PORTS
    + RESET_PORTS
    + SFENCE_INPUTS
    + CSR_INPUTS
    + _req_inputs(0)
    + _req_inputs(1)
    + WRITE_INPUTS
    + PREFETCH_INPUTS
)

DRIVEN_INPUT_PORTS = tuple(name for name in INPUT_PORTS if name not in CLOCK_PORTS)


def _resp_outputs(port):
    return (
        f"io_r_resp_{port}_bits_hit",
        f"io_r_resp_{port}_bits_ppn_0",
        f"io_r_resp_{port}_bits_pbmt_0",
        f"io_r_resp_{port}_bits_g_pbmt_0",
        f"io_r_resp_{port}_bits_perm_0_pf",
        f"io_r_resp_{port}_bits_perm_0_af",
        f"io_r_resp_{port}_bits_perm_0_v",
        f"io_r_resp_{port}_bits_perm_0_d",
        f"io_r_resp_{port}_bits_perm_0_a",
        f"io_r_resp_{port}_bits_perm_0_u",
        f"io_r_resp_{port}_bits_perm_0_x",
        f"io_r_resp_{port}_bits_perm_0_w",
        f"io_r_resp_{port}_bits_perm_0_r",
        f"io_r_resp_{port}_bits_g_perm_0_pf",
        f"io_r_resp_{port}_bits_g_perm_0_af",
        f"io_r_resp_{port}_bits_g_perm_0_d",
        f"io_r_resp_{port}_bits_g_perm_0_a",
        f"io_r_resp_{port}_bits_g_perm_0_x",
        f"io_r_resp_{port}_bits_g_perm_0_w",
        f"io_r_resp_{port}_bits_g_perm_0_r",
        f"io_r_resp_{port}_bits_s2xlate_0",
    )


def _touch_outputs(port):
    return (
        f"io_access_{port}_touch_ways_valid",
        f"io_access_{port}_touch_ways_bits",
    )


RESP0_OUTPUTS = _resp_outputs(0)
RESP1_OUTPUTS = _resp_outputs(1)
TOUCH0_OUTPUTS = _touch_outputs(0)
TOUCH1_OUTPUTS = _touch_outputs(1)

OUTPUT_PORTS = (
    ("io_multiHit",) + RESP0_OUTPUTS + RESP1_OUTPUTS + TOUCH0_OUTPUTS + TOUCH1_OUTPUTS
)

# Logical channel groups used by tests and the environment.
INPUT_GROUPS = {
    "clock": CLOCK_PORTS,
    "reset": RESET_PORTS,
    "sfence": SFENCE_INPUTS,
    "csr": CSR_INPUTS,
    "req0": _req_inputs(0),
    "req1": _req_inputs(1),
    "write": WRITE_INPUTS,
    "prefetch": PREFETCH_INPUTS,
}

OUTPUT_GROUPS = {
    "multi_hit": ("io_multiHit",),
    "resp0": RESP0_OUTPUTS,
    "resp1": RESP1_OUTPUTS,
    "touch0": TOUCH0_OUTPUTS,
    "touch1": TOUCH1_OUTPUTS,
}

# ---------------------------------------------------------------------------
# Specification widths
# ---------------------------------------------------------------------------

SPEC_WIDTHS = {name: 1 for name in INPUT_PORTS + OUTPUT_PORTS}
SPEC_WIDTHS.update(
    {
        "io_sfence_bits_addr": 50,
        "io_sfence_bits_id": 16,
        "io_csr_satp_asid": 16,
        "io_csr_vsatp_asid": 16,
        "io_csr_hgatp_vmid": 16,
        "io_r_req_0_bits_vpn": 38,
        "io_r_req_0_bits_s2xlate": 2,
        "io_r_req_1_bits_vpn": 38,
        "io_r_req_1_bits_s2xlate": 2,
        "io_r_resp_0_bits_ppn_0": 36,
        "io_r_resp_0_bits_pbmt_0": 2,
        "io_r_resp_0_bits_g_pbmt_0": 2,
        "io_r_resp_0_bits_s2xlate_0": 2,
        "io_r_resp_1_bits_ppn_0": 36,
        "io_r_resp_1_bits_pbmt_0": 2,
        "io_r_resp_1_bits_g_pbmt_0": 2,
        "io_r_resp_1_bits_s2xlate_0": 2,
        "io_w_bits_wayIdx": 6,
        "io_w_bits_data_s2xlate": 2,
        "io_w_bits_data_s1_entry_tag": 35,
        "io_w_bits_data_s1_entry_asid": 16,
        "io_w_bits_data_s1_entry_vmid": 14,
        "io_w_bits_data_s1_entry_pbmt": 2,
        "io_w_bits_data_s1_entry_level": 2,
        "io_w_bits_data_s1_entry_ppn": 41,
        "io_w_bits_data_s2_entry_tag": 38,
        "io_w_bits_data_s2_entry_vmid": 14,
        "io_w_bits_data_s2_entry_pbmt": 2,
        "io_w_bits_data_s2_entry_ppn": 38,
        "io_w_bits_data_s2_entry_level": 2,
        "io_access_0_touch_ways_bits": 6,
        "io_access_1_touch_ways_bits": 6,
    }
)
for _i in range(8):
    SPEC_WIDTHS[f"io_w_bits_data_s1_ppn_low_{_i}"] = 3


RESPONSE_LOGICAL_PINS = {
    "hit": "io_r_resp_{port}_bits_hit",
    "ppn": "io_r_resp_{port}_bits_ppn_0",
    "pbmt": "io_r_resp_{port}_bits_pbmt_0",
    "g_pbmt": "io_r_resp_{port}_bits_g_pbmt_0",
    "s2xlate": "io_r_resp_{port}_bits_s2xlate_0",
    "perm.pf": "io_r_resp_{port}_bits_perm_0_pf",
    "perm.af": "io_r_resp_{port}_bits_perm_0_af",
    "perm.v": "io_r_resp_{port}_bits_perm_0_v",
    "perm.d": "io_r_resp_{port}_bits_perm_0_d",
    "perm.a": "io_r_resp_{port}_bits_perm_0_a",
    "perm.u": "io_r_resp_{port}_bits_perm_0_u",
    "perm.x": "io_r_resp_{port}_bits_perm_0_x",
    "perm.w": "io_r_resp_{port}_bits_perm_0_w",
    "perm.r": "io_r_resp_{port}_bits_perm_0_r",
    "g_perm.pf": "io_r_resp_{port}_bits_g_perm_0_pf",
    "g_perm.af": "io_r_resp_{port}_bits_g_perm_0_af",
    "g_perm.d": "io_r_resp_{port}_bits_g_perm_0_d",
    "g_perm.a": "io_r_resp_{port}_bits_g_perm_0_a",
    "g_perm.x": "io_r_resp_{port}_bits_g_perm_0_x",
    "g_perm.w": "io_r_resp_{port}_bits_g_perm_0_w",
    "g_perm.r": "io_r_resp_{port}_bits_g_perm_0_r",
    "multi_hit": "io_multiHit",
    "touch_valid": "io_access_{port}_touch_ways_valid",
    "touch_way": "io_access_{port}_touch_ways_bits",
}

# Independent expectations keep specification precision; responses record the
# width actually sampled in this run.
RESPONSE_SPEC_WIDTHS = {
    logical: SPEC_WIDTHS[pin.format(port=0)]
    for logical, pin in RESPONSE_LOGICAL_PINS.items()
}


class PortLayoutError(ValueError):
    """Raised when the compiled DUT ports do not match the expected layout."""


class TLBFA2Bundle:
    """Bind TLBFA_2 inputs and outputs once and validate live metadata.

    ``clock`` is exposed separately because the Execution backend owns it.
    ``inputs`` binds every other input pin (reset included); ``outputs`` binds
    all observable output pins.  Sampling returns one immutable snapshot so
    all response and touch channels describe the same cycle.
    """

    def __init__(self, dut):
        self.dut = dut
        self._validate_inventory()
        self.clock_bundle = Bundle.bind(dut, {"clock": "clock"})
        self.inputs = Bundle.bind(
            dut,
            {
                "reset": "reset",
                "io_sfence_valid": "io_sfence_valid",
                "io_sfence_bits_rs1": "io_sfence_bits_rs1",
                "io_sfence_bits_rs2": "io_sfence_bits_rs2",
                "io_sfence_bits_addr": "io_sfence_bits_addr",
                "io_sfence_bits_id": "io_sfence_bits_id",
                "io_sfence_bits_hv": "io_sfence_bits_hv",
                "io_sfence_bits_hg": "io_sfence_bits_hg",
                "io_csr_satp_asid": "io_csr_satp_asid",
                "io_csr_vsatp_asid": "io_csr_vsatp_asid",
                "io_csr_hgatp_vmid": "io_csr_hgatp_vmid",
                "io_csr_mbmc_BME": "io_csr_mbmc_BME",
                "io_csr_mbmc_CMODE": "io_csr_mbmc_CMODE",
                "io_csr_priv_fenceVirt": "io_csr_priv_fenceVirt",
                "io_csr_pfRefresh_enable": "io_csr_pfRefresh_enable",
                "io_r_req_0_valid": "io_r_req_0_valid",
                "io_r_req_0_bits_vpn": "io_r_req_0_bits_vpn",
                "io_r_req_0_bits_s2xlate": "io_r_req_0_bits_s2xlate",
                "io_r_req_0_bits_fromHwPrefetch": "io_r_req_0_bits_fromHwPrefetch",
                "io_r_req_1_valid": "io_r_req_1_valid",
                "io_r_req_1_bits_vpn": "io_r_req_1_bits_vpn",
                "io_r_req_1_bits_s2xlate": "io_r_req_1_bits_s2xlate",
                "io_r_req_1_bits_fromHwPrefetch": "io_r_req_1_bits_fromHwPrefetch",
                "io_w_valid": "io_w_valid",
                "io_w_bits_wayIdx": "io_w_bits_wayIdx",
                "io_w_bits_data_s2xlate": "io_w_bits_data_s2xlate",
                "io_w_bits_data_s1_entry_tag": "io_w_bits_data_s1_entry_tag",
                "io_w_bits_data_s1_entry_asid": "io_w_bits_data_s1_entry_asid",
                "io_w_bits_data_s1_entry_vmid": "io_w_bits_data_s1_entry_vmid",
                "io_w_bits_data_s1_entry_n": "io_w_bits_data_s1_entry_n",
                "io_w_bits_data_s1_entry_pbmt": "io_w_bits_data_s1_entry_pbmt",
                "io_w_bits_data_s1_entry_perm_d": "io_w_bits_data_s1_entry_perm_d",
                "io_w_bits_data_s1_entry_perm_a": "io_w_bits_data_s1_entry_perm_a",
                "io_w_bits_data_s1_entry_perm_g": "io_w_bits_data_s1_entry_perm_g",
                "io_w_bits_data_s1_entry_perm_u": "io_w_bits_data_s1_entry_perm_u",
                "io_w_bits_data_s1_entry_perm_x": "io_w_bits_data_s1_entry_perm_x",
                "io_w_bits_data_s1_entry_perm_w": "io_w_bits_data_s1_entry_perm_w",
                "io_w_bits_data_s1_entry_perm_r": "io_w_bits_data_s1_entry_perm_r",
                "io_w_bits_data_s1_entry_level": "io_w_bits_data_s1_entry_level",
                "io_w_bits_data_s1_entry_v": "io_w_bits_data_s1_entry_v",
                "io_w_bits_data_s1_entry_ppn": "io_w_bits_data_s1_entry_ppn",
                "io_w_bits_data_s1_ppn_low_0": "io_w_bits_data_s1_ppn_low_0",
                "io_w_bits_data_s1_ppn_low_1": "io_w_bits_data_s1_ppn_low_1",
                "io_w_bits_data_s1_ppn_low_2": "io_w_bits_data_s1_ppn_low_2",
                "io_w_bits_data_s1_ppn_low_3": "io_w_bits_data_s1_ppn_low_3",
                "io_w_bits_data_s1_ppn_low_4": "io_w_bits_data_s1_ppn_low_4",
                "io_w_bits_data_s1_ppn_low_5": "io_w_bits_data_s1_ppn_low_5",
                "io_w_bits_data_s1_ppn_low_6": "io_w_bits_data_s1_ppn_low_6",
                "io_w_bits_data_s1_ppn_low_7": "io_w_bits_data_s1_ppn_low_7",
                "io_w_bits_data_s1_valididx_0": "io_w_bits_data_s1_valididx_0",
                "io_w_bits_data_s1_valididx_1": "io_w_bits_data_s1_valididx_1",
                "io_w_bits_data_s1_valididx_2": "io_w_bits_data_s1_valididx_2",
                "io_w_bits_data_s1_valididx_3": "io_w_bits_data_s1_valididx_3",
                "io_w_bits_data_s1_valididx_4": "io_w_bits_data_s1_valididx_4",
                "io_w_bits_data_s1_valididx_5": "io_w_bits_data_s1_valididx_5",
                "io_w_bits_data_s1_valididx_6": "io_w_bits_data_s1_valididx_6",
                "io_w_bits_data_s1_valididx_7": "io_w_bits_data_s1_valididx_7",
                "io_w_bits_data_s1_pteidx_0": "io_w_bits_data_s1_pteidx_0",
                "io_w_bits_data_s1_pteidx_1": "io_w_bits_data_s1_pteidx_1",
                "io_w_bits_data_s1_pteidx_2": "io_w_bits_data_s1_pteidx_2",
                "io_w_bits_data_s1_pteidx_3": "io_w_bits_data_s1_pteidx_3",
                "io_w_bits_data_s1_pteidx_4": "io_w_bits_data_s1_pteidx_4",
                "io_w_bits_data_s1_pteidx_5": "io_w_bits_data_s1_pteidx_5",
                "io_w_bits_data_s1_pteidx_6": "io_w_bits_data_s1_pteidx_6",
                "io_w_bits_data_s1_pteidx_7": "io_w_bits_data_s1_pteidx_7",
                "io_w_bits_data_s1_pf": "io_w_bits_data_s1_pf",
                "io_w_bits_data_s1_af": "io_w_bits_data_s1_af",
                "io_w_bits_data_s2_entry_tag": "io_w_bits_data_s2_entry_tag",
                "io_w_bits_data_s2_entry_vmid": "io_w_bits_data_s2_entry_vmid",
                "io_w_bits_data_s2_entry_n": "io_w_bits_data_s2_entry_n",
                "io_w_bits_data_s2_entry_pbmt": "io_w_bits_data_s2_entry_pbmt",
                "io_w_bits_data_s2_entry_ppn": "io_w_bits_data_s2_entry_ppn",
                "io_w_bits_data_s2_entry_perm_d": "io_w_bits_data_s2_entry_perm_d",
                "io_w_bits_data_s2_entry_perm_a": "io_w_bits_data_s2_entry_perm_a",
                "io_w_bits_data_s2_entry_perm_x": "io_w_bits_data_s2_entry_perm_x",
                "io_w_bits_data_s2_entry_perm_w": "io_w_bits_data_s2_entry_perm_w",
                "io_w_bits_data_s2_entry_perm_r": "io_w_bits_data_s2_entry_perm_r",
                "io_w_bits_data_s2_entry_level": "io_w_bits_data_s2_entry_level",
                "io_w_bits_data_s2_gpf": "io_w_bits_data_s2_gpf",
                "io_w_bits_data_s2_gaf": "io_w_bits_data_s2_gaf",
                "io_w_bits_data_fromHwPrefetch": "io_w_bits_data_fromHwPrefetch",
                "io_pfClear": "io_pfClear",
            },
        )
        for _pin in self.inputs.values():
            _pin.AsImmWrite()
        self.outputs = Bundle.bind(
            dut,
            {
                "io_multiHit": "io_multiHit",
                "io_r_resp_0_bits_hit": "io_r_resp_0_bits_hit",
                "io_r_resp_0_bits_ppn_0": "io_r_resp_0_bits_ppn_0",
                "io_r_resp_0_bits_pbmt_0": "io_r_resp_0_bits_pbmt_0",
                "io_r_resp_0_bits_g_pbmt_0": "io_r_resp_0_bits_g_pbmt_0",
                "io_r_resp_0_bits_perm_0_pf": "io_r_resp_0_bits_perm_0_pf",
                "io_r_resp_0_bits_perm_0_af": "io_r_resp_0_bits_perm_0_af",
                "io_r_resp_0_bits_perm_0_v": "io_r_resp_0_bits_perm_0_v",
                "io_r_resp_0_bits_perm_0_d": "io_r_resp_0_bits_perm_0_d",
                "io_r_resp_0_bits_perm_0_a": "io_r_resp_0_bits_perm_0_a",
                "io_r_resp_0_bits_perm_0_u": "io_r_resp_0_bits_perm_0_u",
                "io_r_resp_0_bits_perm_0_x": "io_r_resp_0_bits_perm_0_x",
                "io_r_resp_0_bits_perm_0_w": "io_r_resp_0_bits_perm_0_w",
                "io_r_resp_0_bits_perm_0_r": "io_r_resp_0_bits_perm_0_r",
                "io_r_resp_0_bits_g_perm_0_pf": "io_r_resp_0_bits_g_perm_0_pf",
                "io_r_resp_0_bits_g_perm_0_af": "io_r_resp_0_bits_g_perm_0_af",
                "io_r_resp_0_bits_g_perm_0_d": "io_r_resp_0_bits_g_perm_0_d",
                "io_r_resp_0_bits_g_perm_0_a": "io_r_resp_0_bits_g_perm_0_a",
                "io_r_resp_0_bits_g_perm_0_x": "io_r_resp_0_bits_g_perm_0_x",
                "io_r_resp_0_bits_g_perm_0_w": "io_r_resp_0_bits_g_perm_0_w",
                "io_r_resp_0_bits_g_perm_0_r": "io_r_resp_0_bits_g_perm_0_r",
                "io_r_resp_0_bits_s2xlate_0": "io_r_resp_0_bits_s2xlate_0",
                "io_r_resp_1_bits_hit": "io_r_resp_1_bits_hit",
                "io_r_resp_1_bits_ppn_0": "io_r_resp_1_bits_ppn_0",
                "io_r_resp_1_bits_pbmt_0": "io_r_resp_1_bits_pbmt_0",
                "io_r_resp_1_bits_g_pbmt_0": "io_r_resp_1_bits_g_pbmt_0",
                "io_r_resp_1_bits_perm_0_pf": "io_r_resp_1_bits_perm_0_pf",
                "io_r_resp_1_bits_perm_0_af": "io_r_resp_1_bits_perm_0_af",
                "io_r_resp_1_bits_perm_0_v": "io_r_resp_1_bits_perm_0_v",
                "io_r_resp_1_bits_perm_0_d": "io_r_resp_1_bits_perm_0_d",
                "io_r_resp_1_bits_perm_0_a": "io_r_resp_1_bits_perm_0_a",
                "io_r_resp_1_bits_perm_0_u": "io_r_resp_1_bits_perm_0_u",
                "io_r_resp_1_bits_perm_0_x": "io_r_resp_1_bits_perm_0_x",
                "io_r_resp_1_bits_perm_0_w": "io_r_resp_1_bits_perm_0_w",
                "io_r_resp_1_bits_perm_0_r": "io_r_resp_1_bits_perm_0_r",
                "io_r_resp_1_bits_g_perm_0_pf": "io_r_resp_1_bits_g_perm_0_pf",
                "io_r_resp_1_bits_g_perm_0_af": "io_r_resp_1_bits_g_perm_0_af",
                "io_r_resp_1_bits_g_perm_0_d": "io_r_resp_1_bits_g_perm_0_d",
                "io_r_resp_1_bits_g_perm_0_a": "io_r_resp_1_bits_g_perm_0_a",
                "io_r_resp_1_bits_g_perm_0_x": "io_r_resp_1_bits_g_perm_0_x",
                "io_r_resp_1_bits_g_perm_0_w": "io_r_resp_1_bits_g_perm_0_w",
                "io_r_resp_1_bits_g_perm_0_r": "io_r_resp_1_bits_g_perm_0_r",
                "io_r_resp_1_bits_s2xlate_0": "io_r_resp_1_bits_s2xlate_0",
                "io_access_0_touch_ways_valid": "io_access_0_touch_ways_valid",
                "io_access_0_touch_ways_bits": "io_access_0_touch_ways_bits",
                "io_access_1_touch_ways_valid": "io_access_1_touch_ways_valid",
                "io_access_1_touch_ways_bits": "io_access_1_touch_ways_bits",
            },
        )
        self.validate_metadata()

    def _signal(self, name):
        try:
            return getattr(self.dut, name)
        except AttributeError as exc:
            raise PortLayoutError(
                f"missing DUT port {name!r} required by TLBFA_2 environment"
            ) from exc

    def _validate_inventory(self):
        if len(INPUT_PORTS) != len(set(INPUT_PORTS)):
            raise PortLayoutError("duplicate port declared in INPUT_PORTS")
        if len(OUTPUT_PORTS) != len(set(OUTPUT_PORTS)):
            raise PortLayoutError("duplicate port declared in OUTPUT_PORTS")
        overlap = set(INPUT_PORTS) & set(OUTPUT_PORTS)
        if overlap:
            raise PortLayoutError(
                f"ports declared with conflicting ownership: {sorted(overlap)}"
            )

    def _check_direction(self, name, expected):
        signal = self._signal(name)
        expected_type = signal.In if expected == "input" else signal.Out
        actual_type = signal.mIOType
        if actual_type != expected_type:
            raise PortLayoutError(
                f"port {name!r} direction mismatch: expected {expected}, "
                f"actual mIOType={actual_type}"
            )

    def validate_metadata(self):
        for name in INPUT_PORTS:
            self._check_direction(name, "input")
        for name in OUTPUT_PORTS:
            self._check_direction(name, "output")

    def actual_widths(self):
        widths = {}
        for name in INPUT_PORTS + OUTPUT_PORTS:
            width = int(self._signal(name).W())
            # Picker emits scalar XData(0, dir); XData.W() reports 0 for a
            # one-bit scalar while the readable value still has one bit.
            widths[name] = width if width > 0 else 1
        return widths

    def spec_widths(self):
        return dict(SPEC_WIDTHS)

    def width_mismatches(self):
        actual = self.actual_widths()
        return {
            name: (SPEC_WIDTHS[name], actual[name])
            for name in INPUT_PORTS + OUTPUT_PORTS
            if actual[name] != SPEC_WIDTHS[name]
        }

    def drive(self, values):
        """Drive the transaction inputs (all fields must be supplied)."""
        self.inputs.drive(values)

    def sample(self):
        """Capture one immutable snapshot of every output pin."""
        return self.outputs.sample()

    def sample_group(self, group):
        """Capture a snapshot and select the named channel group."""
        snapshot = self.sample()
        fields = OUTPUT_GROUPS[group]
        return {name: snapshot[name] for name in fields}


# ---------------------------------------------------------------------------
# Transaction types and range validation
# ---------------------------------------------------------------------------


def _check_bits(name, value, width):
    if type(value) not in (int, bool):
        raise TypeError(f"{name} must be an int, got {value!r}")
    if not 0 <= int(value) < (1 << width):
        raise ValueError(f"{name}={value!r} does not fit in {width} bits")
    return int(value)


def _validate_mapping_fields(kind, values, *, allowed, required):
    if not isinstance(values, Mapping):
        raise TypeError(f"{kind} fields must be a mapping, got {type(values).__name__}")
    unknown = sorted(set(values) - set(allowed))
    if unknown:
        raise ValueError(f"unknown {kind} fields: {unknown}")
    missing = sorted(set(required) - set(values))
    if missing:
        raise ValueError(f"missing required {kind} fields: {missing}")
    return dict(values)


def _mapping_to_dataclass(cls, values, *, require_all=True):
    names = tuple(f.name for f in dataclass_fields(cls))
    if require_all:
        required = names
    else:
        required = tuple(
            f.name
            for f in dataclass_fields(cls)
            if f.default is MISSING and f.default_factory is MISSING
        )
    clean = _validate_mapping_fields(
        cls.__name__, values, allowed=names, required=required
    )
    return cls(**clean)


@dataclass(frozen=True)
class CsrContext:
    """Per-request CSR context pins (TLBFA_2/component_spec.md port table)."""

    satp_asid: int = 0
    vsatp_asid: int = 0
    hgatp_vmid: int = 0
    mbmc_BME: int = 0
    mbmc_CMODE: int = 0
    priv_fenceVirt: int = 0
    pfRefresh_enable: int = 0

    def __post_init__(self):
        _check_bits("satp_asid", self.satp_asid, 16)
        _check_bits("vsatp_asid", self.vsatp_asid, 16)
        _check_bits("hgatp_vmid", self.hgatp_vmid, 16)
        _check_bits("mbmc_BME", self.mbmc_BME, 1)
        _check_bits("mbmc_CMODE", self.mbmc_CMODE, 1)
        _check_bits("priv_fenceVirt", self.priv_fenceVirt, 1)
        _check_bits("pfRefresh_enable", self.pfRefresh_enable, 1)

    def to_pins(self):
        return {
            "io_csr_satp_asid": int(self.satp_asid),
            "io_csr_vsatp_asid": int(self.vsatp_asid),
            "io_csr_hgatp_vmid": int(self.hgatp_vmid),
            "io_csr_mbmc_BME": int(self.mbmc_BME),
            "io_csr_mbmc_CMODE": int(self.mbmc_CMODE),
            "io_csr_priv_fenceVirt": int(self.priv_fenceVirt),
            "io_csr_pfRefresh_enable": int(self.pfRefresh_enable),
        }

    @classmethod
    def from_mapping(cls, values, *, require_all=True):
        return _mapping_to_dataclass(cls, values, require_all=require_all)


@dataclass(frozen=True)
class ReadRequest:
    """One read request on either independent read port."""

    vpn: int
    s2xlate: int = 0
    from_hw_prefetch: int = 0

    def __post_init__(self):
        _check_bits("vpn", self.vpn, 38)
        _check_bits("s2xlate", self.s2xlate, 2)
        _check_bits("from_hw_prefetch", self.from_hw_prefetch, 1)

    def to_pins(self, port):
        return {
            f"io_r_req_{port}_valid": 1,
            f"io_r_req_{port}_bits_vpn": int(self.vpn),
            f"io_r_req_{port}_bits_s2xlate": int(self.s2xlate),
            f"io_r_req_{port}_bits_fromHwPrefetch": int(self.from_hw_prefetch),
        }

    @classmethod
    def from_mapping(cls, values, *, require_all=True):
        return _mapping_to_dataclass(cls, values, require_all=require_all)


@dataclass(frozen=True)
class WriteEntry:
    """One write-port transaction; way must be inside the legal 0..47 range."""

    way: int
    s2xlate: int = 0
    s1_tag: int = 0
    s1_asid: int = 0
    s1_vmid: int = 0
    s1_n: int = 0
    s1_pbmt: int = 0
    s1_perm_d: int = 0
    s1_perm_a: int = 0
    s1_perm_g: int = 0
    s1_perm_u: int = 0
    s1_perm_x: int = 0
    s1_perm_w: int = 0
    s1_perm_r: int = 0
    s1_level: int = 0
    s1_v: int = 0
    s1_ppn: int = 0
    s1_ppn_low: tuple = (0, 0, 0, 0, 0, 0, 0, 0)
    s1_valididx: tuple = (0, 0, 0, 0, 0, 0, 0, 0)
    s1_pteidx: tuple = (0, 0, 0, 0, 0, 0, 0, 0)
    s1_pf: int = 0
    s1_af: int = 0
    s2_tag: int = 0
    s2_vmid: int = 0
    s2_n: int = 0
    s2_pbmt: int = 0
    s2_ppn: int = 0
    s2_perm_d: int = 0
    s2_perm_a: int = 0
    s2_perm_x: int = 0
    s2_perm_w: int = 0
    s2_perm_r: int = 0
    s2_level: int = 0
    s2_gpf: int = 0
    s2_gaf: int = 0
    from_hw_prefetch: int = 0

    def __post_init__(self):
        _check_bits("way", self.way, 6)
        if not 0 <= int(self.way) <= 47:
            raise ValueError(f"way={self.way!r} is outside the legal 0..47 range")
        for name, width in (
            ("s2xlate", 2),
            ("s1_tag", 35),
            ("s1_asid", 16),
            ("s1_vmid", 14),
            ("s1_n", 1),
            ("s1_pbmt", 2),
            ("s1_perm_d", 1),
            ("s1_perm_a", 1),
            ("s1_perm_g", 1),
            ("s1_perm_u", 1),
            ("s1_perm_x", 1),
            ("s1_perm_w", 1),
            ("s1_perm_r", 1),
            ("s1_level", 2),
            ("s1_v", 1),
            ("s1_ppn", 41),
            ("s1_pf", 1),
            ("s1_af", 1),
            ("s2_tag", 38),
            ("s2_vmid", 14),
            ("s2_n", 1),
            ("s2_pbmt", 2),
            ("s2_ppn", 38),
            ("s2_perm_d", 1),
            ("s2_perm_a", 1),
            ("s2_perm_x", 1),
            ("s2_perm_w", 1),
            ("s2_perm_r", 1),
            ("s2_level", 2),
            ("s2_gpf", 1),
            ("s2_gaf", 1),
            ("from_hw_prefetch", 1),
        ):
            _check_bits(name, getattr(self, name), width)
        for group, width in (
            ("s1_ppn_low", 3),
            ("s1_valididx", 1),
            ("s1_pteidx", 1),
        ):
            values = getattr(self, group)
            if not isinstance(values, (tuple, list)) or len(values) != 8:
                raise ValueError(f"{group} must contain exactly 8 entries")
            for index, value in enumerate(values):
                _check_bits(f"{group}[{index}]", value, width)

    def to_pins(self):
        pins = {
            "io_w_valid": 1,
            "io_w_bits_wayIdx": int(self.way),
            "io_w_bits_data_s2xlate": int(self.s2xlate),
            "io_w_bits_data_s1_entry_tag": int(self.s1_tag),
            "io_w_bits_data_s1_entry_asid": int(self.s1_asid),
            "io_w_bits_data_s1_entry_vmid": int(self.s1_vmid),
            "io_w_bits_data_s1_entry_n": int(self.s1_n),
            "io_w_bits_data_s1_entry_pbmt": int(self.s1_pbmt),
            "io_w_bits_data_s1_entry_perm_d": int(self.s1_perm_d),
            "io_w_bits_data_s1_entry_perm_a": int(self.s1_perm_a),
            "io_w_bits_data_s1_entry_perm_g": int(self.s1_perm_g),
            "io_w_bits_data_s1_entry_perm_u": int(self.s1_perm_u),
            "io_w_bits_data_s1_entry_perm_x": int(self.s1_perm_x),
            "io_w_bits_data_s1_entry_perm_w": int(self.s1_perm_w),
            "io_w_bits_data_s1_entry_perm_r": int(self.s1_perm_r),
            "io_w_bits_data_s1_entry_level": int(self.s1_level),
            "io_w_bits_data_s1_entry_v": int(self.s1_v),
            "io_w_bits_data_s1_entry_ppn": int(self.s1_ppn),
            "io_w_bits_data_s1_pf": int(self.s1_pf),
            "io_w_bits_data_s1_af": int(self.s1_af),
            "io_w_bits_data_s2_entry_tag": int(self.s2_tag),
            "io_w_bits_data_s2_entry_vmid": int(self.s2_vmid),
            "io_w_bits_data_s2_entry_n": int(self.s2_n),
            "io_w_bits_data_s2_entry_pbmt": int(self.s2_pbmt),
            "io_w_bits_data_s2_entry_ppn": int(self.s2_ppn),
            "io_w_bits_data_s2_entry_perm_d": int(self.s2_perm_d),
            "io_w_bits_data_s2_entry_perm_a": int(self.s2_perm_a),
            "io_w_bits_data_s2_entry_perm_x": int(self.s2_perm_x),
            "io_w_bits_data_s2_entry_perm_w": int(self.s2_perm_w),
            "io_w_bits_data_s2_entry_perm_r": int(self.s2_perm_r),
            "io_w_bits_data_s2_entry_level": int(self.s2_level),
            "io_w_bits_data_s2_gpf": int(self.s2_gpf),
            "io_w_bits_data_s2_gaf": int(self.s2_gaf),
            "io_w_bits_data_fromHwPrefetch": int(self.from_hw_prefetch),
        }
        for index in range(8):
            pins[f"io_w_bits_data_s1_ppn_low_{index}"] = int(self.s1_ppn_low[index])
            pins[f"io_w_bits_data_s1_valididx_{index}"] = int(
                self.s1_valididx[index]
            )
            pins[f"io_w_bits_data_s1_pteidx_{index}"] = int(self.s1_pteidx[index])
        return pins

    @classmethod
    def from_mapping(cls, values, *, require_all=True):
        return _mapping_to_dataclass(cls, values, require_all=require_all)


@dataclass(frozen=True)
class SfenceEvent:
    """One sfence event driven for a single clock edge."""

    rs1: int = 0
    rs2: int = 0
    addr: int = 0
    id: int = 0
    hv: int = 0
    hg: int = 0
    valid: int = 1

    def __post_init__(self):
        _check_bits("rs1", self.rs1, 1)
        _check_bits("rs2", self.rs2, 1)
        _check_bits("addr", self.addr, 50)
        _check_bits("id", self.id, 16)
        _check_bits("hv", self.hv, 1)
        _check_bits("hg", self.hg, 1)
        _check_bits("valid", self.valid, 1)

    def to_pins(self):
        return {
            "io_sfence_valid": int(self.valid),
            "io_sfence_bits_rs1": int(self.rs1),
            "io_sfence_bits_rs2": int(self.rs2),
            "io_sfence_bits_addr": int(self.addr),
            "io_sfence_bits_id": int(self.id),
            "io_sfence_bits_hv": int(self.hv),
            "io_sfence_bits_hg": int(self.hg),
        }

    @classmethod
    def from_mapping(cls, values, *, require_all=True):
        return _mapping_to_dataclass(cls, values, require_all=require_all)


@dataclass(frozen=True)
class Permissions:
    pf: Optional[int] = None
    af: Optional[int] = None
    v: Optional[int] = None
    d: Optional[int] = None
    a: Optional[int] = None
    u: Optional[int] = None
    x: Optional[int] = None
    w: Optional[int] = None
    r: Optional[int] = None


@dataclass(frozen=True)
class GuestPermissions:
    pf: Optional[int] = None
    af: Optional[int] = None
    d: Optional[int] = None
    a: Optional[int] = None
    x: Optional[int] = None
    w: Optional[int] = None
    r: Optional[int] = None


@dataclass(frozen=True)
class ReadResponse:
    """Decoded response of one read port at the observation edge.

    ``sampled_widths`` records the width actually read for every logical field
    in this sampling window.  Independent expected values keep the specification
    precision in ``RESPONSE_SPEC_WIDTHS`` so a clipped port cannot pass as a
    full-width answer.
    """

    port: int
    valid: bool
    hit: Optional[int]
    ppn: Optional[int]
    pbmt: Optional[int]
    g_pbmt: Optional[int]
    perm: Permissions
    g_perm: GuestPermissions
    s2xlate: Optional[int]
    multi_hit: Optional[int] = None
    touch_valid: Optional[int] = None
    touch_way: Optional[int] = None
    sampled_widths: Mapping[str, int] = dataclass_field(
        default_factory=lambda: MappingProxyType({})
    )

    def as_tuple(self):
        return (
            self.hit,
            self.ppn,
            self.pbmt,
            self.g_pbmt,
            self.perm,
            self.g_perm,
            self.s2xlate,
        )

    def sampled_width(self, name):
        try:
            return self.sampled_widths[name]
        except KeyError:
            raise KeyError(f"response has no sampled width for {name!r}") from None

    def width_mismatches(self):
        return {
            name: (RESPONSE_SPEC_WIDTHS[name], width)
            for name, width in self.sampled_widths.items()
            if name in RESPONSE_SPEC_WIDTHS and RESPONSE_SPEC_WIDTHS[name] != width
        }


@dataclass(frozen=True)
class TouchOutput:
    valid: Optional[int]
    way: Optional[int]


@dataclass(frozen=True)
class CycleResult:
    """Outputs and input context captured at one rising edge."""

    cycle: int
    req_valid: tuple
    responses: tuple
    multi_hit: Optional[int]
    touch: tuple
    driven_inputs: dict
    snapshot: Any
    accepted: tuple = ()

    def response(self, port):
        return self.responses[port]

    def touch_of(self, port):
        return self.touch[port]


class TransactionError(RuntimeError):
    """Base error for transaction lifecycle violations."""


class UnsettledTransactionError(TransactionError):
    """Raised when finish finds issued or undelivered obligations."""


class TransactionTimeout(TransactionError):
    """Raised when a bounded acceptance/response wait expires."""


class ResponseTimingError(TransactionError):
    """Raised when a response is missing at its contracted observation edge."""


class ResponseNotAvailable(TransactionError):
    """Raised when a response is read before it has been captured."""


@dataclass
class TransactionHandle:
    """One issued transaction and its acceptance/response/delivery history.

    The four lifecycle states are kept distinct:

    - ``issued``: validated and queued by ``issue_*``; not yet seen by the DUT.
    - ``accepted``: sampled by the DUT at a rising edge.
    - ``responded``: a read response was captured at the observation edge.
    - ``delivered``: the captured response was returned to the caller.
    """

    uid: int
    kind: str
    channel: Optional[int]
    payload: Any
    issued_cycle: int
    csr: Optional[CsrContext] = None
    state: str = "issued"
    accepted_cycle: Optional[int] = None
    response_cycle: Optional[int] = None
    delivered_cycle: Optional[int] = None
    response: Optional[ReadResponse] = None

    @property
    def accepted(self):
        return self.accepted_cycle is not None

    @property
    def responded(self):
        return self.response is not None

    @property
    def delivered(self):
        return self.delivered_cycle is not None


@dataclass(frozen=True)
class FinishReport:
    """Settlement summary returned by ``finish``."""

    issued: int
    accepted: int
    responded: int
    delivered: int
    outstanding: int
    observe_cycles: int
    quiet: bool
    width_mismatches: Mapping[str, tuple] = dataclass_field(
        default_factory=lambda: MappingProxyType({})
    )
    ok: bool = True


def _snapshot_int(snapshot, name):
    try:
        return int(snapshot[name].as_int())
    except Exception:
        return None


def _snapshot_width(snapshot, pin, actual_widths):
    try:
        width = int(snapshot[pin].width)
    except Exception:
        width = 0
    if width <= 0:
        width = actual_widths.get(pin, 0) or 1
    return width


def _response_widths(port, snapshot, actual_widths):
    widths = {}
    for logical, template in RESPONSE_LOGICAL_PINS.items():
        pin = template.format(port=port)
        widths[logical] = _snapshot_width(snapshot, pin, actual_widths)
    return MappingProxyType(widths)


def response_field(response, name):
    """Return a logical response field value, including dotted perm names."""
    if not isinstance(response, ReadResponse):
        raise TypeError(f"response must be a ReadResponse, got {type(response).__name__}")
    direct = {
        "hit",
        "ppn",
        "pbmt",
        "g_pbmt",
        "s2xlate",
        "multi_hit",
        "touch_valid",
        "touch_way",
    }
    if name in direct:
        return getattr(response, name)
    if name.startswith("perm."):
        return getattr(response.perm, name.split(".", 1)[1])
    if name.startswith("g_perm."):
        return getattr(response.g_perm, name.split(".", 1)[1])
    raise KeyError(f"unknown response field {name!r}")


def _decode_read_response(
    port,
    snapshot,
    valid,
    *,
    multi_hit=None,
    touch=None,
    sampled_widths=None,
):
    prefix = f"io_r_resp_{port}_bits_"

    def field(suffix):
        return _snapshot_int(snapshot, prefix + suffix)

    perm = Permissions(
        pf=field("perm_0_pf"),
        af=field("perm_0_af"),
        v=field("perm_0_v"),
        d=field("perm_0_d"),
        a=field("perm_0_a"),
        u=field("perm_0_u"),
        x=field("perm_0_x"),
        w=field("perm_0_w"),
        r=field("perm_0_r"),
    )
    g_perm = GuestPermissions(
        pf=field("g_perm_0_pf"),
        af=field("g_perm_0_af"),
        d=field("g_perm_0_d"),
        a=field("g_perm_0_a"),
        x=field("g_perm_0_x"),
        w=field("g_perm_0_w"),
        r=field("g_perm_0_r"),
    )
    return ReadResponse(
        port=port,
        valid=valid,
        hit=field("hit"),
        ppn=field("ppn_0"),
        pbmt=field("pbmt_0"),
        g_pbmt=field("g_pbmt_0"),
        perm=perm,
        g_perm=g_perm,
        s2xlate=field("s2xlate_0"),
        multi_hit=multi_hit,
        touch_valid=None if touch is None else touch.valid,
        touch_way=None if touch is None else touch.way,
        sampled_widths=MappingProxyType({}) if sampled_widths is None else sampled_widths,
    )


def _decode_touch(port, snapshot):
    return TouchOutput(
        valid=_snapshot_int(snapshot, f"io_access_{port}_touch_ways_valid"),
        way=_snapshot_int(snapshot, f"io_access_{port}_touch_ways_bits"),
    )


# ---------------------------------------------------------------------------
# Transaction environment
# ---------------------------------------------------------------------------


class TLBFA2Env:
    """Public transaction API over the real TLBFA_2 pins.

    Tests only call these methods; they never drive physical pins, open an
    ``Execution``, or advance extra edges inside one.  The four lifecycle
    events are distinct:

    - ``issue_*`` validates and queues a request (not yet accepted).
    - ``accept``/``tick`` advances one edge and marks accepted transactions.
    - ``receive``/``response`` returns the immutable response captured at the
      observation edge, including its sampled widths.
    - ``finish`` verifies that every obligation is settled and the bounded
      quiet window shows no extra acceptance or response.

    ``step`` is a compatibility composite that issues, ticks and returns a
    ``CycleResult`` for one edge.
    """

    def __init__(self, dut, ut_check=None):
        self.dut = dut
        self.ports = TLBFA2Bundle(dut)
        self.dut.InitClock("clock")
        self.backend = XCommClockBackend(dut.GetXClock())
        self.ut_check = ut_check
        self.context = CsrContext()
        self.cycle = 0
        self._zero_inputs = {name: 0 for name in DRIVEN_INPUT_PORTS}
        self._at_falling = False
        self._closed = False
        self._finished = False
        self._next_uid = 1
        self._handles = []
        self._pending = {}

    def _ensure_open(self):
        if self._closed:
            raise RuntimeError("environment is closed")
        if self._finished:
            raise RuntimeError("environment is finished; start a new case")

    def set_context(self, **fields):
        allowed = {
            "satp_asid",
            "vsatp_asid",
            "hgatp_vmid",
            "mbmc_BME",
            "mbmc_CMODE",
            "priv_fenceVirt",
            "pfRefresh_enable",
        }
        unknown = set(fields) - allowed
        if unknown:
            raise ValueError(f"unknown CSR context fields: {sorted(unknown)}")
        self.context = CsrContext(**{**self.context.__dict__, **fields})
        return self.context

    def _coerce(self, kind, value, cls):
        if isinstance(value, cls):
            return value
        if isinstance(value, Mapping):
            return cls.from_mapping(value, require_all=True)
        raise TypeError(f"{kind} must be {cls.__name__} or a complete mapping")

    def _issue(self, kind, channel, payload, csr):
        self._ensure_open()
        if csr is not None and not isinstance(csr, CsrContext):
            raise TypeError("csr must be a CsrContext or None")
        key = (kind, channel)
        if key in self._pending:
            raise TransactionError(
                f"a {kind} transaction is already pending on channel {channel!r}; "
                "advance an edge with accept/tick first"
            )
        handle = TransactionHandle(
            uid=self._next_uid,
            kind=kind,
            channel=channel,
            payload=payload,
            issued_cycle=self.cycle,
            csr=csr,
        )
        self._next_uid += 1
        self._handles.append(handle)
        self._pending[key] = handle
        return handle

    def issue_read(self, port, request, *, csr=None):
        """Validate and queue one read request (issued, not yet accepted)."""
        if type(port) is not int or port not in (0, 1):
            raise ValueError(f"port must be 0 or 1, got {port!r}")
        request = self._coerce("request", request, ReadRequest)
        return self._issue("read", port, request, csr)

    def issue_write(self, entry, *, csr=None):
        """Validate and queue one write entry (issued, not yet accepted)."""
        entry = self._coerce("entry", entry, WriteEntry)
        return self._issue("write", None, entry, csr)

    def issue_sfence(self, event, *, csr=None):
        """Validate and queue one sfence event (issued, not yet accepted)."""
        event = self._coerce("event", event, SfenceEvent)
        return self._issue("sfence", None, event, csr)

    def _active_csr(self, tick_csr):
        candidates = []
        if tick_csr is not None:
            if not isinstance(tick_csr, CsrContext):
                raise TypeError("csr must be a CsrContext or None")
            candidates.append(tick_csr)
        for handle in self._pending.values():
            if handle.csr is not None:
                candidates.append(handle.csr)
        if not candidates:
            return self.context
        first = candidates[0]
        for other in candidates[1:]:
            if other != first:
                raise ValueError("conflicting CSR contexts on the same clock edge")
        return first

    def _payload(self, csr, pf_clear):
        payload = dict(self._zero_inputs)
        active_csr = self.context if csr is None else csr
        payload.update(active_csr.to_pins())
        for (kind, channel), handle in self._pending.items():
            if kind == "read":
                payload.update(handle.payload.to_pins(channel))
            elif kind == "write":
                payload.update(handle.payload.to_pins())
            elif kind == "sfence":
                payload.update(handle.payload.to_pins())
            else:
                raise TransactionError(f"unknown transaction kind {kind!r}")
        payload["io_pfClear"] = _check_bits("pf_clear", pf_clear, 1)
        return payload

    async def reset(self, hold_cycles=2):
        """Assert asynchronous reset across edges, then release with idle inputs."""
        self._ensure_open()
        if hold_cycles < 1:
            raise ValueError("hold_cycles must be >= 1")
        if self._pending:
            raise TransactionError(
                "cannot reset while transactions are issued but not accepted"
            )
        self.context = CsrContext()
        payload = dict(self._zero_inputs)
        payload.update(self.context.to_pins())
        payload["reset"] = 1
        async with Execution(self.backend):
            if not self._at_falling:
                await FallingEdge(self.dut.clock)
                self._at_falling = True
            self.ports.drive(payload)
            for index in range(hold_cycles):
                await RisingEdge(self.dut.clock)
                await FallingEdge(self.dut.clock)
                if index + 1 < hold_cycles:
                    self.ports.drive(payload)
            payload["reset"] = 0
            self.ports.drive(payload)
            await RisingEdge(self.dut.clock)
            await FallingEdge(self.dut.clock)
        self.cycle += hold_cycles + 1

    async def tick(self, *, pf_clear=0, csr=None):
        """Advance one clock edge and accept every currently issued transaction."""
        self._ensure_open()
        active_csr = self._active_csr(csr)
        payload = self._payload(active_csr, pf_clear)
        pending_handles = tuple(self._pending.values())
        async with Execution(self.backend):
            if not self._at_falling:
                await FallingEdge(self.dut.clock)
                self._at_falling = True
            self.ports.drive(payload)
            await RisingEdge(self.dut.clock)
            await FallingEdge(self.dut.clock)
            await CombStable()
            snapshot = self.ports.sample()
        self.cycle += 1
        req_valid = (
            ("read", 0) in self._pending,
            ("read", 1) in self._pending,
        )
        multi_hit = _snapshot_int(snapshot, "io_multiHit")
        touch = (
            _decode_touch(0, snapshot),
            _decode_touch(1, snapshot),
        )
        actual_widths = self.ports.actual_widths()
        widths = (
            _response_widths(0, snapshot, actual_widths),
            _response_widths(1, snapshot, actual_widths),
        )
        responses = (
            _decode_read_response(
                0,
                snapshot,
                req_valid[0],
                multi_hit=multi_hit,
                touch=touch[0],
                sampled_widths=widths[0],
            ),
            _decode_read_response(
                1,
                snapshot,
                req_valid[1],
                multi_hit=multi_hit,
                touch=touch[1],
                sampled_widths=widths[1],
            ),
        )
        for handle in pending_handles:
            handle.accepted_cycle = self.cycle
            if handle.kind == "read":
                handle.response_cycle = self.cycle
                handle.response = responses[handle.channel]
                handle.state = "responded"
            else:
                handle.state = "accepted"
        self._pending.clear()
        return CycleResult(
            cycle=self.cycle,
            req_valid=req_valid,
            responses=responses,
            multi_hit=multi_hit,
            touch=touch,
            driven_inputs=payload,
            snapshot=snapshot,
            accepted=pending_handles,
        )

    async def accept(self, handle, *, timeout_cycles=1):
        """Advance at most ``timeout_cycles`` edges until ``handle`` is accepted."""
        self._ensure_open()
        self._check_handle(handle)
        if timeout_cycles < 1:
            raise ValueError("timeout_cycles must be >= 1")
        if handle.accepted:
            return handle
        for _ in range(timeout_cycles):
            await self.tick()
            if handle.accepted:
                return handle
        raise TransactionTimeout(
            f"transaction uid={handle.uid} was not accepted within "
            f"{timeout_cycles} edge(s)"
        )

    def response(self, handle):
        """Return the captured immutable response and mark it delivered."""
        self._ensure_open()
        self._check_handle(handle)
        if handle.kind != "read":
            raise TypeError("only read requests have a read response")
        if handle.response is None:
            raise ResponseNotAvailable(
                f"transaction uid={handle.uid} has no captured response yet; "
                "call accept/tick or await receive first"
            )
        if handle.delivered_cycle is None:
            handle.delivered_cycle = self.cycle
            handle.state = "delivered"
        return handle.response

    async def receive(self, handle, *, timeout_cycles=1):
        """Wait a bounded edge for a read response, return it and mark delivered."""
        self._ensure_open()
        self._check_handle(handle)
        if handle.kind != "read":
            raise TypeError("only read requests have a read response")
        if timeout_cycles < 1:
            raise ValueError("timeout_cycles must be >= 1")
        if handle.response is not None:
            return self.response(handle)
        if handle.accepted:
            raise ResponseTimingError(
                f"transaction uid={handle.uid} was accepted at cycle "
                f"{handle.accepted_cycle} but no response was captured at its "
                "observation edge"
            )
        for _ in range(timeout_cycles):
            await self.tick()
            if handle.response is not None:
                return self.response(handle)
            if handle.accepted:
                raise ResponseTimingError(
                    f"transaction uid={handle.uid} was accepted at cycle "
                    f"{handle.accepted_cycle} but no response was captured at its "
                    "observation edge"
                )
        raise TransactionTimeout(
            f"transaction uid={handle.uid} had no response within "
            f"{timeout_cycles} edge(s)"
        )

    async def finish(self, *, timeout_cycles=1, observe_cycles=1):
        """Verify every issued transaction is settled and the quiet window is empty.

        Pending issued transactions are reported, never auto-issued or
        auto-accepted.  Captured but undelivered responses are reported too.
        """
        self._ensure_open()
        if timeout_cycles < 1:
            raise ValueError("timeout_cycles must be >= 1")
        if observe_cycles < 0:
            raise ValueError("observe_cycles must be >= 0")
        if observe_cycles > timeout_cycles:
            raise ValueError("observe_cycles cannot exceed timeout_cycles")
        pending = tuple(self._pending.values())
        undelivered = tuple(
            h
            for h in self._handles
            if h.kind == "read" and h.response is not None and not h.delivered
        )
        if pending or undelivered:
            details = [
                f"uid={h.uid} {h.kind} state={h.state}" for h in pending + undelivered
            ]
            raise UnsettledTransactionError(
                "unsettled transactions at finish: " + "; ".join(details)
            )
        for _ in range(observe_cycles):
            result = await self.tick()
            if result.accepted or any(result.req_valid):
                raise UnsettledTransactionError(
                    "idle finish window unexpectedly accepted a transaction"
                )
            if any(resp.valid for resp in result.responses):
                raise UnsettledTransactionError(
                    "idle finish window unexpectedly produced a consumed response"
                )
        accepted = sum(1 for h in self._handles if h.accepted)
        responded = sum(1 for h in self._handles if h.response is not None)
        delivered = sum(1 for h in self._handles if h.delivered)
        outstanding = len(pending) + len(undelivered)
        self._finished = True
        return FinishReport(
            issued=len(self._handles),
            accepted=accepted,
            responded=responded,
            delivered=delivered,
            outstanding=outstanding,
            observe_cycles=observe_cycles,
            quiet=True,
            width_mismatches=MappingProxyType(self.ports.width_mismatches()),
            ok=True,
        )

    def _check_handle(self, handle):
        if not isinstance(handle, TransactionHandle):
            raise TypeError(
                f"handle must be a TransactionHandle, got {type(handle).__name__}"
            )
        if handle not in self._handles:
            raise ValueError("handle was not issued by this environment")

    async def step(
        self,
        *,
        req0: Optional[ReadRequest] = None,
        req1: Optional[ReadRequest] = None,
        write: Optional[WriteEntry] = None,
        sfence: Optional[SfenceEvent] = None,
        pf_clear: int = 0,
        csr: Optional[CsrContext] = None,
    ):
        """Compatibility composite: issue, advance one edge and return CycleResult."""
        self._ensure_open()
        if csr is not None and not isinstance(csr, CsrContext):
            raise TypeError("csr must be a CsrContext or None")
        handles = []
        if req0 is not None:
            handles.append(self.issue_read(0, req0, csr=csr))
        if req1 is not None:
            handles.append(self.issue_read(1, req1, csr=csr))
        if write is not None:
            handles.append(self.issue_write(write, csr=csr))
        if sfence is not None:
            handles.append(self.issue_sfence(sfence, csr=csr))
        result = await self.tick(pf_clear=pf_clear, csr=csr)
        for handle in handles:
            if handle.kind == "read" and handle.response is not None:
                handle.delivered_cycle = self.cycle
                handle.state = "delivered"
        return result

    async def idle(self, cycles=1):
        """Advance idle edges with no requests or writes."""
        result = None
        for _ in range(cycles):
            result = await self.step()
        return result

    def check_response(
        self, point_id, *, expected, response, include_widths=True, local=False
    ):
        """Compare expected fields at spec precision against a sampled response.

        ``expected`` maps logical field names (for example ``hit``, ``ppn``,
        ``multi_hit``, ``perm.r``) to values computed independently from the
        specification.  By default each pair also carries the specification
        width for expected and the sampled width for actual, so a clipped port
        cannot pass by matching only low bits.  ``local=True`` routes the
        comparison through the Toffee Scoreboard for environment self-checks.
        """
        if not isinstance(response, ReadResponse):
            raise TypeError(
                f"response must be a ReadResponse, got {type(response).__name__}"
            )
        if not isinstance(expected, Mapping):
            raise TypeError("expected response must be a mapping of field names")
        if not expected:
            raise ValueError("expected response must name at least one field")
        unknown = sorted(set(expected) - set(RESPONSE_LOGICAL_PINS))
        if unknown:
            raise ValueError(f"unknown expected response fields: {unknown}")
        ordered = [name for name in RESPONSE_LOGICAL_PINS if name in expected]
        if include_widths:
            exp = tuple(
                (int(expected[name]), RESPONSE_SPEC_WIDTHS[name]) for name in ordered
            )
            act = tuple(
                (response_field(response, name), response.sampled_width(name))
                for name in ordered
            )
        else:
            exp = tuple(int(expected[name]) for name in ordered)
            act = tuple(response_field(response, name) for name in ordered)
        if local:
            self.local_check(point_id, expected=exp, actual=act)
        else:
            self.check(point_id, expected=exp, actual=act)
        return response

    def local_check(self, point_id, *, expected, actual):
        """Compare through Toffee Scoreboard without matrix bookkeeping."""
        Scoreboard(point_id).check(expected=expected, actual=actual)

    def check(self, point_id, *, expected, actual):
        """Compare expected and actual through the registered ut_check fixture."""
        if self.ut_check is None:
            self.local_check(point_id, expected=expected, actual=actual)
            return
        self.ut_check(point_id, expected=expected, actual=actual)

    def close(self):
        if not self._closed:
            try:
                self.backend.close()
            finally:
                self._closed = True


# ---------------------------------------------------------------------------
# Minimal legal transactions and independent expectations
# ---------------------------------------------------------------------------

MINIMAL_SECTOR_TAG = 0x2468
MINIMAL_SECTOR_ASID = 3
MINIMAL_SECTOR_ENTRY_PPN = 0x34560 >> 3
MINIMAL_SECTOR_PPN_LOW = 5
MINIMAL_SECTOR_SUBPAGE = 2
MINIMAL_SECTOR_VPN = 0x12342
MINIMAL_SECTOR_PPN = 0x34565


def minimal_read_request(vpn=0x1234, *, s2xlate=0, from_hw_prefetch=0):
    """Smallest legal read request for cold/basic API checks."""
    return ReadRequest(vpn=vpn, s2xlate=s2xlate, from_hw_prefetch=from_hw_prefetch)


def minimal_sector_write_entry(*, way=0):
    """Canonical CK-SECTOR 4 KiB leaf entry with every field explicit."""
    return WriteEntry(
        way=way,
        s2xlate=0,
        s1_tag=MINIMAL_SECTOR_TAG,
        s1_asid=MINIMAL_SECTOR_ASID,
        s1_vmid=0,
        s1_n=0,
        s1_pbmt=0,
        s1_perm_d=0,
        s1_perm_a=1,
        s1_perm_g=0,
        s1_perm_u=0,
        s1_perm_x=0,
        s1_perm_w=0,
        s1_perm_r=1,
        s1_level=0,
        s1_v=1,
        s1_ppn=MINIMAL_SECTOR_ENTRY_PPN,
        s1_ppn_low=(0, 0, MINIMAL_SECTOR_PPN_LOW, 0, 0, 0, 0, 0),
        s1_valididx=(0, 0, 1, 0, 0, 0, 0, 0),
        s1_pteidx=(0, 0, 0, 0, 0, 0, 0, 0),
        s1_pf=0,
        s1_af=0,
        s2_tag=0,
        s2_vmid=0,
        s2_n=0,
        s2_pbmt=0,
        s2_ppn=0,
        s2_perm_d=0,
        s2_perm_a=0,
        s2_perm_x=0,
        s2_perm_w=0,
        s2_perm_r=0,
        s2_level=0,
        s2_gpf=0,
        s2_gaf=0,
        from_hw_prefetch=0,
    )


def expected_cold_read():
    """Independent CK-COLD expectation for an empty table."""
    return {"hit": 0, "multi_hit": 0}


def expected_sector_leaf_read(
    vpn,
    *,
    tag=MINIMAL_SECTOR_TAG,
    valididx=(0, 0, 1, 0, 0, 0, 0, 0),
    entry_ppn=MINIMAL_SECTOR_ENTRY_PPN,
    ppn_low=(0, 0, MINIMAL_SECTOR_PPN_LOW, 0, 0, 0, 0, 0),
):
    """Independent CK-SECTOR rule for the canonical 4 KiB leaf entry.

    The caller keeps ASID/s2xlate matched (satp_asid=3, s2xlate=0) as required
    by component_spec.md#CK-SECTOR; hit and PPN come only from the written entry
    fields and the query VPN.
    """
    _check_bits("vpn", vpn, 38)
    subpage = vpn & 0x7
    if (vpn >> 3) != tag or valididx[subpage] != 1:
        return {"hit": 0}
    return {"hit": 1, "ppn": (entry_ppn << 3) | ppn_low[subpage]}


def entry_matches_read(
    entry,
    vpn,
    *,
    req_s2xlate=0,
    satp_asid=0,
    vsatp_asid=0,
    hgatp_vmid=0,
):
    """Independent tag/identity match rule from the confirmed TLB contract."""
    _check_bits("vpn", vpn, 38)
    if not isinstance(entry, WriteEntry):
        raise TypeError("entry must be a WriteEntry")
    req_mode = int(req_s2xlate)
    if int(entry.s2xlate) != req_mode:
        return False
    if not int(entry.s1_perm_g):
        expected_asid = int(vsatp_asid) if req_mode != 0 else int(satp_asid)
        if int(entry.s1_asid) != expected_asid:
            return False
    if req_mode != 0 and int(entry.s1_vmid) != int(hgatp_vmid):
        return False
    tag_vpn = (int(vpn) >> 3) & ((1 << 35) - 1)
    tag = int(entry.s1_tag)
    level = int(entry.s1_level)
    n = int(entry.s1_n)
    if level == 0 and not n:
        if tag != tag_vpn:
            return False
        return int(entry.s1_valididx[int(vpn) & 7]) == 1
    if level == 0 and n:
        return (tag >> 1) == (tag_vpn >> 1)
    if level == 1:
        return (tag >> 6) == (tag_vpn >> 6)
    if level == 2:
        return (tag >> 15) == (tag_vpn >> 15)
    return (tag >> 24) == (tag_vpn >> 24)


def expected_ppn_for_entry(entry, vpn):
    """Independent VPN-to-PPN rule for leaf, N=1 and level 1/2/3 entries."""
    _check_bits("vpn", vpn, 38)
    if not isinstance(entry, WriteEntry):
        raise TypeError("entry must be a WriteEntry")
    base = (int(entry.s1_ppn) << 3) & ((1 << 36) - 1)
    level = int(entry.s1_level)
    n = int(entry.s1_n)
    if level == 0 and not n:
        return (base & ~0x7) | int(entry.s1_ppn_low[int(vpn) & 7])
    if level == 0 and n:
        return (base & ~0xF) | (int(vpn) & 0xF)
    mask = (1 << (9 * level)) - 1
    return (base & ~mask) | (int(vpn) & mask)


def expected_read_from_history(
    entries,
    vpn,
    *,
    req_s2xlate=0,
    satp_asid=0,
    vsatp_asid=0,
    hgatp_vmid=0,
    exclude_ways=(),
):
    """Independent expected read result from the accepted write history.

    ``exclude_ways`` models the confirmed same-edge write/read exclusion rule:
    the written way is removed from the same-edge comparison and the new value
    is not bypassed.  Two or more matching ways are reported as a multi-hit
    conflict with no valid translation.
    """
    excluded = {int(way) for way in exclude_ways}
    matches = [
        entry
        for entry in entries
        if int(entry.way) not in excluded
        and entry_matches_read(
            entry,
            vpn,
            req_s2xlate=req_s2xlate,
            satp_asid=satp_asid,
            vsatp_asid=vsatp_asid,
            hgatp_vmid=hgatp_vmid,
        )
    ]
    if not matches:
        return {"hit": 0, "multi_hit": 0}
    if len(matches) > 1:
        return {"hit": 0, "multi_hit": 1}
    return {
        "hit": 1,
        "ppn": expected_ppn_for_entry(matches[0], vpn),
        "multi_hit": 0,
    }
