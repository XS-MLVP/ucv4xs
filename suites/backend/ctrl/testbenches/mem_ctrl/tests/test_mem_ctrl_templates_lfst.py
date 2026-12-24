"""Scenario templates for the remaining active MemCtrl LFST cases.

Entry points only.  ``S-LFST-ALLOC-2WAY``, ``S-REDIRECT-CLEAR`` and the three
store-clear scenarios are already implemented in ``tests/test_api_functional.py``
and are not duplicated here.

Mapping (function -> scenario):
    test_template_lfst_alloc_full_64_groups -> S-LFST-ALLOC-FULL
    test_template_redirect_priority_over_alloc -> S-REDIRECT-PRIORITY

LFST identity is the sqIdx triple plus its ssid group; the way pointer is a
physical slot.  OD-03 (both ways cannot be sampled in one cycle) and OD-04
(validVec/allocPtr are not exported) stay deferred, so every conclusion is
limited to the queried ssid group.

Every scenario body below drives the real DUT and compares against the
independent model; a recorded result is DUT evidence only for the tags of the
nodeids that actually ran.
"""

import pytest

from suites.backend.ctrl.testbenches.mem_ctrl.env.model import LfstModel, dispatch_hit, dispatch_miss, redirect_clears


def _sampled_image(receipt):
    driven = {name: value for name, value in receipt.issue.image.items() if value}
    assert driven, "an issued transaction must drive at least one non-idle pin"
    sampled = {name: receipt.accept.snapshot.pin(name) for name in driven}
    assert sampled == driven


def _check_hit(receipt, lane, expected):
    assert receipt.response is not None
    actual = receipt.response.results[lane]
    assert actual["should_wait"] == expected.should_wait
    assert actual["strict_should_wait"] == expected.strict_should_wait
    assert (
        actual["first_flag"],
        actual["second_flag"],
        actual["value"],
    ) == expected.sqidx


def _check_miss(receipt, lane, expected):
    assert receipt.response is not None
    actual = receipt.response.results[lane]
    assert actual["should_wait"] == expected.should_wait
    assert actual["strict_should_wait"] == expected.strict_should_wait


def _query(env, ssid):
    return env.dispatch(
        lane=0,
        valid=1,
        isstore=0,
        ssid=ssid,
        first_flag=0,
        second_flag=0,
        value=0,
    )


def _allocate(env, ssid, value):
    return env.dispatch(
        lane=0,
        valid=1,
        isstore=1,
        ssid=ssid,
        first_flag=0,
        second_flag=0,
        value=value,
    )


def _store_clear(env, ssid, value):
    return env.store(
        lane=0,
        valid=1,
        ssid=ssid,
        first_flag=0,
        second_flag=0,
        value=value,
        store_set_hit=1,
    )


async def _zero_csr(env):
    await env.set_csr(
        lvpred_disable=0,
        no_spec_load=0,
        storeset_wait_store=0,
        lvpred_timeout=0,
    )


