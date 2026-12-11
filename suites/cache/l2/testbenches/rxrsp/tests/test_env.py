"""Native RXRSP verification-facility controls.

These fixed, width-legal synthetic vectors characterize the comparison and
observation chain. CHI producer admission and downstream transaction semantics
remain OPEN (see the verification specification and the dated leaf research).
"""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.rxrsp.checker import RxrspComparisonError, RxrspLedger
from suites.cache.l2.testbenches.rxrsp.env.bundle import DriveOwnershipError, RxrspBundle
from suites.cache.l2.testbenches.rxrsp.env.driver import Driver
from suites.cache.l2.testbenches.rxrsp.transactions import RxrspRequest, RxrspResponse


# Fixed answers are issued before the exchange and use the inferred leaf
# relationship. They are independent of native reads and no protocol claim
# is made for these synthetic combinations.
A = RxrspRequest(
    valid=1, src_id=0x415, txn_id=0x9C3, opcode=0x10,
    resp_err=1, resp=4, db_id=0xA69, pcrd_type=8, trace_tag=0,
)
A_EXPECTED = RxrspResponse(
    valid=1, mshr_id=0xC3, chi_opcode=0x10, src_id=0x415,
    db_id=0xA69, resp=4, pcrd_type=8, resp_err=1, trace_tag=0,
)
B = RxrspRequest(
    valid=1, src_id=0x26A, txn_id=0x16E, opcode=0x0F,
    resp_err=2, resp=1, db_id=0x356, pcrd_type=7, trace_tag=1,
)
B_EXPECTED = RxrspResponse(
    valid=1, mshr_id=0x6E, chi_opcode=0x0F, src_id=0x26A,
    db_id=0x356, resp=1, pcrd_type=7, resp_err=2, trace_tag=1,
)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_stable_observation_and_completion(rxrsp_env):
    """Check an unchanged re-evaluation followed by a different vector."""
    assert rxrsp_env.finish() == RxrspLedger(1, 1, 1, 1, 0, 0, 0)
    first = await rxrsp_env.exchange(A, expected=A_EXPECTED)
    repeated = await rxrsp_env.exchange(A, expected=A_EXPECTED)
    changed = await rxrsp_env.exchange(B, expected=B_EXPECTED)

    assert (first.position, repeated.position, changed.position) == (1, 2, 3)
    assert first.inputs == repeated.inputs
    assert first.outputs == repeated.outputs
    assert changed.inputs["io_out_bits_txnID"] == 0x16E
    assert first.inputs["io_out_bits_txnID"] == 0x9C3
    assert changed.response == B_EXPECTED
    assert first.response == A_EXPECTED
    assert rxrsp_env.finish() == RxrspLedger(4, 4, 4, 4, 3, 3, 0)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_wrong_response_field_rejected(rxrsp_env):
    """Alter only the sealed software expectation, leaving the drive intact."""
    assert (await rxrsp_env.exchange(A, expected=A_EXPECTED)).response == A_EXPECTED
    wrong = replace(A_EXPECTED, resp_err=2)
    with pytest.raises(
        RxrspComparisonError,
        match=r"position 2 response\.resp_err: expected 2, actual 1",
    ):
        await rxrsp_env.exchange(A, expected=wrong)
    assert rxrsp_env.finish() == RxrspLedger(3, 3, 3, 3, 2, 2, 1)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_missing_observation_rejected(rxrsp_env):
    """Inject a dropped position only at the checker completion boundary."""
    await rxrsp_env.exchange(A, expected=A_EXPECTED)
    driven = rxrsp_env._driver.positions
    observed = rxrsp_env._monitor.positions
    assert driven == observed == (0, 1)
    with pytest.raises(AssertionError, match="RXRSP unsettled positions"):
        rxrsp_env._checker.finish(driven, observed[:-1])
    assert rxrsp_env.finish() == RxrspLedger(2, 2, 2, 2, 1, 1, 0)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_second_driver_rejected(rxrsp_env, rxrsp_native_dut):
    """Reject a competing input claim and check the original owner still works."""
    with pytest.raises(DriveOwnershipError, match="RXRSP input claim conflict"):
        Driver(RxrspBundle(rxrsp_native_dut))
    assert (await rxrsp_env.exchange(B, expected=B_EXPECTED)).response == B_EXPECTED
    assert rxrsp_env.finish() == RxrspLedger(2, 2, 2, 2, 1, 1, 0)
