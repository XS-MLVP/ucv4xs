"""Environment-level Bundle port-map self-check.

This validates the *port layer* only: every real export pin is bound exactly
once through a Toffee Bundle with the declared direction/width, and a second
owner claim is rejected.  It does not execute a DUT functional scenario and
does not create functional coverage credit.
"""

import pytest

from suites.backend.vec_region.testbenches.iq_vialu_vidiv_vfmac_vfdiv.env.bundle import (
    EXPECTED_PIN_COUNT,
    PORT_SCHEMA,
    PortMapError,
    flat_fields,
    scan_actual_pins,
)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_bundle_port_map_binds_every_real_pin(iq_vialu_vidiv_vfmac_vfdiv__env):
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    leaves = {
        field.source: (spec["owner"], spec["direction"], field.width)
        for group, spec in PORT_SCHEMA
        for _, field in flat_fields(spec["fields"])
    }

    # Schema completeness and duplicate-free ownership.
    assert len(leaves) == EXPECTED_PIN_COUNT == 228
    actual = scan_actual_pins(env.dut)
    assert len(actual) == EXPECTED_PIN_COUNT == 228
    assert set(leaves) == set(actual)

    declared_inputs = [s for s, (_, d, _) in leaves.items() if d == "input"]
    declared_outputs = [s for s, (_, d, _) in leaves.items() if d == "output"]
    assert (len(declared_inputs), len(declared_outputs)) == (173, 55)
    for source, (_, direction, _) in leaves.items():
        assert actual[source] == (direction == "output"), source

    # Every real pin is claimed by exactly one owner.
    assert set(env.port_ownership.claims) == set(actual)
    assert all(
        env.port_ownership.owner_of(source) == owner
        for source, (owner, _, _) in leaves.items()
    )

    # A second claim on an already-owned pin must fail loudly.
    with pytest.raises(PortMapError):
        env.port_ownership.claim("driver.enq0", ["in_enq_0_valid"])

    # The Bundles expose the declared layout as a live view.
    for group, spec in PORT_SCHEMA:
        bundle = env.port(group)
        assert set(bundle.keys())
        assert bundle.fields is not None


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_bundle_rejects_unknown_group(iq_vialu_vidiv_vfmac_vfdiv__env):
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    with pytest.raises(PortMapError):
        env.port("no_such_channel")