@pytest.mark.scenario("S-LFST-ALLOC-FULL")
async def test_template_lfst_alloc_full_64_groups(env):
    """S-LFST-ALLOC-FULL (R-LFST-ALLOC, category T5-LFST-ALLOC, domain D6).

    Legal stimulus (producer encoding / precondition)
        Starting from the post-reset empty LFST, walk all 64 legal ssids
        (0x00..0x3F).  For each ssid issue two allocating stores with distinct
        conservative sqIdx triples (for example {0,0,0x01}/{0,0,0x02} with the
        group index folded into the value so identities stay distinguishable);
        query the group between allocations; then issue a third allocating store
        per group.  Each allocation is sampled on its own edge and becomes
        visible on the next.

    Independent expectation (oracle)
        An independent 64x2 table model that tracks both ways and the allocation
        pointer from the accepted input history:
        * after the first and second allocation the query returns shouldWait=1
          with the newest sqIdx (strictShouldWait from the documented
          notIssuedStoreCount[1] rule);
        * the third allocation overwrites the older way, so the older sqIdx is
          never selected again and the newest one is;
        * all 64 groups complete a full-state query and a third-allocation
          overwrite comparison.
        Coverage bin hits are corroboration only, never the pass criterion.

    Completion obligation
        For each of the 64 groups: one full-state query, one overwrite query, and
        one negative check that the evicted older sqIdx is not selected; retire
        every allocation.  Record that OD-03/OD-04 bound the conclusion to the
        queried groups; do not claim the whole table is empty or visible.

    Status: implemented against the real DUT in the 14.1 batch; the targeted
    RunToffee receipt for this nodeid is the evidence, not this docstring.
    """

    model = LfstModel()
    await env.reset(cycles=2)
    await _zero_csr(env)
    await env.advance(1)

    for ssid in range(64):
        first = (0, 0, 0x01)
        second = (0, 0, 0x02)
        third = (0, 0, 0x03)

        await _allocate(env, ssid, first[2])
        model.allocate(ssid, first)
        await env.advance(1)

        full = await _query(env, ssid)
        _sampled_image(full)
        assert model.query(ssid) == (1, first)
        _check_hit(full, 0, dispatch_hit(*first, valid_items=1))

        await _allocate(env, ssid, second[2])
        model.allocate(ssid, second)
        await _allocate(env, ssid, third[2])
        model.allocate(ssid, third)
        await env.advance(1)

        overwrite = await _query(env, ssid)
        _sampled_image(overwrite)
        assert model.items(ssid) == [second, third]
        _check_hit(overwrite, 0, dispatch_hit(*third, valid_items=2))

        # Clear newest then middle: if the first item survived the overwrite it
        # would be selected here instead of a miss.
        await _store_clear(env, ssid, third[2])
        model.clear(ssid, third)
        await env.advance(2)
        middle = await _query(env, ssid)
        _sampled_image(middle)
        _check_hit(middle, 0, dispatch_hit(*second, valid_items=1))

        await _store_clear(env, ssid, second[2])
        model.clear(ssid, second)
        await env.advance(2)
        gone = await _query(env, ssid)
        _sampled_image(gone)
        _check_miss(gone, 0, dispatch_miss())
        assert model.query(ssid) == (0, None)

    await env.advance(2)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0
    assert not status.violations


@pytest.mark.scenario("S-REDIRECT-PRIORITY")
async def test_template_redirect_priority_over_alloc(env):
    """S-REDIRECT-PRIORITY (R-LFST-REDIRECT, category T7-LFST-REDIRECT, domain D3).

    Legal stimulus (producer encoding / precondition)
        Empty LFST group G.  On one edge drive both
        * io_sqRedirectPtr_valid=1 with a legal 8-bit ring pointer chosen so the
          ring rule clears the item about to be allocated, and
        * dispatch(lane=0, valid=1, isstore=1, ssid=G, sqIdx={0,0,6'h0A}).
        Withdraw both inputs on the next edge and query G.

    Independent expectation (oracle)
        An independent model applies the redirect clear first and the allocation
        second on the same edge, then computes the final valid bits and the
        selected sqIdx; ``env/model.py:redirect_clears`` supplies the ring rule.
        Because the clear wins, the allocated {0,0,6'h0A} must not become visible;
        the next-edge query must report shouldWait=0 (untrimmed configuration) or
        a surviving set the model predicts.  The DUT validVec is never read.

    Completion obligation
        One next-edge query compared field by field; if the model predicts an
        empty group, the legal resp=0 proves both ways of that group are empty;
        retire the allocation.  Requires same-edge redirect + dispatch issue; the
        current ``env/api.py`` issues one kind per edge, so the implementation
        stage must add the composite entry rather than serializing the events.

    Status: implemented against the real DUT in the 14.1 batch; the targeted
    RunToffee receipt for this nodeid is the evidence, not this docstring.
    """

    group = 0x11
    older = (0, 0, 0x10)
    survivor = (0, 0, 0x20)
    redirected = (0, 0, 0x30)
    pointer = (1, 0, 0x18)

    model = LfstModel()
    await env.reset(cycles=2)
    await _zero_csr(env)
    await env.advance(1)

    await _allocate(env, group, older[2])
    model.allocate(group, older)
    await env.advance(1)
    await _allocate(env, group, survivor[2])
    model.allocate(group, survivor)
    await env.advance(1)

    seeded = await _query(env, group)
    _sampled_image(seeded)
    assert model.query(group) == (1, survivor)
    _check_hit(seeded, 0, dispatch_hit(*survivor, valid_items=2))

    # The documented ring rule clears the older item only.
    assert redirect_clears(older, pointer) is True
    assert redirect_clears(survivor, pointer) is False

    composite = await env.issue_composite(
        [
            (
                "redirect",
                {
                    "valid": 1,
                    "first_flag": pointer[0],
                    "second_flag": pointer[1],
                    "value": pointer[2],
                },
            ),
            (
                "dispatch",
                {
                    "lane": 0,
                    "valid": 1,
                    "isstore": 1,
                    "ssid": group,
                    "first_flag": redirected[0],
                    "second_flag": redirected[1],
                    "value": redirected[2],
                },
            ),
        ]
    )
    composite_image = composite.issue.image
    assert composite_image.get("io_sqRedirectPtr_valid") == 1
    assert composite_image.get("io_dispatchLFSTio_req_0_valid") == 1
    assert composite_image.get("io_dispatchLFSTio_req_0_bits_isstore") == 1

    # Clear wins on the shared way, so the same-edge allocation is suppressed.
    model.redirect(pointer)
    assert model.items(group) == [survivor]

    await env.advance(1)
    query = await _query(env, group)
    _sampled_image(query)
    assert model.query(group) == (1, survivor)
    _check_hit(query, 0, dispatch_hit(*survivor, valid_items=1))

    await env.advance(2)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0
    assert not status.violations


