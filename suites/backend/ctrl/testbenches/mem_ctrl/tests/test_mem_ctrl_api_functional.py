"""Real-DUT functional scenarios for the MemCtrl transaction API.

Each case drives the real native MemCtrl through the environment's single
``Execution`` clock backend with the validated API in ``env/api.py``, samples the
first contract response at the documented phase, and compares it with the
independent expectations in ``env/model.py``.  No test writes a pin directly,
adds a second stepper, polls until a value matches, or derives its expectation
from a DUT output.

The ``scenario`` marker names the verification-specification entry that a case
implements (``docs/spec/verification/MemCtrl.md``).  A case implements exactly
that scenario: dispatch miss, allocation negatives, 2-way allocation,
store-clear hit/miss/dual, redirect clear, SSIT read miss and SSIT
same-address update.  Every other scenario in the matrix stays unimplemented
and is not claimed here.

Stimulus stays inside the conservative encoder domain because R-LEGAL-INPUT is
still open.  R-UNINIT and R-SCRUB-PERIOD stay untouched: no read is taken on an
address outside the confirmed post-reset scrub and no periodic-scrub timing is
asserted.  strict is compared only where the tagged scenario defines it.
"""

import pytest

from suites.backend.ctrl.testbenches.mem_ctrl.env.model import (
    dispatch_hit,
    dispatch_miss,
    folded_pc_ssid,
    redirect_clears,
)


# ---------------------------------------------------------------------------
# Independent-oracle self-check (not DUT credit)
# ---------------------------------------------------------------------------


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_redirect_ring_rule_paired_controls():
    """The two documented P-LFST-REDIRECT cases must stay distinguishable."""

    pointer = (0, 0, 0x20)
    assert redirect_clears((0, 0, 0x20), pointer)  # equal item, equal first_flag
    assert redirect_clears((0, 0, 0x21), pointer)  # newer pair, equal first_flag
    assert not redirect_clears((0, 0, 0x10), pointer)  # older pair, equal flag
    assert redirect_clears((1, 0, 0x10), pointer)  # older pair, first_flag differs
    assert not redirect_clears((1, 0, 0x21), pointer)  # newer pair, flag differs
    # Ring wrap: the same 0x3F position is newer when first_flag is equal and
    # older when first_flag flips, so the two arms cannot be swapped silently.
    assert redirect_clears((0, 0, 0x3F), (0, 0, 0x00))
    assert not redirect_clears((0, 0, 0x3F), (1, 0, 0x00))


# ---------------------------------------------------------------------------
# Receipt helpers: traceable accept image, field-level response comparison
# ---------------------------------------------------------------------------


def _sampled_image(receipt):
    """The accepting edge must carry exactly the issued non-idle input image."""

    driven = {name: value for name, value in receipt.issue.image.items() if value}
    assert driven, "an issued transaction must drive at least one non-idle pin"
    sampled = {name: receipt.accept.snapshot.pin(name) for name in driven}
    assert sampled == driven


def _dispatch_hit(receipt, expected):
    """Compare a hit response field by field (all three result fields)."""

    assert receipt.response is not None
    assert receipt.response.latency_edges == 0  # combinational resp, same edge
    actual = receipt.response.results[0]
    assert actual["should_wait"] == expected.should_wait
    assert actual["strict_should_wait"] == expected.strict_should_wait
    assert (
        actual["first_flag"],
        actual["second_flag"],
        actual["value"],
    ) == expected.sqidx


def _dispatch_miss(receipt, expected):
    """Compare shouldWait/strictShouldWait; sqIdx is not scored on a miss.

    OD-02 leaves the consumer obligation for sqIdx undefined when shouldWait
    is low, so a miss sample cannot be used to pass or fail that field.
    """

    assert receipt.response is not None
    actual = receipt.response.results[0]
    assert actual["should_wait"] == expected.should_wait
    assert actual["strict_should_wait"] == expected.strict_should_wait


