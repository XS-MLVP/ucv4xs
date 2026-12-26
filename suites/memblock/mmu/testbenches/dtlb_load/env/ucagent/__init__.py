"""TLB_1 port bundles, ownership checks and transaction environment.

The wrapper binds the real ports of the compiled Picker DUT
(``ut_project/dut/TLB_1``) to Toffee Bundles.  Port names and
specification widths come from ``TLB_1/component_spec.md`` Appendix A
(IO-000..IO-256) and the current RTL port table.  Functional paths bind
by port name so a cropped or restored output port does not change the
binding path; the readable width is reported separately by
:meth:`TLB1Ports.readable_widths` / :meth:`TLB1Ports.check_widths` so the
specification width is checked independently of the current build.

Port ownership is split so no pin has two writers:

* ``control.clock`` is owned by the ``Execution`` clock backend.
* ``control.reset`` is owned by the environment reset sequence.
* ``inputs`` (Query/Context/Fence/Return/Recover) are owned by the
  environment driver.
* ``outputs`` (Result/Walk/Protect/Retry/Count) are read-only monitors.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence

from toffee import (
    Bundle,
    CombStable,
    DriveStable,
    Execution,
    Field,
    RisingEdge,
    SamplingMonitor,
    Scoreboard,
    SyncDriver,
    XCommClockBackend,
)
from suites.memblock.mmu.testbenches.shared.env.ucagent_native import ucagent_execution

from suites.memblock.mmu.testbenches.dtlb_load.env.ucagent.transactions import LaneResponse, Offer, QueryRequest

__all__ = [
    "CONTROL_SPEC_WIDTHS",
    "INPUT_SPEC_WIDTHS",
    "OUTPUT_SPEC_WIDTHS",
    "SPEC_WIDTHS",
    "TLB1Ports",
    "bind_ports",
    "LANE_RESPONSE_FIELDS",
    "CycleRecord",
    "LaneLedger",
    "TLB1CycleDriver",
    "TLB1Env",
    "QueryRequest",
    "Offer",
    "LaneResponse",
    "expected_response_valid",
    "lane_input_fields",
]


# Timing / control pins (IO-000, IO-001).
CONTROL_SPEC_WIDTHS: dict[str, int] = {
    "clock": 1,
    "reset": 1,
}

# Producer inputs (Query, Context, Fence, Return, Recover) - IO-002..IO-050,
# IO-068..IO-082, IO-097..IO-111, IO-126..IO-140, IO-148..IO-152, IO-173..IO-231,
# IO-252..IO-254.  Clock/reset are intentionally excluded (owned separately).
INPUT_SPEC_WIDTHS: dict[str, int] = {
    # Fence
    "io_sfence_valid": 1,
    "io_sfence_bits_rs1": 1,
    "io_sfence_bits_rs2": 1,
    "io_sfence_bits_addr": 50,
    "io_sfence_bits_id": 16,
    "io_sfence_bits_hv": 1,
    "io_sfence_bits_hg": 1,
    # Context: satp / vsatp / hgatp
    "io_csr_satp_mode": 4,
    "io_csr_satp_asid": 16,
    "io_csr_satp_changed": 1,
    "io_csr_vsatp_mode": 4,
    "io_csr_vsatp_asid": 16,
    "io_csr_vsatp_changed": 1,
    "io_csr_hgatp_mode": 4,
    "io_csr_hgatp_vmid": 16,
    "io_csr_hgatp_changed": 1,
    # Context: mbmc / privilege / refresh / pmm
    "io_csr_mbmc_BME": 1,
    "io_csr_mbmc_CMODE": 1,
    "io_csr_priv_mxr": 1,
    "io_csr_priv_sum": 1,
    "io_csr_priv_vmxr": 1,
    "io_csr_priv_vsum": 1,
    "io_csr_priv_virt": 1,
    "io_csr_priv_virtChanged": 1,
    "io_csr_priv_fenceVirt": 1,
    "io_csr_priv_spvp": 1,
    "io_csr_priv_imode": 2,
    "io_csr_priv_dmode": 2,
    "io_csr_pfRefresh_enable": 1,
    "io_csr_pmm_mseccfg": 2,
    "io_csr_pmm_menvcfg": 2,
    "io_csr_pmm_henvcfg": 2,
    "io_csr_pmm_hstatus": 2,
    "io_csr_pmm_senvcfg": 2,
    # Query lane 0
    "io_requestor_0_req_valid": 1,
    "io_requestor_0_req_bits_vaddr": 50,
    "io_requestor_0_req_bits_fullva": 64,
    "io_requestor_0_req_bits_checkfullva": 1,
    "io_requestor_0_req_bits_cmd": 3,
    "io_requestor_0_req_bits_hyperinst": 1,
    "io_requestor_0_req_bits_hlvx": 1,
    "io_requestor_0_req_bits_kill": 1,
    "io_requestor_0_req_bits_fromHwPrefetch": 1,
    "io_requestor_0_req_bits_no_translate": 1,
    "io_requestor_0_req_bits_pmp_addr": 48,
    "io_requestor_0_req_bits_debug_robIdx_flag": 1,
    "io_requestor_0_req_bits_debug_robIdx_value": 8,
    "io_requestor_0_req_bits_debug_robIdx_isFormer": 1,
    "io_requestor_0_req_kill": 1,
    # Query lane 1
    "io_requestor_1_req_valid": 1,
    "io_requestor_1_req_bits_vaddr": 50,
    "io_requestor_1_req_bits_fullva": 64,
    "io_requestor_1_req_bits_checkfullva": 1,
    "io_requestor_1_req_bits_cmd": 3,
    "io_requestor_1_req_bits_hyperinst": 1,
    "io_requestor_1_req_bits_hlvx": 1,
    "io_requestor_1_req_bits_kill": 1,
    "io_requestor_1_req_bits_fromHwPrefetch": 1,
    "io_requestor_1_req_bits_no_translate": 1,
    "io_requestor_1_req_bits_pmp_addr": 48,
    "io_requestor_1_req_bits_debug_robIdx_flag": 1,
    "io_requestor_1_req_bits_debug_robIdx_value": 8,
    "io_requestor_1_req_bits_debug_robIdx_isFormer": 1,
    "io_requestor_1_req_kill": 1,
    # Query lane 2
    "io_requestor_2_req_valid": 1,
    "io_requestor_2_req_bits_vaddr": 50,
    "io_requestor_2_req_bits_fullva": 64,
    "io_requestor_2_req_bits_checkfullva": 1,
    "io_requestor_2_req_bits_cmd": 3,
    "io_requestor_2_req_bits_hyperinst": 1,
    "io_requestor_2_req_bits_hlvx": 1,
    "io_requestor_2_req_bits_kill": 1,
    "io_requestor_2_req_bits_fromHwPrefetch": 1,
    "io_requestor_2_req_bits_no_translate": 1,
    "io_requestor_2_req_bits_pmp_addr": 48,
    "io_requestor_2_req_bits_debug_robIdx_flag": 1,
    "io_requestor_2_req_bits_debug_robIdx_value": 8,
    "io_requestor_2_req_bits_debug_robIdx_isFormer": 1,
    "io_requestor_2_req_kill": 1,
    # Query lane 3 (reduced channel: no late req_kill, has frm_mabuf)
    "io_requestor_3_req_valid": 1,
    "io_requestor_3_req_bits_vaddr": 50,
    "io_requestor_3_req_bits_fullva": 64,
    "io_requestor_3_req_bits_checkfullva": 1,
    "io_requestor_3_req_bits_cmd": 3,
    "io_requestor_3_req_bits_hyperinst": 1,
    "io_requestor_3_req_bits_hlvx": 1,
    "io_requestor_3_req_bits_kill": 1,
    "io_requestor_3_req_bits_fromHwPrefetch": 1,
    "io_requestor_3_req_bits_no_translate": 1,
    "io_requestor_3_req_bits_pmp_addr": 48,
    "io_requestor_3_req_bits_frm_mabuf": 1,
    "io_requestor_3_req_bits_debug_robIdx_flag": 1,
    "io_requestor_3_req_bits_debug_robIdx_value": 8,
    "io_requestor_3_req_bits_debug_robIdx_isFormer": 1,
    # Recover: redirect and robPendingPtr
    "io_redirect_valid": 1,
    "io_redirect_bits_level": 1,
    "io_redirect_bits_robIdx_flag": 1,
    "io_redirect_bits_robIdx_value": 8,
    "io_redirect_bits_robIdx_isFormer": 1,
    "io_robPendingPtr_flag": 1,
    "io_robPendingPtr_value": 8,
    "io_robPendingPtr_isFormer": 1,
    # Return (PTW response, common)
    "io_ptw_resp_valid": 1,
    "io_ptw_resp_bits_s2xlate": 2,
    "io_ptw_resp_bits_getGpa": 1,
    "io_ptw_resp_bits_fromHwPrefetch": 1,
    # Return S1 entry
    "io_ptw_resp_bits_s1_entry_tag": 35,
    "io_ptw_resp_bits_s1_entry_asid": 16,
    "io_ptw_resp_bits_s1_entry_vmid": 14,
    "io_ptw_resp_bits_s1_entry_n": 1,
    "io_ptw_resp_bits_s1_entry_pbmt": 2,
    "io_ptw_resp_bits_s1_entry_perm_d": 1,
    "io_ptw_resp_bits_s1_entry_perm_a": 1,
    "io_ptw_resp_bits_s1_entry_perm_g": 1,
    "io_ptw_resp_bits_s1_entry_perm_u": 1,
    "io_ptw_resp_bits_s1_entry_perm_x": 1,
    "io_ptw_resp_bits_s1_entry_perm_w": 1,
    "io_ptw_resp_bits_s1_entry_perm_r": 1,
    "io_ptw_resp_bits_s1_entry_level": 2,
    "io_ptw_resp_bits_s1_entry_v": 1,
    "io_ptw_resp_bits_s1_entry_ppn": 41,
    "io_ptw_resp_bits_s1_addr_low": 3,
    "io_ptw_resp_bits_s1_ppn_low_0": 3,
    "io_ptw_resp_bits_s1_ppn_low_1": 3,
    "io_ptw_resp_bits_s1_ppn_low_2": 3,
    "io_ptw_resp_bits_s1_ppn_low_3": 3,
    "io_ptw_resp_bits_s1_ppn_low_4": 3,
    "io_ptw_resp_bits_s1_ppn_low_5": 3,
    "io_ptw_resp_bits_s1_ppn_low_6": 3,
    "io_ptw_resp_bits_s1_ppn_low_7": 3,
    "io_ptw_resp_bits_s1_valididx_0": 1,
    "io_ptw_resp_bits_s1_valididx_1": 1,
    "io_ptw_resp_bits_s1_valididx_2": 1,
    "io_ptw_resp_bits_s1_valididx_3": 1,
    "io_ptw_resp_bits_s1_valididx_4": 1,
    "io_ptw_resp_bits_s1_valididx_5": 1,
    "io_ptw_resp_bits_s1_valididx_6": 1,
    "io_ptw_resp_bits_s1_valididx_7": 1,
    "io_ptw_resp_bits_s1_pteidx_0": 1,
    "io_ptw_resp_bits_s1_pteidx_1": 1,
    "io_ptw_resp_bits_s1_pteidx_2": 1,
    "io_ptw_resp_bits_s1_pteidx_3": 1,
    "io_ptw_resp_bits_s1_pteidx_4": 1,
    "io_ptw_resp_bits_s1_pteidx_5": 1,
    "io_ptw_resp_bits_s1_pteidx_6": 1,
    "io_ptw_resp_bits_s1_pteidx_7": 1,
    "io_ptw_resp_bits_s1_pf": 1,
    "io_ptw_resp_bits_s1_af": 1,
    # Return S2 entry
    "io_ptw_resp_bits_s2_entry_tag": 38,
    "io_ptw_resp_bits_s2_entry_vmid": 14,
    "io_ptw_resp_bits_s2_entry_n": 1,
    "io_ptw_resp_bits_s2_entry_pbmt": 2,
    "io_ptw_resp_bits_s2_entry_ppn": 38,
    "io_ptw_resp_bits_s2_entry_perm_d": 1,
    "io_ptw_resp_bits_s2_entry_perm_a": 1,
    "io_ptw_resp_bits_s2_entry_perm_x": 1,
    "io_ptw_resp_bits_s2_entry_perm_w": 1,
    "io_ptw_resp_bits_s2_entry_perm_r": 1,
    "io_ptw_resp_bits_s2_entry_level": 2,
    "io_ptw_resp_bits_s2_gpf": 1,
    "io_ptw_resp_bits_s2_gaf": 1,
}

# Consumer outputs (Result, Walk, Protect, Retry, Count) - IO-051..IO-067,
# IO-083..IO-096, IO-112..IO-125, IO-141..IO-147, IO-153..IO-172,
# IO-232..IO-251, IO-255..IO-256.
OUTPUT_SPEC_WIDTHS: dict[str, int] = {
    # Result lane 0 (read/write exceptions public)
    "io_requestor_0_resp_valid": 1,
    "io_requestor_0_resp_bits_paddr_0": 48,
    "io_requestor_0_resp_bits_paddr_1": 48,
    "io_requestor_0_resp_bits_gpaddr_0": 64,
    "io_requestor_0_resp_bits_fullva": 64,
    "io_requestor_0_resp_bits_pbmt_0": 2,
    "io_requestor_0_resp_bits_miss": 1,
    "io_requestor_0_resp_bits_fastMiss": 1,
    "io_requestor_0_resp_bits_isForVSnonLeafPTE": 1,
    "io_requestor_0_resp_bits_excp_0_vaNeedExt": 1,
    "io_requestor_0_resp_bits_excp_0_isHyper": 1,
    "io_requestor_0_resp_bits_excp_0_gpf_ld": 1,
    "io_requestor_0_resp_bits_excp_0_gpf_st": 1,
    "io_requestor_0_resp_bits_excp_0_pf_ld": 1,
    "io_requestor_0_resp_bits_excp_0_pf_st": 1,
    "io_requestor_0_resp_bits_excp_0_af_ld": 1,
    "io_requestor_0_resp_bits_excp_0_af_st": 1,
    # Result lane 1 (read exceptions only)
    "io_requestor_1_resp_valid": 1,
    "io_requestor_1_resp_bits_paddr_0": 48,
    "io_requestor_1_resp_bits_paddr_1": 48,
    "io_requestor_1_resp_bits_gpaddr_0": 64,
    "io_requestor_1_resp_bits_fullva": 64,
    "io_requestor_1_resp_bits_pbmt_0": 2,
    "io_requestor_1_resp_bits_miss": 1,
    "io_requestor_1_resp_bits_fastMiss": 1,
    "io_requestor_1_resp_bits_isForVSnonLeafPTE": 1,
    "io_requestor_1_resp_bits_excp_0_vaNeedExt": 1,
    "io_requestor_1_resp_bits_excp_0_isHyper": 1,
    "io_requestor_1_resp_bits_excp_0_gpf_ld": 1,
    "io_requestor_1_resp_bits_excp_0_pf_ld": 1,
    "io_requestor_1_resp_bits_excp_0_af_ld": 1,
    # Result lane 2 (read exceptions only)
    "io_requestor_2_resp_valid": 1,
    "io_requestor_2_resp_bits_paddr_0": 48,
    "io_requestor_2_resp_bits_paddr_1": 48,
    "io_requestor_2_resp_bits_gpaddr_0": 64,
    "io_requestor_2_resp_bits_fullva": 64,
    "io_requestor_2_resp_bits_pbmt_0": 2,
    "io_requestor_2_resp_bits_miss": 1,
    "io_requestor_2_resp_bits_fastMiss": 1,
    "io_requestor_2_resp_bits_isForVSnonLeafPTE": 1,
    "io_requestor_2_resp_bits_excp_0_vaNeedExt": 1,
    "io_requestor_2_resp_bits_excp_0_isHyper": 1,
    "io_requestor_2_resp_bits_excp_0_gpf_ld": 1,
    "io_requestor_2_resp_bits_excp_0_pf_ld": 1,
    "io_requestor_2_resp_bits_excp_0_af_ld": 1,
    # Result lane 3 (reduced channel)
    "io_requestor_3_resp_valid": 1,
    "io_requestor_3_resp_bits_paddr_0": 48,
    "io_requestor_3_resp_bits_pbmt_0": 2,
    "io_requestor_3_resp_bits_miss": 1,
    "io_requestor_3_resp_bits_excp_0_gpf_ld": 1,
    "io_requestor_3_resp_bits_excp_0_pf_ld": 1,
    "io_requestor_3_resp_bits_excp_0_af_ld": 1,
    # Walk lanes 0..3
    "io_ptw_req_0_valid": 1,
    "io_ptw_req_0_bits_vpn": 38,
    "io_ptw_req_0_bits_s2xlate": 2,
    "io_ptw_req_0_bits_getGpa": 1,
    "io_ptw_req_0_bits_fromHwPrefetch": 1,
    "io_ptw_req_1_valid": 1,
    "io_ptw_req_1_bits_vpn": 38,
    "io_ptw_req_1_bits_s2xlate": 2,
    "io_ptw_req_1_bits_getGpa": 1,
    "io_ptw_req_1_bits_fromHwPrefetch": 1,
    "io_ptw_req_2_valid": 1,
    "io_ptw_req_2_bits_vpn": 38,
    "io_ptw_req_2_bits_s2xlate": 2,
    "io_ptw_req_2_bits_getGpa": 1,
    "io_ptw_req_2_bits_fromHwPrefetch": 1,
    "io_ptw_req_3_valid": 1,
    "io_ptw_req_3_bits_vpn": 38,
    "io_ptw_req_3_bits_s2xlate": 2,
    "io_ptw_req_3_bits_getGpa": 1,
    "io_ptw_req_3_bits_fromHwPrefetch": 1,
    # Protect lanes 0..3
    "io_pmp_0_valid": 1,
    "io_pmp_0_bits_addr": 48,
    "io_pmp_0_bits_cmd": 3,
    "io_pmpMode_0": 2,
    "io_pmp_1_valid": 1,
    "io_pmp_1_bits_addr": 48,
    "io_pmp_1_bits_cmd": 3,
    "io_pmpMode_1": 2,
    "io_pmp_2_valid": 1,
    "io_pmp_2_bits_addr": 48,
    "io_pmp_2_bits_cmd": 3,
    "io_pmpMode_2": 2,
    "io_pmp_3_valid": 1,
    "io_pmp_3_bits_addr": 48,
    "io_pmp_3_bits_cmd": 3,
    "io_pmpMode_3": 2,
    # Retry lanes 0..3
    "io_tlbreplay_0": 1,
    "io_tlbreplay_1": 1,
    "io_tlbreplay_2": 1,
    "io_tlbreplay_3": 1,
    # Count
    "io_perf_0_value": 6,
    "io_perf_1_value": 6,
}

SPEC_WIDTHS: dict[str, int] = {
    **CONTROL_SPEC_WIDTHS,
    **INPUT_SPEC_WIDTHS,
    **OUTPUT_SPEC_WIDTHS,
}

# Public Result fields exported per lane (lane 1/2 omit *_st, lane 3 reduced).
LANE_RESPONSE_FIELDS: dict[int, tuple[str, ...]] = {
    0: (
        "resp_valid", "resp_bits_paddr_0", "resp_bits_paddr_1",
        "resp_bits_gpaddr_0", "resp_bits_fullva", "resp_bits_pbmt_0",
        "resp_bits_miss", "resp_bits_fastMiss", "resp_bits_isForVSnonLeafPTE",
        "resp_bits_excp_0_vaNeedExt", "resp_bits_excp_0_isHyper",
        "resp_bits_excp_0_gpf_ld", "resp_bits_excp_0_gpf_st",
        "resp_bits_excp_0_pf_ld", "resp_bits_excp_0_pf_st",
        "resp_bits_excp_0_af_ld", "resp_bits_excp_0_af_st",
    ),
    1: (
        "resp_valid", "resp_bits_paddr_0", "resp_bits_paddr_1",
        "resp_bits_gpaddr_0", "resp_bits_fullva", "resp_bits_pbmt_0",
        "resp_bits_miss", "resp_bits_fastMiss", "resp_bits_isForVSnonLeafPTE",
        "resp_bits_excp_0_vaNeedExt", "resp_bits_excp_0_isHyper",
        "resp_bits_excp_0_gpf_ld", "resp_bits_excp_0_pf_ld",
        "resp_bits_excp_0_af_ld",
    ),
    2: (
        "resp_valid", "resp_bits_paddr_0", "resp_bits_paddr_1",
        "resp_bits_gpaddr_0", "resp_bits_fullva", "resp_bits_pbmt_0",
        "resp_bits_miss", "resp_bits_fastMiss", "resp_bits_isForVSnonLeafPTE",
        "resp_bits_excp_0_vaNeedExt", "resp_bits_excp_0_isHyper",
        "resp_bits_excp_0_gpf_ld", "resp_bits_excp_0_pf_ld",
        "resp_bits_excp_0_af_ld",
    ),
    3: (
        "resp_valid", "resp_bits_paddr_0", "resp_bits_pbmt_0",
        "resp_bits_miss", "resp_bits_excp_0_gpf_ld",
        "resp_bits_excp_0_pf_ld", "resp_bits_excp_0_af_ld",
    ),
}


def _bind_inputs(dut: Any) -> Bundle:
    """Bind producer input pins with their specification widths."""
    return Bundle.bind(dut, {
        "io_sfence_valid": Field("io_sfence_valid", width=1),
        "io_sfence_bits_rs1": Field("io_sfence_bits_rs1", width=1),
        "io_sfence_bits_rs2": Field("io_sfence_bits_rs2", width=1),
        "io_sfence_bits_addr": Field("io_sfence_bits_addr", width=50),
        "io_sfence_bits_id": Field("io_sfence_bits_id", width=16),
        "io_sfence_bits_hv": Field("io_sfence_bits_hv", width=1),
        "io_sfence_bits_hg": Field("io_sfence_bits_hg", width=1),
        "io_csr_satp_mode": Field("io_csr_satp_mode", width=4),
        "io_csr_satp_asid": Field("io_csr_satp_asid", width=16),
        "io_csr_satp_changed": Field("io_csr_satp_changed", width=1),
        "io_csr_vsatp_mode": Field("io_csr_vsatp_mode", width=4),
        "io_csr_vsatp_asid": Field("io_csr_vsatp_asid", width=16),
        "io_csr_vsatp_changed": Field("io_csr_vsatp_changed", width=1),
        "io_csr_hgatp_mode": Field("io_csr_hgatp_mode", width=4),
        "io_csr_hgatp_vmid": Field("io_csr_hgatp_vmid", width=16),
        "io_csr_hgatp_changed": Field("io_csr_hgatp_changed", width=1),
        "io_csr_mbmc_BME": Field("io_csr_mbmc_BME", width=1),
        "io_csr_mbmc_CMODE": Field("io_csr_mbmc_CMODE", width=1),
        "io_csr_priv_mxr": Field("io_csr_priv_mxr", width=1),
        "io_csr_priv_sum": Field("io_csr_priv_sum", width=1),
        "io_csr_priv_vmxr": Field("io_csr_priv_vmxr", width=1),
        "io_csr_priv_vsum": Field("io_csr_priv_vsum", width=1),
        "io_csr_priv_virt": Field("io_csr_priv_virt", width=1),
        "io_csr_priv_virtChanged": Field("io_csr_priv_virtChanged", width=1),
        "io_csr_priv_fenceVirt": Field("io_csr_priv_fenceVirt", width=1),
        "io_csr_priv_spvp": Field("io_csr_priv_spvp", width=1),
        "io_csr_priv_imode": Field("io_csr_priv_imode", width=2),
        "io_csr_priv_dmode": Field("io_csr_priv_dmode", width=2),
        "io_csr_pfRefresh_enable": Field("io_csr_pfRefresh_enable", width=1),
        "io_csr_pmm_mseccfg": Field("io_csr_pmm_mseccfg", width=2),
        "io_csr_pmm_menvcfg": Field("io_csr_pmm_menvcfg", width=2),
        "io_csr_pmm_henvcfg": Field("io_csr_pmm_henvcfg", width=2),
        "io_csr_pmm_hstatus": Field("io_csr_pmm_hstatus", width=2),
        "io_csr_pmm_senvcfg": Field("io_csr_pmm_senvcfg", width=2),
        "io_requestor_0_req_valid": Field("io_requestor_0_req_valid", width=1),
        "io_requestor_0_req_bits_vaddr": Field("io_requestor_0_req_bits_vaddr", width=50),
        "io_requestor_0_req_bits_fullva": Field("io_requestor_0_req_bits_fullva", width=64),
        "io_requestor_0_req_bits_checkfullva": Field("io_requestor_0_req_bits_checkfullva", width=1),
        "io_requestor_0_req_bits_cmd": Field("io_requestor_0_req_bits_cmd", width=3),
        "io_requestor_0_req_bits_hyperinst": Field("io_requestor_0_req_bits_hyperinst", width=1),
        "io_requestor_0_req_bits_hlvx": Field("io_requestor_0_req_bits_hlvx", width=1),
        "io_requestor_0_req_bits_kill": Field("io_requestor_0_req_bits_kill", width=1),
        "io_requestor_0_req_bits_fromHwPrefetch": Field("io_requestor_0_req_bits_fromHwPrefetch", width=1),
        "io_requestor_0_req_bits_no_translate": Field("io_requestor_0_req_bits_no_translate", width=1),
        "io_requestor_0_req_bits_pmp_addr": Field("io_requestor_0_req_bits_pmp_addr", width=48),
        "io_requestor_0_req_bits_debug_robIdx_flag": Field("io_requestor_0_req_bits_debug_robIdx_flag", width=1),
        "io_requestor_0_req_bits_debug_robIdx_value": Field("io_requestor_0_req_bits_debug_robIdx_value", width=8),
        "io_requestor_0_req_bits_debug_robIdx_isFormer": Field("io_requestor_0_req_bits_debug_robIdx_isFormer", width=1),
        "io_requestor_0_req_kill": Field("io_requestor_0_req_kill", width=1),
        "io_requestor_1_req_valid": Field("io_requestor_1_req_valid", width=1),
        "io_requestor_1_req_bits_vaddr": Field("io_requestor_1_req_bits_vaddr", width=50),
        "io_requestor_1_req_bits_fullva": Field("io_requestor_1_req_bits_fullva", width=64),
        "io_requestor_1_req_bits_checkfullva": Field("io_requestor_1_req_bits_checkfullva", width=1),
        "io_requestor_1_req_bits_cmd": Field("io_requestor_1_req_bits_cmd", width=3),
        "io_requestor_1_req_bits_hyperinst": Field("io_requestor_1_req_bits_hyperinst", width=1),
        "io_requestor_1_req_bits_hlvx": Field("io_requestor_1_req_bits_hlvx", width=1),
        "io_requestor_1_req_bits_kill": Field("io_requestor_1_req_bits_kill", width=1),
        "io_requestor_1_req_bits_fromHwPrefetch": Field("io_requestor_1_req_bits_fromHwPrefetch", width=1),
        "io_requestor_1_req_bits_no_translate": Field("io_requestor_1_req_bits_no_translate", width=1),
        "io_requestor_1_req_bits_pmp_addr": Field("io_requestor_1_req_bits_pmp_addr", width=48),
        "io_requestor_1_req_bits_debug_robIdx_flag": Field("io_requestor_1_req_bits_debug_robIdx_flag", width=1),
        "io_requestor_1_req_bits_debug_robIdx_value": Field("io_requestor_1_req_bits_debug_robIdx_value", width=8),
        "io_requestor_1_req_bits_debug_robIdx_isFormer": Field("io_requestor_1_req_bits_debug_robIdx_isFormer", width=1),
        "io_requestor_1_req_kill": Field("io_requestor_1_req_kill", width=1),
        "io_requestor_2_req_valid": Field("io_requestor_2_req_valid", width=1),
        "io_requestor_2_req_bits_vaddr": Field("io_requestor_2_req_bits_vaddr", width=50),
        "io_requestor_2_req_bits_fullva": Field("io_requestor_2_req_bits_fullva", width=64),
        "io_requestor_2_req_bits_checkfullva": Field("io_requestor_2_req_bits_checkfullva", width=1),
        "io_requestor_2_req_bits_cmd": Field("io_requestor_2_req_bits_cmd", width=3),
        "io_requestor_2_req_bits_hyperinst": Field("io_requestor_2_req_bits_hyperinst", width=1),
        "io_requestor_2_req_bits_hlvx": Field("io_requestor_2_req_bits_hlvx", width=1),
        "io_requestor_2_req_bits_kill": Field("io_requestor_2_req_bits_kill", width=1),
        "io_requestor_2_req_bits_fromHwPrefetch": Field("io_requestor_2_req_bits_fromHwPrefetch", width=1),
        "io_requestor_2_req_bits_no_translate": Field("io_requestor_2_req_bits_no_translate", width=1),
        "io_requestor_2_req_bits_pmp_addr": Field("io_requestor_2_req_bits_pmp_addr", width=48),
        "io_requestor_2_req_bits_debug_robIdx_flag": Field("io_requestor_2_req_bits_debug_robIdx_flag", width=1),
        "io_requestor_2_req_bits_debug_robIdx_value": Field("io_requestor_2_req_bits_debug_robIdx_value", width=8),
        "io_requestor_2_req_bits_debug_robIdx_isFormer": Field("io_requestor_2_req_bits_debug_robIdx_isFormer", width=1),
        "io_requestor_2_req_kill": Field("io_requestor_2_req_kill", width=1),
        "io_requestor_3_req_valid": Field("io_requestor_3_req_valid", width=1),
        "io_requestor_3_req_bits_vaddr": Field("io_requestor_3_req_bits_vaddr", width=50),
        "io_requestor_3_req_bits_fullva": Field("io_requestor_3_req_bits_fullva", width=64),
        "io_requestor_3_req_bits_checkfullva": Field("io_requestor_3_req_bits_checkfullva", width=1),
        "io_requestor_3_req_bits_cmd": Field("io_requestor_3_req_bits_cmd", width=3),
        "io_requestor_3_req_bits_hyperinst": Field("io_requestor_3_req_bits_hyperinst", width=1),
        "io_requestor_3_req_bits_hlvx": Field("io_requestor_3_req_bits_hlvx", width=1),
        "io_requestor_3_req_bits_kill": Field("io_requestor_3_req_bits_kill", width=1),
        "io_requestor_3_req_bits_fromHwPrefetch": Field("io_requestor_3_req_bits_fromHwPrefetch", width=1),
        "io_requestor_3_req_bits_no_translate": Field("io_requestor_3_req_bits_no_translate", width=1),
        "io_requestor_3_req_bits_pmp_addr": Field("io_requestor_3_req_bits_pmp_addr", width=48),
        "io_requestor_3_req_bits_frm_mabuf": Field("io_requestor_3_req_bits_frm_mabuf", width=1),
        "io_requestor_3_req_bits_debug_robIdx_flag": Field("io_requestor_3_req_bits_debug_robIdx_flag", width=1),
        "io_requestor_3_req_bits_debug_robIdx_value": Field("io_requestor_3_req_bits_debug_robIdx_value", width=8),
        "io_requestor_3_req_bits_debug_robIdx_isFormer": Field("io_requestor_3_req_bits_debug_robIdx_isFormer", width=1),
        "io_redirect_valid": Field("io_redirect_valid", width=1),
        "io_redirect_bits_level": Field("io_redirect_bits_level", width=1),
        "io_redirect_bits_robIdx_flag": Field("io_redirect_bits_robIdx_flag", width=1),
        "io_redirect_bits_robIdx_value": Field("io_redirect_bits_robIdx_value", width=8),
        "io_redirect_bits_robIdx_isFormer": Field("io_redirect_bits_robIdx_isFormer", width=1),
        "io_robPendingPtr_flag": Field("io_robPendingPtr_flag", width=1),
        "io_robPendingPtr_value": Field("io_robPendingPtr_value", width=8),
        "io_robPendingPtr_isFormer": Field("io_robPendingPtr_isFormer", width=1),
        "io_ptw_resp_valid": Field("io_ptw_resp_valid", width=1),
        "io_ptw_resp_bits_s2xlate": Field("io_ptw_resp_bits_s2xlate", width=2),
        "io_ptw_resp_bits_getGpa": Field("io_ptw_resp_bits_getGpa", width=1),
        "io_ptw_resp_bits_fromHwPrefetch": Field("io_ptw_resp_bits_fromHwPrefetch", width=1),
        "io_ptw_resp_bits_s1_entry_tag": Field("io_ptw_resp_bits_s1_entry_tag", width=35),
        "io_ptw_resp_bits_s1_entry_asid": Field("io_ptw_resp_bits_s1_entry_asid", width=16),
        "io_ptw_resp_bits_s1_entry_vmid": Field("io_ptw_resp_bits_s1_entry_vmid", width=14),
        "io_ptw_resp_bits_s1_entry_n": Field("io_ptw_resp_bits_s1_entry_n", width=1),
        "io_ptw_resp_bits_s1_entry_pbmt": Field("io_ptw_resp_bits_s1_entry_pbmt", width=2),
        "io_ptw_resp_bits_s1_entry_perm_d": Field("io_ptw_resp_bits_s1_entry_perm_d", width=1),
        "io_ptw_resp_bits_s1_entry_perm_a": Field("io_ptw_resp_bits_s1_entry_perm_a", width=1),
        "io_ptw_resp_bits_s1_entry_perm_g": Field("io_ptw_resp_bits_s1_entry_perm_g", width=1),
        "io_ptw_resp_bits_s1_entry_perm_u": Field("io_ptw_resp_bits_s1_entry_perm_u", width=1),
        "io_ptw_resp_bits_s1_entry_perm_x": Field("io_ptw_resp_bits_s1_entry_perm_x", width=1),
        "io_ptw_resp_bits_s1_entry_perm_w": Field("io_ptw_resp_bits_s1_entry_perm_w", width=1),
        "io_ptw_resp_bits_s1_entry_perm_r": Field("io_ptw_resp_bits_s1_entry_perm_r", width=1),
        "io_ptw_resp_bits_s1_entry_level": Field("io_ptw_resp_bits_s1_entry_level", width=2),
        "io_ptw_resp_bits_s1_entry_v": Field("io_ptw_resp_bits_s1_entry_v", width=1),
        "io_ptw_resp_bits_s1_entry_ppn": Field("io_ptw_resp_bits_s1_entry_ppn", width=41),
        "io_ptw_resp_bits_s1_addr_low": Field("io_ptw_resp_bits_s1_addr_low", width=3),
        "io_ptw_resp_bits_s1_ppn_low_0": Field("io_ptw_resp_bits_s1_ppn_low_0", width=3),
        "io_ptw_resp_bits_s1_ppn_low_1": Field("io_ptw_resp_bits_s1_ppn_low_1", width=3),
        "io_ptw_resp_bits_s1_ppn_low_2": Field("io_ptw_resp_bits_s1_ppn_low_2", width=3),
        "io_ptw_resp_bits_s1_ppn_low_3": Field("io_ptw_resp_bits_s1_ppn_low_3", width=3),
        "io_ptw_resp_bits_s1_ppn_low_4": Field("io_ptw_resp_bits_s1_ppn_low_4", width=3),
        "io_ptw_resp_bits_s1_ppn_low_5": Field("io_ptw_resp_bits_s1_ppn_low_5", width=3),
        "io_ptw_resp_bits_s1_ppn_low_6": Field("io_ptw_resp_bits_s1_ppn_low_6", width=3),
        "io_ptw_resp_bits_s1_ppn_low_7": Field("io_ptw_resp_bits_s1_ppn_low_7", width=3),
        "io_ptw_resp_bits_s1_valididx_0": Field("io_ptw_resp_bits_s1_valididx_0", width=1),
        "io_ptw_resp_bits_s1_valididx_1": Field("io_ptw_resp_bits_s1_valididx_1", width=1),
        "io_ptw_resp_bits_s1_valididx_2": Field("io_ptw_resp_bits_s1_valididx_2", width=1),
        "io_ptw_resp_bits_s1_valididx_3": Field("io_ptw_resp_bits_s1_valididx_3", width=1),
        "io_ptw_resp_bits_s1_valididx_4": Field("io_ptw_resp_bits_s1_valididx_4", width=1),
        "io_ptw_resp_bits_s1_valididx_5": Field("io_ptw_resp_bits_s1_valididx_5", width=1),
        "io_ptw_resp_bits_s1_valididx_6": Field("io_ptw_resp_bits_s1_valididx_6", width=1),
        "io_ptw_resp_bits_s1_valididx_7": Field("io_ptw_resp_bits_s1_valididx_7", width=1),
        "io_ptw_resp_bits_s1_pteidx_0": Field("io_ptw_resp_bits_s1_pteidx_0", width=1),
        "io_ptw_resp_bits_s1_pteidx_1": Field("io_ptw_resp_bits_s1_pteidx_1", width=1),
        "io_ptw_resp_bits_s1_pteidx_2": Field("io_ptw_resp_bits_s1_pteidx_2", width=1),
        "io_ptw_resp_bits_s1_pteidx_3": Field("io_ptw_resp_bits_s1_pteidx_3", width=1),
        "io_ptw_resp_bits_s1_pteidx_4": Field("io_ptw_resp_bits_s1_pteidx_4", width=1),
        "io_ptw_resp_bits_s1_pteidx_5": Field("io_ptw_resp_bits_s1_pteidx_5", width=1),
        "io_ptw_resp_bits_s1_pteidx_6": Field("io_ptw_resp_bits_s1_pteidx_6", width=1),
        "io_ptw_resp_bits_s1_pteidx_7": Field("io_ptw_resp_bits_s1_pteidx_7", width=1),
        "io_ptw_resp_bits_s1_pf": Field("io_ptw_resp_bits_s1_pf", width=1),
        "io_ptw_resp_bits_s1_af": Field("io_ptw_resp_bits_s1_af", width=1),
        "io_ptw_resp_bits_s2_entry_tag": Field("io_ptw_resp_bits_s2_entry_tag", width=38),
        "io_ptw_resp_bits_s2_entry_vmid": Field("io_ptw_resp_bits_s2_entry_vmid", width=14),
        "io_ptw_resp_bits_s2_entry_n": Field("io_ptw_resp_bits_s2_entry_n", width=1),
        "io_ptw_resp_bits_s2_entry_pbmt": Field("io_ptw_resp_bits_s2_entry_pbmt", width=2),
        "io_ptw_resp_bits_s2_entry_ppn": Field("io_ptw_resp_bits_s2_entry_ppn", width=38),
        "io_ptw_resp_bits_s2_entry_perm_d": Field("io_ptw_resp_bits_s2_entry_perm_d", width=1),
        "io_ptw_resp_bits_s2_entry_perm_a": Field("io_ptw_resp_bits_s2_entry_perm_a", width=1),
        "io_ptw_resp_bits_s2_entry_perm_x": Field("io_ptw_resp_bits_s2_entry_perm_x", width=1),
        "io_ptw_resp_bits_s2_entry_perm_w": Field("io_ptw_resp_bits_s2_entry_perm_w", width=1),
        "io_ptw_resp_bits_s2_entry_perm_r": Field("io_ptw_resp_bits_s2_entry_perm_r", width=1),
        "io_ptw_resp_bits_s2_entry_level": Field("io_ptw_resp_bits_s2_entry_level", width=2),
        "io_ptw_resp_bits_s2_gpf": Field("io_ptw_resp_bits_s2_gpf", width=1),
        "io_ptw_resp_bits_s2_gaf": Field("io_ptw_resp_bits_s2_gaf", width=1),
    })


def _bind_outputs(dut: Any) -> Bundle:
    """Bind consumer output pins with their specification widths."""
    return Bundle.bind(dut, {
        "io_requestor_0_resp_valid": Field("io_requestor_0_resp_valid", width=1),
        "io_requestor_0_resp_bits_paddr_0": Field("io_requestor_0_resp_bits_paddr_0", width=48),
        "io_requestor_0_resp_bits_paddr_1": Field("io_requestor_0_resp_bits_paddr_1", width=48),
        "io_requestor_0_resp_bits_gpaddr_0": Field("io_requestor_0_resp_bits_gpaddr_0", width=64),
        "io_requestor_0_resp_bits_fullva": Field("io_requestor_0_resp_bits_fullva", width=64),
        "io_requestor_0_resp_bits_pbmt_0": Field("io_requestor_0_resp_bits_pbmt_0", width=2),
        "io_requestor_0_resp_bits_miss": Field("io_requestor_0_resp_bits_miss", width=1),
        "io_requestor_0_resp_bits_fastMiss": Field("io_requestor_0_resp_bits_fastMiss", width=1),
        "io_requestor_0_resp_bits_isForVSnonLeafPTE": Field("io_requestor_0_resp_bits_isForVSnonLeafPTE", width=1),
        "io_requestor_0_resp_bits_excp_0_vaNeedExt": Field("io_requestor_0_resp_bits_excp_0_vaNeedExt", width=1),
        "io_requestor_0_resp_bits_excp_0_isHyper": Field("io_requestor_0_resp_bits_excp_0_isHyper", width=1),
        "io_requestor_0_resp_bits_excp_0_gpf_ld": Field("io_requestor_0_resp_bits_excp_0_gpf_ld", width=1),
        "io_requestor_0_resp_bits_excp_0_gpf_st": Field("io_requestor_0_resp_bits_excp_0_gpf_st", width=1),
        "io_requestor_0_resp_bits_excp_0_pf_ld": Field("io_requestor_0_resp_bits_excp_0_pf_ld", width=1),
        "io_requestor_0_resp_bits_excp_0_pf_st": Field("io_requestor_0_resp_bits_excp_0_pf_st", width=1),
        "io_requestor_0_resp_bits_excp_0_af_ld": Field("io_requestor_0_resp_bits_excp_0_af_ld", width=1),
        "io_requestor_0_resp_bits_excp_0_af_st": Field("io_requestor_0_resp_bits_excp_0_af_st", width=1),
        "io_requestor_1_resp_valid": Field("io_requestor_1_resp_valid", width=1),
        "io_requestor_1_resp_bits_paddr_0": Field("io_requestor_1_resp_bits_paddr_0", width=48),
        "io_requestor_1_resp_bits_paddr_1": Field("io_requestor_1_resp_bits_paddr_1", width=48),
        "io_requestor_1_resp_bits_gpaddr_0": Field("io_requestor_1_resp_bits_gpaddr_0", width=64),
        "io_requestor_1_resp_bits_fullva": Field("io_requestor_1_resp_bits_fullva", width=64),
        "io_requestor_1_resp_bits_pbmt_0": Field("io_requestor_1_resp_bits_pbmt_0", width=2),
        "io_requestor_1_resp_bits_miss": Field("io_requestor_1_resp_bits_miss", width=1),
        "io_requestor_1_resp_bits_fastMiss": Field("io_requestor_1_resp_bits_fastMiss", width=1),
        "io_requestor_1_resp_bits_isForVSnonLeafPTE": Field("io_requestor_1_resp_bits_isForVSnonLeafPTE", width=1),
        "io_requestor_1_resp_bits_excp_0_vaNeedExt": Field("io_requestor_1_resp_bits_excp_0_vaNeedExt", width=1),
        "io_requestor_1_resp_bits_excp_0_isHyper": Field("io_requestor_1_resp_bits_excp_0_isHyper", width=1),
        "io_requestor_1_resp_bits_excp_0_gpf_ld": Field("io_requestor_1_resp_bits_excp_0_gpf_ld", width=1),
        "io_requestor_1_resp_bits_excp_0_pf_ld": Field("io_requestor_1_resp_bits_excp_0_pf_ld", width=1),
        "io_requestor_1_resp_bits_excp_0_af_ld": Field("io_requestor_1_resp_bits_excp_0_af_ld", width=1),
        "io_requestor_2_resp_valid": Field("io_requestor_2_resp_valid", width=1),
        "io_requestor_2_resp_bits_paddr_0": Field("io_requestor_2_resp_bits_paddr_0", width=48),
        "io_requestor_2_resp_bits_paddr_1": Field("io_requestor_2_resp_bits_paddr_1", width=48),
        "io_requestor_2_resp_bits_gpaddr_0": Field("io_requestor_2_resp_bits_gpaddr_0", width=64),
        "io_requestor_2_resp_bits_fullva": Field("io_requestor_2_resp_bits_fullva", width=64),
        "io_requestor_2_resp_bits_pbmt_0": Field("io_requestor_2_resp_bits_pbmt_0", width=2),
        "io_requestor_2_resp_bits_miss": Field("io_requestor_2_resp_bits_miss", width=1),
        "io_requestor_2_resp_bits_fastMiss": Field("io_requestor_2_resp_bits_fastMiss", width=1),
        "io_requestor_2_resp_bits_isForVSnonLeafPTE": Field("io_requestor_2_resp_bits_isForVSnonLeafPTE", width=1),
        "io_requestor_2_resp_bits_excp_0_vaNeedExt": Field("io_requestor_2_resp_bits_excp_0_vaNeedExt", width=1),
        "io_requestor_2_resp_bits_excp_0_isHyper": Field("io_requestor_2_resp_bits_excp_0_isHyper", width=1),
        "io_requestor_2_resp_bits_excp_0_gpf_ld": Field("io_requestor_2_resp_bits_excp_0_gpf_ld", width=1),
        "io_requestor_2_resp_bits_excp_0_pf_ld": Field("io_requestor_2_resp_bits_excp_0_pf_ld", width=1),
        "io_requestor_2_resp_bits_excp_0_af_ld": Field("io_requestor_2_resp_bits_excp_0_af_ld", width=1),
        "io_requestor_3_resp_valid": Field("io_requestor_3_resp_valid", width=1),
        "io_requestor_3_resp_bits_paddr_0": Field("io_requestor_3_resp_bits_paddr_0", width=48),
        "io_requestor_3_resp_bits_pbmt_0": Field("io_requestor_3_resp_bits_pbmt_0", width=2),
        "io_requestor_3_resp_bits_miss": Field("io_requestor_3_resp_bits_miss", width=1),
        "io_requestor_3_resp_bits_excp_0_gpf_ld": Field("io_requestor_3_resp_bits_excp_0_gpf_ld", width=1),
        "io_requestor_3_resp_bits_excp_0_pf_ld": Field("io_requestor_3_resp_bits_excp_0_pf_ld", width=1),
        "io_requestor_3_resp_bits_excp_0_af_ld": Field("io_requestor_3_resp_bits_excp_0_af_ld", width=1),
        "io_ptw_req_0_valid": Field("io_ptw_req_0_valid", width=1),
        "io_ptw_req_0_bits_vpn": Field("io_ptw_req_0_bits_vpn", width=38),
        "io_ptw_req_0_bits_s2xlate": Field("io_ptw_req_0_bits_s2xlate", width=2),
        "io_ptw_req_0_bits_getGpa": Field("io_ptw_req_0_bits_getGpa", width=1),
        "io_ptw_req_0_bits_fromHwPrefetch": Field("io_ptw_req_0_bits_fromHwPrefetch", width=1),
        "io_ptw_req_1_valid": Field("io_ptw_req_1_valid", width=1),
        "io_ptw_req_1_bits_vpn": Field("io_ptw_req_1_bits_vpn", width=38),
        "io_ptw_req_1_bits_s2xlate": Field("io_ptw_req_1_bits_s2xlate", width=2),
        "io_ptw_req_1_bits_getGpa": Field("io_ptw_req_1_bits_getGpa", width=1),
        "io_ptw_req_1_bits_fromHwPrefetch": Field("io_ptw_req_1_bits_fromHwPrefetch", width=1),
        "io_ptw_req_2_valid": Field("io_ptw_req_2_valid", width=1),
        "io_ptw_req_2_bits_vpn": Field("io_ptw_req_2_bits_vpn", width=38),
        "io_ptw_req_2_bits_s2xlate": Field("io_ptw_req_2_bits_s2xlate", width=2),
        "io_ptw_req_2_bits_getGpa": Field("io_ptw_req_2_bits_getGpa", width=1),
        "io_ptw_req_2_bits_fromHwPrefetch": Field("io_ptw_req_2_bits_fromHwPrefetch", width=1),
        "io_ptw_req_3_valid": Field("io_ptw_req_3_valid", width=1),
        "io_ptw_req_3_bits_vpn": Field("io_ptw_req_3_bits_vpn", width=38),
        "io_ptw_req_3_bits_s2xlate": Field("io_ptw_req_3_bits_s2xlate", width=2),
        "io_ptw_req_3_bits_getGpa": Field("io_ptw_req_3_bits_getGpa", width=1),
        "io_ptw_req_3_bits_fromHwPrefetch": Field("io_ptw_req_3_bits_fromHwPrefetch", width=1),
        "io_pmp_0_valid": Field("io_pmp_0_valid", width=1),
        "io_pmp_0_bits_addr": Field("io_pmp_0_bits_addr", width=48),
        "io_pmp_0_bits_cmd": Field("io_pmp_0_bits_cmd", width=3),
        "io_pmpMode_0": Field("io_pmpMode_0", width=2),
        "io_pmp_1_valid": Field("io_pmp_1_valid", width=1),
        "io_pmp_1_bits_addr": Field("io_pmp_1_bits_addr", width=48),
        "io_pmp_1_bits_cmd": Field("io_pmp_1_bits_cmd", width=3),
        "io_pmpMode_1": Field("io_pmpMode_1", width=2),
        "io_pmp_2_valid": Field("io_pmp_2_valid", width=1),
        "io_pmp_2_bits_addr": Field("io_pmp_2_bits_addr", width=48),
        "io_pmp_2_bits_cmd": Field("io_pmp_2_bits_cmd", width=3),
        "io_pmpMode_2": Field("io_pmpMode_2", width=2),
        "io_pmp_3_valid": Field("io_pmp_3_valid", width=1),
        "io_pmp_3_bits_addr": Field("io_pmp_3_bits_addr", width=48),
        "io_pmp_3_bits_cmd": Field("io_pmp_3_bits_cmd", width=3),
        "io_pmpMode_3": Field("io_pmpMode_3", width=2),
        "io_tlbreplay_0": Field("io_tlbreplay_0", width=1),
        "io_tlbreplay_1": Field("io_tlbreplay_1", width=1),
        "io_tlbreplay_2": Field("io_tlbreplay_2", width=1),
        "io_tlbreplay_3": Field("io_tlbreplay_3", width=1),
        "io_perf_0_value": Field("io_perf_0_value", width=6),
        "io_perf_1_value": Field("io_perf_1_value", width=6),
    })


class TLB1Ports:
    """Bind every real TLB_1 port and check direction / ownership."""

    def __init__(self, dut: Any) -> None:
        self.dut = dut
        # Bundle.bind raises on a missing port attribute, so an incomplete
        # DUT package fails loudly instead of being default-zero filled.
        self.control = Bundle.bind(dut, {
            "clock": Field("clock", width=1),
            "reset": Field("reset", width=1),
        })
        self.inputs = _bind_inputs(dut)
        self.outputs = _bind_outputs(dut)
        self._check_directions()
        self._check_ownership()

    @staticmethod
    def _pin(bundle: Bundle, name: str) -> Any:
        return getattr(bundle, name)

    def _check_directions(self) -> None:
        for name in CONTROL_SPEC_WIDTHS:
            pin = self._pin(self.control, name)
            if not pin.IsInIO():
                raise ValueError(f"control port {name!r} is not an input pin")
        for name in INPUT_SPEC_WIDTHS:
            pin = self._pin(self.inputs, name)
            if not pin.IsInIO():
                raise ValueError(f"input port {name!r} is not an input pin")
        for name in OUTPUT_SPEC_WIDTHS:
            pin = self._pin(self.outputs, name)
            if not pin.IsOutIO():
                raise ValueError(f"output port {name!r} is not an output pin")

    def _check_ownership(self) -> None:
        control = set(CONTROL_SPEC_WIDTHS)
        inputs = set(INPUT_SPEC_WIDTHS)
        outputs = set(OUTPUT_SPEC_WIDTHS)
        overlap = (control & inputs) | (control & outputs) | (inputs & outputs)
        if overlap:
            raise ValueError(f"ports with multiple owners: {sorted(overlap)}")
        for name in INPUT_SPEC_WIDTHS:
            pin = self._pin(self.inputs, name)
            if pin is self._pin(self.control, "clock"):
                raise ValueError(f"input {name!r} aliases the clock pin")

    def readable_widths(self, snapshot: Any | None = None) -> dict[str, int]:
        """Return the currently readable width of every bound output pin."""
        if snapshot is None:
            snapshot = self.outputs.sample()
        return {
            name: snapshot[name].width for name in OUTPUT_SPEC_WIDTHS
        }

    def width_mismatches(self, snapshot: Any | None = None) -> dict[str, tuple[int, int]]:
        """Return ``{port: (spec_width, readable_width)}`` mismatches."""
        actual = self.readable_widths(snapshot)
        return {
            name: (spec, actual[name])
            for name, spec in OUTPUT_SPEC_WIDTHS.items()
            if actual[name] != spec
        }

    def check_widths(self, snapshot: Any | None = None) -> dict[str, int]:
        """Raise if the readable output widths differ from the specification."""
        mismatches = self.width_mismatches(snapshot)
        if mismatches:
            raise AssertionError(
                "TLB_1 output width mismatch (spec, readable): "
                + ", ".join(
                    f"{name}={pair}" for name, pair in sorted(mismatches.items())
                )
            )
        return self.readable_widths(snapshot)


def bind_ports(dut: Any) -> TLB1Ports:
    """Bind and validate the TLB_1 ports for one native DUT instance."""
    return TLB1Ports(dut)


def lane_input_fields(lane: int) -> tuple[str, ...]:
    """Return the request input port names belonging to one Query lane."""
    if lane not in (0, 1, 2, 3):
        raise ValueError(f"invalid lane: {lane!r}")
    names = (
        f"io_requestor_{lane}_req_valid",
        f"io_requestor_{lane}_req_bits_vaddr",
        f"io_requestor_{lane}_req_bits_fullva",
        f"io_requestor_{lane}_req_bits_checkfullva",
        f"io_requestor_{lane}_req_bits_cmd",
        f"io_requestor_{lane}_req_bits_hyperinst",
        f"io_requestor_{lane}_req_bits_hlvx",
        f"io_requestor_{lane}_req_bits_kill",
        f"io_requestor_{lane}_req_bits_fromHwPrefetch",
        f"io_requestor_{lane}_req_bits_no_translate",
        f"io_requestor_{lane}_req_bits_pmp_addr",
        f"io_requestor_{lane}_req_bits_debug_robIdx_flag",
        f"io_requestor_{lane}_req_bits_debug_robIdx_value",
        f"io_requestor_{lane}_req_bits_debug_robIdx_isFormer",
    )
    if lane == 3:
        names = names + (f"io_requestor_3_req_bits_frm_mabuf",)
    else:
        names = names + (f"io_requestor_{lane}_req_kill",)
    return names


def expected_response_valid(inputs: Mapping[str, int], lane: int) -> int:
    """Independent P-ISSUE qualification: n+1 resp_valid = n req_valid & ~bundle kill.

    Source: ``TLB_1/component_spec.md#P-ISSUE`` (confirmed).  Late kill
    (``req_kill``) does not cancel an already sampled request.
    """
    valid = int(bool(inputs[f"io_requestor_{lane}_req_valid"]))
    bundle_kill = int(bool(inputs[f"io_requestor_{lane}_req_bits_kill"]))
    return int(bool(valid) and not bool(bundle_kill))


@dataclass
class LaneLedger:
    """Per-lane offered / accepted / completed / cancelled / outstanding counts."""

    lane: int
    offered: int = 0
    accepted: int = 0
    completed: int = 0
    cancelled: int = 0
    late_killed: int = 0
    outstanding: int = 0

    def snapshot(self) -> dict[str, int]:
        return {
            "lane": self.lane,
            "offered": self.offered,
            "accepted": self.accepted,
            "completed": self.completed,
            "cancelled": self.cancelled,
            "late_killed": self.late_killed,
            "outstanding": self.outstanding,
        }


@dataclass
class CycleRecord:
    """Immutable snapshot of one n-cycle input vector and its n+1 outputs."""

    index: int
    tick: Any
    reset: int
    inputs: dict[str, int]
    outputs: Any
    accepted: tuple[int, ...] = ()
    cancelled: tuple[int, ...] = ()
    late_killed: tuple[int, ...] = ()
    resp_valid: tuple[int, ...] = ()
    ledger: dict[int, dict[str, int]] = field(default_factory=dict)


class TLB1CycleDriver(SyncDriver[dict]):
    """Drive one complete TLB_1 input vector per rising edge.

    TLB_1 has no ready/backpressure: every cycle the environment supplies the
    full input vector (Query lanes, Context, Fence, Return, Recover) and the
    DUT samples it at the rising edge.  Inputs are written in the drive window
    after the falling edge and the acceptance event is the next rising edge.
    """

    def __init__(self, clock: Any, inputs: Bundle, reset_pin: Any):
        self.clock = clock
        self.inputs = inputs
        self.reset_pin = reset_pin
        signals = tuple(inputs.values()) + (reset_pin,)
        super().__init__(signals, name="tlb1-cycle")

    async def _drive_one(self, request: Mapping[str, Any]) -> Any:
        await DriveStable(self.clock)
        self.inputs.drive(request["inputs"])
        self.reset_pin.Set(1 if request.get("reset", 0) else 0)
        return await RisingEdge(self.clock)

    async def drive_reset_between_edges(self, level: int) -> Any:
        """Assert/deassert reset between edges and evaluate without an edge.

        Called right after a rising edge (or at the initial drive window), so
        the write is immediate in the current half-step and ``CombStable``
        forces evaluation without crossing another rising edge.
        """
        self.reset_pin.Set(1 if level else 0)
        return await CombStable()


class TLB1Env:
    """Transaction environment for the real compiled TLB_1 DUT.

    The environment owns the single ``Execution`` (and its clock backend),
    drives all producer inputs through :class:`TLB1CycleDriver`, samples all
    consumer outputs through one :class:`SamplingMonitor`, records per-lane
    obligations and compares against independent specification values.
    """

    LANES = (0, 1, 2, 3)

    def __init__(self, dut: Any, *, ut_check: Any | None = None,
                 coverage: Any | None = None) -> None:
        self.dut = dut
        self.ports = bind_ports(dut)
        self.ut_check = ut_check
        self.coverage = coverage
        self._backend = None
        self._driver: TLB1CycleDriver | None = None
        self._monitor: SamplingMonitor | None = None
        self._execution: Execution | None = None
        self._base_inputs: dict[str, int] = {
            name: 0 for name in INPUT_SPEC_WIDTHS
        }
        self._last_inputs: dict[str, int] = dict(self._base_inputs)
        self.index = 0
        self.epoch = 0
        self.history: list[CycleRecord] = []
        self.ledger: dict[int, LaneLedger] = {
            lane: LaneLedger(lane) for lane in self.LANES
        }
        self.startup_satisfied = False
        self.async_reset_snapshots: list[Any] = []
        self._prev_accepted = {lane: 0 for lane in self.LANES}
        self._recover_pending = False
        self._ever_reset = False
        self._count_cycles = 0
        self._count_phase = "normal"
        # Every producer pin is written immediately in the drive window so
        # the next rising edge samples the exact vector supplied by the test.
        for pin in self.ports.inputs.values():
            pin.AsImmWrite()
        self.dut.reset.AsImmWrite()

    # ------------------------------------------------------------------
    # lifecycle
    # ------------------------------------------------------------------
    async def start(self) -> None:
        """Create the single backend/Execution and register driver + monitor."""
        xclock = self.dut.GetXClock()
        if not xclock.HasClockPin(self.dut.clock):
            self.dut.InitClock("clock")
        self._backend = XCommClockBackend(xclock)
        self._driver = TLB1CycleDriver(
            self.dut.clock, self.ports.inputs, self.dut.reset
        )
        self._monitor = SamplingMonitor(
            RisingEdge(self.dut.clock),
            capture=self._capture,
            capacity=16384,
        )
        self._execution = ucagent_execution(
            self._backend,
            drivers=[self._driver],
            monitors=[self._monitor],
        )
        await self._execution.__aenter__()

    async def close(self) -> None:
        """Close Execution first, then backend; the DUT fixture releases DUT."""
        execution, backend = self._execution, self._backend
        self._execution = None
        self._backend = None
        try:
            if execution is not None:
                await execution.__aexit__(None, None, None)
        finally:
            if backend is not None:
                backend.close()

    def _capture(self, event: Any) -> dict[str, Any]:
        return {
            "outputs": self.ports.outputs.sample(),
            "inputs": dict(self._last_inputs),
            "tick": getattr(event, "tick", None),
        }

    # ------------------------------------------------------------------
    # functional coverage sampling (same consumption path as comparison)
    # ------------------------------------------------------------------
    def _sample_pipe(
        self, inputs: Mapping[str, int], outputs: Any, reset_event: int
    ) -> None:
        cov = self.coverage
        if cov is None:
            return
        startup_phase = 1 if self.startup_satisfied else 0
        accepted = {}
        cancel = {}
        for lane in self.LANES:
            req_valid = int(inputs.get(f"io_requestor_{lane}_req_valid", 0))
            bundle_kill = int(inputs.get(f"io_requestor_{lane}_req_bits_kill", 0))
            accepted[lane] = int(bool(req_valid) and not bundle_kill)
            late = bool(
                lane < 3 and inputs.get(f"io_requestor_{lane}_req_kill", 0))
            if bundle_kill and late:
                cancel[lane] = 3
            elif bundle_kill:
                cancel[lane] = 1
            elif late:
                cancel[lane] = 2
            else:
                cancel[lane] = 0
        issue_count = sum(accepted.values())
        for lane in self.LANES:
            if not accepted[lane]:
                continuity = 0
            elif self._prev_accepted[lane]:
                continuity = 2
            else:
                continuity = 1
            resp_valid = outputs[
                f"io_requestor_{lane}_resp_valid"].as_int()
            cov.sample_pipe(
                lane=lane,
                startup_phase=startup_phase,
                issue_count=issue_count,
                lane_continuity=continuity,
                cancel_kind=cancel[lane],
                reset_event=reset_event,
                resp_valid=resp_valid,
            )

    def _sample_side(self, inputs: Mapping[str, int], outputs: Any) -> None:
        cov = self.coverage
        if cov is None:
            return
        phase_code = {
            "normal": 0, "post_reset_unknown": 1, "refilled": 2,
        }[self._count_phase]
        perf0_obs = outputs["io_perf_0_value"].as_int()
        perf1_obs = outputs["io_perf_1_value"].as_int()
        if self._count_phase == "post_reset_unknown":
            perf0 = 5
            perf1 = 5
        else:
            perf0 = perf0_obs if 0 <= perf0_obs <= 4 else -1
            perf1 = perf1_obs if 0 <= perf1_obs <= 4 else -1
        for lane in self.LANES:
            valid = outputs[f"io_pmp_{lane}_valid"].as_int()
            no_tr = int(inputs.get(
                f"io_requestor_{lane}_req_bits_no_translate", 0))
            req_valid = int(inputs.get(f"io_requestor_{lane}_req_valid", 0))
            kill = int(inputs.get(f"io_requestor_{lane}_req_bits_kill", 0))
            accepted = bool(req_valid and not kill)
            prefetch = int(inputs.get(
                f"io_requestor_{lane}_req_bits_fromHwPrefetch", 0))
            hyper = int(inputs.get(
                f"io_requestor_{lane}_req_bits_hyperinst", 0))
            cmd_out = outputs[f"io_pmp_{lane}_bits_cmd"].as_int()
            if not valid:
                protect_kind = 0
                addr_source = 0
                protect_cmd = 0
                pmp_mode = 0
                direct_idle = 0
            else:
                if not no_tr:
                    protect_kind = 1
                elif accepted:
                    protect_kind = 2
                else:
                    protect_kind = 3
                addr_source = 2 if no_tr else 1
                if cmd_out == 7:
                    protect_cmd = 4
                elif cmd_out == 0:
                    protect_cmd = 1
                elif cmd_out == 1:
                    protect_cmd = 2
                elif cmd_out == 2:
                    protect_cmd = 3
                else:
                    protect_cmd = -1
                is_hyper = accepted and bool(hyper)
                pmp_mode = 1 if (prefetch or not is_hyper) else 2
                if protect_kind == 3:
                    direct_idle = 2 if cmd_out == 7 else 1
                else:
                    direct_idle = 0
            cov.sample_side(
                lane=lane,
                protect_valid=valid,
                protect_kind=protect_kind,
                addr_source=addr_source,
                protect_cmd=protect_cmd,
                pmp_mode_sel=pmp_mode,
                direct_idle_cmd=direct_idle,
                perf0_value=perf0,
                perf1_value=perf1,
                count_reset_phase=phase_code,
            )

    def _advance_count_phase(self, reset: int) -> None:
        if reset:
            self._ever_reset = True
            self._count_cycles = 0
            self._count_phase = "post_reset_unknown"
        elif not self._ever_reset:
            self._count_phase = "normal"
        else:
            self._count_cycles += 1
            if self._count_cycles <= 2:
                self._count_phase = "post_reset_unknown"
            elif self._count_cycles == 3:
                self._count_phase = "refilled"
            else:
                self._count_phase = "normal"

    # ------------------------------------------------------------------
    # input vector construction and validation
    # ------------------------------------------------------------------
    def _validate_value(self, name: str, value: Any) -> int:
        if name not in INPUT_SPEC_WIDTHS:
            raise ValueError(f"unknown input port: {name!r}")
        if isinstance(value, bool):
            value = int(value)
        if not isinstance(value, int):
            raise TypeError(f"input {name!r} expects int, got {value!r}")
        width = INPUT_SPEC_WIDTHS[name]
        if value < 0 or value >= (1 << width):
            raise ValueError(
                f"input {name!r} value {value:#x} does not fit width {width}"
            )
        return value

    def update_base(self, **fields: Any) -> None:
        """Update persistent input defaults (e.g. stable Context fields)."""
        for name, value in fields.items():
            self._base_inputs[name] = self._validate_value(name, value)

    def clear_base(self) -> None:
        """Reset persistent input defaults to zero (all idle, translation off)."""
        self._base_inputs = {name: 0 for name in INPUT_SPEC_WIDTHS}

    def compose_inputs(
        self,
        overrides: Mapping[str, Any] | None = None,
        *,
        context: Mapping[str, Any] | None = None,
    ) -> dict[str, int]:
        vector = dict(self._base_inputs)
        for source in (context, overrides):
            if source:
                for name, value in source.items():
                    vector[name] = self._validate_value(name, value)
        return vector

    # ------------------------------------------------------------------
    # logical Context configuration (no physical io_csr_* pin names)
    # ------------------------------------------------------------------
    _CSR_PREFIX = "io_csr_"

    def _csr_fields(self) -> dict[str, str]:
        return {
            name[len(self._CSR_PREFIX):]: name
            for name in INPUT_SPEC_WIDTHS
            if name.startswith(self._CSR_PREFIX)
        }

    def set_context(self, **fields: Any) -> None:
        """Set persistent logical Context fields (partial update).

        Field names are the Context names without the physical ``io_csr_``
        prefix (for example ``satp_mode``, ``satp_asid``, ``priv_dmode``).
        Unknown names and values outside specification width raise.
        """
        csr = self._csr_fields()
        unknown = sorted(set(fields) - set(csr))
        if unknown:
            raise ValueError(f"unknown context field(s): {unknown}")
        self.update_base(**{csr[name]: value for name, value in fields.items()})

    def clear_context(self) -> None:
        """Reset every persistent Context field to zero."""
        for name in self._csr_fields().values():
            self._base_inputs[name] = 0

    # ------------------------------------------------------------------
    # public transaction API: issue -> accepted -> response -> finish
    # ------------------------------------------------------------------
    def make_request(
        self, request: QueryRequest | Mapping[str, Any]
    ) -> QueryRequest:
        """Validate and normalise a transaction-level query request."""
        if isinstance(request, QueryRequest):
            return request
        return QueryRequest.from_mapping(request)

    def _lane_off_overrides(self) -> dict[str, int]:
        return {f"io_requestor_{lane}_req_valid": 0 for lane in self.LANES}

    async def offer(
        self, request: QueryRequest | Mapping[str, Any]
    ) -> Offer:
        """Issue one query request for the next rising edge.

        Returns an :class:`Offer` distinguishing issuance (``issued``) from
        acceptance (``accepted``, per P-ISSUE ``valid & ~bundle_kill``).  The
        n+1 Result sample stays on ``offer.record`` for :meth:`response`; no
        additional cycle is driven to read it.
        """
        req = self.make_request(request)
        overrides = self._lane_off_overrides()
        overrides.update(req.to_port_fields())
        record = await self.step(overrides)
        return self._make_offer(req, record)

    async def offer_many(
        self, requests: Sequence[QueryRequest | Mapping[str, Any]]
    ) -> list[Offer]:
        """Issue several lane requests in one cycle (lanes must be distinct)."""
        reqs = [self.make_request(request) for request in requests]
        if not reqs:
            raise ValueError("offer_many requires at least one request")
        lanes = [req.lane for req in reqs]
        if len(set(lanes)) != len(lanes):
            raise ValueError(f"duplicate query lanes in one offer: {lanes}")
        overrides = self._lane_off_overrides()
        for req in reqs:
            overrides.update(req.to_port_fields())
        record = await self.step(overrides)
        return [self._make_offer(req, record) for req in reqs]

    def _make_offer(self, req: QueryRequest, record: CycleRecord) -> Offer:
        return Offer(
            request=req,
            issued=True,
            accepted=req.lane in record.accepted,
            cancelled=req.lane in record.cancelled,
            cycle_index=record.index,
            tick=record.tick,
            record=record,
        )

    def lane_response(self, record: CycleRecord, lane: int) -> LaneResponse:
        """Sample the public Result fields of one lane with measured widths."""
        if lane not in self.LANES:
            raise ValueError(f"invalid lane: {lane!r}")
        values: dict[str, int] = {}
        widths: dict[str, int] = {}
        spec_widths: dict[str, int] = {}
        for short in LANE_RESPONSE_FIELDS[lane]:
            port = f"io_requestor_{lane}_{short}"
            leaf = record.outputs[port]
            values[short] = leaf.as_int()
            widths[short] = leaf.width
            spec_widths[short] = OUTPUT_SPEC_WIDTHS[port]
        return LaneResponse(
            lane=lane,
            resp_valid=values["resp_valid"],
            values=values,
            widths=widths,
            spec_widths=spec_widths,
            cycle_index=record.index,
            tick=record.tick,
        )

    def response(self, offer: Offer) -> LaneResponse:
        """Read the n+1 sampled Result of an offer without advancing a cycle."""
        if not isinstance(offer, Offer):
            raise TypeError(
                f"response expects an Offer, got {type(offer).__name__}"
            )
        return self.lane_response(offer.record, offer.request.lane)

    def expected_response_for(
        self, offer_or_request: Offer | QueryRequest | Mapping[str, Any]
    ) -> dict[str, int]:
        """Return the minimal independent P-ISSUE expectation for one offer."""
        if isinstance(offer_or_request, Offer):
            req = offer_or_request.request
        elif isinstance(offer_or_request, QueryRequest):
            req = offer_or_request
        else:
            req = self.make_request(offer_or_request)
        return {"resp_valid": req.expected_resp_valid}

    def compare_response(
        self,
        response: LaneResponse,
        expected: Mapping[str, Any],
        *,
        unit: str = "API-LANE",
        require_all_fields: bool = False,
    ) -> dict[str, Any]:
        """Compare sampled Result fields against spec-precision expected values.

        ``expected`` keys are public short field names or full port names.
        Unknown fields and values beyond specification width raise.  Measured
        width gaps are reported separately so they are never folded into value
        agreement, and un-compared public fields are returned in ``missing``.
        """
        if not isinstance(response, LaneResponse):
            raise TypeError(
                "compare_response expects a LaneResponse, "
                f"got {type(response).__name__}"
            )
        normalized = response.normalized_expected(expected)
        missing = [name for name in response.values if name not in normalized]
        if require_all_fields and missing:
            raise ValueError(
                f"expected for lane {response.lane} misses public fields: "
                f"{missing}"
            )
        actual = {name: response.values[name] for name in normalized}
        Scoreboard(unit).check(expected=normalized, actual=actual)
        return {
            "compared": sorted(normalized),
            "missing": missing,
            "width_mismatches": dict(response.width_mismatches),
        }

    def check_response_widths(self, response: LaneResponse) -> dict[str, int]:
        """Raise if a response's measured readable width differs from spec."""
        if not isinstance(response, LaneResponse):
            raise TypeError(
                "check_response_widths expects a LaneResponse, "
                f"got {type(response).__name__}"
            )
        mismatches = response.width_mismatches
        if mismatches:
            raise AssertionError(
                f"lane {response.lane} response width mismatch "
                "(spec, readable): "
                + ", ".join(
                    f"{name}={pair}" for name, pair in sorted(mismatches.items())
                )
            )
        return dict(response.widths)

    # ------------------------------------------------------------------
    # transaction / cycle API
    # ------------------------------------------------------------------
    def _build_record(self, transfer: dict[str, Any], vector: Mapping[str, int],
                      reset: int) -> CycleRecord:
        outputs = transfer["outputs"]
        accepted = tuple(
            lane for lane in self.LANES
            if vector[f"io_requestor_{lane}_req_valid"]
            and not vector[f"io_requestor_{lane}_req_bits_kill"]
        )
        cancelled = tuple(
            lane for lane in self.LANES
            if vector[f"io_requestor_{lane}_req_valid"]
            and vector[f"io_requestor_{lane}_req_bits_kill"]
        )
        late_killed = tuple(
            lane for lane in (0, 1, 2)
            if vector[f"io_requestor_{lane}_req_kill"]
        )
        resp_valid = tuple(
            lane for lane in self.LANES
            if outputs[f"io_requestor_{lane}_resp_valid"].as_int() == 1
        )
        # Per-lane ledger: offered = valid; accepted = valid & ~bundle kill;
        # cancelled = valid & bundle kill; completed = observed resp_valid.
        for lane in self.LANES:
            led = self.ledger[lane]
            if vector[f"io_requestor_{lane}_req_valid"]:
                led.offered += 1
            if lane in accepted:
                led.accepted += 1
                led.outstanding += 1
            if lane in cancelled:
                led.cancelled += 1
            if lane in late_killed:
                led.late_killed += 1
            if lane in resp_valid:
                led.completed += 1
                led.outstanding -= 1
        record = CycleRecord(
            index=self.index,
            tick=transfer.get("tick"),
            reset=reset,
            inputs=dict(vector),
            outputs=outputs,
            accepted=accepted,
            cancelled=cancelled,
            late_killed=late_killed,
            resp_valid=resp_valid,
            ledger={lane: self.ledger[lane].snapshot() for lane in self.LANES},
        )
        self.index += 1
        self.history.append(record)
        return record

    async def step(
        self,
        overrides: Mapping[str, Any] | None = None,
        *,
        context: Mapping[str, Any] | None = None,
        reset: int = 0,
    ) -> CycleRecord:
        """Drive one full input vector for a rising edge and return its record."""
        if self._driver is None or self._monitor is None:
            raise RuntimeError("TLB1Env is not started")
        vector = self.compose_inputs(overrides, context=context)
        self._last_inputs = vector
        await self._driver.send({"inputs": vector, "reset": int(bool(reset))})
        transfer = await self._monitor.recv()
        payload = transfer.value
        if payload.get("tick") is None:
            payload = dict(payload, tick=getattr(transfer.event, "tick", None))
        record = self._build_record(payload, vector, int(bool(reset)))
        if reset:
            reset_event = 2
        elif self._recover_pending:
            reset_event = 3
            self._recover_pending = False
        else:
            reset_event = 0
        self._advance_count_phase(int(bool(reset)))
        self._sample_pipe(vector, record.outputs, reset_event)
        self._sample_side(vector, record.outputs)
        if reset:
            self._prev_accepted = {lane: 0 for lane in self.LANES}
        else:
            self._prev_accepted = {
                lane: int(
                    bool(vector[f"io_requestor_{lane}_req_valid"])
                    and not vector[f"io_requestor_{lane}_req_bits_kill"])
                for lane in self.LANES
            }
        return record

    async def idle(self, cycles: int = 1) -> list[CycleRecord]:
        """Drive idle input cycles (valid=0, no direct/return/fence)."""
        return [await self.step() for _ in range(cycles)]

    async def assert_reset_between_edges(self) -> Any:
        """Assert async reset between rising edges and sample immediately."""
        if self._driver is None:
            raise RuntimeError("TLB1Env is not started")
        await self._driver.drive_reset_between_edges(1)
        snapshot = self.ports.outputs.sample()
        self.async_reset_snapshots.append(snapshot)
        self._ever_reset = True
        self._count_cycles = 0
        self._count_phase = "post_reset_unknown"
        self._sample_pipe(self._last_inputs, snapshot, 1)
        self._prev_accepted = {lane: 0 for lane in self.LANES}
        return snapshot

    async def release_reset_between_edges(self) -> Any:
        """Deassert reset in the low phase before the next rising edge."""
        if self._driver is None:
            raise RuntimeError("TLB1Env is not started")
        await self._driver.drive_reset_between_edges(0)
        self._recover_pending = True
        self._count_cycles = 0
        self._count_phase = "post_reset_unknown"
        return self.ports.outputs.sample()

    async def reset(self, *, startup_cycles: int = 2) -> dict[str, Any]:
        """Run the reset sequence and the CK-ENV startup window.

        Sequence: assert async reset between edges and observe immediately;
        hold reset across one rising edge; release between edges; then drive
        ``startup_cycles`` idle cycles with the persistent Context stable.
        """
        if self._driver is None or self._monitor is None:
            raise RuntimeError("TLB1Env is not started")
        # New epoch starts from reset.
        self.epoch += 1
        for lane in self.LANES:
            self.ledger[lane] = LaneLedger(lane)
        self.startup_satisfied = False

        async_snapshot = await self.assert_reset_between_edges()
        async_valid = [
            async_snapshot[f"io_requestor_{lane}_resp_valid"].as_int()
            for lane in self.LANES
        ]

        # Hold reset across one rising edge with idle inputs.
        hold = await self.step(reset=1)

        await self.release_reset_between_edges()
        startup_records = await self.idle(startup_cycles)
        startup_valid = [
            lane
            for record in startup_records
            for lane in record.resp_valid
        ]
        # CK-ENV precondition is satisfied by construction: idle vector has
        # req_valid=0, no_translate=0, ptw_resp_valid=0, sfence_valid=0 and the
        # persistent Context is stable across both startup cycles.
        self.startup_satisfied = True
        return {
            "epoch": self.epoch,
            "async_valid": async_valid,
            "hold_record": hold,
            "startup_records": startup_records,
            "startup_valid": startup_valid,
            "startup_satisfied": self.startup_satisfied,
        }

    async def finish(self, *, timeout_cycles: int | None = None,
                     observe_cycles: int = 0) -> dict[str, Any]:
        """Check transaction conservation and optionally observe idle cycles.

        Never resets, fabricates responses or issues new requests to settle
        obligations: any accepted-but-uncompleted lane fails immediately.
        """
        bad = {
            lane: led.snapshot()
            for lane, led in self.ledger.items()
            if led.outstanding != 0 or led.completed != led.accepted
        }
        if bad:
            raise AssertionError(
                f"TLB1Env outstanding obligations not settled: {bad}"
            )
        residual = []
        observed: list[CycleRecord] = []
        if observe_cycles:
            observed = await self.idle(observe_cycles)
            for record in observed:
                if record.resp_valid:
                    residual.append(
                        {"index": record.index, "lanes": record.resp_valid}
                    )
        if residual:
            raise AssertionError(
                f"TLB1Env observed residual resp_valid after completion: {residual}"
            )
        return {
            "settled": True,
            "observed_cycles": len(observed),
            "ledger": {lane: led.snapshot() for lane, led in self.ledger.items()},
            "residual": residual,
        }

    # ------------------------------------------------------------------
    # independent comparison helpers
    # ------------------------------------------------------------------
    def lane_result(self, record: CycleRecord, lane: int) -> dict[str, int]:
        """Read every public Result field of one lane from an immutable record."""
        return {
            short: record.outputs[f"io_requestor_{lane}_{short}"].as_int()
            for short in LANE_RESPONSE_FIELDS[lane]
        }

    def compare_lane(
        self,
        record: CycleRecord,
        lane: int,
        expected: Mapping[str, Any],
        *,
        unit: str = "ENV-LANE",
        use_ut_check: bool = False,
    ) -> None:
        """Compare the complete public Result of one lane against expected.

        ``expected`` keys may use short field names (``resp_bits_paddr_0``) or
        full port names.  Every public field of the lane must be present; a
        missing field is an environment error, not a pass.
        """
        short_fields = LANE_RESPONSE_FIELDS[lane]
        normalized: dict[str, int] = {}
        for key, value in expected.items():
            short = key
            prefix = f"io_requestor_{lane}_"
            if key.startswith(prefix):
                short = key[len(prefix):]
            if short not in short_fields:
                raise ValueError(
                    f"lane {lane} has no public Result field {key!r}"
                )
            normalized[short] = int(value)
        missing = [name for name in short_fields if name not in normalized]
        if missing:
            raise ValueError(
                f"expected for lane {lane} misses public fields: {missing}"
            )
        actual = self.lane_result(record, lane)
        if use_ut_check and self.ut_check is not None:
            self.ut_check(unit, expected=normalized, actual=actual)
        else:
            Scoreboard(unit).check(expected=normalized, actual=actual)

    def check_pipeline(self, record: CycleRecord, *,
                       unit: str = "ENV-PIPE-QUAL") -> None:
        """Compare n+1 resp_valid of all lanes with the independent P-ISSUE model."""
        expected = {
            f"lane{lane}_resp_valid": expected_response_valid(record.inputs, lane)
            for lane in self.LANES
        }
        actual = {
            f"lane{lane}_resp_valid": record.outputs[
                f"io_requestor_{lane}_resp_valid"
            ].as_int()
            for lane in self.LANES
        }
        Scoreboard(unit).check(expected=expected, actual=actual)

    def width_report(self, record: CycleRecord | None = None) -> dict[str, Any]:
        """Separate readable-width gaps from functional value comparison."""
        snapshot = None if record is None else record.outputs
        mismatches = self.ports.width_mismatches(snapshot)
        return {
            "spec": dict(OUTPUT_SPEC_WIDTHS),
            "mismatches": {
                name: {"spec": pair[0], "readable": pair[1]}
                for name, pair in mismatches.items()
            },
            "all_match": not mismatches,
        }
