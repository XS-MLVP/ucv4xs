"""Check the inferred two-state leaf model against frozen answers."""

from dataclasses import replace
import re

import pytest

from suites.soc.mbist.testbenches.mbist_intf_l2.transactions import MbistLevels


pytestmark = [pytest.mark.selftest, pytest.mark.modelcheck]

# These inputs follow the frozen smoke vector and A/Z/F/R model selftest
# vectors in docs/spec/verification/mbist_intf_l2.md.
A = MbistLevels(
    array=0x45, all=0, req=1, writeen=1, be=(1 << 63) | 0x92,
    addr=0x1123, indata=(1 << 255) | 0x1234, readen=0, addr_rd=0x1405,
    ack=0, outdata=(1 << 255) | 0x21,
)
Z = MbistLevels(
    array=0, all=0, req=0, writeen=0, be=0, addr=0,
    indata=0, readen=0, addr_rd=0, ack=0, outdata=0,
)
F = replace(A, addr=0x1A56)
R = replace(A, outdata=0x42)

# Hand-entered logical output answers from the verification specification.
# The structural source is RTL-derived. These answers require no model
# projection, simulator readback, or native port binding.
A_EXPECTED = {
    "array": 0x45,
    "all": 0,
    "req": 1,
    "writeen": 1,
    "be": 0x8000_0000_0000_0092,
    "addr": 0x1123,
    "indata": 0x8000000000000000_0000000000000000_0000000000000000_0000000000001234,
    "readen": 0,
    "addr_rd": 0x1405,
    "ack": 0,
    "outdata": 0x8000000000000000_0000000000000000_0000000000000000_0000000000000021,
}
Z_EXPECTED = {
    "array": 0, "all": 0, "req": 0, "writeen": 0, "be": 0, "addr": 0,
    "indata": 0, "readen": 0, "addr_rd": 0, "ack": 0, "outdata": 0,
}
F_EXPECTED = dict(A_EXPECTED, addr=0x1A56)
R_EXPECTED = dict(A_EXPECTED, outdata=0x42)


def _assert_fixed(actual, fixed):
    assert actual.keys() == fixed.keys(), "model output field inventory differs"
    differences = {
        field: (fixed[field], actual[field])
        for field in fixed
        if actual[field] != fixed[field]
    }
    assert not differences, f"mismatched model fields: {sorted(differences)}; expected/actual: {differences}"


def _assert_wrong_rule_is_rejected(candidate, fixed, *fields):
    diagnostic = re.escape(f"mismatched model fields: {sorted(fields)};")
    with pytest.raises(AssertionError, match=diagnostic):
        _assert_fixed(candidate, fixed)


@pytest.mark.parametrize(("levels", "fixed"), [(A, A_EXPECTED), (Z, Z_EXPECTED)], ids=["A", "Z"])
def test_model_fixed_answers(mbist_intf_l2_reference_model, levels, fixed):
    _assert_fixed(mbist_intf_l2_reference_model(levels), fixed)


@pytest.mark.parametrize(
    ("levels", "fixed", "changed_field", "other_side_field"),
    [(F, F_EXPECTED, "addr", "outdata"), (R, R_EXPECTED, "outdata", "indata")],
    ids=["F", "R"],
)
def test_model_one_sided_change_and_hold(mbist_intf_l2_reference_model, levels, fixed, changed_field, other_side_field):
    # Compare every evaluation of A -> F/R -> F/R -> A against its own answer.
    for vector, answer in ((A, A_EXPECTED), (levels, fixed), (levels, fixed), (A, A_EXPECTED)):
        _assert_fixed(mbist_intf_l2_reference_model(vector), answer)

    ignored_change = dict(fixed, **{changed_field: A_EXPECTED[changed_field]})
    _assert_wrong_rule_is_rejected(ignored_change, fixed, changed_field)

    propagated_to_other_side = dict(fixed, **{other_side_field: getattr(levels, changed_field)})
    _assert_wrong_rule_is_rejected(propagated_to_other_side, fixed, other_side_field)


