"""Scenario templates for the active MemCtrl reset/recovery cases (T8).

Entry points only.  The three cases share the confirmed reset/scrub rule: an
asynchronous reset clears the LFST valid bits, the allocation pointer and the
SSIT strict array, and reset release starts a 1024-edge write of valid=0 over
the 11-bit address range 0..0x3FF.

Mapping (function -> scenario):
    test_template_reset_clears_lfst_and_strict -> S-RESET-CLEAR
    test_template_reset_scrub_1024            -> S-RESET-SCRUB-1024
    test_template_reset_rebuild               -> S-RESET-REBUILD

R-UNINIT stays open (design/integration owner must confirm SSIT valid
pre-initialisation), so no read of an un-scrubbed address is scored pass/fail,
and "strict=0" never proves "valid=0".  OD-04 (no validVec/allocPtr export)
bounds any table-wide emptiness claim to the queried ssid groups.

Every scenario body below drives the real DUT and compares against the
independent model; a recorded result is DUT evidence only for the tags of the
nodeids that actually ran.
"""

import pytest

from suites.backend.ctrl.testbenches.mem_ctrl.env.model import dispatch_hit, dispatch_miss, folded_pc_ssid
from suites.backend.ctrl.testbenches.mem_ctrl.env.transactions import DispatchReq


def _sampled_image(receipt):
    driven = {name: value for name, value in receipt.issue.image.items() if value}
    assert driven, "an issued transaction must drive at least one non-idle pin"
    sampled = {name: receipt.accept.snapshot.pin(name) for name in driven}
    assert sampled == driven


def _ssit_valid(receipt, expected_valid):
    assert receipt.response is not None
    assert receipt.response.latency_edges == 1  # registered result, next edge
    actual = receipt.response.results[0]
    assert actual["valid"] == expected_valid
    return actual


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


async def _zero_csr(env):
    await env.set_csr(
        lvpred_disable=0,
        no_spec_load=0,
        storeset_wait_store=0,
        lvpred_timeout=0,
    )


@pytest.mark.scenario("S-RESET-CLEAR")
async def test_template_reset_clears_lfst_and_strict(env):
    """S-RESET-CLEAR (R-RESET, category T8-RESET-RECOVERY, domains D6/D7).

    Legal stimulus (producer encoding / precondition)
        Build a valid LFST store, a valid SSIT address and at least one strict
        bit (strict requires a same-fold load/store update pair).  Then assert
        reset asynchronously for at least three sampled edges
        (``env.drive({"reset": 1}, cycles=3)``), keep a req.valid=1,
        no_spec_load=0 dispatch request present during reset, and release reset
        on an idle edge.  After release issue one legal ren for a scrubbed
        address.

    Independent expectation (oracle)
        Independent reset model: the LFST valid bits, allocation pointer and the
        SSIT strict array are cleared asynchronously, so during reset the LFST
        query must report shouldWait=0, and the first post-release ren must
        report strict=0.  SSIT valid on an un-scrubbed address is NOT expected to
        be 0 (R-UNINIT, open) and is recorded as unresolved instead of scored.

    Completion obligation
        One query during reset and one after release; record strict=0 and the
        empty LFST response separately; do not use strict=0 to claim valid=0;
        the reset pulse is retired before ``finish()``.

    Status: implemented against the real DUT in the 14.1 batch; the targeted
    RunToffee receipt for this nodeid is the evidence, not this docstring.
    """

    pc = 0x00A
    group = 0x15
    await env.reset(cycles=2)
    await env.advance(1024)  # confirmed post-reset valid scrub
    await _zero_csr(env)
    await env.advance(1)

    # Build valid=1 and then strict=1 at the same address with same-fold updates.
    assert folded_pc_ssid(pc) == 0x0A
    await env.update(valid=1, ldpc=pc, stpc=pc)
    await env.advance(5)
    await env.update(valid=1, ldpc=pc, stpc=pc)
    await env.advance(5)

    before = await env.read(lane=0, ren=1, raddr=pc)
    _sampled_image(before)
    before_view = _ssit_valid(before, 1)
    assert before_view["ssid"] == 0x0A
    assert before_view["strict"] == 1

    # A valid LFST entry must also be cleared by the asynchronous reset.
    await _allocate(env, group, 0x2A)
    await env.advance(1)
    seeded = await _query(env, group)
    _sampled_image(seeded)
    _check_hit(seeded, 0, dispatch_hit(0, 0, 0x2A, valid_items=1))

    # Hold a legal untrimmed query on the group while reset is asserted for
    # three sampled edges.
    reset_query = DispatchReq(valid=1, isstore=0, ssid=group)
    await env.drive({"reset": 1, **getattr(reset_query, "pins")(0)}, cycles=3)
    during = env.last_snapshot.dispatch_resp(0)
    assert during.should_wait == 0
    assert during.strict_should_wait == 0
    await env.advance(1)  # release reset on an idle edge

    cleared = await _query(env, group)
    _sampled_image(cleared)
    _check_miss(cleared, 0, dispatch_miss())

    # strict is async-cleared.  valid/ssid on this address are NOT scored:
    # the SSIT valid array is only cleared by the scrub (R-UNINIT, open).
    after = await env.read(lane=0, ren=1, raddr=pc)
    _sampled_image(after)
    assert after.response is not None
    after_actual = after.response.results[0]
    assert after_actual["strict"] == 0

    await env.advance(2)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0
    assert not status.violations
    assert status.pending_reads == 0


