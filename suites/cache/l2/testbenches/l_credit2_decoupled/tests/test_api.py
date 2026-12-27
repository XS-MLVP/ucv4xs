"""Real native LCredit2Decoupled transaction-API scenarios.

The frozen input and expected field vector come from the verification
specification.  The DUT remains characterized by inferred candidate rules:
matching this API history never closes the missing external protocol contracts.
"""

from dataclasses import replace

import pytest
from toffee import ScoreboardMismatch

from suites.cache.l2.testbenches.l_credit2_decoupled.checker import OutstandingTransactions
from suites.cache.l2.testbenches.l_credit2_decoupled.env import open_environment
from suites.cache.l2.testbenches.l_credit2_decoupled.transactions import Flit


# Verification spec, section 4a "基础 API 的最小固定历史与独立判据".
# The raw input word and the fourteen expected fields are frozen independently.
FLIT = Flit(
    0x602580000000000857292D402C019,
    (0x9, 0x401, 0x805, 0x25A, 0x5CA, 0x01, 0x100000000001,
     1, 0, 1, 0, 1, 0x101, 0),
)
# Separate field-concatenation order used by the queue RAM.
RAM_WORD = 0x4C018054B4B94180000000000D602


@pytest.mark.api
@pytest.mark.scenario(
    "CASE-GRANT",
    "CASE-ACCEPT",
    "CASE-NORMAL",
    "CASE-RECLAIM",
)
async def test_single_flit_uses_registered_credit_and_completes(l_credit2_decoupled_env):
    """Check grant, pre-edge acceptance, first presentation, transfer and tail."""
    initial = l_credit2_decoupled_env.latest
    assert not l_credit2_decoupled_env.missing_observations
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
    assert disabled.link_state == 0 and disabled.grant
    assert disabled.queue.inflight == 1 and not disabled.valid

    write = await l_credit2_decoupled_env.cycle(FLIT, ready=True)
    assert write.before.link_state == 0 and write.before.grant
    assert write.flit_driven and write.before.flit_word == FLIT.word
    assert write.before.queue.inflight == 1
    assert write.ingress_eligible is True
    observed = write.before.queue
    assert (observed.accept, observed.request, observed.write) == (1, 1, 1)
    assert observed.write_data == RAM_WORD
    assert observed.read == 0
    assert write.before.ready and not write.before.valid
    assert write.before.fields is None
    assert write.completed is write.zero_removed is write.rejected is None
    assert not write.after.grant and write.after.queue.inflight == 0
    assert write.after.reclaim and write.after.valid
    assert write.after.fields == FLIT.fields
    assert write.after.raw_opcode == FLIT.opcode == 0x01

    uid = write.offered
    assert uid is not None and uid.epoch == 1 and uid.ordinal == 1
    assert write.accepted == uid
    assert l_credit2_decoupled_env.pending == (uid,)
    assert l_credit2_decoupled_env.ledger == ((uid, "accepted"),)

    delivery = await l_credit2_decoupled_env.cycle()
    assert delivery.cycle == write.cycle + 1
    assert not delivery.flit_driven
    assert delivery.offered is delivery.accepted is None
    assert delivery.before.valid and delivery.before.ready
    assert delivery.before.fields == FLIT.fields
    assert delivery.before.queue.read == 1
    assert delivery.completed == uid and delivery.zero_removed is None
    assert not delivery.after.valid and not delivery.after.grant
    assert delivery.after.reclaim and delivery.after.queue.inflight == 0
    assert l_credit2_decoupled_env.pending == ()
    assert l_credit2_decoupled_env.ledger == ((uid, "completed"),)

    await l_credit2_decoupled_env.finish(timeout_cycles=0, observe_cycles=2)
    assert l_credit2_decoupled_env.cycle_count == delivery.cycle + 2
    assert l_credit2_decoupled_env.pending == ()
    assert l_credit2_decoupled_env.ledger == ((uid, "completed"),)
    tail = l_credit2_decoupled_env.latest
    assert not tail.reset and tail.link_state == 0 and tail.ready
    assert not tail.flit_valid and not tail.valid
    assert not tail.grant and tail.reclaim
    assert tail.queue.inflight == 0 and tail.queue.count == 0


@pytest.mark.api
@pytest.mark.scenario("CASE-DELIVERY-FIELDS")
async def test_wrong_frozen_qos_is_rejected_at_first_presentation(l_credit2_decoupled_native_dut):
    """Flip only expected QoS while retaining the real raw input word."""
    wrong = replace(FLIT, fields=(FLIT.fields[0] ^ 1, *FLIT.fields[1:]))
    async with open_environment(l_credit2_decoupled_native_dut, capture=True) as probe:
        await probe.cycle(link_state=2)
        await probe.set_controls(link_state=0)
        with pytest.raises(
            ScoreboardMismatch, match=r"post-edge CK-DELIVER .*fields"
        ):
            await probe.cycle(wrong, ready=True)

        assert probe.latest.valid
        assert probe.latest.fields == FLIT.fields
        assert probe.latest.queue.count == 1
        assert probe.latest.queue.write_address == 1
        assert len(probe.pending) == 1
        uid = probe.pending[0]
        assert dict(probe.ledger)[uid] == "accepted"

    # The intentionally failed comparison poisons that checker's committed
    # model.  A fresh reset interval proves the native DUT can be reopened and
    # bounded cleanup does not depend on reusing the failed ledger.
    async with open_environment(l_credit2_decoupled_native_dut, capture=True) as clean:
        assert not clean.latest.reset and not clean.latest.valid
        assert clean.pending == clean.ledger == ()
        await clean.finish(timeout_cycles=0, observe_cycles=2)


