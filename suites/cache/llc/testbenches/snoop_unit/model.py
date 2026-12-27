"""Schema-2 model responsibility export for SnoopUnit.

The registered project keeps the candidate implementation in :mod:`env.oracle`.
This module exposes the canonical responsibility path without duplicating or
altering the model logic.
"""

from suites.cache.llc.testbenches.snoop_unit.env.oracle import (
    ACK_OPCODE,
    MATCH_OPCODES,
    SLOT_COUNT,
    BufferSlot,
    ReferenceModel,
)

__all__ = [
    "ACK_OPCODE",
    "MATCH_OPCODES",
    "SLOT_COUNT",
    "BufferSlot",
    "ReferenceModel",
]
