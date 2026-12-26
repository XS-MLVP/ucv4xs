"""Environment and comparison-chain self-checks for PTWFilterEntry.

These tests verify the bundled driver, same-cycle sampling, independent
prediction and coverage hook on the real DUT and with controlled single-field
mutations.  They are marked selftest/envcheck and do not count as DUT
functional coverage.
"""

from __future__ import annotations

from dataclasses import asdict, replace

import pytest
from toffee import ScoreboardMismatch

from suites.memblock.mmu.testbenches.ptwfilter_entry_itlb.coverage import ENTRY, FunctionalCoverage
from suites.memblock.mmu.testbenches.ptwfilter_entry_itlb.env.ucagent import (
    INPUT_PORTS,
    OUTPUT_PORTS,
    OutstandingTransactionError,
    WalkTimeoutError,
    decode_outputs,
)
from suites.memblock.mmu.testbenches.ptwfilter_entry_itlb.env.ucagent.transactions import (
    Context,
    CycleExpectation,
    LookupRequest,
    NoticeObservation,
    ReplyResponse,
    WalkObservation,
)


def _point_counts(group, point_name: str) -> dict:
    report = group.report()
    for point in report.get("points", []):
        if point.get("name") == point_name:
            return point.get("counts", {})
    raise AssertionError(
        f"coverage point {point_name!r} not found in report keys {list(report)}"
    )


def _matching_reply_for(vpn: int, mode: int) -> ReplyResponse:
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
            s2_entry_vmid=0,
            s2_entry_n=0,
            s2_entry_level=3,
        )
    return ReplyResponse(
        s2xlate=mode,
        s1_entry_tag=(vpn >> 3) & ((1 << 35) - 1),
        s1_entry_asid=0,
        s1_entry_vmid=0,
        s1_entry_n=0,
        s1_entry_perm_g=0,
        s1_entry_level=3,
        s1_addr_low=vpn & 0x7,
        s1_valididx=0,
        s2_entry_tag=0,
        s2_entry_vmid=0,
        s2_entry_n=0,
        s2_entry_level=0,
    )


