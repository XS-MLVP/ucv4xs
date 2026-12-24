"""Per-scenario functional tests for the active FusionDecoder scenarios.

This module implements the twelve active scenarios that were not already
covered by ``test_basic_api_functional.py`` (S-RESET, S-ACCEPT, the
S-DETECT-CATEGORY smoke, and the S-CAPTURE/S-WAIT hold case are only
cross-referenced there, not rewritten here).

Each case drives only the public transaction API (``env.transaction``,
``env.offer``/``env.await_accept``/``env.await_response`` or
``env.drive_pair``/``env.drive_pairs``), compares the real sampled response
fields against an independent expected value/oracle computed from the driven
words and the reviewed specification, and settles its bounded completion
obligation.  The concrete predicate encoding is O-RTL-ENCODING inferred; the
confirmed response oracle is the documented clear chain and replacement rules.
Template collection and placeholder failures are not DUT functional evidence.

Traceability map (scenario -> requirement -> checkpoint -> oracle):

- S-CLEAR-OVERLAP        R-CLEAR                C-CLEAR                O-DOC-CLEAR
- S-CLEAR-NONOVERLAP     R-CLEAR                C-CLEAR                O-DOC-CLEAR
- S-CLEAR-SLOT-BOUNDARY  R-CLEAR/R-DETECT       C-BOUNDARY             O-DOC-CLEAR
- S-HINT                 R-HINT                 C-HINT                 O-DOC-DETECT
- S-EMPTY                R-EMPTY                C-EMPTY                O-DOC-CLEAR/O-DOC-REPLACE
- S-REPLACE-FUTYPE       R-REPLACE-FUTYPE       C-REPLACE-FUTYPE       O-DOC-REPLACE (bit 19)
- S-REPLACE-FUOPTYPE     R-REPLACE-FUOPTYPE     C-REPLACE-FUOPTYPE     O-DOC-REPLACE (24/25) + O-RTL-CONST inferred
- S-REPLACE-LSRC2        R-REPLACE-LSRC2        C-REPLACE-LSRC2        O-DOC-REPLACE + O-RTL-ENCODING inferred
- S-REPLACE-SRC2TYPE     R-REPLACE-SRC2TYPE     C-REPLACE-SRC2TYPE     O-DOC-REPLACE + O-RTL-ENCODING inferred
- S-REPLACE-IMM          R-REPLACE-IMM          C-REPLACE-IMM          O-DOC-REPLACE + O-RTL-ENCODING inferred
- S-RS2                  R-RS2                  C-RS2                  O-DOC-RS2
- S-DISABLE              R-DISABLE              C-DISABLE              O-DOC-DISABLE
"""

import pytest

from suites.backend.ctrl.testbenches.fusion_decoder.transactions import InstructionPair, decode_instruction


MODE0_WORDS = (0x02001293, 0x0202D293)
MODE0_RD0_WORDS = (0x02001013, 0x02005013)
MODE19_R1_WORDS = (0x07F07293, 0x026282BB)
MODE19_R0_WORDS = (0x07F07293, 0x025382BB)
MODE24_WORDS = (0x00004293, 0x0012F293)
MODE25_WORDS = (0x00004293, 0x0802C2BB)
MODE26_WORDS = (0xABCDE2B7, 0x12328293)
MODE27_WORDS = (0x111112B7, 0x4562829B)
MODE15_TAIL_WORD = 0x006282B3
NONMATCH_WORDS = (0x00100093, 0x00200113)


def _pair(pair, words, *, ready=1, dec_optype=0, disable_fusion=0):
    return InstructionPair(
        pair=pair,
        first_word=words[0],
        second_word=words[1],
        ready=ready,
        dec_optype=dec_optype,
        disable_fusion=disable_fusion,
    )


def _expect_transactions(env, count):
    env.checker.expect_accepted(count)
    env.checker.expect_offered(count)
    env.checker.expect_transactions_accepted(count)
    env.checker.expect_completed(count)


def _rs2_flags(info):
    return (
        int(info["rs2FromRs1"]),
        int(info["rs2FromRs2"]),
        int(info["rs2FromZero"]),
    )


