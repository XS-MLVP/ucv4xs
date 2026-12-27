"""Model, fixture and checker selftests for the accepted MSHRBuffer leaf.

The fixed histories and wrong-rule answers come from stage 10's root model.py.
Their behavior rules come from the same-source design and verification specs.
The separate synthetic comparator control is a bit-mask relation with literal
data. These checks provide fixture, model and comparator evidence.
"""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.mshr_buffer.checker import MSHRBufferChecker, ResponseMismatch
from suites.cache.l2.testbenches.mshr_buffer.env.transactions import (
    CycleRequest,
    FullWrite,
    MonitorSnapshot,
    Phase,
    ReadRequest,
    ResponseBasis,
)
from suites.cache.l2.testbenches.mshr_buffer.model import CHARACTERIZATION_VECTORS, ExpectedResponse


pytestmark = [pytest.mark.selftest, pytest.mark.modelcheck]


def _assert_fixed_response(checker, snapshot, result, vector):
    """Use the fixed bit domain and the checker for both model and wrong rule."""
    assert result.mask == vector.known_mask, (
        f"{vector.name} known-bit mask: "
        f"expected {vector.known_mask:#0130x}, got {result.mask:#0130x}"
    )
    if vector.known_mask:
        checker.compare_response(
            replace(snapshot, response=result.value),
            vector.expected_value,
            vector.known_mask,
        )


@pytest.mark.parametrize("vector", CHARACTERIZATION_VECTORS, ids=lambda vector: vector.name)
def test_fixed_characterization_history(mshr_buffer_reference_model, vector):
    """Replay the same immutable history against fixed answers and a wrong rule."""
    phase = Phase.EDGE_SETTLED
    for request in vector.history[:vector.probe_index]:
        prior_response = mshr_buffer_reference_model.response(request, phase)
        mshr_buffer_reference_model.commit(request, phase, prior_response)

    request = vector.history[vector.probe_index]
    result = mshr_buffer_reference_model.response(request, phase)
    assert result.basis is ResponseBasis.PRE_EDGE_SLOT
    probe = MonitorSnapshot(
        edge=vector.probe_index + 1,
        timestamp=vector.probe_index + 1,
        phase=phase,
        inputs=request,
        response=result.value,
    )
    checker = MSHRBufferChecker()
    _assert_fixed_response(checker, probe, result, vector)

    wrong_mask = vector.wrong_rule_mask
    if wrong_mask is None:
        wrong_mask = vector.known_mask
    wrong = ExpectedResponse(ResponseBasis.PRE_EDGE_SLOT, vector.wrong_rule_value, wrong_mask)
    mismatch = "io_resp_data_data" if wrong_mask == vector.known_mask else "known-bit mask"
    with pytest.raises(AssertionError, match=mismatch):
        _assert_fixed_response(checker, probe, wrong, vector)


@pytest.mark.parametrize("payload", [0xA7, 1 << 511], ids=["low_bit_pattern", "top_bit"])
def test_reference_model_state_isolation(mshr_buffer_reference_model, payload):
    """Each invocation checks startup, then leaves the same slot and response dirty."""
    phase = Phase.EDGE_SETTLED
    read = CycleRequest(read=ReadRequest(True, 3))
    idle = CycleRequest()

    assert mshr_buffer_reference_model.response(idle, phase) == ExpectedResponse(
        ResponseBasis.HELD_RESPONSE, 0, (1 << 512) - 1
    )
    unread = mshr_buffer_reference_model.response(read, phase)
    assert unread.basis is ResponseBasis.PRE_EDGE_SLOT
    assert unread.mask == 0

    write = CycleRequest(w1=FullWrite(True, 3, payload))
    mshr_buffer_reference_model.commit(write, phase, mshr_buffer_reference_model.response(write, phase))
    result = mshr_buffer_reference_model.response(read, phase)
    assert result == ExpectedResponse(ResponseBasis.PRE_EDGE_SLOT, payload, (1 << 512) - 1)
    mshr_buffer_reference_model.commit(read, phase, result)
    assert mshr_buffer_reference_model.response(idle, phase) == ExpectedResponse(
        ResponseBasis.HELD_RESPONSE, payload, (1 << 512) - 1
    )


def test_synthetic_comparator_known_and_unknown_bits():
    """Check the standalone compare relation with literal synthetic responses."""
    expected = (1 << 255) | 0x5A
    known_mask = (1 << 256) - 1
    snapshot = MonitorSnapshot(
        edge=1,
        timestamp=1,
        phase=Phase.EDGE_SETTLED,
        inputs=CycleRequest(read=ReadRequest(True, 6)),
        response=(1 << 255) | 0x5A,
    )
    checker = MSHRBufferChecker()
    checker.compare_response(snapshot, expected, known_mask)

    # Bit 256 is just outside this fixed comparison domain.
    unknown_flip = replace(snapshot, response=(1 << 256) | (1 << 255) | 0x5A)
    checker.compare_response(unknown_flip, expected, known_mask)

    # Bit 255 is the adjacent known bit. A mismatch must identify this sample.
    known_flip = replace(unknown_flip, response=(1 << 256) | 0x5A)
    with pytest.raises(ResponseMismatch, match="io_resp_data_data edge=1") as caught:
        checker.compare_response(known_flip, expected, known_mask)
    assert caught.value.snapshot is known_flip
    assert caught.value.expected == expected
    assert caught.value.known_mask == known_mask


def test_unwritten_response_has_no_comparison():
    """The checker records a synthetic read without crediting unknown bits."""
    request = CycleRequest(read=ReadRequest(True, 6))
    snapshot = MonitorSnapshot(
        edge=1,
        timestamp=1,
        phase=Phase.EDGE_SETTLED,
        inputs=request,
        response=(1 << 511) | 1,
    )
    checker = MSHRBufferChecker()
    observed = checker.check(snapshot, request)
    assert observed.response_sampled
    assert observed.basis is ResponseBasis.PRE_EDGE_SLOT
    assert (observed.known_mask, observed.compared_bits) == (0, 0)
    assert observed.expected is None
    assert observed.comparison_passed is None
    checker.finish()
