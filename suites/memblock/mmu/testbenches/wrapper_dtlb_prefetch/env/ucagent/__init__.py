"""Port bindings and ownership contract for TlbStorageWrapper_3.

Sources:
- ``TlbStorageWrapper_3/component_spec.md`` "当前 RTL 端口核对表".
- ``ut_project/docs/spec/design/TlbStorageWrapper_3.md`` port and observation notes.

The module binds every real DUT port once, keeps inputs and outputs in separate
Bundles, and validates direction and ownership at construction time.  Spec
widths are kept in ``SPEC_INPUT_PORTS`` / ``SPEC_OUTPUT_PORTS`` and compared with
the bound runtime widths by ``width_mismatches()``; output leaves are bound
without a fixed width so a restored wider implementation is accepted by the
same path and is compared automatically once the comparison uses the sampled
value.
"""

from __future__ import annotations

from toffee import Bundle

CLOCK_PORT = "clock"
RESET_PORT = "reset"

SPEC_INPUT_PORTS = {
    "clock": 1,
    "reset": 1,
    "io_sfence_valid": 1,
    "io_sfence_bits_rs1": 1,
    "io_sfence_bits_rs2": 1,
    "io_sfence_bits_addr": 50,
    "io_sfence_bits_id": 16,
    "io_sfence_bits_hv": 1,
    "io_sfence_bits_hg": 1,
    "io_csr_satp_asid": 16,
    "io_csr_vsatp_asid": 16,
    "io_csr_hgatp_vmid": 16,
    "io_csr_mbmc_BME": 1,
    "io_csr_mbmc_CMODE": 1,
    "io_csr_priv_fenceVirt": 1,
    "io_csr_pfRefresh_enable": 1,
    "io_r_req_0_valid": 1,
    "io_r_req_0_bits_vpn": 38,
    "io_r_req_0_bits_s2xlate": 2,
    "io_r_req_0_bits_fromHwPrefetch": 1,
    "io_r_req_1_valid": 1,
    "io_r_req_1_bits_vpn": 38,
    "io_r_req_1_bits_s2xlate": 2,
    "io_r_req_1_bits_fromHwPrefetch": 1,
    "io_r_req_2_valid": 1,
    "io_r_req_2_bits_vpn": 38,
    "io_r_req_2_bits_s2xlate": 2,
    "io_r_req_2_bits_fromHwPrefetch": 1,
    "io_w_valid": 1,
    "io_w_bits_data_s2xlate": 2,
    "io_w_bits_data_s1_entry_tag": 35,
    "io_w_bits_data_s1_entry_asid": 16,
    "io_w_bits_data_s1_entry_vmid": 14,
    "io_w_bits_data_s1_entry_n": 1,
    "io_w_bits_data_s1_entry_pbmt": 2,
    "io_w_bits_data_s1_entry_perm_d": 1,
    "io_w_bits_data_s1_entry_perm_a": 1,
    "io_w_bits_data_s1_entry_perm_g": 1,
    "io_w_bits_data_s1_entry_perm_u": 1,
    "io_w_bits_data_s1_entry_perm_x": 1,
    "io_w_bits_data_s1_entry_perm_w": 1,
    "io_w_bits_data_s1_entry_perm_r": 1,
    "io_w_bits_data_s1_entry_level": 2,
    "io_w_bits_data_s1_entry_v": 1,
    "io_w_bits_data_s1_entry_ppn": 41,
    "io_w_bits_data_s1_ppn_low_0": 3,
    "io_w_bits_data_s1_ppn_low_1": 3,
    "io_w_bits_data_s1_ppn_low_2": 3,
    "io_w_bits_data_s1_ppn_low_3": 3,
    "io_w_bits_data_s1_ppn_low_4": 3,
    "io_w_bits_data_s1_ppn_low_5": 3,
    "io_w_bits_data_s1_ppn_low_6": 3,
    "io_w_bits_data_s1_ppn_low_7": 3,
    "io_w_bits_data_s1_valididx_0": 1,
    "io_w_bits_data_s1_valididx_1": 1,
    "io_w_bits_data_s1_valididx_2": 1,
    "io_w_bits_data_s1_valididx_3": 1,
    "io_w_bits_data_s1_valididx_4": 1,
    "io_w_bits_data_s1_valididx_5": 1,
    "io_w_bits_data_s1_valididx_6": 1,
    "io_w_bits_data_s1_valididx_7": 1,
    "io_w_bits_data_s1_pteidx_0": 1,
    "io_w_bits_data_s1_pteidx_1": 1,
    "io_w_bits_data_s1_pteidx_2": 1,
    "io_w_bits_data_s1_pteidx_3": 1,
    "io_w_bits_data_s1_pteidx_4": 1,
    "io_w_bits_data_s1_pteidx_5": 1,
    "io_w_bits_data_s1_pteidx_6": 1,
    "io_w_bits_data_s1_pteidx_7": 1,
    "io_w_bits_data_s1_pf": 1,
    "io_w_bits_data_s1_af": 1,
    "io_w_bits_data_s2_entry_tag": 38,
    "io_w_bits_data_s2_entry_vmid": 14,
    "io_w_bits_data_s2_entry_n": 1,
    "io_w_bits_data_s2_entry_pbmt": 2,
    "io_w_bits_data_s2_entry_ppn": 38,
    "io_w_bits_data_s2_entry_perm_d": 1,
    "io_w_bits_data_s2_entry_perm_a": 1,
    "io_w_bits_data_s2_entry_perm_x": 1,
    "io_w_bits_data_s2_entry_perm_w": 1,
    "io_w_bits_data_s2_entry_perm_r": 1,
    "io_w_bits_data_s2_entry_level": 2,
    "io_w_bits_data_s2_gpf": 1,
    "io_w_bits_data_s2_gaf": 1,
    "io_w_bits_data_fromHwPrefetch": 1,
    "io_pfClear": 1,
}

