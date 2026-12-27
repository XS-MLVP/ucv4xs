"""Check the native port binding and input ownership."""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.grant_buffer.env.bundle import PORTS, GrantBufferBundle, validate_export

pytestmark = pytest.mark.selftest


def test_native_bundle_and_claim(grant_buffer_native_dut):
    bundle = GrantBufferBundle(grant_buffer_native_dut)
    assert bundle.read("d_ready") == 0
    assert bundle.read("d_valid") == 0
    assert bundle.read("reset") == 0

    driver = bundle.claim("tilelink", "d_ready")
    with pytest.raises(ValueError, match="input already claimed"):
        GrantBufferBundle(grant_buffer_native_dut).claim("tilelink", "d_ready")
    with pytest.raises(ValueError, match="cannot claim d_valid"):
        bundle.claim("tilelink", "d_valid")
    with pytest.raises(ValueError, match="does not belong"):
        driver.write({"d_ready": 1, "e_valid": 1})
    assert bundle.read("d_ready") == 0
    with pytest.raises(ValueError, match="does not fit 1 bits"):
        driver.write({"d_ready": 2})
    driver.write({"d_ready": 1})
    assert bundle.read("d_ready") == 1


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"name": "io_d_bits_missing"}, "missing=.*io_d_bits_missing"),
        ({"width": 7}, "io_d_bits_sink: expected 7 bits, got 8"),
        ({"owner": "tilelink"}, "io_d_bits_sink: expected input"),
        ({"name": "io_e_bits_sink"}, "duplicate physical pins"),
    ],
    ids=("missing-field", "width", "direction", "duplicate-alias"),
)
def test_native_export_rejects_mismatched_schema(grant_buffer_native_dut, change, message):
    schema = dict(PORTS, d_sink=replace(PORTS["d_sink"], **change))
    with pytest.raises(ValueError, match=message):
        validate_export(grant_buffer_native_dut.GetXPort(), schema)
