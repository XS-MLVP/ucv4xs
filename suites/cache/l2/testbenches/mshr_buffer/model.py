"""Input-history characterization model for the configured MSHRBuffer leaf.

Target: public-9b0eeb0a5 / DefaultConfig, top MSHRBuffer, as identified by
docs/spec/design/mshr_buffer.md. The model consumes only CycleRequest history.
Its physical storage identity is the write/read slot selected from raw 8-bit
request IDs under the inferred leaf rules. It does not represent parent-level
MSHR ownership, allocation, producer legality, response consumption, or reset
isolation.

A line is 512 bits. Each slot has separately known low [255:0] and high
[511:256] half-lines, each 256 bits. A half becomes known only after an input
history writes it. Reset establishes a known all-zero response but does not
establish any slot half as known. A response comparison is limited to the
halves known before the sampled edge; unknown halves remain masked.

Sources: docs/spec/verification/mshr_buffer.md, hardware transactions and phase
table plus fixed input table; docs/spec/design/mshr_buffer.md, inferred
MSHR-WRITE/COLLISION/ADDRESS/READ/RESET characterization. These rules are
recorded as inferred RTL characterization in the current design and
verification specifications; they are not an independent product contract.
All resulting responses and fixed vectors are classified as
design-derived characterization / INCOMPLETE-OPEN. OPEN-DOMAIN-01,
OPEN-OWNER-01, OPEN-RESET-01, and OPEN-EXEC-01 remain unresolved. No DUT handles
or actual outputs enter this model.
"""

from dataclasses import dataclass

from suites.cache.l2.testbenches.mshr_buffer.env.transactions import (
    HALF_MASK, HALF_WIDTH, LINE_MASK, SLOT_COUNT, CycleRequest, FullWrite,
    MaskedWrite, Phase, ReadRequest, ResponseBasis,
)


@dataclass(frozen=True)
class WriteEffect:
    port: str
    slot: int
    half: int
    value: int


@dataclass(frozen=True)
class ExpectedResponse:
    basis: ResponseBasis
    value: int
    mask: int


class MSHRBufferModel:
    """Fold request history into abstract slot contents and response state.

    The storage is represented as one 512-bit value plus a known-bit mask per
    physical slot. This representation follows transaction history and does not
    mirror the RTL's per-slot selection network or register layout.
    """

    def __init__(self):
        self._slots: dict[int, tuple[int, int]] = {}
        self._response = ExpectedResponse(ResponseBasis.RESET_ZERO, 0, LINE_MASK)

    @staticmethod
    def read_slot(raw_id: int) -> int:
        return raw_id % SLOT_COUNT

    def response(self, request: CycleRequest, phase: Phase) -> ExpectedResponse:
        if request.reset:
            return ExpectedResponse(ResponseBasis.RESET_ZERO, 0, LINE_MASK)
        if phase is Phase.EDGE_SETTLED and request.read.valid:
            slot = self.read_slot(request.read.raw_id)
            value, mask = self._slots.get(slot, (0, 0))
            return ExpectedResponse(ResponseBasis.PRE_EDGE_SLOT, value, mask)
        return ExpectedResponse(
            ResponseBasis.HELD_RESPONSE, self._response.value, self._response.mask
        )

    def _write_line(
        self, slot: int, data: int, half_mask: int, port: str,
    ) -> tuple[WriteEffect, ...]:
        value, known_mask = self._slots.get(slot, (0, 0))
        effects = []
        for half in (0, 1):
            if half_mask & (1 << half):
                shift = half * HALF_WIDTH
                half_value = (data >> shift) & HALF_MASK
                bit_mask = HALF_MASK << shift
                value = (value & ~bit_mask) | (half_value << shift)
                known_mask |= bit_mask
                effects.append(WriteEffect(port, slot, half, half_value))
        self._slots[slot] = (value & LINE_MASK, known_mask)
        return tuple(effects)

    def commit(
        self, request: CycleRequest, phase: Phase, expected: ExpectedResponse
    ) -> tuple[WriteEffect, ...]:
        self._response = expected
        if phase is Phase.BETWEEN_EDGES:
            return ()

        effects = []
        w0_slot = request.w0.raw_id if request.w0.valid and request.w0.raw_id < SLOT_COUNT else None
        if w0_slot is not None:
            effects.extend(
                self._write_line(w0_slot, request.w0.data, request.w0.beat_mask, "w0")
            )

        w1_slot = request.w1.raw_id if request.w1.valid and request.w1.raw_id < SLOT_COUNT else None
        if w1_slot is not None and w1_slot != w0_slot:
            effects.extend(self._write_line(w1_slot, request.w1.data, 0b11, "w1"))
        return tuple(effects)


