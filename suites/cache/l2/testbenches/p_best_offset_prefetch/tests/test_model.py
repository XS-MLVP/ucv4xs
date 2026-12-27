"""Fixed answers and single-fault controls for O1, O2 and O6."""

from dataclasses import replace

import pytest
from toffee import ScoreboardMismatch

from suites.cache.l2.testbenches.p_best_offset_prefetch.transactions import (
    BoreCommand,
    Control,
    Cycle,
    CycleDrive,
    DftAccess,
    Edge,
    ReqPayload,
    RequestExpectation,
    Snapshot,
    Train,
    TrainOffer,
)


pytestmark = [pytest.mark.selftest, pytest.mark.modelcheck]

# Fixed samples from the verification spec's model self-check table.
OLD_WORD = 0x80000000000000A5
NEW_WORD = 0xA6
NEIGHBOR_WORD = 0x123456789ABCDEF0
FULL_MASK = 0xFFFFFFFFFFFFFFFF
STUDENT_READ = DftAccess(1, addr_rd=7, addr=8, read=True)
STUDENT_PRESET = DftAccess(1, addr_rd=7, addr=8, write=True, word=OLD_WORD,
                           mask=FULL_MASK, selected_oh=True)
STUDENT_UPDATE = replace(STUDENT_PRESET, word=0x5A, mask=0x8000000000000003)


@pytest.mark.parametrize(
    'index,offset,need_t,source,metadata,expected',
    [
        pytest.param(61, 2, True, 0x52, (0x12345, 9, 2),
                     ReqPayload(0x12, 63, 0x12345, True, 0x52, 9, 2), id="positive-in-page"),
        pytest.param(62, 2, True, 0x52, (0x12345, 9, 2), None, id="positive-cross-page"),
        pytest.param(0x42, -2, False, 0xA9, (0x6789A, 17, 1),
                     ReqPayload(0x12, 0x40, 0x6789A, False, 0xA9, 17, 1), id="negative-in-page"),
        pytest.param(0x41, -2, False, 0xA9, (0x6789A, 17, 1), None, id="negative-cross-page"),
    ],
)
def test_page_translation(p_best_offset_prefetch_address_model, index, offset, need_t, source, metadata, expected):
    # P-GENERATE, lines 122–136 of the supplied design document.
    vaddr, pf_source, depth = metadata
    actual = p_best_offset_prefetch_address_model(
        Train(0x12, index, need_t, source), offset,
        vaddr=vaddr, pf_source=pf_source, cdp_pf_depth=depth,
    )
    assert actual == expected


def test_page_translation_distinguishes_wrong_units(p_best_offset_prefetch_address_model):
    metadata = dict(vaddr=0, pf_source=0, cdp_pf_depth=0)
    positive = Train(0x12, 62, True, 13)
    negative = Train(0x12, 0x42, False, 21)
    assert p_best_offset_prefetch_address_model(positive, 2, **metadata) is None
    assert p_best_offset_prefetch_address_model(negative, -2, **metadata) == ReqPayload(0x12, 0x40, 0, False, 21, 0, 0)

    # The same samples give different results under each wrong rule.
    byte_moved = positive.block * 64 + 2
    assert byte_moved // 4096 == positive.block * 64 // 4096
    assert (positive.block + 2) >> 10 == positive.tag  # A tag contains multiple pages.
    unsigned_target = negative.block + (-2 & 0x7F)
    assert unsigned_target // 64 != negative.block // 64


def test_student_mask_and_physical_row(p_best_offset_prefetch_dft_model):
    # P-DFT, lines 234–248, distinguishes a bit mask and the shared addr_rd field.
    # Both operations carry the same auxiliary addr and distinct physical rows.
    neighbor_write = replace(STUDENT_PRESET, addr_rd=8, word=NEIGHBOR_WORD)
    neighbor_read = replace(STUDENT_READ, addr_rd=8)
    p_best_offset_prefetch_dft_model.apply(STUDENT_PRESET)
    p_best_offset_prefetch_dft_model.apply(neighbor_write)
    assert p_best_offset_prefetch_dft_model.apply(STUDENT_READ) == OLD_WORD
    assert p_best_offset_prefetch_dft_model.apply(neighbor_read) == NEIGHBOR_WORD
    p_best_offset_prefetch_dft_model.apply(STUDENT_UPDATE)
    result = p_best_offset_prefetch_dft_model.apply(STUDENT_READ)
    assert result == NEW_WORD
    assert p_best_offset_prefetch_dft_model.apply(neighbor_read) == NEIGHBOR_WORD

    # Whole-byte enables for the touched bytes would overwrite the low byte.
    byte_mask = 0xFF000000000000FF
    wrong_word = (OLD_WORD & ~byte_mask) | (STUDENT_UPDATE.word & byte_mask)
    assert wrong_word == 0x5A
    assert result != wrong_word
    # Interpreting addr as the row would instead retrieve the neighbor.
    assert p_best_offset_prefetch_dft_model.apply(neighbor_read) != result


