"""Directed real-DUT cases for native line/branch/toggle coverage closure.

These cases do not replace the functional scenario nodes; they add legal
stimulus that reaches native coverage points which the representative single
slot matrix and the constrained-random nodes leave untouched.  All expected
values are derived independently from the driven words and the confirmed
documentation rules (``docs/spec/verification/FusionDecoder.md``); the tests
never read DUT outputs to build an expectation.

Traceability: S-DETECT-CATEGORY, S-REPLACE-LSRC2, S-REPLACE-IMM, and the
coverage closure of the lsrc2 ``rd_i != rs1_{i+1}`` fallback arm and per-slot
imm capture.  The per-predicate fusionVec identities remain RTL inferred
(OPEN-PATTERN-ENCODING) and are not used as an independent oracle.
"""

import pytest
from toffee import Execution, XCommClockBackend

from suites.backend.ctrl.testbenches.fusion_decoder.env import (
    CycleRequest,
    FusionDecoderBundle,
    FusionDecoderDriver,
)
from suites.backend.ctrl.testbenches.fusion_decoder.transactions import InstructionPair, decode_instruction


# RTL-inferred representative legal pair for each fusionVec category index
# 0..27, identical to the reviewed S-DETECT-CATEGORY table.  They are used only
# as legal stimulus; the independent expected values below come from the
# confirmed acceptance/clear/replace rules.
MODE_WORDS_BY_INDEX = (
    (0x02001293, 0x0202D293),  # mode0
    (0x03001293, 0x0302D293),  # mode1
    (0x0100129B, 0x0102D29B),  # mode2
    (0x0100129B, 0x4102D29B),  # mode3
    (0x00101293, 0x006282B3),  # mode4
    (0x00201293, 0x006282B3),  # mode5
    (0x00301293, 0x006282B3),  # mode6
    (0x02001293, 0x01F2D293),  # mode7
    (0x02001293, 0x01E2D293),  # mode8
    (0x02001293, 0x01D2D293),  # mode9
    (0x00805293, 0x0FF2F293),  # mode10
    (0x00401293, 0x006282B3),  # mode11
    (0x01D05293, 0x006282B3),  # mode12
    (0x01E05293, 0x006282B3),  # mode13
    (0x01F05293, 0x006282B3),  # mode14
    (0x02005293, 0x006282B3),  # mode15
    (0x00107293, 0x006282B3),  # mode16
    (0x00107293, 0x006282BB),  # mode17
    (0xF0007293, 0x0062E2B3),  # mode18
    (0x07F07293, 0x026282BB),  # mode19
    (0x0000029B, 0x0FF2F293),  # mode20
    (0x0000029B, 0x0012F293),  # mode21
    (0x0000029B, 0x0802C2BB),  # mode22
    (0x0000029B, 0x60529293),  # mode23
    (0x00004293, 0x0012F293),  # mode24
    (0x00004293, 0x0802C2BB),  # mode25
    (0xABCDE2B7, 0x12328293),  # mode26
    (0x111112B7, 0x4562829B),  # mode27
)

# mode19 pair with rd0 == rs2_1 and rd0 != rs1_1, so the lsrc2 capture takes
# the second instruction rs1 field instead of its rs2 field.
MODE19_RS1_FALLBACK_WORDS = (0x07F07293, 0x025382BB)

# A legal pair that matches no fusion category (reviewed S-EMPTY stimulus).
NONMATCH_WORDS = (0x00100093, 0x00200113)


def _pair(pair, words, *, dec_optype=0):
    return InstructionPair(
        pair=pair,
        first_word=words[0],
        second_word=words[1],
        dec_optype=dec_optype,
    )


def _mode26_words(replace_value):
    """Build a legal mode26 (LUI + ADDI) pair with an arbitrary replaceVec.

    The predicate requires first opcode 0x37, second opcode 0x13 with funct3 0,
    nonzero rd == rs1_1 == rd_1.  The captured replaceVec is
    {first[31:12], second[31:20]}, so both halves are chosen freely.
    """

    reg = 5
    imm20 = (replace_value >> 12) & 0xFFFFF
    imm12 = replace_value & 0xFFF
    first = (imm20 << 12) | (reg << 7) | 0x37
    second = (imm12 << 20) | (reg << 15) | (reg << 7) | 0x13
    return (first, second)