@dataclass(frozen=True)
class CharacterizationVector:
    """Fixed history and independently calculated probe for later model selftests.

    The expected fields are hand-calculated from the stated input history and the
    cited inferred characterization rule. They are not learned from a DUT run.
    """

    name: str
    behavior: str
    history: tuple[CycleRequest, ...]
    probe_index: int
    expected_value: int
    known_mask: int
    wrong_rule: str
    wrong_rule_value: int
    source: str
    wrong_rule_mask: int | None = None
    classification: str = "design-derived characterization / INCOMPLETE-OPEN"


def _repeat_word(word: int) -> int:
    """Repeat a fixed 32-bit input eight times to form one 256-bit half-line."""
    return sum(word << (32 * index) for index in range(8))


def _line(high: int, low: int) -> int:
    """Join a high and low 256-bit half-line into a 512-bit line."""
    return (high << HALF_WIDTH) | low


# These constants reproduce verification/mshr_buffer.md's fixed input table.
# The table defines UT stimulus. Each expected result follows from the named
# input history under the cited inferred rule.
_VECTOR_H = _repeat_word(0x935AC60F)
_VECTOR_L = _repeat_word(0x28D74BE1)
_VECTOR_B = _repeat_word(0x4C1FB769)
_VECTOR_A = _repeat_word(0xE5A3248D)
_VECTOR_D = _repeat_word(0xADC83652)
_VECTOR_C = _repeat_word(0x1739F4B6)
_VECTOR_MASK = LINE_MASK


