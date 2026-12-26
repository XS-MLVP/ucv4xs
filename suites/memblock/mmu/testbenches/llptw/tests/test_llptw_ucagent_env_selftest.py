"""Environment self-checks with independent known answers (not DUT credit)."""

import pytest
from toffee import ScoreboardMismatch

import suites.memblock.mmu.testbenches.llptw.env.ucagent as env_module
from suites.memblock.mmu.testbenches.llptw import coverage as cov
from suites.memblock.mmu.testbenches.llptw.env.ucagent import (
    EntryRequest,
    LLPTWPorts,
    SPEC_PORT_WIDTHS,
    compare_result_fields,
    direct_pmp_addr,
    extract_pte,
    masked_result_fields,
)


class _Word:
    """Immutable LogicValue-like snapshot leaf for controlled samples."""

    __slots__ = ("value", "width", "x_mask")

    def __init__(self, value: int, width: int):
        self.width = int(width)
        self.x_mask = 0
        self.value = int(value) & ((1 << self.width) - 1) if self.width > 0 else 0

    def as_int(self) -> int:
        if self.x_mask:
            raise ValueError("unknown bits are present")
        return self.value


VPN = 0x1A5
CFS = (1, 0, 1, 0, 0, 0, 0, 0)

# Hand-derived from component_spec P-SLOT/P-MEM/P-BIT: one direct read on slot 2,
# pmp0 ok, bitmap disabled -> ptes cleared, cfs from entry, af=0.
EXPECTED_DIRECT = {
    "io_out_bits_id": 2,
    "io_out_bits_req_info_vpn": VPN,
    "io_out_bits_req_info_s2xlate": 1,
    "io_out_bits_req_info_source": 0,
    "io_out_bits_af": 0,
    "io_out_bits_bitmapCheck_jmp_bitmap_check": 0,
    **{f"io_out_bits_bitmapCheck_ptes_{i}": 0 for i in range(8)},
    **{f"io_out_bits_bitmapCheck_cfs_{i}": CFS[i] for i in range(8)},
}


def _snapshot(expected, *, overrides=None, widths=None):
    widths = widths or {}
    snap = {}
    for name, value in expected.items():
        snap[name] = _Word(value, widths.get(name, SPEC_PORT_WIDTHS[name]))
    # Inferred fields (FC-RTL-FIELDS) are not part of the confirmed expected set.
    snap["io_out_bits_h_resp_entry_ppn"] = _Word(0xABCDE, 38)
    snap["io_out_bits_first_s2xlate_fault"] = _Word(1, 1)
    if overrides:
        snap.update(overrides)
    return snap


def _check_via_ut(ut_check):
    return lambda cid, exp, act: ut_check(cid, expected=exp, actual=act)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_selftest_result_comparator_positive(ut_check):
    snapshot = _snapshot(EXPECTED_DIRECT)
    missing = compare_result_fields(
        _check_via_ut(ut_check), "M-SLOT-RESULT", EXPECTED_DIRECT, snapshot
    )
    assert missing == {}


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.parametrize(
    "field,new_value",
    [
        ("io_out_bits_af", 1),
        ("io_out_bits_id", 3),
        ("io_out_bits_req_info_vpn", VPN ^ 0x1),
        ("io_out_bits_bitmapCheck_cfs_1", 1),
    ],
    ids=["af", "id-identity", "vpn-low-bit", "cfs"],
)
def test_selftest_result_comparator_single_deviation(ut_check, field, new_value):
    snapshot = _snapshot(EXPECTED_DIRECT, overrides={field: _Word(new_value, SPEC_PORT_WIDTHS[field])})
    with pytest.raises(ScoreboardMismatch, match="M-SLOT-RESULT") as excinfo:
        compare_result_fields(_check_via_ut(ut_check), "M-SLOT-RESULT", EXPECTED_DIRECT, snapshot)
    assert field in str(excinfo.value)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_selftest_unconfirmed_fields_do_not_overconstrain(ut_check):
    snapshot = _snapshot(
        EXPECTED_DIRECT,
        overrides={
            "io_out_bits_h_resp_entry_ppn": _Word(0x12345, 38),
            "io_out_bits_first_s2xlate_fault": _Word(0, 1),
        },
    )
    missing = compare_result_fields(
        _check_via_ut(ut_check), "M-SLOT-RESULT", EXPECTED_DIRECT, snapshot
    )
    assert missing == {}


@pytest.mark.selftest
@pytest.mark.envcheck
def test_selftest_width_crop_and_restore_control(ut_check):
    check = _check_via_ut(ut_check)
    # Legal control at full specification width.
    full = _snapshot(EXPECTED_DIRECT)
    assert compare_result_fields(check, "M-SLOT-RESULT", EXPECTED_DIRECT, full) == {}

    # Controlled cropped output: readable bits still match, missing bits reported.
    cropped = _snapshot(
        EXPECTED_DIRECT,
        overrides={"io_out_bits_req_info_vpn": _Word(VPN, 20)},
    )
    missing = compare_result_fields(check, "M-SLOT-RESULT", EXPECTED_DIRECT, cropped)
    assert missing == {"io_out_bits_req_info_vpn": (20, 38)}

    # Same path accepts a restored-width snapshot with the correct high bit.
    restored = _snapshot(EXPECTED_DIRECT)
    assert compare_result_fields(check, "M-SLOT-RESULT", EXPECTED_DIRECT, restored) == {}

    # Flip only a restored high bit: same comparison path must fail at the field.
    flipped = _snapshot(
        EXPECTED_DIRECT,
        overrides={"io_out_bits_req_info_vpn": _Word(VPN | (1 << 30), 38)},
    )
    with pytest.raises(ScoreboardMismatch, match="M-SLOT-RESULT") as excinfo:
        compare_result_fields(check, "M-SLOT-RESULT", EXPECTED_DIRECT, flipped)
    assert "io_out_bits_req_info_vpn" in str(excinfo.value)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_selftest_masked_fields_projection():
    expected = {"io_out_bits_req_info_vpn": VPN}
    cropped = {"io_out_bits_req_info_vpn": _Word(VPN, 20)}
    exp, obs, missing = masked_result_fields(expected, cropped)
    assert exp == obs == {"io_out_bits_req_info_vpn": VPN}
    assert missing == {"io_out_bits_req_info_vpn": (20, 38)}


