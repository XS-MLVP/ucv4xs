"""Basic transaction API functional tests on the real PTWFilterEntry DUT.

Each case drives only the public environment transaction API (offer_lookup,
await_walk, send_reply, finish) and checks the accepted request, the
contract-defined first response, the same-cycle independent comparison and the
bounded finish obligation.  Expectations come from the independent reference
table in ``ut_project/model.py`` (PTWFilterEntry/component_spec.md P-ALLOC,
P-ISSUE, P-MATCH, P-CLEAR), never from DUT outputs.
"""

from __future__ import annotations

import pytest

from suites.memblock.mmu.testbenches.ptwfilter_entry_itlb.env.ucagent import OutstandingTransactionError, WalkTimeoutError
from suites.memblock.mmu.testbenches.ptwfilter_entry_itlb.env.ucagent.transactions import LookupRequest, ReplyResponse


def _l3_reply(
    vpn: int,
    mode: int,
    *,
    asid: int = 0,
    vmid: int = 0,
    perm_g: int = 0,
) -> ReplyResponse:
    """Build an L3 reply that covers ``vpn`` under ``mode`` with zero context."""
    if mode == 2:
        return ReplyResponse(
            s2xlate=2,
            s1_entry_tag=0,
            s1_entry_asid=0,
            s1_entry_vmid=0,
            s1_entry_n=0,
            s1_entry_perm_g=0,
            s1_entry_level=0,
            s1_addr_low=0,
            s1_valididx=0,
            s2_entry_tag=vpn,
            s2_entry_vmid=vmid,
            s2_entry_n=0,
            s2_entry_level=3,
        )
    return ReplyResponse(
        s2xlate=mode,
        s1_entry_tag=(vpn >> 3) & ((1 << 35) - 1),
        s1_entry_asid=asid,
        s1_entry_vmid=vmid,
        s1_entry_n=0,
        s1_entry_perm_g=perm_g,
        s1_entry_level=3,
        s1_addr_low=vpn & 0x7,
        s1_valididx=0,
        s2_entry_tag=0,
        s2_entry_vmid=0,
        s2_entry_n=0,
        s2_entry_level=0,
    )


@pytest.mark.api
@pytest.mark.scenario("S-ENTRY-ALLOC")
async def test_api_offer_walk_finish(uca_ptwfilter_entry_itlb_env, ut_check):
    """Offer a new key, take the first walk handshake, and settle finish."""
    env = uca_ptwfilter_entry_itlb_env
    await env.reset()
    request = LookupRequest(vpn=0x12_3456_789A, s2xlate=1, get_gpa=1)

    ticket = await env.offer_lookup(request, ready=0)
    assert ticket.accepted is True
    assert ticket.outcome == "allocated"
    assert ticket.slot == 0
    assert ticket.offered_cycle >= 1

    response = await env.await_walk(timeout_cycles=4)
    assert response.accepted is True
    assert response.valid == 1 and response.ready == 1
    assert (response.vpn, response.s2xlate) == (request.vpn, request.s2xlate)
    assert response.expected_slot == ticket.slot
    assert response.cycle == ticket.offered_cycle + 1
    assert response.valid_width == 1
    assert response.vpn_width == 38
    assert response.s2xlate_width == 2

    ut_check(
        "M-ALLOC-LOWEST-SLOT",
        expected=(request.vpn, request.s2xlate),
        actual=(response.vpn, response.s2xlate),
    )
    ut_check(
        "M-ALLOC-NO-READY-GATE",
        expected=(True, request.vpn, request.s2xlate),
        actual=(bool(response.accepted), response.vpn, response.s2xlate),
    )

    report = await env.finish(observe_cycles=2)
    assert report.pending == 0
    assert report.observed_walk_valid == 0
    assert report.sent == 1
    assert report.occupancy == 1


