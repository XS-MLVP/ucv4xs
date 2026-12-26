"""Independent behavioral model for ExceptionInfoGen.

Basis status: inferred/open.  At task start UTProject(action="inspect")
returned documents: {}, so no independent ExceptionInfoGen behavior contract was
available.  This model is written from the design/verification specifications
and the documented generated-port behavior; it does not read DUT state or
compare against actual outputs to form expectations.

Documented model assumptions for the reset/initialization gap (EI-RESET open):
uninitialized s1/s2 valid bits are treated as 0 for model control after reset,
while their payloads stay unknown until written.  The build's register
initialization macro configuration is not independently confirmed.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from .ports import EXPORTED_EXCEPTION_VEC_BITS, PORT_CONSTANT_FIELDS, REQUEST_PORT_COUNT
from .transactions import Csr, CycleInput, ExpectedOutput, MASK64, Redirect, Request, RobPtr


@dataclass(frozen=True)
class Payload:
    robIdx: RobPtr
    exceptionVec: int
    vaddr: int
    vaNeedExt: int
    isHyper: int
    gpaddr: int
    isForVSnonLeafPTE: int
    uopIdx: int = 0


def effective_payload(request: Request) -> Payload:
    return Payload(
        robIdx=request.robIdx,
        exceptionVec=request.exceptionVec,
        vaddr=request.vaddr,
        vaNeedExt=request.effective_field("vaNeedExt"),
        isHyper=request.effective_field("isHyper"),
        gpaddr=request.effective_field("gpaddr"),
        isForVSnonLeafPTE=request.effective_field("isForVSnonLeafPTE"),
        uopIdx=0,
    )


def _same_slot(a: RobPtr, b: RobPtr) -> bool:
    return a.flag == b.flag and a.value == b.value


def _age_older(a: RobPtr, b: RobPtr) -> bool:
    """Circular ROB age relation inferred from RobPtr semantics."""
    return bool((a.flag ^ b.flag ^ (1 if a.value < b.value else 0)) & 1)


def rob_is_older(a: RobPtr, b: RobPtr) -> bool:
    """Strict older relation: circular age, then same-slot isFormer rule."""
    if _same_slot(a, b):
        return bool(a.isFormer and not b.isFormer)
    return _age_older(a, b)


def need_flush(cand: RobPtr, redirect: Redirect) -> bool:
    """Redirect needFlush relation (inferred/open basis)."""
    if not redirect.valid:
        return False
    r = redirect.robIdx
    if redirect.level and _same_slot(cand, r) and cand.isFormer == r.isFormer:
        return True
    if _age_older(r, cand):
        return True
    if _same_slot(cand, r) and not cand.isFormer and r.isFormer:
        return True
    return False


def _has_exception(payload: Optional[Payload]) -> bool:
    return payload is not None and (payload.exceptionVec & 0xFFFFFF) != 0


def _select_pair(
    v0: bool,
    p0: Optional[Payload],
    v1: bool,
    p1: Optional[Payload],
) -> tuple[bool, Optional[Payload]]:
    """Model the two-input SelectOldest tree node.

    When both inputs are invalid the RTL mux selects the second input's bits
    (inferred generated behavior; tie/order basis is open for same identity).
    """
    if v0 and v1:
        if p0 is None or p1 is None:
            return True, None
        if rob_is_older(p0.robIdx, p1.robIdx):
            return True, p0
        return True, p1
    if v0:
        return True, p0
    if v1:
        return True, p1
    return False, p1


def _select_group(valid_flags: list[bool], payloads: list[Optional[Payload]]) -> tuple[bool, Optional[Payload]]:
    """Four-input group selection (pairs (0,1), (2,3), then winners)."""
    v01, p01 = _select_pair(valid_flags[0], payloads[0], valid_flags[1], payloads[1])
    v23, p23 = _select_pair(valid_flags[2], payloads[2], valid_flags[3], payloads[3])
    return _select_pair(v01, p01, v23, p23)


def _sign_extend(value: int, bits: int) -> int:
    mask = (1 << bits) - 1
    value &= mask
    if value & (1 << (bits - 1)):
        return (value | (~mask & MASK64)) & MASK64
    return value & MASK64


def compute_exception_vaddr(csr: Csr, payload: Payload) -> int:
    """ORA-VA independent address-expansion formula (basis inferred/open)."""
    vaddr = payload.vaddr & MASK64
    if not payload.vaNeedExt:
        return vaddr
    is_virt = bool(csr.priv_virt or payload.isHyper)
    dmode = csr.priv_dmode
    satp = csr.satp_mode
    vsatp = csr.vsatp_mode
    hgatp = csr.hgatp_mode

    use_bare = (
        (is_virt and vsatp == 0 and hgatp == 0)
        or ((not is_virt) and dmode == 3)
        or ((not is_virt) and dmode != 3 and satp == 0)
    )
    use_sv39 = (is_virt and vsatp == 8) or ((not is_virt) and dmode != 3 and satp == 8)
    use_sv48 = (is_virt and vsatp == 9) or ((not is_virt) and dmode != 3 and satp == 9)
    use_sv39x4 = is_virt and vsatp == 0 and hgatp == 8
    use_sv48x4 = is_virt and vsatp == 0 and hgatp == 9

    result = 0
    if use_bare:
        result |= vaddr & ((1 << 48) - 1)
    if use_sv39:
        result |= _sign_extend(vaddr & ((1 << 39) - 1), 39)
    if use_sv48:
        result |= _sign_extend(vaddr & ((1 << 48) - 1), 48)
    if use_sv39x4:
        result |= vaddr & ((1 << 41) - 1)
    if use_sv48x4:
        result |= vaddr & ((1 << 50) - 1)
    return result & MASK64


class ExceptionInfoGenModel:
    """Cycle-accurate independent expectation model for the documented contract."""

    def __init__(self):
        self.s1_valid: list[bool] = [False] * REQUEST_PORT_COUNT
        self.s1_bits: list[Optional[Payload]] = [None] * REQUEST_PORT_COUNT
        self.s2_valid: list[bool] = [False, False]
        self.s2_bits: list[Optional[Payload]] = [None, None]
        self.current_valid: Optional[bool] = None
        self.current_excp: Optional[Payload] = None
        self.cycle_count = 0

    def reset(self) -> None:
        """Asynchronous reset only clears currentValid (EI-RESET, basis open).

        currentExcp/s1/s2 are intentionally not cleared; their payload stays
        unknown until the pipeline is written by defined inputs.
        """
        self.current_valid = False

    def step(self, cycle_input: CycleInput) -> None:
        """Advance model state across one rising clock edge."""
        if self.current_valid is None:
            raise RuntimeError("model.reset() must be called before stepping cycles")
        redirect = cycle_input.redirect
        reqs = cycle_input.normalized_requests()
        payloads = [effective_payload(req) for req in reqs]

        s1_valid_next: list[bool] = []
        for i, req in enumerate(reqs):
            admitted = bool(req.valid) and not need_flush(payloads[i].robIdx, redirect)
            s1_valid_next.append(admitted)

        # s1 group selection uses current s1 registers and current redirect.
        s1_oldest: list[tuple[bool, Optional[Payload]]] = []
        for group in range(2):
            base = group * 4
            sel_valid: list[bool] = []
            sel_payload: list[Optional[Payload]] = []
            for offset in range(4):
                idx = base + offset
                p = self.s1_bits[idx]
                v = bool(self.s1_valid[idx])
                sv = v and _has_exception(p) and not need_flush(p.robIdx, redirect) if p is not None else False
                sel_valid.append(sv)
                sel_payload.append(p)
            s1_oldest.append(_select_group(sel_valid, sel_payload))

        s2_valid_next = [v for (v, _) in s1_oldest]
        s2_bits_next = [p for (_, p) in s1_oldest]

        # s2 group selection uses current s2 registers and current redirect.
        s2_sel_valid: list[bool] = []
        for group in range(2):
            p = self.s2_bits[group]
            v = bool(self.s2_valid[group])
            sv = v and _has_exception(p) and not need_flush(p.robIdx, redirect) if p is not None else False
            s2_sel_valid.append(sv)
        out_valid, out_bits = _select_pair(
            s2_sel_valid[0], self.s2_bits[0], s2_sel_valid[1], self.s2_bits[1]
        )

        old_valid = False if cycle_input.reset else bool(self.current_valid)
        old_excp = self.current_excp
        if not old_valid:
            current_valid_next = False if cycle_input.reset else bool(out_valid)
            current_excp_next = out_bits
        else:
            current_flushed = (
                need_flush(old_excp.robIdx, redirect) if old_excp is not None else False
            )
            current_valid_next = not (current_flushed and not out_valid)
            if out_valid and out_bits is not None and old_excp is not None:
                if rob_is_older(out_bits.robIdx, old_excp.robIdx):
                    current_excp_next = out_bits
                else:
                    current_excp_next = old_excp
            else:
                current_excp_next = old_excp

        self.s1_valid = s1_valid_next
        self.s1_bits = payloads
        self.s2_valid = s2_valid_next
        self.s2_bits = s2_bits_next
        self.current_valid = current_valid_next
        self.current_excp = current_excp_next
        self.cycle_count += 1

    def expected_output(self, csr: Optional[Csr] = None) -> Optional[ExpectedOutput]:
        """Return expected exported outputs for current state and CSR, or None if unknown."""
        p = self.current_excp
        if p is None:
            return None
        csr = csr or Csr()
        return ExpectedOutput(
            vaddr=compute_exception_vaddr(csr, p),
            gpaddr=p.gpaddr & MASK64,
            isForVSnonLeafPTE=int(p.isForVSnonLeafPTE),
        )

    def current_identity(self) -> Optional[RobPtr]:
        return None if self.current_excp is None else self.current_excp.robIdx


__all__ = [
    "Payload",
    "ExceptionInfoGenModel",
    "effective_payload",
    "rob_is_older",
    "need_flush",
    "compute_exception_vaddr",
]