@pytest.mark.parametrize(
    "controls",
    [
        pytest.param({"selected": False}, id="deselected"),
        pytest.param({"selected_oh": False}, id="unselected-bank-bit"),
        pytest.param({"mask": 0}, id="zero-mask"),
        pytest.param({"hold": True}, id="write-hold"),
    ],
)
def test_student_disabled_writes_keep_known_word(p_best_offset_prefetch_dft_model, controls):
    p_best_offset_prefetch_dft_model.apply(STUDENT_PRESET)
    p_best_offset_prefetch_dft_model.apply(replace(STUDENT_UPDATE, **controls))
    assert p_best_offset_prefetch_dft_model.apply(STUDENT_READ) == OLD_WORD


def test_rrt_whole_word_with_zero_mask_and_select_bit(p_best_offset_prefetch_dft_model):
    access = DftAccess(0, addr_rd=0x153, addr=0, write=True, word=0x1234)
    p_best_offset_prefetch_dft_model.apply(access)
    read = replace(access, addr_rd=0x53, read=True, write=False, word=0)
    assert p_best_offset_prefetch_dft_model.apply(read) == 0x1234

    # Apply the same write with a student bank's mask and select semantics.
    student_write = replace(access, bank=1, addr_rd=0x13)
    p_best_offset_prefetch_dft_model.apply(student_write)
    with pytest.raises(ValueError, match=r"independently known initial word.*\(1, 19\)"):
        p_best_offset_prefetch_dft_model.apply(replace(student_write, read=True, write=False, word=0))


def test_student_unknown_history_and_clear(p_best_offset_prefetch_dft_model):
    for access in (STUDENT_READ, STUDENT_UPDATE):
        with pytest.raises(ValueError, match=r"independently known initial word.*\(1, 7\)"):
            p_best_offset_prefetch_dft_model.validate(access)
    p_best_offset_prefetch_dft_model.apply(STUDENT_PRESET)
    assert p_best_offset_prefetch_dft_model.apply(STUDENT_READ) == OLD_WORD
    p_best_offset_prefetch_dft_model.clear()
    with pytest.raises(ValueError, match=r"independently known initial word.*\(1, 7\)"):
        p_best_offset_prefetch_dft_model.apply(STUDENT_READ)


def _sample(checker, number, *, epoch=1, train=None, train_ready=False,
            req=None, req_ready=False, dft=None, before_word=0, after_word=0):
    """Feed the checker one constructed edge using the production snapshots."""
    edge = Edge(
        epoch=epoch, cycle=number, train_valid=train is not None, train_ready=train_ready,
        train_block=None if train is None else train.block,
        req_valid=req is not None, req_ready=req_ready, req_payload=req, enable=True, feedback=1,
    )
    banks = ()
    if dft is not None:
        banks = (BoreCommand(
            epoch, number, dft.bank, dft.selected, dft.read, dft.write, dft.hold,
            dft.addr_rd, dft.addr, dft.word, dft.mask, dft.selected_oh, dft.array,
        ),)
    before = Snapshot(edge, train, 0, False, banks, (0, before_word) + (0,) * 7, number - 1, False)
    after = replace(before, read_data=(0, after_word) + (0,) * 7, tick=number, clocks=True)
    drive = CycleDrive(Control(enable=True, feedback=1), train, req_ready, False, dft)
    checker.check(Cycle(before, after), drive, sample_train=False)


def _preset_then_update(checker):
    _sample(checker, 1, dft=STUDENT_PRESET)
    _sample(checker, 2, dft=STUDENT_READ)
    _sample(checker, 3, after_word=OLD_WORD)
    _sample(checker, 4, dft=STUDENT_UPDATE, before_word=OLD_WORD, after_word=OLD_WORD)


