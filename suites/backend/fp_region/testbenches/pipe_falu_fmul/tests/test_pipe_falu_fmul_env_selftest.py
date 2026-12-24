"""Environment self-checks: drive/sample/compare chain with negative controls.

These use ``@pytest.mark.envcheck`` + ``@pytest.mark.selftest`` so they are not
counted as DUT functional coverage credit.  The positive case runs the real
native DUT through the transaction environment; the negative controls prove the
boundary and comparison detect representative errors instead of silently
passing.
"""

import pytest

from suites.backend.fp_region.testbenches.pipe_falu_fmul import model
from suites.backend.fp_region.testbenches.pipe_falu_fmul.checker import CheckerError, CheckerMismatch, IssueChecker
from suites.backend.fp_region.testbenches.pipe_falu_fmul.env.bundle import INPUT_WIDTHS, OUTPUT_WIDTHS, PortOwnership, PortOwnershipError
from suites.backend.fp_region.testbenches.pipe_falu_fmul.transactions import falu_uop


@pytest.mark.envcheck
@pytest.mark.selftest
def test_env_dispatch_roundtrip(pipe_falu_fmul__env):
    """Offer one uop, sample the real DUT, and compare the ex0 dispatch fields."""
    env = pipe_falu_fmul__env
    uop = falu_uop(rob_value=0x21, pdest=0x5, rd_data=(0x1111222233334444, 0x5555666677778888, 0x9999AAAABBBBCCCC))
    env.offer(uop)
    snapshot = env.settle(uop.identity(), max_cycles=24)

    env.checker.check_dispatch(uop, env.frm, snapshot.ex0)
    env.checker.check_success_constants(snapshot.response)

    env.checker.mark_completed(uop.identity())
    env.checker.finish()
    assert env.checker.checks > 0


@pytest.mark.envcheck
@pytest.mark.selftest
def test_checker_rejects_wrong_dispatch_field():
    """A single wrong expected field is rejected at the comparison point."""
    uop = falu_uop(rob_value=0x33, pdest=0x2)
    checker = IssueChecker()
    actual = dict(model.expected_ex0_dispatch(uop, frm_live=0))
    actual["out_ex0_bits_ctrl_pdest"] ^= 0x1
    with pytest.raises(CheckerMismatch) as info:
        checker.check_dispatch(uop, 0, actual)
    assert "pdest" in str(info.value)


@pytest.mark.envcheck
@pytest.mark.selftest
def test_checker_rejects_missing_observed_field():
    """A missing observed field is a mismatch, not a silent zero default."""
    uop = falu_uop(rob_value=0x34)
    checker = IssueChecker()
    actual = dict(model.expected_ex0_dispatch(uop, frm_live=0))
    del actual["out_ex0_bits_data_src_1"]
    with pytest.raises(CheckerMismatch):
        checker.check_dispatch(uop, 0, actual)


@pytest.mark.envcheck
@pytest.mark.selftest
def test_checker_rejects_success_constant_violation():
    checker = IssueChecker()
    with pytest.raises(CheckerMismatch):
        checker.check_success_constants({
            "out_is0Resp_success": 1,
            "out_is1Resp_success": 0,
        })
    checker.check_success_constants({
        "out_is0Resp_success": 0,
        "out_is1Resp_success": 0,
    })


@pytest.mark.envcheck
@pytest.mark.selftest
def test_bundle_claim_conflicts_and_unknown_ports():
    """Duplicate drivers and unknown physical ports are rejected."""
    ownership = PortOwnership(INPUT_WIDTHS, OUTPUT_WIDTHS)
    ownership.claim("driver.a", ["in_is0Next_valid"])
    with pytest.raises(PortOwnershipError):
        ownership.claim("driver.b", ["in_is0Next_valid"])
    with pytest.raises(PortOwnershipError):
        ownership.claim("driver.c", ["not_a_real_port"])


@pytest.mark.envcheck
@pytest.mark.selftest
def test_checker_rejects_unoffered_completion():
    checker = IssueChecker()
    with pytest.raises(CheckerError):
        checker.mark_completed((0, 1, 0, 0))
