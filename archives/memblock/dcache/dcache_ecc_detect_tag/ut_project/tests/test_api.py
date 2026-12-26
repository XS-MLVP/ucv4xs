"""Basic transaction-API functional tests against the real DCacheEccDetect_160 DUT.

Every test drives the real native DUT only through the environment transaction
API (offer/receive/transact/finish). Each response asserts the first and only
contract response for the emitted evaluation, checks the same-evaluation
observation against the independent candidate SECDED oracle and the fixed
contract answers below, and settles all obligations with env.finish().

The candidate SECDED column convention is inferred (document_mode=derive,
documents={}); agreement proves conformance to the inferred specification, not
independent hardware correctness.
"""

from __future__ import annotations

import itertools

import pytest

from env.bundle import INPUT_PORT_NAMES, OUTPUT_PORT_NAMES, PORT_NAMES
from model import (
    DATA_COLUMNS,
    PARITY_COLUMNS,
    bit_parity,
    encode_data,
    predict_response,
    syndrome,
)
from transactions import (
    DATA_BITS,
    ENCODED_BITS,
    OVERALL_BIT,
    EccRequest,
    EccResponse,
)


def _assert_first_response(result, expected: EccResponse, *, tag: str) -> None:
    """Check the first contract response on the emitted evaluation's snapshot."""
    assert result.expected == expected, (
        f"{tag}: candidate oracle disagrees with fixed contract answer: "
        f"oracle={result.expected}, fixed={expected}"
    )
    assert result.actual == expected, (
        f"{tag}: expected={expected}, observed={result.actual}"
    )
    observation = result.observation
    assert observation.error_mask == expected.error_mask, (
        f"{tag}: io_errorMask expected={expected.error_mask:#x} "
        f"observed={observation.error_mask:#x}"
    )
    assert observation.correctable == expected.correctable, (
        f"{tag}: io_correctable expected={expected.correctable} "
        f"observed={observation.correctable}"
    )
    assert observation.uncorrectable == expected.uncorrectable, (
        f"{tag}: io_uncorrectable expected={expected.uncorrectable} "
        f"observed={observation.uncorrectable}"
    )
    assert observation.valid == result.request.valid, (
        f"{tag}: observed io_valid={observation.valid} != driven {result.request.valid}"
    )
    assert observation.encoded == result.request.encoded, (
        f"{tag}: observed io_encoded={observation.encoded:#x} "
        f"!= driven {result.request.encoded:#x}"
    )


@pytest.mark.api
@pytest.mark.scenario("S-VALID-GATE")
async def test_api_valid_gate_zeroes_all_outputs_for_every_class(env):
    """S-VALID-GATE: io_valid=0 gates all three outputs to zero."""
    codeword = encode_data(0x123456789)
    vectors = [
        ("no_error", 0),
        ("data_single", 1 << 5),
        ("parity_single", 1 << (DATA_BITS + 0)),
        ("overall_single", 1 << OVERALL_BIT),
        ("double", (1 << 3) | (1 << 10)),
        (
            "undetected_multi",
            (1 << (DATA_BITS + 0)) | (1 << (DATA_BITS + 1)) | (1 << 0) | (1 << OVERALL_BIT),
        ),
        (
            "miscorrect_multi",
            (1 << (DATA_BITS + 0)) | (1 << (DATA_BITS + 1)) | (1 << 1),
        ),
    ]
    zero = EccResponse(0, 0, 0)
    for name, error in vectors:
        request = EccRequest(valid=0, encoded=codeword ^ error, error_vector=error)
        evaluation = await env.offer(request)
        result = await env.receive(evaluation)
        assert result.observation.tick == evaluation.evaluation_event.tick, name
        _assert_first_response(result, zero, tag=f"valid=0 {name}")

    # 0 -> 1 -> 0 round trip on the same encoded word.
    data_error = 1 << 7
    codeword_with_error = codeword ^ data_error
    enabled = await env.transact(
        EccRequest(valid=1, encoded=codeword_with_error, error_vector=data_error)
    )
    _assert_first_response(
        enabled, EccResponse(1 << 7, 1, 0), tag="valid=0->1 round trip"
    )
    gated_again = await env.transact(
        EccRequest(valid=0, encoded=codeword_with_error, error_vector=data_error)
    )
    _assert_first_response(gated_again, zero, tag="valid=1->0 round trip")

    total = len(vectors) + 2
    counts = await env.finish()
    assert counts == {
        "offered": total,
        "accepted": total,
        "observed": total,
        "checked": total,
        "pending": 0,
    }


