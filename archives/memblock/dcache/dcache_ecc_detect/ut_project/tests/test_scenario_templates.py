"""Implemented per-scenario tests for DCacheEccDetect active scenarios.

This module replaces the explicit-failing stage-13 templates for the five
remaining active scenarios of ``docs/spec/verification/DCacheEccDetect.md``:

* S-SEC-DATA-BIT (R-SEC-DATA-MASK, C-SEC-DATA-MASK)
* S-SEC-PARITY-BIT (R-SEC-PARITY-MASK, C-SEC-PARITY-MASK)
* S-DED-ALL-PAIRS (R-DED, C-DED)
* S-CLASS-MUTEX (R-CLASS-MUTEX, C-CLASS-MUTEX)
* S-COMB-HISTORY (R-COMB-NOCLK, C-COMB-NOCLK)

All tests drive the real native DUT only through ``env.apply`` and the basic
transaction API (emit/accept/respond/complete/finish).  Stimuli are legal
SECDED codewords produced by the independent software encoder
(``model.encode_codeword``) with the documented single/double bit flips, or
declared irregular words for the mutex invariant scenario only.  Expected
values are derived independently from ``model.SECDEDModel.decode`` on the
request vector only (never from DUT internals or actual outputs); every full
comparison checks all three exported output fields.  Each test records its
completion evidence (covered bit bitmap / unique pair set / sample counts)
and settles all transactions via ``env.finish()``.
"""

import pytest

from model import SECDEDModel, encode_codeword, flip_bits
from transactions import (
    NO_SINGLE_ERROR,
    STIM_DATA_SINGLE,
    STIM_DOUBLE,
    STIM_IRREGULAR,
    STIM_NO_ERROR,
    STIM_PARITY_SINGLE,
    ExpectedResult,
)

# Selected 16-bit data values paired with the single/double error positions.
DATA_VALUES = (0x0000, 0xFFFF, 0xAAAA, 0x5555, 0x1234, 0x00FF)
ALL_OUTPUT_FIELDS = ("error_mask", "correctable", "uncorrectable")


@pytest.mark.scenario("S-SEC-DATA-BIT")
async def test_sec_data_bit_single_error_mask(env):
    """S-SEC-DATA-BIT: every data-bit single error is correctable, one-hot mask.

    Legal stimulus: io_valid=1 with a legal codeword from the independent
    SECDED encoder, flipping exactly one data position e in 0..15 per
    transaction, covering all 16/16 data positions paired with selected data
    values.

    Independent expected: io_correctable=1, io_uncorrectable=0 and
    io_errorMask == 16'h0001 << e (one-hot, popcount 1), derived only from
    SECDEDModel.decode(request.encoded, request.valid) over the request vector.

    Completion: 16/16 data positions applied and compared field-by-field in a
    stable combinational window; the covered bit bitmap is recorded and all
    transactions settle via env.finish().
    """
    await env.reset()
    model = SECDEDModel()
    covered_bitmap = 0
    checks = 0
    for bit in range(16):
        for data in DATA_VALUES:
            codeword = encode_codeword(data)
            encoded = flip_bits(codeword, [bit])
            # Legal stimulus invariant: exactly one data bit flipped, rest same.
            assert encoded == (codeword ^ (1 << bit))
            assert (encoded & 0xFFFF) == ((data & 0xFFFF) ^ (1 << bit))
            # Independent expected from model on the request vector only.
            expected = model.decode(encoded, 1)
            assert expected == ExpectedResult(
                error_mask=1 << bit, correctable=1, uncorrectable=0
            )
            assert expected.error_mask.bit_count() == 1
            sample = await env.apply(
                encoded=encoded,
                valid=1,
                mode="full",
                stimulus_error_domain=STIM_DATA_SINGLE,
                single_error_bit=bit,
                label=f"data-bit-{bit}-data-{data:04x}",
                context={"data": data, "flipped_bit": bit},
            )
            assert sample.request.encoded == encoded
            assert sample.request.valid == 1
            assert sample.request.single_error_bit == bit
            assert sample.expected == expected
            assert sample.outcome.ok is True
            assert sample.outcome.compared_fields == ALL_OUTPUT_FIELDS
            assert sample.actual.error_mask == (1 << bit)
            assert sample.actual.correctable == 1
            assert sample.actual.uncorrectable == 0
            covered_bitmap |= 1 << bit
            checks += 1
    assert covered_bitmap == 0xFFFF
    assert checks == 16 * len(DATA_VALUES)
    summary = await env.finish()
    assert summary["evaluations"] == checks
    assert summary["full_checks"] == checks
    assert summary["mutex_checks"] == 0
    assert summary["open_observations"] == 0
    assert summary["emitted"] == summary["accepted"] == checks
    assert summary["responded"] == summary["completed"] == checks
    assert summary["outstanding"] == 0
    print(
        f"S-SEC-DATA-BIT: data positions=16/16 bitmap=0x{covered_bitmap:04x} "
        f"checks={checks}"
    )


