"""Check the first native leaf window against verification-spec vector A."""

import pytest

from suites.soc.mbist.testbenches.mbist_intf_l2.env import MbistLevels


@pytest.mark.api
@pytest.mark.scenario(
    "SC-SELECT-ARRAY",
    "SC-SELECT-ALL",
    "SC-SELECT-REQ",
    "SC-WRITE-ENABLE",
    "SC-WRITE-MASK",
    "SC-WRITE-ADDR",
    "SC-WRITE-DATA",
    "SC-READ-ENABLE",
    "SC-READ-ADDR",
    "SC-RETURN-ACK",
    "SC-RETURN-DATA",
)
def test_fixed_vector_a_first_stable_window(mbist_intf_l2_env):
    vector = MbistLevels(
        array=0x45,
        all=0,
        req=1,
        writeen=1,
        be=(1 << 63) | 0x92,
        addr=0x1123,
        indata=(1 << 255) | 0x1234,
        readen=0,
        addr_rd=0x1405,
        ack=0,
        outdata=(1 << 255) | 0x21,
    )
    planned_inputs = vector.as_fields()
    # Hand-entered answers from the spec's inferred two-state leaf mapping.
    fixed_outputs = {
        "array": 0x45,
        "all": 0,
        "req": 1,
        "writeen": 1,
        "be": 0x8000_0000_0000_0092,
        "addr": 0x1123,
        "indata": 0x8000000000000000_0000000000000000_0000000000000000_0000000000001234,
        "readen": 0,
        "addr_rd": 0x1405,
        "ack": 0,
        "outdata": 0x8000000000000000_0000000000000000_0000000000000000_0000000000000021,
    }

    # Returning from execute also requires the window ledger to settle.
    (snapshot,) = mbist_intf_l2_env.execute((vector,))

    assert snapshot.window_id == 1
    assert dict(snapshot.inputs) == planned_inputs
    assert dict(snapshot.outputs) == fixed_outputs
