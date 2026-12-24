"""Environment self-check: real DUT interaction and the comparison chain.

These tests prove the *facility* (reset, one-cycle offer, same-cycle sampling,
occupancy / wbbusy / payload identity comparisons, claim ownership). They do not
prove queue functional behaviour and are not DUT functional credit.
"""

import pytest

from suites.backend.fp_region.testbenches.iq_falu_fmul_fcvt_fcmp.env.checker import CheckFailure
from suites.backend.fp_region.testbenches.iq_falu_fmul_fcvt_fcmp.env.iss_queue_env import EnvError
from suites.backend.fp_region.testbenches.iq_falu_fmul_fcvt_fcmp.env.transactions import CycleSnapshot, make_enq_fields


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


ENQ_PAYLOAD = make_enq_fields(
    fuType=0x00000004,
    opcode=0x21,
    src12Rev=0,
    srcType_0=0,
    srcType_1=0,
    srcType_2=0,
    uopIdx=2,
    gpWen=1,
    fpWen=0,
    frm=0,
    fflagsWen=0,
    latency=2,
    robIdx_flag=0,
    robIdx_value=5,
    robIdx_isFormer=0,
    chanelIdx=1,
    psrc_0=1,
    psrc_1=2,
    psrc_2=3,
    pdest=9,
    srcState_0=0,
    srcState_1=0,
    srcState_2=0,
)


async def test_reset_then_single_enqueue(iq_falu_fmul_fcvt_fcmp__env):
    """Legal: reset clears state, one legal offer is observed in occupancy."""
    env = iq_falu_fmul_fcvt_fcmp__env
    await env.reset()
    assert env.latest is not None
    assert env.latest.valid_num() == 0
    assert not env.latest.deq_valid()

    txn = await env.offer(0, **ENQ_PAYLOAD)
    await env.cycle(4)

    assert env.latest is not None
    # No response/flush/cancel was injected, so accepted offers stay occupied.
    env.checker.check_occupancy(
        env.latest, expected=env.checker.expected_occupancy(), context="single-enqueue"
    )
    assert env.checker.expected_occupancy() == 1
    assert txn.seq == 1

    result = await env.finish(observe_cycles=1)
    assert result.accepted == 1
    assert result.issued == 0
    assert result.completed == 0
    assert result.outstanding == 1
    assert result.coverage_errors == []


async def test_dual_channel_enqueue_identity(iq_falu_fmul_fcvt_fcmp__env):
    """Two channels in the same cycle keep distinct input identities."""
    env = iq_falu_fmul_fcvt_fcmp__env
    await env.reset()
    txn0 = await env.offer(0, **ENQ_PAYLOAD)
    txn1 = await env.offer(1, **dict(ENQ_PAYLOAD, robIdx_value=7, pdest=10))
    await env.cycle(4)
    assert env.checker.expected_occupancy() == 2
    env.checker.check_occupancy(
        env.latest, expected=2, context="dual-channel"
    )
    assert txn0.identity() != txn1.identity()
    result = await env.finish()
    assert result.outstanding == 2
    assert result.coverage_errors == []


async def test_negative_occupancy_expected_is_rejected_at_comparison(iq_falu_fmul_fcvt_fcmp__env):
    """Negative control: a wrong expected must fail in the checker, not setup."""
    env = iq_falu_fmul_fcvt_fcmp__env
    await env.reset()
    await env.offer(0, **ENQ_PAYLOAD)
    await env.cycle(4)
    with pytest.raises(CheckFailure) as excinfo:
        env.checker.check_occupancy(env.latest, expected=0, context="negative-control")
    message = str(excinfo.value)
    assert "expected out_validNum=0" in message
    assert "observed 1" in message


async def test_negative_deq_payload_identity_is_rejected(iq_falu_fmul_fcvt_fcmp__env):
    """Negative control: unmatched deq payload must fail the identity check."""
    env = iq_falu_fmul_fcvt_fcmp__env
    await env.reset()
    await env.offer(0, **ENQ_PAYLOAD)
    await env.cycle(3)
    base = env.latest
    fake_deq = dict(base.deq)
    fake_deq["valid"] = 1
    fake_deq["fuType"] = 0x00000008  # not the offered payload
    fake = CycleSnapshot(
        tick=base.tick,
        inputs=base.inputs,
        deq=fake_deq,
        status=base.status,
        wb_busy_int=base.wb_busy_int,
        wb_busy_fp=base.wb_busy_fp,
    )
    with pytest.raises(CheckFailure) as excinfo:
        env.checker.check_deq_payload(fake)
    assert "does not match any outstanding offered identity" in str(excinfo.value)


async def test_illegal_offer_valid_rejected(iq_falu_fmul_fcvt_fcmp__env):
    """The env boundary rejects the caller supplying valid explicitly."""
    env = iq_falu_fmul_fcvt_fcmp__env
    await env.reset()
    with pytest.raises(EnvError):
        await env.offer(0, valid=1, **ENQ_PAYLOAD)
