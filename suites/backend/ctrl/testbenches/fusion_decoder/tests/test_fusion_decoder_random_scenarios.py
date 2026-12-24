"""Constrained-random real-DUT scenarios for FusionDecoder.

Every case drives only the public transaction API and derives its expected value
from the reviewed specification plus the independently decoded driven words, not
from DUT output.  The Python stimulus generator is seeded from the same
``toffee_ut_seed`` option that the root fixture passes to the native DUT
constructor, so a requested seed reproduces both the stimulus and the native
argv.

Traceability:

- S-REPLACE-FUOPTYPE: random 12-bit ``dec.optype`` space for the confirmed 24/25
  mapping and high-5 zero extension.
- S-ACCEPT / S-CAPTURE / S-CLEAR-OVERLAP / S-CLEAR-NONOVERLAP / S-EMPTY /
  S-WAIT / S-DISABLE / S-RS2: random accept/wait history over the seven pairs,
  with an independent clear-chain oracle derived from the latched history.
- S-RESET: random pre-history followed by asynchronous reset and rebuild.
- S-DETECT-CATEGORY: random mode x pair-slot placement for the 28 documented
  representative encodings.

The per-predicate 28-mode encoding remains inferred (OPEN-PATTERN-ENCODING); the
catalog words are legal representatives already exercised by the directed
scenario tests, and the compared rules are the confirmed clear/replace/hint/
disable/rs2 contracts.
"""

import random

import pytest

from suites.backend.ctrl.testbenches.fusion_decoder.transactions import InstructionPair, decode_instruction


MODE0_WORDS = (0x02001293, 0x0202D293)
MODE19_R0_WORDS = (0x07F07293, 0x025382BB)
MODE19_R1_WORDS = (0x07F07293, 0x026282BB)
MODE24_WORDS = (0x00004293, 0x0012F293)
MODE25_WORDS = (0x00004293, 0x0802C2BB)
MODE26_WORDS = (0xABCDE2B7, 0x12328293)
MODE27_WORDS = (0x111112B7, 0x4562829B)
NONMATCH_WORDS = (0x00100093, 0x00200113)

MODE_WORDS_BY_INDEX = (
    (0x02001293, 0x0202D293),
    (0x03001293, 0x0302D293),
    (0x0100129B, 0x0102D29B),
    (0x0100129B, 0x4102D29B),
    (0x00101293, 0x006282B3),
    (0x00201293, 0x006282B3),
    (0x00301293, 0x006282B3),
    (0x02001293, 0x01F2D293),
    (0x02001293, 0x01E2D293),
    (0x02001293, 0x01D2D293),
    (0x00805293, 0x0FF2F293),
    (0x00401293, 0x006282B3),
    (0x01D05293, 0x006282B3),
    (0x01E05293, 0x006282B3),
    (0x01F05293, 0x006282B3),
    (0x02005293, 0x006282B3),
    (0x00107293, 0x006282B3),
    (0x00107293, 0x006282BB),
    (0xF0007293, 0x0062E2B3),
    (0x07F07293, 0x026282BB),
    (0x0000029B, 0x0FF2F293),
    (0x0000029B, 0x0012F293),
    (0x0000029B, 0x0802C2BB),
    (0x0000029B, 0x60529293),
    (0x00004293, 0x0012F293),
    (0x00004293, 0x0802C2BB),
    (0xABCDE2B7, 0x12328293),
    (0x111112B7, 0x4562829B),
)

HISTORY_CATALOG = (
    (0, MODE0_WORDS, (0, 0, 1)),
    (1, MODE_WORDS_BY_INDEX[1], None),
    (2, MODE_WORDS_BY_INDEX[2], None),
    (3, MODE_WORDS_BY_INDEX[3], None),
    (19, MODE19_R0_WORDS, (1, 0, 0)),
    (19, MODE19_R1_WORDS, (0, 1, 0)),
    (26, MODE26_WORDS, None),
    (27, MODE27_WORDS, None),
)


def _rng(request, salt):
    seed = int(request.config.getoption("toffee_ut_seed"))
    return random.Random(seed * 1000003 + salt)


def _pair(pair, words, *, ready=1, dec_optype=0, disable_fusion=0):
    return InstructionPair(
        pair=pair,
        first_word=words[0],
        second_word=words[1],
        ready=ready,
        dec_optype=dec_optype,
        disable_fusion=disable_fusion,
    )