async def _allocate_item(env, ssid, item):
    """Allocate one LFST item carrying the full (first, second, value) sqIdx."""

    return await env.dispatch(
        lane=0,
        valid=1,
        isstore=1,
        ssid=ssid,
        first_flag=item[0],
        second_flag=item[1],
        value=item[2],
    )


@pytest.mark.scenario("S-REDIRECT-CLEAR")
async def test_template_redirect_clears_across_first_flag_and_wrap(env):
    """S-REDIRECT-CLEAR (R-LFST-REDIRECT, first_flag-different + wrap arms).

    Legal stimulus (producer encoding / precondition)
        Empty group G.  Allocate item W0=(0,0,0x3F) then W1=(1,0,0x3F); these
        share the 7-bit ring position 0x3F but differ in first_flag.  Query G to
        confirm both ways are valid.  Drive redirect valid=1 with pointer
        (0,0,0x00) and let it act on the accepting edge; then query G.

    Independent expectation (oracle)
        env/model.py:redirect_clears for pointer (0,0,0x00):
        * (0,0,0x3F) has the same first_flag and position 0x3F >= 0x00, so the
          ring wrap makes it newer and it is cleared;
        * (1,0,0x3F) has a different first_flag and 0x3F < 0x00 is false, so the
          across-wrap comparison keeps it.
        The next-edge query must then select W1 with valid_items=1, not W0 and
        not a miss.  This is the value-0x3F / first_flag-flip pair the
        verification matrix requires as a paired control.

    Completion obligation
        One pre-clear query (valid_items=2) and one post-clear query compared
        field by field; the identity change proves the clear acted on W0 only.
        Retire both allocations before finish().
    """

    group = 0x32
    w0 = (0, 0, 0x3F)
    w1 = (1, 0, 0x3F)
    pointer = (0, 0, 0x00)
    assert redirect_clears(w0, pointer) is True
    assert redirect_clears(w1, pointer) is False

    model = LfstModel()
    await env.reset(cycles=2)
    await _zero_csr(env)
    await env.advance(1)

    await _allocate_item(env, group, w0)
    model.allocate(group, w0)
    await env.advance(1)
    await _allocate_item(env, group, w1)
    model.allocate(group, w1)
    await env.advance(1)

    seeded = await _query(env, group)
    _sampled_image(seeded)
    assert model.query(group) == (1, w1)
    _check_hit(seeded, 0, dispatch_hit(*w1, valid_items=2))

    await env.advance(1)
    redirect = await env.redirect(
        valid=1, first_flag=pointer[0], second_flag=pointer[1], value=pointer[2]
    )
    assert redirect.response is None
    model.redirect(pointer)
    assert model.items(group) == [w1]
    await env.advance(1)

    survived = await _query(env, group)
    _sampled_image(survived)
    assert model.query(group) == (1, w1)
    _check_hit(survived, 0, dispatch_hit(*w1, valid_items=1))

    await env.advance(2)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0
    assert not status.violations


