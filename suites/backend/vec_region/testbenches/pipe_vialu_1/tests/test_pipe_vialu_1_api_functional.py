"""Real-DUT basic transaction-API functional scenarios (stage 12).

Every case drives the frozen native DUT only through the transaction API in
``env`` (``offer``/``read_request``/``wait_completion``/``finish``); no test
touches physical pins or advances the clock outside the environment. Each case
samples the *first* contract response at the real is1 read-request phase,
compares it against the independent expectation derived from the offered uop,
and settles every accepted obligation without resetting or fabricating
responses.

Scenarios are tagged with the verification-spec IDs they exercise.
"""

import pytest

from suites.backend.vec_region.testbenches.pipe_vialu_1.env import IssuePipeChecker, minimal_legal_uop

pytestmark = [pytest.mark.api]


def _expected(uop, *, rd_fail=0, ld_cancel=0):
    """Independent expected read request derived only from the offered uop."""
    return IssuePipeChecker.expected_read_request(
        uop, rd_fail=rd_fail, ld_cancel=ld_cancel
    )


def _assert_read_request(observation, expected):
    """Compare the sampled first read-request response field by field."""
    assert tuple(observation.vp_rd_ren) == expected.vp_ren
    for lane, enabled in enumerate(expected.vp_ren):
        if not enabled:
            continue
        assert observation.vp_rd_addr[lane] == expected.vp_addr[lane]
        assert observation.vp_rd_identity[lane] == expected.identity
        assert observation.vp_rd_chanel[lane] == expected.chanel
    assert observation.v0_rd_ren == expected.v0_ren
    assert observation.vl_rd_ren == expected.vl_ren
    if expected.v0_ren:
        assert observation.v0_rd_addr == expected.v0_addr
    if expected.vl_ren:
        assert observation.vl_rd_addr == expected.vl_addr
    assert observation.is0_success == 0
    assert observation.is1_fail == 0


@pytest.mark.scenario("S-RDADDR-REN-ALL")
def test_read_request_all_sources_first_response(pipe_vialu_1__env):
    env = pipe_vialu_1__env
    uop = minimal_legal_uop(
        robIdx_flag=1,
        robIdx_value=0x23,
        robIdx_isFormer=0,
        chanelIdx=6,
        psrc=(0x11, 0x22, 0x33),
        vpRen=(1, 1, 1),
        psrcV0_valid=1,
        psrcV0_bits=0x0A,
        psrcVl_valid=1,
        psrcVl_bits=0x0B,
        pdest=0x27,
        latency=2,
        vpWen=1,
    )
    result = env.offer(uop)
    assert result.presented is True
    assert result.blocked_by_rdfail is False
    assert result.expected_accepted is True
    assert env.outstanding(), "an accepted uop must stay an outstanding obligation"

    observation = env.read_request()
    expected = _expected(uop)
    assert expected.vp_ren == (1, 1, 1)
    _assert_read_request(observation, expected)

    done = env.wait_completion(identity=(1, 0x23), timeout_cycles=10)
    assert done.ex0_valid == 1
    summary = env.finish(timeout_cycles=4)
    assert summary["accepted"] == 1
    assert summary["completed"] >= 1
    assert summary["outstanding"] == 0


@pytest.mark.scenario("S-RDADDR-REN-MIX")
def test_read_request_mixed_ren_and_v0vl_gating(pipe_vialu_1__env):
    env = pipe_vialu_1__env
    uop = minimal_legal_uop(
        robIdx_flag=0,
        robIdx_value=0x34,
        chanelIdx=2,
        psrc=(0x2A, 0x3B, 0x4C),
        vpRen=(1, 0, 1),
        psrcV0_valid=0,
        psrcV0_bits=0x1F,
        psrcVl_valid=1,
        psrcVl_bits=0x0C,
        pdest=0x11,
        latency=1,
        vpWen=1,
    )
    env.offer(uop)
    observation = env.read_request()
    expected = _expected(uop)
    assert expected.vp_ren == (1, 0, 1)
    assert expected.v0_ren == 0
    assert expected.vl_ren == 1
    _assert_read_request(observation, expected)

    env.wait_completion(identity=(0, 0x34), timeout_cycles=10)
    summary = env.finish(timeout_cycles=4)
    assert summary["accepted"] == 1
    assert summary["outstanding"] == 0


