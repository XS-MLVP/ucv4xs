"""Positive and negative controls for the native transaction facilities."""

import os
from dataclasses import FrozenInstanceError, replace

import pytest
from toffee import ScoreboardMismatch

from suites.cache.l2.testbenches.l_credit2_decoupled.checker import OutstandingTransactions
from suites.cache.l2.testbenches.l_credit2_decoupled.env import open_environment
from suites.cache.l2.testbenches.l_credit2_decoupled.transactions import FLIT_WIDTH, OPCODE_INDEX, OUTPUT_FIELDS, Flit


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]

# Asymmetric frozen fields and raw word used only as independent stimulus.
FLIT = Flit(
    0x602580000000000857292D402C019,
    (0x9, 0x401, 0x805, 0x25A, 0x5CA, 1, 0x100000000001, 1, 0, 1, 0, 1, 0x101, 0),
)
ZERO = Flit(
    FLIT.word ^ (1 << 50),
    FLIT.fields[:OPCODE_INDEX] + (0,) + FLIT.fields[OPCODE_INDEX + 1:],
)


def test_flit_requires_complete_frozen_and_width_checked_fields():
    named = dict(reversed(tuple(zip(OUTPUT_FIELDS, FLIT.fields, strict=True))))
    fixture = Flit.from_fields(FLIT.word, **named)
    assert fixture == FLIT
    with pytest.raises(FrozenInstanceError):
        fixture.word = 0

    incomplete = named.copy()
    incomplete["srcId"] = incomplete.pop("srcID")
    with pytest.raises(ValueError, match=r"unknown=.*srcId.*missing=.*srcID"):
        Flit.from_fields(FLIT.word, **incomplete)
    for word in (-1, 1 << FLIT_WIDTH, True):
        with pytest.raises(ValueError, match="unsigned 115-bit integer"):
            Flit.from_fields(word, **named)
    with pytest.raises(ValueError, match="opcode requires an unsigned 5-bit integer"):
        Flit.from_fields(FLIT.word, **(named | {"opcode": 0x20}))
    with pytest.raises(ValueError, match="all fourteen fields"):
        Flit(FLIT.word, FLIT.fields[:-1])
    with pytest.raises(ValueError, match="immutable tuple"):
        Flit(FLIT.word, list(FLIT.fields))


async def enable_one_credit(l_credit2_decoupled_env):
    grant = await l_credit2_decoupled_env.cycle(link_state=2)
    assert not grant.before.grant and grant.after.grant
    assert grant.offered is None and not grant.flit_driven
    assert grant.ingress_eligible is None
    without_edge = await l_credit2_decoupled_env.set_controls(link_state=0)
    assert without_edge.tick == grant.after.tick
    assert without_edge.grant


async def test_invalid_commands_do_not_submit_or_advance(l_credit2_decoupled_env):
    initial = l_credit2_decoupled_env.latest
    initial_cycle = l_credit2_decoupled_env.cycle_count
    with pytest.raises(ValueError, match="previously issued credit"):
        await l_credit2_decoupled_env.cycle(FLIT, link_state=2)
    for state in (-1, 4, True):
        with pytest.raises(ValueError, match="unsigned 2-bit integer"):
            await l_credit2_decoupled_env.set_controls(link_state=state)
    with pytest.raises(ValueError, match="ready must be bool"):
        await l_credit2_decoupled_env.cycle(ready=1)
    with pytest.raises(ValueError, match="reset must be bool"):
        await l_credit2_decoupled_env.set_reset(None)
    with pytest.raises(ValueError, match="no_credit_probe must be bool"):
        await l_credit2_decoupled_env.cycle(FLIT, no_credit_probe=1)
    with pytest.raises(ValueError, match="probe requires a flit"):
        await l_credit2_decoupled_env.cycle(no_credit_probe=True)
    assert l_credit2_decoupled_env.latest is initial and l_credit2_decoupled_env.cycle_count == initial_cycle
    assert l_credit2_decoupled_env.ledger == l_credit2_decoupled_env.pending == ()

    await enable_one_credit(l_credit2_decoupled_env)
    settled = l_credit2_decoupled_env.latest
    with pytest.raises(ValueError, match="explicit zero-credit probe"):
        await l_credit2_decoupled_env.cycle(FLIT, no_credit_probe=True)
    assert l_credit2_decoupled_env.latest is settled and l_credit2_decoupled_env.ledger == ()

    reset = await l_credit2_decoupled_env.set_reset(True)
    with pytest.raises(ValueError, match="released reset"):
        await l_credit2_decoupled_env.cycle(FLIT)
    assert l_credit2_decoupled_env.latest is reset and l_credit2_decoupled_env.ledger == ()
    await l_credit2_decoupled_env.set_reset(False)
    with pytest.raises(ValueError, match="previously issued credit"):
        await l_credit2_decoupled_env.cycle(FLIT)
    await l_credit2_decoupled_env.finish()


