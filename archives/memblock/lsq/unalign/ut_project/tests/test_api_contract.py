"""Transaction API contract tests for UnalignQueue.

Two layers:
* Pure constructor/domain validation (no DUT) marked `selftest` + `envcheck`.
* Real DUT API contract checks marked `api`: they only call the env
  transaction API (no physical pin access, no extra `Step` inside Execution)
  and verify the four distinct phases: request emission, actual acceptance at
  the valid&&ready rising edge, first valid response with raw observed fields,
  and bounded settlement without clearing obligations.

Independent expected values come from input history and the public contract in
`docs/spec/verification/UnalignQueue.md` section 2.3:
paddr output = {input paddr[47:12], 12'b0}; low 12 bits always zero; full
SqPtr identity (first_flag, second_flag, value); slot = accepted order mod 2.
"""

from __future__ import annotations

import pytest

from env.transactions import (
    EnvTimeoutError,
    IllegalStimulusError,
    InputState,
    LaneSample,
    SqPtr,
    ZERO_SQ,
    output_paddr,
    page_of,
)


def _sq(code: int) -> SqPtr:
    code &= 0xFF
    return SqPtr((code >> 7) & 1, (code >> 6) & 1, code & 0x3F)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_api_contract_constructors_reject_missing_unknown_and_illegal_fields():
    # SqPtr: all three identity fields are required; unknown fields rejected.
    with pytest.raises(TypeError):
        SqPtr()
    with pytest.raises(TypeError):
        SqPtr(value=1)
    with pytest.raises(TypeError):
        SqPtr(first_flag=0, second_flag=0, value=1, extra=2)
    with pytest.raises(ValueError):
        SqPtr(2, 0, 0)
    with pytest.raises(ValueError):
        SqPtr(0, 2, 0)
    with pytest.raises(ValueError):
        SqPtr(0, 0, -1)
    with pytest.raises(ValueError):
        SqPtr(0, 0, 64)
    with pytest.raises(TypeError):
        SqPtr("0", 0, 1)
    with pytest.raises(TypeError):
        SqPtr(0, 0, 1.0)
    with pytest.raises(TypeError):
        SqPtr(True, 0, 1)

    # LaneSample: enabled lane needs a UID, disabled lane must not carry one.
    with pytest.raises(ValueError):
        LaneSample(valid=2)
    with pytest.raises(ValueError):
        LaneSample(valid=1, sq=ZERO_SQ, paddr=0, uid=None)
    with pytest.raises(ValueError):
        LaneSample(valid=0, sq=ZERO_SQ, paddr=0, uid=1)
    with pytest.raises(ValueError):
        LaneSample(valid=1, sq=ZERO_SQ, paddr=1 << 48, uid=1)
    with pytest.raises(ValueError):
        LaneSample(valid=1, sq=ZERO_SQ, paddr=-1, uid=1)
    with pytest.raises(TypeError):
        LaneSample(valid=1, sq="not-sq", paddr=0, uid=1)
    with pytest.raises(TypeError):
        LaneSample(valid=1, sq=ZERO_SQ, paddr=1.5, uid=1)
    with pytest.raises(TypeError):
        LaneSample(valid=1, sq=ZERO_SQ, paddr=0, uid=1, extra=1)

    # InputState: strict 0/1 flags and typed nested records.
    with pytest.raises(ValueError):
        InputState(reset=2)
    with pytest.raises(ValueError):
        InputState(deq_ready=-1)
    with pytest.raises(ValueError):
        InputState(redirect_valid=2)
    with pytest.raises(TypeError):
        InputState(lane0="not-lane")
    with pytest.raises(TypeError):
        InputState(redirect_sq=1)
    with pytest.raises(TypeError):
        InputState(addr_ready_ptr=1)
    with pytest.raises(TypeError):
        InputState(extra=1)

    # Independent public-rule oracle helpers (inferred contract).
    paddr = 0x12345ABC
    assert page_of(paddr) == 0x12345
    assert output_paddr(paddr) == 0x12345000
    assert output_paddr(paddr) & 0xFFF == 0
    assert _sq(5).code == 5
    assert _sq(5).is_not_before(_sq(5)) is True
    assert _sq(4).is_not_before(_sq(5)) is False
    assert _sq(0).is_not_before(_sq(63)) is False
    assert _sq(64).is_not_before(_sq(63)) is True