def _fuop_low7(response):
    bits = int(response.out["fuOpType_bits"])
    assert bits >> 7 == 0, f"fuOpType_bits high5 nonzero: 0x{bits:03x}"
    return bits & 0x7F


def _expected_mode24_25(optype, bit0):
    return 0x60 | (((optype >> 1) & 0x7) << 1) | bit0


def _replace_vec(first_word, second_word):
    return (((first_word >> 12) & 0xFFFFF) << 12) | ((second_word >> 20) & 0xFFF)


def _r_predicate(words):
    return decode_instruction(words[0]).rd == decode_instruction(words[1]).rs1


def _snapshot_of(response):
    return response.snapshot if hasattr(response, "snapshot") else response


def _assert_vectors(response, expected_vector):
    snapshot = _snapshot_of(response)
    assert snapshot.clear_vector() == expected_vector
    assert snapshot.out_valid_vector() == expected_vector


@pytest.mark.scenario("S-CLEAR-OVERLAP")
async def test_clear_overlap_suppresses_later_pair(fusion_decoder__env):
    """S-CLEAR-OVERLAP: earlier clear suppresses an overlapping later pair.

    Legal stimulus: reset released, disableFusion=0; slot0/slot1 carry the
    mode0 pair and slot1/slot2 carry a matching pair1 where slot1 is shared.
    Both pair0 and pair1 are accepted on the same valid&ready edge via
    ``env.drive_pairs``.

    Independent expected (O-DOC-CLEAR): on the response cycle clear.slot1 == 1,
    clear.slot2 == 0 because clear_2 is gated by ~clear_1; fused.slot0 out_valid
    == 1 and fused.slot1 out_valid == 0.  Every observed slot satisfies
    out_valid == clear.slot(i+1).

    Completion: one overlapping pair0/pair1 acceptance, clear1/clear2 and both
    fused out_valid sampled; per-tick out_valid == clear.slot(i+1) reconciled.
    """

    env = fusion_decoder__env
    env.checker.expect_accepted(2)
    result = await env.drive_pairs(
        {
            0: (MODE0_WORDS[0], MODE0_WORDS[1], 1, 0),
            1: (MODE0_WORDS[1], MODE15_TAIL_WORD, 1, 0),
        },
        disable_fusion=0,
    )
    acceptance = env.last_accepted_snapshot
    assert acceptance.accepted_pairs() == (0, 1)
    for snapshot in (acceptance, result):
        _assert_vectors(snapshot, 0x01)
        assert int(snapshot.outputs["clear"]["clear1"]) == 1
        assert int(snapshot.outputs["clear"]["clear2"]) == 0
        assert int(snapshot.out(0)["valid"]) == 1
        assert int(snapshot.out(1)["valid"]) == 0
    await env.finish()


@pytest.mark.scenario("S-CLEAR-NONOVERLAP")
async def test_clear_nonoverlap_allows_simultaneous_clears(fusion_decoder__env):
    """S-CLEAR-NONOVERLAP: disjoint pairs clear in the same cycle.

    Legal stimulus: reset released, disableFusion=0; pair0 (slot0/1) and pair2
    (slot2/3) carry the same mode0 matching pair while pair1 is not accepted
    (ready1=0).  pair0 and pair2 are accepted together.

    Independent expected (O-DOC-CLEAR): response clear.slot1 == 1 and
    clear.slot3 == 1, clear.slot2 == 0; fused.slot0 and fused.slot2 out_valid
    == 1.  A global one-hot clear model would wrongly suppress one of them.

    Completion: one non-overlapping acceptance with clear1/clear2/clear3
    sampled; no erroneous suppression and out_valid == clear.slot(i+1).
    """

    env = fusion_decoder__env
    env.checker.expect_accepted(2)
    result = await env.drive_pairs(
        {
            0: (MODE0_WORDS[0], MODE0_WORDS[1], 1, 0),
            2: (MODE0_WORDS[0], MODE0_WORDS[1], 1, 0),
        },
        disable_fusion=0,
    )
    acceptance = env.last_accepted_snapshot
    assert acceptance.accepted_pairs() == (0, 2)
    for snapshot in (acceptance, result):
        _assert_vectors(snapshot, 0x05)
        assert int(snapshot.outputs["clear"]["clear1"]) == 1
        assert int(snapshot.outputs["clear"]["clear2"]) == 0
        assert int(snapshot.outputs["clear"]["clear3"]) == 1
        assert int(snapshot.out(0)["valid"]) == 1
        assert int(snapshot.out(1)["valid"]) == 0
        assert int(snapshot.out(2)["valid"]) == 1
    await env.finish()


