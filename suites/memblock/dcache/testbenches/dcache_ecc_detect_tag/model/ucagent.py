"""Independent SECDED model for DCacheEccDetect_160.

The bit layout is the inferred Hamming arrangement documented in the design
spec: 36 data bits occupy non-power-of-two positions 3..42, six Hamming check
bits occupy positions 1/2/4/8/16/32, and bit 42 of the encoded word is the
overall parity bit.  This module builds and checks codewords from positional
Hamming rules; it does not read the DUT or copy the RTL parity masks.
"""

from dataclasses import dataclass

DATA_WIDTH = 36
ENCODED_WIDTH = 43
OVERALL_BIT = 42

CHECK_POSITIONS = (1, 2, 4, 8, 16, 32)
CHECK_POSITION_BY_ENCODED_BIT = {
    36: 1,
    37: 2,
    38: 4,
    39: 8,
    40: 16,
    41: 32,
}
DATA_POSITIONS = tuple(
    position for position in range(3, 43) if position & (position - 1)
)
DATA_INDEX_BY_POSITION = {
    position: index for index, position in enumerate(DATA_POSITIONS)
}
POSITION_BY_ENCODED_BIT = {
    **{index: position for index, position in enumerate(DATA_POSITIONS)},
    **CHECK_POSITION_BY_ENCODED_BIT,
    OVERALL_BIT: None,
}


@dataclass(frozen=True)
class EccResult:
    io_correctable: int
    io_uncorrectable: int
    io_errorMask: int

    def flags(self):
        return (self.io_correctable, self.io_uncorrectable)

    def mask(self):
        return self.io_errorMask


def _validate_encoded(encoded):
    if type(encoded) is not int or not 0 <= encoded < (1 << ENCODED_WIDTH):
        raise ValueError(f"invalid encoded word: {encoded!r}")


def _validate_data(data):
    if type(data) is not int or not 0 <= data < (1 << DATA_WIDTH):
        raise ValueError(f"invalid 36-bit data: {data!r}")


def encode(data):
    """Build a clean extended-Hamming codeword from 36 data bits."""
    _validate_data(data)
    bits = [0] * ENCODED_WIDTH
    for data_index, position in enumerate(DATA_POSITIONS):
        bits[data_index] = (data >> data_index) & 1
    for position in CHECK_POSITIONS:
        check_value = 0
        for data_index, data_position in enumerate(DATA_POSITIONS):
            if data_position & position:
                check_value ^= bits[data_index]
        encoded_bit = {
            1: 36,
            2: 37,
            4: 38,
            8: 39,
            16: 40,
            32: 41,
        }[position]
        bits[encoded_bit] = check_value
    bits[OVERALL_BIT] = sum(bits[:OVERALL_BIT]) & 1
    return sum(bit << index for index, bit in enumerate(bits))


def flip_bits(encoded, positions):
    """Return encoded with the listed encoded-bit positions toggled."""
    _validate_encoded(encoded)
    result = encoded
    for bit in positions:
        if type(bit) is not int or not 0 <= bit < ENCODED_WIDTH:
            raise ValueError(f"invalid encoded bit position: {bit!r}")
        result ^= 1 << bit
    return result


def syndrome(encoded):
    """Compute the 6-bit Hamming syndrome from code positions 1..42."""
    _validate_encoded(encoded)
    value = 0
    for bit in range(ENCODED_WIDTH):
        position = POSITION_BY_ENCODED_BIT[bit]
        if position is not None and ((encoded >> bit) & 1):
            value ^= position
    return value


def overall_parity(encoded):
    """Return 1 for odd total parity (the SECDED overall check flag)."""
    _validate_encoded(encoded)
    return encoded.bit_count() & 1


def decode(encoded, valid):
    """Predict the DUT outputs from the independent SECDED algorithm."""
    _validate_encoded(encoded)
    if valid not in (0, 1):
        raise ValueError(f"invalid io_valid: {valid!r}")
    if not valid:
        return EccResult(0, 0, 0)

    syn = syndrome(encoded)
    parity = overall_parity(encoded)
    if parity:
        data_index = DATA_INDEX_BY_POSITION.get(syn)
        mask = 0 if data_index is None else (1 << data_index)
        return EccResult(1, 0, mask)
    if syn:
        return EccResult(0, 1, 0)
    return EccResult(0, 0, 0)