async def test_first_presentation_and_actual_delivery(l_credit2_decoupled_env):
    """Accept on the write edge and complete on the separate ready edge."""
    assert not l_credit2_decoupled_env.missing_observations
    await enable_one_credit(l_credit2_decoupled_env)
    first = await l_credit2_decoupled_env.cycle(FLIT, ready=True)
    assert first.flit_driven and first.before.flit_word == FLIT.word
    assert first.ingress_eligible is True
    assert first.offered == first.accepted
    assert first.before.queue.write == 1
    assert first.before.fields is None and first.completed is None
    assert first.after.fields == FLIT.fields
    assert first.accepted is not None and l_credit2_decoupled_env.pending == (first.accepted,)

    transfer = await l_credit2_decoupled_env.cycle()
    assert transfer.before.fields == FLIT.fields
    assert transfer.completed == first.accepted
    assert transfer.after.fields is None
    assert dict(l_credit2_decoupled_env.ledger)[first.accepted] == "completed"
    await l_credit2_decoupled_env.finish()

    report = l_credit2_decoupled_env._coverage.groups["COV-DELIVER"].report()
    assert report["samples"] == 1
    counts = {point["name"]: point["counts"] for point in report["points"]}
    assert counts["valid_x_ready"] == {"handshake": 1, "waiting": 0}


async def test_wrong_frozen_field_fails_first_valid_compare(l_credit2_decoupled_env):
    """Change only expected QoS while keeping the actual raw input unchanged."""
    await enable_one_credit(l_credit2_decoupled_env)
    wrong = replace(FLIT, fields=(FLIT.fields[0] ^ 1, *FLIT.fields[1:]))
    with pytest.raises(ScoreboardMismatch, match=r"post-edge CK-DELIVER .*fields"):
        await l_credit2_decoupled_env.cycle(wrong)
    assert l_credit2_decoupled_env.latest.fields == FLIT.fields
    assert len(l_credit2_decoupled_env.pending) == 1
    assert dict(l_credit2_decoupled_env.ledger)[l_credit2_decoupled_env.pending[0]] == "accepted"


async def test_stalled_finish_preserves_pending_uid(l_credit2_decoupled_env):
    """A bounded tail without ready fails without clearing the identity."""
    await enable_one_credit(l_credit2_decoupled_env)
    offered = await l_credit2_decoupled_env.cycle(FLIT)
    assert offered.accepted is not None
    initial_cycle = l_credit2_decoupled_env.cycle_count
    with pytest.raises(OutstandingTransactions, match="data outstanding"):
        await l_credit2_decoupled_env.finish(timeout_cycles=2)
    assert l_credit2_decoupled_env.cycle_count == initial_cycle + 2
    assert l_credit2_decoupled_env.pending == (offered.accepted,)
    assert dict(l_credit2_decoupled_env.ledger)[offered.accepted] == "accepted"
    assert l_credit2_decoupled_env.latest.fields == FLIT.fields

    await l_credit2_decoupled_env.set_controls(ready=True)
    await l_credit2_decoupled_env.finish()
    assert dict(l_credit2_decoupled_env.ledger)[offered.accepted] == "completed"


