"""Stable transaction contracts for the real FusionDecoder port surface.

Traceability (verification spec ``docs/spec/verification/FusionDecoder.md``):

- request construction and legal-domain validation:
  ``R-ACCEPT`` / ``C-ACCEPT`` / ``S-ACCEPT`` and
  ``R-CAPTURE`` / ``C-CAPTURE`` / ``S-CAPTURE``.
- acceptance: ``R-ACCEPT`` / ``C-ACCEPT`` / ``S-ACCEPT``; an offered pair is
  accepted exactly on the rising edge where both slot valid levels and the
  pair ready level are high.  A ``ready=0`` offer is a legal wait, not a fire.
- response: ``R-CLEAR`` / ``C-CLEAR`` / ``S-CLEAR``; the response is the
  latched state visible one register cycle after the acceptance edge and is
  not a second ready/valid handshake.  The DUT has no output ready.
- completion: each accepted transaction owes exactly one later response
  observation; a rejected/waiting offer owes no response.  ``finish`` settles
  this obligation and never invents responses or reset.

The minimal legal transaction is
``InstructionPair(pair=0, first_word=<32-bit>, second_word=<32-bit>)``.
``ready`` defaults to 1 (accept), ``dec_optype`` to a legal 12-bit 0 and
``disable_fusion`` to 0; only the pair identity and the two raw instruction
words are required.  Payload words are opaque 32-bit bytes at this boundary:
ISA legality and full decode belong to the upstream producer and are out of
this DUT's responsibility, so this module never zero-fills a missing payload
and never treats an illegal upstream probe as a normal function input.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping


class TransactionContractError(ValueError):
    """Raised when a transaction violates the declared legal input domain."""


PAIR_ALLOWED_KEYS = frozenset(
    {
        "pair",
        "first_word",
        "second_word",
        "ready",
        "dec_optype",
        "disable_fusion",
    }
)
PAIR_REQUIRED_KEYS = frozenset({"pair", "first_word", "second_word"})


def _check_range(name: str, value, low: int, high: int) -> None:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TransactionContractError(
            f"{name} must be an integer, got {type(value).__name__}"
        )
    if not low <= value <= high:
        raise TransactionContractError(
            f"{name} must be in {low}..{high}, got {value!r}"
        )


def _check_width(name: str, value, width: int) -> None:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TransactionContractError(
            f"{name} must be an integer, got {type(value).__name__}"
        )
    if not 0 <= value < (1 << width):
        raise TransactionContractError(
            f"{name} must be an unsigned {width}-bit value, got {value!r}"
        )


def _check_level(name: str, value) -> None:
    if value not in (0, 1, False, True):
        raise TransactionContractError(
            f"{name} must be a 0/1 level, got {value!r}"
        )


@dataclass(frozen=True)
class InstructionFields:
    """Standard RISC-V field split of one raw instruction word.

    This is an independent decode of the driven bytes, not a DUT output.  It
    supports later expected predicates (``rd``, ``rs1``, ``rs2``) without
    reading RTL or the DUT.
    """

    opcode: int
    rd: int
    funct3: int
    rs1: int
    rs2: int
    funct7: int


def decode_instruction(word: int) -> InstructionFields:
    """Decode the raw 32-bit word with the architectural bit positions."""

    _check_width("instruction word", word, 32)
    return InstructionFields(
        opcode=word & 0x7F,
        rd=(word >> 7) & 0x1F,
        funct3=(word >> 12) & 0x7,
        rs1=(word >> 15) & 0x1F,
        rs2=(word >> 20) & 0x1F,
        funct7=(word >> 25) & 0x7F,
    )


@dataclass(frozen=True)
class InstructionPair:
    """One offered adjacent instruction pair for slots ``pair`` / ``pair+1``.

    Both slot valid levels are implied high by this transaction; the pair is
    accepted iff ``ready == 1`` on the acceptance edge.  ``reset`` is not part
    of this transaction because reset is an environment operation, not a pair
    fire.
    """

    pair: int
    first_word: int
    second_word: int
    ready: int = 1
    dec_optype: int = 0
    disable_fusion: int = 0

    def __post_init__(self) -> None:
        _check_range("pair", self.pair, 0, 6)
        _check_width("first_word", self.first_word, 32)
        _check_width("second_word", self.second_word, 32)
        _check_level("ready", self.ready)
        _check_width("dec_optype", self.dec_optype, 12)
        _check_level("disable_fusion", self.disable_fusion)

    @classmethod
    def from_mapping(cls, mapping: Mapping) -> "InstructionPair":
        """Build from a mapping, rejecting unknown and missing keys.

        No key is silently ignored and no required payload is filled with a
        default zero.  Optional protocol fields use their documented legal
        defaults only when the caller omits them explicitly.
        """

        if not isinstance(mapping, Mapping):
            raise TransactionContractError(
                f"pair transaction mapping must be a mapping, got {type(mapping).__name__}"
            )
        keys = set(mapping)
        unknown = keys - PAIR_ALLOWED_KEYS
        if unknown:
            raise TransactionContractError(
                f"unknown pair transaction keys: {sorted(unknown)}"
            )
        missing = PAIR_REQUIRED_KEYS - keys
        if missing:
            raise TransactionContractError(
                f"missing pair transaction keys: {sorted(missing)}"
            )
        return cls(**{key: mapping[key] for key in keys})

    @property
    def first_fields(self) -> InstructionFields:
        return decode_instruction(self.first_word)

    @property
    def second_fields(self) -> InstructionFields:
        return decode_instruction(self.second_word)

def expected_acceptance(request: InstructionPair) -> bool:
    """Independent acceptance predicate: both slots valid and ready high."""

    return request.ready == 1


def expected_acceptance_pairs(request: InstructionPair) -> tuple:
    """Independent set of pairs that must fire for this offered transaction."""

    return (request.pair,) if expected_acceptance(request) else ()


@dataclass(frozen=True)
class PairOffer:
    """Receipt for request emission: the driver has emitted the legal cycle."""

    uid: int
    request: InstructionPair
    emitted: bool = True


@dataclass(frozen=True)
class PairAcceptance:
    """Observed acceptance edge for one offered transaction."""

    uid: int
    request: InstructionPair
    snapshot: Any
    accepted_pairs: tuple

    @property
    def accepted(self) -> bool:
        return self.request.pair in self.accepted_pairs

    @property
    def expected_accepted(self) -> bool:
        return expected_acceptance(self.request)


@dataclass(frozen=True)
class PairResponse:
    """Observed response one register cycle after the acceptance edge."""

    uid: int
    request: InstructionPair
    snapshot: Any

    @property
    def pair(self) -> int:
        return self.request.pair

    @property
    def clear_slot(self) -> int:
        return int(self.snapshot.outputs["clear"][f"clear{self.pair + 1}"])

    @property
    def out_valid(self) -> int:
        return int(self.snapshot.outputs["out"][f"out{self.pair}"]["valid"])

    @property
    def out(self) -> Mapping:
        return self.snapshot.outputs["out"][f"out{self.pair}"]

    @property
    def info(self) -> Mapping:
        return self.snapshot.outputs["info"][f"info{self.pair}"]

    @property
    def valid_matches_clear(self) -> bool:
        """Structural response invariant: fused out_valid equals clear.slot(i+1)."""

        return self.out_valid == self.clear_slot


TRACEABILITY = {
    "InstructionPair": {
        "requirements": ("R-ACCEPT", "R-CAPTURE"),
        "checkpoints": ("C-ACCEPT", "C-CAPTURE"),
        "scenarios": ("S-ACCEPT", "S-CAPTURE"),
        "observation": "input slot valid levels and pair ready level at the acceptance edge",
    },
    "PairAcceptance": {
        "requirements": ("R-ACCEPT",),
        "checkpoints": ("C-ACCEPT",),
        "scenarios": ("S-ACCEPT",),
        "observation": "accepted pair set derived from the same rising-edge snapshot",
    },
    "PairResponse": {
        "requirements": ("R-CLEAR", "R-REPLACE-FUTYPE", "R-REPLACE-FUOPTYPE"),
        "checkpoints": ("C-CLEAR", "C-REPLACE-FUTYPE", "C-REPLACE-FUOPTYPE"),
        "scenarios": ("S-CLEAR-OVERLAP", "S-CLEAR-NONOVERLAP", "S-EMPTY"),
        "observation": "clear.slot(i+1), fused.sloti out_valid and payload one register cycle after acceptance",
    },
}


__all__ = [
    "InstructionFields",
    "InstructionPair",
    "PairAcceptance",
    "PairOffer",
    "PairResponse",
    "PAIR_ALLOWED_KEYS",
    "PAIR_REQUIRED_KEYS",
    "TRACEABILITY",
    "TransactionContractError",
    "decode_instruction",
    "expected_acceptance",
    "expected_acceptance_pairs",
]
