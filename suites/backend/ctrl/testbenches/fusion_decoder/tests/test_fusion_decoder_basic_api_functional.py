"""Real-DUT basic transaction API functional tests.

These cases drive only the public transaction API (``env.offer``,
``env.await_accept``, ``env.await_response`` and ``env.finish``).  Each case
checks the actual sampled acceptance edge (not the driver call return), the
contract's first response phase, an independent expectation, and the bounded
completion obligation.  They are minimal legal transactions for the basic API
stage, not the complete scenario matrix.

Traceability (``docs/spec/verification/FusionDecoder.md``): S-RESET, S-ACCEPT,
one representative S-DETECT-CATEGORY smoke, S-CAPTURE and S-WAIT.
"""

import pytest

from suites.backend.ctrl.testbenches.fusion_decoder.env import CycleRequest
from suites.backend.ctrl.testbenches.fusion_decoder.transactions import InstructionPair, expected_acceptance_pairs


# Representative fusion pair: slot0 rd=5 equals slot1 rs1=5 and both rd are
# nonzero.  The concrete predicate identity is O-RTL-ENCODING inferred; the
# confirmed response oracle used below is out_valid == clear.slot(i+1).
FUSION_PAIR = (0x02001293, 0x0202D293)


def _fusion_request(pair=0, *, ready=1, disable_fusion=0, dec_optype=0):
    return InstructionPair(
        pair=pair,
        first_word=FUSION_PAIR[0],
        second_word=FUSION_PAIR[1],
        ready=ready,
        disable_fusion=disable_fusion,
        dec_optype=dec_optype,
    )