def _replace_vec(first_word, second_word):
    return (((first_word >> 12) & 0xFFFFF) << 12) | ((second_word >> 20) & 0xFFF)


def _flags(info):
    return (
        int(info["rs2FromRs1"]),
        int(info["rs2FromRs2"]),
        int(info["rs2FromZero"]),
    )


def _hint(words):
    return (
        decode_instruction(words[0]).rd != 0
        and decode_instruction(words[1]).rd != 0
    )


def _expected_clear_vector(state):
    clears = [0] * 7
    previous = 0
    for pair in range(7):
        entry = state[pair]
        if entry is None:
            clears[pair] = 0
        else:
            matched = 1 if entry["match"] else 0
            hint = 1 if entry["hint"] else 0
            enabled = 1 if entry["enabled"] else 0
            if pair == 0:
                clears[pair] = matched & hint & enabled
            else:
                clears[pair] = (1 - previous) & matched & hint & enabled
        previous = clears[pair]
    value = 0
    for pair, clear in enumerate(clears):
        value |= clear << pair
    return value


def _expected_payload(entry):
    words = entry["words"]
    mode = entry["mode"]
    dec = entry["dec"]
    is_imm = mode in (26, 27)
    expected = {
        "fuType_valid": 1 if mode == 19 else 0,
        "selImm_valid": 1 if is_imm else 0,
        "imm_valid": 1 if is_imm else 0,
        "selImm_bits": 0xE if is_imm else 0,
        "imm_bits": _replace_vec(*words) if is_imm else 0,
        "low7": None,
    }
    if mode == 24:
        expected["low7"] = 0x60 | (((dec >> 1) & 0x7) << 1)
    elif mode == 25:
        expected["low7"] = 0x60 | (((dec >> 1) & 0x7) << 1) | 1
    elif mode == 26:
        expected["low7"] = 0x23
    elif mode == 27:
        expected["low7"] = 0x13
    return expected


def _check_payloads(snapshot, state):
    for pair, entry in enumerate(state):
        if entry is None:
            continue
        out = snapshot.out(pair)
        info = snapshot.info(pair)
        clear = int(snapshot.outputs["clear"][f"clear{pair + 1}"])
        flags = _flags(info)
        if not entry["match"]:
            assert int(out["valid"]) == 0
            assert int(out["fuOpType_valid"]) == 0
            assert int(out["fuType_valid"]) == 0
            assert int(out["lsrc2_valid"]) == 0
            assert int(out["src2Type_valid"]) == 0
            assert int(out["selImm_valid"]) == 0
            assert int(out["imm_valid"]) == 0
            assert int(out["fuOpType_bits"]) == 0
            assert int(out["lsrc2_bits"]) == 0
            assert int(out["selImm_bits"]) == 0
            assert int(out["imm_bits"]) == 0
            assert flags == (0, 0, 0)
            continue
        if not entry["enabled"]:
            assert int(out["valid"]) == 0
            assert flags == (0, 0, 0)
            continue
        if clear == 0:
            continue
        expected = _expected_payload(entry)
        assert int(out["valid"]) == 1
        assert int(out["fuOpType_valid"]) == 1
        assert int(out["fuOpType_bits"]) >> 7 == 0
        assert int(out["fuType_valid"]) == expected["fuType_valid"]
        assert int(out["selImm_valid"]) == expected["selImm_valid"]
        assert int(out["imm_valid"]) == expected["imm_valid"]
        assert int(out["selImm_bits"]) == expected["selImm_bits"]
        assert int(out["imm_bits"]) == expected["imm_bits"]
        if expected["low7"] is not None:
            assert int(out["fuOpType_bits"]) & 0x7F == expected["low7"]
        assert sum(flags) <= 1
        if entry["flags"] is not None:
            assert flags == entry["flags"]


