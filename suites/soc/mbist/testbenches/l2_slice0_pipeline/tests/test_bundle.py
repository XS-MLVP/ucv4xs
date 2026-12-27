"""Check the binding against the actual generated Verilator interface."""

import pytest


@pytest.mark.selftest
@pytest.mark.envcheck
def test_native_bundle_ownership(l2_slice0_pipeline_native_dut):
    from suites.soc.mbist.testbenches.l2_slice0_pipeline.env import ClaimError, L2SliceBundle
    from suites.soc.mbist.testbenches.l2_slice0_pipeline.env.bundle import DRIVE_PINS, OBSERVE_PINS, PORTS

    assert len(PORTS) == 35
    assert len(DRIVE_PINS) == 14
    assert len(OBSERVE_PINS) == 20

    bundle = L2SliceBundle(l2_slice0_pipeline_native_dut)
    second = L2SliceBundle(l2_slice0_pipeline_native_dut)
    try:
        snapshot = bundle.snapshot()
        assert len(snapshot) == 35
        assert set(snapshot) == DRIVE_PINS | OBSERVE_PINS | {"clock"}

        bundle.claim("clock-backend", ("clock",))
        bundle.claim("level-driver", DRIVE_PINS)
        with pytest.raises(ClaimError, match="already claimed.*mbist_req"):
            second.claim("other-driver", ("mbist_req",))
        with pytest.raises(ClaimError, match="outside ownership.*clock"):
            second.claim("other-driver", ("clock",))
        with pytest.raises(ClaimError, match="outside ownership.*mbist_ack"):
            second.claim("other-driver", ("mbist_ack",))
        with pytest.raises(ClaimError, match="empty or duplicate input claim"):
            bundle.claim("other-driver", ("mbist_req", "mbist_req"))
    finally:
        second.release()
        bundle.release()

    try:
        second.claim("other-driver", ("mbist_req",))
    finally:
        second.release()


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.parametrize(
    "port,replacement,error",
    [
        ("mbist_req", None, "missing=.*mbist_req"),
        ("mbist_req", "mbist_ack", "mbist_req: expected input"),
        ("mbist_array", "mbist_be", "mbist_array: expected input.*width=8"),
    ],
)
def test_bundle_rejects_broken_native_view(l2_slice0_pipeline_native_dut, port, replacement, error):
    from types import SimpleNamespace

    from suites.soc.mbist.testbenches.l2_slice0_pipeline.env import BindingError, L2SliceBundle

    native = l2_slice0_pipeline_native_dut.GetXPort()
    view = SimpleNamespace(
        GetKeys=lambda: [
            name for name in native.GetKeys() if replacement or name != port
        ],
        Get=lambda name: native.Get(
            replacement if name == port and replacement else name
        ),
    )
    with pytest.raises(BindingError, match=error):
        L2SliceBundle(SimpleNamespace(GetXPort=lambda: view))