@pytest.mark.scenario("S-CLEAR-SLOT-BOUNDARY")
async def test_clear_slot_boundary_slot6_slot7_pair(fusion_decoder__env):
    """S-CLEAR-SLOT-BOUNDARY: terminal pair6 (slot6/slot7) is fused.

    Legal stimulus: reset released, disableFusion=0; slot6/slot7 carry the
    mode0 matching pair, pair6 accepted with ready=1.

    Independent expected (O-DOC-CLEAR): response clear.slot7 == 1 and
    fused.slot6 out_valid == 1; clear.slot1..6 == 0; the clear port set is
    clear1..clear7 only, so no clear output represents slot0.

    Completion: one slot6/slot7 terminal acceptance with clear7 sampled; the
    absence of a slot0 clear path and out_valid == clear.slot7 confirmed.
    """

    env = fusion_decoder__env
    _expect_transactions(env, 1)
    response = await env.transaction(_pair(6, MODE0_WORDS))
    assert response.clear_slot == 1
    assert response.out_valid == 1
    _assert_vectors(response, 0x40)
    assert int(response.snapshot.outputs["clear"]["clear7"]) == 1
    assert int(response.snapshot.out(6)["valid"]) == 1
    assert "clear0" not in response.snapshot.outputs["clear"]
    assert all(
        int(response.snapshot.outputs["clear"][f"clear{i}"]) == 0
        for i in range(1, 7)
    )
    await env.finish()


@pytest.mark.scenario("S-HINT")
async def test_hint_rd_zero_suppresses_clear(fusion_decoder__env):
    """S-HINT: both destination registers must be nonzero to clear.

    Legal stimulus: the same mode0 matching pattern is accepted twice at pair0,
    once with both rd nonzero and once with rd0 == rd1 == rs1_1 == 0.
    reset released, disableFusion=0.

    Independent expected (O-DOC-DETECT): notHint == (rd0 != 0 and rd1 != 0).
    For the nonzero pair the response clear.slot1 == 1 and out_valid == 1; for
    the rd=0 pair clear.slot1 == 0 and out_valid == 0.  Both still show
    fuOpType_valid == 1, proving the suppression is hint-driven, not a
    non-match (empty) response.

    Completion: paired acceptances for rd-nonzero and rd-zero of the same
    pattern; the rd=0 suppression reconciled against a matching pattern.
    """

    env = fusion_decoder__env
    _expect_transactions(env, 2)
    nonzero = await env.transaction(_pair(0, MODE0_WORDS))
    assert nonzero.clear_slot == 1
    assert nonzero.out_valid == 1
    assert int(nonzero.out["fuOpType_valid"]) == 1

    rd_zero = await env.transaction(_pair(0, MODE0_RD0_WORDS))
    assert rd_zero.clear_slot == 0
    assert rd_zero.out_valid == 0
    assert int(rd_zero.out["fuOpType_valid"]) == 1
    await env.finish()


