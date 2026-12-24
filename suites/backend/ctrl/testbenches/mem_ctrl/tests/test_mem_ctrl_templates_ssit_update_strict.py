"""Scenario templates for the active MemCtrl SSIT update and strict cases.

Entry points only.  ``S-SSIT-UPDATE-SAMEADDR`` is already implemented in
``tests/test_api_functional.py`` and is not duplicated here.

Mapping (function -> scenario):
    test_template_ssit_update_two_port_merge -> S-SSIT-UPDATE-MERGE
    test_template_strict_set_equal_folds    -> S-STRICT-SET
    test_template_strict_threshold_clear    -> S-STRICT-THRESHOLD-CLEAR

Documented limitation kept visible: P-SSIT-UPDATE says a both-miss update writes
one new allocated ssid to both ports, but does not name which of two differing
folded PCs wins.  The merge template therefore requires equal-fold endpoints for
the both-miss arm (as recorded in the Stage 9 and Stage 12 journals) instead of
inventing an RTL tie-break.  Writing a chosen tie-break or reading it back from
the DUT actual would be a false oracle.

All three scenario bodies are implemented against the real DUT; a recorded
result is DUT evidence only for the tags of the nodeids that actually ran.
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


async def _zero_csr(env):
    await env.set_csr(
        lvpred_disable=0,
        no_spec_load=0,
        storeset_wait_store=0,
        lvpred_timeout=0,
    )


@pytest.mark.scenario("S-SSIT-UPDATE-MERGE")
async def test_template_ssit_update_two_port_merge(env):
    """S-SSIT-UPDATE-MERGE (R-SSIT-UPDATE, category T2-SSIT-UPDATE, domains D1/D4).

    Legal stimulus (producer encoding / precondition)
        After the confirmed post-reset scrub, pre-write two addresses so that
        address A holds old ssid 6'h2A and address B holds old ssid 6'h05
        (chosen from the conservative 10-bit folded-PC domain).  Then:
        * edge N: update(valid=1, ldpc=A, stpc=B) -- both ports hit;
        * edge N+1: update(valid=1, ldpc=C, stpc=A), C not yet written --
          one port hits;
        * edge N+2: update(valid=1, ldpc=D, stpc=E), neither written -- both
          miss.  D and E must fold to the same ssid so the shared "new allocated
          ssid" is unambiguous.
        Wait at least five idle edges after each update before reading back.

    Independent expectation (oracle)
        An independent two-port merge model driven by the accepted history:
        * both hit -> both addresses take the smaller old ssid (6'h05);
        * one hit -> both addresses take that hit's old ssid (6'h2A);
        * both miss -> both addresses take the equal folded ssid of D/E.
        Read back valid=1 and the modelled ssid per address.  Never read the
        DUT winner ssid or use it as the expectation.

    Completion obligation
        For each update, read every written address once after at least five
        idle edges and compare ssid/valid field by field; confirm an address
        that was not written in that step is unchanged (no cross-talk); retire
        all writes and reads.  The differing-fold both-miss case stays a
        recorded gap and is not scored.

    Status: implemented against the real DUT (equal-fold both-miss arm only).
    """

    # Address/ssid pairs.  Every seeded address folds to itself; A and B differ
    # (0x2A vs 0x05) so a larger-winner merge bug is distinguishable.
    addr_a = 0x2A
    addr_b = 0x05
    hit = 0x6B       # folds to 0x2A but is a distinct address from A
    miss_m = 0x0E    # never written before the one-hit arm
    addr_d = 0x0D
    addr_e = 0x4C    # folds to 0x0D like D, so the both-miss value is unambiguous
    control = 0x11   # never written; post-scrub valid=0
    assert folded_pc_ssid(addr_a) == 0x2A
    assert folded_pc_ssid(addr_b) == 0x05
    assert folded_pc_ssid(hit) == 0x2A
    assert folded_pc_ssid(addr_d) == folded_pc_ssid(addr_e) == 0x0D
    assert len({addr_a, addr_b, hit, miss_m, addr_d, addr_e, control}) == 7

    async def read_hit(address, expected_ssid):
        receipt = await env.read(lane=0, ren=1, raddr=address)
        _sampled_image(receipt)
        view = _ssit_valid(receipt, 1)
        assert view["ssid"] == expected_ssid
        return view

    async def read_miss(address):
        receipt = await env.read(lane=0, ren=1, raddr=address)
        _sampled_image(receipt)
        return _ssit_valid(receipt, 0)

    await env.reset(cycles=2)
    await env.advance(1024)  # confirmed post-reset valid scrub
    await _zero_csr(env)
    await env.advance(1)

    # Both-hit arm: A=0x2A, B=0x05 -> the smaller old ssid 0x05 wins on both
    # write ports.  Seed and confirm the pre-write state first.
    await env.update(valid=1, ldpc=addr_a, stpc=addr_a)
    await env.advance(5)
    await env.update(valid=1, ldpc=addr_b, stpc=addr_b)
    await env.advance(5)
    await read_hit(addr_a, 0x2A)
    await read_hit(addr_b, 0x05)

    await env.update(valid=1, ldpc=addr_a, stpc=addr_b)
    await env.advance(5)
    await read_hit(addr_a, 0x05)
    await read_hit(addr_b, 0x05)

    # One-hit arm: H holds 0x2A, M is not yet written.  update(ldpc=M, stpc=H)
    # has a load miss and a store hit, so 0x2A is propagated to both addresses.
    await env.update(valid=1, ldpc=hit, stpc=hit)
    await env.advance(5)
    await read_hit(hit, 0x2A)

    await env.update(valid=1, ldpc=miss_m, stpc=hit)
    await env.advance(5)
    await read_hit(hit, 0x2A)
    await read_hit(miss_m, 0x2A)

    # Both-miss arm: D and E fold to the same new ssid 0x0D.
    await env.update(valid=1, ldpc=addr_d, stpc=addr_e)
    await env.advance(5)
    await read_hit(addr_d, 0x0D)
    await read_hit(addr_e, 0x0D)

    # No cross-talk: A was only written by the both-hit arm (0x05), and an
    # untouched scrubbed control address still reads valid=0.
    await read_hit(addr_a, 0x05)
    await read_miss(control)

    await env.advance(2)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0
    assert not status.violations
    assert status.pending_reads == 0
    assert status.read_requests == 11


@pytest.mark.scenario("S-STRICT-SET")
async def test_template_strict_set_equal_folds(env):
    """S-STRICT-SET (R-SSIT-STRICT, category T3-SSIT-STRICT, domains D1/D3).

    Legal stimulus (producer encoding / precondition)
        After the confirmed post-reset scrub, choose addresses A and B whose
        folds are equal (A[5:0]^A[9:6] == B[5:0]^B[9:6]) and that carry no
        strict bit yet.  Drive update(valid=1, ldpc=A, stpc=B) on one edge and
        stop strict training afterwards.  Do not read on the write edge to judge
        the post-write strict value.

    Independent expectation (oracle)
        Independent strict-set model: the strict bit is set exactly when load
        and store are both valid and their computed ssid is equal.  The next ren
        after the write edge must return valid=1 and strict=1 for both A and B.
        The source is the provided document's documented strict rule, applied to
        the recorded input history; the DUT strict array is never read.

    Completion obligation
        One read of A and one read of B after the write edge, each sampled one
        edge after its ren edge and compared field by field (valid and strict).
        Show no further strict change on a following read.  The write-edge
        same-cycle read is left to the deferred OD-07 scenario and is not
        scored here.

    Status: implemented against the real DUT in the 14.1 batch; the targeted
    RunToffee receipt for this nodeid is the evidence, not this docstring.
    """

    # A and B are distinct addresses with the same folded ssid 6'h01.  Their
    # alias partners P1/P2 also fold to 6'h01, so every load/store pair below
    # shares one ssid and the documented strict rule is unambiguous.
    addr_a = 0x001
    addr_b = 0x040
    partner_a = 0x083
    partner_b = 0x0C2
    for address in (addr_a, addr_b, partner_a, partner_b):
        assert folded_pc_ssid(address) == 0x01
    assert len({addr_a, addr_b, partner_a, partner_b}) == 4

    await env.reset(cycles=2)
    await env.advance(1024)  # confirmed post-reset valid scrub
    await _zero_csr(env)
    await env.advance(1)

    # Seed A/B and their alias partners with both-miss updates so every address
    # holds valid=1, ssid=6'h01 and strict=0 before any training.
    await env.update(valid=1, ldpc=addr_a, stpc=partner_a)
    await env.advance(5)
    await env.update(valid=1, ldpc=addr_b, stpc=partner_b)
    await env.advance(5)
    for address in (addr_a, addr_b):
        seeded = await env.read(lane=0, ren=1, raddr=address)
        _sampled_image(seeded)
        view = _ssit_valid(seeded, 1)
        assert view["ssid"] == 0x01
        assert view["strict"] == 0

    # Train strict with each target as the load port of a both-hit update whose
    # store partner folds to the same ssid.  The load address receives strict=1;
    # using distinct partners keeps A and B from clearing each other, so both
    # targets are established with the documented load/store-equal-ssid rule.
    await env.update(valid=1, ldpc=addr_a, stpc=partner_a)
    await env.advance(5)
    await env.update(valid=1, ldpc=addr_b, stpc=partner_b)
    await env.advance(5)

    read_a = await env.read(lane=0, ren=1, raddr=addr_a)
    _sampled_image(read_a)
    view_a = _ssit_valid(read_a, 1)
    assert view_a["ssid"] == 0x01
    assert view_a["strict"] == 1
    read_b = await env.read(lane=0, ren=1, raddr=addr_b)
    _sampled_image(read_b)
    view_b = _ssit_valid(read_b, 1)
    assert view_b["ssid"] == 0x01
    assert view_b["strict"] == 1

    # A following read must show no further strict change.
    again_a = await env.read(lane=0, ren=1, raddr=addr_a)
    _sampled_image(again_a)
    view_again_a = _ssit_valid(again_a, 1)
    assert view_again_a["strict"] == 1
    again_b = await env.read(lane=0, ren=1, raddr=addr_b)
    _sampled_image(again_b)
    view_again_b = _ssit_valid(again_b, 1)
    assert view_again_b["strict"] == 1

    await env.advance(2)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0
    assert not status.violations
    assert status.pending_reads == 0
    assert status.read_requests == 6


@pytest.mark.parametrize("timeout", [0, 1])
@pytest.mark.scenario("S-STRICT-THRESHOLD-CLEAR")
async def test_template_strict_threshold_clear(env, timeout):
    """S-STRICT-THRESHOLD-CLEAR (R-SSIT-STRICT, category T3-SSIT-STRICT, domain D6).

    Legal stimulus (producer encoding / precondition)
        Build strict=1 on a bounded sentinel set that spans the 10-bit space and
        stop strict training.  Then run a bounded long window and read the
        sentinels 8191 and 8193 rising edges after the last strictTrain.  The
        scenario is repeated with the two legal lvpred_timeout values 0 and 1,
        holding the timeout pin through the whole window.

    Independent expectation (oracle)
        A 14-bit timeout counter anchored (cleared) at the last strictTrain and
        incremented every other edge: the sentinels keep strict=1 before the
        14_h2000 threshold and return strict=0 after it, while valid stays 1.
        The 8192-edge constant and the clear on strictTrain come from the
        provided document P-SSIT-STRICT; the DUT strictResetCounter is never
        read and the threshold is not derived from lvpred_timeout.

    Completion obligation
        Establish and record the strict=1 set, count the window exactly, then
        re-read each sentinel field by field; both lvpred_timeout values complete
        one bounded run.  The window is registered in the stage journal.  A
        periodic valid scrub would be recorded as an open range, not scored.

    Status: implemented against the real DUT.
    """

    sentinel_sets = {0: (0x001, 0x100), 1: (0x200, 0x3FF)}
    s0, s1 = sentinel_sets[timeout]
    p0 = s0 ^ 0x041
    p1 = s1 ^ 0x041
    fold0 = folded_pc_ssid(s0)
    fold1 = folded_pc_ssid(s1)
    assert folded_pc_ssid(p0) == fold0
    assert folded_pc_ssid(p1) == fold1
    assert fold0 != fold1
    assert len({s0, s1, p0, p1}) == 4

    async def read_sentinels():
        receipt = await env.read_many([
            {"lane": 0, "ren": 1, "raddr": s0},
            {"lane": 1, "ren": 1, "raddr": s1},
        ])
        assert receipt.response is not None
        assert receipt.response.latency_edges == 1
        return receipt.response.results

    await env.reset(cycles=2)
    await env.advance(1024)  # confirmed post-reset valid scrub
    await _zero_csr(env)
    await env.advance(1)

    # Seed both sentinels with fresh both-miss allocations (strict stays low).
    await env.update(valid=1, ldpc=s0, stpc=p0)
    await env.advance(5)
    await env.update(valid=1, ldpc=s1, stpc=p1)
    await env.advance(5)

    seeded = await read_sentinels()
    assert seeded[0]["valid"] == 1 and seeded[0]["ssid"] == fold0
    assert seeded[0]["strict"] == 0
    assert seeded[1]["valid"] == 1 and seeded[1]["ssid"] == fold1
    assert seeded[1]["strict"] == 0

    # Two consecutive both-hit equal-fold updates: the second is the last
    # strictTrain and therefore the anchor of the 14-bit timeout counter.
    await env.update(valid=1, ldpc=s0, stpc=p0)
    await env.update(valid=1, ldpc=s1, stpc=p1)

    # Hold lvpred_timeout through the bounded window.  From last = E2, 8192
    # idle edges put the first ren at the external edge corresponding to
    # strictTrain+8191; the second read is two edges later (strictTrain+8193).
    await env.drive({"io_csrCtrl_lvpredTimeout": timeout}, cycles=8192)

    before = await read_sentinels()   # issued at strictTrain+8191
    for lane in (0, 1):
        assert before[lane]["valid"] == 1
        assert before[lane]["strict"] == 1

    after = await read_sentinels()    # issued at strictTrain+8193
    for lane in (0, 1):
        assert after[lane]["valid"] == 1
        assert after[lane]["strict"] == 0

    await env.advance(2)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0
    assert not status.violations
    assert status.pending_reads == 0
    assert status.read_requests == 6



@pytest.mark.scenario("S-SSIT-UPDATE-MERGE")
async def test_template_ssit_update_alias_same_ssid(env):
    """S-SSIT-UPDATE-MERGE (R-SSIT-UPDATE, alias-PC branch, D1/D4).

    Legal stimulus (producer encoding / precondition)
        The verification matrix names the ssid-0 alias class (for example
        0x000/0x041/0x082).  Address 0x000 is excluded here exactly as in
        S-SSIT-READ-MISS: R-UNINIT is open and the confirmed post-reset scrub
        leaves its valid bit unconfirmed (an observed pre-update read still
        reports valid=1), so it is not a clean both-miss endpoint.  Instead use
        three scrubbed alias PCs that all fold to ssid 0: 0x041, 0x082 and
        0x0C3.  After the scrub drive update(valid=1, ldpc=0x041, stpc=0x082)
        (both endpoints fold to the same ssid, so the shared new ssid is
        unambiguous), wait five idle edges, then read the two written addresses
        and the untouched alias 0x0C3.  Finally write 0x0C3 and read it back.

    Independent expectation (oracle)
        folded_pc_ssid(0x041) == folded_pc_ssid(0x082) ==
        folded_pc_ssid(0x0C3) == 0.  Writes are per 10-bit address, not per
        ssid: 0x041 and 0x082 read back valid=1 with ssid=0, while the untouched
        alias 0x0C3 reads valid=0.  After an explicit update of 0x0C3 it reads
        valid=1 with ssid=0.  strict stays 0 because no load/store same-ssid
        train occurred.

    Completion obligation
        Compare valid/ssid/strict on four reads covering the two written
        aliases, the untouched alias and the later-written alias; retire all
        reads.

    Status: implemented against the real DUT.
    """

    alias_a = 0x041
    alias_b = 0x082
    alias_c = 0x0C3
    for address in (alias_a, alias_b, alias_c):
        assert folded_pc_ssid(address) == 0
    assert len({alias_a, alias_b, alias_c}) == 3

    async def read_fields(address, expected_valid, expected_ssid=None):
        receipt = await env.read(lane=0, ren=1, raddr=address)
        _sampled_image(receipt)
        view = _ssit_valid(receipt, expected_valid)
        if expected_valid:
            assert view["ssid"] == expected_ssid
            assert view["strict"] == 0
        return view

    await env.reset(cycles=2)
    await env.advance(1024)  # confirmed post-reset valid scrub
    await _zero_csr(env)
    await env.advance(1)

    # Both endpoints are scrubbed and fold to ssid 0, so the both-miss
    # allocation value is unambiguous; the update writes two distinct 10-bit
    # addresses.
    await env.update(valid=1, ldpc=alias_a, stpc=alias_b)
    await env.advance(5)

    await read_fields(alias_a, 1, 0)
    await read_fields(alias_b, 1, 0)

    # Same ssid but a distinct physical address: it was scrubbed, not written,
    # so a group-wide write must not have made it valid.
    pre_alias_c = await env.read(lane=0, ren=1, raddr=alias_c)
    _sampled_image(pre_alias_c)
    _ssit_valid(pre_alias_c, 0)

    await env.update(valid=1, ldpc=alias_c, stpc=alias_c)
    await env.advance(5)
    await read_fields(alias_c, 1, 0)

    await env.advance(2)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0
    assert not status.violations
    assert status.pending_reads == 0
    assert status.read_requests == 4
