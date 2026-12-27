"""Native positive and negative controls for CDP port binding."""

import pytest

from suites.cache.l2.testbenches.cdp_prefetcher.env.bundle import CDPBundle, PortBindingError, PortClaimError


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_uses_current_native_export(cdp_prefetcher_native_dut, monkeypatch):
    """Check the real export, duplicate claim and shape diagnostics."""
    bundle = CDPBundle(cdp_prefetcher_native_dut)
    other = CDPBundle(cdp_prefetcher_native_dut)
    assert len(bundle.input_widths) == 115
    owner = bundle.claim()
    try:
        with pytest.raises(PortClaimError, match="already have a driver"):
            other.claim()
        with pytest.raises(PortClaimError, match="cannot write"):
            bundle.write(owner, {("control", "clock"): 1})
    finally:
        bundle.release(owner)
    other.release(other.claim())

    with monkeypatch.context() as patch:
        patch.delattr(cdp_prefetcher_native_dut, "io_tlbReq_req_bits_vaddr")
        with pytest.raises(PortBindingError, match="Missing native attribute: io_tlbReq_req_bits_vaddr"):
            CDPBundle(cdp_prefetcher_native_dut)
    with monkeypatch.context() as patch:
        patch.setitem(vars(cdp_prefetcher_native_dut), "io_tlbReq_req_bits_vaddr", cdp_prefetcher_native_dut.io_pftReq_bits_vaddr)
        with pytest.raises(PortBindingError, match="io_tlbReq_req_bits_vaddr.*width=44"):
            CDPBundle(cdp_prefetcher_native_dut)
    with monkeypatch.context() as patch:
        patch.setitem(vars(cdp_prefetcher_native_dut), "io_tlbReq_req_ready", cdp_prefetcher_native_dut.io_pftReq_valid)
        with pytest.raises(PortBindingError, match="io_tlbReq_req_ready: expected In/1 bits"):
            CDPBundle(cdp_prefetcher_native_dut)
