"""Independent candidate oracle and checker for the AMOALU UT environment.

The expected-value algorithm below is implemented from the semantic
requirements in `ut_project/docs/spec/design/AMOALU.md` (byte-mask merge,
narrow/wide lane addition, bitwise logic, lane comparison and min/max
selection).  It does not read DUT internals or simulator values and does not
copy RTL boundary expressions.  Because the workspace has no independent
AMOALU specification (document_mode=derive, documents={}), every expected
value remains `inferred` (O-DOC / O-ACCEPTANCE) and is a candidate oracle,
not an independent correctness proof.  Open domains remain visible:
command encoding (O-CMD-ENC), legal mask domain (O-MASK-DOMAIN) and wide
compare selection (O-WIDE-CMP).

For the basic transaction API tests, `MINIMAL_LEGAL_API_CASES` also records
fixed hand-computed expected answers derived from the requirement semantics
(not generated from the DUT).  These fixed answers remain an independent
criterion even if the optional reference-model stage is disabled; the
`reference_amoalu` candidate oracle is cross-checked against them.

The checker compares the complete same-phase five-port snapshot against the
request echo and the expected `io_out` using Toffee's direct-mode
`Scoreboard`.  A direct scoreboard is used because AMOALU has no clock,
valid/ready handshake or multi-cycle response stream: each request produces
exactly one same-phase snapshot, so there is no asynchronous correlation or
response timeout to manage.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from toffee import Scoreboard, XEventKind, XPhase

from transactions import AmoaluObservation, AmoaluRequest, MASK64

_BYTE_MASK = 0xFF
_HALFWORD_MASK = 0xFFFF


def _require_width(name: str, value: int, bits: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an integer")
    if not 0 <= value <= (1 << bits) - 1:
        raise ValueError(f"{name} out of {bits}-bit range: {value}")
    return value


def _signed_value(value: int, width: int) -> int:
    sign = 1 << (width - 1)
    span = 1 << width
    return value - span if value & sign else value


def _less_than(a: int, b: int, width: int, signed: bool) -> bool:
    if signed:
        return _signed_value(a, width) < _signed_value(b, width)
    return a < b


def _narrow_compare_less(
    mask: int, lhs: int, rhs: int, *, signed: bool
) -> bool:
    """Compare the lane selected by a popcount 1 or 2 byte mask.

    popcount=1 selects one 8-bit lane; popcount=2 combines the 16-bit lanes
    whose low byte mask bits (0, 2, 4, 6) are set with logical OR, matching
    the inferred spec semantics.  popcount 0/3 has no narrow match (less=0).
    """

    popcount = mask.bit_count()
    if popcount == 1:
        lane = (mask & -mask).bit_length() - 1
        shift = 8 * lane
        return _less_than(
            (lhs >> shift) & _BYTE_MASK,
            (rhs >> shift) & _BYTE_MASK,
            8,
            signed,
        )
    if popcount == 2:
        less = False
        for lane_bit in (0, 2, 4, 6):
            if (mask >> lane_bit) & 1:
                shift = 8 * lane_bit
                less = less or _less_than(
                    (lhs >> shift) & _HALFWORD_MASK,
                    (rhs >> shift) & _HALFWORD_MASK,
                    16,
                    signed,
                )
        return less
    return False


def _wide_compare_less(
    mask: int, lhs: int, rhs: int, *, signed: bool
) -> bool:
    """Compare 64-bit or low-32-bit operands selected by mask[4]."""

    if mask & 0x10:
        return _less_than(lhs, rhs, 64, signed)
    return _less_than(lhs & 0xFFFFFFFF, rhs & 0xFFFFFFFF, 32, signed)


def reference_amoalu(mask: int, cmd: int, lhs: int, rhs: int) -> int:
    """Compute the candidate expected `io_out` for one AMOALU input vector.

    Returns the 64-bit byte-masked result.  Basis: `inferred` from the
    design requirements; open command/mask domains are evaluated by their
    inferred characterization and are not treated as confirmed requirements.
    """

    _require_width("mask", mask, 8)
    _require_width("cmd", cmd, 5)
    _require_width("lhs", lhs, 64)
    _require_width("rhs", rhs, 64)

    popcount = mask.bit_count()
    if cmd == 0x8:  # ADD
        if popcount == 1:
            result = 0
            for lane in range(8):
                shift = 8 * lane
                lane_sum = (
                    ((lhs >> shift) & _BYTE_MASK)
                    + ((rhs >> shift) & _BYTE_MASK)
                ) & _BYTE_MASK
                result |= lane_sum << shift
        elif popcount == 2:
            result = 0
            for lane in range(4):
                shift = 16 * lane
                lane_sum = (
                    ((lhs >> shift) & _HALFWORD_MASK)
                    + ((rhs >> shift) & _HALFWORD_MASK)
                ) & _HALFWORD_MASK
                result |= lane_sum << shift
        elif popcount >= 4:
            # mask[3]=0 clears operand bit31 so no carry can leave bit31.
            operand_mask = MASK64 if (mask & 0x08) else (MASK64 ^ (1 << 31))
            result = ((lhs & operand_mask) + (rhs & operand_mask)) & MASK64
        else:
            result = 0
    elif cmd == 0x9:  # XOR
        result = lhs ^ rhs
    elif cmd == 0xA:  # OR
        result = lhs | rhs
    elif cmd == 0xB:  # AND
        result = lhs & rhs
    elif cmd in (0xC, 0xD, 0xE, 0xF):  # MIN/MAX signed/unsigned
        signed = cmd in (0xC, 0xD)
        if popcount < 4:
            less = _narrow_compare_less(mask, lhs, rhs, signed=signed)
        else:
            less = _wide_compare_less(mask, lhs, rhs, signed=signed)
        is_min = cmd in (0xC, 0xE)
        # min returns lhs when less else rhs; max returns rhs when less else lhs
        result = lhs if less == is_min else rhs
    else:
        # Inferred default minmax branch for 0x0..0x7 and unclassified 0x10..0x1F
        result = rhs

    # Byte-mask merge: mask[i]=1 selects result byte, mask[i]=0 selects lhs byte.
    output = 0
    for lane in range(8):
        shift = 8 * lane
        source = result if (mask >> lane) & 1 else lhs
        output |= ((source >> shift) & _BYTE_MASK) << shift
    return output & MASK64


@dataclass(frozen=True, slots=True)
class AmoaluApiCase:
    """One fixed-answer transaction for basic AMOALU API tests."""

    case_id: str
    scenario: str
    requirement: str
    request: AmoaluRequest
    expected_out: int
    independent_basis: str
    open_domain: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.request, AmoaluRequest):
            raise TypeError("AmoaluApiCase.request must be an AmoaluRequest")
        _require_width("expected_out", self.expected_out, 64)


#: Minimal set of representative legal-width transactions covering all active
#: verification scenarios.  Each `expected_out` is hand-computed from the
#: requirement semantics (byte-mask merge, narrow/wide lane add, logic,
#: comparison/min-max) and is independent of the DUT and of `reference_amoalu`.
#: Cases marked `open_domain=True` are inferred characterization for
#: O-CMD-ENC/O-MASK-DOMAIN/O-WIDE-CMP open items, not confirmed normal behavior.
MINIMAL_LEGAL_API_CASES: tuple[AmoaluApiCase, ...] = (
    AmoaluApiCase(
        case_id="API-IFACE-XOR",
        scenario="S-IFACE-COMBO",
        requirement="A-IFACE",
        request=AmoaluRequest(
            mask=0xFF, cmd=0x9, lhs=0x0F0F0F0F0F0F0F0F, rhs=0xF0F0F0F0F0F0F0F0
        ),
        expected_out=0xFFFFFFFFFFFFFFFF,
        independent_basis="hand-computed XOR with all bytes masked from A-LOGIC-XOR",
    ),
    AmoaluApiCase(
        case_id="API-MASK-MIX",
        scenario="S-MASK-MERGE",
        requirement="A-MASK",
        request=AmoaluRequest(
            mask=0x5A, cmd=0x9, lhs=0x1122334455667788, rhs=0x8877665544332211
        ),
        expected_out=0x1155331111665588,
        independent_basis="hand-computed XOR result with mask=0x5A byte merge",
    ),
    AmoaluApiCase(
        case_id="API-MASK-ZERO",
        scenario="S-MASK-MERGE",
        requirement="A-MASK",
        request=AmoaluRequest(
            mask=0x00, cmd=0x9, lhs=0x0123456789ABCDEF, rhs=0xFFFFFFFFFFFFFFFF
        ),
        expected_out=0x0123456789ABCDEF,
        independent_basis="hand-computed mask=0x00 keeps every lhs byte",
    ),
    AmoaluApiCase(
        case_id="API-ADD-P1",
        scenario="S-ADD-NARROW-P1",
        requirement="A-ADD-NARROW",
        request=AmoaluRequest(
            mask=0x01, cmd=0x8, lhs=0x11223344556677FF, rhs=0x0000000000000001
        ),
        expected_out=0x1122334455667700,
        independent_basis="hand-computed 8-bit lane 0 FF+01 wrap, other bytes lhs",
    ),
    AmoaluApiCase(
        case_id="API-ADD-P2",
        scenario="S-ADD-NARROW-P2",
        requirement="A-ADD-NARROW",
        request=AmoaluRequest(
            mask=0x03, cmd=0x8, lhs=0x112233445566FFFF, rhs=0x0000000000000001
        ),
        expected_out=0x1122334455660000,
        independent_basis="hand-computed 16-bit lane 0 FFFF+0001 wrap, other bytes lhs",
    ),
    AmoaluApiCase(
        case_id="API-ADD-WIDE-FULL",
        scenario="S-ADD-WIDE-CARRY",
        requirement="A-ADD-WIDE",
        request=AmoaluRequest(
            mask=0xFF, cmd=0x8, lhs=0x00000000FFFFFFFF, rhs=0x0000000000000001
        ),
        expected_out=0x0000000100000000,
        independent_basis="hand-computed 64-bit add with mask[3]=1 full carry",
        open_domain=True,
    ),
    AmoaluApiCase(
        case_id="API-ADD-WIDE-CUT",
        scenario="S-ADD-WIDE-CARRY",
        requirement="A-ADD-WIDE",
        request=AmoaluRequest(
            mask=0xF7, cmd=0x8, lhs=0x00000000FFFFFFFF, rhs=0x0000000000000001
        ),
        expected_out=0x00000000FF000000,
        independent_basis="hand-computed mask[3]=0 clears operand bit31 and cuts bit31->bit32 carry",
        open_domain=True,
    ),
    AmoaluApiCase(
        case_id="API-ADD-ODD-P3",
        scenario="S-ADD-ODD",
        requirement="A-ADD-ODD",
        request=AmoaluRequest(
            mask=0x07, cmd=0x8, lhs=0x1122334455667788, rhs=0x0000000000000001
        ),
        expected_out=0x1122334455000000,
        independent_basis="hand-computed popcount=3 no narrow match: masked bytes 0, unmasked lhs",
        open_domain=True,
    ),
    AmoaluApiCase(
        case_id="API-ADD-ODD-P0",
        scenario="S-ADD-ODD",
        requirement="A-ADD-ODD",
        request=AmoaluRequest(
            mask=0x00, cmd=0x8, lhs=0x0123456789ABCDEF, rhs=0xFFFFFFFFFFFFFFFF
        ),
        expected_out=0x0123456789ABCDEF,
        independent_basis="hand-computed popcount=0 output is lhs",
        open_domain=True,
    ),
    AmoaluApiCase(
        case_id="API-LOGIC-AND",
        scenario="S-LOGIC-AND",
        requirement="A-LOGIC-AND",
        request=AmoaluRequest(
            mask=0xFF, cmd=0xB, lhs=0xF0F0F0F0F0F0F0F0, rhs=0xAAAAAAAAAAAAAAAA
        ),
        expected_out=0xA0A0A0A0A0A0A0A0,
        independent_basis="hand-computed bitwise AND with all bytes masked",
    ),
    AmoaluApiCase(
        case_id="API-LOGIC-XOR",
        scenario="S-LOGIC-XOR",
        requirement="A-LOGIC-XOR",
        request=AmoaluRequest(
            mask=0xFF, cmd=0x9, lhs=0x0F0F0F0F0F0F0F0F, rhs=0xF0F0F0F0F0F0F0F0
        ),
        expected_out=0xFFFFFFFFFFFFFFFF,
        independent_basis="hand-computed bitwise XOR with all bytes masked",
    ),
    AmoaluApiCase(
        case_id="API-LOGIC-OR",
        scenario="S-LOGIC-OR",
        requirement="A-LOGIC-OR",
        request=AmoaluRequest(
            mask=0xF0, cmd=0xA, lhs=0x1122334455667788, rhs=0x8877665544332211
        ),
        expected_out=0x9977775555667788,
        independent_basis="hand-computed bitwise OR with mask=0xF0 byte merge",
    ),
    AmoaluApiCase(
        case_id="API-CMP-N1-MIN-S",
        scenario="S-CMP-NARROW-P1",
        requirement="A-CMP-NARROW",
        request=AmoaluRequest(
            mask=0x01, cmd=0xC, lhs=0x0000000000000080, rhs=0x000000000000007F
        ),
        expected_out=0x0000000000000080,
        independent_basis="hand-computed signed 8-bit min: -128 < 127 selects lhs",
    ),
    AmoaluApiCase(
        case_id="API-CMP-N1-MIN-U",
        scenario="S-CMP-NARROW-P1",
        requirement="A-CMP-NARROW",
        request=AmoaluRequest(
            mask=0x01, cmd=0xE, lhs=0x0000000000000080, rhs=0x000000000000007F
        ),
        expected_out=0x000000000000007F,
        independent_basis="hand-computed unsigned 8-bit min: 128 > 127 selects rhs",
    ),
    AmoaluApiCase(
        case_id="API-CMP-N1-MAX-S",
        scenario="S-CMP-NARROW-P1",
        requirement="A-CMP-NARROW",
        request=AmoaluRequest(
            mask=0x02, cmd=0xD, lhs=0x0000000000007F00, rhs=0x0000000000008000
        ),
        expected_out=0x0000000000007F00,
        independent_basis="hand-computed signed 8-bit max lane1: 127 > -128 selects lhs",
    ),
    AmoaluApiCase(
        case_id="API-CMP-N2-MAX-U",
        scenario="S-CMP-NARROW-P2",
        requirement="A-CMP-NARROW",
        request=AmoaluRequest(
            mask=0x0C, cmd=0xF, lhs=0x0000000080000000, rhs=0x000000007FFF0000
        ),
        expected_out=0x0000000080000000,
        independent_basis="hand-computed unsigned 16-bit max lane1: 0x8000 > 0x7FFF selects lhs",
    ),
    AmoaluApiCase(
        case_id="API-CMP-W64-MIN-S",
        scenario="S-CMP-WIDE-64",
        requirement="A-CMP-WIDE",
        request=AmoaluRequest(
            mask=0xF0, cmd=0xC, lhs=0x8000000000000000, rhs=0x7FFFFFFFFFFFFFFF
        ),
        expected_out=0x8000000000000000,
        independent_basis="hand-computed signed 64-bit min with mask[4]=1",
        open_domain=True,
    ),
    AmoaluApiCase(
        case_id="API-CMP-W64-MAX-S",
        scenario="S-CMP-WIDE-64",
        requirement="A-CMP-WIDE",
        request=AmoaluRequest(
            mask=0xFF, cmd=0xD, lhs=0x0000000100000001, rhs=0x0000000080000000
        ),
        expected_out=0x0000000100000001,
        independent_basis="hand-computed signed 64-bit max with mask[4]=1",
        open_domain=True,
    ),
    AmoaluApiCase(
        case_id="API-CMP-W32-MAX-U",
        scenario="S-CMP-WIDE-32",
        requirement="A-CMP-WIDE",
        request=AmoaluRequest(
            mask=0x0F, cmd=0xF, lhs=0x0000000100000001, rhs=0x0000000080000000
        ),
        expected_out=0x0000000180000000,
        independent_basis="hand-computed unsigned low-32 max with mask[4]=0, mask[2]=1",
        open_domain=True,
    ),
    AmoaluApiCase(
        case_id="API-CMP-W32-MASK2-ZERO",
        scenario="S-CMP-WIDE-32",
        requirement="A-CMP-WIDE",
        request=AmoaluRequest(
            mask=0xEB, cmd=0xF, lhs=0x0000000100000001, rhs=0x0000000080000000
        ),
        expected_out=0x0000000180000000,
        independent_basis="hand-computed unsigned low-32 max with mask[4]=0, mask[2]=0 unchanged selection",
        open_domain=True,
    ),
    AmoaluApiCase(
        case_id="API-CMP-ODD-P3",
        scenario="S-CMP-ODD",
        requirement="A-CMP-ODD",
        request=AmoaluRequest(
            mask=0x07, cmd=0xC, lhs=0x1122334455667788, rhs=0x99AABBCCDDEEFF00
        ),
        expected_out=0x1122334455EEFF00,
        independent_basis="hand-computed popcount=3 less=0: min returns rhs then byte merge",
        open_domain=True,
    ),
    AmoaluApiCase(
        case_id="API-CMP-ODD-P0",
        scenario="S-CMP-ODD",
        requirement="A-CMP-ODD",
        request=AmoaluRequest(
            mask=0x00, cmd=0xD, lhs=0x0123456789ABCDEF, rhs=0x0000000000000000
        ),
        expected_out=0x0123456789ABCDEF,
        independent_basis="hand-computed popcount=0 less=0 max returns lhs, mask=0 output lhs",
        open_domain=True,
    ),
    AmoaluApiCase(
        case_id="API-CMD-DEFAULT",
        scenario="S-CMD-DEFAULT",
        requirement="A-CMD-DEFAULT",
        request=AmoaluRequest(
            mask=0xF0, cmd=0x3, lhs=0x1122334455667788, rhs=0x99AABBCCDDEEFF00
        ),
        expected_out=0x99AABBCC55667788,
        independent_basis="hand-computed inferred default returns rhs with mask=0xF0 merge",
        open_domain=True,
    ),
)


def minimal_legal_api_cases() -> tuple[AmoaluApiCase, ...]:
    """Return the fixed minimal legal transaction table for API tests."""

    return MINIMAL_LEGAL_API_CASES


def fixed_case_reference_mismatches() -> list[str]:
    """Report any disagreement between fixed hand answers and reference_amoalu.

    The fixed answers are independently hand-computed from the requirement
    semantics; a mismatch indicates drift in either the candidate oracle or
    the fixed table and must be resolved before basic API tests rely on them.
    """

    mismatches: list[str] = []
    for case in MINIMAL_LEGAL_API_CASES:
        request = case.request
        actual = reference_amoalu(
            request.mask, request.cmd, request.lhs, request.rhs
        )
        if actual != case.expected_out:
            mismatches.append(
                f"{case.case_id}: fixed=0x{case.expected_out:016X} "
                f"reference=0x{actual:016X}"
            )
    return mismatches


@dataclass(frozen=True, slots=True)
class AmoaluCheckResult:
    """Outcome of one successful same-phase comparison."""

    request: AmoaluRequest
    expected_out: int
    actual_out: int
    expected_source: str = "reference_amoalu"


class AmoaluChecker:
    """Compare one observation against the independent candidate expected value.

    The comparison covers the complete same-phase snapshot: the four input
    ports must echo the request exactly, the event must be COMB_STABLE, and
    `io_out` must equal the candidate expected 64-bit result.  Callers may
    pass a fixed independent `expected_out` (for example from
    `MINIMAL_LEGAL_API_CASES`) instead of `reference_amoalu`.  Any mismatch
    raises Toffee `ScoreboardMismatch` with the differing fields.
    """

    def __init__(self, name: str = "amoalu_checker") -> None:
        self.name = name
        self._board: Scoreboard[Any, Any, Any] = Scoreboard(name)
        self._checked = 0

    @property
    def status(self):
        return self._board.status

    @property
    def checked(self) -> int:
        return self._checked

    def expected_output(self, request: AmoaluRequest) -> int:
        return reference_amoalu(request.mask, request.cmd, request.lhs, request.rhs)

    def check(
        self,
        request: AmoaluRequest,
        observation: AmoaluObservation,
        *,
        expected_out: int | None = None,
    ) -> AmoaluCheckResult:
        if not isinstance(request, AmoaluRequest):
            raise TypeError("checker requires an AmoaluRequest")
        if not isinstance(observation, AmoaluObservation):
            raise TypeError("checker requires an AmoaluObservation")
        if expected_out is None:
            expected_out = self.expected_output(request)
            expected_source = "reference_amoalu"
        else:
            _require_width("expected_out", expected_out, 64)
            expected_source = "fixed_independent_answer"
        expected = {
            "io_mask": request.mask,
            "io_cmd": request.cmd,
            "io_lhs": request.lhs,
            "io_rhs": request.rhs,
            "io_out": expected_out,
            "event_phase": XPhase.COMB_STABLE,
            "event_kind": XEventKind.COMB_STABLE,
        }
        actual = {
            "io_mask": observation.io_mask,
            "io_cmd": observation.io_cmd,
            "io_lhs": observation.io_lhs,
            "io_rhs": observation.io_rhs,
            "io_out": observation.io_out,
            "event_phase": observation.phase,
            "event_kind": observation.kind,
        }
        self._board.check(expected=expected, actual=actual)
        self._checked += 1
        return AmoaluCheckResult(
            request=request,
            expected_out=expected_out,
            actual_out=observation.io_out,
            expected_source=expected_source,
        )


__all__ = [
    "MINIMAL_LEGAL_API_CASES",
    "AmoaluApiCase",
    "AmoaluCheckResult",
    "AmoaluChecker",
    "fixed_case_reference_mismatches",
    "minimal_legal_api_cases",
    "reference_amoalu",
]
