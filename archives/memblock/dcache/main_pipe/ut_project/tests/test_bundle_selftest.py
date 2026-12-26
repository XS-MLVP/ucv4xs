"""Selftests for the checked MainPipe Bundle port layer (stage 8.2)."""

import pytest

from env import (
    BundleBindingError,
    MainPipeBundle,
    OBSERVATION_GAPS,
    PORT_SPECS,
    PortClaimError,
    PortSpec,
    ROLE_PORTS,
)
from toffee.signals import signal_width


def test_bundle_maps_all_exported_ports(mainpipe_bundle):
    assert len(PORT_SPECS) == 1157
    assert len(mainpipe_bundle.path_to_raw) == 1157
    assert len(mainpipe_bundle.raw_to_path) == 1157
    assert signal_width(mainpipe_bundle.store_req.bits.addr) == 48
    assert signal_width(mainpipe_bundle.store_req.bits.data) == 512
    assert signal_width(mainpipe_bundle.store_req.bits.mask) == 64
    assert signal_width(mainpipe_bundle.data_write.bits.wmask) == 32
    assert len(mainpipe_bundle.data_write.bits.data) == 32
    assert signal_width(mainpipe_bundle.atomic_resp.bits.data) == 128
    assert signal_width(mainpipe_bundle.probe_req.bits.id) == 6
    assert signal_width(mainpipe_bundle.probe_resp.bits.id) == 3
    assert len(mainpipe_bundle.status_dup) == 72
    assert len(mainpipe_bundle.data_write_dup) == 32
    assert len(mainpipe_bundle.data_resp) == 32
    assert len(mainpipe_bundle.data_ecc) == 32
    assert len(mainpipe_bundle.extra_meta_resp) == 4
    assert len(mainpipe_bundle.tag_resp) == 4
    assert len(mainpipe_bundle.perf) == 6
    assert signal_width(mainpipe_bundle.data_write.bits.data[0]) == 16
    assert signal_width(mainpipe_bundle.status_dup[71].s3.bits.set) == 8


def test_bundle_preserves_observation_gaps(mainpipe_bundle):
    assert "miss" not in mainpipe_bundle.store_hit_resp.fields
    assert "report_to_beu" not in mainpipe_bundle.error.bits.fields
    assert "coh_state" not in mainpipe_bundle.probe_resp.bits.fields
    assert "data" not in mainpipe_bundle.probe_resp.bits.fields
    assert signal_width(mainpipe_bundle.store_req.bits.mask) == 64
    assert signal_width(mainpipe_bundle.data_write.bits.wmask) == 32
    assert signal_width(mainpipe_bundle.data_readline.bits.rmask) == 32
    assert signal_width(mainpipe_bundle.atomic_resp.bits.data) == 128
    assert {
        "store_mask_64_to_wmask_rmask_32",
        "atomic_resp_16b_window",
        "probe_resp_id_truncation",
        "probe_resp_missing_coh_data",
        "store_hit_resp_missing_miss",
        "error_missing_report_to_beu",
        "refill_mshr_gating",
        "prefetch_stat_semantics",
        "duplicated_observation_ports",
    } <= set(OBSERVATION_GAPS)


def test_bundle_rejects_missing_declared_port(native_dut):
    specs = dict(PORT_SPECS)
    specs["io_not_in_dut"] = PortSpec("io_not_in_dut", 1, "in")
    with pytest.raises(BundleBindingError, match="missing declared DUT ports"):
        MainPipeBundle.bind(native_dut, specs=specs)


def test_bundle_rejects_unexpected_exported_port(native_dut):
    specs = dict(PORT_SPECS)
    specs.pop("io_store_req_valid")
    with pytest.raises(BundleBindingError, match="unexpected exported DUT ports"):
        MainPipeBundle.bind(native_dut, specs=specs)


def test_bundle_rejects_width_mismatch(native_dut):
    specs = dict(PORT_SPECS)
    old = specs["io_store_req_bits_addr"]
    specs["io_store_req_bits_addr"] = PortSpec(old.name, old.width + 1, old.direction)
    with pytest.raises(BundleBindingError, match="width expected=49 actual=48"):
        MainPipeBundle.bind(native_dut, specs=specs)


def test_bundle_rejects_direction_mismatch(native_dut):
    specs = dict(PORT_SPECS)
    old = specs["io_store_req_valid"]
    specs["io_store_req_valid"] = PortSpec(old.name, old.width, "out")
    with pytest.raises(BundleBindingError, match="direction expected=out actual=in"):
        MainPipeBundle.bind(native_dut, specs=specs)


def test_bundle_claim_conflict_and_output_rejection(mainpipe_bundle):
    claimed = mainpipe_bundle.claim("sbuffer", "store_req")
    assert "io_store_req_valid" in claimed
    assert "io_store_req_ready" not in claimed
    assert mainpipe_bundle.claim("sbuffer", "store_req") == ()
    with pytest.raises(PortClaimError, match="port claim conflict"):
        mainpipe_bundle.claim("lsu", "store_req.bits.addr")
    with pytest.raises(PortClaimError, match="cannot claim DUT output pin"):
        mainpipe_bundle.claim("sbuffer", "io_store_req_ready")
    with pytest.raises(PortClaimError, match="no claimable input pins"):
        mainpipe_bundle.claim("sbuffer", "probe_resp")
    assert mainpipe_bundle.owner_of("store_req.bits.addr") == "sbuffer"


def test_bundle_drive_requires_claim_and_complete_shape(mainpipe_bundle):
    mainpipe_bundle.claim("sbuffer", "store_req")
    before = int(mainpipe_bundle.store_req.bits.addr.U())
    with pytest.raises(ValueError, match="shape mismatch"):
        mainpipe_bundle.drive("sbuffer", "store_req.bits", {"addr": 0x1234})
    assert int(mainpipe_bundle.store_req.bits.addr.U()) == before
    with pytest.raises(PortClaimError, match="claimed by 'sbuffer'"):
        mainpipe_bundle.drive("lsu", "store_req.valid", 1)
    mainpipe_bundle.drive("sbuffer", "store_req.valid", 1)
    assert int(mainpipe_bundle.store_req.valid.U()) == 1
    with pytest.raises(PortClaimError, match="cannot drive DUT output pin"):
        mainpipe_bundle.drive("sbuffer", "store_req.ready", 1)


def test_bundle_role_port_table_covers_inputs(mainpipe_bundle):
    all_role_inputs = [raw for names in ROLE_PORTS.values() for raw in names]
    assert len(all_role_inputs) == len(set(all_role_inputs))
    assert set(all_role_inputs) == {
        raw for raw, spec in PORT_SPECS.items() if spec.direction == "in"
    }
    for role, names in ROLE_PORTS.items():
        claimed = mainpipe_bundle.claim(role, *names)
        assert set(claimed) == set(names)