@pytest.mark.parametrize(
    ("left", "right"),
    [("addr", "addr_rd"), ("indata", "outdata"), ("all", "req"), ("req", "ack")],
    ids=["addresses", "payloads", "all-req", "req-ack"],
)
def test_model_rejects_swapped_paths(mbist_intf_l2_reference_model, left, right):
    _assert_fixed(mbist_intf_l2_reference_model(A), A_EXPECTED)
    swapped = dict(A_EXPECTED, **{left: getattr(A, right), right: getattr(A, left)})
    _assert_wrong_rule_is_rejected(swapped, A_EXPECTED, left, right)


@pytest.mark.parametrize(
    ("field", "highest_bit"),
    [("array", 6), ("be", 63), ("addr", 12), ("addr_rd", 12), ("indata", 255), ("outdata", 255)],
    ids=["array", "be", "addr", "addr-rd", "indata", "outdata"],
)
def test_model_rejects_highest_bit_truncation(mbist_intf_l2_reference_model, field, highest_bit):
    _assert_fixed(mbist_intf_l2_reference_model(A), A_EXPECTED)
    truncated = getattr(A, field) & ((1 << highest_bit) - 1)
    _assert_wrong_rule_is_rejected(dict(A_EXPECTED, **{field: truncated}), A_EXPECTED, field)


@pytest.mark.parametrize("field", ["req", "ack"])
def test_model_rejects_inverted_control(mbist_intf_l2_reference_model, field):
    _assert_fixed(mbist_intf_l2_reference_model(A), A_EXPECTED)
    inverted = getattr(A, field) ^ 1
    _assert_wrong_rule_is_rejected(dict(A_EXPECTED, **{field: inverted}), A_EXPECTED, field)


def test_model_rejects_reversed_array_bit_order(mbist_intf_l2_reference_model):
    _assert_fixed(mbist_intf_l2_reference_model(A), A_EXPECTED)
    reversed_array = int(format(A.array, "07b")[::-1], 2)
    assert reversed_array == 0x51
    _assert_wrong_rule_is_rejected(dict(A_EXPECTED, array=reversed_array), A_EXPECTED, "array")


@pytest.mark.parametrize(
    ("control", "data_field"),
    [("readen", "addr_rd"), ("ack", "outdata"), ("req", "indata"), ("writeen", "indata")],
    ids=["read-enable", "ack", "request", "write-enable"],
)
def test_model_rejects_unintended_gating(mbist_intf_l2_reference_model, control, data_field):
    _assert_fixed(mbist_intf_l2_reference_model(A), A_EXPECTED)
    control_low = replace(A, **{control: 0})
    fixed = dict(A_EXPECTED, **{control: 0})
    _assert_fixed(mbist_intf_l2_reference_model(control_low), fixed)

    gated = getattr(control_low, data_field) if getattr(control_low, control) else 0
    _assert_wrong_rule_is_rejected(dict(fixed, **{data_field: gated}), fixed, data_field)


@pytest.mark.parametrize(
    ("prior", "prior_fixed", "stale_fields"),
    [
        (Z, Z_EXPECTED, ("array", "req", "writeen", "be", "addr", "indata", "addr_rd", "outdata")),
        (F, F_EXPECTED, ("addr",)),
        (R, R_EXPECTED, ("outdata",)),
    ],
    ids=["Z-to-A", "F-to-A", "R-to-A"],
)
def test_model_rejects_previous_window_residue(mbist_intf_l2_reference_model, prior, prior_fixed, stale_fields):
    _assert_fixed(mbist_intf_l2_reference_model(prior), prior_fixed)
    _assert_fixed(mbist_intf_l2_reference_model(A), A_EXPECTED)
    _assert_wrong_rule_is_rejected(prior_fixed, A_EXPECTED, *stale_fields)


def test_model_output_is_local_to_each_call(mbist_intf_l2_reference_model):
    first = mbist_intf_l2_reference_model(A)
    _assert_fixed(first, A_EXPECTED)
    second = mbist_intf_l2_reference_model(A)
    first["addr"] = 0

    _assert_fixed(second, A_EXPECTED)
    _assert_fixed(mbist_intf_l2_reference_model(A), A_EXPECTED)