@pytest.mark.api
async def test_api_contract_rejects_illegal_arguments_before_driving(env):
    await env.reset()
    await env.set_deq_ready(False)
    sq = _sq(1)
    await env.set_addr_ready_ptr(sq)

    with pytest.raises(TypeError):
        await env.offer(uid=1, lane=0, sq=sq, paddr=0x1000, bogus=1)
    with pytest.raises(TypeError):
        await env.offer(uid=1, lane=0, paddr=0x1000)
    with pytest.raises(ValueError):
        await env.offer(uid=1, lane=2, sq=sq, paddr=0x1000)
    with pytest.raises(TypeError):
        await env.offer(uid=1, lane=True, sq=sq, paddr=0x1000)
    with pytest.raises(ValueError):
        await env.offer(uid=1, lane=0, sq=sq, paddr=0x1000, timeout_cycles=0)
    with pytest.raises(ValueError):
        await env.offer(uid=1, lane=0, sq=sq, paddr=0x1000, timeout_cycles=-1)
    with pytest.raises(TypeError):
        await env.offer(uid=1, lane=0, sq=sq, paddr=0x1000, timeout_cycles=1.5)
    with pytest.raises(ValueError):
        await env.offer(uid=1, lane=0, sq=sq, paddr=1 << 48)
    with pytest.raises(ValueError):
        await env.offer(uid=1, lane=0, sq=sq, paddr=-1)
    with pytest.raises(TypeError):
        await env.offer(uid=1, lane=0, sq=sq, paddr=1.5)
    with pytest.raises(TypeError):
        await env.offer(uid=1, lane=0, sq="not-sq", paddr=0x1000)
    with pytest.raises(TypeError):
        await env.offer(uid="1", lane=0, sq=sq, paddr=0x1000)

    with pytest.raises(ValueError):
        await env.attempt(uid=1, lane=0, sq=sq, paddr=0x1000, cycles=0)
    with pytest.raises(TypeError):
        await env.attempt(uid=1, lane=0, sq=sq, paddr=0x1000, cycles=1.5)
    with pytest.raises(ValueError):
        await env.dual_attempt(
            uid0=1, sq0=sq, paddr0=0x1000,
            uid1=2, sq1=sq, paddr1=0x2000, cycles=0,
        )
    with pytest.raises(IllegalStimulusError):
        await env.dual_attempt(
            uid0=1, sq0=sq, paddr0=0x1000,
            uid1=2, sq1=sq, paddr1=0x2000,
        )
    with pytest.raises(IllegalStimulusError):
        await env.dual_attempt(
            uid0=1, sq0=sq, paddr0=0x1000,
            uid1=1, sq1=_sq(2), paddr1=0x2000,
        )

    with pytest.raises(TypeError):
        await env.redirect("not-sq")
    with pytest.raises(ValueError):
        await env.redirect(sq, cycles=0)
    with pytest.raises(TypeError):
        await env.redirect(sq, lane0="not-lane")
    with pytest.raises(ValueError):
        await env.redirect(sq, lane0=LaneSample(valid=0, sq=sq, paddr=0))
    with pytest.raises(TypeError):
        await env.redirect(sq, head_committed=1)
    with pytest.raises(IllegalStimulusError):
        await env.redirect(
            sq,
            lane0=LaneSample(1, sq, 0x1000, 1),
            lane1=LaneSample(1, sq, 0x2000, 2),
        )
    with pytest.raises(ValueError):
        await env.set_deq_ready(2)
    with pytest.raises(TypeError):
        await env.set_deq_ready("yes")
    with pytest.raises(TypeError):
        await env.set_addr_ready_ptr("not-sq")
    with pytest.raises(ValueError):
        await env.set_disabled_lane(2, paddr=0)
    with pytest.raises(TypeError):
        await env.set_disabled_lane(0, sq="not-sq")
    with pytest.raises(ValueError):
        await env.set_disabled_lane(0, paddr=1 << 48)
    with pytest.raises(TypeError):
        await env.set_disabled_lane(0, paddr=1.5)
    with pytest.raises(TypeError):
        await env.set_disabled_lane(0, bogus=1)

    with pytest.raises(ValueError):
        await env.wait_consume(timeout_cycles=0)
    with pytest.raises(TypeError):
        await env.wait_consume(timeout_cycles=1.5)
    with pytest.raises(ValueError):
        await env.step(0)
    with pytest.raises(TypeError):
        await env.step(1.5)
    with pytest.raises(ValueError):
        await env.finish(timeout_cycles=0)
    with pytest.raises(ValueError):
        await env.finish(observe_cycles=-1)
    with pytest.raises(TypeError):
        await env.finish(observe_cycles=1.5)

    # Every rejected call happened at the API boundary before driving.
    assert env.model.accepted_count == 0
    assert env.model.consumed_count == 0
    assert env.model.reset_aborted_count == 0
    assert env.obligations()["settled"] is True
    summary = await env.finish(timeout_cycles=4, observe_cycles=0)
    assert summary.accepted == 0
    assert summary.consumed == 0


