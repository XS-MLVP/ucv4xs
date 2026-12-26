"""Independent reference helpers for MainPipe verification.

These functions encode the 64B line, coherence, tag-SECDED and AMO semantics
from the confirmed functional-point document.  They do not read DUT state.
"""

COH_NOTHING = 0
COH_BRANCH = 1
COH_TRUNK = 2
COH_DIRTY = 3

LINE_BYTES = 64


def dcache_idx(vaddr: int) -> int:
    """get_dcache_idx(vaddr): XOR pairs of vaddr[47:12] plus vaddr[11:6]."""
    h = 0
    for shift in range(12, 48, 2):
        h ^= (vaddr >> shift) & 0x3
    return ((h & 0x3) << 6) | ((vaddr >> 6) & 0x3F)


def line_from_banks(banks) -> int:
    value = 0
    for i, bank in enumerate(banks):
        value |= (int(bank) & 0xFFFF) << (16 * i)
    return value


def banks_from_line(line: int):
    return [(line >> (16 * i)) & 0xFFFF for i in range(32)]


def bank_write_mask(store_mask: int) -> int:
    wmask = 0
    for bank in range(32):
        if (store_mask >> (2 * bank)) & 0x3:
            wmask |= 1 << bank
    return wmask


def bank_full_mask(store_mask: int) -> int:
    full = 0
    for bank in range(32):
        if ((store_mask >> (2 * bank)) & 0x3) == 0x3:
            full |= 1 << bank
    return full


def store_readline_rmask(store_mask: int) -> int:
    return bank_write_mask(store_mask) & ~bank_full_mask(store_mask)


def store_merged_line(old_line: int, store_data: int, store_mask: int) -> int:
    """Merge masked bytes of store_data into old_line, byte granularity."""
    result = old_line
    for i in range(LINE_BYTES):
        if (store_mask >> i) & 1:
            byte_mask = 0xFF << (8 * i)
            result = (result & ~byte_mask) | (store_data & byte_mask)
    return result


def store_merged_banks(old_banks, store_data: int, store_mask: int):
    old_line = line_from_banks(old_banks)
    new_line = store_merged_line(old_line, store_data, store_mask)
    return banks_from_line(new_line)


def secded_tag_encode(tag: int) -> int:
    """Encode 36-bit tag into 43-bit tag_resp codeword for the current baseline.

    The checks are the parity equations used by DCacheEccDetect_160; the top
    seven bits are solved so that a tag with the given low 36 bits has zero
    syndrome and even overall parity.  Raises if the chosen parity columns are
    not independent (would indicate a different encoding layout).
    """
    tag &= (1 << 36) - 1
    mask = [
        0x1556AAAD5B,
        0x299B33366D,
        0x20F1E1E3C7 << 1,
        0x8E03FC07F << 4,
        0x20007FFF << 11,
        0x83FF << 26,
        (1 << 43) - 1,
    ]
    rows = list(mask)
    unknown = [36, 37, 38, 39, 40, 41, 42]
    a = []
    b = []
    for m in rows:
        coeff = 0
        for j, bitpos in enumerate(unknown):
            if (m >> bitpos) & 1:
                coeff |= 1 << j
        rhs = bin(m & tag).count("1") & 1
        a.append(coeff)
        b.append(rhs)
    # Gaussian elimination on 7x7 over GF(2).
    n = len(unknown)
    aug = [a[i] | (b[i] << n) for i in range(n)]
    row = 0
    pivots = []
    for col in range(n):
        pivot = None
        for r in range(row, n):
            if (aug[r] >> col) & 1:
                pivot = r
                break
        if pivot is None:
            continue
        aug[row], aug[pivot] = aug[pivot], aug[row]
        for r in range(n):
            if r != row and ((aug[r] >> col) & 1):
                aug[r] ^= aug[row]
        pivots.append(col)
        row += 1
    if row != n:
        raise ValueError("tag SECDED parity columns are dependent")
    solution = 0
    for r, col in enumerate(pivots):
        if (aug[r] >> n) & 1:
            solution |= 1 << col
    word = tag
    for j, bitpos in enumerate(unknown):
        if (solution >> j) & 1:
            word |= 1 << bitpos
    # local verification of zero syndromes
    for m in rows:
        if bin(m & word).count("1") & 1:
            raise AssertionError("tag SECDED encoder produced non-zero syndrome")
    return word


def coh_after_probe(old_coh: int, probe_param: int) -> int:
    """Inferred probe coherence transition for probe_param 0=toT,1=toB,2=toN."""
    if probe_param == 0:
        return COH_TRUNK if old_coh == COH_DIRTY else old_coh
    if probe_param == 1:
        return COH_BRANCH if old_coh == COH_DIRTY else old_coh
    if probe_param == 2:
        return COH_NOTHING
    return old_coh
