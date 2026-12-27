"""Isolated binding controls for the native RXDAT fixture."""

from suites.cache.l2.dut.rxdat import xsp

from .bundle import RxdatBundle


def claim_matches_export(bundle, native_dut, owner):
    """Check identity without returning native handles to the test."""
    ingress = bundle.claim_ingress(owner)
    return ingress["data"] is native_dut.io_out_bits_data


def bind_with_fault(native_dut, fault):
    """Perturb one attribute for binding only and restore it on every exit."""
    if fault not in ("missing", "alias", "width", "direction"):
        raise ValueError(f"Unknown binding fault {fault!r}")
    name = "io_out_bits_txnID"
    original = getattr(native_dut, name)
    try:
        if fault == "missing":
            delattr(native_dut, name)
        elif fault == "alias":
            object.__setattr__(native_dut, name, native_dut.io_out_valid)
        else:
            width, direction = (11, xsp.XData.In) if fault == "width" else (12, xsp.XData.Out)
            object.__setattr__(native_dut, name, xsp.XData(width, direction))
        bundle = RxdatBundle(native_dut)
        bundle.close()
    finally:
        object.__setattr__(native_dut, name, original)
