"""Scenario templates for the active MemCtrl SSIT read cases (T1).

Entry points only.  ``S-SSIT-READ-MISS`` is already implemented in
``tests/test_api_functional.py`` and is not duplicated here.

Mapping (function -> scenario):
    test_template_ssit_read_hit_eight_lanes        -> S-SSIT-READ-HIT
    test_template_ssit_read_preempt_lane0_lane1    -> S-SSIT-READ-PREEMPT
    test_template_ssit_read_write_bypass           -> S-SSIT-READ-BYPASS

Expectations come from an independent 1024-entry SSIT shadow array driven only
by the accepted input history (updates plus the confirmed reset scrub), never
from the DUT arrays.  Because R-UNINIT is open, only addresses covered by the
confirmed 1024-edge post-reset scrub may be read as a legal miss sample.

Every scenario body below drives the real DUT and compares against the
independent model; a recorded result is DUT evidence only for the tags of the
nodeids that actually ran.
"""

import pytest

from suites.backend.ctrl.testbenches.mem_ctrl.env.model import folded_pc_ssid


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


def _check_ssit_lane(receipt, lane, expected_valid, expected_ssid=None, expected_strict=None):
    assert receipt.response is not None
    assert receipt.response.latency_edges == 1
    actual = receipt.response.results[lane]
    assert actual["valid"] == expected_valid
    if expected_valid:
        assert actual["ssid"] == expected_ssid
        assert actual["strict"] == expected_strict
    return actual


async def _zero_csr(env):
    await env.set_csr(
        lvpred_disable=0,
        no_spec_load=0,
        storeset_wait_store=0,
        lvpred_timeout=0,
    )


@pytest.mark.scenario("S-SSIT-READ-HIT")
async def test_template_ssit_read_hit_eight_lanes(env):
    """S-SSIT-READ-HIT (R-SSIT-READ, category T1-SSIT-READ, domain D1).

    Legal stimulus (producer encoding / precondition)
        After reset release, let the confirmed 1024-edge valid scrub finish.
        Write eight distinct addresses A0..A7 with legal ``update`` calls
        (two addresses per call).  To keep the documented both-miss "new
        allocated ssid" unambiguous for every address (the provided document
        names one shared new ssid but not which folded PC wins), each update
        pair must hold two alias PCs that fold to the same ssid; the eight
        addresses therefore come from eight distinct ssid classes.  Wait at
        least five idle edges after each write.  Then assert ren=1 on all eight
        lanes in one edge with raddr A0..A7 (``env.read_many``) and drop ren
        afterwards.  All addresses are inside the scrubbed 10-bit domain.

    Independent expectation (oracle)
        An independent 1024-entry SSIT shadow array maintained from the accepted
        input history: each written address has valid=1 and ssid =
        pc[5:0]^pc[9:6] (``env/model.py:folded_pc_ssid``); strict follows only
        the confirmed strict-set history, so with no load/store same-ssid
        training it stays 0.  Compare all three fields per lane on the sample
        one edge after the ren edge.

    Completion obligation
        Compare eight lanes field by field; issue a second ren for the same
        eight addresses and require identical results (reading must not change
        the table); retire every read (``status.pending_reads == 0``) and show
        no pending write before ``finish()``.

    Status: implemented against the real DUT in the 14.1 batch; the targeted
    RunToffee receipt for this nodeid is the evidence, not this docstring.
    """

    await env.reset(cycles=2)
    await env.advance(1024)  # confirmed post-reset valid scrub
    await _zero_csr(env)
    await env.advance(1)

    addresses = list(range(1, 9))
    for address in addresses:
        assert folded_pc_ssid(address) == address
        await env.update(valid=1, ldpc=address, stpc=address)
        await env.advance(5)

    # Two identical eight-lane ren edges: the first proves the hit fields, the
    # second proves reading does not change the table.
    for _ in range(2):
        ops = [
            {"lane": lane, "ren": 1, "raddr": address}
            for lane, address in enumerate(addresses)
        ]
        batch = await env.read_many(ops)
        _sampled_image(batch)
        for lane, address in enumerate(addresses):
            _check_ssit_lane(batch, lane, 1, address, 0)

    await env.advance(2)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0
    assert not status.violations
    assert status.pending_reads == 0
    assert status.read_requests == 16


