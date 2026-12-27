"""Check frozen O-CDP-MAPPING and O-CDP-STORE samples from the verification spec."""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.cdp_prefetcher.checker import CDPChecker, TransactionError
from suites.cache.l2.testbenches.cdp_prefetcher.model import OracleDomainError, l2_handoff, physical_line
from suites.cache.l2.testbenches.cdp_prefetcher.transactions import (
    CycleInputs,
    EdgeSnapshot,
    Identity,
    L2Request,
    Mbist,
    PmpResponse,
    PreEdge,
    TlbRequest,
    TlbResponse,
)


pytestmark = [pytest.mark.selftest, pytest.mark.modelcheck]

# O-CDP-MAPPING uses the paired PA page and each candidate's original VA.
# Full L2 payload literals also check the supplied configuration's encoding.
FIRST_PAGE = TlbResponse("first-page", 0x1234567BF040)
NEXT_PAGE = TlbResponse("next-page", 0x1234567C0FC0)
ALIAS_PAGE = TlbResponse("alias-page", 0x1234567BF080)
PAGE_TAIL = L2Request(0x1234567B, 0x3FF, vaddr=0, need_t=False, source=0, pf_source=0x10, depth=2)
SAME_PAGE = L2Request(0x1234567B, 0x3C2, vaddr=0, need_t=False, source=0, pf_source=0x10, depth=1)

# O-CDP-STORE fixed words from the isolated SRAM examples in the verification spec.
META_FIRST = 0x400002600000C200005010001
META_SECOND = 0xD0006A010030FE001640100A1
META_MERGED = 0x400002010030C2000040100A1
DATA_FIRST = 0x4000000000000004_FEDCBA9876543210_0123456789ABCDEF_8000000000000001
DATA_SECOND = 0xA0000000000000D4_50000000000000C3_B0000000000000B2_60000000000000A1
DATA_MERGED = 0xA0000000000000D4_FEDCBA9876543210_B0000000000000B2_8000000000000001


def test_external_page_mapping_and_candidate_offsets():
    samples = (
        (0x3FC0, FIRST_PAGE, 0x48D159EFFF, PAGE_TAIL),
        (0x3080, FIRST_PAGE, 0x48D159EFC2, SAME_PAGE),
        (0x4000, NEXT_PAGE, 0x48D159F000, replace(SAME_PAGE, tag=0x1234567C, set=0)),
        (0x8FC0, ALIAS_PAGE, 0x48D159EFFF, replace(PAGE_TAIL, depth=3)),
    )
    for vaddr, response, frozen_line, frozen_handoff in samples:
        assert physical_line(vaddr, response) == frozen_line
        assert l2_handoff(vaddr, response, frozen_handoff.depth) == frozen_handoff

    pa_offset_instead_of_va = FIRST_PAGE.paddr // 64
    first_candidate_offset_for_entire_page = physical_line(0x3FC0, FIRST_PAGE)
    reuse_previous_page = physical_line(0x4000, FIRST_PAGE)
    assert pa_offset_instead_of_va == 0x48D159EFC1
    assert pa_offset_instead_of_va not in (0x48D159EFFF, 0x48D159EFC2)
    assert first_candidate_offset_for_entire_page != 0x48D159EFC2
    assert reuse_previous_page == 0x48D159EFC0
    assert reuse_previous_page != 0x48D159F000


@pytest.mark.parametrize("field", ["miss", "gpf", "pf", "af", "pbmt"])
def test_mapping_rejects_single_response_domain_violation(field):
    assert physical_line(0x3FC0, FIRST_PAGE) == 0x48D159EFFF
    bad_response = replace(FIRST_PAGE, **{field: 1})
    with pytest.raises(OracleDomainError, match="clean mapped page"):
        physical_line(0x3FC0, bad_response)
    # Dropping this field from the clean-response guard would produce the same line.
    assert bad_response.paddr == FIRST_PAGE.paddr


def test_mapping_requires_original_line_aligned_byte_address():
    assert physical_line(0x3FC0, FIRST_PAGE) == 0x48D159EFFF
    with pytest.raises(OracleDomainError, match="aligned byte address"):
        physical_line(0x3FC1, FIRST_PAGE)
    assert (0x1234567BF000 + 0xFC1) // 64 == 0x48D159EFFF


