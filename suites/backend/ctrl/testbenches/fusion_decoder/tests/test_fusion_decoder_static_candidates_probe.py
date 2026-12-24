"""Targeted dynamic probes for the FusionDecoder static-review candidates.

These are *observation probes*, not functional-pass credit.  Each probe drives a
legal transaction through the public API and then forces the state named by one
static candidate, comparing the real DUT response with the candidate hypothesis.
A passing probe means "the current RTL behaves as the static hypothesis
describes"; it does NOT close the corresponding open item, because the
qualification question needs an independent consumer/initialization contract.

Traceability:

- S-STATIC-RS2-RESIDUAL   -> OPEN-INFO-QUAL   (probe: rs2src residual at out_valid=0)
- S-STATIC-RESET-PAYLOAD  -> OPEN-RESET-INIT  (probe: fused payload residual after reset)

Both scenarios stay deferred/open in ``docs/spec/verification/FusionDecoder.md``.
"""

import pytest

from suites.backend.ctrl.testbenches.fusion_decoder.env import CycleRequest
from suites.backend.ctrl.testbenches.fusion_decoder.transactions import InstructionPair


# Mode19 with rd0 == rs1_1 (r=1) -> rs2FromRs2; the src2WithMux subset is nonempty.
MODE19_R1_WORDS = (0x07F07293, 0x026282BB)
# Mode26 -> selImm_valid/imm_valid with an independently computed replaceVec.
MODE26_WORDS = (0xABCDE2B7, 0x12328293)


def _replace_vec(first_word, second_word):
    return (((first_word >> 12) & 0xFFFFF) << 12) | ((second_word >> 20) & 0xFFF)


def _flags(info):
    return (
        int(info["rs2FromRs1"]),
        int(info["rs2FromRs2"]),
        int(info["rs2FromZero"]),
    )


def _clear_pair_request(pair):
    """A ready=1 edge with both slot valid levels deasserted.

    ``instrPairValid_i`` updates to ``&{0, ...} = 0`` on this edge, while the
    payload capture block (``io_in_i_valid & io_inReady_i``) does not fire, so
    fusionVec/enabled/r keep their previous values.
    """

    slot_valid = [0] * 8
    slot_bits = [0] * 8
    ready = [0] * 7
    dec = [0] * 7
    ready[pair] = 1
    return CycleRequest(
        tuple(slot_valid), tuple(slot_bits), tuple(ready), tuple(dec), 0, 0
    )


@pytest.mark.scenario("S-RS2-QUAL")
async def test_static_rs2_residual_after_pair_valid_cleared(fusion_decoder__env):
    """S-STATIC-RS2-RESIDUAL: rs2src survives instrPairValid clear.

    Legal stimulus: reset released, disableFusion=0; accept a matching mode19
    pair with rd0==rs1_1 at pair0, then present one ready=1 edge with both slot
    valid levels low so instrPairValid_0 clears without a payload capture.

    Candidate hypothesis (RTL 2949-2976): rs2src is not ANDed with
    instrPairValid, so after the pair valid bit clears the retained
    enabled/fusionVec/r still drive a nonzero source flag while
    fused.slot0 out_valid == 0.

    Observed expectation for this probe: out_valid == 0 and the rs2src three
    flags are exactly the pre-clear flags (residual, not gated to zero).  This
    confirms the RTL residual; the consumer-sampling qualification remains
    OPEN-INFO-QUAL / S-RS2-QUAL deferred.
    """

    env = fusion_decoder__env
    env.checker.expect_accepted(1)
    response = await env.transaction(
        InstructionPair(
            pair=0,
            first_word=MODE19_R1_WORDS[0],
            second_word=MODE19_R1_WORDS[1],
        )
    )
    assert response.out_valid == 1
    before = _flags(response.info)
    assert before == (0, 1, 0), before

    cleared = await env.cycle(_clear_pair_request(0))
    assert env.last_accepted_snapshot.accepted_pairs() == ()
    assert int(cleared.out(0)["valid"]) == 0
    assert int(cleared.outputs["clear"]["clear1"]) == 0
    after = _flags(cleared.info(0))
    assert after == before, (
        f"expected residual rs2src {before} at out_valid=0, observed {after}"
    )
    await env.finish()


@pytest.mark.scenario("S-RESET-PAYLOAD")
async def test_static_reset_payload_residual_after_reset(fusion_decoder__env):
    """S-STATIC-RESET-PAYLOAD: fused payload survives asynchronous reset.

    Legal stimulus: reset released, disableFusion=0; accept a matching mode26
    pair at pair0 (selImm/imm valid with a captured replaceVec), then raise the
    asynchronous reset for one cycle.

    Candidate hypothesis (RTL 915-941): the reset branch only clears
    instrPairValid; fusionVec/notHint/enabled/replaceVec/lsrc2/rs2 registers are
    not reset, so after reset out_valid == 0 but the fused payload still holds
    the pre-reset value.

    Observed expectation for this probe: out_valid == 0 during reset, while
    selImm_valid/imm_valid stay 1 and imm_bits equals the pre-reset captured
    replaceVec.  This confirms the RTL residual; the reset/payload initialization
    contract remains OPEN-RESET-INIT / S-RESET-PAYLOAD deferred.
    """

    env = fusion_decoder__env
    env.checker.expect_accepted(1)
    response = await env.transaction(
        InstructionPair(
            pair=0,
            first_word=MODE26_WORDS[0],
            second_word=MODE26_WORDS[1],
        )
    )
    assert response.out_valid == 1
    assert int(response.out["selImm_valid"]) == 1
    assert int(response.out["imm_valid"]) == 1
    before_imm = int(response.out["imm_bits"])
    assert before_imm == _replace_vec(*MODE26_WORDS)

    during_reset = await env.cycle(CycleRequest.idle(reset=1))
    assert during_reset.clear_vector() == 0
    assert during_reset.out_valid_vector() == 0
    assert int(during_reset.out(0)["valid"]) == 0
    assert int(during_reset.out(0)["selImm_valid"]) == 1
    assert int(during_reset.out(0)["imm_valid"]) == 1
    assert int(during_reset.out(0)["imm_bits"]) == before_imm
    await env.finish()
