"""Port bundle design for PTWFilterEntry_2.

The widths and directions below come from the independent port table in
``PTWFilterEntry_2/component_spec.md`` and were cross-checked against the real
RTL declarations in ``PTWFilterEntry_2/rtl/PTWFilterEntry_2.sv`` and the
generated wrapper ``ut_project/dut/PTWFilterEntry_2/__init__.py``.

Ownership:
  * ``clock`` is owned by the single ``Execution`` / ``XCommClockBackend``.
  * Every other input pin is driven only through the input bundle owned by the
    environment (single driver; tests use the environment transaction API).
  * Every output pin is read only through the output bundle snapshots; no
    test or driver writes an output pin.

Missing fields fail at construction because every schema entry is a ``Field``
with an explicit width.  ``Bundle.drive`` validates the complete field set, so
an omitted input cannot silently default to zero.
"""

from toffee import Bundle, Field


INPUT_PORTS = {
    "reset": ("reset", 1),
    "csr_satp_asid": ("io_csr_satp_asid", 16),
    "csr_vsatp_asid": ("io_csr_vsatp_asid", 16),
    "csr_hgatp_vmid": ("io_csr_hgatp_vmid", 16),
    "req0_valid": ("io_tlb_req_0_valid", 1),
    "req0_vpn": ("io_tlb_req_0_bits_vpn", 38),
    "req0_s2xlate": ("io_tlb_req_0_bits_s2xlate", 2),
    "req0_getGpa": ("io_tlb_req_0_bits_getGpa", 1),
    "req0_fromHwPrefetch": ("io_tlb_req_0_bits_fromHwPrefetch", 1),
    "req1_valid": ("io_tlb_req_1_valid", 1),
    "req1_vpn": ("io_tlb_req_1_bits_vpn", 38),
    "req1_s2xlate": ("io_tlb_req_1_bits_s2xlate", 2),
    "req1_getGpa": ("io_tlb_req_1_bits_getGpa", 1),
    "req1_fromHwPrefetch": ("io_tlb_req_1_bits_fromHwPrefetch", 1),
    "ptw_req_0_ready": ("io_ptw_req_0_ready", 1),
    "resp_valid": ("io_ptw_resp_valid", 1),
    "resp_s2xlate": ("io_ptw_resp_bits_s2xlate", 2),
    "resp_s1_entry_tag": ("io_ptw_resp_bits_s1_entry_tag", 35),
    "resp_s1_entry_asid": ("io_ptw_resp_bits_s1_entry_asid", 16),
    "resp_s1_entry_vmid": ("io_ptw_resp_bits_s1_entry_vmid", 14),
    "resp_s1_entry_n": ("io_ptw_resp_bits_s1_entry_n", 1),
    "resp_s1_entry_perm_g": ("io_ptw_resp_bits_s1_entry_perm_g", 1),
    "resp_s1_entry_level": ("io_ptw_resp_bits_s1_entry_level", 2),
    "resp_s1_addr_low": ("io_ptw_resp_bits_s1_addr_low", 3),
    "resp_s1_valididx_0": ("io_ptw_resp_bits_s1_valididx_0", 1),
    "resp_s1_valididx_1": ("io_ptw_resp_bits_s1_valididx_1", 1),
    "resp_s1_valididx_2": ("io_ptw_resp_bits_s1_valididx_2", 1),
    "resp_s1_valididx_3": ("io_ptw_resp_bits_s1_valididx_3", 1),
    "resp_s1_valididx_4": ("io_ptw_resp_bits_s1_valididx_4", 1),
    "resp_s1_valididx_5": ("io_ptw_resp_bits_s1_valididx_5", 1),
    "resp_s1_valididx_6": ("io_ptw_resp_bits_s1_valididx_6", 1),
    "resp_s1_valididx_7": ("io_ptw_resp_bits_s1_valididx_7", 1),
    "resp_s2_entry_tag": ("io_ptw_resp_bits_s2_entry_tag", 38),
    "resp_s2_entry_vmid": ("io_ptw_resp_bits_s2_entry_vmid", 14),
    "resp_s2_entry_n": ("io_ptw_resp_bits_s2_entry_n", 1),
    "resp_s2_entry_level": ("io_ptw_resp_bits_s2_entry_level", 2),
    "flush": ("io_flush", 1),
}

OUTPUT_PORTS = {
    "ptw_req_0_valid": ("io_ptw_req_0_valid", 1),
    "ptw_req_0_vpn": ("io_ptw_req_0_bits_vpn", 38),
    "ptw_req_0_s2xlate": ("io_ptw_req_0_bits_s2xlate", 2),
    "refill": ("io_refill", 1),
    "getGpa": ("io_getGpa", 1),
    "fromHwPrefetch": ("io_fromHwPrefetch", 1),
}


IDLE_INPUTS = {
    "reset": 0,
    "csr_satp_asid": 0,
    "csr_vsatp_asid": 0,
    "csr_hgatp_vmid": 0,
    "req0_valid": 0,
    "req0_vpn": 0,
    "req0_s2xlate": 0,
    "req0_getGpa": 0,
    "req0_fromHwPrefetch": 0,
    "req1_valid": 0,
    "req1_vpn": 0,
    "req1_s2xlate": 0,
    "req1_getGpa": 0,
    "req1_fromHwPrefetch": 0,
    "ptw_req_0_ready": 0,
    "resp_valid": 0,
    "resp_s2xlate": 0,
    "resp_s1_entry_tag": 0,
    "resp_s1_entry_asid": 0,
    "resp_s1_entry_vmid": 0,
    "resp_s1_entry_n": 0,
    "resp_s1_entry_perm_g": 0,
    "resp_s1_entry_level": 0,
    "resp_s1_addr_low": 0,
    "resp_s1_valididx_0": 0,
    "resp_s1_valididx_1": 0,
    "resp_s1_valididx_2": 0,
    "resp_s1_valididx_3": 0,
    "resp_s1_valididx_4": 0,
    "resp_s1_valididx_5": 0,
    "resp_s1_valididx_6": 0,
    "resp_s1_valididx_7": 0,
    "resp_s2_entry_tag": 0,
    "resp_s2_entry_vmid": 0,
    "resp_s2_entry_n": 0,
    "resp_s2_entry_level": 0,
    "flush": 0,
}


def _schema(port_spec):
    return {name: Field(port, width=width) for name, (port, width) in port_spec.items()}


def bind_inputs(dut):
    """Bind every DUT input pin (except the clock) with its spec width."""
    return Bundle.bind(dut, _schema(INPUT_PORTS))


def bind_outputs(dut):
    """Bind every DUT output pin with its spec width."""
    return Bundle.bind(dut, _schema(OUTPUT_PORTS))


def make_input_value(**overrides):
    """Build a complete input payload; unknown names are rejected."""
    values = dict(IDLE_INPUTS)
    for name, value in overrides.items():
        if name not in values:
            raise KeyError(f"unknown input field: {name}")
        values[name] = value
    return values


def set_valididx(payload, value):
    """Expand the 8-bit ``s1_valididx`` payload onto the eight real pins."""
    if type(value) is not int or not 0 <= value < (1 << 8):
        raise ValueError(f"invalid resp_s1 valididx: {value!r}")
    for bit in range(8):
        payload[f"resp_s1_valididx_{bit}"] = (value >> bit) & 1
    return payload