def test_sram_25_bit_masks_preserve_unwritten_fragments(cdp_prefetcher_reference_model):
    read = Mbist("meta-read", 0, 9, read=True)
    with pytest.raises(OracleDomainError, match=r"fragments \[0, 1, 2, 3\]"):
        cdp_prefetcher_reference_model.apply(read)
    cdp_prefetcher_reference_model.apply(Mbist("meta-init", 0, 9, read=False, data=META_FIRST, mask=0xF))
    assert cdp_prefetcher_reference_model.apply(read) == META_FIRST
    cdp_prefetcher_reference_model.apply(Mbist("meta-update", 0, 9, read=False, data=META_SECOND, mask=0x5))
    assert cdp_prefetcher_reference_model.require_known(read) == (0x00100A1, 0x0100002, 0x00400C3, 0x0800004)
    assert cdp_prefetcher_reference_model.apply(read) == META_MERGED

    reversed_mask_order = 0xD0006A600000FE00165010001
    change_low_64_bits = 0xFFFFFFFFFFFFFFFF
    wrong_fragment_width = (META_FIRST & ~change_low_64_bits) | (META_SECOND & change_low_64_bits)
    assert META_MERGED not in (META_SECOND, reversed_mask_order, wrong_fragment_width)


def test_sram_64_bit_masks_keep_bank_and_row_independent(cdp_prefetcher_reference_model):
    cdp_prefetcher_reference_model.apply(Mbist("data-init", 1, 9, read=False, data=DATA_FIRST, mask=0xF))
    cdp_prefetcher_reference_model.apply(Mbist("data-update", 1, 9, read=False, data=DATA_SECOND, mask=0xA))
    cdp_prefetcher_reference_model.apply(Mbist("other-row", 1, 8, read=False, data=0x1357, mask=0xF))
    cdp_prefetcher_reference_model.apply(Mbist("other-bank", 2, 9, read=False, data=0x2468, mask=0xF))
    assert cdp_prefetcher_reference_model.apply(Mbist("r1-9", 1, 9, read=True)) == DATA_MERGED
    assert cdp_prefetcher_reference_model.apply(Mbist("r1-8", 1, 8, read=True)) == 0x1357
    assert cdp_prefetcher_reference_model.apply(Mbist("r2-9", 2, 9, read=True)) == 0x2468
    with pytest.raises(OracleDomainError, match=r"fragments \[0, 1, 2, 3\]"):
        cdp_prefetcher_reference_model.apply(Mbist("r2-8", 2, 8, read=True))

    # Last writes in two wrong tables that discard one coordinate.
    writes = (((1, 9), DATA_MERGED), ((1, 8), 0x1357), ((2, 9), 0x2468))
    by_bank = {bank: word for (bank, _), word in writes}
    by_row = {row: word for (_, row), word in writes}
    assert by_bank[1] == 0x1357 != DATA_MERGED
    assert by_row[9] == 0x2468 != DATA_MERGED


