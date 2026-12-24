"""Environment self-checks: driver shape, sampling, comparison and completion.

These checks exercise the shared transaction environment only.  They do not
claim any DUT functional requirement has passed and are marked ``selftest`` and
``envcheck`` so they are excluded from functional coverage credit.
"""

import pytest

from suites.backend.vec_region.testbenches.iq_vialu_vimac_vmove_vfcvt_vfmac.env.bundle import PORT_SPECS
from suites.backend.vec_region.testbenches.iq_vialu_vimac_vmove_vfcvt_vfmac.env.checker import ObligationError, ObligationLedger


ENQUEUE = {
    "valid": 1,
    "fuType": 1,
    "opcode": 0x123,
    "robIdx_value": 5,
    "srcState_0": 1,
    "srcState_1": 1,
    "srcState_2": 1,
    "srcStateV0": 1,
    "srcStateVl": 1,
}


async def _first_issue_with_watchdog(env, idle_limit: int = 8):
    for _ in range(idle_limit):
        issues = env.checker.snapshots_with_issue()
        if issues:
            return issues[0]
        await env.idle(1)
    pytest.fail(f"no deq_0.valid snapshot within {idle_limit} idle cycles")


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_environment_drives_every_input_and_samples_every_port(iq_vialu_vimac_vmove_vfcvt_vfmac__env):
    env = iq_vialu_vimac_vmove_vfcvt_vfmac__env
    input_leaves = list(env.driver.inputs.leaves())
    expected_inputs = sum(
        1
        for spec in PORT_SPECS
        if spec.direction == "in" and spec.source != "clock"
    )
    assert len(input_leaves) == expected_inputs
    assert all("clock" not in path for path, _ in input_leaves)

    await env.reset()
    snapshot = await env.idle(1)
    assert set(snapshot.values) == set(env.ports.keys())
    assert int(snapshot.group("control")["reset"]) == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_environment_enqueue_reaches_first_issue_with_identity(iq_vialu_vimac_vmove_vfcvt_vfmac__env):
    env = iq_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    await env.cycle({"enq_0": ENQUEUE})
    snapshot = await _first_issue_with_watchdog(env)

    assert int(snapshot.group("deq_0")["valid"]) == 1
    assert int(snapshot.group("deq_0")["opcode"]) == 0x123
    assert int(snapshot.group("deq_0")["robIdx_value"]) == 5
    assert int(snapshot.group("status")["validNum"]) == 1


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_checker_accepts_legal_and_rejects_single_wrong_expected(iq_vialu_vimac_vmove_vfcvt_vfmac__env):
    env = iq_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    await env.cycle({"enq_0": ENQUEUE})
    snapshot = await _first_issue_with_watchdog(env)
    actual = int(snapshot.group("deq_0")["opcode"])

    env.checker.check(expected=0x123, actual=actual, label="legal opcode")
    with pytest.raises(AssertionError):
        env.checker.check(expected=0x122, actual=actual, label="wrong opcode")


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_driver_rejects_unknown_fields_before_driving(iq_vialu_vimac_vmove_vfcvt_vfmac__env):
    env = iq_vialu_vimac_vmove_vfcvt_vfmac__env
    with pytest.raises(KeyError, match="unknown fields"):
        env.driver.input_values({"enq_0": {"not_a_field": 1}})
    with pytest.raises(KeyError, match="unknown fields"):
        env.driver.input_values({"not_a_group": 1})


@pytest.mark.selftest
@pytest.mark.envcheck
def test_obligation_ledger_detects_unsettled_and_duplicate_completion():
    ledger = ObligationLedger()
    ledger.offer("u0")
    ledger.accept("u0")
    ledger.issue("u0")
    with pytest.raises(ObligationError, match="unsettled"):
        ledger.finish()
    ledger.success("u0")
    ledger.finish()
    with pytest.raises(ObligationError):
        ledger.success("u0")
    with pytest.raises(ObligationError):
        ledger.offer("u0")