@pytest.mark.api
@pytest.mark.scenario("S-NOERR")
async def test_api_offer_receive_first_same_tick_response_and_finish(env):
    """Offer accepts, receive returns the first same-tick response, finish settles."""
    codeword = encode_data(0xA5A5A5A5A)
    request = EccRequest(valid=1, encoded=codeword, error_vector=0)
    evaluation = await env.offer(request)

    # Acceptance returned from offer; response is still outstanding.
    assert evaluation.request is request
    assert env.counts() == {
        "offered": 1,
        "accepted": 1,
        "observed": 0,
        "checked": 0,
        "pending": 1,
    }

    result = await env.receive(evaluation)
    assert result.sequence == evaluation.sequence
    assert result.observation.tick == evaluation.evaluation_event.tick
    _assert_first_response(result, EccResponse(0, 0, 0), tag="S-NOERR first response")
    assert env.counts() == {
        "offered": 1,
        "accepted": 1,
        "observed": 1,
        "checked": 1,
        "pending": 0,
    }

    counts = await env.finish()
    assert counts == {
        "offered": 1,
        "accepted": 1,
        "observed": 1,
        "checked": 1,
        "pending": 0,
    }


@pytest.mark.api
@pytest.mark.scenario("S-NOERR")
async def test_api_no_error_codewords_return_zero(env):
    """S-NOERR: candidate no-error codewords produce all-zero outputs."""
    patterns = [
        0x000000000,
        0x000000001,
        0xFFFFFFFFF,
        0xA5A5A5A5A,
        0x123456789,
    ]
    for data in patterns:
        codeword = encode_data(data)
        # Independent encoder invariant: P=0 and S=0 for a no-error codeword.
        assert bit_parity(codeword) == 0, f"data={data:#x}"
        assert syndrome(codeword) == 0, f"data={data:#x}"
        request = EccRequest(valid=1, encoded=codeword, error_vector=0)
        evaluation = await env.offer(request)
        result = await env.receive(evaluation)
        assert result.observation.tick == evaluation.evaluation_event.tick
        _assert_first_response(
            result, EccResponse(0, 0, 0), tag=f"no_error data={data:#x}"
        )

    counts = await env.finish()
    assert counts == {
        "offered": len(patterns),
        "accepted": len(patterns),
        "observed": len(patterns),
        "checked": len(patterns),
        "pending": 0,
    }


@pytest.mark.api
@pytest.mark.scenario("S-SBE-DATA")
async def test_api_single_bit_data_errors_report_one_hot_mask(env):
    """S-SBE-DATA: every data bit i=0..35 yields correctable and mask 1<<i."""
    codeword = encode_data(0x13579BDF0)
    for bit in range(DATA_BITS):
        error = 1 << bit
        request = EccRequest(
            valid=1, encoded=codeword ^ error, error_vector=error
        )
        evaluation = await env.offer(request)
        result = await env.receive(evaluation)
        _assert_first_response(
            result,
            EccResponse(1 << bit, 1, 0),
            tag=f"data single error bit={bit}",
        )
    counts = await env.finish()
    assert counts == {
        "offered": DATA_BITS,
        "accepted": DATA_BITS,
        "observed": DATA_BITS,
        "checked": DATA_BITS,
        "pending": 0,
    }


