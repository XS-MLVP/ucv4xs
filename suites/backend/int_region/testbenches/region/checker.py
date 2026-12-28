"""Independent comparison and coverage classification for Region VSet responses."""

from suites.backend.int_region.testbenches.region.model import VSetExpectation, VType
from suites.backend.int_region.testbenches.region.transactions import VSetRequest, VSetResponse


_VTYPE_BIN = {
    (0, 0): "case:e8:m1",
    (1, 0): "case:e16:m1",
    (2, 0): "case:e32:m1",
}


def _sample_vsetivli_case(request, expected, response, coverage):
    """Count scenario reach separately from observed output correctness."""
    if not (response.exu_valid or response.vtype_valid):
        return
    key = _VTYPE_BIN.get((request.vsew, request.vlmul))
    if key is not None:
        coverage.sample({"event": "vtype_case", "value": key})

    if not response.vtype_valid:
        coverage.sample({"event": "vtype_observation", "value": "observe:vtype_valid_low"})
    elif response.vtype_illegal:
        coverage.sample({"event": "vtype_observation", "value": "observe:vtype_illegal"})
    elif (
        response.vtype_vma == expected.vtype.vma
        and response.vtype_vta == expected.vtype.vta
        and response.vtype_vsew == expected.vtype.vsew
        and response.vtype_vlmul == expected.vtype.vlmul
    ):
        coverage.sample({"event": "vtype_observation", "value": "observe:vtype_valid"})
    else:
        coverage.sample(
            {"event": "vtype_observation", "value": "observe:vtype_field_mismatch"}
        )


def check_vsetivli_vtype_fields(
    request: VSetRequest,
    expected: VSetExpectation,
    response: VSetResponse,
    ut_check,
    coverage,
):
    """Check the vtype response fields owned by SC-VSET-VTYPE."""
    _sample_vsetivli_case(request, expected, response, coverage)
    ut_check(
        "M-VSET-VTYPE-FIELDS",
        expected={
            "vtype_valid": expected.vtype_pulse,
            "illegal": 0,
            "vma": expected.vtype.vma,
            "vta": expected.vtype.vta,
            "vsew": expected.vtype.vsew,
            "vlmul": expected.vtype.vlmul,
        },
        actual={
            "vtype_valid": response.vtype_valid,
            "illegal": response.vtype_illegal,
            "vma": response.vtype_vma,
            "vta": response.vtype_vta,
            "vsew": response.vtype_vsew,
            "vlmul": response.vtype_vlmul,
        },
    )


def check_vsetivli_vl(
    request: VSetRequest,
    expected: VSetExpectation,
    response: VSetResponse,
    ut_check,
    coverage,
):
    """Check the VL/writeback cells owned by SC-VSET-VL-AVL."""
    if response.exu_valid or response.vtype_valid:
        coverage.sample({"event": "vl_case", "value": "vl_case:avl_le_vlmax"})
        if request.rd_is_zero:
            coverage.sample({"event": "vl_case", "value": "vl_case:rd_x0"})
    if response.exu_valid:
        if (
            request.avl == 1
            and response.to_vl_rf_valid
            and response.to_vl_rf_bits == expected.vl
        ):
            coverage.sample({"event": "vl", "value": "vl:avl_le_vlmax"})
        if request.rd_is_zero and response.to_int_rf_valid == 0:
            coverage.sample({"event": "vl", "value": "vl:rd_x0_no_gpr_write"})

    ut_check(
        "M-VSET-VL-AVL",
        expected={
            "exu_valid": expected.exu_valid,
            "to_vl_rf_valid": expected.to_vl_rf_valid,
            "to_vl_rf_bits": expected.vl,
            "pdest_vl": expected.pdest_vl,
        },
        actual={
            "exu_valid": response.exu_valid,
            "to_vl_rf_valid": response.to_vl_rf_valid,
            "to_vl_rf_bits": response.to_vl_rf_bits,
            "pdest_vl": response.pdest_vl,
        },
    )
    ut_check(
        "M-VSET-VL-RD-X0",
        expected={
            "to_int_rf_valid": expected.to_int_rf_valid,
            "pdest": expected.pdest,
        },
        actual={
            "to_int_rf_valid": response.to_int_rf_valid,
            "pdest": response.pdest,
        },
    )


