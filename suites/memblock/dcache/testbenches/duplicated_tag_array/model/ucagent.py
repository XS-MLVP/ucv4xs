TAG_MASK = (1 << 36) - 1
PAYLOAD_MASK = (1 << 86) - 1


def _parity(value):
    return value.bit_count() & 1


def encode_ecc(tag):
    t = tag & TAG_MASK
    w0 = _parity(t & 0x556AAAD5B)
    w1 = _parity(t & 0x99B33366D)
    w2 = _parity((t >> 1) & 0xF1E1E3C7)
    w3 = _parity((t >> 4) & 0xE03FC07F)
    w4 = _parity((t >> 11) & 0x7FFF)
    w5 = _parity((t >> 26) & 0x3FF)
    overall = _parity(t) ^ w0 ^ w1 ^ w2 ^ w3 ^ w4 ^ w5
    return (overall << 6) | (w5 << 5) | (w4 << 4) | (w3 << 3) | (w2 << 2) | (w1 << 1) | w0


def encode_codeword(tag):
    t = tag & TAG_MASK
    return (encode_ecc(t) << 36) | t


class TagMemoryModel:
    def __init__(self):
        self.rows = [[0, 0, 0, 0] for _ in range(256)]

    def write(self, idx, way_en, tag):
        codeword = encode_codeword(tag)
        for way in range(4):
            if way_en & (1 << way):
                self.rows[idx][way] = codeword

    def read(self, idx):
        return tuple(self.rows[idx])

    def read_way(self, idx, way):
        return self.rows[idx][way]


WORD_MASK = (1 << 43) - 1


class RawBankModel:
    def __init__(self):
        self.banks = [[0] * 256 for _ in range(8)]

    def write(self, array_id, addr, payload, wmask, addr_rd=None):
        bank = array_id - 0x20
        actual_addr = addr if addr_rd is None else addr_rd
        old = self.banks[bank][actual_addr]
        new = old
        if wmask & 1:
            new = (new & ~WORD_MASK) | (payload & WORD_MASK)
        if wmask & 2:
            new = (new & WORD_MASK) | (payload & (WORD_MASK << 43))
        self.banks[bank][actual_addr] = new

    def read(self, array_id, addr, addr_rd=None):
        bank = array_id - 0x20
        actual_addr = addr if addr_rd is None else addr_rd
        return self.banks[bank][actual_addr]

    def functional_words(self, port, idx):
        row0 = self.banks[2 * port][idx]
        row1 = self.banks[2 * port + 1][idx]
        return (row0 & WORD_MASK, (row0 >> 43) & WORD_MASK, row1 & WORD_MASK, (row1 >> 43) & WORD_MASK)