def _ssit_valid(receipt, expected_valid):
    """Compare io_ssit2Rename_<lane>.valid for the first post-ren sample."""

    assert receipt.response is not None
    assert receipt.response.latency_edges == 1  # registered result, next edge
    actual = receipt.response.results[0]
    assert actual["valid"] == expected_valid
    return actual


async def _zero_csr(env):
    await env.set_csr(
        lvpred_disable=0,
        no_spec_load=0,
        storeset_wait_store=0,
        lvpred_timeout=0,
    )


def _query(env, ssid, value=0):
    return env.dispatch(
        lane=0,
        valid=1,
        isstore=0,
        ssid=ssid,
        first_flag=0,
        second_flag=0,
        value=value,
    )


def _allocate(env, ssid, value, lane=0):
    return env.dispatch(
        lane=lane,
        valid=1,
        isstore=1,
        ssid=ssid,
        first_flag=0,
        second_flag=0,
        value=value,
    )


def _store_clear(env, ssid, value, *, store_set_hit=1, lane=0):
    return env.store(
        lane=lane,
        valid=1,
        ssid=ssid,
        first_flag=0,
        second_flag=0,
        value=value,
        store_set_hit=store_set_hit,
    )


# ---------------------------------------------------------------------------
# S-DISPATCH-MISS (R-DISPATCH-WAIT, result domain D2)
# ---------------------------------------------------------------------------


@pytest.mark.api
@pytest.mark.scenario("S-DISPATCH-MISS")
async def test_api_dispatch_miss_on_reset_group(env):
    """An empty ssid group answers shouldWait=0 and strictShouldWait=0.

    Only isstore=0 queries are used: a valid isstore=1 request is an
    allocation request under P-LFST-ALLOC, not a query of an empty group.
    """

    await env.reset(cycles=2)
    await _zero_csr(env)
    await env.advance(1)

    expected = dispatch_miss()
    for ssid in (0x05, 0x3F):
        query = await _query(env, ssid)
        _sampled_image(query)
        assert query.accept.snapshot.dispatch_req(0).valid == 1
        _dispatch_miss(query, expected)
        await env.advance(1)

    await env.advance(1)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0
    assert not status.violations
    assert status.comparisons > 0  # the closed-form checker did run


# ---------------------------------------------------------------------------
# S-LFST-ALLOC-NEG (R-LFST-ALLOC, result domain D2)
# ---------------------------------------------------------------------------


@pytest.mark.api
@pytest.mark.scenario("S-LFST-ALLOC-NEG")
async def test_api_non_allocating_requests_leave_group_empty(env):
    """isstore=0 or req.valid=0 must not create an LFST entry."""

    ssid = 0x11
    await env.reset(cycles=2)
    await _zero_csr(env)
    await env.advance(1)

    # Negative 1: valid request without isstore -- a legal dispatch query.
    no_store = await _query(env, ssid, value=0x0A)
    _sampled_image(no_store)
    _dispatch_miss(no_store, dispatch_miss())
    await env.advance(1)

    # Negative 2: store flag set but req.valid=0, so the edge must not allocate.
    # OD-01 leaves the consumer obligation for a req.valid=0 resp undefined, so
    # the negative is proven by the follow-up query, not by that resp.
    idle_req = await env.dispatch(
        lane=0,
        valid=0,
        isstore=1,
        ssid=ssid,
        first_flag=0,
        second_flag=0,
        value=0x0B,
    )
    _sampled_image(idle_req)
    await env.advance(1)

    query = await _query(env, ssid)
    _sampled_image(query)
    _dispatch_miss(query, dispatch_miss())

    await env.advance(2)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0
    assert not status.violations


# ---------------------------------------------------------------------------
# S-LFST-ALLOC-2WAY (R-LFST-ALLOC, result domains D1/D6)
# ---------------------------------------------------------------------------