@pytest.mark.parametrize(
    ("blocked_fields", "incorrect_fields", "incorrect_word"),
    [
        ({"selected": False}, {"selected": True}, DATA_MERGED),
        ({"hold": True}, {"hold": False}, DATA_MERGED),
        ({"mask": 0}, {"mask": 0xF}, DATA_SECOND),
    ],
    ids=["unselected", "hold", "zero-mask"],
)
def test_sram_gating_preserves_unknown_and_known_fragments(
    cdp_prefetcher_reference_model, cdp_prefetcher_reference_model_scope, blocked_fields, incorrect_fields, incorrect_word,
):
    read = Mbist("partial-read", 1, 10, read=True)
    seed_word = Mbist("partial-init", 1, 10, read=False, data=DATA_FIRST, mask=0x5)
    complete_word = Mbist("partial-complete", 1, 10, read=False, data=DATA_SECOND, mask=0xA)
    blocked_write = replace(complete_word, **blocked_fields)

    with pytest.raises(OracleDomainError, match=r"fragments \[0, 1, 2, 3\]"):
        cdp_prefetcher_reference_model.apply(read)
    cdp_prefetcher_reference_model.apply(seed_word)
    with pytest.raises(OracleDomainError, match=r"fragments \[1, 3\]"):
        cdp_prefetcher_reference_model.apply(read)
    cdp_prefetcher_reference_model.apply(blocked_write)
    with pytest.raises(OracleDomainError, match=r"fragments \[1, 3\]"):
        cdp_prefetcher_reference_model.apply(read)

    # Each incorrect gate rule admits the blocked write and produces a readable word.
    with cdp_prefetcher_reference_model_scope() as wrong_gate:
        wrong_gate.apply(seed_word)
        wrong_gate.apply(replace(blocked_write, **incorrect_fields))
        assert wrong_gate.apply(read) == incorrect_word
    # An incorrect zero-initialized SRAM would expose a word before the second write.
    with cdp_prefetcher_reference_model_scope() as zero_initialized:
        zero_initialized.apply(replace(seed_word, data=0, mask=0xF))
        zero_initialized.apply(seed_word)
        assert zero_initialized.apply(read) == 0x0000000000000000_FEDCBA9876543210_0000000000000000_8000000000000001

    cdp_prefetcher_reference_model.apply(complete_word)
    assert cdp_prefetcher_reference_model.apply(read) == DATA_MERGED
    blocked_overwrite = replace(blocked_write, data=0)
    cdp_prefetcher_reference_model.apply(blocked_overwrite)
    assert cdp_prefetcher_reference_model.apply(read) == DATA_MERGED
    cdp_prefetcher_reference_model.clear()
    with pytest.raises(OracleDomainError, match=r"fragments \[0, 1, 2, 3\]"):
        cdp_prefetcher_reference_model.apply(replace(read, uid="after-clear"))


@pytest.mark.parametrize("raise_in_scope", [False, True], ids=["normal-exit", "exception-exit"])
def test_reference_model_scope_cleans_up_and_isolates_state(
    cdp_prefetcher_reference_model, cdp_prefetcher_reference_model_scope, raise_in_scope,
):
    read = Mbist("lifecycle-read", 0, 9, read=True)
    write = Mbist("lifecycle-write", 0, 9, read=False, data=META_FIRST, mask=0xF)
    cdp_prefetcher_reference_model.apply(write)

    def exercise_scope():
        nonlocal scoped_history
        with cdp_prefetcher_reference_model_scope() as scoped_history:
            assert scoped_history is not cdp_prefetcher_reference_model
            with pytest.raises(OracleDomainError, match=r"fragments \[0, 1, 2, 3\]"):
                scoped_history.apply(read)
            scoped_history.apply(replace(write, data=META_SECOND))
            assert scoped_history.apply(read) == META_SECOND
            if raise_in_scope:
                raise RuntimeError("injected model case error")

    scoped_history = None
    if raise_in_scope:
        with pytest.raises(RuntimeError, match="^injected model case error$"):
            exercise_scope()
    else:
        exercise_scope()

    with pytest.raises(OracleDomainError, match=r"fragments \[0, 1, 2, 3\]"):
        scoped_history.apply(read)
    assert cdp_prefetcher_reference_model.apply(read) == META_FIRST


def _observe(checker, frame, *, tlb_request=None, l2_request=None, readback=(0, 0, 0)):
    """Submit a synthetic snapshot to the checker for its local phase rules."""
    checker.validate_frame(frame)
    response = frame.translation
    tlb_response = None if response is None else (
        response.paddr, response.pbmt, response.miss, response.gpf, response.pf, response.af,
    )
    before = PreEdge(
        offered=(), reset=frame.reset, enable=frame.enable,
        tlb_ready=frame.tlb_ready, tlb_request=tlb_request, tlb_response=tlb_response,
        pmp=frame.pmp, l2_ready=frame.l2_ready, l2_request=l2_request,
    )
    edge = checker.edge + 1
    snapshot = EdgeSnapshot(edge, native_tick=edge, before=before, mbist_readback=readback)
    checker.observe(snapshot, frame, written=(), actual_levels=())


