"""Bundle port-map and unique-ownership self-checks (stage 8.2).

These checks validate the declared Bundle view against the real exported DUT
ports: complete field coverage, directions, widths and unique channel claims.
They are component self-checks (selftest), not DUT functional verification.
"""

from types import SimpleNamespace

import pytest
from toffee import Bundle, Field

from env import (
    BUNDLE_PATH,
    CHANNELS,
    DECLARED_PORTS,
    DUT_BUNDLE_SCHEMA,
    BundlePortError,
    OwnershipConflict,
    PortOwnership,
    bind_dut_bundle,
    channel_signals,
    validate_dut_ports,
    verify_bundle,
)


@pytest.mark.selftest
def test_bundle_covers_real_dut_ports(native_dut):
    bundle = bind_dut_bundle(native_dut)
    leaves = list(bundle.leaves())
    assert len(CHANNELS) == 25
    assert len(DECLARED_PORTS) == 194
    assert len(leaves) == 194
    assert bundle.clock is native_dut.clock
    assert bundle.reset is native_dut.reset
    assert bundle.redirect.valid is native_dut.io_redirect_valid
    assert bundle.req_0.bits_vaddr is native_dut.io_req_0_bits_vaddr
    assert bundle.req_2.bits_gpaddr is native_dut.io_req_2_bits_gpaddr
    assert bundle.uncache_req.bits_data is native_dut.io_uncache_req_bits_data
    assert bundle.exception_info.bits_gpaddr is native_dut.io_exceptionInfo_bits_gpaddr
    assert len(channel_signals(bundle, "req_0")) == 32
    assert len(channel_signals(bundle, "bypass_2_s2resp")) == 4
    assert len(channel_signals(bundle, "clock")) == 1


@pytest.mark.selftest
def test_bundle_rejects_missing_extra_wrong_width_and_direction(native_dut):
    # A real DUT missing one declared exported port must be reported.
    attrs = dict(vars(native_dut))
    del attrs["io_rollback_valid"]
    with pytest.raises(BundlePortError, match="missing exported ports"):
        validate_dut_ports(SimpleNamespace(**attrs))

    # An extra exported port not in the Bundle map must be reported.
    attrs = dict(vars(native_dut))
    attrs["io_unexpected_extra_port"] = native_dut.clock
    with pytest.raises(BundlePortError, match="unmapped exported ports"):
        validate_dut_ports(SimpleNamespace(**attrs))

    class WrongWidth:
        def __init__(self, signal):
            self._signal = signal

        def W(self):
            return 5

        def IsOutIO(self):
            return self._signal.IsOutIO()

        def __getattr__(self, name):
            return getattr(self._signal, name)

    attrs = dict(vars(native_dut))
    attrs["io_redirect_valid"] = WrongWidth(native_dut.io_redirect_valid)
    with pytest.raises(BundlePortError, match="width expected 1, actual 5"):
        validate_dut_ports(SimpleNamespace(**attrs))

    class WrongDirection:
        def __init__(self, signal):
            self._signal = signal

        def W(self):
            return self._signal.W()

        def IsOutIO(self):
            return not self._signal.IsOutIO()

        def __getattr__(self, name):
            return getattr(self._signal, name)

    attrs = dict(vars(native_dut))
    attrs["io_redirect_valid"] = WrongDirection(native_dut.io_redirect_valid)
    with pytest.raises(BundlePortError, match="direction expected in, actual out"):
        validate_dut_ports(SimpleNamespace(**attrs))


@pytest.mark.selftest
def test_bundle_schema_width_check_and_drive_shape(native_dut):
    # A wrong declared width must be rejected by Toffee's Field width check.
    bad_schema = dict(DUT_BUNDLE_SCHEMA)
    bad_redirect = dict(bad_schema["redirect"])
    bad_redirect["valid"] = Field("io_redirect_valid", width=2)
    bad_schema["redirect"] = bad_redirect
    with pytest.raises(ValueError, match="width mismatch"):
        Bundle.bind(native_dut, bad_schema, path=BUNDLE_PATH)

    bundle = bind_dut_bundle(native_dut)
    # Missing or extra logical fields must fail before any pin write.
    with pytest.raises(ValueError, match="shape mismatch"):
        bundle.redirect.drive({"valid": 0})
    with pytest.raises(ValueError, match="shape mismatch"):
        bundle.redirect.drive(
            {
                "valid": 0,
                "bits_level": 0,
                "bits_robIdx_flag": 0,
                "bits_robIdx_value": 0,
                "bits_robIdx_isFormer": 0,
                "bogus": 0,
            }
        )
    # Driving an output channel must be rejected (direction ownership).
    with pytest.raises(ValueError, match="DUT output"):
        bundle.uncache_req.drive(
            {
                "valid": 0,
                "bits_robIdx_flag": 0,
                "bits_robIdx_value": 0,
                "bits_robIdx_isFormer": 0,
                "bits_cmd": 0,
                "bits_addr": 0,
                "bits_vaddr": 0,
                "bits_data": 0,
                "bits_mask": 0,
                "bits_id": 0,
                "bits_nc": 0,
                "bits_memBackTypeMM": 0,
            }
        )
    # A Bundle with missing leaves must fail verification.
    partial = Bundle({"clock": native_dut.clock}, path=BUNDLE_PATH)
    with pytest.raises(BundlePortError, match="missing Bundle leaves"):
        verify_bundle(partial)


@pytest.mark.selftest
def test_port_ownership_unique_claim():
    ownership = PortOwnership()
    spec = ownership.claim("ldu_driver", "req_0")
    assert spec.direction == "in"
    assert ownership.owner_of("req_0") == "ldu_driver"
    with pytest.raises(OwnershipConflict, match="already claimed"):
        ownership.claim("second_driver", "req_0")
    with pytest.raises(OwnershipConflict, match="owned by"):
        ownership.release("second_driver", "req_0")
    with pytest.raises(OwnershipConflict, match="unknown DUT channel"):
        ownership.claim("x", "no_such_channel")
    with pytest.raises(OwnershipConflict, match="unclaimed DUT channels"):
        ownership.validate_complete()
    ownership.release("ldu_driver", "req_0")
    assert ownership.owner_of("req_0") is None
    for name in CHANNELS:
        ownership.claim(f"owner:{name}", name)
    ownership.validate_complete()