@pytest.mark.scenario("S-RDADDR-IDLE")
def test_idle_holds_no_read_request(pipe_vialu_1__env):
    env = pipe_vialu_1__env
    env.idle(3)
    observation = env.snapshot()
    assert observation.vp_rd_ren == (0, 0, 0)
    assert observation.v0_rd_ren == 0
    assert observation.vl_rd_ren == 0
    assert observation.is0_success == 0
    assert observation.is0_fail == 0
    assert observation.is1_fail == 0

    summary = env.finish(timeout_cycles=0, observe_cycles=1)
    assert summary["offered"] == 0
    assert summary["accepted"] == 0
    assert summary["outstanding"] == 0


@pytest.mark.scenario("S-RDADDR-PSRC7")
def test_read_request_truncates_psrc_high_bit(pipe_vialu_1__env):
    """psrc[7]=1 is only observable as addr[6:0]; the width contract stays open.

    A legal uop sets all three psrc high bits. Expected read address equals
    psrc[6:0] under the R-RDADDR 7-bit mapping (inferred). Whether the RF/rename
    consumer needs psrc[7] is OPEN-OBS-01, so this case records the truncation
    fact and does not claim the high-bit contract.
    """
    env = pipe_vialu_1__env
    uop = minimal_legal_uop(
        robIdx_flag=1,
        robIdx_value=0x2B,
        psrc=(0x81, 0x82, 0x83),
        vpRen=(1, 1, 1),
        psrcV0_valid=0,
        psrcVl_valid=0,
        pdest=0x2D,
        latency=2,
        vpWen=1,
    )
    env.offer(uop)
    observation = env.read_request()
    expected = _expected(uop)
    assert expected.vp_addr == (0x01, 0x02, 0x03)
    _assert_read_request(observation, expected)
    assert observation.vp_rd_addr == (0x01, 0x02, 0x03)

    env.wait_completion(identity=(1, 0x2B), timeout_cycles=10)
    summary = env.finish(timeout_cycles=4)
    assert summary["accepted"] == 1
    assert summary["outstanding"] == 0


@pytest.mark.scenario("S-RDFAIL-AND")
def test_rdfail_and_blocks_read_request(pipe_vialu_1__env):
    env = pipe_vialu_1__env
    uop = minimal_legal_uop(
        robIdx_flag=0,
        robIdx_value=0x45,
        chanelIdx=1,
        psrc=(0x05, 0x06, 0x07),
        vpRen=(1, 1, 1),
        psrcV0_valid=1,
        psrcV0_bits=0x09,
        psrcVl_valid=1,
        psrcVl_bits=0x0A,
        pdest=0x13,
        latency=2,
        vpWen=1,
    )
    result = env.offer(uop, rd_fail=1, ld_cancel=1)
    assert result.blocked_by_rdfail is True
    assert result.expected_accepted is False
    assert env.outstanding() == []

    observation = env.read_request()
    expected = _expected(uop, rd_fail=1, ld_cancel=1)
    assert expected.vp_ren == (0, 0, 0)
    _assert_read_request(observation, expected)
    assert observation.is0_fail == 1

    summary = env.finish(timeout_cycles=0, observe_cycles=1)
    assert summary["accepted"] == 0
    assert summary["cancelled"] == 1
    assert summary["outstanding"] == 0