@pytest.mark.api
@pytest.mark.scenario("S-RESET-EMPTY")
@pytest.mark.scenario("S-ADMIT-MATCH")
async def test_api_contract_minimal_four_phases_and_state_guards(env):
    await env.reset()
    await env.set_deq_ready(False)
    sq1 = _sq(1)
    await env.set_addr_ready_ptr(sq1)

    # Phase 1/2: emission request and actual acceptance at the rising edge.
    outcome = await env.offer(uid=1, lane=0, sq=sq1, paddr=0x12345ABC)
    assert outcome.accepted is True
    assert outcome.accepted_cycle == env.model.accepted_cycle_for(1)
    assert outcome.uid == 1 and outcome.lane == 0
    assert outcome.sq == sq1
    assert outcome.paddr == 0x12345ABC
    assert env.obligations()["active_uids"] == (1,)

    # Duplicate accepted UID and duplicate active SQ are rejected at boundary.
    with pytest.raises(IllegalStimulusError):
        await env.offer(uid=1, lane=1, sq=_sq(2), paddr=0x1000)
    with pytest.raises(IllegalStimulusError):
        await env.attempt(uid=1, lane=0, sq=_sq(2), paddr=0x1000)
    with pytest.raises(IllegalStimulusError):
        await env.offer(uid=2, lane=0, sq=sq1, paddr=0x2000)

    # Redirect cancelling the committed head is rejected at boundary.
    with pytest.raises(IllegalStimulusError):
        await env.redirect(sq1)

    # Disabled lane payload change is legal and creates no entry/obligation.
    await env.set_disabled_lane(1, sq=_sq(7), paddr=0x7777)
    assert env.model.accepted_count == 1
    assert env.obligations()["active_uids"] == (1,)

    # Phase 3: first valid response at the next valid&&ready head edge.
    await env.set_deq_ready(True)
    rec = await env.wait_consume(timeout_cycles=8)
    assert rec.uid == 1
    assert rec.slot == 0
    assert rec.cycle == outcome.accepted_cycle + 1
    assert rec.input_paddr == 0x12345ABC
    assert rec.observed_paddr == 0x12345000
    assert rec.observed_paddr & 0xFFF == 0
    assert rec.paddr == 0x12345000
    assert rec.observed_sq == sq1
    assert (
        rec.observed_sq.first_flag,
        rec.observed_sq.second_flag,
        rec.observed_sq.value,
    ) == (0, 0, 1)
    assert rec.sq == sq1

    # Phase 4: bounded settlement and per-UID ledger closure.
    summary = await env.finish(timeout_cycles=8, observe_cycles=1)
    assert summary.accepted == 1
    assert summary.consumed == 1
    assert summary.cancelled == 0
    assert summary.reset_aborted == 0
    assert summary.pending_cancel_uids == ()
    assert summary.active_uids == ()
    record = next(item for item in env.offer_records() if item.uid == 1)
    assert record.status == "consumed"
    assert record.accepted_cycle == outcome.accepted_cycle
    assert record.settled_cycle == rec.cycle