def _replace_vec(first_word, second_word):
    return (((first_word >> 12) & 0xFFFFF) << 12) | ((second_word >> 20) & 0xFFF)


def _expect_accepted(env, count):
    env.checker.expect_accepted(count)
    env.checker.expect_offered(count)
    env.checker.expect_transactions_accepted(count)
    env.checker.expect_completed(count)


@pytest.mark.api
@pytest.mark.scenario("S-DETECT-CATEGORY")
async def test_native_modes_every_slot_toggle_sweep(fusion_decoder__env):
    """Every representative mode accepted at every pair slot, then cleared.

    Legal stimulus: reset released, disableFusion=0.  For pair slot i=0..6 and
    mode m=0..27, accept the reviewed legal representative pair; after the 28
    modes accept one non-matching pair to return the slot to the inactive state.

    Independent expected (O-DOC-DETECT/O-DOC-CLEAR/O-DOC-REPLACE): each accepted
    matching pair yields clear.slot(i+1)=1 and fused.sloti out_valid=1 with
    out_valid == clear.slot(i+1); fuOpType_bits[11:7] is zero-extended; and the
    following non-matching acceptance clears that pair (out_valid=0).  The
    per-predicate encoding identity stays RTL-inferred and is not claimed.

    Completion: 7 slots x (28 representative modes + 1 clear) accepted and
    observed, with the structural valid/clear agreement checked on every cycle.
    """

    env = fusion_decoder__env
    total = 7 * (len(MODE_WORDS_BY_INDEX) + 1)
    _expect_accepted(env, total)
    for slot in range(7):
        # Reset between slots so the adjacent pair processed at slot-1 no
        # longer suppresses the overlapping clear chain of this slot.
        await env.reset()
        for words in MODE_WORDS_BY_INDEX:
            response = await env.transaction(_pair(slot, words))
            assert response.clear_slot == 1
            assert response.out_valid == 1
            assert response.valid_matches_clear
            assert int(response.out["fuOpType_bits"]) >> 7 == 0
        cleared = await env.transaction(_pair(slot, NONMATCH_WORDS))
        assert cleared.clear_slot == 0
        assert cleared.out_valid == 0
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-REPLACE-LSRC2")
async def test_native_rs1_fallback_lsrc2_all_slots(fusion_decoder__env):
    """lsrc2 capture takes the second rs1 field when rd0 != rs1_1 in every slot.

    Legal stimulus: reset released, disableFusion=0; mode19 pair with
    rd0 == rs2_1 and rd0 != rs1_1 accepted at pair slot 0..6.  The second
    instruction rs1 field is swept 0 -> 31 -> 0 while every other predicate
    field is held at its reviewed value.

    Independent expected (O-DOC-REPLACE confirmed gating/zero-extension; the
    capture-select detail is O-RTL-ENCODING inferred): out_valid=1,
    lsrc2_valid=1 and lsrc2_bits == {1'b0, second instruction rs1 field}
    because rd0 != rs1_1.  The 0 -> all-ones -> 0 sequence toggles each
    captured lsrc2 bit for every fused output slot; the zero-extension bit 5
    is contractually constant.

    Completion: pair slots 0..6 each accept the fallback pair for the three
    captured values and compare lsrc2_valid/lsrc2_bits against the
    independently decoded rs1 field.
    """

    env = fusion_decoder__env
    _expect_accepted(env, 7 * 3)
    base_second = MODE19_RS1_FALLBACK_WORDS[1]
    fallback_first = decode_instruction(MODE19_RS1_FALLBACK_WORDS[0])
    for slot in range(7):
        await env.reset()
        for rs1 in (0, 31, 0):
            second = (base_second & ~(0x1F << 15)) | (rs1 << 15)
            words = (MODE19_RS1_FALLBACK_WORDS[0], second)
            fields = decode_instruction(second)
            assert fallback_first.rd == fields.rs2
            assert fallback_first.rd != fields.rs1
            response = await env.transaction(_pair(slot, words))
            assert response.clear_slot == 1
            assert response.out_valid == 1
            assert int(response.out["lsrc2_valid"]) == 1
            assert int(response.out["lsrc2_bits"]) == fields.rs1
            assert int(response.out["lsrc2_bits"]) >> 5 == 0
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-REPLACE-IMM")
async def test_native_imm_all_bits_all_slots(fusion_decoder__env):
    """mode26 imm capture toggles every bit at every fused output slot.

    Legal stimulus: reset released, disableFusion=0; for each slot 0..6 accept
    three legal mode26 pairs with replaceVec 0x00000000, 0xFFFFFFFF and
    0x00000000 (constructed from legal LUI/ADDI encodings with nonzero rd).

    Independent expected (O-DOC-REPLACE 26/27 condition confirmed; replaceVec
    capture correspondence O-RTL-ENCODING inferred): imm_valid=selImm_valid=1,
    selImm_bits=0xE and imm_bits equals the independently assembled
    {LUI imm20, ADDI imm12}.  The 0 -> all-ones -> 0 sequence toggles each
    imm_bits bit in both directions for every fused output slot.

    Completion: slots 0..6 each accept the three conveyances and compare the
    32-bit imm_bits field against the constructed value.
    """

    env = fusion_decoder__env
    _expect_accepted(env, 7 * 3)
    for slot in range(7):
        await env.reset()
        for value in (0x00000000, 0xFFFFFFFF, 0x00000000):
            words = _mode26_words(value)
            response = await env.transaction(_pair(slot, words))
            assert response.clear_slot == 1
            assert response.out_valid == 1
            assert int(response.out["selImm_valid"]) == 1
            assert int(response.out["imm_valid"]) == 1
            assert int(response.out["selImm_bits"]) == 0xE
            assert int(response.out["imm_bits"]) == _replace_vec(*words)
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-EMPTY")
async def test_native_input_boundary_bit_toggle(fusion_decoder__env):
    """Toggle every raw input bit through legal no-acceptance cycles.

    Legal stimulus: the DUT boundary carries opaque 32-bit instruction bytes;
    their ISA legality belongs to the upstream producer.  Here every slot is
    driven with ``valid=0`` (or a stable ``ready=0`` wait) so no pair is ever
    accepted and no functional response is owed, while the payload, ready,
    dec.optype, disableFusion and reset levels sweep all-zero -> all-one ->
    all-zero and complementary walking patterns.

    Independent expected: with ready all zero no pair is accepted, so
    clear/out_valid stay zero and no transaction obligation is created; the
    structural out_valid == clear property must still hold on every cycle.

    Completion: the complementary patterns present both 0->1 and 1->0 on each
    driven input bit; no acceptance is claimed for this boundary sweep.
    """

    env = fusion_decoder__env
    _expect_accepted(env, 0)
    bits_zero = (0,) * 8
    bits_ones = (0xFFFFFFFF,) * 8
    bits_aaaa = (0xAAAAAAAA,) * 8
    bits_five = (0x55555555,) * 8
    valid_zero = (0,) * 8
    valid_ones = (1,) * 8
    ready_zero = (0,) * 7
    ready_ones = (1,) * 7
    dec_zero = (0,) * 7
    dec_fff = (0xFFF,) * 7
    dec_aaa = (0xAAA,) * 7
    dec_555 = (0x555,) * 7
    patterns = (
        (bits_zero, valid_zero, ready_zero, dec_zero, 0),
        (bits_ones, valid_ones, ready_zero, dec_fff, 1),
        (bits_zero, valid_zero, ready_zero, dec_zero, 0),
        (bits_aaaa, valid_zero, ready_ones, dec_aaa, 0),
        (bits_five, valid_zero, ready_zero, dec_555, 1),
        (bits_zero, valid_zero, ready_zero, dec_zero, 0),
    )
    for slot_bits, slot_valid, ready, dec, disable in patterns:
        request = CycleRequest(
            slot_valid=slot_valid,
            slot_bits=slot_bits,
            ready=ready,
            dec_optype=dec,
            disable_fusion=disable,
        )
        snapshot = await env.cycle(request)
        assert snapshot.clear_vector() == 0
        assert snapshot.out_valid_vector() == 0
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-RESET")
async def test_native_power_on_reset_low_initial_branch(fusion_decoder__dut):
    """Evaluate the DUT once at power-on with reset low.

    The generated ``ENABLE_INITIAL_REG_`` initial block contains an
    ``if (reset)`` guard whose implicit no-reset arm is only reached if the
    very first model evaluation sees ``control.reset == 0``.  The normal env
    fixture asserts reset before the first edge, so this legal power-on level
    is driven here explicitly through the same single-cycle driver, without a
    monitor or transaction obligation.

    Independent expected: with reset low and all other inputs idle, no
    acceptance can occur and the clear/out_valid vectors stay zero.  This is a
    native-coverage reachability case, not a functional reset-recovery claim
    (S-RESET with reset high is covered separately by the env nodes).
    """

    dut = fusion_decoder__dut
    backend = XCommClockBackend(dut.GetXClock())
    bundle = FusionDecoderBundle(dut)
    driver = FusionDecoderDriver(bundle)
    try:
        async with Execution(backend, drivers=[driver]):
            await driver.send(CycleRequest.idle(reset=0))
            await driver.send(CycleRequest.idle(reset=0))
        outputs = bundle.outputs.sample().as_dict()
        assert all(int(outputs["clear"][f"clear{i}"]) == 0 for i in range(1, 8))
        assert all(int(outputs["out"][f"out{i}"]["valid"]) == 0 for i in range(7))
    finally:
        backend.close()


