"""Environment positive and negative self-checks for MissTrack (stage 8.7).

These tests verify the environment fixture, driver, monitor, checker and
completion path themselves.  They are marked selftest/envcheck and do not
count as DUT functional scenario credit.
"""

import pytest

from checker import (
    CycleCheckError,
    CycleChecker,
    MissTrackReferenceModel,
    OutstandingObligationError,
)
from transactions import CycleInput, CycleSnapshot, dcache_idx


ADDR_A = 0x1234560
ADDR_B = 0x1234060
ADDR_C = 0x2ABCDE0
ADDR_MISS = 0x3DEF120


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_legal_sampling_comparison_and_completion(env):
    await env.reset()

    # Install ADDR_A in slot 0 (single request also fixes RR lastGrant=0).
    install_result = await env.install(ADDR_A, 0b0001)
    assert install_result.snapshot.inputs.install_valid == 1
    assert install_result.snapshot.inputs.install_vaddr == ADDR_A
    assert install_result.snapshot.inputs.install_way == 0b0001

    # Query lane0 hit: the query edge snapshot still shows the previous
    # response; the t+1 snapshot shows the hit response io_spec_0=0.
    query_result = await env.query(0, ADDR_A)
    assert query_result.snapshot.spec == (0, 0, 0)
    hit_obs = await env.idle(1)
    assert hit_obs[0].snapshot.spec == (0, 0, 0)
    assert hit_obs[0].snapshot.inputs.s0_valid == (0, 0, 0)

    # Query lane0 miss and lane1 hit in the same cycle: both lanes are
    # captured and compared on the same snapshots.
    mixed = CycleInput(
        s0_valid=(1, 1, 0),
        s0_vaddr=(ADDR_MISS, ADDR_A, 0),
    )
    await env.step(mixed)
    mixed_obs = await env.idle(1)
    assert mixed_obs[0].snapshot.spec == (1, 0, 0)

    # Clear gates the response combinationally on the clear-edge snapshot:
    # a miss query that would respond 1 is forced to 0 when clear=1.
    await env.query(2, ADDR_MISS)
    clear_result = await env.clear()
    assert clear_result.snapshot.spec == (0, 0, 0)
    assert clear_result.snapshot.inputs.clear == 1

    # After clear the table is empty, so querying ADDR_A is now a miss.
    await env.query(0, ADDR_A)
    after_clear = await env.idle(1)
    assert after_clear[0].snapshot.spec == (1, 0, 0)

    # Train ADDR_C on lane 1 via s2 then check hit on lane1 and miss on lane0
    # in the same cycle.
    await env.train(1, ADDR_C, 0b0100)
    await env.query(0, ADDR_C)
    trained_hit = await env.idle(1)
    await env.step(
        CycleInput(s0_valid=(1, 1, 0), s0_vaddr=(ADDR_MISS, ADDR_C, 0))
    )
    trained_obs = await env.idle(1)
    assert trained_obs[0].snapshot.spec == (1, 0, 0)
    assert trained_hit[0].snapshot.spec == (0, 0, 0)

    # Invalidate the trained entry -> query becomes a miss.
    await env.invalidate(dcache_idx(ADDR_C), 0b0100)
    await env.query(0, ADDR_C)
    invalidated = await env.idle(1)
    assert invalidated[0].snapshot.spec == (1, 0, 0)

    summary = await env.finish(timeout_cycles=100, observe_cycles=0)
    assert summary["pending_queries"] == ()
    assert summary["checked_cycles"] >= 12
    assert summary["open_cycles"] == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_async_reset_pulse_checks_combinational_output(env):
    await env.reset()
    await env.install(ADDR_A, 0b0001)
    await env.query(0, ADDR_A)
    await env.idle(1)

    snapshot = await env.async_reset_pulse()
    assert snapshot.spec == (0, 0, 0)
    assert snapshot.inputs.reset == 1
    assert env.checker.checked_cycles == 4

    # After asynchronous reset release the table is empty.
    await env.query(0, ADDR_A)
    after_reset = await env.idle(1)
    assert after_reset[0].snapshot.spec == (1, 0, 0)
    summary = await env.finish(timeout_cycles=50, observe_cycles=0)
    assert summary["async_reset_checks"] == 1


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_finish_rejects_unsettled_query_then_succeeds(env):
    await env.reset()
    await env.query(0, ADDR_A)

    with pytest.raises(OutstandingObligationError) as excinfo:
        await env.finish(timeout_cycles=20, observe_cycles=0)
    assert "lanes=(0,)" in str(excinfo.value)

    # finish error must not seal or alter the checker: an actual observation
    # cycle settles the pending query and finish then passes.
    assert env.checker.checked_cycles == 2
    await env.idle(1)
    summary = await env.finish(timeout_cycles=20, observe_cycles=0)
    assert summary["pending_queries"] == ()
    assert summary["completed_queries"] == 1


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_rejects_single_wrong_spec_bit_without_state_advance():
    model = MissTrackReferenceModel()
    checker = CycleChecker(model)
    # Fresh model expects io_spec=0; flip one lane to 1.
    wrong = CycleSnapshot(
        inputs=CycleInput(s0_valid=(1, 0, 0), s0_vaddr=(ADDR_A, 0, 0)),
        spec=(1, 0, 0),
        tick=10,
        phase="RISING_STABLE",
    )
    with pytest.raises(CycleCheckError) as excinfo:
        checker.check_and_advance(wrong)
    message = str(excinfo.value)
    assert "io_spec mismatch" in message
    assert "expected one of" in message
    assert checker.checked_cycles == 0
    assert model.applied_cycles == 0

    correct = CycleSnapshot(
        inputs=CycleInput(s0_valid=(1, 0, 0), s0_vaddr=(ADDR_A, 0, 0)),
        spec=(0, 0, 0),
        tick=10,
        phase="RISING_STABLE",
    )
    assert checker.check_and_advance(correct) == ((0, 0, 0),)
    assert checker.checked_cycles == 1


@pytest.mark.selftest
@pytest.mark.envcheck
def test_transaction_validation_rejects_truncated_or_invalid_fields():
    with pytest.raises(ValueError):
        CycleInput(s0_vaddr=(1 << 50, 0, 0))
    with pytest.raises(ValueError):
        CycleInput(install_way=0x10)
    with pytest.raises(ValueError):
        CycleInput(s0_valid=(1, 2, 0))
    with pytest.raises(ValueError):
        CycleInput(clear=2)
    with pytest.raises(TypeError):
        CycleInput(install_vaddr="not-an-int")
