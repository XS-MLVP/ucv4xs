"""Contract self-checks for the basic IssuePipeVstd_1 transaction API.

These checks are infrastructure evidence for the legal-domain boundary and the
request/response lifecycle.  They do not claim any functional scenario passed;
the scenario-specific tests are implemented and run in later stages.
"""

import pytest

from suites.backend.vec_region.testbenches.pipe_vstd_1.env import (
    FieldRangeError,
    IllegalCombinationError,  # noqa: F401 - imported through env.__all__ below
    InputFrame,
    IssuePipeVstd_1Env,
    MissingFieldError,
    ResponseTimeoutError,
    TransactionContractError,
    UnknownFieldError,
    Uop,
    WritebackBus,
    FlushSpec,
    expected_ex0_control,
    expected_wakeup,
    expected_writeback,
    minimal_legal_uop,
)

pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


# ---------------------------------------------------------------------------
# Constructor boundary: unknown keys, missing fields, width/domain violations
# ---------------------------------------------------------------------------
def test_uop_rejects_out_of_width_field():
    with pytest.raises(FieldRangeError):
        Uop(robIdx_value=0x100)


def test_uop_rejects_unknown_field():
    with pytest.raises(UnknownFieldError):
        Uop.from_mapping({"robIdx_value": 1, "bogus": 0})


def test_uop_rejects_missing_required_field():
    with pytest.raises(MissingFieldError):
        Uop.from_mapping({"robIdx_value": 1}, require_all=True)


def test_input_frame_rejects_unknown_key():
    with pytest.raises(UnknownFieldError):
        InputFrame.from_mapping({"uop": None, "bogus": 0})


def test_flush_rejects_out_of_width_index():
    with pytest.raises(FieldRangeError):
        FlushSpec(robIdx_value=0x100)


def test_writeback_rejects_short_bus():
    with pytest.raises(IllegalCombinationError):
        WritebackBus(vpM1=(0,))


def test_minimal_legal_uop_is_identity_only_and_valid():
    uop = minimal_legal_uop(robIdx_value=0x2C)
    assert uop.uid == (0, 0x2C, 0)
    assert uop.issue0_values(1)["valid"] == 1


# ---------------------------------------------------------------------------
# Independent oracle helpers (read only the input Uop, never the DUT output)
# ---------------------------------------------------------------------------
def test_expected_wakeup_conditions():
    assert expected_wakeup(Uop(vpWen=1, latency=0, pdest=0x80)) == {
        "wen": 1, "pdest": 0x00, "delay": 0,
    }
    assert expected_wakeup(Uop(vpWen=1, latency=1, pdest=0x7B)) == {
        "wen": 1, "pdest": 0x7B, "delay": 0,
    }
    assert expected_wakeup(Uop(vpWen=1, latency=0, fuType=1 << 23))["wen"] == 0
    assert expected_wakeup(Uop(vpWen=0, latency=0))["wen"] == 0


def test_expected_writeback_conditions():
    assert expected_writeback(Uop(fuType=1 << 17, latency=0))["rob_valid"] == 1
    assert expected_writeback(Uop(fuType=1 << 17, latency=1))["rob_valid"] == 0
    assert expected_writeback(Uop(fuType=0, latency=0))["rob_valid"] == 0


# ---------------------------------------------------------------------------
# Real-DUT request / accept / response / end lifecycle
# ---------------------------------------------------------------------------
async def test_offer_receive_settle_lifecycle(pipe_vstd_1__env):
    env = pipe_vstd_1__env
    assert isinstance(env, IssuePipeVstd_1Env)
    uop = minimal_legal_uop(robIdx_value=0x70)
    handle = await env.offer(uop)
    assert handle.accepted and handle.outstanding
    assert env.outstanding == (handle,)

    event = await env.receive(timeout_cycles=8)
    assert event.uid == uop.uid
    assert event.seq == handle.seq
    assert handle.completed and not handle.outstanding
    assert event.writeback is False
    for field, value in expected_ex0_control(uop).items():
        assert event.ex0[field] == value

    counts = await env.settle()
    assert counts == {"offered": 1, "accepted": 1, "completed": 1}


async def test_writeback_response_matches_independent_oracle(pipe_vstd_1__env):
    env = pipe_vstd_1__env
    uop = minimal_legal_uop(
        robIdx_value=0x71,
        fuType=1 << 17,
        opcode=0x1B7,
        latency=0,
        sqIdx_value=0x2A,
    )
    await env.offer(uop)
    event = await env.receive(timeout_cycles=8)
    expected = expected_writeback(uop)
    assert event.writeback is bool(expected["rob_valid"])
    assert event.snapshot.sq_wb["fuType"] == expected["sq_fuType"]
    assert event.snapshot.sq_wb["fuOpType"] == uop.opcode
    await env.settle()


async def test_receive_times_out_without_accepted_request(pipe_vstd_1__env):
    env = pipe_vstd_1__env
    with pytest.raises(ResponseTimeoutError):
        await env.receive(timeout_cycles=4)
    assert env.outstanding == ()


async def test_env_rejects_non_transaction_frame_before_advancing(pipe_vstd_1__env):
    env = pipe_vstd_1__env
    before = env.cycle_index
    with pytest.raises(TransactionContractError):
        await env.step("not-an-input-frame")
    assert env.cycle_index == before