@pytest.mark.api
@pytest.mark.scenario("CASE-NORMAL")
async def test_stalled_uid_remains_accepted_when_finish_budget_expires(l_credit2_decoupled_env):
    """A bounded tail must preserve accepted debt until a real handshake."""
    await l_credit2_decoupled_env.cycle(link_state=2)
    await l_credit2_decoupled_env.set_controls(link_state=0, ready=False)
    accepted = await l_credit2_decoupled_env.cycle(FLIT, ready=False)
    assert accepted.accepted == accepted.offered
    uid = accepted.accepted
    assert uid is not None and l_credit2_decoupled_env.pending == (uid,)
    assert dict(l_credit2_decoupled_env.ledger)[uid] == "accepted"
    assert accepted.after.valid and accepted.after.fields == FLIT.fields

    before_finish = l_credit2_decoupled_env.cycle_count
    with pytest.raises(OutstandingTransactions, match="data outstanding"):
        await l_credit2_decoupled_env.finish(timeout_cycles=1, observe_cycles=2)
    assert l_credit2_decoupled_env.cycle_count == before_finish + 1
    assert l_credit2_decoupled_env.pending == (uid,)
    assert dict(l_credit2_decoupled_env.ledger)[uid] == "accepted"
    assert l_credit2_decoupled_env.latest.valid and l_credit2_decoupled_env.latest.fields == FLIT.fields

    await l_credit2_decoupled_env.set_controls(ready=True)
    await l_credit2_decoupled_env.finish(timeout_cycles=1, observe_cycles=2)
    assert l_credit2_decoupled_env.pending == ()
    assert dict(l_credit2_decoupled_env.ledger)[uid] == "completed"


@pytest.mark.api
@pytest.mark.scenario("CASE-ACCEPT-NO-CREDIT")
async def test_zero_balance_ordinary_submit_is_rejected_before_uid_or_edge(l_credit2_decoupled_env):
    """A normal offer without an old credit cannot allocate or advance."""
    initial = l_credit2_decoupled_env.latest
    before = l_credit2_decoupled_env.cycle_count
    with pytest.raises(ValueError, match="previously issued credit"):
        await l_credit2_decoupled_env.cycle(FLIT, link_state=2)
    assert l_credit2_decoupled_env.latest is initial
    assert l_credit2_decoupled_env.cycle_count == before
    assert l_credit2_decoupled_env.pending == l_credit2_decoupled_env.ledger == ()

    await l_credit2_decoupled_env.finish(timeout_cycles=0, observe_cycles=2)
    assert l_credit2_decoupled_env.cycle_count == before + 2
    assert l_credit2_decoupled_env.pending == l_credit2_decoupled_env.ledger == ()


@pytest.mark.api
@pytest.mark.scenario("CASE-ACCEPT-NO-CREDIT", "CASE-GRANT")
async def test_current_grant_cannot_authorize_probe_then_old_credit_succeeds(l_credit2_decoupled_env):
    """Contrast a zero-balance probe with a fresh region's pre-registered credit."""
    probe = await l_credit2_decoupled_env.cycle(FLIT, link_state=2, ready=True, no_credit_probe=True)
    assert probe.flit_driven and probe.before.flit_word == FLIT.word
    assert probe.ingress_eligible is False
    assert probe.offered == probe.rejected
    assert probe.accepted is None
    assert probe.after.grant and probe.after.queue.inflight == 1
    assert not probe.after.valid
    assert probe.before.queue.write == 0 and probe.after.queue.count == 0
    probe_uid = probe.rejected
    assert probe_uid is not None and probe_uid.epoch == 1
    assert dict(l_credit2_decoupled_env.ledger)[probe_uid] == "rejected"

    # Abandon the probe interval, including its current-edge grant.
    await l_credit2_decoupled_env.set_reset(True)
    await l_credit2_decoupled_env.cycle(link_state=2)
    await l_credit2_decoupled_env.set_reset(False)
    assert l_credit2_decoupled_env.latest.reclaim and l_credit2_decoupled_env.latest.queue.inflight == 0
    assert not l_credit2_decoupled_env.latest.grant and not l_credit2_decoupled_env.latest.valid

    old_grant = await l_credit2_decoupled_env.cycle(link_state=2)
    assert old_grant.before.queue.inflight == 0
    assert old_grant.after.grant and old_grant.after.queue.inflight == 1
    await l_credit2_decoupled_env.set_controls(link_state=0, ready=True)
    write = await l_credit2_decoupled_env.cycle(FLIT, ready=True)
    assert write.ingress_eligible is True
    assert write.offered == write.accepted
    uid = write.accepted
    assert uid is not None and uid.epoch == 2 and uid.ordinal == 1
    assert dict(l_credit2_decoupled_env.ledger)[probe_uid] == "rejected"
    assert dict(l_credit2_decoupled_env.ledger)[uid] == "accepted"

    delivery = await l_credit2_decoupled_env.cycle()
    assert delivery.completed == uid
    assert l_credit2_decoupled_env.pending == ()
    assert dict(l_credit2_decoupled_env.ledger)[probe_uid] == "rejected"
    assert dict(l_credit2_decoupled_env.ledger)[uid] == "completed"
    await l_credit2_decoupled_env.finish(timeout_cycles=0, observe_cycles=2)