CHARACTERIZATION_VECTORS = (
    CharacterizationVector(
        name="full_line_half_order",
        behavior="MSHR-WRITE / MSHR-READ",
        history=(
            CycleRequest(w1=FullWrite(True, 3, _line(_VECTOR_H, _VECTOR_L))),
            CycleRequest(read=ReadRequest(True, 3)),
        ),
        probe_index=1,
        expected_value=_line(_VECTOR_H, _VECTOR_L),
        known_mask=_VECTOR_MASK,
        wrong_rule="swap the high and low 256-bit halves",
        wrong_rule_value=_line(_VECTOR_L, _VECTOR_H),
        source="docs/spec/verification/mshr_buffer.md#L31-L43; docs/spec/design/mshr_buffer.md#L43-L46",
    ),
    CharacterizationVector(
        name="masked_high_half_update",
        behavior="MSHR-WRITE",
        history=(
            CycleRequest(w1=FullWrite(True, 3, _line(_VECTOR_H, _VECTOR_L))),
            CycleRequest(w0=MaskedWrite(True, 3, _line(_VECTOR_B, _VECTOR_A), 0b10)),
            CycleRequest(read=ReadRequest(True, 3)),
        ),
        probe_index=2,
        expected_value=_line(_VECTOR_B, _VECTOR_L),
        known_mask=_VECTOR_MASK,
        wrong_rule="reverse the two beat-mask bits",
        wrong_rule_value=_line(_VECTOR_H, _VECTOR_A),
        source="docs/spec/verification/mshr_buffer.md#L31-L43; docs/spec/design/mshr_buffer.md#L43",
    ),
    CharacterizationVector(
        name="same_edge_read_uses_prior_history",
        behavior="MSHR-READ / MSHR-WRITE",
        history=(
            CycleRequest(w1=FullWrite(True, 3, _line(_VECTOR_H, _VECTOR_L))),
            CycleRequest(
                read=ReadRequest(True, 3),
                w0=MaskedWrite(True, 3, _line(_VECTOR_B, _VECTOR_A), 0b10),
            ),
        ),
        probe_index=1,
        expected_value=_line(_VECTOR_H, _VECTOR_L),
        known_mask=_VECTOR_MASK,
        wrong_rule="forward the same-edge high-half write into the read",
        wrong_rule_value=_line(_VECTOR_B, _VECTOR_L),
        source="docs/spec/verification/mshr_buffer.md#L232-L241; docs/spec/design/mshr_buffer.md#L45",
    ),
    CharacterizationVector(
        name="full_width_write_identity",
        behavior="MSHR-ADDRESS",
        history=(
            CycleRequest(w1=FullWrite(True, 3, _line(_VECTOR_H, _VECTOR_L))),
            CycleRequest(w1=FullWrite(True, 0x13, _line(_VECTOR_B, _VECTOR_A))),
            CycleRequest(read=ReadRequest(True, 3)),
        ),
        probe_index=2,
        expected_value=_line(_VECTOR_H, _VECTOR_L),
        known_mask=_VECTOR_MASK,
        wrong_rule="truncate the 8-bit write ID to its low four bits",
        wrong_rule_value=_line(_VECTOR_B, _VECTOR_A),
        source="docs/spec/verification/mshr_buffer.md#L43; docs/spec/design/mshr_buffer.md#L44",
    ),
    CharacterizationVector(
        name="same_slot_zero_mask_collision",
        behavior="MSHR-COLLISION",
        history=(
            CycleRequest(w1=FullWrite(True, 3, _line(_VECTOR_H, _VECTOR_L))),
            CycleRequest(
                w0=MaskedWrite(True, 3, _line(_VECTOR_B, _VECTOR_A), 0),
                w1=FullWrite(True, 3, _line(_VECTOR_D, _VECTOR_C)),
            ),
            CycleRequest(read=ReadRequest(True, 3)),
        ),
        probe_index=2,
        expected_value=_line(_VECTOR_H, _VECTOR_L),
        known_mask=_VECTOR_MASK,
        wrong_rule="let w1 win when the same-slot w0 mask is zero",
        wrong_rule_value=_line(_VECTOR_D, _VECTOR_C),
        source="docs/spec/verification/mshr_buffer.md#L177-L186; docs/spec/design/mshr_buffer.md#L58",
    ),
    CharacterizationVector(
        name="unwritten_slot_is_unknown",
        behavior="MSHR-READ / initialization",
        history=(CycleRequest(read=ReadRequest(True, 6)),),
        probe_index=0,
        expected_value=0,
        known_mask=0,
        wrong_rule="treat an unwritten slot as a known all-zero line",
        wrong_rule_value=0,
        source="docs/spec/verification/mshr_buffer.md#L27-L29; docs/spec/design/mshr_buffer.md#L45-L46",
        wrong_rule_mask=LINE_MASK,
    ),
    CharacterizationVector(
        name="partial_write_knows_only_selected_half",
        behavior="MSHR-WRITE / MSHR-READ / known-bit state",
        history=(
            CycleRequest(w0=MaskedWrite(True, 6, _line(_VECTOR_B, _VECTOR_A), 0b01)),
            CycleRequest(read=ReadRequest(True, 6)),
        ),
        probe_index=1,
        expected_value=_VECTOR_A,
        known_mask=HALF_MASK,
        wrong_rule="treat the unwritten high half as known zero",
        wrong_rule_value=_VECTOR_A,
        source="docs/spec/verification/mshr_buffer.md#L27-L29; docs/spec/design/mshr_buffer.md#L43-L45",
        wrong_rule_mask=LINE_MASK,
    ),
)
