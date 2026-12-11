"""Directed characterization of width-legal synthetic RXRSP leaf inputs.

The preissued witnesses and single-field histories follow the equivalence
classes in docs/spec/verification/rxrsp.md. The five protocol and integration
requirements in the design spec remain OPEN. These histories establish no
CHI producer admission or downstream transaction completion.
"""

import os
import asyncio
from dataclasses import replace
from itertools import product
from random import Random

import pytest

from suites.cache.l2.testbenches.rxrsp.transactions import RxrspRequest, RxrspResponse


# Fixed A/B witnesses from the verification spec. The response constants are
# candidate leaf answers. Each scenario changes only its named axes.
_A = RxrspRequest(
    valid=1, src_id=0x415, txn_id=0x9C3, opcode=0x10,
    resp_err=1, resp=4, db_id=0xA69, pcrd_type=8, trace_tag=0,
)
_A_EXPECTED = RxrspResponse(
    valid=1, mshr_id=0xC3, chi_opcode=0x10, src_id=0x415,
    db_id=0xA69, resp=4, pcrd_type=8, resp_err=1, trace_tag=0,
)
_B = RxrspRequest(
    valid=1, src_id=0x26A, txn_id=0x16E, opcode=0x0F,
    resp_err=2, resp=1, db_id=0x356, pcrd_type=7, trace_tag=1,
)
_B_EXPECTED = RxrspResponse(
    valid=1, mshr_id=0x6E, chi_opcode=0x0F, src_id=0x26A,
    db_id=0x356, resp=1, pcrd_type=7, resp_err=2, trace_tag=1,
)


async def _check_history(env, vectors):
    """Freeze all answers before execution and settle every driven position."""
    vectors = tuple(vectors)
    responses = []
    first_observations = {}
    async with asyncio.timeout(5):
        for position, (request, expected) in enumerate(vectors, start=1):
            response = await env.transact(request, expected=expected)
            assert response == expected, f"stable response at position {position}"
            first = first_observations.setdefault(request, response)
            assert response == first, f"repeat response at position {position}"
            responses.append(response)

    ledger = env.finish()
    count = len(vectors)
    assert ledger.planned == ledger.driven == ledger.observed == ledger.settled == count + 1
    assert ledger.sampled == ledger.response_checks == count
    assert ledger.response_failures == 0
    return tuple(responses)


def _field_history(field, values):
    """Apply the prescribed same-field relation around the fixed A witness."""
    return tuple(
        (
            replace(_A, valid=valid, **{field: value}),
            replace(_A_EXPECTED, valid=valid, **{field: value}),
        )
        for valid, value in product((0, 1), values)
    )


@pytest.mark.api
@pytest.mark.scenario("RXRSP-S-TXNID-VIEW")
async def test_txnid_view_boundaries_and_high_bit_histories(rxrsp_env):
    """Check I1's fixed answers and I2's high-bit equivalence at both levels."""
    low_byte_cases = (
        (0x000, 0x00), (0x001, 0x01), (0x07F, 0x7F), (0x080, 0x80),
        (0x0FF, 0xFF), (0x100, 0x00), (0xFFF, 0xFF),
        (0x002, 0x02), (0x004, 0x04), (0x008, 0x08), (0x010, 0x10),
        (0x020, 0x20), (0x040, 0x40),
    )
    boundaries = [
        (
            replace(_A, valid=valid, txn_id=txn_id),
            replace(_A_EXPECTED, valid=valid, mshr_id=mshr_id),
        )
        for valid, (txn_id, mshr_id) in product((0, 1), low_byte_cases)
    ]
    high_bit_history = (0x05A, 0x15A, 0x05A, 0x25A, 0x05A, 0x45A, 0x05A, 0x85A, 0x05A)
    aliases = [
        (
            replace(_A, valid=valid, txn_id=txn_id),
            replace(_A_EXPECTED, valid=valid, mshr_id=0x5A),
        )
        for valid, txn_id in product((0, 1), high_bit_history)
    ]

    responses = await _check_history(rxrsp_env, (*boundaries, *aliases))

    start = len(boundaries)
    for offset in (start, start + len(high_bit_history)):
        same_view = responses[offset:offset + len(high_bit_history)]
        assert all(response == same_view[0] for response in same_view)


@pytest.mark.api
@pytest.mark.scenario("RXRSP-S-OPCODE-WIDTH")
async def test_opcode_width_patterns_and_boundary_history(rxrsp_env):
    """Check every five-bit pattern and distinguish 0x10 from 0x70."""
    opcodes = (*range(32), 0x0F, 0x10, 0x1F, 0x0F)
    vectors = [
        (
            replace(_A, valid=valid, opcode=opcode),
            replace(_A_EXPECTED, valid=valid, chi_opcode=opcode),
        )
        for valid, opcode in product((0, 1), opcodes)
    ]

    responses = await _check_history(rxrsp_env, vectors)

    for (request, _), response in zip(vectors, responses, strict=True):
        assert (response.chi_opcode & 0x1F) == request.opcode
        assert (response.chi_opcode >> 5) == 0


