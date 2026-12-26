"""Test environment for TlbStorageWrapper.

Responsibilities follow the registered project layout:

- port binding: map every real DUT port to a typed Bundle field with the
  specification width (77 inputs + 22 outputs = 99 ports);
- transactions: immutable snapshots of read requests, write fills, fences,
  context and read responses;
- driver: one owner of the sampled inputs, driven before each rising edge;
- monitor: samples all outputs at the same rising edge together with the
  input history;
- checker: independent comparison is supplied by the reference model and
  ``ut_check`` through ``TlbStorageEnv.check`` in the test/fixture layer;
- agent/env: public transaction methods used by tests.

Timing model (component_spec.md#事务模型): producers drive valid payloads
before a rising edge, the DUT samples them on that edge, and the registered
response is visible right after the edge for one beat. There is no
ready/valid handshake and no response-valid port; the consumer keeps the
per-cycle read-valid history to know which output belongs to a read.

Bit widths come from ``docs/spec/design/TlbStorageWrapper.md`` and the
component specification. ``Bundle.bind`` with ``Field`` verifies the actual
port metadata at construction time; ``_sample_outputs`` verifies the
observed width of every bound output on every cycle.

Public transaction API: ``send``/``send_read``/``send_write`` validate and
offer a beat without advancing the clock; ``accept`` drives one offered beat
at the next rising edge and records its sampled response; ``wait_response``
consumes the fixed one-beat response of an accepted read; ``finish`` checks
conservation and output widths before ending handles. Response snapshots carry
observed widths next to specification widths, and the minimal legal
transaction plus its independent expected values are exposed by
``minimal_legal_write`` and ``minimal_legal_expected``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping

from toffee import (
    Bundle,
    DriveStable,
    Execution,
    Field,
    RisingEdge,
    XCommClockBackend,
)


# ---------------------------------------------------------------------------
# Port schemas: every real DUT port appears exactly once.
# Field(width=...) checks the actual port metadata at Bundle.bind time.
# ---------------------------------------------------------------------------

CSR_SCHEMA = {
    "satp_asid": Field("io_csr_satp_asid", width=16),
    "vsatp_asid": Field("io_csr_vsatp_asid", width=16),
    "hgatp_vmid": Field("io_csr_hgatp_vmid", width=16),
    "mbmc_BME": Field("io_csr_mbmc_BME", width=1),
    "mbmc_CMODE": Field("io_csr_mbmc_CMODE", width=1),
    "priv_fenceVirt": Field("io_csr_priv_fenceVirt", width=1),
    "pfRefresh_enable": Field("io_csr_pfRefresh_enable", width=1),
}

FENCE_SCHEMA = {
    "valid": Field("io_sfence_valid", width=1),
    "rs1": Field("io_sfence_bits_rs1", width=1),
    "rs2": Field("io_sfence_bits_rs2", width=1),
    "addr": Field("io_sfence_bits_addr", width=50),
    "id": Field("io_sfence_bits_id", width=16),
    "hv": Field("io_sfence_bits_hv", width=1),
    "hg": Field("io_sfence_bits_hg", width=1),
}

READ_REQ_SCHEMA = {
    "valid": Field("io_r_req_0_valid", width=1),
    "vpn": Field("io_r_req_0_bits_vpn", width=38),
    "s2xlate": Field("io_r_req_0_bits_s2xlate", width=2),
}

WRITE_SCHEMA = {
    "valid": Field("io_w_valid", width=1),
    "s2xlate": Field("io_w_bits_data_s2xlate", width=2),
    "s1_entry_tag": Field("io_w_bits_data_s1_entry_tag", width=35),
    "s1_entry_asid": Field("io_w_bits_data_s1_entry_asid", width=16),
    "s1_entry_vmid": Field("io_w_bits_data_s1_entry_vmid", width=14),
    "s1_entry_n": Field("io_w_bits_data_s1_entry_n", width=1),
    "s1_entry_pbmt": Field("io_w_bits_data_s1_entry_pbmt", width=2),
    "s1_entry_perm_d": Field("io_w_bits_data_s1_entry_perm_d", width=1),
    "s1_entry_perm_a": Field("io_w_bits_data_s1_entry_perm_a", width=1),
    "s1_entry_perm_g": Field("io_w_bits_data_s1_entry_perm_g", width=1),
    "s1_entry_perm_u": Field("io_w_bits_data_s1_entry_perm_u", width=1),
    "s1_entry_perm_x": Field("io_w_bits_data_s1_entry_perm_x", width=1),
    "s1_entry_perm_w": Field("io_w_bits_data_s1_entry_perm_w", width=1),
    "s1_entry_perm_r": Field("io_w_bits_data_s1_entry_perm_r", width=1),
    "s1_entry_level": Field("io_w_bits_data_s1_entry_level", width=2),
    "s1_entry_v": Field("io_w_bits_data_s1_entry_v", width=1),
    "s1_entry_ppn": Field("io_w_bits_data_s1_entry_ppn", width=41),
    "s1_ppn_low_0": Field("io_w_bits_data_s1_ppn_low_0", width=3),
    "s1_ppn_low_1": Field("io_w_bits_data_s1_ppn_low_1", width=3),
    "s1_ppn_low_2": Field("io_w_bits_data_s1_ppn_low_2", width=3),
    "s1_ppn_low_3": Field("io_w_bits_data_s1_ppn_low_3", width=3),
    "s1_ppn_low_4": Field("io_w_bits_data_s1_ppn_low_4", width=3),
    "s1_ppn_low_5": Field("io_w_bits_data_s1_ppn_low_5", width=3),
    "s1_ppn_low_6": Field("io_w_bits_data_s1_ppn_low_6", width=3),
    "s1_ppn_low_7": Field("io_w_bits_data_s1_ppn_low_7", width=3),
    "s1_valididx_0": Field("io_w_bits_data_s1_valididx_0", width=1),
    "s1_valididx_1": Field("io_w_bits_data_s1_valididx_1", width=1),
    "s1_valididx_2": Field("io_w_bits_data_s1_valididx_2", width=1),
    "s1_valididx_3": Field("io_w_bits_data_s1_valididx_3", width=1),
    "s1_valididx_4": Field("io_w_bits_data_s1_valididx_4", width=1),
    "s1_valididx_5": Field("io_w_bits_data_s1_valididx_5", width=1),
    "s1_valididx_6": Field("io_w_bits_data_s1_valididx_6", width=1),
    "s1_valididx_7": Field("io_w_bits_data_s1_valididx_7", width=1),
    "s1_pteidx_0": Field("io_w_bits_data_s1_pteidx_0", width=1),
    "s1_pteidx_1": Field("io_w_bits_data_s1_pteidx_1", width=1),
    "s1_pteidx_2": Field("io_w_bits_data_s1_pteidx_2", width=1),
    "s1_pteidx_3": Field("io_w_bits_data_s1_pteidx_3", width=1),
    "s1_pteidx_4": Field("io_w_bits_data_s1_pteidx_4", width=1),
    "s1_pteidx_5": Field("io_w_bits_data_s1_pteidx_5", width=1),
    "s1_pteidx_6": Field("io_w_bits_data_s1_pteidx_6", width=1),
    "s1_pteidx_7": Field("io_w_bits_data_s1_pteidx_7", width=1),
    "s1_pf": Field("io_w_bits_data_s1_pf", width=1),
    "s1_af": Field("io_w_bits_data_s1_af", width=1),
    "s2_entry_tag": Field("io_w_bits_data_s2_entry_tag", width=38),
    "s2_entry_vmid": Field("io_w_bits_data_s2_entry_vmid", width=14),
    "s2_entry_n": Field("io_w_bits_data_s2_entry_n", width=1),
    "s2_entry_pbmt": Field("io_w_bits_data_s2_entry_pbmt", width=2),
    "s2_entry_ppn": Field("io_w_bits_data_s2_entry_ppn", width=38),
    "s2_entry_perm_d": Field("io_w_bits_data_s2_entry_perm_d", width=1),
    "s2_entry_perm_a": Field("io_w_bits_data_s2_entry_perm_a", width=1),
    "s2_entry_perm_x": Field("io_w_bits_data_s2_entry_perm_x", width=1),
    "s2_entry_perm_w": Field("io_w_bits_data_s2_entry_perm_w", width=1),
    "s2_entry_perm_r": Field("io_w_bits_data_s2_entry_perm_r", width=1),
    "s2_entry_level": Field("io_w_bits_data_s2_entry_level", width=2),
    "s2_gpf": Field("io_w_bits_data_s2_gpf", width=1),
    "s2_gaf": Field("io_w_bits_data_s2_gaf", width=1),
    "fromHwPrefetch": Field("io_w_bits_data_fromHwPrefetch", width=1),
}

CONTROL_SCHEMA = {
    "reset": Field("reset", width=1),
    "pfClear": Field("io_pfClear", width=1),
}

TIMING_SCHEMA = {
    "clock": Field("clock", width=1),
}

READ_RESP_SCHEMA = {
    "multiHit": Field("io_multiHit", width=1),
    "hit": Field("io_r_resp_0_bits_hit", width=1),
    "ppn": Field("io_r_resp_0_bits_ppn_0", width=36),
    "pbmt": Field("io_r_resp_0_bits_pbmt_0", width=2),
    "g_pbmt": Field("io_r_resp_0_bits_g_pbmt_0", width=2),
    "perm_pf": Field("io_r_resp_0_bits_perm_0_pf", width=1),
    "perm_af": Field("io_r_resp_0_bits_perm_0_af", width=1),
    "perm_v": Field("io_r_resp_0_bits_perm_0_v", width=1),
    "perm_d": Field("io_r_resp_0_bits_perm_0_d", width=1),
    "perm_a": Field("io_r_resp_0_bits_perm_0_a", width=1),
    "perm_u": Field("io_r_resp_0_bits_perm_0_u", width=1),
    "perm_x": Field("io_r_resp_0_bits_perm_0_x", width=1),
    "perm_w": Field("io_r_resp_0_bits_perm_0_w", width=1),
    "perm_r": Field("io_r_resp_0_bits_perm_0_r", width=1),
    "g_perm_pf": Field("io_r_resp_0_bits_g_perm_0_pf", width=1),
    "g_perm_af": Field("io_r_resp_0_bits_g_perm_0_af", width=1),
    "g_perm_d": Field("io_r_resp_0_bits_g_perm_0_d", width=1),
    "g_perm_a": Field("io_r_resp_0_bits_g_perm_0_a", width=1),
    "g_perm_x": Field("io_r_resp_0_bits_g_perm_0_x", width=1),
    "g_perm_w": Field("io_r_resp_0_bits_g_perm_0_w", width=1),
    "g_perm_r": Field("io_r_resp_0_bits_g_perm_0_r", width=1),
    "s2xlate": Field("io_r_resp_0_bits_s2xlate_0", width=2),
}

# Output widths checked on every sample against the specification.
SPEC_OUTPUT_WIDTHS = {
    "multiHit": 1,
    "hit": 1,
    "ppn": 36,
    "pbmt": 2,
    "g_pbmt": 2,
    "perm_pf": 1,
    "perm_af": 1,
    "perm_v": 1,
    "perm_d": 1,
    "perm_a": 1,
    "perm_u": 1,
    "perm_x": 1,
    "perm_w": 1,
    "perm_r": 1,
    "g_perm_pf": 1,
    "g_perm_af": 1,
    "g_perm_d": 1,
    "g_perm_a": 1,
    "g_perm_x": 1,
    "g_perm_w": 1,
    "g_perm_r": 1,
    "s2xlate": 2,
}

CSR_WIDTHS = {
    "satp_asid": 16,
    "vsatp_asid": 16,
    "hgatp_vmid": 16,
    "mbmc_BME": 1,
    "mbmc_CMODE": 1,
    "priv_fenceVirt": 1,
    "pfRefresh_enable": 1,
}

FENCE_WIDTHS = {
    "valid": 1,
    "rs1": 1,
    "rs2": 1,
    "addr": 50,
    "id": 16,
    "hv": 1,
    "hg": 1,
}

READ_REQ_WIDTHS = {
    "valid": 1,
    "vpn": 38,
    "s2xlate": 2,
}

WRITE_FIELD_WIDTHS = {
    "valid": 1,
    "s2xlate": 2,
    "s1_entry_tag": 35,
    "s1_entry_asid": 16,
    "s1_entry_vmid": 14,
    "s1_entry_n": 1,
    "s1_entry_pbmt": 2,
    "s1_entry_perm_d": 1,
    "s1_entry_perm_a": 1,
    "s1_entry_perm_g": 1,
    "s1_entry_perm_u": 1,
    "s1_entry_perm_x": 1,
    "s1_entry_perm_w": 1,
    "s1_entry_perm_r": 1,
    "s1_entry_level": 2,
    "s1_entry_v": 1,
    "s1_entry_ppn": 41,
    "s1_ppn_low_0": 3,
    "s1_ppn_low_1": 3,
    "s1_ppn_low_2": 3,
    "s1_ppn_low_3": 3,
    "s1_ppn_low_4": 3,
    "s1_ppn_low_5": 3,
    "s1_ppn_low_6": 3,
    "s1_ppn_low_7": 3,
    "s1_valididx_0": 1,
    "s1_valididx_1": 1,
    "s1_valididx_2": 1,
    "s1_valididx_3": 1,
    "s1_valididx_4": 1,
    "s1_valididx_5": 1,
    "s1_valididx_6": 1,
    "s1_valididx_7": 1,
    "s1_pteidx_0": 1,
    "s1_pteidx_1": 1,
    "s1_pteidx_2": 1,
    "s1_pteidx_3": 1,
    "s1_pteidx_4": 1,
    "s1_pteidx_5": 1,
    "s1_pteidx_6": 1,
    "s1_pteidx_7": 1,
    "s1_pf": 1,
    "s1_af": 1,
    "s2_entry_tag": 38,
    "s2_entry_vmid": 14,
    "s2_entry_n": 1,
    "s2_entry_pbmt": 2,
    "s2_entry_ppn": 38,
    "s2_entry_perm_d": 1,
    "s2_entry_perm_a": 1,
    "s2_entry_perm_x": 1,
    "s2_entry_perm_w": 1,
    "s2_entry_perm_r": 1,
    "s2_entry_level": 2,
    "s2_gpf": 1,
    "s2_gaf": 1,
    "fromHwPrefetch": 1,
}


SCHEMA_WIDTHS = {
    "context": CSR_WIDTHS,
    "read": READ_REQ_WIDTHS,
    "fence": FENCE_WIDTHS,
    "write": WRITE_FIELD_WIDTHS,
}


def _validate_scalar(name: str, value: Any, width: int) -> int:
    if type(value) is not int:
        raise TypeError(
            f"{name} must be int, got {type(value).__name__}: {value!r}"
        )
    limit = 1 << width
    if value < 0 or value >= limit:
        raise ValueError(
            f"{name} out of legal range [0, {limit - 1}] for {width} bits: {value}"
        )
    return value


def validate_fields(
    values: Mapping[str, int], widths: Mapping[str, int], name: str
) -> dict[str, int]:
    """Validate exact field names (missing/unknown) and legal bit ranges.

    Unknown keys and missing required keys are rejected explicitly instead of
    being silently dropped or zero-filled. Values must be plain ints in
    ``[0, 2**width - 1]``; booleans and negative numbers are rejected.
    """
    if not isinstance(values, Mapping):
        raise TypeError(f"{name} must be a mapping, got {type(values).__name__}")
    keys = set(values)
    required = set(widths)
    if keys != required:
        missing = sorted(required - keys)
        extra = sorted(keys - required)
        details = []
        if missing:
            details.append(f"missing={missing}")
        if extra:
            details.append(f"unknown={extra}")
        raise ValueError(f"{name} fields invalid: {' '.join(details)}")
    return {
        key: _validate_scalar(f"{name}.{key}", values[key], width)
        for key, width in widths.items()
    }


INPUT_PORT_NAMES = (
    "io_sfence_valid",
    "io_sfence_bits_rs1",
    "io_sfence_bits_rs2",
    "io_sfence_bits_addr",
    "io_sfence_bits_id",
    "io_sfence_bits_hv",
    "io_sfence_bits_hg",
    "io_csr_satp_asid",
    "io_csr_vsatp_asid",
    "io_csr_hgatp_vmid",
    "io_csr_mbmc_BME",
    "io_csr_mbmc_CMODE",
    "io_csr_priv_fenceVirt",
    "io_csr_pfRefresh_enable",
    "io_r_req_0_valid",
    "io_r_req_0_bits_vpn",
    "io_r_req_0_bits_s2xlate",
    "io_w_valid",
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
    "io_w_bits_data_s1_ppn_low_0",
    "io_w_bits_data_s1_ppn_low_1",
    "io_w_bits_data_s1_ppn_low_2",
    "io_w_bits_data_s1_ppn_low_3",
    "io_w_bits_data_s1_ppn_low_4",
    "io_w_bits_data_s1_ppn_low_5",
    "io_w_bits_data_s1_ppn_low_6",
    "io_w_bits_data_s1_ppn_low_7",
    "io_w_bits_data_s1_valididx_0",
    "io_w_bits_data_s1_valididx_1",
    "io_w_bits_data_s1_valididx_2",
    "io_w_bits_data_s1_valididx_3",
    "io_w_bits_data_s1_valididx_4",
    "io_w_bits_data_s1_valididx_5",
    "io_w_bits_data_s1_valididx_6",
    "io_w_bits_data_s1_valididx_7",
    "io_w_bits_data_s1_pteidx_0",
    "io_w_bits_data_s1_pteidx_1",
    "io_w_bits_data_s1_pteidx_2",
    "io_w_bits_data_s1_pteidx_3",
    "io_w_bits_data_s1_pteidx_4",
    "io_w_bits_data_s1_pteidx_5",
    "io_w_bits_data_s1_pteidx_6",
    "io_w_bits_data_s1_pteidx_7",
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
    "io_pfClear",
    "clock",
    "reset",
)
OUTPUT_PORT_NAMES = (
    "io_multiHit",
    "io_r_resp_0_bits_hit",
    "io_r_resp_0_bits_ppn_0",
    "io_r_resp_0_bits_pbmt_0",
    "io_r_resp_0_bits_g_pbmt_0",
    "io_r_resp_0_bits_perm_0_pf",
    "io_r_resp_0_bits_perm_0_af",
    "io_r_resp_0_bits_perm_0_v",
    "io_r_resp_0_bits_perm_0_d",
    "io_r_resp_0_bits_perm_0_a",
    "io_r_resp_0_bits_perm_0_u",
    "io_r_resp_0_bits_perm_0_x",
    "io_r_resp_0_bits_perm_0_w",
    "io_r_resp_0_bits_perm_0_r",
    "io_r_resp_0_bits_g_perm_0_pf",
    "io_r_resp_0_bits_g_perm_0_af",
    "io_r_resp_0_bits_g_perm_0_d",
    "io_r_resp_0_bits_g_perm_0_a",
    "io_r_resp_0_bits_g_perm_0_x",
    "io_r_resp_0_bits_g_perm_0_w",
    "io_r_resp_0_bits_g_perm_0_r",
    "io_r_resp_0_bits_s2xlate_0",
)


# ---------------------------------------------------------------------------
# Transactions
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Context:
    """Realtime context inputs sampled on every rising edge."""

    satp_asid: int = 0
    vsatp_asid: int = 0
    hgatp_vmid: int = 0
    mbmc_BME: int = 0
    mbmc_CMODE: int = 0
    priv_fenceVirt: int = 0
    pfRefresh_enable: int = 0

    def __post_init__(self) -> None:
        validate_fields(self.as_dict(), CSR_WIDTHS, "context")

    @classmethod
    def from_mapping(cls, values: Mapping[str, int]) -> "Context":
        return cls(**validate_fields(values, CSR_WIDTHS, "context"))

    def as_dict(self) -> dict[str, int]:
        return {
            "satp_asid": self.satp_asid,
            "vsatp_asid": self.vsatp_asid,
            "hgatp_vmid": self.hgatp_vmid,
            "mbmc_BME": self.mbmc_BME,
            "mbmc_CMODE": self.mbmc_CMODE,
            "priv_fenceVirt": self.priv_fenceVirt,
            "pfRefresh_enable": self.pfRefresh_enable,
        }


@dataclass(frozen=True)
class ReadRequest:
    """One query sampled on the rising edge; valid=0 is an idle beat."""

    valid: int = 0
    vpn: int = 0
    s2xlate: int = 0

    def __post_init__(self) -> None:
        validate_fields(self.as_dict(), READ_REQ_WIDTHS, "read")

    @classmethod
    def from_mapping(cls, values: Mapping[str, int]) -> "ReadRequest":
        return cls(**validate_fields(values, READ_REQ_WIDTHS, "read"))

    def as_dict(self) -> dict[str, int]:
        return {"valid": self.valid, "vpn": self.vpn, "s2xlate": self.s2xlate}


@dataclass(frozen=True)
class FenceRequest:
    """One sfence request sampled on the rising edge."""

    valid: int = 0
    rs1: int = 0
    rs2: int = 0
    addr: int = 0
    id: int = 0
    hv: int = 0
    hg: int = 0

    def __post_init__(self) -> None:
        validate_fields(self.as_dict(), FENCE_WIDTHS, "fence")

    @classmethod
    def from_mapping(cls, values: Mapping[str, int]) -> "FenceRequest":
        return cls(**validate_fields(values, FENCE_WIDTHS, "fence"))

    def as_dict(self) -> dict[str, int]:
        return {
            "valid": self.valid,
            "rs1": self.rs1,
            "rs2": self.rs2,
            "addr": self.addr,
            "id": self.id,
            "hv": self.hv,
            "hg": self.hg,
        }


@dataclass(frozen=True)
class WriteRequest:
    """One fill write sampled on the rising edge; values cover all 57 fields."""

    values: Mapping[str, int] = field(default_factory=dict)

    def __post_init__(self) -> None:
        normalized = validate_fields(self.values, WRITE_FIELD_WIDTHS, "write")
        object.__setattr__(self, "values", normalized)

    @classmethod
    def from_mapping(cls, values: Mapping[str, int]) -> "WriteRequest":
        return cls(values=values)

    @property
    def valid(self) -> int:
        return self.values["valid"]

    def as_dict(self) -> dict[str, int]:
        return dict(self.values)


@dataclass(frozen=True)
class ExpectedResponse:
    """Independent expected fields at specification precision."""

    values: Mapping[str, int]
    widths: Mapping[str, int]


@dataclass(frozen=True)
class ResponseSnapshot:
    """Post-edge output sample with both observed and specification widths.

    ``widths`` records the width actually sampled from each bound output port
    on this beat; ``spec_widths`` preserves the specification precision kept
    by independent expectations. Fields whose sampled value has unknown bits
    keep ``None`` and are listed in ``unknown_outputs``.
    """

    cycle_index: int
    read_valid: int
    outputs: Mapping[str, int | None]
    widths: Mapping[str, int]
    spec_widths: Mapping[str, int]
    unknown_outputs: tuple[str, ...] = ()

    def project(self, fields: Iterable[str]) -> dict[str, int | None]:
        return {name: self.outputs[name] for name in fields}

    def as_mapping(self) -> dict[str, int | None]:
        return dict(self.outputs)

    def observed_width(self, name: str) -> int:
        return self.widths[name]

    def specification_width(self, name: str) -> int:
        return self.spec_widths[name]


@dataclass(frozen=True)
class CycleRecord:
    """Immutable pairing of the inputs sampled at one edge and its outputs.

    The outputs are sampled right after the sampling edge, so ``read.valid=1``
    in this record means ``outputs`` is the fixed one-beat response to this
    request (component_spec.md#事务模型). ``outputs`` fields whose value has
    unknown bits are ``None`` and listed in ``unknown_outputs``.
    """

    index: int
    read: ReadRequest
    context: Context
    write: Mapping[str, int]
    fence: FenceRequest
    pf_clear: int
    reset: int
    outputs: Mapping[str, int | None]
    widths: Mapping[str, int] = field(default_factory=dict)
    unknown_outputs: tuple[str, ...] = ()

    @property
    def response(self) -> ResponseSnapshot:
        return ResponseSnapshot(
            cycle_index=self.index,
            read_valid=self.read.valid,
            outputs=self.outputs,
            widths=self.widths,
            spec_widths=SPEC_OUTPUT_WIDTHS,
            unknown_outputs=self.unknown_outputs,
        )


@dataclass
class BeatHandle:
    """Lifecycle of one beat: offered -> accepted -> ended.

    ``send`` creates an offered handle without touching the clock or pins.
    ``accept`` drives that beat at one rising edge and records acceptance plus
    any fixed one-beat response. ``wait_response`` consumes the response of an
    accepted read. ``finish`` verifies conservation and marks handles ended.
    """

    uid: int
    beat: Mapping[str, Any]
    state: str = "offered"
    accepted_index: int | None = None
    accepted_channels: tuple[str, ...] = ()
    response: ResponseSnapshot | None = None
    record: CycleRecord | None = None
    response_consumed: bool = False

    @property
    def accepted(self) -> bool:
        return self.state in ("accepted", "ended")

    @property
    def ended(self) -> bool:
        return self.state == "ended"


def idle_write() -> dict[str, int]:
    """Return a complete all-idle write payload (all 57 fields explicitly 0)."""
    return {name: 0 for name in WRITE_FIELD_WIDTHS}


def make_write(**overrides: int) -> WriteRequest:
    """Build a complete write request from explicit field overrides."""
    values = idle_write()
    unknown = set(overrides) - set(values)
    if unknown:
        raise ValueError(f"unknown write fields: {sorted(unknown)}")
    values.update(overrides)
    return WriteRequest(values=values)


MINIMAL_LEGAL_VPN = (0x2AB << 27) | 0x01234567
MINIMAL_LEGAL_ENTRY_PPN = 0x5 << 24


def expected_level3_ppn(entry_ppn: int, vpn: int) -> int:
    """Independent P-READ PPN splice for a mode-0 level-3 normal page."""
    _validate_scalar("entry_ppn", entry_ppn, 41)
    _validate_scalar("vpn", vpn, 38)
    high9 = (entry_ppn >> 24) & 0x1FF
    return (high9 << 27) | (vpn & ((1 << 27) - 1))


def minimal_legal_write(
    vpn: int = MINIMAL_LEGAL_VPN, entry_ppn: int = MINIMAL_LEGAL_ENTRY_PPN
) -> WriteRequest:
    """Build the minimal legal mode-0 level-3 fill for basic API checks."""
    _validate_scalar("vpn", vpn, 38)
    _validate_scalar("entry_ppn", entry_ppn, 41)
    return make_write(
        valid=1,
        s2xlate=0,
        s1_entry_tag=vpn >> 3,
        s1_entry_asid=0,
        s1_entry_vmid=0,
        s1_entry_n=0,
        s1_entry_pbmt=1,
        s1_entry_level=3,
        s1_entry_v=1,
        s1_entry_ppn=entry_ppn,
        s1_valididx_0=1,
        s1_valididx_1=1,
        s1_valididx_2=1,
        s1_valididx_3=1,
        s1_valididx_4=1,
        s1_valididx_5=1,
        s1_valididx_6=1,
        s1_valididx_7=1,
    )


def minimal_legal_expected(
    vpn: int = MINIMAL_LEGAL_VPN, entry_ppn: int = MINIMAL_LEGAL_ENTRY_PPN
) -> ExpectedResponse:
    """Fixed independent answer and specification widths for the minimal fill."""
    return ExpectedResponse(
        values={
            "hit": 1,
            "multiHit": 0,
            "ppn": expected_level3_ppn(entry_ppn, vpn),
            "s2xlate": 0,
        },
        widths={"hit": 1, "multiHit": 1, "ppn": 36, "s2xlate": 2},
    )


# ---------------------------------------------------------------------------
# Environment
# ---------------------------------------------------------------------------

class TlbStorageEnv:
    """Bind all real DUT ports and expose transaction-level operations."""

    def __init__(self, dut: Any, coverage: Any = None, ut_check: Any = None):
        self.dut = dut
        self.coverage = coverage
        self.check = ut_check
        if hasattr(dut, "InitClock"):
            dut.InitClock("clock")

        self.csr = Bundle.bind(dut, CSR_SCHEMA)
        self.fence = Bundle.bind(dut, FENCE_SCHEMA)
        self.read_req = Bundle.bind(dut, READ_REQ_SCHEMA)
        self.write = Bundle.bind(dut, WRITE_SCHEMA)
        self.controls = Bundle.bind(dut, CONTROL_SCHEMA)
        self.timing = Bundle.bind(dut, TIMING_SCHEMA)
        self.read_resp = Bundle.bind(dut, READ_RESP_SCHEMA)

        for bundle in (self.csr, self.fence, self.read_req, self.write, self.controls):
            for pin in bundle.values():
                pin.AsImmWrite()

        self._context = Context()
        self._cycle_count = 0
        self.history: list[CycleRecord] = []
        self._next_uid = 0
        self._offered: list[BeatHandle] = []
        self._accepted: list[BeatHandle] = []
        self._pending_responses: list[BeatHandle] = []
        self._ended: list[BeatHandle] = []
        self._initialize_idle_inputs()

    @property
    def clock(self):
        return self.dut.clock

    @property
    def reset_pin(self):
        return self.dut.reset

    def _initialize_idle_inputs(self) -> None:
        self.csr.drive(self._context.as_dict())
        self.fence.drive(FenceRequest().as_dict())
        self.read_req.drive(ReadRequest().as_dict())
        self.write.drive(idle_write())
        self.controls.drive({"reset": 0, "pfClear": 0})

    def _validate_mapping(self, schema: Mapping[str, Any], values: Mapping[str, int], name: str) -> dict[str, int]:
        widths = SCHEMA_WIDTHS.get(name)
        if widths is None:
            raise ValueError(f"unknown schema name: {name}")
        if set(schema) != set(widths):
            raise RuntimeError(f"{name} schema keys do not match validation widths")
        return validate_fields(values, widths, name)

    def _drive_inputs(
        self,
        *,
        read: ReadRequest,
        write: Mapping[str, int],
        fence: FenceRequest,
        context: Context,
        pf_clear: int,
        reset: int,
    ) -> None:
        self.csr.drive(self._validate_mapping(CSR_SCHEMA, context.as_dict(), "context"))
        self.fence.drive(self._validate_mapping(FENCE_SCHEMA, fence.as_dict(), "fence"))
        self.read_req.drive(self._validate_mapping(READ_REQ_SCHEMA, read.as_dict(), "read"))
        self.write.drive(self._validate_mapping(WRITE_SCHEMA, write, "write"))
        self.controls.drive(
            {
                "reset": _validate_scalar("reset", reset, 1),
                "pfClear": _validate_scalar("pf_clear", pf_clear, 1),
            }
        )

    def _sample_outputs(
        self,
    ) -> tuple[dict[str, int | None], dict[str, int], tuple[str, ...]]:
        snap = self.read_resp.sample()
        outputs: dict[str, int | None] = {}
        widths: dict[str, int] = {}
        unknown: list[str] = []
        for name, expected_width in SPEC_OUTPUT_WIDTHS.items():
            word = snap[name]
            widths[name] = word.width
            if word.width != expected_width:
                raise ValueError(
                    f"output {name} width mismatch: expected {expected_width}, observed {word.width}"
                )
            try:
                outputs[name] = word.as_int()
            except Exception:
                outputs[name] = None
                unknown.append(name)
        return outputs, widths, tuple(unknown)

    async def _run_payloads(self, payloads: list[dict[str, Any]]) -> list[CycleRecord]:
        records: list[CycleRecord] = []
        backend = XCommClockBackend(self.dut.GetXClock())
        try:
            async with Execution(backend):
                for payload in payloads:
                    await DriveStable(self.dut.clock)
                    self._drive_inputs(
                        read=payload["read"],
                        write=payload["write"],
                        fence=payload["fence"],
                        context=payload["context"],
                        pf_clear=payload["pf_clear"],
                        reset=payload["reset"],
                    )
                    await RisingEdge(self.dut.clock)
                    outputs, widths, unknown = self._sample_outputs()
                    record = CycleRecord(
                        index=self._cycle_count,
                        read=payload["read"],
                        context=payload["context"],
                        write=payload["write"],
                        fence=payload["fence"],
                        pf_clear=payload["pf_clear"],
                        reset=payload["reset"],
                        outputs=outputs,
                        widths=widths,
                        unknown_outputs=unknown,
                    )
                    self._cycle_count += 1
                    records.append(record)
                # Keep one consumer-owned history; bounded to avoid unbounded logs.
                self.history.extend(records)
                if len(self.history) > 4096:
                    del self.history[:-4096]
        finally:
            backend.close()
        for record in records:
            if record.read.valid and record.unknown_outputs:
                raise RuntimeError(
                    f"read response at cycle {record.index} has unknown bits in "
                    f"{record.unknown_outputs}"
                )
        return records

    def _normalize_cycle_args(
        self,
        *,
        read: ReadRequest | Mapping[str, int] | None,
        write: WriteRequest | Mapping[str, int] | None,
        fence: FenceRequest | Mapping[str, int] | None,
        context: Context | Mapping[str, int] | None,
        pf_clear: int,
        reset: int,
    ) -> dict[str, Any]:
        if read is None:
            read_req = ReadRequest()
        elif isinstance(read, ReadRequest):
            read_req = read
        else:
            read_req = ReadRequest(**self._validate_mapping(READ_REQ_SCHEMA, read, "read"))
        if write is None:
            write_values = idle_write()
        elif isinstance(write, WriteRequest):
            write_values = write.as_dict()
        else:
            write_values = write
        write_values = self._validate_mapping(WRITE_SCHEMA, write_values, "write")
        if fence is None:
            fence_req = FenceRequest()
        elif isinstance(fence, FenceRequest):
            fence_req = fence
        else:
            fence_req = FenceRequest(**self._validate_mapping(FENCE_SCHEMA, fence, "fence"))
        if context is None:
            ctx = self._context
        elif isinstance(context, Context):
            ctx = context
        else:
            ctx = Context(**self._validate_mapping(CSR_SCHEMA, context, "context"))
        self._context = ctx
        pf_clear = _validate_scalar("pf_clear", pf_clear, 1)
        reset = _validate_scalar("reset", reset, 1)
        return {
            "read": read_req,
            "write": write_values,
            "fence": fence_req,
            "context": ctx,
            "pf_clear": pf_clear,
            "reset": reset,
        }

    async def cycle(
        self,
        *,
        read: ReadRequest | Mapping[str, int] | None = None,
        write: WriteRequest | Mapping[str, int] | None = None,
        fence: FenceRequest | Mapping[str, int] | None = None,
        context: Context | Mapping[str, int] | None = None,
        pf_clear: int = 0,
        reset: int = 0,
    ) -> CycleRecord:
        """Drive one legal input beat and return the post-edge snapshot."""
        payload = self._normalize_cycle_args(
            read=read,
            write=write,
            fence=fence,
            context=context,
            pf_clear=pf_clear,
            reset=reset,
        )
        records = await self._run_payloads([payload])
        return records[0]

    async def cycles(self, payloads: list[Mapping[str, Any]]) -> list[CycleRecord]:
        """Drive a sequence of beats inside one Execution/backend lifetime."""
        normalized = [
            self._normalize_cycle_args(
                read=p.get("read"),
                write=p.get("write"),
                fence=p.get("fence"),
                context=p.get("context"),
                pf_clear=p.get("pf_clear", 0),
                reset=p.get("reset", 0),
            )
            for p in payloads
        ]
        return await self._run_payloads(normalized)

    async def reset(self, cycles: int = 2, context: Context | None = None) -> list[CycleRecord]:
        """Assert reset across ``cycles`` rising edges with all requests silent."""
        if type(cycles) is not int or cycles < 1:
            raise ValueError("reset cycles must be an int covering at least one rising edge")
        ctx = context if context is not None else self._context
        payloads = [
            {
                "read": ReadRequest(),
                "write": idle_write(),
                "fence": FenceRequest(),
                "context": ctx,
                "pf_clear": 0,
                "reset": 1,
            }
            for _ in range(cycles)
        ]
        payloads.append(
            {
                "read": ReadRequest(),
                "write": idle_write(),
                "fence": FenceRequest(),
                "context": ctx,
                "pf_clear": 0,
                "reset": 0,
            }
        )
        records = await self._run_payloads(payloads)
        self._context = ctx
        # Silent release restarts the consumer history per the external protocol.
        self.history.clear()
        self.history.extend(records[-1:])
        return records

    async def write_cycle(
        self,
        write: WriteRequest | Mapping[str, int],
        *,
        read: ReadRequest | None = None,
        fence: FenceRequest | None = None,
        context: Context | None = None,
        pf_clear: int = 0,
    ) -> CycleRecord:
        return await self.cycle(
            read=read,
            write=write,
            fence=fence,
            context=context,
            pf_clear=pf_clear,
        )

    async def read_cycle(
        self,
        vpn: int,
        s2xlate: int = 0,
        *,
        context: Context | None = None,
        write: WriteRequest | Mapping[str, int] | None = None,
        fence: FenceRequest | None = None,
        pf_clear: int = 0,
    ) -> CycleRecord:
        return await self.cycle(
            read=ReadRequest(valid=1, vpn=vpn, s2xlate=s2xlate),
            write=write,
            fence=fence,
            context=context,
            pf_clear=pf_clear,
        )

    def send(
        self,
        *,
        read: ReadRequest | Mapping[str, int] | None = None,
        write: WriteRequest | Mapping[str, int] | None = None,
        fence: FenceRequest | Mapping[str, int] | None = None,
        context: Context | Mapping[str, int] | None = None,
        pf_clear: int = 0,
        reset: int = 0,
    ) -> BeatHandle:
        """Validate and offer one beat without advancing the clock or pins."""
        beat = self._normalize_cycle_args(
            read=read,
            write=write,
            fence=fence,
            context=context,
            pf_clear=pf_clear,
            reset=reset,
        )
        handle = BeatHandle(uid=self._next_uid, beat=beat)
        self._next_uid += 1
        self._offered.append(handle)
        return handle

    def send_read(
        self,
        vpn: int,
        s2xlate: int = 0,
        *,
        context: Context | Mapping[str, int] | None = None,
    ) -> BeatHandle:
        """Offer one valid read request; acceptance starts only in accept()."""
        return self.send(
            read=ReadRequest(valid=1, vpn=vpn, s2xlate=s2xlate),
            context=context,
        )

    def send_write(
        self,
        write: WriteRequest | Mapping[str, int],
        *,
        read: ReadRequest | Mapping[str, int] | None = None,
        fence: FenceRequest | Mapping[str, int] | None = None,
        context: Context | Mapping[str, int] | None = None,
        pf_clear: int = 0,
    ) -> BeatHandle:
        """Offer one fill write beat combined with optional same-edge channels."""
        return self.send(
            read=read,
            write=write,
            fence=fence,
            context=context,
            pf_clear=pf_clear,
        )

    async def accept(self, handle: BeatHandle | None = None) -> BeatHandle:
        """Drive one offered beat at the next rising edge and sample outputs."""
        if not self._offered:
            raise RuntimeError("accept() requires an offered request; call send() first")
        if handle is None:
            handle = self._offered[0]
        if not isinstance(handle, BeatHandle):
            raise TypeError(f"handle must be BeatHandle, got {type(handle).__name__}")
        if handle not in self._offered:
            raise RuntimeError(
                f"accept(): handle {handle.uid} is not an offered request (state={handle.state})"
            )
        next_handle = self._offered[0]
        if next_handle is not handle:
            raise RuntimeError(
                f"accept(): handle {handle.uid} is not the oldest offered request "
                f"(next is {next_handle.uid})"
            )
        self._offered.pop(0)
        records = await self._run_payloads([handle.beat])
        record = records[0]
        handle.record = record
        handle.accepted_index = record.index
        channels = []
        if record.read.valid:
            channels.append("read")
        if record.write.get("valid", 0):
            channels.append("write")
        if record.fence.valid:
            channels.append("fence")
        if record.pf_clear:
            channels.append("pf_clear")
        if record.reset:
            channels.append("reset")
        handle.accepted_channels = tuple(channels)
        if record.read.valid:
            handle.response = record.response
            self._pending_responses.append(handle)
        handle.state = "accepted"
        self._accepted.append(handle)
        return handle

    async def wait_response(
        self, handle: BeatHandle | None = None, timeout_cycles: int = 0
    ) -> ResponseSnapshot:
        """Consume the fixed one-beat response of an accepted read handle.

        The contract has no response valid and no wait/backpressure, so the
        response is captured with acceptance; absence is reported as an error
        instead of advancing extra cycles to hide it.
        """
        if type(timeout_cycles) is not int or timeout_cycles < 0:
            raise ValueError(f"timeout_cycles must be a non-negative int: {timeout_cycles!r}")
        if handle is None:
            if not self._pending_responses:
                raise RuntimeError("wait_response(): no accepted read response is pending")
            handle = self._pending_responses[0]
        if not isinstance(handle, BeatHandle):
            raise TypeError(f"handle must be BeatHandle, got {type(handle).__name__}")
        if handle.state == "offered":
            raise RuntimeError(
                f"wait_response(): request {handle.uid} is offered but not accepted; "
                "call accept() first"
            )
        if handle.response is None:
            raise RuntimeError(
                f"wait_response(): request {handle.uid} accepted channels "
                f"{handle.accepted_channels} have no response channel"
            )
        if handle.response_consumed:
            raise RuntimeError(
                f"wait_response(): response for request {handle.uid} was already consumed"
            )
        handle.response_consumed = True
        if handle in self._pending_responses:
            self._pending_responses.remove(handle)
        return handle.response

    async def finish(self, *, check_output_widths: bool = True) -> dict[str, Any]:
        """End the transaction session after checking every obligation."""
        if self._offered:
            uids = [handle.uid for handle in self._offered]
            raise RuntimeError(
                f"finish(): {len(uids)} offered request(s) were never accepted: {uids}"
            )
        if self._pending_responses:
            uids = [handle.uid for handle in self._pending_responses]
            raise RuntimeError(
                f"finish(): {len(uids)} read response(s) were never consumed: {uids}"
            )
        widths = self.check_widths() if check_output_widths else dict(SPEC_OUTPUT_WIDTHS)
        for handle in self._accepted:
            if handle.state != "ended":
                handle.state = "ended"
                self._ended.append(handle)
        return {
            "accepted": len(self._accepted),
            "responses": sum(1 for handle in self._accepted if handle.response is not None),
            "ended": len(self._ended),
            "widths": widths,
        }

    def check_response(self, matrix_id: str, expected: Any, actual: Any) -> None:
        """Compare expected and observed values through the registered ut_check."""
        if self.check is None:
            raise RuntimeError("ut_check is not registered on this environment")
        self.check(matrix_id, expected=expected, actual=actual)

    def check_widths(self) -> dict[str, int]:
        """Verify observed output widths against the specification."""
        snap = self.read_resp.sample()
        observed = {name: snap[name].width for name in SPEC_OUTPUT_WIDTHS}
        expected = dict(SPEC_OUTPUT_WIDTHS)
        wrong = {k: (expected[k], observed[k]) for k in expected if expected[k] != observed[k]}
        if wrong:
            raise ValueError(f"output port width mismatch: {wrong}")
        return observed