@pytest.mark.api
@pytest.mark.scenario("S-HIT-REFILL")
async def test_api_reply_multi_hit_release(uca_ptwfilter_entry_itlb_env, ut_check):
    """Matching replies report the lowest hit flag and release every hit."""
    env = uca_ptwfilter_entry_itlb_env
    await env.reset()
    first = LookupRequest(vpn=0x2A_BCDE_0123, s2xlate=0, get_gpa=0)
    second = LookupRequest(vpn=0x2A_BCDE_4567, s2xlate=0, get_gpa=1)
    first_ticket = await env.offer_lookup(first, ready=0)
    second_ticket = await env.offer_lookup(second, ready=0)
    assert first_ticket.slot == 0 and second_ticket.slot == 1

    w1 = await env.await_walk(timeout_cycles=4)
    w2 = await env.await_walk(timeout_cycles=4)
    assert (w1.vpn, w1.s2xlate, w1.expected_slot) == (first.vpn, 0, 0)
    assert (w2.vpn, w2.s2xlate, w2.expected_slot) == (second.vpn, 0, 1)

    outcome = await env.send_reply(_l3_reply(first.vpn, 0))
    assert outcome.accepted is True
    assert outcome.hit_slots == (0, 1)
    assert outcome.released is True
    assert outcome.expected_refill == 1
    assert outcome.expected_get_gpa == 0
    assert outcome.judged_get_gpa is True
    assert outcome.observed_refill == 1
    assert outcome.observed_get_gpa == 0
    assert outcome.observed_refill_width == 1
    assert outcome.observed_get_gpa_width == 1
    ut_check(
        "M-HIT-REFILL-MULTI",
        expected=(1, 0),
        actual=(outcome.observed_refill, outcome.observed_get_gpa),
    )

    probe = await env.send_reply(_l3_reply(first.vpn, 0))
    assert probe.hit_slots == ()
    assert probe.released is False
    assert probe.expected_refill == 0
    assert probe.observed_refill == 0

    single = LookupRequest(vpn=0x10_0000_0000, s2xlate=0, get_gpa=1)
    single_ticket = await env.offer_lookup(single, ready=0)
    assert single_ticket.slot == 0
    sw = await env.await_walk(timeout_cycles=4)
    assert (sw.vpn, sw.s2xlate) == (single.vpn, 0)
    single_outcome = await env.send_reply(_l3_reply(single.vpn, 0))
    assert single_outcome.observed_refill == 1
    assert single_outcome.observed_get_gpa == 1
    ut_check(
        "M-HIT-REFILL-SINGLE",
        expected=(1, 1),
        actual=(
            single_outcome.observed_refill,
            single_outcome.observed_get_gpa,
        ),
    )

    high_first = LookupRequest(vpn=0x2_0000_0000, s2xlate=0, get_gpa=1)
    high_second = LookupRequest(vpn=0x2_0000_1000, s2xlate=0, get_gpa=0)
    assert (await env.offer_lookup(high_first, ready=0)).slot == 0
    assert (await env.offer_lookup(high_second, ready=0)).slot == 1
    await env.await_walk(timeout_cycles=4)
    await env.await_walk(timeout_cycles=4)
    high_outcome = await env.send_reply(_l3_reply(high_first.vpn, 0))
    assert high_outcome.hit_slots == (0, 1)
    assert high_outcome.observed_refill == 1
    assert high_outcome.observed_get_gpa == 1
    ut_check(
        "M-HIT-REFILL-MULTI",
        expected=(1, 1),
        actual=(high_outcome.observed_refill, high_outcome.observed_get_gpa),
    )

    report = await env.finish(observe_cycles=1)
    assert report.pending == 0
    assert report.occupancy == 0
    assert report.sent == 0


@pytest.mark.api
@pytest.mark.scenario("S-ENTRY-DEDUP")
async def test_api_duplicate_keeps_first_flag(uca_ptwfilter_entry_itlb_env, ut_check):
    """A duplicate lookup is not accepted and keeps the first entry's getGpa."""
    env = uca_ptwfilter_entry_itlb_env
    await env.reset()
    first = LookupRequest(vpn=0x1B_C0DE_1234, s2xlate=0, get_gpa=1)
    ticket = await env.offer_lookup(first, ready=0)
    assert ticket.accepted is True
    assert ticket.outcome == "allocated"
    assert ticket.slot == 0

    duplicate = await env.offer_lookup(
        LookupRequest(vpn=first.vpn, s2xlate=0, get_gpa=0), ready=0
    )
    assert duplicate.accepted is False
    assert duplicate.outcome == "duplicate"
    assert duplicate.slot is None

    same_vpn_new_mode = LookupRequest(vpn=first.vpn, s2xlate=1, get_gpa=0)
    new_vpn_same_mode = LookupRequest(
        vpn=first.vpn ^ (1 << 27), s2xlate=0, get_gpa=1
    )
    assert (await env.offer_lookup(same_vpn_new_mode, ready=0)).slot == 1
    assert (await env.offer_lookup(new_vpn_same_mode, ready=0)).slot == 2

    walks = [await env.await_walk(timeout_cycles=4) for _ in range(3)]
    emitted = [(w.vpn, w.s2xlate) for w in walks]
    expected_emitted = [
        (first.vpn, 0),
        (same_vpn_new_mode.vpn, 1),
        (new_vpn_same_mode.vpn, 0),
    ]
    assert emitted == expected_emitted
    ut_check(
        "M-DEDUP-KEY-BOUNDARY",
        expected=expected_emitted,
        actual=emitted,
    )
    ut_check(
        "M-DEDUP-NO-NEW",
        expected=1,
        actual=emitted.count((first.vpn, 0)),
    )
    with pytest.raises(WalkTimeoutError):
        await env.await_walk(timeout_cycles=2)

    outcome = await env.send_reply(_l3_reply(first.vpn, 0))
    assert outcome.hit_slots == (0,)
    assert outcome.expected_get_gpa == 1
    assert outcome.judged_get_gpa is True
    assert outcome.observed_refill == 1
    assert outcome.observed_get_gpa == 1
    ut_check(
        "M-DEDUP-GETGPA-FIRST",
        expected=1,
        actual=outcome.observed_get_gpa,
    )

    await env.send_reply(_l3_reply(same_vpn_new_mode.vpn, 1))
    await env.send_reply(_l3_reply(new_vpn_same_mode.vpn, 0))

    report = await env.finish(observe_cycles=1)
    assert report.pending == 0
    assert report.occupancy == 0