@pytest.mark.selftest
@pytest.mark.envcheck
def test_coverage_hook_direct_sample():
    """A direct sample into the formal entry group hits the expected bin."""
    group = ENTRY.instantiate("selftest.COV-ENTRY", capture=False)
    sample = {
        "lookup_valid": 1,
        "reply_valid": 0,
        "walk_ready": 0,
        "flush": 0,
        "lookup_outcome": "allocated",
        "lookup_key_relation": "new_key",
        "alloc_slot": 0,
        "alloc_occupancy": 0,
        "lookup_getgpa": 0,
        "alloc_getgpa": 0,
        "same_cycle_compete": "none",
    }
    group.sample(sample)
    counts = _point_counts(group, "lookup_outcome")
    assert counts["allocated"] == 1, (counts, group.report())
    group.sample(dict(sample), details=False)
    counts = _point_counts(group, "lookup_outcome")
    assert counts["allocated"] == 2, (counts, group.report())


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_bundle_widths_and_reset(uca_ptwfilter_entry_itlb_env):
    """All 37 exported ports are bound once and an async reset clears output."""
    env = uca_ptwfilter_entry_itlb_env
    widths = env.verify_widths()
    expected_ports = set(INPUT_PORTS) | set(OUTPUT_PORTS)
    assert set(widths) == expected_ports
    assert widths["io_tlb_req_0_bits_vpn"] == 38
    assert widths["io_ptw_req_0_bits_vpn"] == 38
    assert widths["io_ptw_resp_bits_s1_entry_tag"] == 35
    assert widths["io_refill"] == 1
    assert widths["io_getGpa"] == 1

    observation = await env.reset()
    assert observation.walk.valid == 0
    assert observation.notice.refill == 0
    assert observation.notice.get_gpa == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_known_good_alloc_and_walk(uca_ptwfilter_entry_itlb_env):
    """A spec-derived lookup is driven, sampled on the handshake edge and compared."""
    env = uca_ptwfilter_entry_itlb_env
    env.coverage = FunctionalCoverage("selftest.alloc", capture=False)
    await env.reset()
    lookup = LookupRequest(vpn=0x12_3456_789A, s2xlate=1, get_gpa=1)

    write_cycle = await env.step(lookup=lookup, ready=0)
    assert write_cycle.walk.valid == 0
    assert write_cycle.handshake == 0

    handshake_cycle = await env.step(ready=1)
    assert handshake_cycle.walk.valid == 1
    assert (handshake_cycle.walk.vpn, handshake_cycle.walk.s2xlate) == (
        lookup.vpn,
        lookup.s2xlate,
    )
    assert handshake_cycle.handshake == 1
    assert handshake_cycle.notice.refill == 0

    idle_cycle = await env.step(ready=1)
    assert idle_cycle.walk.valid == 0
    assert idle_cycle.handshake == 0

    entry_counts = _point_counts(env.coverage.entry, "lookup_outcome")
    assert entry_counts["allocated"] >= 1, (entry_counts, env.coverage.entry.report())
    send_counts = _point_counts(env.coverage.send, "handshake")
    assert send_counts["yes"] >= 1, (send_counts, env.coverage.send.report())


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_known_good_hit_release(uca_ptwfilter_entry_itlb_env):
    """A matching reply drives the combinational notice and releases the entry."""
    env = uca_ptwfilter_entry_itlb_env
    env.coverage = FunctionalCoverage("selftest.hit", capture=False)
    await env.reset()
    vpn = 0x1B_C0DE_1234
    lookup = LookupRequest(vpn=vpn, s2xlate=0, get_gpa=1)
    await env.step(lookup=lookup, ready=0)

    reply = _matching_reply_for(vpn, 0)
    hit_cycle = await env.step(reply=reply, ready=0)
    assert hit_cycle.notice.refill == 1
    assert hit_cycle.notice.get_gpa == 1
    assert hit_cycle.walk.valid == 1

    probe = await env.step(ready=0)
    assert probe.walk.valid == 0

    hit_counts = _point_counts(env.coverage.hit, "hit_notice")
    assert hit_counts["hit_getgpa1"] >= 1
    single_counts = _point_counts(env.coverage.hit, "hit_count")
    assert single_counts["single"] >= 1


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_negative_controls_from_positive_sample(uca_ptwfilter_entry_itlb_env):
    """The same comparison/decode path rejects single-field deviations."""
    env = uca_ptwfilter_entry_itlb_env
    await env.reset()
    lookup = LookupRequest(vpn=0x2A_BCDE_0123, s2xlate=2, get_gpa=1)
    await env.step(lookup=lookup, ready=0)
    good = await env.step(ready=1)
    assert good.walk.valid == 1 and good.handshake == 1

    expected = CycleExpectation(
        walk_valid=1,
        walk_vpn=lookup.vpn,
        walk_mode=lookup.s2xlate,
        handshake=1,
        refill=0,
        get_gpa=0,
        resp_valid=0,
        hit_count="zero",
    )
    env.compare_cycle(expected, good)

    wrong_valid = replace(good, walk=replace(good.walk, valid=0))
    with pytest.raises(ScoreboardMismatch, match="M-SEND-VALID-EQUIV"):
        env.compare_cycle(expected, wrong_valid)

    wrong_payload = replace(
        good,
        walk=WalkObservation(
            valid=good.walk.valid,
            vpn=good.walk.vpn ^ 0x1,
            s2xlate=good.walk.s2xlate,
        ),
    )
    with pytest.raises(ScoreboardMismatch, match="M-SEND-LOWEST"):
        env.compare_cycle(expected, wrong_payload)

    raw_walk = {
        "valid": _FakeLogic(good.walk.valid),
        "vpn": _FakeLogic(good.walk.vpn ^ 0x1),
        "s2xlate": _FakeLogic(good.walk.s2xlate),
    }
    raw_notice = {
        "refill": _FakeLogic(good.notice.refill),
        "get_gpa": _FakeLogic(good.notice.get_gpa),
    }
    decoded_wrong = decode_outputs(
        raw_walk, raw_notice, ready=good.walk_ready, resp_valid=good.resp_valid
    )
    with pytest.raises(ScoreboardMismatch, match="M-SEND-LOWEST"):
        env.compare_cycle(expected, decoded_wrong)

    wrong_notice = replace(
        good, notice=NoticeObservation(refill=1, get_gpa=0)
    )
    with pytest.raises(ScoreboardMismatch, match="M-HIT-INVALID-NOTICE"):
        env.compare_cycle(expected, wrong_notice)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_hit_notice_negative_control(uca_ptwfilter_entry_itlb_env):
    """A wrong notice flag on a hit is rejected at M-HIT-REFILL-SINGLE."""
    env = uca_ptwfilter_entry_itlb_env
    await env.reset()
    vpn = 0x3F_FFFF_F000
    lookup = LookupRequest(vpn=vpn, s2xlate=0, get_gpa=1)
    await env.step(lookup=lookup, ready=0)
    reply = _matching_reply_for(vpn, 0)
    hit_cycle = await env.step(reply=reply, ready=0)
    assert hit_cycle.notice.refill == 1
    assert hit_cycle.notice.get_gpa == 1

    expected = CycleExpectation(
        walk_valid=1,
        walk_vpn=vpn,
        walk_mode=0,
        handshake=0,
        refill=1,
        get_gpa=1,
        resp_valid=1,
        hit_count="single",
    )
    env.compare_cycle(expected, hit_cycle)
    wrong_get_gpa = replace(
        hit_cycle, notice=NoticeObservation(refill=1, get_gpa=0)
    )
    with pytest.raises(ScoreboardMismatch, match="M-HIT-REFILL-SINGLE"):
        env.compare_cycle(expected, wrong_get_gpa)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_transaction_field_validation():
    """Field builders reject unknown, missing and out-of-range fields."""
    ok = LookupRequest.from_fields({"vpn": 0x3F_FFFF_FFFF, "s2xlate": 3, "get_gpa": 1})
    assert (ok.vpn, ok.s2xlate, ok.get_gpa) == (0x3F_FFFF_FFFF, 3, 1)

    with pytest.raises(ValueError, match="missing required field"):
        LookupRequest.from_fields({"vpn": 1, "s2xlate": 0})
    with pytest.raises(ValueError, match="unknown field"):
        LookupRequest.from_fields(
            {"vpn": 1, "s2xlate": 0, "get_gpa": 0, "extra": 1}
        )
    with pytest.raises(ValueError, match="does not fit"):
        LookupRequest.from_fields({"vpn": 1 << 38, "s2xlate": 0, "get_gpa": 0})
    with pytest.raises(ValueError, match="must be an int"):
        LookupRequest.from_fields({"vpn": "bad", "s2xlate": 0, "get_gpa": 0})
    with pytest.raises(ValueError, match="missing required field"):
        Context.from_fields({"satp_asid": 0, "vsatp_asid": 0})
    with pytest.raises(ValueError, match="unknown field"):
        Context.from_fields(
            {"satp_asid": 0, "vsatp_asid": 0, "hgatp_vmid": 0, "bogus": 0}
        )
    reply_fields = asdict(_matching_reply_for(0x123, 0))
    assert ReplyResponse.from_fields(reply_fields).s1_entry_tag == 0x123 >> 3
    truncated = dict(reply_fields)
    truncated.pop("s1_entry_tag")
    with pytest.raises(ValueError, match="missing required field"):
        ReplyResponse.from_fields(truncated)
    extra_reply = dict(reply_fields)
    extra_reply["unknown"] = 0
    with pytest.raises(ValueError, match="unknown field"):
        ReplyResponse.from_fields(extra_reply)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_transaction_api_workflow(uca_ptwfilter_entry_itlb_env):
    """Offer, accept, response and finish work through the public transaction API."""
    env = uca_ptwfilter_entry_itlb_env
    await env.reset()
    with pytest.raises(WalkTimeoutError):
        await env.await_walk(timeout_cycles=2)

    with pytest.raises(ValueError, match="missing required field"):
        await env.offer_lookup({"vpn": 0x123, "s2xlate": 0})
    with pytest.raises(ValueError, match="unknown field"):
        await env.offer_lookup(
            {"vpn": 0x123, "s2xlate": 0, "get_gpa": 0, "bad": 1}
        )
    with pytest.raises(ValueError, match="does not fit"):
        await env.offer_lookup({"vpn": 1 << 38, "s2xlate": 0, "get_gpa": 0})

    request = {"vpn": 0x2A_BCDE_0123, "s2xlate": 1, "get_gpa": 1}
    ticket = await env.offer_lookup(request)
    assert ticket.offered_cycle >= 1
    assert ticket.accepted is True
    assert ticket.outcome == "allocated"
    assert ticket.slot == 0

    with pytest.raises(OutstandingTransactionError):
        await env.finish()
    pending = await env.finish(allow_pending=True)
    assert pending.pending == 1 and pending.occupancy == 1

    response = await env.await_walk(timeout_cycles=4)
    assert response.accepted is True
    assert response.valid == 1 and response.ready == 1
    assert (response.vpn, response.s2xlate) == (request["vpn"], request["s2xlate"])
    assert response.expected_slot == 0
    assert response.valid_width == 1
    assert response.vpn_width == 38
    assert response.s2xlate_width == 2
    assert response.notice_refill_width == 1
    assert response.notice_get_gpa_width == 1

    reply_fields = asdict(_matching_reply_for(request["vpn"], request["s2xlate"]))
    outcome = await env.send_reply(reply_fields)
    assert outcome.accepted is True
    assert outcome.hit_slots == (0,)
    assert outcome.released is True
    assert outcome.expected_refill == 1
    assert outcome.expected_get_gpa == 1
    assert outcome.judged_get_gpa is True
    assert outcome.observed_refill == outcome.expected_refill
    assert outcome.observed_get_gpa == outcome.expected_get_gpa
    assert outcome.observed_refill_width == 1
    assert outcome.observed_get_gpa_width == 1

    report = await env.finish(observe_cycles=2)
    assert report.pending == 0
    assert report.occupancy == 0
    assert report.observed_walk_valid == 0
    assert report.sent == 0


class _FakeLogic:
    """Minimal LogicValue-like wrapper used only for decode negative controls."""

    def __init__(self, value: int) -> None:
        self._value = value

    def as_int(self) -> int:
        return self._value