@pytest.mark.scenario("S-EMPTY")
async def test_empty_nonmatching_and_unlatched_wait(fusion_decoder__env):
    """S-EMPTY: no match yields all-zero valid outputs; wait holds latched pairs.

    Legal stimulus: (a) accept a legal non-matching pair at pair0; (b) accept a
    matching mode0 pair at pair2; (c) hold an unlatched pair4 with both slot
    valid high and ready4=0 for two rising edges.  reset released,
    disableFusion=0.

    Independent expected (O-DOC-CLEAR/O-DOC-REPLACE): after the non-matching
    acceptance clear.slot1 == 0, fused.slot0 out_valid == 0, all replacement
    valids == 0 and rs2src three flags == 0.  During the ready=0 wait pair4
    produces no new clear while the latched pair2 output is held.

    Completion: one non-matching acceptance and one multi-cycle ready=0 wait;
    clear, all replacement valids and rs2src sampled; latched output held.
    """

    env = fusion_decoder__env
    _expect_transactions(env, 2)
    empty = await env.transaction(_pair(0, NONMATCH_WORDS))
    _assert_vectors(empty, 0x00)
    payload = empty.out
    for field in (
        "fuType_valid",
        "fuOpType_valid",
        "lsrc2_valid",
        "src2Type_valid",
        "selImm_valid",
        "imm_valid",
    ):
        assert int(payload[field]) == 0, field
    assert int(payload["fuOpType_bits"]) == 0
    assert int(payload["lsrc2_bits"]) == 0
    assert int(payload["selImm_bits"]) == 0
    assert int(payload["imm_bits"]) == 0
    assert _rs2_flags(empty.info) == (0, 0, 0)

    matched = await env.transaction(_pair(2, MODE0_WORDS))
    assert matched.clear_slot == 1
    assert matched.out_valid == 1
    held_out = dict(matched.out)
    held_info = dict(matched.info)

    for _ in range(2):
        held = await env.drive_pair(
            4, MODE0_WORDS[0], MODE0_WORDS[1], ready=0
        )
        _assert_vectors(held, 0x04)
        assert held.slot_valid(4) == 1
        assert held.ready(4) == 0
        assert held.accepted_pairs() == ()
        assert int(held.outputs["clear"]["clear5"]) == 0
        assert int(held.out(4)["valid"]) == 0
        assert dict(held.out(2)) == held_out
        assert dict(held.info(2)) == held_info
    await env.finish()


@pytest.mark.scenario("S-REPLACE-FUTYPE")
async def test_replace_futype_valid_tracks_bit19(fusion_decoder__env):
    """S-REPLACE-FUTYPE: fuType_valid follows fusionVec_i_19.

    Legal stimulus: reset released, disableFusion=0; accept one mode19 pair
    (pattern bit 19 set) and one mode0 pair (bit 19 clear), each on its own
    valid&ready edge.

    Independent expected (O-DOC-REPLACE): at out_valid=1 fused.sloti
    fuType_valid equals the set/clear state of pattern bit 19; the two samples
    differ.  No fuType_bits port exists, so numeric fuType correctness is
    explicitly not claimed (OBS-FUTYPE / S-FUTYPE-NUMERIC deferred).

    Completion: one bit-19-set and one bit-19-clear sample at out_valid=1;
    numeric correctness remains unproven.
    """

    env = fusion_decoder__env
    _expect_transactions(env, 2)
    bit19_set = await env.transaction(_pair(0, MODE19_R1_WORDS))
    assert bit19_set.out_valid == 1
    assert int(bit19_set.out["fuType_valid"]) == 1
    assert int(bit19_set.out["fuOpType_valid"]) == 1

    bit19_clear = await env.transaction(_pair(0, MODE0_WORDS))
    assert bit19_clear.out_valid == 1
    assert int(bit19_clear.out["fuType_valid"]) == 0
    assert int(bit19_clear.out["fuOpType_valid"]) == 1
    await env.finish()