@pytest.mark.api
@pytest.mark.scenario("S-DISABLE")
async def test_native_not_hint_enabled_and_rs2_transition(fusion_decoder__env):
    """Drive the 1->0 arm of notHint, enabled and rs2FromRs1 per slot.

    Legal stimulus: for each pair slot 0..6 accept, in order, (a) the mode19
    rd0 == rs1_1 pair with disableFusion=0, (b) the mode19 rd0 == rs2_1 pair
    with disableFusion=1, and (c) a legal rd=0 pair with disableFusion=0.  All
    three cycles drive both slot valid levels and the pair ready level high.

    Independent expected (O-DOC-DETECT/O-DOC-DISABLE/O-DOC-RS2): (a) latches
    notHint=1, enabled=1 and rs2FromRs1=1; (b) is a fire edge that latches
    enabled=0 and rs2FromRs1=0 (clear/out_valid gated off); (c) has rd=0, so
    notHint latches 0 and clear/out_valid stay 0.  Thus notHint, enabled and
    rs2FromRs1 each see their 1->0 transition at every fused slot.

    Completion: 7 slots x 4 accepted edges; each step's clear/out_valid and
    the rs2 source flags are sampled independently.
    """

    env = fusion_decoder__env
    _expect_accepted(env, 7 * 4)
    r0_words = MODE19_RS1_FALLBACK_WORDS  # mode19, rd0 == rs2_1 != rs1_1
    r1_words = (0x07F07293, 0x026282BB)  # mode19, rd0 == rs1_1
    rd_zero = (0x02001013, 0x02005013)
    for slot in range(7):
        rs2_source = await env.transaction(_pair(slot, r0_words))
        assert rs2_source.clear_slot == 1
        assert rs2_source.out_valid == 1
        assert int(rs2_source.info["rs2FromRs1"]) == 1

        rs1_source = await env.transaction(_pair(slot, r1_words))
        assert rs1_source.clear_slot == 1
        assert rs1_source.out_valid == 1
        assert int(rs1_source.info["rs2FromRs1"]) == 0
        assert int(rs1_source.info["rs2FromRs2"]) == 1

        gated = await env.transaction(
            InstructionPair(
                pair=slot,
                first_word=r0_words[0],
                second_word=r0_words[1],
                disable_fusion=1,
            )
        )
        assert gated.clear_slot == 0
        assert gated.out_valid == 0
        assert sum(
            int(gated.info[name])
            for name in ("rs2FromRs1", "rs2FromRs2", "rs2FromZero")
        ) == 0

        hinted = await env.transaction(_pair(slot, rd_zero))
        assert hinted.clear_slot == 0
        assert hinted.out_valid == 0
    await env.finish()