SPEC_OUTPUT_PORTS = {
    "io_multiHit": 1,
    "io_r_resp_0_bits_hit": 1,
    "io_r_resp_0_bits_ppn_0": 36,
    "io_r_resp_0_bits_pbmt_0": 2,
    "io_r_resp_0_bits_g_pbmt_0": 2,
    "io_r_resp_0_bits_perm_0_pf": 1,
    "io_r_resp_0_bits_perm_0_af": 1,
    "io_r_resp_0_bits_perm_0_v": 1,
    "io_r_resp_0_bits_perm_0_d": 1,
    "io_r_resp_0_bits_perm_0_a": 1,
    "io_r_resp_0_bits_perm_0_u": 1,
    "io_r_resp_0_bits_perm_0_x": 1,
    "io_r_resp_0_bits_perm_0_w": 1,
    "io_r_resp_0_bits_perm_0_r": 1,
    "io_r_resp_0_bits_g_perm_0_pf": 1,
    "io_r_resp_0_bits_g_perm_0_af": 1,
    "io_r_resp_0_bits_g_perm_0_d": 1,
    "io_r_resp_0_bits_g_perm_0_a": 1,
    "io_r_resp_0_bits_g_perm_0_x": 1,
    "io_r_resp_0_bits_g_perm_0_w": 1,
    "io_r_resp_0_bits_g_perm_0_r": 1,
    "io_r_resp_1_bits_hit": 1,
    "io_r_resp_1_bits_ppn_0": 36,
    "io_r_resp_1_bits_pbmt_0": 2,
    "io_r_resp_1_bits_g_pbmt_0": 2,
    "io_r_resp_1_bits_perm_0_pf": 1,
    "io_r_resp_1_bits_perm_0_af": 1,
    "io_r_resp_1_bits_perm_0_v": 1,
    "io_r_resp_1_bits_perm_0_d": 1,
    "io_r_resp_1_bits_perm_0_a": 1,
    "io_r_resp_1_bits_perm_0_u": 1,
    "io_r_resp_1_bits_perm_0_x": 1,
    "io_r_resp_1_bits_perm_0_w": 1,
    "io_r_resp_1_bits_perm_0_r": 1,
    "io_r_resp_1_bits_g_perm_0_pf": 1,
    "io_r_resp_1_bits_g_perm_0_af": 1,
    "io_r_resp_1_bits_g_perm_0_d": 1,
    "io_r_resp_1_bits_g_perm_0_a": 1,
    "io_r_resp_1_bits_g_perm_0_x": 1,
    "io_r_resp_1_bits_g_perm_0_w": 1,
    "io_r_resp_1_bits_g_perm_0_r": 1,
    "io_r_resp_2_bits_hit": 1,
    "io_r_resp_2_bits_ppn_0": 36,
    "io_r_resp_2_bits_pbmt_0": 2,
    "io_r_resp_2_bits_g_pbmt_0": 2,
    "io_r_resp_2_bits_perm_0_pf": 1,
    "io_r_resp_2_bits_perm_0_af": 1,
    "io_r_resp_2_bits_perm_0_v": 1,
    "io_r_resp_2_bits_perm_0_d": 1,
    "io_r_resp_2_bits_perm_0_a": 1,
    "io_r_resp_2_bits_perm_0_u": 1,
    "io_r_resp_2_bits_perm_0_x": 1,
    "io_r_resp_2_bits_perm_0_w": 1,
    "io_r_resp_2_bits_perm_0_r": 1,
    "io_r_resp_2_bits_g_perm_0_pf": 1,
    "io_r_resp_2_bits_g_perm_0_af": 1,
    "io_r_resp_2_bits_g_perm_0_d": 1,
    "io_r_resp_2_bits_g_perm_0_a": 1,
    "io_r_resp_2_bits_g_perm_0_x": 1,
    "io_r_resp_2_bits_g_perm_0_w": 1,
    "io_r_resp_2_bits_g_perm_0_r": 1,
}