@pytest.mark.api
@pytest.mark.scenario("RXRSP-S-SRCID-BITS")
async def test_srcid_width_and_field_isolation(rxrsp_env):
    """Vary only SrcID against fixed, distinct TxnID and DBID backgrounds."""
    values = (0, 0x7FF, *(1 << bit for bit in range(11)), 0x415, 0x3FF, 0x400, 0x3FF)
    await _check_history(rxrsp_env, _field_history("src_id", values))


@pytest.mark.api
@pytest.mark.scenario("RXRSP-S-DBID-BITS")
async def test_dbid_width_and_field_isolation(rxrsp_env):
    """Vary only DBID against fixed, distinct TxnID and SrcID backgrounds."""
    values = (0, 0xFFF, *(1 << bit for bit in range(12)), 0xA69, 0x7FF, 0x800, 0x7FF)
    await _check_history(rxrsp_env, _field_history("db_id", values))


@pytest.mark.api
@pytest.mark.scenario("RXRSP-S-RESP-BITS")
async def test_resp_values_and_resp_error_pairing(rxrsp_env):
    """Enumerate Resp and change one field at a time across the paired values."""
    pairs = ((4, 1), (1, 1), (1, 2), (4, 2), (4, 1))
    vectors = [
        (
            replace(_A, valid=valid, resp=resp, resp_err=resp_err),
            replace(_A_EXPECTED, valid=valid, resp=resp, resp_err=resp_err),
        )
        for valid, (resp, resp_err) in product(
            (0, 1), (*((resp, 1) for resp in range(8)), *pairs)
        )
    ]
    await _check_history(rxrsp_env, vectors)


@pytest.mark.api
@pytest.mark.scenario("RXRSP-S-PCRDTYPE-BITS")
async def test_pcrdtype_values_and_return_history(rxrsp_env):
    """Check all four-bit values and recovery of 7 after high-bit changes."""
    await _check_history(rxrsp_env, _field_history("pcrd_type", (*range(16), 7, 8, 15, 7)))


@pytest.mark.api
@pytest.mark.scenario("RXRSP-S-RESPERR-BITS")
async def test_resperr_values_and_field_isolation(rxrsp_env):
    """Change RespErr at fixed Resp, then Resp at fixed RespErr."""
    pairs = ((4, 0), (4, 1), (4, 2), (4, 3), (4, 1), (4, 2), (4, 1), (1, 1), (4, 1))
    vectors = [
        (
            replace(_A, valid=valid, resp=resp, resp_err=resp_err),
            replace(_A_EXPECTED, valid=valid, resp=resp, resp_err=resp_err),
        )
        for valid, (resp, resp_err) in product((0, 1), pairs)
    ]
    await _check_history(rxrsp_env, vectors)


@pytest.mark.api
@pytest.mark.scenario("RXRSP-S-TRACETAG-BIT")
async def test_tracetag_valid_cross_and_return(rxrsp_env):
    """Follow the one-bit-at-a-time cross, including both opposite pairs."""
    cross = ((0, 0), (0, 1), (1, 1), (1, 0), (0, 0))
    vectors = [
        (
            replace(_A, valid=valid, trace_tag=trace_tag),
            replace(_A_EXPECTED, valid=valid, trace_tag=trace_tag),
        )
        for valid, trace_tag in cross
    ]
    await _check_history(rxrsp_env, vectors)


@pytest.mark.api
@pytest.mark.scenario("RXRSP-S-VALID-LEVEL")
async def test_valid_low_rails_and_mixed_history(rxrsp_env):
    """Check H3's mixed sequence and H2's all-zero/all-one contrast."""
    # The two invalid witnesses are fixed in native-coverage-boundary-reference.md.
    low = RxrspRequest(
        valid=0, src_id=0, txn_id=0, opcode=0, resp_err=0,
        resp=0, db_id=0, pcrd_type=0, trace_tag=0,
    )
    low_expected = RxrspResponse(
        valid=0, mshr_id=0, chi_opcode=0, src_id=0,
        db_id=0, resp=0, pcrd_type=0, resp_err=0, trace_tag=0,
    )
    high = RxrspRequest(
        valid=0, src_id=0x7FF, txn_id=0xFFF, opcode=0x1F, resp_err=3,
        resp=7, db_id=0xFFF, pcrd_type=0xF, trace_tag=1,
    )
    high_expected = RxrspResponse(
        valid=0, mshr_id=0xFF, chi_opcode=0x1F, src_id=0x7FF,
        db_id=0xFFF, resp=7, pcrd_type=0xF, resp_err=3, trace_tag=1,
    )
    await _check_history(rxrsp_env, (
        (replace(_B, valid=0), replace(_B_EXPECTED, valid=0)),
        (_B, _B_EXPECTED),
        (_A, _A_EXPECTED),
        (replace(_A, valid=0), replace(_A_EXPECTED, valid=0)),
        (low, low_expected),
        (high, high_expected),
        (low, low_expected),
    ))


