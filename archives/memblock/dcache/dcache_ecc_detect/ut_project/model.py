"""Independent software SECDED model for DCacheEccDetect.

Oracle source and applicability (see ut_project/docs/spec/design/DCacheEccDetect.md):

* The Hamming bit-position mapping and 16-bit data / 5-bit Hamming parity /
  1-bit overall parity layout are inferred from the generated RTL port and
  syndrome masks in the design specification. No authoritative utility.Code or
  dcacheParameters.dataCode definition was supplied with the task, so every
  expected result produced here remains basis=inferred and is not a confirmed
  correctness proof.
* The model is computed only from the request vector and the documented
  SECDED matrix; it never reads DUT internals or actual DUT outputs.
* Encoding is a real SECDED encoder: data bit 0..15 maps to Hamming positions
  3,5,6,7,9,10,11,12,13,14,15,17,18,19,20,21; Hamming parity positions
  1,2,4,8,16 are stored at encoded bits 16..20; encoded bit 21 is the overall
  parity chosen for even total parity. The encoder is independent of the
  generated RTL equations and is also the source of legal codewords used by
  legal stimulus scenarios.
"""

from dataclasses import dataclass
from typing import Iterable, Tuple

from transactions import (
    DATA_WIDTH,
    ENCODED_WIDTH,
    ERROR_MASK_WIDTH,
    ExpectedResult,
)


DATA_HAMMING_POSITIONS: Tuple[int, ...] = (
    3,
    5,
    6,
    7,
    9,
    10,
    11,
    12,
    13,
    14,
    15,
    17,
    18,
    19,
    20,
    21,
)
PARITY_HAMMING_POSITIONS: Tuple[int, ...] = (1, 2, 4, 8, 16)
OVERALL_PARITY_BIT = 21


def parity_xor(value: int) -> int:
    """Return XOR (parity) of all set bits in an unsigned integer."""
    return value.bit_count() & 1


def encode_codeword(data: int) -> int:
    """Encode a 16-bit data value into the inferred 22-bit SECDED codeword."""
    if not isinstance(data, int) or isinstance(data, bool):
        raise TypeError(f"data must be an int, got {type(data).__name__}")
    if data < 0 or data >= (1 << DATA_WIDTH):
        raise ValueError(
            f"data={data} out of range for {DATA_WIDTH}-bit value; refusing truncation"
        )
    encoded = data & 0xFFFF
    for k, hamming_pos in enumerate(PARITY_HAMMING_POSITIONS):
        bit = 0
        for data_bit, data_hamming_pos in enumerate(DATA_HAMMING_POSITIONS):
            if data_hamming_pos & hamming_pos:
                bit ^= (data >> data_bit) & 1
        if bit:
            encoded |= 1 << (DATA_WIDTH + k)
    if parity_xor(encoded) != 0:
        encoded |= 1 << OVERALL_PARITY_BIT
    return encoded & ((1 << ENCODED_WIDTH) - 1)


def flip_bits(codeword: int, bit_positions: Iterable[int]) -> int:
    """Flip the given encoded bit positions on a 22-bit codeword."""
    if not isinstance(codeword, int) or isinstance(codeword, bool):
        raise TypeError("codeword must be an int")
    if codeword < 0 or codeword >= (1 << ENCODED_WIDTH):
        raise ValueError("codeword out of range for 22-bit encoded field")
    result = codeword
    seen = set()
    for pos in bit_positions:
        if not isinstance(pos, int) or isinstance(pos, bool):
            raise TypeError(f"bit position must be int, got {type(pos).__name__}")
        if pos < 0 or pos >= ENCODED_WIDTH:
            raise ValueError(f"bit position {pos} out of range [0, {ENCODED_WIDTH - 1}]")
        if pos in seen:
            raise ValueError(f"duplicate flip bit position {pos}")
        seen.add(pos)
        result ^= 1 << pos
    return result


def syndrome_and_overall_parity(encoded: int) -> Tuple[int, int]:
    """Compute inferred syndrome value and overall XOR parity from a codeword."""
    if encoded < 0 or encoded >= (1 << ENCODED_WIDTH):
        raise ValueError("encoded value out of range for 22-bit field")
    syndrome = 0
    for data_bit, hamming_pos in enumerate(DATA_HAMMING_POSITIONS):
        if (encoded >> data_bit) & 1:
            syndrome ^= hamming_pos
    for k, hamming_pos in enumerate(PARITY_HAMMING_POSITIONS):
        if (encoded >> (DATA_WIDTH + k)) & 1:
            syndrome ^= hamming_pos
    return syndrome, parity_xor(encoded)


def data_mask_for_syndrome(syndrome: int) -> int:
    """Map a correctable syndrome to the 16-bit data error mask (one-hot or 0)."""
    for data_bit, hamming_pos in enumerate(DATA_HAMMING_POSITIONS):
        if syndrome == hamming_pos:
            return 1 << data_bit
    return 0


@dataclass(frozen=True)
class SECDEDModel:
    """Independent SECDED decode oracle with inferred basis.

    decode(encoded, valid) returns ExpectedResult with:
    * valid=0: error_mask=0, correctable=0, uncorrectable=0 (valid gate);
    * valid=1, odd overall parity: correctable=1, uncorrectable=0 and the
      data mask derived from the syndrome;
    * valid=1, even overall parity: correctable=0, uncorrectable=1 iff
      syndrome != 0, error_mask=0.
    """

    basis: str = "inferred"
    source: str = "docs/spec/design/DCacheEccDetect.md#候选功能行为清单"

    def decode(self, encoded: int, valid: int) -> ExpectedResult:
        if valid not in (0, 1):
            raise ValueError(f"valid must be 0 or 1, got {valid!r}")
        if encoded < 0 or encoded >= (1 << ENCODED_WIDTH):
            raise ValueError(
                f"encoded={encoded} out of range for {ENCODED_WIDTH}-bit field"
            )
        if valid == 0:
            return ExpectedResult(error_mask=0, correctable=0, uncorrectable=0)
        syndrome, overall = syndrome_and_overall_parity(encoded)
        if overall == 1:
            return ExpectedResult(
                error_mask=data_mask_for_syndrome(syndrome),
                correctable=1,
                uncorrectable=0,
            )
        if syndrome != 0:
            return ExpectedResult(error_mask=0, correctable=0, uncorrectable=1)
        return ExpectedResult(error_mask=0, correctable=0, uncorrectable=0)

    def expected_no_error_codeword(self, data: int) -> int:
        """Return the legal codeword for data (no injected error)."""
        return encode_codeword(data)
