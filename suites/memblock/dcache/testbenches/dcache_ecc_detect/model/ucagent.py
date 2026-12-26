DATA_COLUMNS = tuple(p for p in range(1, 22) if p & (p - 1))
CHECK_COLUMNS = (1, 2, 4, 8, 16)
COLUMN_TO_DATA_BIT = {column: bit for bit, column in enumerate(DATA_COLUMNS)}


def column_of(bit_index):
    if 0 <= bit_index < 16:
        return DATA_COLUMNS[bit_index]
    if 16 <= bit_index < 21:
        return CHECK_COLUMNS[bit_index - 16]
    if bit_index == 21:
        return 0
    raise ValueError(f"bit index out of range: {bit_index}")


def syndrome_of(encoded):
    syndrome = 0
    for bit_index in range(22):
        if (encoded >> bit_index) & 1:
            syndrome ^= column_of(bit_index)
    return syndrome


def overall_parity(encoded):
    return bin(encoded).count("1") & 1


def encode(data):
    if type(data) is not int or not 0 <= data < (1 << 16):
        raise ValueError(f"data out of 16-bit range: {data!r}")
    encoded = data & 0xFFFF
    for check_index, column in enumerate(CHECK_COLUMNS):
        contribution = 0
        for bit_index, data_column in enumerate(DATA_COLUMNS):
            if (data >> bit_index) & 1 and (data_column & column):
                contribution ^= 1
        if contribution:
            encoded |= 1 << (16 + check_index)
    if overall_parity(encoded):
        encoded |= 1 << 21
    return encoded


def decode(encoded, valid=1):
    if type(encoded) is not int or not 0 <= encoded < (1 << 22):
        raise ValueError(f"encoded out of 22-bit range: {encoded!r}")
    if type(valid) is not int or valid not in (0, 1):
        raise ValueError(f"valid must be 0 or 1: {valid!r}")
    if valid == 0:
        return (0, 0, 0)
    syndrome = syndrome_of(encoded)
    if overall_parity(encoded) == 0:
        if syndrome == 0:
            return (0, 0, 0)
        return (0, 0, 1)
    mask = 0
    data_bit = COLUMN_TO_DATA_BIT.get(syndrome)
    if data_bit is not None:
        mask = 1 << data_bit
    return (mask, 1, 0)
