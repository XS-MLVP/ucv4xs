"""Transaction types, strict legal-domain checks and API receipts for Trace.

The Trace producer contract is a contiguous ROB valid prefix (``valid_i``
implies ``valid_{i-1}``), with payload stable while valid.  These types reject
out-of-width encodings, non-prefix input, unknown keys and missing required
fields at the environment boundary instead of letting a malformed request
reach the DUT.  They are not an RTL model.

The receipt types keep four states distinct:

* ``offered`` -- the legal request was emitted into the Execution;
* ``accepted`` -- the independent model's group obligation at that edge;
* ``responded`` -- the actual pcMem/encoder/commit snapshot was observed and
  compared with the independent expected snapshot;
* ``completed``/``outstanding`` -- both output sides saw the group, or the
  obligation is still open for ``finish`` to settle.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

BLOCK_COUNT = 8
OUTPUT_SLOTS = 3

FIELD_WIDTHS = {
    "valid": 1,
    "ftqIdx": 6,
    "ftqOffset": 5,
    "itype": 4,
    "iretire": 5,
    "ilastsize": 1,
}

ROB_BLOCK_FIELDS = (
    "valid",
    "ftqIdx",
    "ftqOffset",
    "itype",
    "iretire",
    "ilastsize",
)

REQUEST_FIELDS = ("blocks", "enable", "stall")

PC_SLOT_FIELDS = ("valid", "ftqIdx")

ENCODER_SLOT_FIELDS = (
    "valid",
    "ftqOffset",
    "itype",
    "iretire",
    "ilastsize",
)

GROUP_FIELD_WIDTHS = {
    "ftqIdx": 6,
    "ftqOffset": 5,
    "itype": 4,
    "iretire": 8,
    "ilastsize": 1,
}


def _require_int(name: str, value: int) -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        raise TypeError(f"{name} must be an integer")
    return value


def _check_width(name: str, value: int, width: int) -> int:
    _require_int(name, value)
    if value < 0 or value >= (1 << width):
        raise ValueError(f"{name}={value} does not fit {width} bit(s)")
    return value


def _check_nonnegative(name: str, value: int) -> int:
    _require_int(name, value)
    if value < 0:
        raise ValueError(f"{name}={value} must be nonnegative")
    return value


def _require_exact_fields(mapping, allowed, where: str) -> None:
    """Reject unknown keys and missing required fields at the boundary."""
    if not isinstance(mapping, Mapping):
        raise TypeError(f"{where} must be a mapping")
    keys = set(mapping)
    unknown = sorted(keys - set(allowed))
    missing = sorted(set(allowed) - keys)
    if unknown:
        raise ValueError(f"{where} has unknown field(s): {', '.join(unknown)}")
    if missing:
        raise ValueError(
            f"{where} is missing required field(s): {', '.join(missing)}"
        )


def _coerce_block(block, where: str) -> "RobBlock":
    if isinstance(block, RobBlock):
        return block
    if isinstance(block, Mapping):
        return RobBlock.from_mapping(block, where)
    raise TypeError(f"{where} must be a RobBlock or a mapping")


@dataclass(frozen=True)
class RobBlock:
    """One ROB commit block as presented on ``rob.blocks[i]``."""

    valid: int
    ftqIdx: int
    ftqOffset: int
    itype: int
    iretire: int
    ilastsize: int

    def __post_init__(self) -> None:
        for name in ROB_BLOCK_FIELDS:
            _check_width(name, getattr(self, name), FIELD_WIDTHS[name])

    @classmethod
    def from_mapping(cls, mapping, where: str = "RobBlock") -> "RobBlock":
        _require_exact_fields(mapping, ROB_BLOCK_FIELDS, where)
        return cls(**{name: mapping[name] for name in ROB_BLOCK_FIELDS})

    def as_dict(self) -> dict:
        return {
            "valid": self.valid,
            "ftqIdx": self.ftqIdx,
            "ftqOffset": self.ftqOffset,
            "itype": self.itype,
            "iretire": self.iretire,
            "ilastsize": self.ilastsize,
        }


def idle_block() -> RobBlock:
    return RobBlock(0, 0, 0, 0, 0, 0)


def valid_block(
    ftqIdx: int,
    ftqOffset: int,
    itype: int,
    iretire: int,
    ilastsize: int,
) -> RobBlock:
    return RobBlock(1, ftqIdx, ftqOffset, itype, iretire, ilastsize)


def validate_prefix(blocks) -> tuple:
    """Reject a non-prefix ROB valid pattern (out of the producer contract)."""
    blocks = tuple(
        _coerce_block(block, f"rob.blocks[{index}]")
        for index, block in enumerate(blocks)
    )
    if len(blocks) != BLOCK_COUNT:
        raise ValueError(f"rob.blocks must contain {BLOCK_COUNT} entries")
    seen_invalid = False
    for index, block in enumerate(blocks):
        if block.valid:
            if seen_invalid:
                raise ValueError(
                    "non-contiguous ROB valid prefix: valid block after an "
                    f"invalid block at index {index}"
                )
        else:
            seen_invalid = True
    return blocks


@dataclass(frozen=True)
class InputRequest:
    """One cycle of ROB blocks plus live encoder controls.

    All three fields are required.  Use ``idle_request`` or
    ``request_with_blocks`` for sanctioned construction; a missing field is a
    boundary error rather than a silent zero fill.
    """

    blocks: tuple
    enable: int
    stall: int

    def __post_init__(self) -> None:
        object.__setattr__(self, "blocks", validate_prefix(self.blocks))
        _check_width("encoder.enable", self.enable, FIELD_WIDTHS["valid"])
        _check_width("encoder.stall", self.stall, FIELD_WIDTHS["valid"])

    @classmethod
    def from_mapping(cls, mapping, where: str = "InputRequest") -> "InputRequest":
        _require_exact_fields(mapping, REQUEST_FIELDS, where)
        blocks = tuple(
            _coerce_block(block, f"{where}.blocks[{index}]")
            for index, block in enumerate(mapping["blocks"])
        )
        return cls(blocks=blocks, enable=mapping["enable"], stall=mapping["stall"])

    def as_drive_value(self) -> dict:
        return {
            "encoder": {"enable": self.enable, "stall": self.stall},
            "rob": {"blocks": [block.as_dict() for block in self.blocks]},
        }


def idle_request(enable: int = 1, stall: int = 0) -> InputRequest:
    return InputRequest(
        blocks=tuple(idle_block() for _ in range(BLOCK_COUNT)),
        enable=enable,
        stall=stall,
    )


def request_with_blocks(blocks, enable: int = 1, stall: int = 0) -> InputRequest:
    """Build a request from a legal prefix and pad only the invalid tail.

    The padded tail is the contract's don't-care invalid tail, not a silent
    fill of missing necessary fields.  A prefix longer than ``BLOCK_COUNT`` is
    rejected.
    """
    blocks = tuple(
        _coerce_block(block, f"offered block[{index}]")
        for index, block in enumerate(blocks)
    )
    if len(blocks) > BLOCK_COUNT:
        raise ValueError(f"at most {BLOCK_COUNT} ROB blocks may be offered")
    if len(blocks) < BLOCK_COUNT:
        blocks = blocks + tuple(idle_block() for _ in range(BLOCK_COUNT - len(blocks)))
    return InputRequest(blocks=blocks, enable=enable, stall=stall)


@dataclass(frozen=True)
class TraceGroup:
    """One formed group with its environment identity and merged fields."""

    group_id: int
    ftqIdx: int
    ftqOffset: int
    itype: int
    iretire: int
    ilastsize: int

    def __post_init__(self) -> None:
        _check_nonnegative("group_id", self.group_id)
        for name, width in GROUP_FIELD_WIDTHS.items():
            _check_width(name, getattr(self, name), width)

    def pc_fields(self) -> dict:
        return {"valid": 1, "ftqIdx": self.ftqIdx}

    def encoder_fields(self) -> dict:
        return {
            "valid": 1,
            "ftqOffset": self.ftqOffset,
            "itype": self.itype,
            "iretire": self.iretire,
            "ilastsize": self.ilastsize,
        }


ZERO_PC_SLOT = {"valid": 0, "ftqIdx": 0}
ZERO_ENCODER_SLOT = {
    "valid": 0,
    "ftqOffset": 0,
    "itype": 0,
    "iretire": 0,
    "ilastsize": 0,
}


def _validate_slots(slots, fields, where: str) -> tuple:
    slots = tuple(slots)
    if len(slots) != OUTPUT_SLOTS:
        raise ValueError(f"{where} must contain {OUTPUT_SLOTS} slots")
    for index, slot in enumerate(slots):
        _require_exact_fields(slot, fields, f"{where}[{index}]")
    return slots


@dataclass(frozen=True)
class OutputCycle:
    """Immutable monitor snapshot of the three pcMem/encoder slots and commit."""

    tick: int
    reset: int
    pcMem: tuple
    encoder: tuple
    commit: int

    def __post_init__(self) -> None:
        _check_nonnegative("tick", self.tick)
        _check_width("reset", self.reset, FIELD_WIDTHS["valid"])
        _check_width("commit", self.commit, FIELD_WIDTHS["valid"])
        object.__setattr__(
            self, "pcMem", _validate_slots(self.pcMem, PC_SLOT_FIELDS, "pcMem.blocks")
        )
        object.__setattr__(
            self,
            "encoder",
            _validate_slots(self.encoder, ENCODER_SLOT_FIELDS, "encoder.blocks"),
        )


@dataclass(frozen=True)
class ExpectedCycle:
    """Independent model prediction for one pre-edge snapshot."""

    tick: int
    pcMem: tuple
    encoder: tuple
    commit: int
    pc_groups: tuple
    enc_groups: tuple

    def __post_init__(self) -> None:
        _check_nonnegative("tick", self.tick)
        _check_width("commit", self.commit, FIELD_WIDTHS["valid"])
        object.__setattr__(
            self, "pcMem", _validate_slots(self.pcMem, PC_SLOT_FIELDS, "pcMem.blocks")
        )
        object.__setattr__(
            self,
            "encoder",
            _validate_slots(self.encoder, ENCODER_SLOT_FIELDS, "encoder.blocks"),
        )
        for name in ("pc_groups", "enc_groups"):
            groups = tuple(getattr(self, name))
            if len(groups) != OUTPUT_SLOTS:
                raise ValueError(f"{name} must contain {OUTPUT_SLOTS} entries")
            for index, group_id in enumerate(groups):
                if group_id is not None:
                    _check_nonnegative(f"{name}[{index}]", group_id)
            object.__setattr__(self, name, groups)


@dataclass(frozen=True)
class OfferReceipt:
    """Distinct state view returned by one ``offer`` call.

    ``offered_blocks`` counts the emitted valid blocks.  ``captured_blocks``
    is the independent model's ingress obligation for the request at this
    edge (input capture), not a group acceptance.  ``accepted_groups`` and
    ``accepted_ids`` are groups formed at this edge from the previously
    captured ingress; they are obligations, not proof of completion.
    ``snapshot`` is the actual observed pre-edge output.
    ``responded_ids``/``completed_ids``/``outstanding_ids`` are the ledger
    state after comparing that snapshot.
    """

    request: InputRequest
    offered_blocks: int
    captured_blocks: int
    accepted_groups: tuple
    accepted_ids: tuple
    snapshot: OutputCycle
    responded_ids: tuple
    completed_ids: tuple
    outstanding_ids: tuple


__all__ = [
    "BLOCK_COUNT",
    "OUTPUT_SLOTS",
    "FIELD_WIDTHS",
    "ROB_BLOCK_FIELDS",
    "REQUEST_FIELDS",
    "PC_SLOT_FIELDS",
    "ENCODER_SLOT_FIELDS",
    "GROUP_FIELD_WIDTHS",
    "RobBlock",
    "idle_block",
    "valid_block",
    "validate_prefix",
    "InputRequest",
    "idle_request",
    "request_with_blocks",
    "TraceGroup",
    "ZERO_PC_SLOT",
    "ZERO_ENCODER_SLOT",
    "OutputCycle",
    "ExpectedCycle",
    "OfferReceipt",
]