@pytest.mark.api
@pytest.mark.scenario("S-LFST-ALLOC-2WAY")
async def test_api_two_way_allocation_covers_oldest(env):
    """Two ways fill in order, the third write covers the oldest item.

    The write index follows the documented allocation pointer (allocPtr is the
    previous write pointer, so the next write is allocPtr+1), not "the first
    free way".  Exposing the second way uses a documented store.issue clear of
    the currently visible item because the two ways cannot be sampled in one
    cycle (OD-03).
    """

    ssid = 0x12
    await env.reset(cycles=2)
    await _zero_csr(env)
    await env.advance(1)

    await _allocate(env, ssid, 0x01)
    await env.advance(1)
    first = await _query(env, ssid)
    _sampled_image(first)
    _dispatch_hit(first, dispatch_hit(0, 0, 0x01))

    await env.advance(1)
    await _allocate(env, ssid, 0x02)
    await env.advance(1)
    second = await _query(env, ssid)
    _sampled_image(second)
    # Both ways now hold a valid item, so P-DISPATCH-WAIT sets
    # notIssuedStoreCount[1] and strictShouldWait becomes 1.
    _dispatch_hit(second, dispatch_hit(0, 0, 0x02, valid_items=2))

    # Clear the visible newer item; the older way must still be selected.
    await env.advance(1)
    clear_second = await _store_clear(env, ssid, 0x02)
    assert clear_second.response is None  # store.issue has no response port
    await env.advance(2)
    exposed = await _query(env, ssid)
    _sampled_image(exposed)
    _dispatch_hit(exposed, dispatch_hit(0, 0, 0x01))

    # Third allocation: allocPtr was left pointing at way1, so the next write
    # goes to way0 and covers the oldest item 0x01.
    await env.advance(1)
    await _allocate(env, ssid, 0x03)
    await env.advance(1)
    third = await _query(env, ssid)
    _sampled_image(third)
    _dispatch_hit(third, dispatch_hit(0, 0, 0x03))

    # Clearing the newest item must now leave the group empty: if 0x01 were
    # still present it would be selected here instead of resp=0.
    await env.advance(1)
    clear_third = await _store_clear(env, ssid, 0x03)
    assert clear_third.response is None
    await env.advance(2)
    oldest_gone = await _query(env, ssid)
    _sampled_image(oldest_gone)
    _dispatch_miss(oldest_gone, dispatch_miss())

    await env.advance(2)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0
    assert not status.violations


# ---------------------------------------------------------------------------
# S-STORE-CLEAR-HIT (R-LFST-STORE-CLEAR, result domains D1/D6)
# ---------------------------------------------------------------------------


@pytest.mark.api
@pytest.mark.scenario("S-STORE-CLEAR-HIT")
async def test_api_store_clear_hit_releases_group(env):
    """A matching store.issue clears the only entry, so the group answers 0."""

    ssid = 0x13
    await env.reset(cycles=2)
    await _zero_csr(env)
    await env.advance(1)

    await _allocate(env, ssid, 0x05)
    await env.advance(1)
    before = await _query(env, ssid)
    _sampled_image(before)
    _dispatch_hit(before, dispatch_hit(0, 0, 0x05))

    # P-LFST-STORE-ISSUE: the matching clear is effective about two edges later.
    await env.advance(1)
    clear = await _store_clear(env, ssid, 0x05)
    assert clear.response is None
    await env.advance(2)

    after = await _query(env, ssid)
    _sampled_image(after)
    # The group held exactly one item, so a legal un-trimmed resp=0 proves
    # both ways are empty (OD-03/OD-04 bound this to this ssid only).
    _dispatch_miss(after, dispatch_miss())

    await env.advance(1)
    stable = await _query(env, ssid)
    _dispatch_miss(stable, dispatch_miss())

    await env.advance(2)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0
    assert not status.violations


# ---------------------------------------------------------------------------
# S-STORE-CLEAR-MISS (R-LFST-STORE-CLEAR, result domains D2/D6)
# ---------------------------------------------------------------------------