INPUT_PORT_NAMES = tuple(
    name
    for name in SPEC_INPUT_PORTS
    if name not in (CLOCK_PORT, RESET_PORT)
)

PORT_OWNERS = {
    CLOCK_PORT: "execution_backend",
    RESET_PORT: "env_reset_control",
    **{name: "env_input_driver" for name in INPUT_PORT_NAMES},
    **{name: "env_output_monitor" for name in SPEC_OUTPUT_PORTS},
}


def _validate_manifest(dut):
    """Reject missing ports and direction changes before binding."""
    all_spec = set(SPEC_INPUT_PORTS) | set(SPEC_OUTPUT_PORTS)
    missing = sorted(name for name in all_spec if not hasattr(dut, name))
    if missing:
        raise ValueError(
            "DUT is missing ports required by the component_spec table: "
            + ", ".join(missing)
        )
    for name in SPEC_INPUT_PORTS:
        pin = getattr(dut, name)
        if not pin.IsInIO() or pin.IsOutIO():
            raise ValueError(
                f"port direction mismatch for input {name}: expected input, "
                f"got IsInIO={pin.IsInIO()} IsOutIO={pin.IsOutIO()}"
            )
    for name in SPEC_OUTPUT_PORTS:
        pin = getattr(dut, name)
        if not pin.IsOutIO() or pin.IsInIO():
            raise ValueError(
                f"port direction mismatch for output {name}: expected output, "
                f"got IsInIO={pin.IsInIO()} IsOutIO={pin.IsOutIO()}"
            )