@pytest.mark.api
@pytest.mark.scenario("S-ENTRY-FULL")
@pytest.mark.scenario("S-ENTRY-ALLOC")
async def test_api_full_table_rejects_ninth_and_drains_eight(uca_ptwfilter_entry_itlb_env, ut_check):
    """Eight distinct keys fill the fixed table; the ninth is rejected."""
    env = uca_ptwfilter_entry_itlb_env
    await env.reset()
    requests = [
        LookupRequest(
            vpn=0x10_0000_0000 + (index << 12),
            s2xlate=0,
            get_gpa=index & 1,
        )
        for index in range(8)
    ]
    for index, request in enumerate(requests):
        ticket = await env.offer_lookup(request, ready=0)
        assert ticket.accepted is True
        assert ticket.outcome == "allocated"
        assert ticket.slot == index

    ninth = LookupRequest(vpn=0x10_0000_0000 + (9 << 12), s2xlate=0, get_gpa=0)
    rejected = await env.offer_lookup(ninth, ready=0)
    assert rejected.accepted is False
    assert rejected.outcome == "full_rejected"
    assert rejected.slot is None

    observed = []
    for _ in range(8):
        response = await env.await_walk(timeout_cycles=4)
        assert response.accepted is True
        observed.append((response.vpn, response.s2xlate, response.expected_slot))
    assert observed == [
        (request.vpn, request.s2xlate, index)
        for index, request in enumerate(requests)
    ]
    with pytest.raises(WalkTimeoutError):
        await env.await_walk(timeout_cycles=2)

    ut_check("M-FULL-REJECT", expected=8, actual=len(observed))
    ut_check("M-ALLOC-FIXED-8", expected=8, actual=len(observed))
    ut_check("M-ALLOC-NO-READY-GATE", expected=8, actual=len(observed))

    report = await env.finish(observe_cycles=2)
    assert report.pending == 0
    assert report.sent == 8
    assert report.occupancy == 8


@pytest.mark.api
@pytest.mark.scenario("S-ENTRY-ALLOC")
async def test_api_timeout_and_finish_do_not_clean_up(uca_ptwfilter_entry_itlb_env, ut_check):
    """Bounded wait and finish report obligations without draining entries."""
    env = uca_ptwfilter_entry_itlb_env
    await env.reset()
    with pytest.raises(WalkTimeoutError):
        await env.await_walk(timeout_cycles=2)

    request = LookupRequest(vpn=0x3F_FFFF_0000, s2xlate=2, get_gpa=0)
    ticket = await env.offer_lookup(request, ready=0)
    assert ticket.accepted is True
    assert ticket.slot == 0

    with pytest.raises(OutstandingTransactionError):
        await env.finish()
    pending = await env.finish(allow_pending=True)
    assert pending.pending == 1
    assert pending.occupancy == 1
    assert pending.sent == 0
    assert pending.allowed_pending is True

    response = await env.await_walk(timeout_cycles=4)
    assert response.accepted is True
    assert (response.vpn, response.s2xlate) == (request.vpn, request.s2xlate)
    assert response.expected_slot == 0
    ut_check(
        "M-ALLOC-NO-READY-GATE",
        expected=(True, request.vpn, request.s2xlate),
        actual=(bool(response.accepted), response.vpn, response.s2xlate),
    )

    report = await env.finish(observe_cycles=1)
    assert report.pending == 0
    assert report.sent == 1
    assert report.occupancy == 1