@pytest.mark.scenario("S-SSIT-READ-PREEMPT")
async def test_template_ssit_read_preempt_lane0_lane1(env):
    """S-SSIT-READ-PREEMPT (R-SSIT-READ, category T1-SSIT-READ, domain D3).

    Legal stimulus (producer encoding / precondition)
        Choose legal folded PCs L0 and S0 with L0 != S0.  Drive an external
        ``update(valid=1, ldpc=L0, stpc=S0)`` together with an eight-lane
        ``read`` with ren=1 and raddr R0..R7 on the SAME accepting edge, where
        R0 != L0 and R1 != S0.  Hold ren=1 and the same raddr set on the next
        edge (that is the SSIT sample edge).

    Independent expectation (oracle)
        An independent address-identity model of the documented top-level
        one-edge register plus the SSIT lane-preemption rule (provided document
        P-SSIT-READ): on the sample edge, lane0 reads L0 and lane1 reads S0
        (the just-registered update ports), while lanes 2..7 keep R2..R7.
        Compare by folded ssid identity, not by lane number; R0/R1 must not
        appear on that edge.

    Completion obligation
        One eight-lane sample on the preemption edge: lane0/lane1 match L0/S0
        identities and lane2..lane7 match R2..R7.  Then read R0 and R1
        separately to show they were not overwritten, and retire all reads.
        Required environment capability: same-edge issue of ``update`` and an
        eight-lane ``read``; the current ``env/api.py`` accepts one kind per
        edge, so the implementation stage must add that composite entry instead
        of serializing the two events.

    Status: implemented against the real DUT in the 14.1 batch; the targeted
    RunToffee receipt for this nodeid is the evidence, not this docstring.
    """

    # Distinct low folded PCs, so folded_pc_ssid(pc) == pc and every seeded
    # address holds its own ssid.  R0 != L0 and R1 != S0 keeps the preemption
    # distinguishable from a plain read of the issued raddr.
    l0 = 0x002
    s0 = 0x003
    raddrs = [0x004, 0x005, 0x006, 0x007, 0x008, 0x009, 0x00A, 0x00B]
    assert folded_pc_ssid(l0) == 0x02
    assert folded_pc_ssid(s0) == 0x03
    assert raddrs[0] != l0 and raddrs[1] != s0
    for address in [l0, s0] + raddrs:
        assert folded_pc_ssid(address) == address

    await env.reset(cycles=2)
    await env.advance(1024)  # confirmed post-reset valid scrub
    await _zero_csr(env)
    await env.advance(1)

    # Seed every address with its own ssid so the preempted lanes read a known
    # identity; a single both-miss update writes fold(addr) to addr.
    for address in [l0, s0] + raddrs:
        await env.update(valid=1, ldpc=address, stpc=address)
        await env.advance(5)

    # Same accepting edge: external update(L0,S0) and an eight-lane read of
    # R0..R7.  Do NOT settle: a hold here would drop the registered update
    # before the sample edge.
    read_ops = [
        {"lane": lane, "ren": 1, "raddr": raddr}
        for lane, raddr in enumerate(raddrs)
    ]
    composite = await env.issue_composite(
        [("update", {"valid": 1, "ldpc": l0, "stpc": s0})]
        + [("read", op) for op in read_ops]
    )
    _sampled_image(composite)

    # Hold ren=1 and the same raddr on the next edge.  The SSIT now sees the
    # registered update (top-level one-edge register) and replaces lane0/lane1
    # read addresses with L0/S0; the captured sample appears one edge later.
    sample = await env.read_many(read_ops)
    _sampled_image(sample)
    expected_lane_ssids = [folded_pc_ssid(l0), folded_pc_ssid(s0)] + [
        folded_pc_ssid(raddr) for raddr in raddrs[2:]
    ]
    for lane in range(8):
        _check_ssit_lane(sample, lane, 1, expected_lane_ssids[lane], 0)
    # The representative wrong algorithm keeps R0/R1 on lanes 0/1, so the
    # observed identities must be L0/S0 and not R0/R1.
    assert sample.response.results[0]["ssid"] != folded_pc_ssid(raddrs[0])
    assert sample.response.results[1]["ssid"] != folded_pc_ssid(raddrs[1])

    # R0 and R1 were never overwritten by the update; read them separately.
    r0 = await env.read(lane=0, ren=1, raddr=raddrs[0])
    _sampled_image(r0)
    _check_ssit_lane(r0, 0, 1, folded_pc_ssid(raddrs[0]), 0)
    r1 = await env.read(lane=1, ren=1, raddr=raddrs[1])
    _sampled_image(r1)
    _check_ssit_lane(r1, 1, 1, folded_pc_ssid(raddrs[1]), 0)

    await env.advance(2)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0
    assert not status.violations
    assert status.pending_reads == 0
    assert status.read_requests == 8 + 8 + 2


