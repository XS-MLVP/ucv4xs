"""One native leaf transaction through the public API, with fixed expectations."""

import pytest

from suites.cache.l2.testbenches.l_credit2_decoupled.transactions import Flit


# Verification spec, "基础 API 测试的单笔历史". The input and the fourteen
# expected output fields are frozen before the first transaction.
FLIT = Flit(
    0x602580000000000857292D402C019,
    (0x9, 0x401, 0x805, 0x25A, 0x5CA, 1, 0x100000000001, 1, 0, 1, 0, 1, 0x101, 0),
)
# Separate RAM layout from the design spec's port table.
RAM_WORD = 0x4C018054B4B94180000000000D602


@pytest.mark.api
@pytest.mark.scenario("CASE-ACCEPT", "CASE-NORMAL", "CASE-RECLAIM")
@pytest.mark.uncertain(
    reason=(
        "The frozen single-flit history checks the API's sampling and UID obligations. "
        "The native credit, acceptance, field mapping and reclaim rules still use "
        "leaf implementation sources (OPEN-SPEC-01, OPEN-VERIFY-01)."
    ),
    reference="docs/spec/verification/l_credit2_decoupled.md#基础-api-测试的单笔历史",
)
async def test_single_flit_uses_registered_credit_and_completes(l_credit2_decoupled_env):
    """Check the first presentation on the write edge and delivery on the next edge."""
    initial = l_credit2_decoupled_env.latest
    assert not initial.reset and not initial.grant and not initial.valid
    assert initial.reclaim and initial.queue.inflight == 0
    assert l_credit2_decoupled_env.pending == l_credit2_decoupled_env.ledger == ()

    grant = await l_credit2_decoupled_env.cycle(link_state=2)
    assert grant.before.link_state == 2
    assert not grant.flit_driven and grant.offered is None
    assert not grant.before.grant and grant.before.queue.inflight == 0
    assert not grant.before.valid and grant.before.reclaim
    assert grant.after.grant and grant.after.queue.inflight == 1
    assert not grant.after.reclaim and not grant.after.valid
    assert l_credit2_decoupled_env.pending == l_credit2_decoupled_env.ledger == ()

    granted_cycle = l_credit2_decoupled_env.cycle_count
    disabled = await l_credit2_decoupled_env.set_controls(link_state=0)
    assert l_credit2_decoupled_env.cycle_count == granted_cycle
    assert (disabled.tick, disabled.clock) == (grant.after.tick, grant.after.clock)
    assert disabled.link_state == 0 and disabled.grant and disabled.queue.inflight == 1

    write = await l_credit2_decoupled_env.cycle(FLIT, ready=True)
    assert write.before.link_state == 0 and write.before.grant
    assert write.flit_driven and write.before.flit_word == FLIT.word
    assert write.before.queue.inflight == 1 and write.ingress_eligible is True
    observed = write.before.queue
    assert (observed.accept, observed.request, observed.write) == (1, 1, 1)
    assert observed.write_data == RAM_WORD
    assert observed.read == 0
    assert write.before.ready and not write.before.valid and write.before.fields is None
    assert write.completed is write.zero_removed is write.rejected is None
    assert not write.after.grant and write.after.queue.inflight == 0 and write.after.reclaim

    # Read the fixed post-write sample, then compare the separate transfer sample.
    assert write.after.valid and write.after.fields == FLIT.fields
    assert write.after.raw_opcode == 0x01
    uid = write.offered
    assert uid is not None and uid.ordinal == 1 and write.accepted == uid
    assert l_credit2_decoupled_env.pending == (uid,) and l_credit2_decoupled_env.ledger == ((uid, "accepted"),)

    delivery = await l_credit2_decoupled_env.cycle()
    assert delivery.cycle == write.cycle + 1
    assert not delivery.flit_driven and delivery.offered is delivery.accepted is None
    assert delivery.before.valid and delivery.before.ready
    assert delivery.before.fields == FLIT.fields and delivery.before.queue.read == 1
    assert delivery.completed == uid and delivery.zero_removed is None
    assert not delivery.after.valid and not delivery.after.grant and delivery.after.reclaim
    assert delivery.after.queue.inflight == 0
    assert l_credit2_decoupled_env.pending == () and l_credit2_decoupled_env.ledger == ((uid, "completed"),)

    # Zero drain budget makes any outstanding obligation fail immediately.
    # The production checker compares both quiet tail edges inside finish.
    await l_credit2_decoupled_env.finish(timeout_cycles=0, observe_cycles=2)
    assert l_credit2_decoupled_env.cycle_count == delivery.cycle + 2
    assert l_credit2_decoupled_env.pending == () and l_credit2_decoupled_env.ledger == ((uid, "completed"),)
    tail = l_credit2_decoupled_env.latest
    assert not tail.reset and tail.link_state == 0 and tail.ready
    assert not tail.flit_valid and not tail.valid and not tail.grant and tail.reclaim
    assert tail.queue.inflight == 0 and tail.queue.read == tail.queue.write == 0
