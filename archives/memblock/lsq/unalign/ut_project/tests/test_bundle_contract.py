"""Self-checks for the real-port Toffee Bundle contract and ownership."""

from __future__ import annotations

from collections import defaultdict

import pytest

from toffee import Bundle, Field

from env.bundle import (
    BUNDLE_SCHEMA,
    LEAF_SPECS,
    BundleContractError,
    PortClaimRegistry,
    PortOwnershipError,
    bind_unalignqueue_bundle,
    validate_bundle_contract,
)


class _PortProxy:
    """Expose the real DUT ports with one explicit contract violation."""

    def __init__(self, dut, *, hide=(), override=None):
        self._dut = dut
        self._hide = set(hide)
        self._override = dict(override or {})

    def __dir__(self):
        return sorted(set(dir(self._dut)) - self._hide)

    def __getattr__(self, name):
        if name in self._hide:
            raise AttributeError(name)
        if name in self._override:
            return self._override[name]
        return getattr(self._dut, name)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_binds_all_real_ports_with_unique_ownership(native_dut):
    bundle = bind_unalignqueue_bundle(native_dut)
    leaves = list(bundle.leaves())
    assert len(leaves) == len(LEAF_SPECS) == 37
    assert bundle.clock is native_dut.clock
    assert bundle.reset is native_dut.reset
    assert bundle.fromStaS1[0].valid is native_dut.io_fromStaS1_0_valid
    assert bundle.fromStaS1[1].ready is native_dut.io_fromStaS1_1_ready
    assert bundle.toDeqModule.bits.paddr is native_dut.io_toDeqModule_bits_paddr
    assert bundle.forwardEntries[1].sqIdx.value is native_dut.io_forwardEntries_1_sqIdx_value
    assert bundle.forwardValid[0] is native_dut.io_forwardValid_0

    registry = PortClaimRegistry(bundle)
    grouped = defaultdict(list)
    for leaf_path, spec in LEAF_SPECS.items():
        if spec.direction == "in":
            grouped[spec.owner].append(leaf_path)
    for owner, paths in grouped.items():
        registry.claim(owner, paths)
    registry.require_all_inputs_claimed()
    assert registry.missing_inputs() == ()
    assert len(registry.claims()) == sum(
        1 for spec in LEAF_SPECS.values() if spec.direction == "in"
    )


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_missing_real_port_raises(native_dut):
    proxy = _PortProxy(native_dut, hide=("io_fromStaS1_0_valid",))
    with pytest.raises(Exception) as error:
        bind_unalignqueue_bundle(proxy)
    assert "io_fromStaS1_0_valid" in str(error.value)

    partial_schema = {
        name: value
        for name, value in BUNDLE_SCHEMA.items()
        if name != "forwardValid"
    }
    partial = Bundle.bind(native_dut, partial_schema, path="unalignqueue")
    with pytest.raises(BundleContractError) as error:
        validate_bundle_contract(partial, native_dut, path="unalignqueue")
    assert "missing expected field" in str(error.value)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_width_mismatch_raises(native_dut):
    proxy = _PortProxy(
        native_dut,
        override={
            "io_fromStaS1_0_bits_paddr": native_dut.io_fromStaS1_0_bits_sqIdx_value,
        },
    )
    with pytest.raises(ValueError, match="width mismatch"):
        bind_unalignqueue_bundle(proxy)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_direction_mismatch_raises(native_dut):
    proxy = _PortProxy(
        native_dut,
        override={
            "io_fromStaS1_0_valid": native_dut.io_fromStaS1_0_ready,
            "io_fromStaS1_0_ready": native_dut.io_fromStaS1_0_valid,
        },
    )
    with pytest.raises(BundleContractError, match="direction mismatch"):
        bind_unalignqueue_bundle(proxy)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_claim_conflict_and_output_drive_raise(native_dut):
    bundle = bind_unalignqueue_bundle(native_dut)
    registry = PortClaimRegistry(bundle)
    registry.claim("sta_lane0", ["fromStaS1[0].valid"])
    with pytest.raises(PortOwnershipError, match="duplicate claim"):
        registry.claim("other", ["fromStaS1[0].valid"])
    with pytest.raises(PortOwnershipError, match="output"):
        registry.claim("monitor", ["forwardValid[0]"])
    with pytest.raises(BundleContractError, match="unknown port"):
        registry.claim("sta_lane0", ["not_a_port"])

    out_bundle = Bundle.bind(native_dut, {"out": Field("io_forwardValid_0", 1)})
    with pytest.raises(ValueError, match="DUT output"):
        out_bundle.drive({"out": 1})