@pytest.mark.api
@pytest.mark.scenario("S-STORE-CLEAR-MISS")
async def test_api_store_clear_miss_keeps_entry(env):
    """storeSetHit=0 or a non-matching sqIdx must not change the entry."""

    ssid = 0x14
    await env.reset(cycles=2)
    await _zero_csr(env)
    await env.advance(1)

    await _allocate(env, ssid, 0x05)
    await env.advance(1)
    before = await _query(env, ssid)
    _sampled_image(before)
    _dispatch_hit(before, dispatch_hit(0, 0, 0x05))

    # (a) valid store.issue but storeSetHit=0: no clear.
    await env.advance(1)
    no_hit = await _store_clear(env, ssid, 0x05, store_set_hit=0)
    assert no_hit.response is None
    await env.advance(2)
    kept = await _query(env, ssid)
    _sampled_image(kept)
    _dispatch_hit(kept, dispatch_hit(0, 0, 0x05))

    # (b) storeSetHit=1 but the sqIdx does not match the stored item: no clear.
    await env.advance(1)
    no_match = await _store_clear(env, ssid, 0x09)
    assert no_match.response is None
    await env.advance(2)
    still = await _query(env, ssid)
    _sampled_image(still)
    _dispatch_hit(still, dispatch_hit(0, 0, 0x05))

    await env.advance(2)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0
    assert not status.violations


# ---------------------------------------------------------------------------
# S-STORE-CLEAR-DUAL (R-LFST-STORE-CLEAR, result domain D3)
# ---------------------------------------------------------------------------


@pytest.mark.api
@pytest.mark.scenario("S-STORE-CLEAR-DUAL")
async def test_api_store_clear_two_lanes_same_edge(env):
    """Both store.issue lanes clear their own ssid entry on the same edge."""

    group_a = 0x21
    group_b = 0x22
    await env.reset(cycles=2)
    await _zero_csr(env)
    await env.advance(1)

    await _allocate(env, group_a, 0x21)
    await env.advance(1)
    await _allocate(env, group_b, 0x22)
    await env.advance(1)

    seen_a = await _query(env, group_a)
    _sampled_image(seen_a)
    _dispatch_hit(seen_a, dispatch_hit(0, 0, 0x21))
    await env.advance(1)
    seen_b = await _query(env, group_b)
    _sampled_image(seen_b)
    _dispatch_hit(seen_b, dispatch_hit(0, 0, 0x22))

    await env.advance(1)
    dual = await env.store_many(
        [
            {
                "lane": 0,
                "valid": 1,
                "ssid": group_a,
                "first_flag": 0,
                "second_flag": 0,
                "value": 0x21,
                "store_set_hit": 1,
            },
            {
                "lane": 1,
                "valid": 1,
                "ssid": group_b,
                "first_flag": 0,
                "second_flag": 0,
                "value": 0x22,
                "store_set_hit": 1,
            },
        ]
    )
    assert dual.response is None
    await env.advance(2)

    cleared_a = await _query(env, group_a)
    _sampled_image(cleared_a)
    _dispatch_miss(cleared_a, dispatch_miss())
    await env.advance(1)
    cleared_b = await _query(env, group_b)
    _sampled_image(cleared_b)
    _dispatch_miss(cleared_b, dispatch_miss())

    await env.advance(2)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0
    assert not status.violations


# ---------------------------------------------------------------------------
# S-REDIRECT-CLEAR (R-LFST-REDIRECT, result domains D1/D2/D6)
# ---------------------------------------------------------------------------


@pytest.mark.api
@pytest.mark.scenario("S-REDIRECT-CLEAR")
async def test_api_redirect_clears_pointer_equal_item(env):
    """The item equal to the pointer is cleared; the older item survives."""

    ssid = 0x31
    pointer = (0, 0, 0x20)
    older = (0, 0, 0x10)
    newer = (0, 0, 0x20)
    # Independent ring expectation for this input pair (P-LFST-REDIRECT).
    assert redirect_clears(newer, pointer)
    assert not redirect_clears(older, pointer)

    await env.reset(cycles=2)
    await _zero_csr(env)
    await env.advance(1)

    await _allocate(env, ssid, older[2])
    await env.advance(1)
    await _allocate(env, ssid, newer[2])
    await env.advance(1)
    both = await _query(env, ssid)
    _sampled_image(both)
    # Two valid ways in the group => strictShouldWait=1 (P-DISPATCH-WAIT).
    _dispatch_hit(both, dispatch_hit(*newer, valid_items=2))  # newest item 0x20

    await env.advance(1)
    redirect = await env.redirect(
        valid=1, first_flag=pointer[0], second_flag=pointer[1], value=pointer[2]
    )
    assert redirect.response is None  # direct clear, no response port
    await env.advance(1)

    survived = await _query(env, ssid)
    _sampled_image(survived)
    _dispatch_hit(survived, dispatch_hit(*older))

    await env.advance(1)
    stable = await _query(env, ssid)
    _dispatch_hit(stable, dispatch_hit(*older))

    await env.advance(2)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0
    assert not status.violations


