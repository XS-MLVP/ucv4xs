"""Check leaf environment behavior and coverage sampling controls."""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.stash_prefetcher.checker import ContractViolation
from suites.cache.l2.testbenches.stash_prefetcher.coverage import Coverage, Edge, check_isolated_sampling
from suites.cache.l2.testbenches.stash_prefetcher.transactions import Cycle, Hint, ResponseProbe


ADDRESS_A = 0x1234_5600
ADDRESS_B = 0x4321_2200


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_all_channels_share_one_edge(stash_prefetcher_env):
    offered = await stash_prefetcher_env.cycle(Cycle(hint=Hint(ADDRESS_A, 1, expected_id=0)))
    assert offered.before.hint
    assert offered.accepted is None
    assert offered.after.tx["addr"] == ADDRESS_A

    first = await stash_prefetcher_env.cycle(Cycle(
        hint=Hint(ADDRESS_B, 2, expected_id=1),
        accept_uid=1,
        response=ResponseProbe(0, valid=True),
    ))
    assert first.before.cycle == offered.before.cycle + 1
    assert first.before.hint and first.before.tx_fire and first.before.rsp_valid
    assert not first.before.rsp_ready
    assert first.after.rsp_ready
    assert first.accepted.uid == 1 and first.completed is None

    second = await stash_prefetcher_env.cycle(Cycle(accept_uid=2, response=first.accepted))
    assert second.before.cycle == first.before.cycle + 1
    assert second.before.tx_fire and second.before.rsp_fire
    assert second.completed == first.accepted
    assert second.accepted.uid == 2 and second.accepted.txn_id == 1
    assert not second.after.rsp_ready

    alias = await stash_prefetcher_env.cycle(Cycle(response=ResponseProbe(0x011, valid=True)))
    assert alias.before.rsp_id == 0x011
    assert not alias.before.rsp_ready and alias.completed is None
    reply = await stash_prefetcher_env.cycle(Cycle(response=second.accepted))
    assert reply.completed == second.accepted
    await stash_prefetcher_env.finish(timeout_cycles=16, observe_cycles=16)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.parametrize(
    ("wrong", "diagnostic"),
    [
        ({"expected_addr": ADDRESS_B, "expected_id": 0}, "addr"),
        ({"expected_id": 0x100}, "txnID"),
    ],
    ids=("wrong_address", "wrong_full_id"),
)
async def test_field_comparison_rejects_wrong_expected(stash_prefetcher_env, wrong, diagnostic):
    offered = await stash_prefetcher_env.cycle(Cycle(hint=Hint(ADDRESS_A, 10, **wrong)))
    assert offered.before.hint and offered.accepted is None
    with pytest.raises(ContractViolation, match=r"request fields for UID 10") as error:
        await stash_prefetcher_env.cycle(Cycle(accept_uid=10))
    assert diagnostic in str(error.value)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_backpressure_preserves_pending_uid_and_budget(stash_prefetcher_env):
    offered = await stash_prefetcher_env.cycle(Cycle(hint=Hint(ADDRESS_A, 20, expected_id=0), tx_ready=False))
    stalled = await stash_prefetcher_env.cycle(Cycle(tx_ready=False))
    assert offered.before.hint and stalled.accepted is None
    assert stalled.before.tx["addr"] == ADDRESS_A and not stalled.before.tx_fire
    with pytest.raises(ContractViolation, match=r"pending UIDs=\(20,\)"):
        await stash_prefetcher_env.finish(timeout_cycles=4)
    with pytest.raises(ContractViolation, match="UID 20 did not reach request acceptance"):
        await stash_prefetcher_env.wait_for_accept(20, timeout_cycles=0)
    accepted = await stash_prefetcher_env.wait_for_accept(20, timeout_cycles=1)
    assert accepted.uid == 20
    assert (await stash_prefetcher_env.cycle(Cycle(response=accepted))).completed == accepted
    await stash_prefetcher_env.finish(timeout_cycles=2, observe_cycles=2)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_missing_and_duplicate_response_detected_at_distinct_checks(stash_prefetcher_env):
    await stash_prefetcher_env.cycle(Cycle(hint=Hint(ADDRESS_A, 30, expected_id=0)))
    sent = await stash_prefetcher_env.cycle(Cycle(accept_uid=30))
    assert sent.accepted.uid == 30
    assert sent.after.tx is None and sent.after.rsp_ready
    with pytest.raises(ContractViolation, match=r"response UIDs=\(30,\)"):
        await stash_prefetcher_env.finish(timeout_cycles=3, observe_cycles=2)
    done = await stash_prefetcher_env.cycle(Cycle(response=sent.accepted))
    assert done.before.cycle == sent.before.cycle + 1
    assert done.completed == sent.accepted
    with pytest.raises(ContractViolation, match="response owner is stale"):
        await stash_prefetcher_env.cycle(Cycle(response=sent.accepted))
    quiet = await stash_prefetcher_env.cycle(Cycle(forbid_tx=True))
    assert quiet.before.cycle == done.before.cycle + 1
    await stash_prefetcher_env.finish(timeout_cycles=2, observe_cycles=2)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_reset_cancellation_does_not_settle_new_epoch(stash_prefetcher_env):
    await stash_prefetcher_env.cycle(Cycle(hint=Hint(ADDRESS_A, 40, expected_id=0)))
    old = (await stash_prefetcher_env.cycle(Cycle(accept_uid=40))).accepted
    with pytest.raises(ContractViolation, match="reset cancellation plan"):
        await stash_prefetcher_env.assert_reset()
    asserted = await stash_prefetcher_env.assert_reset(cancel_uids=(40,))
    assert asserted.reset and asserted.tx is None and not asserted.rsp_ready
    await stash_prefetcher_env.cycle(Cycle(tx_ready=False, hint=Hint(ADDRESS_A, 41)))
    await stash_prefetcher_env.release_reset()
    await stash_prefetcher_env.cycle(Cycle(hint=Hint(ADDRESS_B, 42, expected_id=0)))
    new = (await stash_prefetcher_env.cycle(Cycle(accept_uid=42))).accepted
    assert new.epoch == old.epoch + 1 and new.txn_id == old.txn_id
    with pytest.raises(ContractViolation, match="response owner is stale"):
        await stash_prefetcher_env.cycle(Cycle(response=old))
    assert (await stash_prefetcher_env.cycle(Cycle(response=new))).completed == new
    await stash_prefetcher_env.finish(timeout_cycles=2, observe_cycles=2)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_coverage_adapter_isolated():
    check_isolated_sampling()

    # Synthetic response-source history. An owned response at this native
    # leaf is ready on first presentation, so waiting is an adapter control.
    coverage = Coverage(capture=False)
    group = coverage.groups["G-LEAF-RSP"]
    request = Edge(
        cycle=4, reset=False, hint_valid=False, hint_enable=False, hint_addr=0,
        tx_ready=True, tx={"addr": ADDRESS_A, "txnID": 3},
        rsp_valid=False, rsp_ready=False, rsp_id=0,
    )
    waiting = replace(request, cycle=5, tx=None, rsp_valid=True, rsp_id=3)
    still_waiting = replace(waiting, cycle=6)
    consumed = replace(still_waiting, cycle=7, rsp_ready=True)

    def source_hits():
        point = next(point for point in group.report()["points"] if point["name"] == "source_checked")
        return point["counts"]["owned_consumed_once"]

    for changed in (
        replace(still_waiting, rsp_id=0x803),
        replace(still_waiting, rsp_valid=False),
    ):
        coverage.sample_source_compared(
            request, (waiting, changed, consumed), owned_once=True, stable_through_consume=True,
        )
        assert source_hits() == 0

    coverage.sample_source_compared(
        request, (waiting, still_waiting, consumed), owned_once=True, stable_through_consume=True,
    )
    assert source_hits() == 1


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_comparison_exception_releases_environment(stash_prefetcher_native_dut):
    from suites.cache.l2.testbenches.stash_prefetcher.env import environment

    with pytest.raises(ContractViolation, match="request fields for UID 50"):
        async with environment(stash_prefetcher_native_dut, capture=False) as agent:
            await agent.cycle(Cycle(hint=Hint(ADDRESS_A, 50, expected_addr=ADDRESS_B)))
            await agent.cycle(Cycle(accept_uid=50))

    # Re-enter on the same native clock, so a leaked adapter claim or clock
    # lease fails setup here. The prior mismatch still reached the caller.
    async with environment(stash_prefetcher_native_dut, capture=False) as agent:
        await agent.cycle(Cycle(hint=Hint(ADDRESS_B, 51, expected_id=0)))
        accepted = (await agent.cycle(Cycle(accept_uid=51))).accepted
        assert (await agent.cycle(Cycle(response=accepted))).completed == accepted
        await agent.finish(timeout_cycles=2, observe_cycles=2)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.parametrize(
    ("factory", "fields", "error", "diagnostic"),
    [
        (Hint, {"uid": 1}, TypeError, "addr"),
        (Hint, {"addr": 0}, ValueError, "planned UID"),
        (Hint, {"addr": 0, "uid": 1, "address": 0}, TypeError, "address"),
        (Hint, {"addr": True, "uid": 1}, ValueError, "64-bit"),
        (Hint, {"addr": 1 << 64, "uid": 1}, ValueError, "64-bit"),
        (Hint, {"addr": 0, "uid": 1, "valid": 1}, ValueError, "must be bool"),
        (ResponseProbe, {"txn_id": 1 << 12}, ValueError, "12-bit"),
        (Cycle, {"response": {"txn_id": 0}}, TypeError, "Accepted receipt"),
        (Cycle, {"tx_ready": False, "accept_uid": 1}, ValueError, "TX permission"),
    ],
    ids=("missing-address", "missing-uid", "unknown-field", "boolean-address",
         "address-width", "integer-valid", "response-width", "untyped-response",
         "accept-without-permission"),
)
def test_transaction_input_validation(factory, fields, error, diagnostic):
    with pytest.raises(error, match=diagnostic):
        factory(**fields)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_public_api_separates_sampled_sent_and_completed(stash_prefetcher_env):
    start = await stash_prefetcher_env.cycle(Cycle(forbid_tx=True))
    for invalid, diagnostic in (
        (Hint(ADDRESS_A | 1, 60, expected_id=0), "64-byte aligned"),
        (Hint(ADDRESS_A | (1 << 48), 60, expected_id=0), "48-bit"),
        (Hint(ADDRESS_A, 60), "expected leaf ID"),
    ):
        with pytest.raises(ValueError, match=diagnostic):
            await stash_prefetcher_env.offer(invalid)
    with pytest.raises(ContractViolation, match="not pending before request acceptance"):
        await stash_prefetcher_env.cycle(Cycle(hint=Hint(ADDRESS_A, 60, expected_id=0), accept_uid=60))

    offered = await stash_prefetcher_env.offer(Hint(ADDRESS_A, 60, expected_id=0))
    assert offered.sampled is not None
    assert offered.sampled.cycle == start.before.cycle + 1
    assert (offered.sampled.uid, offered.sampled.addr) == (60, ADDRESS_A)
    assert offered.accepted is None and offered.completed is None
    assert not offered.before.tx_fire

    sent = await stash_prefetcher_env.wait_for_accept(60, timeout_cycles=1)
    assert sent.cycle == offered.sampled.cycle + 1
    assert (sent.uid, sent.epoch, sent.txn_id) == (60, offered.sampled.epoch, 0)
    assert sent.fields["addr"] == ADDRESS_A

    with pytest.raises(TypeError, match="Accepted receipt"):
        await stash_prefetcher_env.respond(offered.sampled)
    with pytest.raises(ContractViolation, match="would consume an owned ID"):
        await stash_prefetcher_env.cycle(Cycle(response=ResponseProbe(0, valid=True)))
    with pytest.raises(ContractViolation, match=r"response UIDs=\(60,\)"):
        await stash_prefetcher_env.finish(timeout_cycles=16, observe_cycles=16)

    replied = await stash_prefetcher_env.respond(sent)
    assert replied.before.cycle == sent.cycle + 1
    assert replied.before.rsp_fire and not replied.after.rsp_ready
    assert replied.sampled is None and replied.completed is sent
    with pytest.raises(ContractViolation, match="response owner is stale"):
        await stash_prefetcher_env.respond(sent)
    await stash_prefetcher_env.finish(timeout_cycles=16, observe_cycles=16)