@pytest.mark.scenario("S-RDFAIL-NONAND")
@pytest.mark.parametrize("rd_fail,ld_cancel", [(1, 0), (0, 1), (0, 0)])
def test_rdfail_nonand_proceeds(pipe_vialu_1__env, rd_fail, ld_cancel):
    env = pipe_vialu_1__env
    uop = minimal_legal_uop(
        robIdx_flag=1,
        robIdx_value=0x50,
        chanelIdx=4,
        psrc=(0x0D, 0x0E, 0x0F),
        vpRen=(0, 1, 0),
        psrcV0_valid=1,
        psrcV0_bits=0x03,
        psrcVl_valid=0,
        psrcVl_bits=0x12,
        pdest=0x21,
        latency=3,
        vpWen=1,
    )
    result = env.offer(uop, rd_fail=rd_fail, ld_cancel=ld_cancel)
    assert result.blocked_by_rdfail is False
    assert result.expected_accepted is True

    observation = env.read_request()
    expected = _expected(uop, rd_fail=rd_fail, ld_cancel=ld_cancel)
    assert expected.vp_ren == (0, 1, 0)
    _assert_read_request(observation, expected)

    env.wait_completion(identity=(1, 0x50), timeout_cycles=10)
    summary = env.finish(timeout_cycles=4)
    assert summary["accepted"] == 1
    assert summary["outstanding"] == 0


@pytest.mark.scenario("S-ADMIT-NORMAL")
def test_normal_launch_identity_and_completion(pipe_vialu_1__env):
    env = pipe_vialu_1__env
    uop = minimal_legal_uop(
        robIdx_flag=1,
        robIdx_value=0x5A,
        chanelIdx=7,
        psrc=(0x21, 0x22, 0x23),
        vpRen=(1, 0, 0),
        psrcV0_valid=1,
        psrcV0_bits=0x04,
        psrcVl_valid=0,
        psrcVl_bits=0x05,
        pdest=0x2C,
        latency=3,
        vpWen=1,
    )
    env.offer(uop)
    observation = env.read_request()
    _assert_read_request(observation, _expected(uop))

    done = env.wait_completion(identity=(1, 0x5A), timeout_cycles=10)
    assert done.ex0_valid == 1
    assert done.ex0_robIdx_flag == 1
    assert done.ex0_robIdx_value == 0x5A
    assert done.ex0_pdest == 0x2C
    assert done.ex0_vpWen == 1
    assert done.ex0_latency == 3

    summary = env.finish(timeout_cycles=4)
    assert summary["completed"] == 1
    assert summary["outstanding"] == 0
    assert summary["violations"] == []


@pytest.mark.scenario("S-ADMIT-BACK2BACK")
def test_back_to_back_preserves_order_and_identity(pipe_vialu_1__env):
    env = pipe_vialu_1__env
    first = minimal_legal_uop(
        robIdx_flag=0,
        robIdx_value=0x61,
        chanelIdx=0,
        psrc=(0x01, 0x02, 0x03),
        vpRen=(1, 0, 1),
        psrcV0_valid=0,
        psrcV0_bits=0x00,
        psrcVl_valid=0,
        psrcVl_bits=0x00,
        pdest=0x31,
        latency=1,
        vpWen=1,
    )
    second = minimal_legal_uop(
        robIdx_flag=0,
        robIdx_value=0x62,
        chanelIdx=0,
        psrc=(0x04, 0x05, 0x06),
        vpRen=(0, 1, 0),
        psrcV0_valid=0,
        psrcV0_bits=0x00,
        psrcVl_valid=0,
        psrcVl_bits=0x00,
        pdest=0x32,
        latency=2,
        vpWen=1,
    )
    assert env.offer(first).expected_accepted is True
    _assert_read_request(env.read_request(), _expected(first))

    assert env.offer(second).expected_accepted is True
    _assert_read_request(env.read_request(), _expected(second))

    done = env.wait_completion(identity=(0, 0x62), timeout_cycles=10)
    assert done.ex0_robIdx_value == 0x62

    summary = env.finish(timeout_cycles=4)
    assert summary["accepted"] == 2
    assert summary["completed"] == 2
    assert env.checker.completed[0] == (0, 0x61)
    assert env.checker.completed[1] == (0, 0x62)
    assert summary["outstanding"] == 0