@pytest.mark.scenario("S-SEC-PARITY-BIT")
async def test_sec_parity_bit_single_error_mask(env):
    """S-SEC-PARITY-BIT: every parity single error is correctable, mask 0.

    Legal stimulus: io_valid=1 with a legal codeword flipping exactly one of
    encoded bits 16..20 (five Hamming parity positions) or bit 21 (overall
    parity), covering all 6/6 positions while leaving the 16 data bits
    unchanged.

    Independent expected: io_correctable=1, io_uncorrectable=0 and
    io_errorMask == 16'h0000 for each position, derived independently from
    SECDEDModel.decode(request.encoded, request.valid).  Whether parity error
    position must be reported remains open (OBS-PARITY-MASK) and is not
    closed by the port shape.

    Completion: all 6/6 positions applied and compared field-by-field in a
    stable combinational window; counts recorded and all transactions settle
    via env.finish().
    """
    await env.reset()
    model = SECDEDModel()
    parity_positions = tuple(range(16, 22))
    assert len(parity_positions) == 6
    covered_bitmap = 0
    checks = 0
    for bit in parity_positions:
        for data in DATA_VALUES:
            codeword = encode_codeword(data)
            encoded = flip_bits(codeword, [bit])
            # Parity-only flip: the 16 data bits must remain unchanged.
            assert (encoded & 0xFFFF) == data
            expected = model.decode(encoded, 1)
            assert expected == ExpectedResult(
                error_mask=0x0000, correctable=1, uncorrectable=0
            )
            sample = await env.apply(
                encoded=encoded,
                valid=1,
                mode="full",
                stimulus_error_domain=STIM_PARITY_SINGLE,
                single_error_bit=bit,
                label=f"parity-bit-{bit}-data-{data:04x}",
                context={"data": data, "flipped_bit": bit},
            )
            assert sample.request.encoded == encoded
            assert sample.request.valid == 1
            assert sample.request.single_error_bit == bit
            assert sample.expected == expected
            assert sample.outcome.ok is True
            assert sample.outcome.compared_fields == ALL_OUTPUT_FIELDS
            assert sample.actual.error_mask == 0x0000
            assert sample.actual.correctable == 1
            assert sample.actual.uncorrectable == 0
            covered_bitmap |= 1 << bit
            checks += 1
    assert covered_bitmap == 0x3F0000
    assert checks == 6 * len(DATA_VALUES)
    summary = await env.finish()
    assert summary["evaluations"] == checks
    assert summary["full_checks"] == checks
    assert summary["mutex_checks"] == 0
    assert summary["open_observations"] == 0
    assert summary["emitted"] == summary["accepted"] == checks
    assert summary["responded"] == summary["completed"] == checks
    assert summary["outstanding"] == 0
    print(
        f"S-SEC-PARITY-BIT: parity positions=6/6 bitmap=0x{covered_bitmap:06x} "
        f"checks={checks}"
    )