@pytest.mark.random
@pytest.mark.scenario("S-REPLACE-FUOPTYPE")
async def test_random_fuoptype_24_25_dec_optype(fusion_decoder__env, request):
    """Random 12-bit ``dec.optype`` pairs for the confirmed 24/25 mapping.

    Legal stimulus: reset released, disableFusion=0; pair0 accepts a mode24 or
    mode25 representative pair with a random 12-bit ``dec.optype``.  A paired
    control keeps bits ``[3:1]`` fixed while changing the high bits and bit0.

    Independent expected (O-DOC-REPLACE): fuOpType_valid=1; the 12-bit result's
    high 5 bits are zero; the low 7 bits are
    ``{3'h6, dec.optype[3:1], 1'b0}`` for mode24 and the same with bit0=1 for
    mode25.  Input bits above [3:1] and bit0 do not participate in the mapping.

    Completion: random 24/25 samples with an explicit high-bit/bit0 control;
    every sample checks the low-7 mapping and high-5 zero extension.
    """

    env = fusion_decoder__env
    rng = _rng(request, 1)
    sample_pairs = 8
    accepted = sample_pairs * 2
    env.checker.expect_accepted(accepted)
    env.checker.expect_offered(accepted)
    env.checker.expect_transactions_accepted(accepted)
    env.checker.expect_completed(accepted)

    for _ in range(sample_pairs):
        mode = rng.choice((24, 25))
        words = MODE24_WORDS if mode == 24 else MODE25_WORDS
        bit0 = 0 if mode == 24 else 1
        optype_a = rng.randrange(1 << 12)
        high = rng.randrange(1 << 8)
        if high == (optype_a >> 4):
            high = (high + 1) & 0xFF
        optype_b = (optype_a & 0x0E) | (high << 4) | rng.randrange(2)
        for optype in (optype_a, optype_b):
            response = await env.transaction(_pair(0, words, dec_optype=optype))
            assert response.out_valid == 1
            assert int(response.out["fuOpType_valid"]) == 1
            bits = int(response.out["fuOpType_bits"])
            assert bits >> 7 == 0
            expected_low7 = 0x60 | (((optype >> 1) & 0x7) << 1) | bit0
            assert bits & 0x7F == expected_low7
            assert int(env.last_accepted_snapshot.inputs["dec"]["dec0"]) == optype
            assert int(response.snapshot.inputs["dec"]["dec0"]) == optype
    await env.finish()


