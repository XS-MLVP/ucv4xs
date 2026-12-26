"""Minimal legal transactions and independent expected criteria for API tests.

Scope: basic transaction API tests only (stage 9/12).  The payloads are
explicit complete candidate transactions within the exported port widths;
R-LEGAL-DOMAIN is not confirmed by an independent producer contract, so these
values are inferred, not a claim of the full legal input domain.

The expected fields are fixed answers / simple properties derived from
docs/spec/design/LoadUnitS0.md (R-LANE-ENTR, R-LANE-FIELDS, R-LANE-LDIN) and
docs/spec/verification/LoadUnitS0.md (S-LANE-ENTR, S-HANDSHAKE, S-REG-PIPEOUT).
They never read DUT outputs or internal wires.  Full field comparison for all
scenarios remains the responsibility of later test/model stages.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping

from transactions import LaneRequest

_ORACLE_BASIS = (
    "inferred: design/LoadUnitS0.md R-LANE-ENTR/R-LANE-FIELDS/R-LANE-LDIN; "
    "verification/LoadUnitS0.md S-LANE-ENTR/S-HANDSHAKE/S-REG-PIPEOUT"
)


@dataclass(frozen=True, slots=True)
class MinimalLegalCase:
    """One minimal legal request plus its independent expected pipeOut fields."""

    name: str
    scenario: str
    requirement: str
    request: LaneRequest
    expected: Mapping[str, int]
    oracle_basis: str = _ORACLE_BASIS


def _case(
    name: str,
    lane: str,
    *,
    scenario: str,
    requirement: str,
    overrides: Mapping[str, int],
    expected: Mapping[str, int],
) -> MinimalLegalCase:
    request = LaneRequest.minimal(lane, **dict(overrides))
    return MinimalLegalCase(
        name=name,
        scenario=scenario,
        requirement=requirement,
        request=request,
        expected=MappingProxyType(dict(expected)),
    )


MINIMAL_LEGAL_CASES: tuple[MinimalLegalCase, ...] = (
    _case(
        "unalign_tail_min",
        "unalign_tail",
        scenario="S-LANE-ENTR",
        requirement="R-LANE-ENTR",
        overrides={
            "uop_robIdx_value": 0x11,
            "vaddr": 0x40,
            "fullva": 0x40,
            "mask": 0x0F,
            "paddr": 0x30,
        },
        expected={
            "entrance": 0x01,
            "size": 4,
            "noQuery": 0,
            "align": 0,
            "unalignHead": 0,
            "vaddr": 0x40,
            "fullva": 0x40,
            "mask": 0x0F,
            "paddr": 0x30,
            "accessType_instrType": 0,
            "accessType_pftType": 0,
            "accessType_pftCoh": 0,
            "uop_robIdx_value": 0x11,
            "mshrId": 0,
            "replayQueueIdx": 0,
            "uncacheReplay": 0,
            "ncReplay": 0,
        },
    ),
    _case(
        "replay_hi_min",
        "replay",
        scenario="S-LANE-ENTR",
        requirement="R-LANE-ENTR",
        overrides={
            "entrance": 0x02,
            "uop_robIdx_value": 0x12,
            "vaddr": 0x80,
            "fullva": 0x80,
            "size": 0,
            "mask": 0x01,
        },
        expected={
            "entrance": 0x02,
            "size": 0,
            "noQuery": 0,
            "align": 1,
            "unalignHead": 0,
            "vaddr": 0x80,
            "fullva": 0x80,
            "mask": 0x01,
            "paddr": 0,
            "accessType_instrType": 0,
            "accessType_pftType": 0,
            "accessType_pftCoh": 0,
            "uop_robIdx_value": 0x12,
            "mshrId": 0,
            "replayQueueIdx": 0,
            "uncacheReplay": 0,
            "ncReplay": 0,
        },
    ),
    _case(
        "replay_lo_min",
        "replay",
        scenario="S-LANE-ENTR",
        requirement="R-LANE-ENTR",
        overrides={
            "entrance": 0x00,
            "uop_robIdx_value": 0x13,
            "vaddr": 0x100,
            "fullva": 0x100,
            "size": 0,
            "mask": 0x01,
        },
        expected={
            "entrance": 0x08,
            "size": 0,
            "noQuery": 0,
            "align": 1,
            "unalignHead": 0,
            "vaddr": 0x100,
            "fullva": 0x100,
            "mask": 0x01,
            "paddr": 0,
            "accessType_instrType": 0,
            "accessType_pftType": 0,
            "accessType_pftCoh": 0,
            "uop_robIdx_value": 0x13,
            "mshrId": 0,
            "replayQueueIdx": 0,
            "uncacheReplay": 0,
            "ncReplay": 0,
        },
    ),
    _case(
        "fast_replay_min",
        "fast_replay",
        scenario="S-LANE-ENTR",
        requirement="R-LANE-ENTR",
        overrides={
            "entrance": 0x13,
            "uop_robIdx_value": 0x14,
            "vaddr": 0x200,
            "fullva": 0x200,
            "size": 0,
            "mask": 0x01,
            "paddr": 0x50,
        },
        expected={
            "entrance": 0x17,
            "size": 0,
            "noQuery": 1,
            "align": 1,
            "unalignHead": 0,
            "vaddr": 0x200,
            "fullva": 0x200,
            "mask": 0x01,
            "paddr": 0x50,
            "accessType_instrType": 0,
            "accessType_pftType": 0,
            "accessType_pftCoh": 0,
            "uop_robIdx_value": 0x14,
            "mshrId": 0,
            "replayQueueIdx": 0,
            "uncacheReplay": 0,
            "ncReplay": 0,
        },
    ),
    _case(
        "ldin_min",
        "ldin",
        scenario="S-LANE-ENTR",
        requirement="R-LANE-ENTR",
        overrides={
            "src_0": 0x1000,
            "imm": 0x10,
            "fuOpType": 0x2,
            "robIdx_value": 0x15,
            "lqIdx_value": 0x16,
            "pdest": 0x17,
        },
        expected={
            "entrance": 0x40,
            "size": 1,
            "mask": 0x3,
            "vaddr": 0x1010,
            "fullva": 0x1010,
            "paddr": 0,
            "mshrId": 0,
            "noQuery": 0,
            "replayQueueIdx": 0,
            "uncacheReplay": 0,
            "ncReplay": 0,
            "align": 1,
            "unalignHead": 0,
            "accessType_instrType": 1,
            "accessType_pftType": 2,
            "accessType_pftCoh": 0,
            "uop_fuOpType": 0x2,
            "uop_robIdx_value": 0x15,
            "uop_lqIdx_value": 0x16,
            "uop_pdest": 0x17,
            "uop_exceptionVec_23": 0,
            "uop_exceptionVec_19": 0,
            "uop_exceptionVec_15": 0,
            "uop_exceptionVec_7": 0,
            "uop_exceptionVec_6": 0,
        },
    ),
)

MINIMAL_CASES_BY_NAME: Mapping[str, MinimalLegalCase] = MappingProxyType(
    {case.name: case for case in MINIMAL_LEGAL_CASES}
)


def get_minimal_case(name: str) -> MinimalLegalCase:
    try:
        return MINIMAL_CASES_BY_NAME[name]
    except KeyError as error:
        raise KeyError(f"unknown minimal legal case {name!r}") from error
