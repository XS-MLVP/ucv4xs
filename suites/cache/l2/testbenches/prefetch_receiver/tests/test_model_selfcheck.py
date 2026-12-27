"""Check the two-state leaf characterization for public-292ba8ef6 / DefaultConfig.

Fixed answers in model.py trace to the supplied RTL2Spec P-VALID, P-ADDRESS
and P-SOURCE (lines 90–136) and the design spec's CK-COVER-CONCURRENT
windows. Neither the answers nor the paired input changes use the function
under test. Product authority, parent behavior and four-state rules stay OPEN.
"""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.prefetch_receiver.model import (
    ADDRESS_BOUNDARY_WINDOWS,
    CONCURRENT_WINDOWS,
    QUALIFICATION_WINDOWS,
    SOURCE_WINDOWS,
)
from suites.cache.l2.testbenches.prefetch_receiver.transactions import WindowOutputs


pytestmark = [pytest.mark.selftest, pytest.mark.modelcheck]
_PAYLOAD_FIELDS = ("tag", "set_index", "source")


def _check_fields(context, actual, expected):
    for field in WindowOutputs._fields:
        assert getattr(actual, field) == getattr(expected, field), f"{context}: {field}"


def _reject_field(expected, field, wrong_value):
    """Pass a fixed error variant through the same field checks."""
    wrong_output = expected._replace(**{field: wrong_value})
    with pytest.raises(AssertionError, match=f"^negative control: {field}"):
        _check_fields("negative control", wrong_output, expected)


def test_qualification_four_cells(prefetch_receiver_reference_model):
    baseline = QUALIFICATION_WINDOWS[0][0]
    for (request, expected), controls in zip(
        QUALIFICATION_WINDOWS, ((0, 0), (0, 1), (1, 0), (1, 1)), strict=True
    ):
        assert request == replace(baseline, enable=controls[0], recv_valid=controls[1])
        _check_fields(f"controls {controls}", prefetch_receiver_reference_model(request), expected)

    # In 01, ingress-only and OR would qualify. In 10, enable-only would qualify.
    _reject_field(QUALIFICATION_WINDOWS[1][1], "valid", 1)
    _reject_field(QUALIFICATION_WINDOWS[2][1], "valid", 1)
    # Constant-low gating would miss the 11 window.
    _reject_field(QUALIFICATION_WINDOWS[3][1], "valid", 0)


@pytest.mark.parametrize(
    'bits,windows,wrong_fields',
    [
        ((5, 6), ADDRESS_BOUNDARY_WINDOWS[:2], (("set_index", 1), ("set_index", 0))),
        ((15, 16), ADDRESS_BOUNDARY_WINDOWS[2:4], (("set_index", 0), ("tag", 0))),
        ((47, 48), ADDRESS_BOUNDARY_WINDOWS[4:6], (("tag", 0), ("tag", 0x80000000))),
    ],
    ids=("bits-5-6", "bits-15-16", "bits-47-48"),
)
def test_address_boundary_pairs(prefetch_receiver_reference_model, bits, windows, wrong_fields):
    baseline = windows[0][0]
    for bit, (request, expected), (field, wrong_value) in zip(
        bits, windows, wrong_fields, strict=True
    ):
        assert request == replace(baseline, address=1 << bit)
        _check_fields(f"address bit {bit}", prefetch_receiver_reference_model(request), expected)
        _reject_field(expected, field, wrong_value)


def test_address_full_width_and_ignored_bits(prefetch_receiver_reference_model):
    full, expected = ADDRESS_BOUNDARY_WINDOWS[-1]
    _check_fields("64-bit all-ones address", prefetch_receiver_reference_model(full), expected)
    _reject_field(expected, "tag", 0x7FFFFFFF)
    _reject_field(expected, "set_index", 0x1FF)
    for bit in (5, 48):
        toggled = replace(full, address=full.address ^ (1 << bit))
        _check_fields(f"full-width address with bit {bit} toggled",
                      prefetch_receiver_reference_model(toggled), expected)


def test_source_high_bit_pair(prefetch_receiver_reference_model):
    (base, base_answer), (high, high_answer) = SOURCE_WINDOWS
    assert high == replace(base, source=base.source ^ 0x10)
    observed_base = prefetch_receiver_reference_model(base)
    observed_high = prefetch_receiver_reference_model(high)
    _check_fields("source zero", observed_base, base_answer)
    _check_fields("source bit 4", observed_high, high_answer)
    assert observed_high == observed_base._replace(source=0x10)
    _reject_field(high_answer, "source", 0x00)  # Truncate to four bits.
    _reject_field(high_answer, "source", 0x01)  # Reverse the five-bit encoding.


def test_withdraw_and_reopen_use_current_payload(prefetch_receiver_reference_model):
    controls = ((1, 1), (0, 1), (1, 1), (1, 0), (1, 1))
    for index, ((request, expected), control) in enumerate(
        zip(CONCURRENT_WINDOWS, controls, strict=True)
    ):
        assert (request.enable, request.recv_valid) == control
        _check_fields(f"window {index}", prefetch_receiver_reference_model(request), expected)
        if index == 0:
            continue

        previous_request, previous_answer = CONCURRENT_WINDOWS[index - 1]
        assert request.address != previous_request.address
        assert request.source != previous_request.source
        for field in _PAYLOAD_FIELDS:
            _reject_field(expected, field, getattr(previous_answer, field))
            if expected.valid:
                prior_open_answer = CONCURRENT_WINDOWS[index - 2][1]
                _reject_field(expected, field, getattr(prior_open_answer, field))
            else:
                _reject_field(expected, field, 0)