@pytest.mark.scenario("S-REPLACE-FUOPTYPE")
async def test_replace_fuoptype_24_25_and_const_terms(fusion_decoder__env):
    """S-REPLACE-FUOPTYPE: 24/25 mapping, high5 zero extension and constants.

    Legal stimulus: reset released, disableFusion=0; accept representative
    mode24, mode25, mode26, mode27 and ordinary mode0 encodings.  For 24/25
    hold dec.optype stable across the response and vary optype[3:1] and the
    high bits between acceptances.

    Independent expected (O-DOC-REPLACE, constants O-RTL-CONST inferred):
    fuOpType_valid == OR(fusionVec); fuOpType_bits[11:7] == 0; for 24 the low
    7 bits are {3'h6, optype[3:1], 1'b0}, for 25 bit0 == 1; mode26 contributes
    6'h23, mode27 5'h13 and ordinary mode0 7'h20 (inferred constants); optype
    high bits do not affect the 24/25 branch.

    Completion: 24, 25, 26, 27 and ordinary each at least once; every sample
    checks high5 == 0; 24/25 [3:1] tracking paired with an irrelevant high-bit
    change; ordinary constants stay inferred.
    """

    env = fusion_decoder__env
    _expect_transactions(env, 8)
    samples = (
        (MODE24_WORDS, 0x004, _expected_mode24_25(0x004, 0)),
        (MODE24_WORDS, 0xF04, _expected_mode24_25(0xF04, 0)),
        (MODE24_WORDS, 0x006, _expected_mode24_25(0x006, 0)),
        (MODE25_WORDS, 0x004, _expected_mode24_25(0x004, 1)),
        (MODE25_WORDS, 0x006, _expected_mode24_25(0x006, 1)),
        (MODE26_WORDS, 0x000, 0x23),
        (MODE27_WORDS, 0x000, 0x13),
        (MODE0_WORDS, 0x000, 0x20),
    )
    for words, optype, expected_low7 in samples:
        response = await env.transaction(_pair(0, words, dec_optype=optype))
        assert response.out_valid == 1
        assert int(response.out["fuOpType_valid"]) == 1
        assert _fuop_low7(response) == expected_low7
        assert int(env.last_accepted_snapshot.inputs["dec"]["dec0"]) == optype
        assert int(response.snapshot.inputs["dec"]["dec0"]) == optype
    await env.finish()


@pytest.mark.scenario("S-REPLACE-LSRC2")
async def test_replace_lsrc2_gating_zero_extend_and_capture(fusion_decoder__env):
    """S-REPLACE-LSRC2: enabled gating, zero extension and captured source.

    Legal stimulus: reset released; mode19 is the src2WithMux-nonzero pattern,
    mode0 is a src2WithMux-zero pattern.  For mode19 use rd0==rs1_1 and
    rd0!=rs1_1 (rd0==rs2_1) pairs; accept mode19 and mode0 with disable=0 and
    disable=1.  Payload is held stable across the response.

    Independent expected (O-DOC-REPLACE, capture detail O-RTL-ENCODING
    inferred): lsrc2_valid == enabled & OR(lsrc2 subset); when src2WithMux is
    nonzero lsrc2_bits == {1'h0, captured 5-bit select}, else 6'h0.  The
    captured select is the second instruction rs2 field when rd0==rs1_1,
    otherwise its rs1 field, computed independently from the driven words.

    Completion: nonzero/zero and rd==rs1/unequal and disable=0/1 each at least
    once; lsrc2_valid and lsrc2_bits sampled; subset/capture detail inferred.
    """

    env = fusion_decoder__env
    _expect_transactions(env, 5)
    samples = (
        (MODE19_R1_WORDS, 0, 1, 6),
        (MODE19_R0_WORDS, 0, 1, 7),
        (MODE0_WORDS, 0, 1, 0),
        (MODE19_R1_WORDS, 1, 0, 6),
        (MODE0_WORDS, 1, 0, 0),
    )
    for words, disable, expected_valid, expected_bits in samples:
        response = await env.transaction(
            _pair(0, words, disable_fusion=disable)
        )
        assert response.out_valid == (1 if disable == 0 else 0)
        assert int(response.out["lsrc2_valid"]) == expected_valid
        assert int(response.out["lsrc2_bits"]) == expected_bits
        assert int(response.out["lsrc2_bits"]) >> 5 == 0
    await env.finish()


