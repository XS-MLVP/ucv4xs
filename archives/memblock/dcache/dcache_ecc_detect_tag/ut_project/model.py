"""Independent candidate SECDED oracle for DCacheEccDetect_160.

Basis: inferred. The source workspace provides no independent tagCode/Code
specification (results/input_inventory.json document_mode=derive, documents={}).
This model implements the candidate column convention recorded in the design
specification (data columns 3..42 excluding powers of two; Hamming parity
columns 1,2,4,8,16,32; encoded[42] total parity only). It computes P and S from
the mathematical column table instead of copying the generated RTL mask
equations, and never reads DUT internals or actual outputs.

Because the convention itself is inferred from generated RTL, agreement only
shows conformance to the candidate definition, not independent correctness.
"""

from __future__ import annotations

from transactions import (
    DATA_BITS,
    ENCODED_BITS,
    OVERALL_BIT,
    EccResponse,
)

# Candidate data column map: all non-power-of-two columns 1..42 in ascending
# order for data bits 0..35.
DATA_COLUMNS: tuple[int, ...] = tuple(
    column for column in range(3, OVERALL_BIT + 1) if column & (column - 1)
)
PARITY_COLUMNS: tuple[int, ...] = (1, 2, 4, 8, 16, 32)

assert len(DATA_COLUMNS) == DATA_BITS
assert len(PARITY_COLUMNS) == 6
assert len(set(DATA_COLUMNS) | set(PARITY_COLUMNS)) == 42


def bit_parity(value: int) -> int:
    """Total parity of an integer bit pattern (XOR of all bits)."""
    return value.bit_count() & 1


def syndrome(encoded: int) -> int:
    """6-bit syndrome from the candidate column table."""
    value = 0
    for index, column in enumerate(DATA_COLUMNS):
        if (encoded >> index) & 1:
            value ^= column
    for index, column in enumerate(PARITY_COLUMNS):
        if (encoded >> (DATA_BITS + index)) & 1:
            value ^= column
    return value


def mask_for_syndrome(syndrome_value: int) -> int:
    """Map a syndrome to the 36-bit one-hot data mask (zero if not a data column)."""
    for index, column in enumerate(DATA_COLUMNS):
        if syndrome_value == column:
            return 1 << index
    return 0


def predict_response(valid: int, encoded: int) -> EccResponse:
    """Predict the three outputs from the candidate SECDED definition."""
    if valid == 0:
        return EccResponse(0, 0, 0)
    total_parity = bit_parity(encoded)
    syndrome_value = syndrome(encoded)
    if total_parity == 1:
        return EccResponse(mask_for_syndrome(syndrome_value), 1, 0)
    if syndrome_value != 0:
        return EccResponse(0, 0, 1)
    return EccResponse(0, 0, 0)


def encode_data(data: int) -> int:
    """Encode 36 data bits into a candidate no-error 43-bit codeword (P=0,S=0)."""
    if not 0 <= data < (1 << DATA_BITS):
        raise ValueError(f"data out of 36-bit range: {data:#x}")
    syndrome_value = 0
    for index, column in enumerate(DATA_COLUMNS):
        if (data >> index) & 1:
            syndrome_value ^= column
    encoded = data
    for index, column in enumerate(PARITY_COLUMNS):
        if (syndrome_value >> index) & 1:
            encoded |= 1 << (DATA_BITS + index)
    if bit_parity(encoded) == 1:
        encoded |= 1 << OVERALL_BIT
    return encoded


def apply_error_vector(codeword: int, error_vector: int) -> int:
    """Return codeword XOR error_vector (the stimulus actually driven on io_encoded)."""
    if not 0 <= error_vector < (1 << ENCODED_BITS):
        raise ValueError(f"error_vector out of 43-bit range: {error_vector:#x}")
    return codeword ^ error_vector