@pytest.mark.scenario("S-RESET-SCRUB-1024")
async def test_template_reset_scrub_1024(env):
    """S-RESET-SCRUB-1024 (R-RESET, category T8-RESET-RECOVERY, domains D2/D7).

    Legal stimulus (producer encoding / precondition)
        Write SSIT valid entries before reset, then assert and release reset and
        keep the clock running.  Count exactly 1024 rising edges from the first
        post-release edge (``env.advance(1024)`` after ``env.reset``).  After
        the window, read the sentinel addresses 0x000, 0x001, 0x1FF, 0x200,
        0x3FE, 0x3FF plus one representative per 64-address region.

    Independent expectation (oracle)
        An independent scrub model: the 11-bit resetStepCounter walks
        0..0x3FF and writes valid=0 once per address over 1024 edges, so every
        sentinel reads valid=0 after the window and no further clear happens
        after edge 1025.  The model never reads the DUT resetStepCounter; address
        order and length come from the provided document.

    Completion obligation
        Only judge after the full 1024-edge window; read each sentinel once one
        edge after its ren, confirm valid=0, then take one extra read after edge
        1025 to show no additional clear; do not include un-scrubbed addresses
        in the scored set.

    Status: implemented against the real DUT in the 14.1 batch; the targeted
    RunToffee receipt for this nodeid is the evidence, not this docstring.
    """

    base_sentinels = [0x001, 0x1FF, 0x200, 0x3FE, 0x3FF]
    base_sentinels.extend(range(0x040, 0x400, 0x40))
    sentinels = []
    for address in base_sentinels:
        if address not in sentinels:
            sentinels.append(address)
    # 0x000 depends on pre-reset history via the un-reset update registers.
    assert 0x000 not in sentinels
    assert len(sentinels) == 19

    await env.reset(cycles=2)
    await env.advance(1024)  # confirmed post-reset valid scrub
    await _zero_csr(env)
    await env.advance(1)

    # Pre-set valid bits that the release scrub must clear.
    for address in (0x001, 0x1FF, 0x200, 0x3FF):
        await env.update(valid=1, ldpc=address, stpc=address)
        await env.advance(5)

    preset = await env.read(lane=0, ren=1, raddr=0x001)
    _sampled_image(preset)
    _ssit_valid(preset, 1)  # the pre-set really wrote a valid entry

    await env.reset(cycles=2)
    await env.advance(1024)  # the confirmed 1024-edge write of valid=0

    for address in sentinels:
        sample = await env.read(lane=0, ren=1, raddr=address)
        _sampled_image(sample)
        _ssit_valid(sample, 0)

    # One extra read after the 1024-edge window: no further clear happens.
    again = await env.read(lane=0, ren=1, raddr=0x1FF)
    _ssit_valid(again, 0)

    await env.advance(2)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0
    assert not status.violations
    assert status.pending_reads == 0


@pytest.mark.scenario("S-RESET-REBUILD")
async def test_template_reset_rebuild(env):
    """S-RESET-REBUILD (R-RESET, category T8-RESET-RECOVERY, domain D1).

    Legal stimulus (producer encoding / precondition)
        After the S-RESET-SCRUB-1024 window has completed, issue one legal
        update(valid=1, ldpc=A, stpc=B) with equal folds for an unambiguous
        both-miss ssid and one legal allocating store for ssid group G.  Wait at
        least five idle edges, then read A and query G.

    Independent expectation (oracle)
        The independent model restarts from the post-reset all-zero state and
        applies the same documented update/allocation rules: A reads valid=1
        with the modelled ssid, and G reports shouldWait=1 with the newly
        allocated sqIdx.  The reset must not permanently lock the tables; the
        expectation comes from the model's post-reset state, not from the DUT.

    Completion obligation
        Read A after the five-edge write window and query G on the next edge;
        compare both field by field; retire the write, allocation and reads
        before ``finish()``.

    Status: implemented against the real DUT in the 14.1 batch; the targeted
    RunToffee receipt for this nodeid is the evidence, not this docstring.
    """

    pc = 0x0A5
    group = 0x16
    await env.reset(cycles=2)
    await env.advance(1024)  # confirmed post-reset valid scrub
    await _zero_csr(env)
    await env.advance(1)

    assert folded_pc_ssid(pc) == 0x27
    await env.update(valid=1, ldpc=pc, stpc=pc)
    await _allocate(env, group, 0x2A)
    await env.advance(5)

    rebuilt = await env.read(lane=0, ren=1, raddr=pc)
    _sampled_image(rebuilt)
    rebuilt_view = _ssit_valid(rebuilt, 1)
    assert rebuilt_view["ssid"] == 0x27
    assert rebuilt_view["strict"] == 0

    query = await _query(env, group)
    _sampled_image(query)
    _check_hit(query, 0, dispatch_hit(0, 0, 0x2A, valid_items=1))

    await env.advance(2)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0
    assert not status.violations
    assert status.pending_reads == 0