@pytest.mark.api
@pytest.mark.scenario("S-SBE-PARITY")
async def test_api_single_bit_parity_errors_clear_mask(env):
    """S-SBE-PARITY: encoded[36..41] single errors are correctable with mask 0."""
    codeword = encode_data(0x0F0F0F0F0)
    for offset in range(len(PARITY_COLUMNS)):
        bit = DATA_BITS + offset
        error = 1 << bit
        request = EccRequest(
            valid=1, encoded=codeword ^ error, error_vector=error
        )
        evaluation = await env.offer(request)
        result = await env.receive(evaluation)
        _assert_first_response(
            result, EccResponse(0, 1, 0), tag=f"parity single error bit={bit}"
        )
        assert result.observation.error_mask == 0
    counts = await env.finish()
    assert counts["offered"] == len(PARITY_COLUMNS)
    assert counts["pending"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-SBE-OVERALL")
async def test_api_overall_parity_error_clears_mask(env):
    """S-SBE-OVERALL: encoded[42] single error is correctable with mask 0."""
    codeword = encode_data(0x2468ACE01)
    error = 1 << OVERALL_BIT
    request = EccRequest(valid=1, encoded=codeword ^ error, error_vector=error)
    evaluation = await env.offer(request)
    result = await env.receive(evaluation)
    _assert_first_response(
        result, EccResponse(0, 1, 0), tag="overall parity single error"
    )
    counts = await env.finish()
    assert counts == {
        "offered": 1,
        "accepted": 1,
        "observed": 1,
        "checked": 1,
        "pending": 0,
    }


@pytest.mark.api
@pytest.mark.scenario("S-DBE")
async def test_api_all_double_bit_error_pairs_are_uncorrectable(env):
    """S-DBE: all 43 choose 2 double-bit error pairs are uncorrectable, mask 0."""
    codeword = encode_data(0x0BADF00D5)
    expected = EccResponse(0, 0, 1)
    executed = 0
    for first, second in itertools.combinations(range(ENCODED_BITS), 2):
        error = (1 << first) | (1 << second)
        # Independent algebraic invariant: two distinct columns imply P=0, S!=0.
        assert bit_parity(codeword ^ error) == 0
        assert syndrome(codeword ^ error) != 0
        request = EccRequest(
            valid=1, encoded=codeword ^ error, error_vector=error
        )
        evaluation = await env.offer(request)
        result = await env.receive(evaluation)
        _assert_first_response(
            result, expected, tag=f"double error ({first},{second})"
        )
        executed += 1
    assert executed == ENCODED_BITS * (ENCODED_BITS - 1) // 2 == 903
    counts = await env.finish()
    assert counts == {
        "offered": 903,
        "accepted": 903,
        "observed": 903,
        "checked": 903,
        "pending": 0,
    }


@pytest.mark.api
@pytest.mark.scenario("S-UNDETECTED")
async def test_api_undetected_even_multibit_errors_match_no_error(env):
    """S-UNDETECTED boundary: controlled P=0,S=0 multi-bit errors look error-free."""
    codeword = encode_data(0x15555AAAA)
    vectors = [
        # columns 1 ^ 2 ^ 3 ^ 0 = 0, four flips => P=0
        (1 << (DATA_BITS + 0)) | (1 << (DATA_BITS + 1)) | (1 << 0) | (1 << OVERALL_BIT),
        # columns col(0) ^ col(1) ^ col(2) ^ 0 = 3 ^ 5 ^ 6 = 0, four flips => P=0
        (1 << 0) | (1 << 1) | (1 << 2) | (1 << OVERALL_BIT),
    ]
    for index, error in enumerate(vectors):
        encoded = codeword ^ error
        assert error.bit_count() == 4, index
        assert bit_parity(encoded) == 0, index
        assert syndrome(encoded) == 0, index
        request = EccRequest(valid=1, encoded=encoded, error_vector=error)
        evaluation = await env.offer(request)
        result = await env.receive(evaluation)
        _assert_first_response(
            result, EccResponse(0, 0, 0), tag=f"undetected multi-bit vector {index}"
        )
    counts = await env.finish()
    assert counts["offered"] == len(vectors)
    assert counts["pending"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-MISCORRECT")
async def test_api_odd_multibit_miscorrection_boundaries(env):
    """S-MISCORRECT boundary: controlled P=1 multi-bit errors follow map(S)."""
    codeword = encode_data(0x0C0FFEE11)
    # (tag, flipped bit positions, expected syndrome class, fixed answer)
    vectors = [
        (
            "syndrome_data_column",
            (DATA_BITS + 0, DATA_BITS + 1, 1),       # cols 1^2^5 = 6 -> data bit 2
            EccResponse(1 << 2, 1, 0),
        ),
        (
            "syndrome_parity_column",
            (DATA_BITS + 1, 0, 1),                    # cols 2^3^5 = 4 -> parity column
            EccResponse(0, 1, 0),
        ),
        (
            "syndrome_zero",
            (DATA_BITS + 0, DATA_BITS + 1, 0),        # cols 1^2^3 = 0
            EccResponse(0, 1, 0),
        ),
        (
            "syndrome_out_of_range",
            (DATA_BITS + 0, DATA_BITS + 1, 33),       # cols 1^2^40 = 43
            EccResponse(0, 1, 0),
        ),
    ]
    for tag, bits, expected in vectors:
        error = 0
        for bit in bits:
            error |= 1 << bit
        encoded = codeword ^ error
        assert error.bit_count() == 3, tag
        assert bit_parity(encoded) == 1, tag
        s = syndrome(encoded)
        if tag == "syndrome_data_column":
            assert s == DATA_COLUMNS[2] == 6, s
        elif tag == "syndrome_parity_column":
            assert s in PARITY_COLUMNS, s
        elif tag == "syndrome_zero":
            assert s == 0, s
        else:
            assert 43 <= s <= 63, s
        request = EccRequest(valid=1, encoded=encoded, error_vector=error)
        evaluation = await env.offer(request)
        result = await env.receive(evaluation)
        _assert_first_response(
            result, expected, tag=f"miscorrect {tag} (S={s})"
        )
    counts = await env.finish()
    assert counts["offered"] == len(vectors)
    assert counts["pending"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-MASK-MAP")
async def test_api_mask_map_and_clearing_rules_over_all_data_bits(env):
    """S-MASK-MAP: full 36-bit mask mapping for data columns and clearing rules."""
    codeword = encode_data(0x3A5A5A5A5)
    union_mask = 0

    # 36 data columns: exact one-hot one per bit, all other 35 bits zero.
    for bit in range(DATA_BITS):
        error = 1 << bit
        request = EccRequest(valid=1, encoded=codeword ^ error, error_vector=error)
        result = await env.transact(request)
        expected = EccResponse(1 << bit, 1, 0)
        _assert_first_response(result, expected, tag=f"mask data bit {bit}")
        union_mask |= result.observation.error_mask
    assert union_mask == (1 << DATA_BITS) - 1

    # 6 parity columns and overall parity column: mask must stay zero.
    for bit in list(range(DATA_BITS, OVERALL_BIT + 1)):
        error = 1 << bit
        request = EccRequest(valid=1, encoded=codeword ^ error, error_vector=error)
        result = await env.transact(request)
        _assert_first_response(result, EccResponse(0, 1, 0), tag=f"mask parity bit {bit}")

    # Non-correctable double error: mask stays zero.
    double_error = (1 << 4) | (1 << 17)
    result = await env.transact(
        EccRequest(valid=1, encoded=codeword ^ double_error, error_vector=double_error)
    )
    _assert_first_response(result, EccResponse(0, 0, 1), tag="mask double error")

    # Correctable P=1 multi-bit with S=0 and S in 43..63: mask stays zero.
    for tag, bits in [
        ("mask_syndrome_zero", (DATA_BITS + 0, DATA_BITS + 1, 0)),
        ("mask_syndrome_high", (DATA_BITS + 0, DATA_BITS + 1, 33)),
    ]:
        error = 0
        for bit in bits:
            error |= 1 << bit
        result = await env.transact(
            EccRequest(valid=1, encoded=codeword ^ error, error_vector=error)
        )
        _assert_first_response(result, EccResponse(0, 1, 0), tag=tag)

    total = DATA_BITS + 7 + 1 + 2
    counts = await env.finish()
    assert counts == {
        "offered": total,
        "accepted": total,
        "observed": total,
        "checked": total,
        "pending": 0,
    }


@pytest.mark.api
@pytest.mark.scenario("S-COMB-STATELESS")
async def test_api_comb_stateless_repeated_and_switching_inputs(env):
    """S-COMB-STATELESS: outputs depend only on current inputs, no state/ports."""
    # Port audit: exact five combinational ports, no clock/reset/ready.
    assert env.port_audit_ok is True
    assert set(INPUT_PORT_NAMES) == {"io_valid", "io_encoded"}
    assert set(OUTPUT_PORT_NAMES) == {
        "io_errorMask",
        "io_correctable",
        "io_uncorrectable",
    }
    assert set(PORT_NAMES) == set(env.bundle.keys())

    codeword = encode_data(0x2468ACE02)
    data_error = 1 << 9
    double_error = (1 << 2) | (1 << 6)
    high_multi_error = (1 << (DATA_BITS + 0)) | (1 << (DATA_BITS + 1)) | (1 << 33)
    encoded_words = [
        codeword,
        codeword ^ data_error,
        codeword ^ double_error,
        codeword ^ high_multi_error,
        codeword,
        codeword ^ data_error,
        codeword ^ double_error,
        codeword ^ high_multi_error,
        codeword,
    ]
    seen = {}
    for index, encoded in enumerate(encoded_words):
        error_vector = encoded ^ codeword
        request = EccRequest(valid=1, encoded=encoded, error_vector=error_vector)
        result = await env.transact(request)
        expected = predict_response(1, encoded)
        _assert_first_response(result, expected, tag=f"stateless step {index}")
        response = result.actual
        if encoded in seen:
            assert response == seen[encoded], (
                f"repeat evaluation for encoded={encoded:#x} differs: "
                f"first={seen[encoded]}, now={response}"
            )
        else:
            seen[encoded] = response

    # Complete 7x7 behavior-class transition walk: every previous/current class
    # pair (no_error, sbe_data, sbe_parity, sbe_overall, dbe_uncorrectable,
    # multi_undetected, multi_miscorrect) is driven in a legal input sequence
    # with fixed contract answers and the candidate oracle, so any
    # cross-evaluation state residue would show up on the repeated inputs.
    class_vectors = [
        (0, EccResponse(0, 0, 0)),
        (1 << 9, EccResponse(1 << 9, 1, 0)),
        (1 << (DATA_BITS + 0), EccResponse(0, 1, 0)),
        (1 << OVERALL_BIT, EccResponse(0, 1, 0)),
        ((1 << 2) | (1 << 6), EccResponse(0, 0, 1)),
        (
            (1 << (DATA_BITS + 0))
            | (1 << (DATA_BITS + 1))
            | (1 << 0)
            | (1 << OVERALL_BIT),
            EccResponse(0, 0, 0),
        ),
        (
            (1 << (DATA_BITS + 0)) | (1 << (DATA_BITS + 1)) | (1 << 1),
            EccResponse(1 << 2, 1, 0),
        ),
    ]
    # Emit every ordered (previous, current) behavior-class pair consecutively so
    # each of the 49 possible class transitions is actually observed.
    transition_classes = []
    for previous in range(len(class_vectors)):
        for current in range(len(class_vectors)):
            transition_classes.append(previous)
            transition_classes.append(current)
    for index, class_id in enumerate(transition_classes):
        error_vector, fixed_expected = class_vectors[class_id]
        encoded = codeword ^ error_vector
        request = EccRequest(valid=1, encoded=encoded, error_vector=error_vector)
        result = await env.transact(request)
        _assert_first_response(
            result,
            fixed_expected,
            tag=f"transition step {index} class {class_id}",
        )

    total = len(encoded_words) + len(transition_classes)
    counts = await env.finish()
    assert counts == {
        "offered": total,
        "accepted": total,
        "observed": total,
        "checked": total,
        "pending": 0,
    }