def test_aliased_physical_line_preserves_both_candidate_uids():
    checker = CDPChecker()
    first = l2_handoff(0x3FC0, FIRST_PAGE, depth=2)
    alias = l2_handoff(0x8FC0, ALIAS_PAGE, depth=3)
    checker.expect("l2", "original", first)
    checker.expect("l2", "alias", alias)
    assert first.physical_line == alias.physical_line == 0x48D159EFFF

    by_physical_line = {first.physical_line: "original", alias.physical_line: "alias"}
    assert by_physical_line == {0x48D159EFFF: "alias"}
    _observe(checker, CycleInputs(l2_ready=True), l2_request=PAGE_TAIL)
    _observe(checker, CycleInputs(l2_ready=True), l2_request=replace(PAGE_TAIL, depth=3))
    expected = ((Identity(0, "l2", "original"), 1), (Identity(0, "l2", "alias"), 2))
    assert checker.history()["accepted"] == checker.history()["completed"] == expected
    checker.require_complete()


def test_pmp_phase_and_uid_in_local_peer_ledger():
    """Check the n+1/n+2 peer schedule for the supplied closure with synthetic samples."""
    checker = CDPChecker()
    request = TlbRequest(0x3FC0)
    identity = checker.expect("tlb", FIRST_PAGE.uid, request)
    _observe(checker, CycleInputs(tlb_ready=True), tlb_request=request)
    assert checker.history()["accepted"] == ((identity, 1),)

    early_pmp = PmpResponse(mmio=False)
    late_pmp = PmpResponse(mmio=True)
    response_frame = CycleInputs(translation=FIRST_PAGE, pmp=early_pmp)
    previous_history = checker.history()
    with pytest.raises(TransactionError, match=r"edge 2: response UID .*no matching n\+1 acceptance"):
        _observe(checker, replace(response_frame, translation=replace(FIRST_PAGE, uid="wrong")))
    assert checker.edge == 1
    assert checker.history() == previous_history

    _observe(checker, response_frame)
    assert checker.history()["responses"] == ((identity, 2),)
    assert checker.history()["completed"] == checker.history()["pmp_phases"] == ()
    _observe(checker, CycleInputs(pmp=late_pmp))
    expected_phase = ((identity, (3, PmpResponse(mmio=True))),)
    assert checker.history()["pmp_phases"] == expected_phase
    assert expected_phase != ((identity, (3, early_pmp)),)
    assert checker.history()["completed"] == ((identity, 3),)
    checker.require_complete()


@pytest.mark.parametrize("stale_at_due_edge", [False, True], ids=["first-due-word", "stale-word"])
def test_sram_read_phase_in_local_checker(stale_at_due_edge):
    """Check the model's first due readback using synthetic samples of consecutive edges."""
    checker = CDPChecker()
    idle = CycleInputs()
    for _ in range(64):
        _observe(checker, idle)

    for row, word in ((8, 0x1357), (9, DATA_MERGED)):
        write = Mbist(f"write-{row}", 1, row, read=False, data=word, mask=0xF)
        _observe(checker, CycleInputs(mbist=(write,)))
    old_read = Mbist("old-read", 1, 8, read=True)
    next_read = Mbist("next-read", 1, 9, read=True)
    old_identity = Identity(0, "mbist1", "old-read")
    identity = Identity(0, "mbist1", "next-read")
    _observe(checker, CycleInputs(mbist=(old_read,)))
    _observe(checker, CycleInputs(mbist=(next_read,)), readback=(0, 0x1357, 0))
    assert checker.history()["completed"] == ((old_identity, 68),)
    assert checker.outstanding() == (identity,)

    if stale_at_due_edge:
        with pytest.raises(TransactionError, match=r"CP-CDP-SRAM-ACCESS edge 69 .*bank 1 row 9"):
            _observe(checker, idle, readback=(0, 0x1357, 0))
        assert checker.history()["completed"] == ((old_identity, 68),)
        assert checker.outstanding() == (identity,)
    else:
        _observe(checker, idle, readback=(0, DATA_MERGED, 0))
        assert checker.history()["completed"] == ((old_identity, 68), (identity, 69))
        checker.require_complete()