def check_vsetivli(
    request: VSetRequest,
    expected: VSetExpectation,
    response: VSetResponse,
    ut_check,
    coverage,
):
    """Run both independent VSETIVLI checks for controlled self-tests."""
    check_vsetivli_vtype_fields(request, expected, response, ut_check, coverage)
    check_vsetivli_vl(request, expected, response, ut_check, coverage)


def check_fixed_same(
    request: VSetRequest,
    expected: VSetExpectation,
    response: VSetResponse,
    ut_check,
    coverage,
):
    """Check legal VSETVL x0,x0,x2 that preserves an established VLMAX."""
    observed_vtype = VType(
        response.vtype_vsew,
        response.vtype_vlmul,
        response.vtype_vta,
        response.vtype_vma,
    )
    coverage.sample({"event": "fixed_case", "value": "fixed_case:same_vlmax"})
    if (
        response.exu_valid
        and response.vtype_illegal == 0
        and observed_vtype == expected.vtype
        and response.to_vl_rf_valid
        and response.to_vl_rf_bits == expected.vl
    ):
        coverage.sample({"event": "fixed", "value": "fixed:same_preserved"})

    ut_check(
        "M-VSET-FIXED-SAME",
        expected={
            "exu_valid": 1,
            "vtype_valid": 1,
            "illegal": 0,
            "vma": expected.vtype.vma,
            "vta": expected.vtype.vta,
            "vsew": request.vsew,
            "vlmul": request.vlmul,
            "to_vl_rf_valid": 1,
            "to_vl_rf_bits": expected.vl,
            "to_int_rf_valid": 0,
            "pdest": 0,
            "pdest_vl": expected.pdest_vl,
        },
        actual={
            "exu_valid": response.exu_valid,
            "vtype_valid": response.vtype_valid,
            "illegal": response.vtype_illegal,
            "vma": response.vtype_vma,
            "vta": response.vtype_vta,
            "vsew": response.vtype_vsew,
            "vlmul": response.vtype_vlmul,
            "to_vl_rf_valid": response.to_vl_rf_valid,
            "to_vl_rf_bits": response.to_vl_rf_bits,
            "to_int_rf_valid": response.to_int_rf_valid,
            "pdest": response.pdest,
            "pdest_vl": response.pdest_vl,
        },
    )


def check_fixed_mismatch(
    request: VSetRequest,
    expected: VSetExpectation,
    old_vl: int,
    response: VSetResponse,
    ut_check,
    coverage,
):
    """Reject a fixed-VLMAX result that the Sail rule requires to be illegal."""
    legal_success = bool(
        response.exu_valid
        and response.vtype_valid
        and response.vtype_illegal == 0
        and response.vtype_vsew == request.vsew
        and response.vtype_vlmul == request.vlmul
        and response.vtype_vta == request.vta
        and response.vtype_vma == request.vma
        and response.to_vl_rf_valid
        and response.to_vl_rf_bits == old_vl
    )
    coverage.sample({"event": "fixed_case", "value": "fixed_case:mismatch_vlmax"})
    if not legal_success:
        coverage.sample({"event": "fixed", "value": "fixed:mismatch_rejected"})

    ut_check(
        "M-VSET-FIXED-MISMATCH",
        expected={
            "exu_valid": 1,
            "vtype_valid": 1,
            "legal_accept": False,
            "to_int_rf_valid": 0,
            "pdest": 0,
            "pdest_vl": expected.pdest_vl,
        },
        actual={
            "exu_valid": response.exu_valid,
            "vtype_valid": response.vtype_valid,
            "legal_accept": legal_success,
            "to_int_rf_valid": response.to_int_rf_valid,
            "pdest": response.pdest,
            "pdest_vl": response.pdest_vl,
        },
    )