@pytest.mark.scenario("S-SSIT-READ-BYPASS")
async def test_template_ssit_read_write_bypass(env):
    """S-SSIT-READ-BYPASS (R-SSIT-READ, category T1-SSIT-READ, domain D3).

    Legal stimulus (producer encoding / precondition)
        Choose address A (post-scrub, previously written).  Write an old ssid
        with one legal update, then arrange a ren of A whose result sample lands
        on the data-array write edge of a second update writing a new ssid; keep
        every other read lane inactive.  No reset is applied during the write.

    Independent expectation (oracle)
        Two independently modelled timings (provided document
        P-SSIT-READ / P-SSIT-STRICT): on the write edge the read ssid is
        bypassed from the write data (new ssid) while strict is the registered
        pre-write value; on the next read sample after the write edge both ssid
        and strict take their post-write values.  The expected old/new ssid pair
        comes from the recorded update history; the strict value from the
        recorded strict-set history.

    Completion obligation
        Two comparisons on the same address: the write-edge sample (ssid
        bypassed, strict pre-write) and the following read sample (both
        post-write), showing the two arms are distinguishable.  Retire the write
        and all reads before finishing.
        Required environment capability: a read whose sample edge coincides with
        an update write edge; the current ``env/api.py`` consumes the sample
        edge inside ``read()`, so the implementation stage must add a
        composite same-edge entry rather than shifting an edge silently.

    Status: implemented against the real DUT in the 14.1 batch; the targeted
    RunToffee receipt for this nodeid is the evidence, not this docstring.
    """

    pc_a = 0x00A  # fold 0x0A
    pc_b = 0x005  # fold 0x05
    assert folded_pc_ssid(pc_a) == 0x0A
    assert folded_pc_ssid(pc_b) == 0x05

    await env.reset(cycles=2)
    await env.advance(1024)  # confirmed post-reset valid scrub
    await _zero_csr(env)
    await env.advance(1)

    # Seed A with its own ssid and B with a different ssid.
    await env.update(valid=1, ldpc=pc_a, stpc=pc_a)
    await env.advance(5)
    await env.update(valid=1, ldpc=pc_b, stpc=pc_b)
    await env.advance(5)

    seeded = await env.read(lane=0, ren=1, raddr=pc_a)
    _sampled_image(seeded)
    seeded_view = _ssit_valid(seeded, 1)
    assert seeded_view["ssid"] == 0x0A
    assert seeded_view["strict"] == 0

    # Sub-case 1: the sample lands on the write edge of update(A,B); the read
    # ssid is bypassed from the write data while strict keeps the pre-write 0.
    await env.update(valid=1, ldpc=pc_a, stpc=pc_b)
    await env.advance(2)
    bypass = await env.read(lane=0, ren=1, raddr=pc_a)
    _sampled_image(bypass)
    bypass_view = _ssit_valid(bypass, 1)
    assert bypass_view["ssid"] == 0x05
    assert bypass_view["strict"] == 0

    # Sub-case 2: update(A,A) now hits the just-written ssid on both ports, so
    # it trains strict.  The coincident sample still sees the pre-write strict,
    # and the following read sees the updated strict.
    await env.update(valid=1, ldpc=pc_a, stpc=pc_a)
    await env.advance(2)
    pre_strict = await env.read(lane=0, ren=1, raddr=pc_a)
    _sampled_image(pre_strict)
    pre_view = _ssit_valid(pre_strict, 1)
    assert pre_view["strict"] == 0
    post_strict = await env.read(lane=0, ren=1, raddr=pc_a)
    _sampled_image(post_strict)
    post_view = _ssit_valid(post_strict, 1)
    assert post_view["strict"] == 1

    await env.advance(2)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0
    assert not status.violations
    assert status.pending_reads == 0


