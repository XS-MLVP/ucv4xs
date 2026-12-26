"""Self-checks for the PTWFilterEntry_2 environment, sampler and comparator.

All tests are marked ``selftest`` and ``envcheck``: they validate the test
facility itself (immutable pre-edge sampling, independent comparison, width
reporting, completion obligations, first-error location) and never count as
DUT functional coverage or evidence for a requirement.
"""

from dataclasses import replace

import pytest
from toffee import ScoreboardMismatch

from suites.memblock.mmu.testbenches.ptwfilter_entry_store.env.ucagent import (
    CycleInputs,
    ExpectedOutput,
    OutputSnapshot,
    PTWResponse,
    TLBRequest,
)


def _mode0_match(vpn, asid=3, **overrides):
    base = dict(
        s2xlate=0,
        s1_entry_tag=(vpn >> 3) & ((1 << 35) - 1),
        s1_entry_asid=asid,
        s1_entry_level=0,
        s1_entry_n=0,
        s1_entry_perm_g=0,
        s1_addr_low=0,
        s1_valididx=1 << (vpn & 7),
    )
    base.update(overrides)
    return PTWResponse(**base)


def _recorder():
    calls = []

    def check(name, expected, actual):
        calls.append((name, expected, actual))

    return calls, check


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_output_widths_match_specification(uca_ptwfilter_entry_store_env):
    """Every sampled output field reports the specification width."""
    env = uca_ptwfilter_entry_store_env
    await env.reset()
    widths = env.check_widths()
    assert widths == {
        "ptw_req_0_valid": 1,
        "ptw_req_0_vpn": 38,
        "ptw_req_0_s2xlate": 2,
        "refill": 1,
        "getGpa": 1,
        "fromHwPrefetch": 1,
    }


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_positive_sample_and_single_field_negatives(uca_ptwfilter_entry_store_env):
    """Known-good real transaction passes; one-field snapshots fail at field."""
    env = uca_ptwfilter_entry_store_env
    await env.reset()
    env.set_csr(satp_asid=3)
    a = TLBRequest(vpn=0x12340, s2xlate=0, getGpa=1, fromHwPrefetch=0)

    idle_obs = await env.cycle(CycleInputs(ready=1), check=False)
    expect_idle = ExpectedOutput(
        valid=0, vpn=0, s2xlate=0, refill=0, getGpa=0, fromHwPrefetch=0,
        compare_vpn=False, compare_attr=False,
    )
    env.compare(expect_idle, idle_obs.snapshot)

    alloc_obs = await env.cycle(CycleInputs(req0=a, ready=1), check=False)
    assert alloc_obs.snapshot.valid == 0
    env.compare(expect_idle, alloc_obs.snapshot)

    issue_obs = await env.cycle(CycleInputs(ready=1), check=False)
    expect_issue = ExpectedOutput(
        valid=1, vpn=0x12340, s2xlate=0, refill=0, getGpa=0, fromHwPrefetch=0,
        compare_vpn=True, compare_attr=False,
    )
    env.compare(expect_issue, issue_obs.snapshot)
    assert issue_obs.snapshot.valid == 1
    assert issue_obs.snapshot.vpn == 0x12340

    resp = _mode0_match(a.vpn)
    resp_obs = await env.cycle(CycleInputs(resp=resp, ready=0), check=False)
    expect_resp = ExpectedOutput(
        valid=0, vpn=0, s2xlate=0, refill=1, getGpa=1, fromHwPrefetch=0,
        compare_vpn=False, compare_attr=True,
    )
    env.compare(expect_resp, resp_obs.snapshot)
    assert resp_obs.event.released_slots == (0,)

    after_obs = await env.cycle(CycleInputs(ready=0), check=False)
    assert after_obs.snapshot.refill == 0
    env.compare(expect_idle, after_obs.snapshot)
    status = await env.finish()
    assert status["outstanding"] == 0
    assert status["accepted"] == 1
    assert status["issued"] == 1
    assert status["released"] == 1

    # Single-field deviations of the issue snapshot fail at that field.
    for field, bad_value in (
        ("valid", 0),
        ("vpn", issue_obs.snapshot.vpn ^ 1),
        ("s2xlate", 2),
    ):
        bad = issue_obs.snapshot.with_field(field, bad_value)
        with pytest.raises(ScoreboardMismatch, match=field):
            env.compare(expect_issue, bad)

    # Invalid-period payload changes and refill=0 attribute changes are not
    # contract-defined fields in those cycles and must not be rejected.
    for field, bad_value in (("vpn", 1), ("s2xlate", 2)):
        bad = idle_obs.snapshot.with_field(field, bad_value)
        env.compare(expect_idle, bad)
    for field, bad_value in (("getGpa", 0), ("fromHwPrefetch", 1)):
        bad = issue_obs.snapshot.with_field(field, bad_value)
        env.compare(expect_issue, bad)

    # Response-release snapshot: refill/attribute deviations fail.
    for field, bad_value in (
        ("refill", 0),
        ("getGpa", 0),
        ("fromHwPrefetch", 1),
    ):
        bad = resp_obs.snapshot.with_field(field, bad_value)
        with pytest.raises(ScoreboardMismatch, match=field):
            env.compare(expect_resp, bad)

    # First error follows comparison order when multiple fields deviate.
    both = issue_obs.snapshot.with_field("valid", 0).with_field("vpn", 0)
    with pytest.raises(ScoreboardMismatch, match="valid"):
        env.compare(expect_issue, both)

    # A wrong expected value through the same comparator is also rejected.
    wrong_expected = replace(expect_issue, vpn=expect_issue.vpn ^ 0x40)
    with pytest.raises(ScoreboardMismatch, match="vpn"):
        env.compare(wrong_expected, issue_obs.snapshot)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_completion_obligation_not_silently_cleared(uca_ptwfilter_entry_store_env):
    """finish() rejects outstanding entries without auto-flush or reset."""
    env = uca_ptwfilter_entry_store_env
    await env.reset()
    env.set_csr(satp_asid=3)
    a = TLBRequest(vpn=0x24680, s2xlate=0, getGpa=0, fromHwPrefetch=1)
    obs = await env.cycle(CycleInputs(req0=a, ready=0), check=False)
    assert obs.event.accepted0 is True
    assert len(env.outstanding()) == 1
    with pytest.raises(AssertionError, match="outstanding entries not settled"):
        await env.finish()
    assert len(env.outstanding()) == 1

    resp = _mode0_match(a.vpn)
    await env.cycle(CycleInputs(resp=resp, ready=0), check=False)
    assert env.outstanding() == []
    status = await env.finish(observe_cycles=1)
    assert status["outstanding"] == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_controlled_width_report_and_restored_bit(uca_ptwfilter_entry_store_env):
    """Missing output bits are separate gaps; restored bits are compared."""
    env = uca_ptwfilter_entry_store_env
    await env.reset()
    env.set_csr(satp_asid=3)
    a = TLBRequest(vpn=0x12340, s2xlate=0, getGpa=1, fromHwPrefetch=0)
    await env.cycle(CycleInputs(req0=a, ready=1), check=False)
    issue = await env.cycle(CycleInputs(ready=1), check=False)
    expect = ExpectedOutput(
        valid=1, vpn=0x12340, s2xlate=0, refill=0, getGpa=0, fromHwPrefetch=0,
        compare_vpn=True, compare_attr=False,
    )
    base = issue.snapshot
    env.compare(expect, base)

    # Controlled clipped snapshot: all observable bits still compare and pass.
    clipped_widths = dict(base.widths)
    clipped_widths["ptw_req_0_vpn"] = 37
    clipped_vpn = base.vpn & ((1 << 37) - 1)
    clipped = base.with_field("vpn", clipped_vpn)
    clipped = OutputSnapshot(
        valid=clipped.valid,
        vpn=clipped.vpn,
        s2xlate=clipped.s2xlate,
        refill=clipped.refill,
        getGpa=clipped.getGpa,
        fromHwPrefetch=clipped.fromHwPrefetch,
        widths=clipped_widths,
    )
    assert env.comparator.width_gaps(clipped) == [
        {"port": "ptw_req_0_vpn", "spec_width": 38, "actual_width": 37}
    ]
    env.compare(expect, clipped)
    calls, check = _recorder()
    env.check_widths(clipped, check_fn=check)
    assert ("width.ptw_req_0_vpn", 38, 37) in calls

    # Only the restored high bit is wrong in a specification-width snapshot;
    # the same comparison path must fail at the vpn field.
    restored = base.with_field("vpn", base.vpn ^ (1 << 37))
    with pytest.raises(ScoreboardMismatch, match="vpn"):
        env.compare(expect, restored)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_illegal_inputs_and_unknown_fields_rejected(uca_ptwfilter_entry_store_env):
    """Boundary validation rejects illegal encodings and unknown fields."""
    env = uca_ptwfilter_entry_store_env
    with pytest.raises(ValueError):
        TLBRequest(vpn=1 << 38)
    with pytest.raises(ValueError):
        PTWResponse(s2xlate=0, s1_entry_asid=1 << 16)
    with pytest.raises(ValueError):
        CycleInputs(ready=2)
    snap = env.observations[-1].snapshot
    with pytest.raises(KeyError):
        snap.with_field("unknown", 1)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_public_transaction_api_and_field_validation(uca_ptwfilter_entry_store_env):
    """Public API separates offered/accepted/returned/completion and validates."""
    # Field validation: unknown and missing fields are rejected explicitly.
    env = uca_ptwfilter_entry_store_env
    with pytest.raises(ValueError, match="unknown fields"):
        TLBRequest.from_mapping({"vpn": 1, "bogus": 0})
    with pytest.raises(ValueError, match="missing required fields"):
        TLBRequest.from_mapping({"s2xlate": 0})
    with pytest.raises(ValueError, match="unknown fields"):
        PTWResponse.from_mapping({"s2xlate": 0, "bogus": 1})
    with pytest.raises(ValueError, match="missing required fields"):
        PTWResponse.from_mapping({"s1_entry_asid": 3})
    with pytest.raises(TypeError):
        TLBRequest()
    with pytest.raises(TypeError):
        TLBRequest(vpn=1, bogus=0)
    with pytest.raises(TypeError):
        PTWResponse()
    with pytest.raises(TypeError):
        PTWResponse(s2xlate=0, bogus=1)
    req = TLBRequest.from_mapping({"vpn": 0x12340, "getGpa": 1})
    assert req == TLBRequest(vpn=0x12340, getGpa=1)
    resp_map = PTWResponse.from_mapping({"s2xlate": 0, "s1_entry_asid": 3})
    assert resp_map == PTWResponse(s2xlate=0, s1_entry_asid=3)
    assert CycleInputs.from_mapping({}) == CycleInputs()
    with pytest.raises(ValueError, match="unknown fields"):
        CycleInputs.from_mapping({"bogus": 1})

    # API argument validation before any pin is driven.
    with pytest.raises(TypeError):
        await env.offer_request({"vpn": 1})
    with pytest.raises(ValueError, match="lane"):
        await env.offer_request(req, lane=2)
    with pytest.raises(TypeError):
        await env.send_response({"s2xlate": 0})

    env.set_csr(satp_asid=3)
    a = TLBRequest(vpn=0x12340, s2xlate=0, getGpa=1, fromHwPrefetch=0)

    # Offered does not mean accepted: duplicate offered request is suppressed.
    first = await env.offer_request(a, lane=0, ready=0)
    assert first.offered is True
    assert first.accepted is True
    assert first.duplicate is False
    assert first.overflow is False
    assert first.slot == 0
    assert first.observation.expected.compare_vpn is False

    dup = await env.offer_request(a, lane=0, ready=0)
    assert dup.offered is True
    assert dup.accepted is False
    assert dup.duplicate is True
    assert dup.slot is None
    assert len(env.outstanding()) == 1

    # Response return is reported separately from completion obligations.
    response = _mode0_match(a.vpn)
    outcome = await env.send_response(response, ready=0)
    assert outcome.returned == 1
    assert outcome.released_keys == (a.key,)
    assert outcome.released_slots == (0,)
    assert outcome.expected.refill == 1
    assert outcome.expected.getGpa == 1
    assert outcome.expected.fromHwPrefetch == 0
    assert outcome.widths["ptw_req_0_vpn"] == 38
    assert env.outstanding() == []
    status = await env.finish()
    assert status["outstanding"] == 0
    assert status["offered"] == 2
    assert status["accepted"] == 1
    assert status["released"] == 1