@pytest.mark.selftest
@pytest.mark.envcheck
def test_selftest_independent_algorithms():
    assert direct_pmp_addr(EntryRequest(vpn=0x100, ppn=0x2000)) == 0x2000800
    # PPN bits above 35 and VPN bits above 8 do not enter the 48-bit address.
    assert direct_pmp_addr(EntryRequest(vpn=0x400000100, ppn=0x10000002000)) == 0x2000800
    value = 0
    for index in range(8):
        value |= (0xA000 + index) << (64 * index)
    assert [extract_pte(value, index) for index in range(8)] == [0xA000 + i for i in range(8)]


@pytest.mark.selftest
@pytest.mark.envcheck
def test_selftest_entry_request_validation():
    EntryRequest(vpn=(1 << 38) - 1, s2xlate=3, source=3, ppn=(1 << 44) - 1).validate()
    with pytest.raises(ValueError):
        EntryRequest(vpn=1 << 38).validate()
    with pytest.raises(ValueError):
        EntryRequest(vpn=0, ppn=1 << 44).validate()
    with pytest.raises(ValueError):
        EntryRequest(vpn=0, cfs=(2,) + (0,) * 7).validate()
    with pytest.raises(ValueError):
        EntryRequest(vpn=0, ptes=(0,) * 7).validate()


@pytest.mark.selftest
@pytest.mark.envcheck
def test_selftest_coverage_model_local():
    report = cov.run_coverage_selftest()
    assert report["points"][0]["counts"].get("alpha") == 1
    assert report["points"][0]["counts"].get("beta") == 1


@pytest.mark.selftest
@pytest.mark.envcheck
def test_selftest_binding_and_ownership(uca_llptw_native_dut):
    native_dut = uca_llptw_native_dut
    ports = LLPTWPorts(native_dut)
    assert len(ports.catalog) == 159
    assert len(ports.input_names) == 86
    assert len(ports.output_names) == 73
    with pytest.raises(PermissionError):
        ports.drive_channel("backend_clock", clock=1)
    with pytest.raises(KeyError):
        ports.drive_channel("entry", io_in_unknown=1)
    with pytest.raises(ValueError):
        ports.drive_channel("entry", io_in_bits_req_info_vpn=1 << 38)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_selftest_real_dut_direct_read(uca_llptw_env):
    env = uca_llptw_env
    await env.reset()
    request = EntryRequest(
        vpn=VPN,
        s2xlate=1,
        source=0,
        ppn=0x2000,
        cfs=CFS,
    )
    accepted = await env.submit_entry(request, timeout_cycles=20)
    assert accepted["slot"] == 0
    result = await env.receive_result(timeout_cycles=30)
    assert result["slot"] == 0
    assert result["expected"]["io_out_bits_req_info_vpn"] == VPN
    assert result["expected"]["io_out_bits_af"] == 0
    summary = await env.finish(timeout_cycles=20)
    assert summary["outstanding_slots"] == []
    assert env.coverage_errors == []


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_selftest_real_dut_pmp_fault(uca_llptw_env):
    env = uca_llptw_env
    await env.reset()
    env.pmp0_policy = lambda addr: (0, 1)
    accepted = await env.submit_entry(
        EntryRequest(vpn=0x180, s2xlate=0, source=0, ppn=0x3000), timeout_cycles=20
    )
    assert accepted["slot"] == 0
    result = await env.receive_result(timeout_cycles=30)
    assert result["expected"]["io_out_bits_af"] == 1
    assert env.mem_req_records == []
    summary = await env.finish(timeout_cycles=20)
    assert summary["outstanding_slots"] == []


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_selftest_finish_rejects_outstanding_obligation(uca_llptw_env):
    env = uca_llptw_env
    await env.reset()
    env.auto_mem = False
    await env.submit_entry(
        EntryRequest(vpn=0x100, s2xlate=0, source=0, ppn=0x2000), timeout_cycles=20
    )
    with pytest.raises(ScoreboardMismatch, match="M-SLOT-RESULT"):
        await env.finish(timeout_cycles=6)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_selftest_coverage_failure_does_not_block_compare(uca_llptw_env, monkeypatch):
    env = uca_llptw_env
    def boom(**kwargs):
        raise RuntimeError("classifier failure")

    monkeypatch.setattr(env_module.cov, "sample_slot_event", boom)
    await env.reset()
    await env.submit_entry(
        EntryRequest(vpn=0x100, s2xlate=0, source=0, ppn=0x2000), timeout_cycles=20
    )
    result = await env.receive_result(timeout_cycles=30)
    assert result["slot"] == 0
    assert any("classifier failure" in item for item in env.coverage_errors)
    summary = await env.finish(timeout_cycles=20)
    assert summary["outstanding_slots"] == []