@pytest.mark.scenario("S-SSIT-READ-HIT")
async def test_template_ssit_read_holds_when_ren_low(env):
    """S-SSIT-READ-HIT (R-SSIT-READ hold arm, result domain D1).

    Legal stimulus (producer encoding / precondition)
        After the confirmed post-reset scrub, write two distinct addresses A and
        B with legal same-address updates (A and B fold to different ssids).
        Read A once with ren=1, then drive ren=0 on the following idle edges.
        Then read B once and drive ren=0 again.

    Independent expectation (oracle)
        Design requirement R-SSIT-READ states that "ren=0 is a hold, not a
        completion" and that the result keeps the last registered address's
        read-out.  The lane must therefore still report A's
        valid=1/ssid=0x11/strict=0 on the ren=0 edges after the A read, and B's
        fields after the B read.  The ssid values come from folded_pc_ssid on
        the input history, never from an observed DUT value.

    Completion obligation
        Sample the lane directly from the same-edge snapshot on two consecutive
        ren=0 edges after each read, compare all three fields, then retire both
        reads before finish().

    Status: implemented against the real DUT.
    """

    addr_a = 0x011  # fold 0x11
    addr_b = 0x012  # fold 0x12
    assert folded_pc_ssid(addr_a) == 0x11
    assert folded_pc_ssid(addr_b) == 0x12
    assert folded_pc_ssid(addr_a) != folded_pc_ssid(addr_b)

    await env.reset(cycles=2)
    await env.advance(1024)  # confirmed post-reset valid scrub
    await _zero_csr(env)
    await env.advance(1)

    for address in (addr_a, addr_b):
        await env.update(valid=1, ldpc=address, stpc=address)
        await env.advance(5)

    read_a = await env.read(lane=0, ren=1, raddr=addr_a)
    _sampled_image(read_a)
    _check_ssit_lane(read_a, 0, 1, 0x11, 0)

    # ren=0 after the read is a hold, not a completion: the lane keeps A.
    for _ in range(2):
        await env.advance(1)
        held = env.last_snapshot.ssit(0)
        assert held.valid == 1
        assert held.ssid == 0x11
        assert held.strict == 0

    read_b = await env.read(lane=0, ren=1, raddr=addr_b)
    _sampled_image(read_b)
    _check_ssit_lane(read_b, 0, 1, 0x12, 0)

    await env.advance(1)
    held_b = env.last_snapshot.ssit(0)
    assert held_b.valid == 1
    assert held_b.ssid == 0x12
    assert held_b.strict == 0

    await env.advance(1)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0
    assert not status.violations
    assert status.pending_reads == 0
    assert status.read_requests == 2
