"""Independent architectural expectations for IMSIC register and claim behavior."""

from suites.soc.aia.testbenches.imsic.transactions import EIDELIVERY, EIP_WORDS, EIE_WORDS

ALL_ONES = (1 << 64) - 1


def compare_priority(ut_check, cell, expected, observed):
    """Compare every bit of the M-file output captured after settling."""
    ut_check(cell, expected=expected, actual=observed)


def mask_reserved_bits(selector, value):
    """Interrupt zero is not implemented; keep the architectural zero bit clear."""
    if selector in (EIP_WORDS[0], EIE_WORDS[0]):
        return value & ~1
    if selector == EIDELIVERY:
        return value & 1
    return value


def expected_write(old, operand, operation, *, selector=None):
    """Apply an AIA CSR write/set/clear operation independently of the DUT."""
    if operation == 0:
        value = old
    elif operation == 1:
        value = operand
    elif operation == 2:
        value = old | operand
    elif operation == 3:
        value = old & ~operand
    else:
        raise ValueError(f"unsupported write operation: {operation}")
    if selector is not None:
        value = mask_reserved_bits(selector, value)
    return value


def expected_topei(enabled_words, pending_words, *, threshold=0):
    """Compute the highest-priority eligible identity using AIA ordering."""
    eligible = []
    for word_index, (enabled, pending) in enumerate(zip(enabled_words, pending_words)):
        mask = enabled & pending & ALL_ONES
        if word_index == 0:
            mask &= ~1
        while mask:
            low = mask & -mask
            eligible.append(word_index * 64 + low.bit_length() - 1)
            mask ^= low
    winner = min(eligible, default=0)
    if winner and threshold and winner >= threshold:
        winner = 0
    return (winner << 16) | winner


def expected_claim(enabled_words, pending_words, *, threshold=0):
    """Return the architectural claim value and the pending state after it."""
    top = expected_topei(enabled_words, pending_words, threshold=threshold)
    identity = top & 0xFFFF
    updated = list(pending_words)
    if identity:
        updated[identity // 64] &= ~(1 << (identity % 64))
    return top, updated


def expected_msi_pending(pending_words, identity):
    """Set one valid interrupt identity in the selected file."""
    if not 1 <= identity <= 255:
        raise ValueError(f"MSI identity out of range: {identity}")
    updated = list(pending_words)
    updated[identity // 64] |= 1 << (identity % 64)
    return updated


def expected_pending_mask(file_tops):
    """One notification bit per interrupt file whose top identity is nonzero."""
    return sum((1 << index) for index, top in enumerate(file_tops) if top)


def compare_write(ut_check, cell, old_words, operands, operation, selectors):
    expected = [
        expected_write(old, operand, operation, selector=selector)
        for old, operand, selector in zip(old_words, operands, selectors)
    ]
    return expected


def compare_file_words(ut_check, cell, expected, actual):
    ut_check(cell, expected=tuple(expected), actual=tuple(actual))
