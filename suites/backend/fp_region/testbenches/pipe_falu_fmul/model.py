"""Independent expected-value model for the IssuePipeFaluFmul environment.

The functions here encode the *contract* from the provided design document
(``docs/spec/design/IssuePipeFaluFmul.md`` and the RTL interface appendix),
not a copy of the RTL implementation.  They consume a :class:`Uop` that the
driver offered and return the interface-level fields the DUT is expected to
present at the ``ex0`` dispatch boundary, plus the FP-read enable formula.

Scope limits (kept explicit):

* Only interface field pass-through, the dynamic-``frm`` substitution
  (``frm == 3'b111`` -> live ``in_frm``), the FP-read enable formula and the
  ``is0``/``is1`` success-constant invariant are modelled.
* Numeric FALU/FMUL results are *not* modelled here (``OPEN-EXEC-01``); the
  checker therefore never compares floating-point data against this module.
"""

from __future__ import annotations

from typing import Dict, Tuple

from suites.backend.fp_region.testbenches.pipe_falu_fmul.transactions import Uop


DYNAMIC_FRM = 0b111


def expected_ctrl_fields(uop: Uop, frm_live: int) -> Dict[str, int]:
    """Expected ``out_ex0_bits_ctrl_*`` fields (suffix-less names)."""
    frm = frm_live & 0b111 if (uop.frm & 0b111) == DYNAMIC_FRM else (uop.frm & 0b111)
    return {
        "robIdx_flag": uop.robIdx_flag & 0x1,
        "robIdx_value": uop.robIdx_value & 0xFF,
        "robIdx_isFormer": uop.robIdx_isFormer & 0x1,
        "uopIdx": uop.uopIdx & 0x7,
        "fuType": uop.fuType & 0xFFFFFFFF,
        "opcode": uop.opcode & 0xFFF,
        "latency": uop.latency & 0x7,
        "fpWen": uop.fpWen & 0x1,
        "pdest": uop.pdest & 0xFF,
        "fflagsWen": uop.fflagsWen & 0x1,
        "frm": frm,
        "src12Rev": uop.src12Rev & 0x1,
    }


def expected_bypass_ctrl_fields(uop: Uop) -> Dict[str, int]:
    """Expected ``out_ex0_bits_bypassCtrl_*`` fields (suffix-less names)."""
    result: Dict[str, int] = {
        "fmaSrc3Wait": uop.fmaSrc3Wait & 0x3,
        "fmaSrc3LoadM4": uop.fmaSrc3LoadM4 & 0x1,
    }
    for source in range(3):
        result["gpRen_%d" % source] = uop.gpRen[source] & 0x1
        result["fpRen_%d" % source] = uop.fpRen[source] & 0x1
        result["vpRen_%d" % source] = uop.vpRen[source] & 0x1
        result["bypassSource_%d_idx" % source] = uop.bypassSource[source] & 0xF
        result["bypassDelay_%d" % source] = uop.bypassDelay[source] & 0x3
    return result


def expected_ex0_dispatch(uop: Uop, frm_live: int) -> Dict[str, int]:
    """Full expected ``out_ex0_bits_*`` mapping keyed by real port name.

    ``out_ex0_bits_data_src_*`` is the *raw* read data carried from
    ``in_is1FpRdDataNext_*`` (R-BYPASS-OBS); it is not the bypass-selected
    operand, which is internal to FEX3 and out of this environment's scope.
    """
    expected: Dict[str, int] = {}
    for name, value in expected_ctrl_fields(uop, frm_live).items():
        expected["out_ex0_bits_ctrl_" + name] = value
    for name, value in expected_bypass_ctrl_fields(uop).items():
        expected["out_ex0_bits_bypassCtrl_" + name] = value
    for source in range(3):
        expected["out_ex0_bits_data_src_%d" % source] = uop.rd_data[source] & 0xFFFFFFFFFFFFFFFF
    return expected


def expected_fp_read_ren(uop: Uop, source: int) -> int:
    """FP-read enable: ``fpRen & bypassDelay[1]``; source 2 adds ``wait==0``.

    ``bypassDelay`` is 2 bits, so ``bypassDelay[1]`` is the high bit; only
    delays 2 and 3 request a fresh FP-register read.
    """
    if not (uop.fpRen[source] & 0x1):
        return 0
    if not ((uop.bypassDelay[source] >> 1) & 0x1):
        return 0
    if source == 2 and (uop.fmaSrc3Wait & 0x3) != 0:
        return 0
    return 1


def expected_fp_read_addr(uop: Uop, source: int) -> int:
    return uop.psrc[source] & 0xFF


SUCCESS_CONSTANT_STAGES = ("is0", "is1")