class TlbStoragePorts:
    """One binding of every exported port with explicit ownership."""

    def __init__(self, dut):
        self.dut = dut
        _validate_manifest(dut)

        self.clock_pin = getattr(dut, CLOCK_PORT)
        self.control = Bundle.bind(dut, {RESET_PORT: RESET_PORT})
        self.inputs = Bundle.bind(
            dut,
            {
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
                "io_r_req_2_valid": "io_r_req_2_valid",
                "io_r_req_2_bits_vpn": "io_r_req_2_bits_vpn",
                "io_r_req_2_bits_s2xlate": "io_r_req_2_bits_s2xlate",
                "io_r_req_2_bits_fromHwPrefetch": "io_r_req_2_bits_fromHwPrefetch",
                "io_w_valid": "io_w_valid",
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
        self.outputs = Bundle(
            io_multiHit=dut.io_multiHit,
            io_r_resp_0_bits_hit=dut.io_r_resp_0_bits_hit,
            io_r_resp_0_bits_ppn_0=dut.io_r_resp_0_bits_ppn_0,
            io_r_resp_0_bits_pbmt_0=dut.io_r_resp_0_bits_pbmt_0,
            io_r_resp_0_bits_g_pbmt_0=dut.io_r_resp_0_bits_g_pbmt_0,
            io_r_resp_0_bits_perm_0_pf=dut.io_r_resp_0_bits_perm_0_pf,
            io_r_resp_0_bits_perm_0_af=dut.io_r_resp_0_bits_perm_0_af,
            io_r_resp_0_bits_perm_0_v=dut.io_r_resp_0_bits_perm_0_v,
            io_r_resp_0_bits_perm_0_d=dut.io_r_resp_0_bits_perm_0_d,
            io_r_resp_0_bits_perm_0_a=dut.io_r_resp_0_bits_perm_0_a,
            io_r_resp_0_bits_perm_0_u=dut.io_r_resp_0_bits_perm_0_u,
            io_r_resp_0_bits_perm_0_x=dut.io_r_resp_0_bits_perm_0_x,
            io_r_resp_0_bits_perm_0_w=dut.io_r_resp_0_bits_perm_0_w,
            io_r_resp_0_bits_perm_0_r=dut.io_r_resp_0_bits_perm_0_r,
            io_r_resp_0_bits_g_perm_0_pf=dut.io_r_resp_0_bits_g_perm_0_pf,
            io_r_resp_0_bits_g_perm_0_af=dut.io_r_resp_0_bits_g_perm_0_af,
            io_r_resp_0_bits_g_perm_0_d=dut.io_r_resp_0_bits_g_perm_0_d,
            io_r_resp_0_bits_g_perm_0_a=dut.io_r_resp_0_bits_g_perm_0_a,
            io_r_resp_0_bits_g_perm_0_x=dut.io_r_resp_0_bits_g_perm_0_x,
            io_r_resp_0_bits_g_perm_0_w=dut.io_r_resp_0_bits_g_perm_0_w,
            io_r_resp_0_bits_g_perm_0_r=dut.io_r_resp_0_bits_g_perm_0_r,
            io_r_resp_1_bits_hit=dut.io_r_resp_1_bits_hit,
            io_r_resp_1_bits_ppn_0=dut.io_r_resp_1_bits_ppn_0,
            io_r_resp_1_bits_pbmt_0=dut.io_r_resp_1_bits_pbmt_0,
            io_r_resp_1_bits_g_pbmt_0=dut.io_r_resp_1_bits_g_pbmt_0,
            io_r_resp_1_bits_perm_0_pf=dut.io_r_resp_1_bits_perm_0_pf,
            io_r_resp_1_bits_perm_0_af=dut.io_r_resp_1_bits_perm_0_af,
            io_r_resp_1_bits_perm_0_v=dut.io_r_resp_1_bits_perm_0_v,
            io_r_resp_1_bits_perm_0_d=dut.io_r_resp_1_bits_perm_0_d,
            io_r_resp_1_bits_perm_0_a=dut.io_r_resp_1_bits_perm_0_a,
            io_r_resp_1_bits_perm_0_u=dut.io_r_resp_1_bits_perm_0_u,
            io_r_resp_1_bits_perm_0_x=dut.io_r_resp_1_bits_perm_0_x,
            io_r_resp_1_bits_perm_0_w=dut.io_r_resp_1_bits_perm_0_w,
            io_r_resp_1_bits_perm_0_r=dut.io_r_resp_1_bits_perm_0_r,
            io_r_resp_1_bits_g_perm_0_pf=dut.io_r_resp_1_bits_g_perm_0_pf,
            io_r_resp_1_bits_g_perm_0_af=dut.io_r_resp_1_bits_g_perm_0_af,
            io_r_resp_1_bits_g_perm_0_d=dut.io_r_resp_1_bits_g_perm_0_d,
            io_r_resp_1_bits_g_perm_0_a=dut.io_r_resp_1_bits_g_perm_0_a,
            io_r_resp_1_bits_g_perm_0_x=dut.io_r_resp_1_bits_g_perm_0_x,
            io_r_resp_1_bits_g_perm_0_w=dut.io_r_resp_1_bits_g_perm_0_w,
            io_r_resp_1_bits_g_perm_0_r=dut.io_r_resp_1_bits_g_perm_0_r,
            io_r_resp_2_bits_hit=dut.io_r_resp_2_bits_hit,
            io_r_resp_2_bits_ppn_0=dut.io_r_resp_2_bits_ppn_0,
            io_r_resp_2_bits_pbmt_0=dut.io_r_resp_2_bits_pbmt_0,
            io_r_resp_2_bits_g_pbmt_0=dut.io_r_resp_2_bits_g_pbmt_0,
            io_r_resp_2_bits_perm_0_pf=dut.io_r_resp_2_bits_perm_0_pf,
            io_r_resp_2_bits_perm_0_af=dut.io_r_resp_2_bits_perm_0_af,
            io_r_resp_2_bits_perm_0_v=dut.io_r_resp_2_bits_perm_0_v,
            io_r_resp_2_bits_perm_0_d=dut.io_r_resp_2_bits_perm_0_d,
            io_r_resp_2_bits_perm_0_a=dut.io_r_resp_2_bits_perm_0_a,
            io_r_resp_2_bits_perm_0_u=dut.io_r_resp_2_bits_perm_0_u,
            io_r_resp_2_bits_perm_0_x=dut.io_r_resp_2_bits_perm_0_x,
            io_r_resp_2_bits_perm_0_w=dut.io_r_resp_2_bits_perm_0_w,
            io_r_resp_2_bits_perm_0_r=dut.io_r_resp_2_bits_perm_0_r,
            io_r_resp_2_bits_g_perm_0_pf=dut.io_r_resp_2_bits_g_perm_0_pf,
            io_r_resp_2_bits_g_perm_0_af=dut.io_r_resp_2_bits_g_perm_0_af,
            io_r_resp_2_bits_g_perm_0_d=dut.io_r_resp_2_bits_g_perm_0_d,
            io_r_resp_2_bits_g_perm_0_a=dut.io_r_resp_2_bits_g_perm_0_a,
            io_r_resp_2_bits_g_perm_0_x=dut.io_r_resp_2_bits_g_perm_0_x,
            io_r_resp_2_bits_g_perm_0_w=dut.io_r_resp_2_bits_g_perm_0_w,
            io_r_resp_2_bits_g_perm_0_r=dut.io_r_resp_2_bits_g_perm_0_r,
        )
        self._check_ownership()

    def _check_ownership(self):
        """Every spec port has exactly one owner and one bound channel."""
        spec = set(SPEC_INPUT_PORTS) | set(SPEC_OUTPUT_PORTS)
        if set(PORT_OWNERS) != spec:
            raise ValueError("port ownership table does not match spec port manifest")
        input_names = set(INPUT_PORT_NAMES)
        bound_inputs = set(self.inputs.keys())
        bound_outputs = set(self.outputs.keys())
        bound_control = set(self.control.keys())
        if bound_inputs != input_names:
            raise ValueError(
                "input bundle fields differ from spec inputs: missing="
                f"{sorted(input_names - bound_inputs)} extra={sorted(bound_inputs - input_names)}"
            )
        if bound_control != {RESET_PORT}:
            raise ValueError(
                f"reset control bundle fields differ: {sorted(bound_control)}"
            )
        if bound_outputs != set(SPEC_OUTPUT_PORTS):
            raise ValueError(
                "output bundle fields differ from spec outputs: missing="
                f"{sorted(set(SPEC_OUTPUT_PORTS) - bound_outputs)} "
                f"extra={sorted(bound_outputs - set(SPEC_OUTPUT_PORTS))}"
            )
        if input_names & {CLOCK_PORT, RESET_PORT}:
            raise ValueError("clock or reset must not be driven by the payload driver")
        if bound_inputs & bound_outputs:
            raise ValueError("input and output bundles must not share pins")

    def width_mismatches(self):
        """Report spec-vs-bound widths without rejecting trimmed outputs.

        Output widths are sampled from the live binding so a restored wider
        port is observed through the same path; they are never fixed as an
        initialization premise.
        """
        snap = self.outputs.sample()
        mismatches = []
        for name, expected in SPEC_INPUT_PORTS.items():
            actual = int(getattr(self.dut, name).mWidth)
            if actual != expected:
                mismatches.append((name, "input", expected, actual))
        for name, expected in SPEC_OUTPUT_PORTS.items():
            actual = int(snap[name].width)
            if actual != expected:
                mismatches.append((name, "output", expected, actual))
        return mismatches


def bind_ports(dut):
    """Bind all real DUT ports and validate direction and ownership."""
    return TlbStoragePorts(dut)


from .environment import TlbCycleDriver, TlbStorageEnv
from .model import TlbReferenceModel
from .transactions import (
    AcceptedTransaction,
    CsrContext,
    CycleResponse,
    ExpectedPort,
    ReadRequest,
    SECTOR_EXPECTED_PPN,
    SECTOR_HIT_VPN,
    SECTOR_LEAF_ASID,
    SECTOR_LEAF_PPN_LOW,
    SECTOR_LEAF_PPN_PORT,
    SECTOR_LEAF_TAG,
    SECTOR_LEAF_VALIDIDX,
    SECTOR_MISS_VPN,
    SfenceRequest,
    WriteEntry,
    expected_cold_response,
    expected_minimal_leaf,
    minimal_leaf_context,
    minimal_leaf_write,
)

__all__ = [
    "AcceptedTransaction",
    "CLOCK_PORT",
    "CsrContext",
    "CycleResponse",
    "ExpectedPort",
    "INPUT_PORT_NAMES",
    "PORT_OWNERS",
    "ReadRequest",
    "RESET_PORT",
    "SECTOR_EXPECTED_PPN",
    "SECTOR_HIT_VPN",
    "SECTOR_LEAF_ASID",
    "SECTOR_LEAF_PPN_LOW",
    "SECTOR_LEAF_PPN_PORT",
    "SECTOR_LEAF_TAG",
    "SECTOR_LEAF_VALIDIDX",
    "SECTOR_MISS_VPN",
    "SPEC_INPUT_PORTS",
    "SPEC_OUTPUT_PORTS",
    "SfenceRequest",
    "TlbCycleDriver",
    "TlbStorageEnv",
    "TlbStoragePorts",
    "TlbReferenceModel",
    "WriteEntry",
    "bind_ports",
    "expected_cold_response",
    "expected_minimal_leaf",
    "minimal_leaf_context",
    "minimal_leaf_write",
]