@pytest.mark.api
@pytest.mark.scenario("S-ADMIT-MISMATCH")
@pytest.mark.scenario("S-ADMIT-DUAL-DIFF-SQ")
async def test_api_contract_attempt_dual_and_bounded_wait(env):
    await env.reset()
    await env.set_deq_ready(False)
    sq1 = _sq(10)
    sq2 = _sq(11)
    sq3 = _sq(12)
    await env.set_addr_ready_ptr(sq1)

    r1 = await env.attempt(uid=10, lane=0, sq=sq1, paddr=0x110AB, cycles=1)
    assert r1.accepted is True
    assert r1.accepted_cycle is not None
    assert r1.cycles == 1

    # Rejected attempt: mismatched SQ for 2 cycles, no ownership created.
    r_bad = await env.attempt(uid=11, lane=1, sq=sq2, paddr=0x220CD, cycles=2)
    assert r_bad.accepted is False
    assert r_bad.accepted_cycle is None
    assert r_bad.cycles == 2
    assert env.model.active_uids == (10,)
    assert env.model.accepted_count == 1

    # Dual attempt: only the lane matching addrReadyPtr is accepted.
    await env.set_addr_ready_ptr(sq2)
    dual = await env.dual_attempt(
        uid0=12, sq0=sq3, paddr0=0x33000,
        uid1=13, sq1=sq2, paddr1=0x440CD,
        cycles=1,
    )
    assert dual.lane0.accepted is False
    assert dual.lane0.accepted_cycle is None
    assert dual.lane1.accepted is True
    assert dual.lane1.accepted_cycle is not None
    assert env.model.active_uids == (10, 13)

    # Bounded wait timeout must fail without clearing outstanding obligations.
    with pytest.raises(EnvTimeoutError):
        await env.wait_consume(timeout_cycles=2)
    assert env.model.active_uids == (10, 13)
    assert env.model.consumed_count == 0

    await env.set_deq_ready(True)
    c1 = await env.wait_consume(timeout_cycles=8)
    c2 = await env.wait_consume(timeout_cycles=8)
    assert [c1.uid, c2.uid] == [10, 13]
    assert c1.slot == 0 and c2.slot == 1
    assert c1.observed_sq == sq1
    assert c1.observed_paddr == 0x11000
    assert c2.observed_sq == sq2
    assert c2.observed_paddr == 0x44000
    assert c1.cycle < c2.cycle

    summary = await env.finish(timeout_cycles=8, observe_cycles=1)
    assert summary.accepted == 2
    assert summary.consumed == 2
    assert summary.cancelled == 0
    assert summary.reset_aborted == 0
    assert summary.active_uids == ()
    assert summary.pending_cancel_uids == ()


@pytest.mark.api
@pytest.mark.scenario("S-RESET-INFLIGHT")
async def test_api_contract_reset_aborts_old_uids_without_consuming(env):
    await env.reset()
    await env.set_deq_ready(False)
    sq1 = _sq(20)
    sq2 = _sq(21)
    await env.set_addr_ready_ptr(sq1)
    await env.offer(uid=20, lane=0, sq=sq1, paddr=0x50000)
    await env.set_addr_ready_ptr(sq2)
    await env.offer(uid=21, lane=1, sq=sq2, paddr=0x60000)
    assert env.model.active_uids == (20, 21)

    outcome = await env.reset()
    assert outcome.occupancy_before == 2
    assert outcome.aborted_uids == (20, 21)
    assert env.model.active_uids == ()
    assert env.model.consumed_count == 0
    assert env.model.reset_aborted_count == 2

    summary = await env.finish(timeout_cycles=8, observe_cycles=1)
    assert summary.accepted == 2
    assert summary.consumed == 0
    assert summary.cancelled == 0
    assert summary.reset_aborted == 2
    assert summary.active_uids == ()
    assert summary.pending_cancel_uids == ()