@pytest.mark.scenario("S-REPLACE-SRC2TYPE")
async def test_replace_src2type_not_gated_by_enabled(fusion_decoder__env):
    """S-REPLACE-SRC2TYPE: src2Type_valid is not ANDed with enabled.

    Legal stimulus: reset released; mode19 has a non-empty src2Type subset and
    mode24 has an empty subset.  Accept each with disable=0 and disable=1.

    Independent expected (O-DOC-REPLACE, subset detail O-RTL-ENCODING
    inferred): src2Type_valid equals the OR of the src2Type subset and is not
    gated by enabled.  It is paired with lsrc2_valid, which is gated by enabled,
    so a disable=1 mode19 acceptance shows src2Type_valid == 1 while
    lsrc2_valid == 0 (payload valid observed at out_valid=0; OPEN-PAYLOAD-QUAL
    remains open).

    Completion: subset-set/clear and disable=0/1 paired; src2Type_valid sampled
    and the gating difference against lsrc2_valid reconciled.
    """

    env = fusion_decoder__env
    _expect_transactions(env, 4)
    samples = (
        (MODE19_R1_WORDS, 0, 1, 1, 1),
        (MODE24_WORDS, 0, 1, 0, 0),
        (MODE19_R1_WORDS, 1, 0, 1, 0),
        (MODE24_WORDS, 1, 0, 0, 0),
    )
    for words, disable, out_valid, src2type_valid, lsrc2_valid in samples:
        response = await env.transaction(
            _pair(0, words, disable_fusion=disable)
        )
        assert response.out_valid == out_valid
        assert int(response.out["src2Type_valid"]) == src2type_valid
        assert int(response.out["lsrc2_valid"]) == lsrc2_valid
    await env.finish()


@pytest.mark.scenario("S-REPLACE-IMM")
async def test_replace_imm_26_27_and_other_modes(fusion_decoder__env):
    """S-REPLACE-IMM: selImm/imm valid and captured replaceVec for 26/27.

    Legal stimulus: reset released, disableFusion=0; accept mode26, mode27 and
    a non-26/27 mode0 pair.  Both driven instruction words are recorded at the
    acceptance edge so replaceVec can be computed independently.

    Independent expected (O-DOC-REPLACE; capture correspondence
    O-RTL-ENCODING inferred): for 26/27, selImm_valid == imm_valid == 1,
    selImm_bits == 4'hE and imm_bits equals the captured replaceVec
    (26 -> replaceVec_0_2, 27 -> replaceVec_1_2); for non-26/27 all of
    selImm_valid/selImm_bits/imm_valid/imm_bits are 0.

    Completion: 26, 27 and non-26/27 each at least once; selImm/imm valid and
    selImm_bits independently checked; imm compared bit-for-bit with the
    independently computed capture, keeping the inferred capture scope marked.
    """

    env = fusion_decoder__env
    _expect_transactions(env, 3)
    mode26 = await env.transaction(_pair(0, MODE26_WORDS))
    assert mode26.out_valid == 1
    assert int(mode26.out["selImm_valid"]) == 1
    assert int(mode26.out["imm_valid"]) == 1
    assert int(mode26.out["selImm_bits"]) == 0xE
    assert int(mode26.out["imm_bits"]) == _replace_vec(*MODE26_WORDS)

    mode27 = await env.transaction(_pair(0, MODE27_WORDS))
    assert mode27.out_valid == 1
    assert int(mode27.out["selImm_valid"]) == 1
    assert int(mode27.out["imm_valid"]) == 1
    assert int(mode27.out["selImm_bits"]) == 0xE
    assert int(mode27.out["imm_bits"]) == _replace_vec(*MODE27_WORDS)

    other = await env.transaction(_pair(0, MODE0_WORDS))
    assert other.out_valid == 1
    assert int(other.out["selImm_valid"]) == 0
    assert int(other.out["imm_valid"]) == 0
    assert int(other.out["selImm_bits"]) == 0
    assert int(other.out["imm_bits"]) == 0
    await env.finish()


