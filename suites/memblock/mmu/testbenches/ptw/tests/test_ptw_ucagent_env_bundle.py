"""Bundle binding, port metadata and single-owner checks for PTW."""

import pytest
from toffee import Bundle, Field

from suites.memblock.mmu.testbenches.ptw.env.ucagent import PtwEnv, PtwPortError, _owner_for_input, load_port_schema
from suites.memblock.mmu.testbenches.ptw.transactions import ENTRY_WIDTHS, H_RESP_WIDTHS, RESP_ENTRY_WIDTHS


def _pin_width(dut, name):
    return max(1, getattr(dut, name).W())


@pytest.mark.selftest
@pytest.mark.envcheck
def test_port_schema_covers_all_exported_pins(uca_ptw_native_dut):
    native_dut = uca_ptw_native_dut
    schema = load_port_schema(native_dut)
    assert len(schema) == 415
    assert schema["clock"]["direction"] == "input"
    assert schema["io_req_ready"]["direction"] == "output"
    assert schema["io_req_bits_req_info_vpn"]["width"] == 38
    assert schema["io_req_bits_stage1_entry_0_ppn"]["width"] == 41
    assert schema["io_req_bits_stage1_entry_0_ppn_low"]["width"] == 3
    assert schema["io_resp_bits_h_resp_entry_tag"]["width"] == 38


@pytest.mark.selftest
@pytest.mark.envcheck
def test_fixed_width_tables_match_actual_ports(uca_ptw_native_dut):
    """The two ``tag``/``ppn`` entries are independent interfaces, not one field."""
    native_dut = uca_ptw_native_dut
    for name, width in ENTRY_WIDTHS.items():
        assert _pin_width(native_dut, f"io_req_bits_stage1_entry_0_{name}") == width
    for name, width in RESP_ENTRY_WIDTHS.items():
        assert _pin_width(native_dut, f"io_resp_bits_resp_entry_0_{name}") == width
    for name, width in H_RESP_WIDTHS.items():
        if name in ("gpf", "gaf"):
            port = f"io_resp_bits_h_resp_{name}"
        else:
            port = f"io_resp_bits_h_resp_entry_{name}"
        assert _pin_width(native_dut, port) == width

    # Independent fields share names but belong to different contracts.
    assert ENTRY_WIDTHS["tag"] == 35 and H_RESP_WIDTHS["tag"] == 38
    assert ENTRY_WIDTHS["ppn"] == 41 and H_RESP_WIDTHS["ppn"] == 38
    assert _pin_width(native_dut, "io_req_bits_stage1_entry_0_tag") == 35
    assert _pin_width(native_dut, "io_resp_bits_resp_entry_0_tag") == 35
    assert _pin_width(native_dut, "io_resp_bits_h_resp_entry_tag") == 38
    assert _pin_width(native_dut, "io_req_bits_stage1_entry_0_ppn") == 41
    assert _pin_width(native_dut, "io_resp_bits_resp_entry_0_ppn") == 41
    assert _pin_width(native_dut, "io_resp_bits_h_resp_entry_ppn") == 38


@pytest.mark.selftest
@pytest.mark.envcheck
def test_binding_rejects_wrong_width(uca_ptw_native_dut):
    native_dut = uca_ptw_native_dut
    with pytest.raises(Exception):
        Bundle.bind(native_dut, {"vpn": Field("io_req_bits_req_info_vpn", width=39)})


@pytest.mark.selftest
@pytest.mark.envcheck
def test_input_ownership_is_total_and_rejects_unknown(uca_ptw_native_dut):
    native_dut = uca_ptw_native_dut
    schema = load_port_schema(native_dut)
    owners = {}
    for name, info in schema.items():
        if info["direction"] != "input":
            continue
        owner = _owner_for_input(name)
        assert name not in owners
        owners[name] = owner
    assert owners["clock"] == "backend"
    assert owners["io_req_valid"] == "req"
    assert owners["io_csr_satp_ppn"] == "control"
    assert owners["io_mem_req_ready"] == "mem"
    assert owners["io_resp_ready"] == "resp"
    with pytest.raises(PtwPortError):
        _owner_for_input("io_not_a_real_pin")


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_binds_real_ports_and_releases(uca_ptw_native_dut, uca_ptw_env):
    native_dut = uca_ptw_native_dut
    env = uca_ptw_env
    assert isinstance(env, PtwEnv)
    assert env.dut is native_dut
    assert env.outputs is not None
    await env.reset()
    assert env.check_sampled_widths() == {}
    assert len(env.sample_widths()) == 206
    assert env.output_value("io_req_ready") == 1
    assert env.output_value("io_resp_valid") == 0
    assert env.output_value("io_llptw_valid") == 0
    assert env.output_value("io_mem_req_valid") == 0
    assert env.output_value("io_hptw_req_valid") == 0
    assert env.output_value("io_bitmap_req_valid") == 0
    assert env.output_value("io_bitmap_resp_ready") == 0