async def test_zero_removal_and_acceptance_share_edge(l_credit2_decoupled_env):
    """A local zero removal and concurrent nonzero write remain separate."""
    with pytest.raises(ValueError, match="previously issued credit"):
        await l_credit2_decoupled_env.cycle(FLIT)
    probe = await l_credit2_decoupled_env.cycle(FLIT, link_state=2, no_credit_probe=True)
    assert probe.flit_driven and probe.ingress_eligible is False
    assert probe.offered == probe.rejected
    assert probe.rejected is not None and probe.accepted is None and probe.after.grant
    await l_credit2_decoupled_env.cycle()
    await l_credit2_decoupled_env.set_controls(link_state=0)
    zero = await l_credit2_decoupled_env.cycle(ZERO)
    assert zero.accepted is not None and not zero.after.valid
    shared = await l_credit2_decoupled_env.cycle(FLIT)
    assert not shared.before.valid and shared.completed is None
    assert shared.zero_removed == zero.accepted
    assert shared.accepted is not None and l_credit2_decoupled_env.pending == (shared.accepted,)
    assert shared.before.queue.read == shared.before.queue.write == 1
    assert dict(l_credit2_decoupled_env.ledger)[zero.accepted] == "zero-removed"
    await l_credit2_decoupled_env.set_controls(ready=True)
    await l_credit2_decoupled_env.finish()


async def test_async_reset_cancels_without_crossing_edge(l_credit2_decoupled_env):
    """Reset cancels an accepted identity and an unused credit immediately."""
    await l_credit2_decoupled_env.cycle(link_state=2)
    await l_credit2_decoupled_env.cycle()
    await l_credit2_decoupled_env.set_controls(link_state=0)
    offered = await l_credit2_decoupled_env.cycle(FLIT)
    assert offered.accepted is not None and offered.after.valid
    assert offered.after.queue.inflight == 1
    initial_cycle = l_credit2_decoupled_env.cycle_count

    settled = await l_credit2_decoupled_env.set_reset(True)
    assert settled.tick == offered.after.tick and l_credit2_decoupled_env.cycle_count == initial_cycle
    assert not settled.valid and not settled.grant and settled.reclaim
    assert settled.queue.inflight == 0
    assert dict(l_credit2_decoupled_env.ledger)[offered.accepted] == "cancelled"

    held = await l_credit2_decoupled_env.cycle()
    released = await l_credit2_decoupled_env.set_reset(False)
    assert released.tick == held.after.tick and not released.valid
    await l_credit2_decoupled_env.finish()


async def test_exception_closes_execution_without_clearing_debt(l_credit2_decoupled_native_dut):
    """Preserve the body exception and original ledger on context exit."""
    class BodyError(RuntimeError):
        pass

    with pytest.raises(BodyError, match="original body exception"):
        async with open_environment(l_credit2_decoupled_native_dut, capture=False) as first:
            await enable_one_credit(first)
            offered = await first.cycle(FLIT)
            assert offered.accepted is not None
            raise BodyError("original body exception")
    assert first.pending == (offered.accepted,)

    async with open_environment(l_credit2_decoupled_native_dut, capture=False) as second:
        await second.finish()
    assert first.pending == (offered.accepted,)


def test_seed_reaches_generated_constructor(request, monkeypatch):
    """Trace the requested seed into the actual generated constructor argv."""
    from suites.cache.l2.dut import l_credit2_decoupled as generated

    constructor = generated.DUTLCredit2DecoupledDut
    seen = []

    def capture(argv):
        seen.append(tuple(argv))
        return constructor(argv)

    monkeypatch.setattr(generated, "DUTLCredit2DecoupledDut", capture)
    dut = request.getfixturevalue('l_credit2_decoupled_native_dut')
    requested = request.config.getoption("--toffee-ut-seed", default=None)
    if requested is None:
        requested = os.environ.get("TOFFEE_UT_SEED", os.environ.get("TOFFEE_SEED", os.environ.get("UCV_SEED", "1")))
    expected = int(requested)
    assert type(dut) is constructor
    assert seen == [("l_credit2_decoupled", f"+verilator+seed+{expected}")]
    assert dut._toffee_native_seed == expected