_WITNESSES = ((_A, _A_EXPECTED), (_B, _B_EXPECTED))


def _mixed_witness(opcode_side, credit_side, tag_side, id_side, status_side):
    """Combine only the preissued A/B components named by this contrast."""
    opcode, opcode_answer = _WITNESSES[opcode_side]
    credit, credit_answer = _WITNESSES[credit_side]
    tag, tag_answer = _WITNESSES[tag_side]
    source, source_answer = _WITNESSES[id_side]
    db, db_answer = _WITNESSES[1 - id_side]
    status, status_answer = _WITNESSES[status_side]
    error, error_answer = _WITNESSES[1 - status_side]
    return (
        replace(
            _A, opcode=opcode.opcode, pcrd_type=credit.pcrd_type,
            trace_tag=tag.trace_tag, src_id=source.src_id, db_id=db.db_id,
            resp=status.resp, resp_err=error.resp_err,
        ),
        replace(
            _A_EXPECTED, chi_opcode=opcode_answer.chi_opcode,
            pcrd_type=credit_answer.pcrd_type, trace_tag=tag_answer.trace_tag,
            src_id=source_answer.src_id, db_id=db_answer.db_id,
            resp=status_answer.resp, resp_err=error_answer.resp_err,
        ),
    )


@pytest.mark.random
@pytest.mark.scenario(
    "RXRSP-S-VALID-LEVEL", "RXRSP-S-OPCODE-WIDTH",
    "RXRSP-S-SRCID-BITS", "RXRSP-S-DBID-BITS", "RXRSP-S-RESP-BITS",
    "RXRSP-S-PCRDTYPE-BITS", "RXRSP-S-RESPERR-BITS", "RXRSP-S-TRACETAG-BIT",
)
async def test_random_mixed_witness_histories(rxrsp_env, request):
    """Check mixed field sources and stable updates at both valid levels."""
    seed = int(os.environ.get("UCV_SEED", "1"))
    rng = Random(seed)
    choices = []
    for opcode, credit, tag in product((0, 1), repeat=3):
        ids = rng.randrange(2)
        status = rng.randrange(2)
        choices.extend(((opcode, credit, tag, ids, status),
                        (opcode, credit, tag, 1 - ids, 1 - status)))
    rng.shuffle(choices)
    backgrounds = tuple(_mixed_witness(*choice) for choice in choices)

    # Reverse at the valid edge to keep every data field fixed across it.
    valid_low = tuple(
        (replace(stimulus, valid=0), replace(expected, valid=0))
        for stimulus, expected in backgrounds
    )
    vectors = (*valid_low, *reversed(backgrounds), valid_low[0])
    print(f"RXRSP mixed witness seed={seed}; A/B selectors={choices!r}")
    await _check_history(rxrsp_env, vectors)


@pytest.mark.random
@pytest.mark.scenario("RXRSP-S-TXNID-VIEW")
async def test_random_txnid_high_and_low_histories(rxrsp_env, request):
    """Check two distinct views across high nibbles with multiple bits set."""
    seed = int(os.environ.get("UCV_SEED", "1"))
    rng = Random(seed)
    # Low-byte answers come from I1 and the fixed A/B witnesses.
    view_pairs = ((0x01, 0x80), (0x7F, 0xFF), (0xC3, 0x6E))
    high_nibbles = (0x3, 0x5, 0x6, 0x9, 0xA, 0xC)
    vectors = []
    groups = []
    for valid, (first_view, second_view) in product((0, 1), view_pairs):
        first_high, second_high = rng.sample(high_nibbles, k=2)
        background = rng.randrange(2)
        stimulus, expected = _WITNESSES[background]
        groups.append((valid, first_view, second_view, first_high, second_high, background))
        for view, high in (
            (first_view, first_high), (first_view, second_high),
            (second_view, second_high), (second_view, first_high),
            (first_view, first_high),
        ):
            txn_id = (high << 8) | view
            vectors.append((
                replace(stimulus, valid=valid, txn_id=txn_id),
                replace(expected, valid=valid, mshr_id=view),
            ))

    print(f"RXRSP TxnID witness seed={seed}; groups={groups!r}")
    await _check_history(rxrsp_env, vectors)
