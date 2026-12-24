"""Self-checks for the real IssueQueueVstd Toffee Bundle.

These checks confirm that the bundle binds the complete frozen export through
Toffee with one owner per pin, and that missing pins, extra pins, direction
mismatches, width mismatches and duplicate claims fail at the bundle boundary.
They do not exercise any DUT transaction.
"""

import pytest

from toffee import Bundle

from suites.backend.vec_region.testbenches.iq_vstd.env import bundle as env_bundle
from suites.backend.vec_region.testbenches.iq_vstd.env.bundle import BundleError, IssueQueueVstdBundle, build_bundle


class _FakePin:
    def __init__(self, direction, width):
        self.mIOType = direction
        self.mWidth = width
        self.value = 0

    def BindNativeData(self, handle):
        return None

    def IsInIO(self):
        return self.mIOType == "in"

    def IsOutIO(self):
        return self.mIOType == "out"

    def W(self):
        return self.mWidth


class _FakePort:
    def __init__(self, pins):
        self._pins = pins

    def GetKeys(self):
        return list(self._pins)


class _FakeDUT:
    def __init__(self, pins):
        object.__setattr__(self, "_port", _FakePort(pins))
        for name, pin in pins.items():
            object.__setattr__(self, name, pin)

    def GetXPort(self):
        return self._port


def _fake_pins(specs):
    return {
        pin: _FakePin(direction, width)
        for _, _, pin, direction, width in specs
    }


@pytest.mark.envcheck
def test_bundle_binds_complete_export(iq_vstd__dut):
    dut = iq_vstd__dut
    bundle = build_bundle(dut)
    assert isinstance(bundle, Bundle)
    assert isinstance(bundle, IssueQueueVstdBundle)
    assert len(bundle.claimed_pins()) == 126
    assert len(bundle.ownership()) == 126
    for channel in ("clock", "flush", "resp", "enq0", "enq1", "issue", "capacity"):
        assert channel in bundle
    assert bundle.field("issue", "valid") is bundle["issue"]["valid"]
    assert set(bundle.snapshot("capacity")) == {"canAccept"}
    assert set(bundle.snapshot("enq0")) >= {"valid", "fuType", "robIdx_value"}


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_rejects_missing_field():
    specs = env_bundle._field_specs()
    pins = _fake_pins(specs)
    pins.pop(specs[0][2])
    with pytest.raises(BundleError, match="missing exported"):
        IssueQueueVstdBundle(_FakeDUT(pins))


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_rejects_unexpected_pin():
    specs = env_bundle._field_specs()
    pins = _fake_pins(specs)
    pins["in_unexpected_pin"] = _FakePin("in", 1)
    with pytest.raises(BundleError, match="unclaimed/extra"):
        IssueQueueVstdBundle(_FakeDUT(pins))


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_rejects_direction_mismatch():
    specs = env_bundle._field_specs()
    pins = _fake_pins(specs)
    _, _, pin, direction, width = specs[0]
    pins[pin] = _FakePin("out" if direction == "in" else "in", width)
    with pytest.raises(BundleError, match="direction mismatch"):
        IssueQueueVstdBundle(_FakeDUT(pins))


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_rejects_width_mismatch():
    specs = env_bundle._field_specs()
    pins = _fake_pins(specs)
    _, _, pin, direction, width = specs[0]
    pins[pin] = _FakePin(direction, width + 1)
    with pytest.raises(ValueError, match="width mismatch"):
        IssueQueueVstdBundle(_FakeDUT(pins))


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_rejects_duplicate_claim(monkeypatch):
    specs = env_bundle._field_specs()
    monkeypatch.setattr(env_bundle, "_field_specs", lambda: specs + [specs[0]])
    pins = _fake_pins(specs)
    with pytest.raises(BundleError, match="claim conflict"):
        IssueQueueVstdBundle(_FakeDUT(pins))