@pytest.mark.scenario("S-DED-ALL-PAIRS")
async def test_ded_all_pairs(env):
    """S-DED-ALL-PAIRS: all C(22,2)=231 two-bit flips are uncorrectable.

    Legal stimulus: io_valid=1 with a legal codeword, flipping exactly two
    distinct encoded bits per transaction, enumerating all C(22,2)=231 bit
    pairs (including overall parity bit 21 and every data/parity combination).

    Independent expected: io_correctable=0, io_uncorrectable=1 and
    io_errorMask == 16'h0000 for each pair, derived independently from
    SECDEDModel.decode(request.encoded, request.valid) within the SECDED
    two-bit guarantee domain only.

    Completion: all 231/231 pairs applied, sampled and compared
    field-by-field with recorded pair uniqueness and counts (no omission, no
    duplicate); all transactions settle via env.finish().
    """
    await env.reset()
    model = SECDEDModel()
    pairs = [(a, b) for a in range(22) for b in range(a + 1, 22)]
    assert len(pairs) == 231
    expected_pairs = set(pairs)
    assert len(expected_pairs) == 231
    seen = set()
    checks = 0
    for index, (a, b) in enumerate(pairs):
        data = DATA_VALUES[index % len(DATA_VALUES)]
        codeword = encode_codeword(data)
        encoded = flip_bits(codeword, [a, b])
        assert encoded == (codeword ^ (1 << a) ^ (1 << b))
        expected = model.decode(encoded, 1)
        assert expected == ExpectedResult(
            error_mask=0x0000, correctable=0, uncorrectable=1
        )
        sample = await env.apply(
            encoded=encoded,
            valid=1,
            mode="full",
            stimulus_error_domain=STIM_DOUBLE,
            label=f"ded-{a}-{b}",
            context={"data": data, "pair": (a, b)},
        )
        assert sample.request.encoded == encoded
        assert sample.request.valid == 1
        assert sample.expected == expected
        assert sample.outcome.ok is True
        assert sample.outcome.compared_fields == ALL_OUTPUT_FIELDS
        assert sample.actual.error_mask == 0x0000
        assert sample.actual.correctable == 0
        assert sample.actual.uncorrectable == 1
        pair = (a, b)
        assert pair not in seen
        seen.add(pair)
        checks += 1
    assert seen == expected_pairs
    assert len(seen) == 231
    assert checks == 231
    summary = await env.finish()
    assert summary["evaluations"] == checks
    assert summary["full_checks"] == checks
    assert summary["mutex_checks"] == 0
    assert summary["open_observations"] == 0
    assert summary["emitted"] == summary["accepted"] == checks
    assert summary["responded"] == summary["completed"] == checks
    assert summary["outstanding"] == 0
    print(f"S-DED-ALL-PAIRS: unique pairs={len(seen)}/231 checks={checks}")


def _mutex_vectors():
    """Declared (encoded, stimulus_error_domain, single_error_bit) samples."""
    base = encode_codeword(0xA5A5)
    vectors = [
        (encode_codeword(0x0000), STIM_NO_ERROR, NO_SINGLE_ERROR),
        (encode_codeword(0xFFFF), STIM_NO_ERROR, NO_SINGLE_ERROR),
        (encode_codeword(0xAAAA), STIM_NO_ERROR, NO_SINGLE_ERROR),
        (encode_codeword(0x5555), STIM_NO_ERROR, NO_SINGLE_ERROR),
        (encode_codeword(0x1234), STIM_NO_ERROR, NO_SINGLE_ERROR),
    ]
    for bit in (0, 5, 9, 15):
        vectors.append((flip_bits(base, [bit]), STIM_DATA_SINGLE, bit))
    for bit in (16, 18, 20, 21):
        vectors.append((flip_bits(base, [bit]), STIM_PARITY_SINGLE, bit))
    for pair in ((0, 1), (0, 21), (16, 21), (7, 12)):
        vectors.append((flip_bits(base, pair), STIM_DOUBLE, NO_SINGLE_ERROR))
    irregular = [0x000000, 0x3FFFFF, 0x2AAAAA, 0x155555]
    state = 0x1BADB002
    for _ in range(8):
        state = (state * 1664525 + 1013904223) & 0xFFFFFFFF
        irregular.append((state >> 8) & 0x3FFFFF)
    for word in irregular:
        vectors.append((word, STIM_IRREGULAR, NO_SINGLE_ERROR))
    return vectors


@pytest.mark.scenario("S-CLASS-MUTEX")
async def test_class_mutex_invariant(env):
    """S-CLASS-MUTEX: correctable and uncorrectable are never both 1.

    Legal stimulus: io_valid covers both 0 and 1; io_encoded covers legal
    error-free codewords, representative data-bit and parity-bit single
    errors, representative double-bit errors, and arbitrary irregular 22-bit
    patterns (all zeros, all ones, directed/sampled pseudo-random words),
    each held stable for combinational propagation.

    Independent expected: for every sample, the interface invariant
    !(io_correctable && io_uncorrectable) holds; this check only judges
    mutual exclusion and does not replace classification/mask expectations.
    Compared with the checker mutex mode (mode="mutex").

    Completion: every selected (io_valid, io_encoded) combination sampled in
    a stable combinational window and checked against the invariant with
    recorded sample counts; all transactions settle via env.finish().
    """
    await env.reset()
    vectors = _mutex_vectors()
    checked_valid_levels = set()
    checked_domains = set()
    checks = 0
    for valid in (0, 1):
        for encoded, domain, bit in vectors:
            sample = await env.apply(
                encoded=encoded,
                valid=valid,
                mode="mutex",
                stimulus_error_domain=domain,
                single_error_bit=bit,
                label=f"mutex-valid-{valid}-enc-{encoded:06x}",
                context={"encoded": encoded, "valid": valid, "domain": domain},
            )
            assert sample.request.encoded == encoded
            assert sample.request.valid == valid
            assert sample.outcome.ok is True
            assert sample.outcome.compared_fields == ("correctable", "uncorrectable")
            assert sample.actual.correctable in (0, 1)
            assert sample.actual.uncorrectable in (0, 1)
            assert not (
                sample.actual.correctable == 1
                and sample.actual.uncorrectable == 1
            )
            checked_valid_levels.add(valid)
            checked_domains.add(domain)
            checks += 1
    assert checked_valid_levels == {0, 1}
    assert checked_domains == {
        STIM_NO_ERROR,
        STIM_DATA_SINGLE,
        STIM_PARITY_SINGLE,
        STIM_DOUBLE,
        STIM_IRREGULAR,
    }
    assert checks == 2 * len(vectors)
    summary = await env.finish()
    assert summary["evaluations"] == checks
    assert summary["mutex_checks"] == checks
    assert summary["full_checks"] == 0
    assert summary["open_observations"] == 0
    assert summary["emitted"] == summary["accepted"] == checks
    assert summary["responded"] == summary["completed"] == checks
    assert summary["outstanding"] == 0
    print(
        f"S-CLASS-MUTEX: valid_levels={sorted(checked_valid_levels)} "
        f"vectors={len(vectors)} checks={checks}"
    )