@pytest.mark.random
@pytest.mark.scenario("S-ACCEPT")
@pytest.mark.scenario("S-CAPTURE")
@pytest.mark.scenario("S-CLEAR-OVERLAP")
@pytest.mark.scenario("S-CLEAR-NONOVERLAP")
@pytest.mark.scenario("S-EMPTY")
@pytest.mark.scenario("S-WAIT")
@pytest.mark.scenario("S-DISABLE")
@pytest.mark.scenario("S-RS2")
async def test_random_accept_history_clear_chain(fusion_decoder__env, request):
    """Random accept/wait history checked against an independent clear chain.

    Legal stimulus: reset released; a fixed prologue accepts mode0 at pair0,
    pair1 and pair2 so the overlap suppression and the non-overlapping
    simultaneous clear are both present.  Then a random sequence chooses a pair,
    accepts a catalog representative or a non-matching legal pair with a random
    disable level, or holds ``ready=0`` while changing payload and
    ``dec.optype``.

    Independent expected (O-DOC-CLEAR/O-DOC-DETECT/O-DOC-REPLACE/O-DOC-RS2):
    the latched per-pair history is updated only on an acceptance edge, then
    ``clear_1 = valid_0 & match_0 & notHint_0 & enabled_0`` and
    ``clear_{i+1} = valid_i & ~clear_i & match_i & notHint_i & enabled_i``;
    ``fused.sloti out_valid == clear_{i+1}``.  Consumed payloads follow the
    documented fuType bit-19 rule, 26/27 imm rule and rs2 source formula;
    non-matching accepted pairs produce all-zero replacement valids and rs2src;
    disabled pairs keep old state but gate clear/lsrc2/rs2 to zero.

    Completion: the prologue plus the random history produce at least one
    overlap suppression and one non-overlapping simultaneous clear; every
    observed cycle reconciles all seven clear/out_valid bits and the consumed
    payload/source fields against the independent history.
    """

    env = fusion_decoder__env
    rng = _rng(request, 2)
    state = [None] * 7
    accepted = 0
    overlap_suppressions = 0
    simultaneous_clears = 0

    async def one_cycle(pair, words, mode, flags, accept, dec=0, disable=0):
        nonlocal accepted, overlap_suppressions, simultaneous_clears
        if accept:
            response = await env.transaction(
                _pair(
                    pair,
                    words,
                    ready=1,
                    dec_optype=dec,
                    disable_fusion=disable,
                )
            )
            accepted += 1
            assert env.last_accepted_snapshot.accepted_pairs() == (pair,)
            state[pair] = {
                "words": words,
                "mode": mode,
                "match": mode is not None,
                "hint": _hint(words),
                "enabled": disable == 0,
                "dec": dec,
                "flags": flags,
            }
            acceptance_snapshot = env.last_accepted_snapshot
            result_snapshot = response.snapshot
        else:
            result_snapshot = await env.drive_pair(
                pair,
                words[0],
                words[1],
                ready=0,
                dec_optype=dec,
                disable_fusion=disable,
            )
            assert env.last_accepted_snapshot.accepted_pairs() == ()
            acceptance_snapshot = env.last_accepted_snapshot

        expected_clear = _expected_clear_vector(state)
        assert acceptance_snapshot.clear_vector() == expected_clear
        assert acceptance_snapshot.out_valid_vector() == expected_clear
        assert result_snapshot.clear_vector() == expected_clear
        assert result_snapshot.out_valid_vector() == expected_clear
        _check_payloads(result_snapshot, state)

        if bin(expected_clear).count("1") >= 2:
            simultaneous_clears += 1
        for earlier in range(1, 7):
            entry = state[earlier]
            if entry is None or not (
                entry["match"] and entry["hint"] and entry["enabled"]
            ):
                continue
            if ((expected_clear >> earlier) & 1) == 0 and (
                (expected_clear >> (earlier - 1)) & 1
            ) == 1:
                overlap_suppressions += 1
                break

    await one_cycle(0, MODE0_WORDS, 0, (0, 0, 1), True)
    await one_cycle(1, MODE0_WORDS, 0, (0, 0, 1), True)
    await one_cycle(2, MODE0_WORDS, 0, (0, 0, 1), True)
    assert overlap_suppressions >= 1
    assert simultaneous_clears >= 1

    for _ in range(30):
        pair = rng.randrange(7)
        if rng.random() < 0.6:
            if rng.random() < 0.75:
                mode, words, flags = rng.choice(HISTORY_CATALOG)
                await one_cycle(
                    pair,
                    words,
                    mode,
                    flags,
                    True,
                    dec=rng.randrange(1 << 12),
                    disable=1 if rng.random() < 0.25 else 0,
                )
            else:
                await one_cycle(
                    pair,
                    NONMATCH_WORDS,
                    None,
                    None,
                    True,
                    dec=rng.randrange(1 << 12),
                    disable=1 if rng.random() < 0.25 else 0,
                )
        else:
            choices = HISTORY_CATALOG + ((None, NONMATCH_WORDS, None),)
            _, words, _ = rng.choice(choices)
            await one_cycle(
                pair,
                words,
                None,
                None,
                False,
                dec=rng.randrange(1 << 12),
                disable=rng.randrange(2),
            )

    assert overlap_suppressions >= 1
    assert simultaneous_clears >= 1
    env.checker.expect_accepted(accepted)
    env.checker.expect_offered(accepted)
    env.checker.expect_transactions_accepted(accepted)
    env.checker.expect_completed(accepted)
    await env.finish()


@pytest.mark.random
@pytest.mark.scenario("S-RESET")
async def test_random_reset_recovery(fusion_decoder__env, request):
    """Random pre-history, asynchronous reset, and rebuild.

    Legal stimulus: reset released; a random number of single-pair acceptances
    with random catalog/non-matching payloads and random disable levels build a
    latched history.  Then ``control.reset`` is raised asynchronously and
    released; after release the outputs are zero.  A random pair slot accepts a
    matching mode0 pair and rebuilds clear/out_valid.

    Independent expected (O-DOC-RESET): reset clears ``instrPairValid`` so all
    clear.slot1..7 and fused.slot0..6 out_valid are zero during reset and after
    release; the first legal acceptance after release rebuilds clear at
    slot(i+1) and out_valid at slot i.  Payload residual remains
    OPEN-RESET-INIT and is not used as a pass criterion.

    Completion: each iteration builds a pre-reset history, observes reset
    high/release and zero outputs, then rebuilds from a random slot.
    """

    env = fusion_decoder__env
    rng = _rng(request, 3)
    accepted = 0
    iterations = 4
    for _ in range(iterations):
        for _ in range(rng.randrange(1, 4)):
            pair = rng.randrange(7)
            mode, words, _ = rng.choice(HISTORY_CATALOG)
            await env.transaction(
                _pair(
                    pair,
                    words,
                    ready=1,
                    dec_optype=rng.randrange(1 << 12),
                    disable_fusion=rng.randrange(2),
                )
            )
            accepted += 1

        released = await env.reset()
        assert released.clear_vector() == 0
        assert released.out_valid_vector() == 0
        for slot in range(7):
            assert int(released.out(slot)["valid"]) == 0

        idle = await env.idle(1)
        assert idle.clear_vector() == 0
        assert idle.out_valid_vector() == 0

        rebuild_slot = rng.randrange(7)
        rebuild = await env.transaction(_pair(rebuild_slot, MODE0_WORDS))
        accepted += 1
        assert rebuild.clear_slot == 1
        assert rebuild.out_valid == 1
        assert rebuild.valid_matches_clear
        assert int(rebuild.snapshot.outputs["clear"][f"clear{rebuild_slot + 1}"]) == 1
        assert int(rebuild.snapshot.out(rebuild_slot)["valid"]) == 1

    env.checker.expect_accepted(accepted)
    env.checker.expect_offered(accepted)
    env.checker.expect_transactions_accepted(accepted)
    env.checker.expect_completed(accepted)
    await env.finish()