@pytest.mark.scenario("S-RS2")
async def test_rs2_source_three_way_mutual_exclusion(fusion_decoder__env):
    """S-RS2: Rs1/Rs2/Zero source flags, complement and mutual exclusion.

    Legal stimulus: reset released, disableFusion=0; mode19 with r=0 gives the
    Rs1 source, mode19 with r=1 gives the Rs2 source, and mode0 gives the Zero
    source.  A mode24 pair provides a no-source control.  r is the latched
    predicate rd0==rs1_1 computed independently from the driven words.

    Independent expected (O-DOC-RS2): at most one of rs2FromRs1/rs2FromRs2/
    rs2FromZero is 1.  Rs1 and Rs2 are complements driven by r; Zero comes from
    fusionVec_0..3.  Under the inferred pattern set the Zero-source modes
    0..3 all require rd0==rs1_1, so Zero is only reachable with r=1; that
    reachability limit is recorded in the verification specification.

    Completion: Rs1, Rs2 and Zero each at least once; every sample checks at
    most one source flag; out_valid=0 residual scope remains out of scope
    (S-RS2-QUAL deferred).
    """

    env = fusion_decoder__env
    _expect_transactions(env, 4)
    samples = (
        (MODE19_R0_WORDS, (1, 0, 0), False),
        (MODE19_R1_WORDS, (0, 1, 0), True),
        (MODE0_WORDS, (0, 0, 1), True),
        (MODE24_WORDS, (0, 0, 0), True),
    )
    for words, expected_flags, expected_r in samples:
        response = await env.transaction(_pair(0, words))
        assert response.out_valid == 1
        assert _rs2_flags(response.info) == expected_flags
        assert sum(expected_flags) <= 1
        assert _r_predicate(words) is expected_r
    await env.finish()


@pytest.mark.scenario("S-DISABLE")
async def test_disable_latches_at_acceptance_and_gates_new_pair(fusion_decoder__env):
    """S-DISABLE: disableFusion is latched at acceptance, not applied live.

    Legal stimulus: reset released; first accept a matching mode0 pair at pair0
    with disableFusion=0 and observe its valid output.  Then set
    config.disableFusion=1 and accept a new matching mode0 pair at pair2 with
    ready=1.

    Independent expected (O-DOC-DISABLE): the old pair keeps enabled=1 and its
    clear/out_valid, lsrc2_valid and rs2src values; the new pair latches
    enabled=0 so clear/out_valid == 0, lsrc2_valid == 0 and rs2src three flags
    == 0.  Payload independent valids may remain nonzero while out_valid == 0
    (OPEN-PAYLOAD-QUAL stays open and is not asserted as pass).

    Completion: one disable=0 -> disable=1 transition; old-pair hold and
    new-pair gating each observed at least once.
    """

    env = fusion_decoder__env
    _expect_transactions(env, 2)
    old = await env.transaction(_pair(0, MODE0_WORDS))
    assert old.clear_slot == 1
    assert old.out_valid == 1
    old_out = dict(old.out)
    old_info = dict(old.info)

    new = await env.transaction(_pair(2, MODE0_WORDS, disable_fusion=1))
    assert new.clear_slot == 0
    assert new.out_valid == 0
    snapshot = new.snapshot
    _assert_vectors(snapshot, 0x01)
    assert int(snapshot.outputs["clear"]["clear1"]) == 1
    assert int(snapshot.out(0)["valid"]) == 1
    assert dict(snapshot.out(0)) == old_out
    assert dict(snapshot.info(0)) == old_info
    assert int(snapshot.outputs["clear"]["clear3"]) == 0
    assert int(snapshot.out(2)["valid"]) == 0
    assert int(snapshot.out(2)["lsrc2_valid"]) == 0
    assert _rs2_flags(snapshot.info(2)) == (0, 0, 0)
    await env.finish()