def test_dft_return_changes_on_e_plus_one(p_best_offset_prefetch_model_checker):
    _preset_then_update(p_best_offset_prefetch_model_checker)
    _sample(p_best_offset_prefetch_model_checker, 5, dft=STUDENT_READ, before_word=OLD_WORD, after_word=OLD_WORD)
    assert p_best_offset_prefetch_model_checker.waiting
    _sample(p_best_offset_prefetch_model_checker, 6, before_word=OLD_WORD, after_word=NEW_WORD)
    assert not p_best_offset_prefetch_model_checker.waiting
    _sample(p_best_offset_prefetch_model_checker, 7, before_word=NEW_WORD, after_word=NEW_WORD)
    p_best_offset_prefetch_model_checker.finish()


@pytest.mark.parametrize("early", [True, False], ids=["early-E", "late-E-plus-1"])
def test_dft_wrong_return_phase_rejected(p_best_offset_prefetch_model_checker, early):
    _preset_then_update(p_best_offset_prefetch_model_checker)
    if early:
        with pytest.raises(ScoreboardMismatch, match="BORE bank 1 after edge 5"):
            _sample(p_best_offset_prefetch_model_checker, 5, dft=STUDENT_READ, before_word=OLD_WORD, after_word=NEW_WORD)
    else:
        _sample(p_best_offset_prefetch_model_checker, 5, dft=STUDENT_READ, before_word=OLD_WORD, after_word=OLD_WORD)
        with pytest.raises(ScoreboardMismatch, match=r"BORE bank 1 E\+1"):
            _sample(p_best_offset_prefetch_model_checker, 6, before_word=OLD_WORD, after_word=OLD_WORD)


def test_train_issued_accepted_and_uid_epoch(p_best_offset_prefetch_model_checker):
    payload = Train(0x12, 61, True, 13)
    offer = TrainOffer("train-A", payload, None)
    first = p_best_offset_prefetch_model_checker.start(1, offer)
    assert p_best_offset_prefetch_model_checker.train_progress(first).issued is None
    for time in (1, 2):
        _sample(p_best_offset_prefetch_model_checker, time, train=payload)
        progress = p_best_offset_prefetch_model_checker.train_progress(first)
        assert progress.issued.cycle == 1
        assert progress.accepted is None  # Valid alone would accept at edge 1.
    _sample(p_best_offset_prefetch_model_checker, 3, train=payload, train_ready=True)
    assert p_best_offset_prefetch_model_checker.train_progress(first).accepted.cycle == 3

    second = p_best_offset_prefetch_model_checker.start(1, replace(offer, uid="train-B"))
    _sample(p_best_offset_prefetch_model_checker, 4, train=payload, train_ready=True)
    assert p_best_offset_prefetch_model_checker.train_progress(second).accepted.cycle == 4

    p_best_offset_prefetch_model_checker.reset()
    reused = p_best_offset_prefetch_model_checker.start(2, offer)
    assert reused == (2, "train-A")
    _sample(p_best_offset_prefetch_model_checker, 5, epoch=2, train=payload, train_ready=True)
    assert p_best_offset_prefetch_model_checker.train_progress(reused).accepted.cycle == 5
    assert p_best_offset_prefetch_model_checker.train_progress(first).accepted.cycle == 3
    p_best_offset_prefetch_model_checker.finish()


def test_train_wrong_epoch_rejected(p_best_offset_prefetch_model_checker):
    payload = Train(0x12, 61, True, 13)
    p_best_offset_prefetch_model_checker.start(1, TrainOffer("old", payload, None))
    with pytest.raises(ScoreboardMismatch, match=r"TRAIN .*old.* epoch"):
        _sample(p_best_offset_prefetch_model_checker, 1, epoch=2, train=payload, train_ready=True)


def _two_requests(checker, *, second_window=6):
    train = Train(0x12, 61, True, 13)
    req_a = ReqPayload(0x12, 62, 0, True, 13, 9, 0)
    req_b = ReqPayload(0x12, 63, 0, False, 21, 9, 0)
    first = checker.start(1, TrainOffer("A", train, RequestExpectation(req_a, within=5)))
    _sample(checker, 1, train=train, train_ready=True)

    other = replace(train, set=62, need_t=False, source=21)
    second = checker.start(1, TrainOffer("B", other, RequestExpectation(req_b, within=second_window)))
    _sample(checker, 2, train=other, train_ready=True)
    return first, second, req_a, req_b


