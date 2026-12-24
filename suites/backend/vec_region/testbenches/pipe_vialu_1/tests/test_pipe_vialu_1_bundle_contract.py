"""Bundle port-mapping and ownership self-checks (not DUT functional credit)."""

import pytest

from suites.backend.vec_region.testbenches.pipe_vialu_1.env import (
    BundleContractError,
    GROUP_SPECS,
    TRIMMED_FIELDS,
    IssuePipeEnv,
    _bind_bundles,
    _declare,
)
from suites.backend.vec_region.testbenches.shared.env.native import lazy_xspcomm as _ucv_load_xspcomm
xsp = _ucv_load_xspcomm('pipe_vialu_1')


def _port(width, direction):
    return xsp.XData(width, xsp.XData.In if direction == "input" else xsp.XData.Out)


class _FakeDut:
    """Minimal exported-port surface for negative contract tests."""

    def __init__(self, ports):
        for name, pin in ports.items():
            setattr(self, name, pin)


@pytest.mark.selftest
def test_real_dut_bundles_own_every_exported_port(pipe_vialu_1__env):
    env = pipe_vialu_1__env
    assert isinstance(env, IssuePipeEnv)
    exported = {
        name
        for name in dir(env.dut)
        if type(getattr(env.dut, name, None)).__name__ == "XData"
    }
    assert set(env.port_owners) == exported - {"clock"}
    assert len(env.port_owners) == len(set(env.port_owners))
    assert "dispatch" in env.bundles and "out_ex0" in env.bundles
    assert TRIMMED_FIELDS["psrc_high_bit"]["observed_width"] == 7
    assert TRIMMED_FIELDS["pdest_high_bit"]["observed_width"] == 7


@pytest.mark.selftest
def test_declare_rejects_duplicate_field():
    with pytest.raises(BundleContractError):
        _declare(
            "dup",
            "input",
            [("a", "in_a", 1), ("a", "in_b", 1)],
        )


@pytest.mark.selftest
def test_missing_port_is_reported():
    specs = {"g": _declare("g", "input", [("a", "in_missing", 1)])}
    with pytest.raises(BundleContractError, match="missing DUT port"):
        _bind_bundles(_FakeDut({"clock": _port(0, "input")}), group_specs=specs)


@pytest.mark.selftest
def test_direction_mismatch_is_reported():
    specs = {"g": _declare("g", "input", [("a", "in_a", 1)])}
    dut = _FakeDut({"clock": _port(0, "input"), "in_a": _port(0, "output")})
    with pytest.raises(BundleContractError, match="expects a input port"):
        _bind_bundles(dut, group_specs=specs)


@pytest.mark.selftest
def test_width_mismatch_is_reported():
    specs = {"g": _declare("g", "input", [("a", "in_a", 4)])}
    dut = _FakeDut({"clock": _port(0, "input"), "in_a": _port(0, "input")})
    with pytest.raises(BundleContractError, match="expects 4 bit"):
        _bind_bundles(dut, group_specs=specs)


@pytest.mark.selftest
def test_duplicate_claim_is_reported():
    specs = {
        "g1": _declare("g1", "input", [("a", "in_a", 1)]),
        "g2": _declare("g2", "input", [("b", "in_a", 1)]),
    }
    dut = _FakeDut({"clock": _port(0, "input"), "in_a": _port(0, "input")})
    with pytest.raises(BundleContractError, match="duplicate driver/claim conflict"):
        _bind_bundles(dut, group_specs=specs)


@pytest.mark.selftest
def test_unclassified_port_is_reported():
    specs = {"g": _declare("g", "input", [("a", "in_a", 1)])}
    dut = _FakeDut(
        {
            "clock": _port(0, "input"),
            "in_a": _port(0, "input"),
            "in_extra": _port(0, "input"),
        }
    )
    with pytest.raises(BundleContractError, match="no Bundle ownership classification"):
        _bind_bundles(dut, group_specs=specs)


@pytest.mark.selftest
def test_group_specs_are_consistent():
    seen = {}
    for group, specs in GROUP_SPECS.items():
        for field_name, spec in specs.items():
            assert spec.field == field_name
            assert spec.width >= 1
            assert spec.direction in {"input", "output"}
            assert spec.port not in seen, f"{spec.port} in {group} and {seen.get(spec.port)}"
            seen[spec.port] = group