# ---------------------------------------------------------------------------
# S-DETECT-CATEGORY completion: all 28 representative fusionVec modes.
#
# The per-mode instruction words below are derived from the per-predicate field
# constants in FusionDecoder.sv 981-1130.  That encoding is RTL-inferred
# (OPEN-PATTERN-ENCODING / O-RTL-ENCODING); there is no independent 28-mode
# encoding table, so the mode identity itself is not an independent oracle.
# What is independently checked for every accepted representative pair is the
# confirmed response obligation: clear.slot(i+1) == 1, fused.sloti out_valid
# == 1, out_valid == clear.slot(i+1), the documented fuType bit-19 rule, the
# documented 26/27 selImm/imm rule and the rs2 three-way mutual exclusion.
# Representative slots rotate by mode % 7 so the completion obligation records
# every pair slot at least once.
# ---------------------------------------------------------------------------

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


def _expected_low7_for_mode(mode, optype):
    """Confirmed low-7 mapping where the specification supplies it."""

    if mode == 24:
        return _expected_mode24_25(optype, 0)
    if mode == 25:
        return _expected_mode24_25(optype, 1)
    if mode == 26:
        return 0x23
    if mode == 27:
        return 0x13
    if mode == 0:
        return 0x20
    return None


@pytest.mark.scenario("S-DETECT-CATEGORY")
@pytest.mark.parametrize("mode", tuple(range(28)))
async def test_detect_category_each_representative_mode(fusion_decoder__env, mode):
    """S-DETECT-CATEGORY: every representative mode is accepted and observed.

    Legal stimulus: reset released, disableFusion=0; one RTL-inferred
    representative legal pair for mode 0..27, rotated across pair slots by
    mode % 7, accepted on its valid&ready edge.

    Independent expected (O-DOC-DETECT/O-DOC-CLEAR/O-DOC-REPLACE): the accepted
    pair must produce clear.slot(i+1)=1 and fused.sloti out_valid=1 with
    out_valid == clear.slot(i+1); fuType_valid follows fusionVec_19 (only
    mode19); selImm/imm are set only for 26/27; the 24/25 fuOpType low-7 bits
    follow dec.optypei[3:1] and 26/27 use the documented constants.  The
    per-predicate encoding remains inferred (OPEN-PATTERN-ENCODING), so the
    mode index is not claimed as an independent encoding oracle.

    Completion: one acceptance for each of the 28 representative modes, with
    clear/out_valid, the documented replacement fields and the rs2 three-way
    mutual exclusion observed for each.
    """

    env = fusion_decoder__env
    slot = mode % 7
    words = MODE_WORDS_BY_INDEX[mode]
    dec_optype = 0x004

    _expect_transactions(env, 1)
    response = await env.transaction(
        _pair(slot, words, dec_optype=dec_optype)
    )

    assert env.last_accepted_snapshot.accepted_pairs() == (slot,)
    assert int(env.last_accepted_snapshot.inputs["dec"][f"dec{slot}"]) == dec_optype
    assert response.clear_slot == 1
    assert response.out_valid == 1
    assert response.valid_matches_clear
    assert int(response.snapshot.outputs["clear"][f"clear{slot + 1}"]) == 1
    assert int(response.snapshot.out(slot)["valid"]) == 1

    assert int(response.out["fuOpType_valid"]) == 1
    expected_low7 = _expected_low7_for_mode(mode, dec_optype)
    if expected_low7 is not None:
        assert _fuop_low7(response) == expected_low7
    else:
        # Constant identity for other ordinary modes is OPEN-REPLACE-CONST
        # inferred; only the documented high-5 zero extension is checked.
        _fuop_low7(response)

    # fuType_valid is fusionVec_19; only the mode19 representative sets it.
    assert int(response.out["fuType_valid"]) == (1 if mode == 19 else 0)

    # selImm/imm are documented as set only for modes 26/27.
    is_imm_mode = mode in (26, 27)
    assert int(response.out["selImm_valid"]) == (1 if is_imm_mode else 0)
    assert int(response.out["imm_valid"]) == (1 if is_imm_mode else 0)
    if is_imm_mode:
        assert int(response.out["selImm_bits"]) == 0xE
        assert int(response.out["imm_bits"]) == _replace_vec(*words)
    else:
        assert int(response.out["selImm_bits"]) == 0
        assert int(response.out["imm_bits"]) == 0

    flags = _rs2_flags(response.info)
    assert sum(flags) <= 1
    await env.finish()
