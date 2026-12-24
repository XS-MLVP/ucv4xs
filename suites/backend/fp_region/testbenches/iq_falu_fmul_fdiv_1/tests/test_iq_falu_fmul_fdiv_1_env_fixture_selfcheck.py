"""Positive and single-error controls for the environment facilities (stage 8.7).

Positive controls prove the real interaction path (drive -> edge -> same-edge
snapshot -> independent check -> clean finish).  Negative controls inject exactly
one fault and assert it is caught at the intended checkpoint (comparator, finish
obligation, or bundle/driver boundary) rather than being masked by a setup error
or a green exit.  These are environment self-checks: ``selftest`` + ``envcheck``,
no DUT functional-pass credit.
"""

import pytest

from suites.backend.fp_region.testbenches.iq_falu_fmul_fdiv_1.checker import CheckerError, CheckerIncomplete
from suites.backend.fp_region.testbenches.iq_falu_fmul_fdiv_1.env import EnvError
from suites.backend.fp_region.testbenches.iq_falu_fmul_fdiv_1.env.bundle import BundleContractError
from suites.backend.fp_region.testbenches.iq_falu_fmul_fdiv_1.transactions import EnqRequest


def _request(**overrides):
    base = dict(
        pdest=0x5A,
        psrc=(1, 2, 3),
        srcState=(1, 1, 1),
        uopIdx=3,
        fuType=0,
        latency=2,
    )
    base.update(overrides)
    return EnqRequest(**base)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_positive_enqueue_issue_payload_and_finish(iq_falu_fmul_fdiv_1__env):
    env = iq_falu_fmul_fdiv_1__env
    await env.offer_enq("enq_0", _request())
    env.checker.expect(
        {
            "bits.pdest": 0x5A,
            "bits.psrc_0": 1,
            "bits.psrc_1": 2,
            "bits.psrc_2": 3,
            "bits.uopIdx": 3,
            "bits.latency": 2,
        },
        label="enq0-payload",
    )
    snapshot = await env.receive(timeout_cycles=10)
    env.checker.check(snapshot.deq)
    assert snapshot.status["validNum"] == 1
    await env.finish(observe_cycles=1)
    assert env.checker.checked == 1
    assert env.checker.outstanding == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_positive_snapshot_covers_all_output_channels(iq_falu_fmul_fdiv_1__env):
    env = iq_falu_fmul_fdiv_1__env
    snapshot = env.current()
    assert set(snapshot.deq) == {"valid", "bits"}
    assert {"canAccept", "validNum"} <= set(snapshot.status)
    assert {"valid", "bits", "nonFixedLatFu"} <= set(snapshot.busy)
    assert snapshot.status["validNum"] == 0
    assert snapshot.status["canAccept"] == 1


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_positive_reset_clears_occupied_state(iq_falu_fmul_fdiv_1__env):
    env = iq_falu_fmul_fdiv_1__env
    await env.offer_enq("enq_0", _request(pdest=0x11))
    occupied = await env.step(1)
    assert occupied.status["validNum"] == 1
    while env.monitor.pop_deq() is not None:
        pass
    await env.reset()
    cleared = env.current()
    assert cleared.status["validNum"] == 0
    assert cleared.deq["valid"] == 0
    assert cleared.status["canAccept"] == 1
    await env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_negative_wrong_expected_field_is_rejected(iq_falu_fmul_fdiv_1__env):
    env = iq_falu_fmul_fdiv_1__env
    await env.offer_enq("enq_0", _request(pdest=0x5A))
    env.checker.expect({"bits.pdest": 0x00}, label="wrong-pdest")
    snapshot = await env.receive(timeout_cycles=10)
    with pytest.raises(CheckerError) as error:
        env.checker.check(snapshot.deq)
    assert "bits.pdest" in str(error.value)
    assert env.checker.checked == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_negative_unexpected_deq_is_rejected(iq_falu_fmul_fdiv_1__env):
    env = iq_falu_fmul_fdiv_1__env
    await env.offer_enq("enq_0", _request())
    snapshot = await env.receive(timeout_cycles=10)
    with pytest.raises(CheckerError) as error:
        env.checker.check(snapshot.deq)
    assert "no expectation" in str(error.value)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_negative_unmatched_expectation_blocks_finish(iq_falu_fmul_fdiv_1__env):
    env = iq_falu_fmul_fdiv_1__env
    await env.offer_enq("enq_0", _request())
    env.checker.expect({"bits.pdest": 0x5A}, label="never-checked")
    await env.receive(timeout_cycles=10)
    with pytest.raises(CheckerIncomplete) as error:
        await env.finish()
    assert "never-checked" in str(error.value)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_negative_unconsumed_deq_blocks_finish(iq_falu_fmul_fdiv_1__env):
    env = iq_falu_fmul_fdiv_1__env
    await env.offer_enq("enq_0", _request())
    await env.step(1)
    assert env.monitor.pending_deq >= 1
    with pytest.raises(EnvError) as error:
        await env.finish()
    assert "not consumed" in str(error.value)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_negative_driver_rejects_unknown_or_non_driver_channel(iq_falu_fmul_fdiv_1__env):
    env = iq_falu_fmul_fdiv_1__env
    with pytest.raises(BundleContractError) as unknown:
        env.driver.drive("enq_0", {"bits.notAField": 1})
    assert "bits.notAField" in str(unknown.value)
    with pytest.raises(BundleContractError) as overflow:
        env.driver.drive("enq_0", {"bits.fuType": 1 << 40})
    assert "bits.fuType" in str(overflow.value)
    with pytest.raises(BundleContractError) as monitor_channel:
        env.driver.drive("deq", {"valid": 1})
    assert "deq" in str(monitor_channel.value)
