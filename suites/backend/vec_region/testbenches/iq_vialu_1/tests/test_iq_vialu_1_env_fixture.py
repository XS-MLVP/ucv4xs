import pytest

from suites.backend.vec_region.testbenches.iq_vialu_1.checker import CheckerError
from suites.backend.vec_region.testbenches.iq_vialu_1.transactions import (
    EnqUop,
    MissingFieldError,
    TransactionError,
    Wakeup,
    WritebackResponse,
)


pytestmark = [pytest.mark.toffee_functional_coverage(False)]


def make_uop(**overrides):
    values = dict(
        fu_type=0x1,
        opcode=0x05,
        sel_imm=0x3,
        imm=0x1A5,
        latency=1,
        src_type=(0x7, 0x7, 0x7),
        src_state=(1, 1, 1),
        src_state_v0=1,
        src_state_vl=1,
        v0_ren=1,
        vl_ren=1,
        rob_idx_value=0x21,
        uop_idx=0x2,
        psrc=(0x11, 0x12, 0x13),
        pdest=0x24,
    )
    values.update(overrides)
    return EnqUop(**values)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_legal_control(iq_vialu_1__env):
    env = iq_vialu_1__env
    uop = make_uop()
    env.reset()
    pre, post = env.offer(0, "u0", uop)
    env.checker.expect_status(post.status, occupancy=1, can_accept=1)
    env.checker.expect_issue("u0", post.issue)

    pre, post = env.step_cycle()
    assert pre.issue["valid"] == 1
    pre, post = env.step_cycle(response=WritebackResponse(is0_success=1))
    env.checker.record_response("u0", success=True)
    env.checker.expect_status(post.status, occupancy=0, can_accept=1)

    pre, post = env.step_cycle(response=WritebackResponse(is0_success=1))
    env.checker.expect_status(post.status, occupancy=0, can_accept=1)
    env.checker.expect_no_issue(post.issue, "completed identity must not issue again")
    env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_rejects_wrong_field_and_identity(iq_vialu_1__env):
    env = iq_vialu_1__env
    uop = make_uop()
    env.reset()
    pre, post = env.offer(0, "u0", uop)
    env.checker.expect_issue("u0", post.issue)

    with pytest.raises(CheckerError, match="bits_fuType"):
        env.checker.expect_issue(
            "u0", post.issue, extra_expected={"bits_fuType": uop.fu_type ^ 0x1}
        )
    with pytest.raises(CheckerError, match="unknown identity"):
        env.checker.expect_issue("u-does-not-exist", post.issue)
    env.checker.expect_issue("u0", post.issue)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_rejects_missing_and_duplicate_response(iq_vialu_1__env):
    env = iq_vialu_1__env
    uop = make_uop()
    env.reset()
    pre, post = env.offer(0, "u0", uop)
    env.checker.expect_issue("u0", post.issue)

    with pytest.raises(CheckerError, match="unsettled accepted identities"):
        env.checker.finish()

    env.checker.record_response("u0", success=True)
    env.checker.finish()
    with pytest.raises(CheckerError, match="duplicate response"):
        env.checker.record_response("u0", success=True)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_zero_accept_control(iq_vialu_1__env):
    env = iq_vialu_1__env
    env.reset()
    post = None
    for _ in range(2):
        pre, post = env.step_cycle()
        env.checker.expect_no_issue(post.issue, "idle queue")
        env.checker.expect_status(post.status, occupancy=0, can_accept=1)
    with pytest.raises(CheckerError, match="status.occupancy"):
        env.checker.expect_status(post.status, occupancy=1, can_accept=1)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_dropped_response_keeps_entry_outstanding(iq_vialu_1__env):
    env = iq_vialu_1__env
    uop = make_uop()
    env.reset()
    pre, post = env.offer(0, "u0", uop)
    env.checker.expect_issue("u0", post.issue)
    pre, post = env.step_cycle()
    for _ in range(3):
        pre, post = env.step_cycle()
        env.checker.expect_status(post.status, occupancy=1, can_accept=1)
    with pytest.raises(CheckerError, match="unsettled accepted identities"):
        env.checker.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
def test_transaction_legal_domain_rejects_bad_inputs():
    """Missing lanes/fields and illegal wakeup domains raise instead of zero-filling."""
    with pytest.raises(MissingFieldError, match="exactly 3 lanes"):
        EnqUop(src_type=(0, 0))
    with pytest.raises(MissingFieldError, match="exactly 3 lanes"):
        EnqUop(psrc=(0x11,))
    with pytest.raises(MissingFieldError, match="exactly 3 lanes"):
        EnqUop(src_state=(1, 1))
    with pytest.raises(TransactionError, match="does not fit"):
        EnqUop(fu_type=1 << 32)
    with pytest.raises(TypeError):
        EnqUop(no_such_field=1)
    with pytest.raises(TransactionError, match="unknown wakeup group"):
        Wakeup(group="bogus")
    with pytest.raises(TransactionError, match="out of range"):
        Wakeup(group="vlWb0Vec", index=1)
    with pytest.raises(TransactionError, match="no exported delay"):
        Wakeup(group="gpWbVec", index=0, delay=1)
    with pytest.raises(TransactionError, match="both fail and success"):
        WritebackResponse(is0_fail=1, is0_success=1)