@pytest.mark.scenario("S-COMB-HISTORY")
async def test_comb_history_consistency(env):
    """S-COMB-HISTORY: same input at different history points yields same output.

    Legal stimulus: no clock, reset, handshake or backpressure sequence;
    issue the input history A->B->A->C->A changing io_valid/io_encoded, where
    A is a legal error-free codeword, B is a single-error word and C is a
    double-error word, holding each point stable for combinational
    propagation.

    Independent expected: all A occurrences (same (io_valid, io_encoded) at
    different history positions) must produce bitwise-identical
    io_errorMask, io_correctable and io_uncorrectable; output depends only on
    the current input.  This checks the combinational relation property only,
    not timing convergence, latency or register behavior.

    Completion: all stable points of one A->B->A->C->A history are sampled
    and compared for equal repeated-input outputs; the repeat-consistency
    result is recorded and all transactions settle via env.finish().
    """
    await env.reset()
    model = SECDEDModel()
    a_word = encode_codeword(0x5A5A)
    b_word = flip_bits(a_word, [7])
    c_word = flip_bits(a_word, [2, 19])
    history = (
        ("A", a_word, 0, STIM_NO_ERROR, NO_SINGLE_ERROR),
        ("B", b_word, 1, STIM_DATA_SINGLE, 7),
        ("A", a_word, 2, STIM_NO_ERROR, NO_SINGLE_ERROR),
        ("C", c_word, 3, STIM_DOUBLE, NO_SINGLE_ERROR),
        ("A", a_word, 4, STIM_NO_ERROR, NO_SINGLE_ERROR),
    )
    a_outputs = {}
    for label, encoded, phase, domain, bit in history:
        expected = model.decode(encoded, 1)
        sample = await env.apply(
            encoded=encoded,
            valid=1,
            mode="full",
            stimulus_error_domain=domain,
            single_error_bit=bit,
            history_phase=phase,
            label=f"history-{phase}-{label}",
            context={"history_label": label, "history_phase": phase},
        )
        assert sample.request.encoded == encoded
        assert sample.request.valid == 1
        assert sample.request.history_phase == phase
        assert sample.expected == expected
        assert sample.outcome.ok is True
        assert sample.outcome.compared_fields == ALL_OUTPUT_FIELDS
        assert sample.actual.error_mask == expected.error_mask
        assert sample.actual.correctable == expected.correctable
        assert sample.actual.uncorrectable == expected.uncorrectable
        if label == "A":
            a_outputs[phase] = (
                sample.actual.error_mask,
                sample.actual.correctable,
                sample.actual.uncorrectable,
            )
    assert sorted(a_outputs) == [0, 2, 4]
    a_values = list(a_outputs.values())
    assert len(a_values) == 3
    assert len(set(a_values)) == 1, (
        f"repeated A inputs produced different outputs: {a_outputs}"
    )
    assert a_values[0] == (0x0000, 0, 0)
    assert len(history) == 5
    summary = await env.finish()
    assert summary["evaluations"] == 5
    assert summary["full_checks"] == 5
    assert summary["mutex_checks"] == 0
    assert summary["open_observations"] == 0
    assert summary["emitted"] == summary["accepted"] == 5
    assert summary["responded"] == summary["completed"] == 5
    assert summary["outstanding"] == 0
    print(
        f"S-COMB-HISTORY: points={len(history)} A_phases={sorted(a_outputs)} "
        f"repeat_consistent={len(set(a_values)) == 1} A_output={a_values[0]}"
    )