# ---------------------------------------------------------------------------
# S-SSIT-READ-MISS (R-SSIT-READ, result domain D2)
# ---------------------------------------------------------------------------


@pytest.mark.api
@pytest.mark.scenario("S-SSIT-READ-MISS")
async def test_api_read_miss_on_scrubbed_addresses(env):
    """Post-reset-scrub addresses read valid=0 and a re-read stays valid=0.

    R-RESET is confirmed: release starts a 1024-edge write of valid=0 over the
    11-bit address range 0..0x3FF, so every address in that range is a legal
    post-reset-scrub target (D2).  Address 0x000 is deliberately excluded: its
    observed post-scrub state depends on pre-reset history via the un-reset
    update-path registers (R-UNINIT, still open), and D8 says an
    unscrubbed/uninitialised value is not a pass/fail basis.  Only 0x001,
    0x200 and 0x3FF -- which the confirmed scrub covers unconditionally -- are
    scored, so no R-UNINIT value enters this comparison.
    """

    await env.reset(cycles=2)
    await env.advance(1024)

    addresses = (0x001, 0x200, 0x3FF)
    for raddr in addresses:
        read = await env.read(lane=0, ren=1, raddr=raddr)
        _sampled_image(read)
        view = _ssit_valid(read, 0)
        # ssid/strict are not valid data on a miss and are not compared.
        assert view["ssid"] is not None

    # Reading did not modify the table: the same address still reads 0.
    again = await env.read(lane=0, ren=1, raddr=0x001)
    _ssit_valid(again, 0)

    await env.advance(2)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0
    assert not status.violations
    assert status.pending_reads == 0
    assert status.read_requests == len(addresses) + 1


# ---------------------------------------------------------------------------
# S-SSIT-UPDATE-SAMEADDR (R-SSIT-UPDATE, result domain D3)
# ---------------------------------------------------------------------------


@pytest.mark.api
@pytest.mark.scenario("S-SSIT-UPDATE-SAMEADDR")
async def test_api_same_address_update_writes_once(env):
    """ldpc=stpc writes a single new ssid and stays stable across two reads."""

    pc = 0x0A5
    expected_ssid = folded_pc_ssid(pc)
    assert expected_ssid == 0x27

    await env.reset(cycles=2)
    await env.advance(1024)  # finish the confirmed post-reset valid scrub

    update = await env.update(valid=1, ldpc=pc, stpc=pc)
    _sampled_image(update)
    assert update.response is None  # registered write, no write response
    assert update.effect_after_edges == 5
    await env.advance(5)

    seen = []
    for _ in range(2):
        read = await env.read(lane=0, ren=1, raddr=pc)
        _sampled_image(read)
        view = _ssit_valid(read, 1)
        # R-SSIT-UPDATE: ssid is pc[5:0]^pc[9:6]; the second write port of a
        # same-address pair is masked, so one stable value must be read back.
        # strict is not part of this scenario (OD-07 keeps its conflict-cycle
        # phase open), so it is not compared here.
        assert view["ssid"] == expected_ssid
        seen.append(view["ssid"])
        if len(seen) == 1:
            await env.advance(1)

    assert seen[0] == seen[1] == expected_ssid

    await env.advance(2)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0
    assert not status.violations
    assert status.pending_reads == 0
    assert status.read_requests == 2
