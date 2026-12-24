"""Transaction API contract self-checks (facility, not DUT functional credit)."""

import pytest

from suites.backend.vec_region.testbenches.pipe_vialu_1.env import (
    CompletionTimeout,
    IssuePipeChecker,
    IssueUop,
    minimal_legal_uop,
    validate_uop,
)

pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


def test_minimal_legal_uop_has_independent_expected():
    uop = minimal_legal_uop()
    assert uop.validate() is uop
    expected = IssuePipeChecker.expected_read_request(uop)
    assert expected.vp_ren == (1, 0, 1)
    assert expected.vp_addr == (0x01, 0x02, 0x03)
    assert expected.identity == (0, 0x01, 0)
    assert expected.chanel == 0
    assert expected.v0_ren == 1 and expected.v0_addr == 0x04
    assert expected.vl_ren == 1 and expected.vl_addr == 0x05
    assert expected.blocked is False


def test_uop_boundary_rejects_unknown_missing_and_out_of_range():
    with pytest.raises(ValueError, match="unknown field"):
        IssueUop.from_mapping({"bogus": 1})
    with pytest.raises(ValueError, match="missing required"):
        IssueUop.from_mapping({}, required=("robIdx_value",))
    with pytest.raises(ValueError, match="latency"):
        minimal_legal_uop(latency=4)
    with pytest.raises(ValueError, match="8-bit legal range"):
        minimal_legal_uop(pdest=0x100)
    with pytest.raises(ValueError, match="3-lane"):
        minimal_legal_uop(vpRen=(1, 0))
    with pytest.raises(ValueError, match="unknown field"):
        minimal_legal_uop(nonexistent=1)


def test_unknown_attribute_is_rejected_before_drive():
    uop = minimal_legal_uop()
    uop.unexpected = 1
    with pytest.raises(ValueError, match="unknown field"):
        validate_uop(uop)


def test_group_driver_rejects_unknown_missing_and_width(pipe_vialu_1__env):
    env = pipe_vialu_1__env
    with pytest.raises(ValueError, match="unknown field"):
        env._drive_group("vxrm", {"value": 0, "bogus": 0})
    with pytest.raises(ValueError, match="missing field"):
        env._drive_group("vxrm", {})
    with pytest.raises(ValueError, match="2-bit legal range"):
        env._drive_group("vxrm", {"value": 4})


def test_offer_and_read_request_are_distinct(pipe_vialu_1__env):
    env = pipe_vialu_1__env
    uop = minimal_legal_uop()
    result = env.offer(uop)
    assert result.presented is True
    assert result.blocked_by_rdfail is False
    assert result.expected_accepted is True
    assert result.identity == (0, 0x01)
    summary = env.checker.summary()
    assert summary["offered"] == 1
    assert summary["accepted"] == 1
    assert summary["completed"] == 0

    observation = env.read_request()
    expected = IssuePipeChecker.expected_read_request(uop)
    assert observation.vp_rd_ren == expected.vp_ren
    assert observation.vp_rd_addr == expected.vp_addr
    for lane in (0, 2):
        assert observation.vp_rd_identity[lane] == expected.identity
        assert observation.vp_rd_chanel[lane] == expected.chanel
    assert observation.v0_rd_ren == expected.v0_ren
    assert observation.v0_rd_addr == expected.v0_addr
    assert observation.vl_rd_ren == expected.vl_ren
    assert observation.vl_rd_addr == expected.vl_addr
    assert env.checker.summary()["completed"] == 0


@pytest.mark.parametrize(
    "rd_fail,ld_cancel,blocked",
    [(1, 1, True), (1, 0, False), (0, 1, False), (0, 0, False)],
)
def test_rdfail_and_pairwise_control(pipe_vialu_1__env, rd_fail, ld_cancel, blocked):
    env = pipe_vialu_1__env
    uop = minimal_legal_uop()
    result = env.offer(uop, rd_fail=rd_fail, ld_cancel=ld_cancel)
    assert result.blocked_by_rdfail is blocked
    assert result.expected_accepted is (not blocked)
    observation = env.read_request()
    expected = IssuePipeChecker.expected_read_request(
        uop, rd_fail=rd_fail, ld_cancel=ld_cancel
    )
    assert observation.vp_rd_ren == expected.vp_ren


def test_wait_completion_and_finish_settle_obligation(pipe_vialu_1__env):
    env = pipe_vialu_1__env
    uop = minimal_legal_uop()
    env.dispatch(uop)
    assert env.outstanding()
    observation = env.wait_completion(identity=(0, 0x01), timeout_cycles=8)
    assert int(observation.ex0_valid) == 1
    summary = env.finish(timeout_cycles=4)
    assert summary["accepted"] == 1
    assert summary["outstanding"] == 0
    assert summary["completed"] >= 1


def test_wait_completion_timeout_does_not_invent_response(pipe_vialu_1__env):
    env = pipe_vialu_1__env
    uop = minimal_legal_uop()
    env.dispatch(uop)
    with pytest.raises(CompletionTimeout):
        env.wait_completion(identity=(1, 0x01), timeout_cycles=2)