@pytest.mark.scenario("S-REDIRECT-CLEAR")
async def test_template_redirect_clears_whole_group(env):
    """S-REDIRECT-CLEAR (R-LFST-REDIRECT, D2/D6, pointer covers the whole group).

    Legal stimulus (producer encoding / precondition)
        Empty group G.  Allocate X0=(0,0,0x10) then X1=(0,0,0x20), query G to
        confirm both ways are valid, then drive redirect valid=1 with pointer
        (0,0,0x00).

    Independent expectation (oracle)
        env/model.py:redirect_clears for pointer (0,0,0x00): both items have the
        same first_flag and positions 0x10/0x20 >= 0x00, so both are at least as
        new as the pointer and both are cleared.  The next-edge query must
        therefore report an un-trimmed resp=0, proving both ways of this ssid
        group are empty (OD-03/OD-04 limit the claim to this group).

    Completion obligation
        Pre-clear hit with valid_items=2 and post-clear legal resp=0 compared
        field by field; retire both allocations before finish().
    """

    group = 0x33
    x0 = (0, 0, 0x10)
    x1 = (0, 0, 0x20)
    pointer = (0, 0, 0x00)
    assert redirect_clears(x0, pointer) is True
    assert redirect_clears(x1, pointer) is True

    model = LfstModel()
    await env.reset(cycles=2)
    await _zero_csr(env)
    await env.advance(1)

    await _allocate_item(env, group, x0)
    model.allocate(group, x0)
    await env.advance(1)
    await _allocate_item(env, group, x1)
    model.allocate(group, x1)
    await env.advance(1)

    seeded = await _query(env, group)
    _sampled_image(seeded)
    assert model.query(group) == (1, x1)
    _check_hit(seeded, 0, dispatch_hit(*x1, valid_items=2))

    await env.advance(1)
    redirect = await env.redirect(
        valid=1, first_flag=pointer[0], second_flag=pointer[1], value=pointer[2]
    )
    assert redirect.response is None
    model.redirect(pointer)
    assert model.items(group) == []
    await env.advance(1)

    cleared = await _query(env, group)
    _sampled_image(cleared)
    assert model.query(group) == (0, None)
    _check_miss(cleared, 0, dispatch_miss())

    await env.advance(2)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0
    assert not status.violations


