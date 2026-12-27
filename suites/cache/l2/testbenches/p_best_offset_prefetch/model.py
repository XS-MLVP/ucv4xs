"""Input-history oracles for the supplied public-292ba8ef6 / DefaultConfig DUT."""

from dataclasses import dataclass

from suites.cache.l2.testbenches.p_best_offset_prefetch.transactions import ReqPayload, unsigned


def translated_request(train, offset, *, vaddr, pf_source, cdp_pf_depth):
    """O2 conditional address arithmetic for an independently supplied offset.

    P-GENERATE / C-GEN-ADDR supplies the 64-byte block and 4 KiB page geometry.
    The caller supplies the signed displacement and expected metadata. The
    result makes no prediction about learning, enable gates or consumer encodings.
    """
    if type(offset) is not int or not -64 <= offset <= 63:
        raise ValueError("offset must be a signed 7-bit block displacement")
    unsigned("expected vaddr", vaddr, 44)
    unsigned("expected pf_source", pf_source, 5)
    unsigned("expected cdp_pf_depth", cdp_pf_depth, 2)
    page, byte_in_page = divmod(train.block * 64, 4096)
    target_byte = byte_in_page + offset * 64
    # A page exit is rejected even at either end of the 48-bit address domain.
    if not 0 <= target_byte < 4096:
        return None
    tag, index = divmod((page * 4096 + target_byte) // 64, 1024)
    return ReqPayload(tag, index, vaddr, train.need_t, train.source, pf_source, cdp_pf_depth)


class DftWords:
    """O6 isolated BORE word history (P-DFT / C-DFT-SELECT, WRITE and READ).

    Keys identify physical rows within one reset epoch. RRT has 256 rows of
    13 bits with whole-word writes. Each student group has 32 rows of 64 bits
    with a one-bit-per-data-bit mask. Only drive inputs can establish a word.
    """

    def __init__(self):
        self._words = {}

    def validate(self, access):
        """Reject an access that needs unknown data before the driver runs."""
        self._effect(access)

    def apply(self, access):
        key, word = self._effect(access)
        if access.read:
            return word
        if word is not None:
            self._words[key] = word
        return None

    @staticmethod
    def _row(access):
        return access.bank, access.addr_rd % (256 if access.bank == 0 else 32)

    def expect_after_reset(self, access, word):
        """Supply an independent post-reset prediction for an otherwise unknown row."""
        unsigned("post-reset word", word, 13 if access.bank == 0 else 64)
        key = self._row(access)
        if self._words.setdefault(key, word) != word:
            raise ValueError(f"post-reset prediction conflicts with known word {key}")

    def _effect(self, access):
        if not access.selected:
            return None, None
        rrt = access.bank == 0
        key = self._row(access)
        if access.read:
            return key, self._known(key)
        if access.hold:
            return key, None
        if rrt:
            return key, access.word
        if not access.selected_oh or not access.mask:
            return key, None
        if access.mask == (1 << 64) - 1:
            return key, access.word
        old = self._known(key)
        return key, (old & ~access.mask) | (access.word & access.mask)

    def clear(self):
        self._words.clear()

    def _known(self, key):
        if key not in self._words:
            raise ValueError(f"OPEN-DFT: independently known initial word required for bank/row {key}")
        return self._words[key]


@dataclass(frozen=True)
class StudentSlot:
    """One slot under PBOP-STUDENT-CONFIDENCE-IMPL-BASELINE-001."""

    offset: int | None = None
    confidence: int = 0
    current: int = 0
    previous: int = 0


def decode_student_confidence(bits):
    """Decode the frozen legal two-bit domain."""
    if bits == 0b10:
        raise ValueError("reserved student confidence encoding 2'b10")
    return {0b00: 0, 0b01: 1, 0b11: -1}[bits]


def student_rank(slots, order, candidates=range(8), *, signed=True):
    """Choose the strongest candidate within the requested subtree."""
    def key(bank):
        slot = slots[bank]
        offset = slot.offset
        if offset is None:
            return 1, -bank
        confidence = slot.confidence if signed else slot.confidence % 4
        policy = {
            "best": (-slot.current, -confidence, abs(offset), offset),
            "worst": (slot.current, confidence, abs(offset), offset),
            "victim": (confidence, slot.previous, -abs(offset), offset),
        }
        return (0, *policy[order], -bank)

    return min(candidates, key=key)


def student_phase_update(slots, ranks, teacher_offset):
    """Roll coverage, overwrite confidence and apply the teacher injection."""
    best, worst, victim = ranks
    injection = None
    if teacher_offset is not None and all(slot.offset != teacher_offset for slot in slots):
        injection = next((bank for bank, slot in enumerate(slots) if slot.offset is None), victim)
    result = []
    for bank, slot in enumerate(slots):
        if bank == injection:
            result.append(StudentSlot(teacher_offset))
            continue
        confidence = slot.confidence
        if slot.offset is not None and best != worst:
            confidence = int(bank == best) - int(bank == worst)
        result.append(StudentSlot(slot.offset, confidence, previous=slot.current))
    return tuple(result)