@pytest.mark.random
@pytest.mark.scenario("S-DETECT-CATEGORY")
async def test_random_detect_category_mode_slot(fusion_decoder__env, request):
    """Random mode x pair-slot placement for the 28 representative encodings.

    Legal stimulus: reset released; for each sample a random representative mode
    0..27 is placed at a random pair slot 0..6 with a random 12-bit
    ``dec.optype`` for modes 24/25.  The pair is accepted on its valid&ready
    edge.  Reset is applied before each sample so the accepted pair is the only
    latched pair and no earlier clear can suppress it.

    Independent expected (O-DOC-DETECT/O-DOC-CLEAR/O-DOC-REPLACE): after the
    acceptance, clear.slot(slot+1)=1 and fused.sloti out_valid=1 with
    out_valid == clear; fuOpType_valid=1 and the high 5 bits are zero;
    fuType_valid follows fusionVec_19 (only mode19); selImm/imm are set only for
    26/27 with selImm_bits=0xE and imm equal to the independently computed
    replaceVec; 24/25 low-7 bits follow dec.optype[3:1] and 26/27 use the
    documented constants.  The per-predicate encoding remains inferred.

    Completion: random mode/slot samples, each with a real acceptance, clear/
    out_valid observation and the documented replacement-field comparison.
    """

    env = fusion_decoder__env
    rng = _rng(request, 4)
    samples = 20
    env.checker.expect_accepted(samples)
    env.checker.expect_offered(samples)
    env.checker.expect_transactions_accepted(samples)
    env.checker.expect_completed(samples)

    for _ in range(samples):
        mode = rng.randrange(28)
        slot = rng.randrange(7)
        words = MODE_WORDS_BY_INDEX[mode]
        dec = rng.randrange(1 << 12) if mode in (24, 25) else 0

        released = await env.reset()
        assert released.clear_vector() == 0
        assert released.out_valid_vector() == 0

        response = await env.transaction(
            _pair(slot, words, dec_optype=dec)
        )
        assert env.last_accepted_snapshot.accepted_pairs() == (slot,)
        assert response.clear_slot == 1
        assert response.out_valid == 1
        assert response.valid_matches_clear
        assert int(response.snapshot.outputs["clear"][f"clear{slot + 1}"]) == 1
        assert int(response.snapshot.out(slot)["valid"]) == 1

        assert int(response.out["fuOpType_valid"]) == 1
        assert int(response.out["fuOpType_bits"]) >> 7 == 0
        assert int(response.out["fuType_valid"]) == (1 if mode == 19 else 0)

        is_imm = mode in (26, 27)
        assert int(response.out["selImm_valid"]) == (1 if is_imm else 0)
        assert int(response.out["imm_valid"]) == (1 if is_imm else 0)
        if is_imm:
            assert int(response.out["selImm_bits"]) == 0xE
            assert int(response.out["imm_bits"]) == _replace_vec(*words)
        else:
            assert int(response.out["selImm_bits"]) == 0
            assert int(response.out["imm_bits"]) == 0

        if mode in (24, 25):
            bit0 = 0 if mode == 24 else 1
            expected_low7 = 0x60 | (((dec >> 1) & 0x7) << 1) | bit0
            assert int(response.out["fuOpType_bits"]) & 0x7F == expected_low7
        elif mode == 26:
            assert int(response.out["fuOpType_bits"]) & 0x7F == 0x23
        elif mode == 27:
            assert int(response.out["fuOpType_bits"]) & 0x7F == 0x13

        flags = _flags(response.info)
        assert sum(flags) <= 1

    await env.finish()