def test_req_backpressure_then_retirement(p_best_offset_prefetch_model_checker):
    first, second, req_a, req_b = _two_requests(p_best_offset_prefetch_model_checker)
    _sample(p_best_offset_prefetch_model_checker, 3, req=req_a)
    progress = p_best_offset_prefetch_model_checker.train_progress(first)
    assert progress.first_req.cycle == 3
    assert progress.retired is None  # Visibility without ready leaves an obligation.
    _sample(p_best_offset_prefetch_model_checker, 4, req=req_a, req_ready=True)
    _sample(p_best_offset_prefetch_model_checker, 5, req=req_b, req_ready=True)
    _sample(p_best_offset_prefetch_model_checker, 6, req_ready=True)
    _sample(p_best_offset_prefetch_model_checker, 7, req_ready=True)
    assert p_best_offset_prefetch_model_checker.train_progress(first).retired.cycle == 4
    assert p_best_offset_prefetch_model_checker.train_progress(second).retired.cycle == 5
    p_best_offset_prefetch_model_checker.finish()


def test_reset_cancels_only_explicit_pending_request(p_best_offset_prefetch_model_checker):
    first, second, req_a, _ = _two_requests(p_best_offset_prefetch_model_checker)
    _sample(p_best_offset_prefetch_model_checker, 3, req=req_a, req_ready=True)
    with pytest.raises(AssertionError, match=r"reset cancellation identities differ.*B"):
        p_best_offset_prefetch_model_checker.reset(cancel=(first,))
    p_best_offset_prefetch_model_checker.reset(cancel=(second,))
    assert p_best_offset_prefetch_model_checker.train_progress(first).retired.cycle == 3
    assert not p_best_offset_prefetch_model_checker.train_progress(first).cancelled
    assert p_best_offset_prefetch_model_checker.train_progress(second).cancelled
    assert p_best_offset_prefetch_model_checker.train_progress(second).retired is None
    _sample(p_best_offset_prefetch_model_checker, 4, epoch=2, req_ready=True)
    p_best_offset_prefetch_model_checker.finish()


def test_stalled_req_valid_cannot_drop(p_best_offset_prefetch_model_checker):
    _, _, req_a, _ = _two_requests(p_best_offset_prefetch_model_checker)
    _sample(p_best_offset_prefetch_model_checker, 3, req=req_a)
    with pytest.raises(ScoreboardMismatch, match="stalled REQ valid"):
        _sample(p_best_offset_prefetch_model_checker, 4)


def test_stalled_req_cannot_switch_to_younger_payload(p_best_offset_prefetch_model_checker):
    _, _, req_a, req_b = _two_requests(p_best_offset_prefetch_model_checker)
    _sample(p_best_offset_prefetch_model_checker, 3, req=req_a)
    with pytest.raises(ScoreboardMismatch, match=r"REQ .*A"):
        _sample(p_best_offset_prefetch_model_checker, 4, req=req_b)


def test_req_never_ready_does_not_retire(p_best_offset_prefetch_model_checker):
    first, _, req_a, _ = _two_requests(p_best_offset_prefetch_model_checker)
    for time in (3, 4, 5):
        _sample(p_best_offset_prefetch_model_checker, time, req=req_a)
        assert p_best_offset_prefetch_model_checker.train_progress(first).retired is None
    with pytest.raises(AssertionError, match=r"missing REQ retirement.*A.*edge 6"):
        _sample(p_best_offset_prefetch_model_checker, 6, req=req_a)


def test_duplicate_req_after_retirement_rejected(p_best_offset_prefetch_model_checker):
    _, _, req_a, req_b = _two_requests(p_best_offset_prefetch_model_checker)
    _sample(p_best_offset_prefetch_model_checker, 3, req=req_a, req_ready=True)
    _sample(p_best_offset_prefetch_model_checker, 4, req=req_b, req_ready=True)
    p_best_offset_prefetch_model_checker.assert_settled()
    with pytest.raises(AssertionError, match="unexpected first REQ valid at edge 5"):
        _sample(p_best_offset_prefetch_model_checker, 5, req=req_a, req_ready=True)


def test_younger_req_deadline_checked_while_older_waits(p_best_offset_prefetch_model_checker):
    _, _, req_a, _ = _two_requests(p_best_offset_prefetch_model_checker, second_window=2)
    _sample(p_best_offset_prefetch_model_checker, 3, req=req_a)
    with pytest.raises(AssertionError, match=r"missing REQ retirement.*B.*edge 4"):
        _sample(p_best_offset_prefetch_model_checker, 4, req=req_a)
