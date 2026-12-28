"""Independent expected results derived from the supplied Sail VSet semantics."""

from dataclasses import dataclass

from suites.backend.int_region.testbenches.region.transactions import VSetRequest


@dataclass(frozen=True)
class VType:
    vsew: int
    vlmul: int
    vta: int = 0
    vma: int = 0

    @property
    def illegal(self) -> int:
        return 0


@dataclass(frozen=True)
class VSetExpectation:
    vtype: VType
    vl: int
    legal_vtype: bool
    vtype_pulse: int
    exu_valid: int = 1
    to_int_rf_valid: int = 0
    to_vl_rf_valid: int = 1
    pdest: int = 0
    pdest_vl: int = 1
    exact_vtype_fields: bool = True


_SUPPORTED_SEWS = {0, 1, 2}  # e8, e16, e32; active task cases use LMUL=m1 only


def _check_active_domain(request: VSetRequest):
    if request.vsew not in _SUPPORTED_SEWS:
        raise ValueError(f"model requires an active e8/e16/e32 SEW, got {request.vsew}")
    if request.vlmul != 0:
        raise ValueError("model supports only LMUL=m1 in the active Region cases")


def expected_vsetivli(request: VSetRequest) -> VSetExpectation:
    """Apply VSETIVLI and calculate_new_vl from Region/vext_vset_insts.sail.md."""
    if request.kind != "vsetivli":
        raise ValueError("expected_vsetivli requires a vsetivli request")
    _check_active_domain(request)
    if request.avl > 1:
        raise ValueError("active model has no independent VLEN for ambiguous AVL > 1")
    return VSetExpectation(
        vtype=VType(request.vsew, request.vlmul, request.vta, request.vma),
        vl=request.avl,
        legal_vtype=True,
        vtype_pulse=1,
        to_int_rf_valid=0 if request.rd_is_zero else 1,
        pdest=0 if request.rd_is_zero else request.dispatch_value()["pdest"],
        pdest_vl=request.dispatch_value()["pdest_vl"],
    )


def expected_fixed_vlmax(
    request: VSetRequest, old_vtype: VType, old_vl: int
) -> VSetExpectation:
    """Apply the fixed-VLMAX rule for VSETVL x0,x0,x2."""
    if request.kind != "vsetvl_x0_x0":
        raise ValueError("expected_fixed_vlmax requires vsetvl_x0_x0")
    _check_active_domain(request)
    new_vtype = VType(request.vsew, request.vlmul, request.vta, request.vma)
    if (new_vtype.vsew, new_vtype.vlmul) == (old_vtype.vsew, old_vtype.vlmul):
        return VSetExpectation(
            vtype=new_vtype,
            vl=old_vl,
            legal_vtype=True,
            vtype_pulse=1,
            to_int_rf_valid=0,
            pdest=0,
            pdest_vl=1,
        )
    return VSetExpectation(
        vtype=new_vtype,
        vl=0,
        legal_vtype=False,
        vtype_pulse=1,
        to_int_rf_valid=0,
        pdest=0,
        pdest_vl=1,
        exact_vtype_fields=False,
    )