@pytest.mark.api
@pytest.mark.scenario("S-RESET")
async def test_reset_release_leaves_fusion_outputs_clear(fusion_decoder__env):
    """Reset high/release are observed and the released outputs stay zero."""

    env = fusion_decoder__env
    env.checker.expect_accepted(0)
    assert env.checker.reset_high_cycles >= 1
    assert env.checker.reset_release_seen

    snapshot = await env.idle(1)
    assert snapshot.clear_vector() == 0
    assert snapshot.out_valid_vector() == 0
    assert all(
        int(snapshot.outputs["out"][f"out{slot}"]["valid"]) == 0
        for slot in range(7)
    )
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-ACCEPT")
@pytest.mark.scenario("S-DETECT-CATEGORY")
async def test_single_pair_accept_and_first_fusion_response(fusion_decoder__env):
    """A legal pair fires on its acceptance edge; the first response is latched there."""

    env = fusion_decoder__env
    request = _fusion_request(0)
    env.checker.expect_accepted(1)
    env.checker.expect_offered(1)
    env.checker.expect_transactions_accepted(1)
    env.checker.expect_completed(1)

    pre = await env.idle(1)
    assert pre.clear_vector() == 0
    assert pre.out_valid_vector() == 0

    offer = await env.offer(request)
    assert offer.emitted

    acceptance = await env.await_accept(offer)
    observed_pairs = acceptance.snapshot.accepted_pairs()
    assert observed_pairs == expected_acceptance_pairs(request)
    assert acceptance.accepted
    assert acceptance.snapshot.slot_valid(request.pair) == 1
    assert acceptance.snapshot.slot_valid(request.pair + 1) == 1
    assert acceptance.snapshot.ready(request.pair) == 1

    # First response is latched at the acceptance rising edge, one register
    # cycle after the preceding idle snapshot.
    first = acceptance.snapshot
    assert first.clear_vector() == 0x01
    assert first.out_valid_vector() == 0x01
    assert int(first.out(request.pair)["valid"]) == int(
        first.outputs["clear"]["clear1"]
    )

    payload = first.out(request.pair)
    assert int(payload["fuOpType_valid"]) == 1
    assert int(payload["fuOpType_bits"]) >> 7 == 0
    assert int(payload["lsrc2_bits"]) >> 5 == 0
    assert int(payload["selImm_valid"]) == int(payload["imm_valid"])
    if int(payload["selImm_valid"]):
        assert int(payload["selImm_bits"]) == 0xE
    else:
        assert int(payload["selImm_bits"]) == 0
    if int(payload["imm_valid"]) == 0:
        assert int(payload["imm_bits"]) == 0

    source = first.info(request.pair)
    assert sum(
        int(source[name])
        for name in ("rs2FromRs1", "rs2FromRs2", "rs2FromZero")
    ) <= 1

    response = await env.await_response(acceptance)
    assert response.pair == request.pair
    assert response.valid_matches_clear
    assert response.clear_slot == 1
    assert response.out_valid == 1
    assert response.snapshot.clear_vector() == 0x01
    assert response.snapshot.out_valid_vector() == 0x01
    assert dict(response.out) == dict(first.out(request.pair))
    assert dict(response.info) == dict(first.info(request.pair))
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-CAPTURE")
@pytest.mark.scenario("S-WAIT")
async def test_ready_zero_hold_preserves_accepted_result(fusion_decoder__env):
    """A ready=0 offer after acceptance is a legal wait and cannot recapture."""

    env = fusion_decoder__env
    request = _fusion_request(0)
    env.checker.expect_accepted(1)
    env.checker.expect_offered(2)
    env.checker.expect_transactions_accepted(1)
    env.checker.expect_completed(1)

    offer = await env.offer(request)
    acceptance = await env.await_accept(offer)
    assert acceptance.snapshot.accepted_pairs() == expected_acceptance_pairs(request)
    assert acceptance.snapshot.clear_vector() == 0x01
    assert acceptance.snapshot.out_valid_vector() == 0x01

    response = await env.await_response(acceptance)
    assert response.clear_slot == 1
    assert response.out_valid == 1
    first_out = dict(response.out)
    first_info = dict(response.info)

    held = InstructionPair(
        pair=0,
        first_word=0xDEADBEEF,
        second_word=0xCAFEBABE,
        ready=0,
    )
    held_offer = await env.offer(held)
    held_acceptance = await env.await_accept(held_offer)
    assert held_acceptance.snapshot.accepted_pairs() == expected_acceptance_pairs(held)
    assert held_acceptance.snapshot.accepted_pairs() == ()
    assert env.checker.transactions_rejected == 1

    assert held_acceptance.snapshot.clear_vector() == 0x01
    assert held_acceptance.snapshot.out_valid_vector() == 0x01
    assert dict(held_acceptance.snapshot.out(0)) == first_out
    assert dict(held_acceptance.snapshot.info(0)) == first_info
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-ACCEPT")
async def test_accept_all_pairs_across_valid_ready_groups(fusion_decoder__env):
    """S-ACCEPT: every pair covers accept, ready=0 hold and one-slot-invalid clear.

    Legal stimulus: reset released, disableFusion=0.  For each pair i=0..6 drive
    (a) ready=1 with both slots valid, (b) ready=0 with both slots valid, and
    (c) ready=1 with the second slot valid deasserted.  Payloads stay stable.

    Independent expected (O-DOC-DETECT): the acceptance predicate is
    slot.valid[i] & slot.valid[i+1] & accept.ready[i].  Group (a) latches the
    pair and produces clear.slot(i+1)=1; group (b) keeps the latched pair and
    its output; group (c) clears instrPairValid_i and produces clear=0 without
    a new fusion transaction.  The DUT has no output ready.

    Completion: i=0..6 each exercise the three groups; clear/out_valid are
    sampled after each edge and no accepted pair is left outstanding.
    """

    env = fusion_decoder__env
    env.checker.expect_accepted(7)
    for pair in range(7):
        accepted = await env.drive_pair(pair, *FUSION_PAIR, ready=1)
        assert env.last_accepted_snapshot.accepted_pairs() == (pair,)
        assert int(accepted.outputs["clear"][f"clear{pair + 1}"]) == 1
        assert int(accepted.out(pair)["valid"]) == 1

        held = await env.drive_pair(pair, *FUSION_PAIR, ready=0)
        assert env.last_accepted_snapshot.accepted_pairs() == ()
        assert int(held.outputs["clear"][f"clear{pair + 1}"]) == 1
        assert int(held.out(pair)["valid"]) == 1

        request = CycleRequest.for_pair(pair, *FUSION_PAIR, ready=1)
        slot_valid = list(request.slot_valid)
        slot_valid[pair + 1] = 0
        invalid = CycleRequest(
            slot_valid=tuple(slot_valid),
            slot_bits=request.slot_bits,
            ready=request.ready,
            dec_optype=request.dec_optype,
        )
        cleared = await env.cycle(invalid)
        assert env.last_accepted_snapshot.accepted_pairs() == ()
        assert int(cleared.outputs["clear"][f"clear{pair + 1}"]) == 0
        assert int(cleared.out(pair)["valid"]) == 0
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-CAPTURE")
async def test_capture_holds_across_two_changed_ready_zero_cycles(fusion_decoder__env):
    """S-CAPTURE: two ready=0 edges with changed payload/dec.optype hold output.

    Legal stimulus: accept one matching pair at pair0, then hold accept.ready0=0
    for two consecutive rising edges while changing both instruction words and
    dec.optype0.

    Independent expected (O-DOC-DETECT): payload registers are captured only on
    valid&ready, so the clear/out_valid, fused payload and rs2src must remain the
    acceptance-edge values; the changed inputs are visible but cannot recapture.

    Completion: two changed ready=0 cycles; each sampled output equals the
    acceptance-edge snapshot.
    """

    env = fusion_decoder__env
    env.checker.expect_accepted(1)
    offer = await env.offer(_fusion_request(0))
    acceptance = await env.await_accept(offer)
    assert acceptance.accepted
    response = await env.await_response(acceptance)
    assert response.clear_slot == 1
    assert response.out_valid == 1
    first_out = dict(response.out)
    first_info = dict(response.info)

    changed = (
        (0xDEADBEEF, 0xCAFEBABE, 0x123),
        (0x11111111, 0x22222222, 0x456),
    )
    for first_word, second_word, dec_optype in changed:
        request = CycleRequest.for_pair(
            0, first_word, second_word, ready=0, dec_optype=dec_optype
        )
        held = await env.cycle(request)
        assert env.last_accepted_snapshot.accepted_pairs() == ()
        assert held.clear_vector() == 0x01
        assert held.out_valid_vector() == 0x01
        assert dict(held.out(0)) == first_out
        assert dict(held.info(0)) == first_info
        assert int(held.inputs["dec"]["dec0"]) == dec_optype
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-WAIT")
async def test_wait_then_release_accepts_unlatched_pair(fusion_decoder__env):
    """S-WAIT: an unlatched pair waits without clear, then accepts on release.

    Legal stimulus: pair4 is unlatched; hold both slot valid levels and stable
    payload with accept.ready4=0 for two rising edges, then release ready4=1.

    Independent expected (O-DOC-CLEAR): an unlatched pair produces no clear
    while waiting; on release the valid&ready edge accepts the pair and the
    first latched response sets clear.slot5=1.

    Completion: two consecutive ready=0 edges with clear=0, then one normal
    acceptance.
    """

    env = fusion_decoder__env
    env.checker.expect_accepted(1)
    for _ in range(2):
        waiting = await env.drive_pair(4, *FUSION_PAIR, ready=0)
        assert env.last_accepted_snapshot.accepted_pairs() == ()
        assert waiting.clear_vector() == 0
        assert waiting.out_valid_vector() == 0
        assert int(waiting.outputs["clear"]["clear5"]) == 0
        assert int(waiting.out(4)["valid"]) == 0

    accepted = await env.drive_pair(4, *FUSION_PAIR, ready=1)
    assert env.last_accepted_snapshot.accepted_pairs() == (4,)
    assert accepted.clear_vector() == 0x10
    assert accepted.out_valid_vector() == 0x10
    assert int(accepted.outputs["clear"]["clear5"]) == 1
    assert int(accepted.out(4)["valid"]) == 1
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-RESET")
async def test_reset_release_rebuilds_after_new_accept(fusion_decoder__env):
    """S-RESET: after reset release a new legal pair rebuilds clear/out_valid.

    Legal stimulus: the fixture reset is high for at least one edge and then
    released; idle one cycle, then accept one matching pair at pair0.

    Independent expected (O-DOC-RESET): reset asynchronously clears
    instrPairValid so clear/out_valid are zero during reset and immediately
    after release; the first valid&ready acceptance after release rebuilds
    clear.slot1=1 and fused.slot0 out_valid=1.

    Completion: reset-high and release observed, zero outputs after release, and
    one rebuilt response.
    """

    env = fusion_decoder__env
    env.checker.expect_accepted(1)
    assert env.checker.reset_high_cycles >= 1
    assert env.checker.reset_release_seen

    idle = await env.idle(1)
    assert idle.clear_vector() == 0
    assert idle.out_valid_vector() == 0

    offer = await env.offer(_fusion_request(0))
    acceptance = await env.await_accept(offer)
    assert acceptance.accepted
    assert acceptance.snapshot.clear_vector() == 0x01
    assert acceptance.snapshot.out_valid_vector() == 0x01

    response = await env.await_response(acceptance)
    assert response.clear_slot == 1
    assert response.out_valid == 1
    await env.finish()