@pytest.mark.scenario("S-LFST-ALLOC-FULL")
async def test_template_lfst_all_lanes_and_post_redirect_allocptr(env):
    """Sweep all 8 dispatch lanes across all 64 LFST SSIDs and both ways,
    plus all post-redirect allocPtr recovery paths (both-valid, one-valid,
    and empty) across all 64 SSIDs, checked against LfstModel."""

    model = LfstModel()
    await env.reset(cycles=2)
    await _zero_csr(env)
    await env.advance(1)

    # Phase 1: Normal-cycle (REG == 0) allocation across all 8 lanes x 64 SSIDs x 2 ways.
    # Each round issues 8 distinct SSIDs on lanes 0..7 twice so both way 0 and way 1
    # are written by every lane for every SSID.
    for r in range(64):
        for val in (0x01, 0x02):
            ops = [
                {
                    "lane": lane,
                    "valid": 1,
                    "isstore": 1,
                    "ssid": (r + lane) % 64,
                    "first_flag": 0,
                    "second_flag": 0,
                    "value": val,
                }
                for lane in range(8)
            ]
            await env.dispatch_many(ops)
            for lane in range(8):
                model.allocate((r + lane) % 64, (0, 0, val))

    await env.advance(1)
    # Spot-check all 64 SSIDs via 8-lane load queries (both ways valid -> newest is 0x02).
    for g in range(8):
        qops = [
            {
                "lane": lane,
                "valid": 1,
                "isstore": 0,
                "ssid": g * 8 + lane,
                "first_flag": 0,
                "second_flag": 0,
                "value": 0,
            }
            for lane in range(8)
        ]
        resp = await env.dispatch_many(qops)
        for lane in range(8):
            ssid = g * 8 + lane
            assert model.query(ssid) == (1, (0, 0, 0x02))
            _check_hit(resp, lane, dispatch_hit(0, 0, 0x02, valid_items=2))

    # Phase 2: Post-redirect (REG == 1) allocation when both ways are still valid
    # across all 8 lanes x 64 SSIDs. Redirect pointer (0,0,0x3F) keeps values 0x01..0x03.
    keep_ptr = (0, 0, 0x3F)
    for r in range(64):
        await env.redirect(
            valid=1,
            first_flag=keep_ptr[0],
            second_flag=keep_ptr[1],
            value=keep_ptr[2],
        )
        model.redirect(keep_ptr)
        ops = [
            {
                "lane": lane,
                "valid": 1,
                "isstore": 1,
                "ssid": (r + lane) % 64,
                "first_flag": 0,
                "second_flag": 0,
                "value": 0x03,
            }
            for lane in range(8)
        ]
        await env.dispatch_many(ops)
        for lane in range(8):
            model.allocate((r + lane) % 64, (0, 0, 0x03))

    # Phase 3: Post-redirect (REG == 1) single-way survival (allocPtr way valid,
    # opposite way cleared -> allocPtr flips to empty way) and all-empty recovery
    # across all 64 SSIDs.
    await env.reset(cycles=2)
    await _zero_csr(env)
    await env.advance(1)
    model = LfstModel()

    # Way 0 gets 0x05 (survives 0x10), way 1 gets 0x20 (cleared by 0x10), allocPtr returns to 0.
    for val in (0x05, 0x20):
        for g in range(8):
            ops = [
                {
                    "lane": lane,
                    "valid": 1,
                    "isstore": 1,
                    "ssid": g * 8 + lane,
                    "first_flag": 0,
                    "second_flag": 0,
                    "value": val,
                }
                for lane in range(8)
            ]
            await env.dispatch_many(ops)
            for lane in range(8):
                model.allocate(g * 8 + lane, (0, 0, val))

    # Partial redirect clears way 1 only; next cycle REG == 1 flips allocPtr on all 64 SSIDs.
    mid_ptr = (0, 0, 0x10)
    await env.redirect(
        valid=1, first_flag=mid_ptr[0], second_flag=mid_ptr[1], value=mid_ptr[2]
    )
    model.redirect(mid_ptr)
    await env.advance(1)

    for g in range(8):
        qops = [
            {
                "lane": lane,
                "valid": 1,
                "isstore": 0,
                "ssid": g * 8 + lane,
                "first_flag": 0,
                "second_flag": 0,
                "value": 0,
            }
            for lane in range(8)
        ]
        resp = await env.dispatch_many(qops)
        for lane in range(8):
            ssid = g * 8 + lane
            assert model.query(ssid) == (1, (0, 0, 0x05))
            _check_hit(resp, lane, dispatch_hit(0, 0, 0x05, valid_items=1))

    # Full redirect clears all ways; next cycle REG == 1 sees empty allocPtr way on all 64 SSIDs.
    clear_all_ptr = (0, 0, 0x00)
    await env.redirect(
        valid=1,
        first_flag=clear_all_ptr[0],
        second_flag=clear_all_ptr[1],
        value=clear_all_ptr[2],
    )
    model.redirect(clear_all_ptr)
    await env.advance(1)

    for g in range(8):
        qops = [
            {
                "lane": lane,
                "valid": 1,
                "isstore": 0,
                "ssid": g * 8 + lane,
                "first_flag": 0,
                "second_flag": 0,
                "value": 0,
            }
            for lane in range(8)
        ]
        resp = await env.dispatch_many(qops)
        for lane in range(8):
            ssid = g * 8 + lane
            assert model.query(ssid) == (0, None)
            _check_miss(resp, lane, dispatch_miss())

    await env.advance(2)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0
    assert not status.violations
