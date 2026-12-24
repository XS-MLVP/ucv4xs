"""Bundle port-mapping and ownership self-checks (not DUT functional credit)."""

import pytest

from suites.backend.vec_region.testbenches.iq_vialu.env.bundle import (
    BundleContractError,
    ClaimRegistry,
    IssueQueueVialuBundle,
    OwnershipError,
    PORT_FIELDS,
)


def _spec_by_source():
    return {field.source: field for field in PORT_FIELDS}


class _FakeSignal:
    def __init__(self, width, is_output):
        self._width = width
        self._is_output = is_output

    def IsOutIO(self):
        return self._is_output


class _FakeRoot:
    def __init__(self, flip_source=None):
        self._specs = _spec_by_source()
        self._flip_source = flip_source

    def __getattr__(self, name):
        spec = self._specs.get(name)
        if spec is None:
            raise AttributeError(name)
        is_output = spec.direction == "out"
        if name == self._flip_source:
            is_output = not is_output
        return _FakeSignal(spec.width, is_output)


@pytest.mark.selftest
def test_bundle_binds_real_ports_with_single_owner(iq_vialu__native_dut):
    native_dut = iq_vialu__native_dut
    bundle = IssueQueueVialuBundle.bind(native_dut)
    assert set(bundle.field_names()) == {field.name for field in PORT_FIELDS}
    assert len({field.source for field in PORT_FIELDS}) == len(PORT_FIELDS)
    owners = bundle.ownership_map()
    for field in PORT_FIELDS:
        assert owners[field.name] == field.owner
    snapshot = bundle.sample()
    assert len(snapshot) == len(PORT_FIELDS)
    assert set(bundle.direction_map().values()) == {"in", "out"}


@pytest.mark.selftest
def test_bundle_rejects_missing_port():
    with pytest.raises(BundleContractError):
        IssueQueueVialuBundle.bind(object())


@pytest.mark.selftest
def test_bundle_rejects_direction_mismatch():
    root = _FakeRoot(flip_source="in_enq_0_valid")
    with pytest.raises(BundleContractError):
        IssueQueueVialuBundle.bind(root)


@pytest.mark.selftest
def test_claim_registry_rejects_conflict_and_output_claim():
    registry = ClaimRegistry()
    registry.claim("enq_driver", ["enq0_valid"])
    with pytest.raises(OwnershipError):
        registry.claim("other_driver", ["enq0_valid"])
    with pytest.raises(OwnershipError):
        registry.claim("enq_driver", ["deq_valid"])
    with pytest.raises(OwnershipError):
        registry.claim("enq_driver", ["no_such_field"])
    registry.release("enq_driver")
    assert registry.owner_of("enq0_valid") is None
