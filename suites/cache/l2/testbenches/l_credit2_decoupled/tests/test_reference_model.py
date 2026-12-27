"""Offline replay checks for the LCredit2Decoupled input-history model.

The expected images, raw words, RAM words, and typed fields below are frozen
from docs/spec/design/l_credit2_decoupled.md and the verification
specification's manual histories.  They never read a live DUT output.  The
candidate rules remain inferred because no independent protocol contract is
present in the startup inputs.
"""

from dataclasses import dataclass, replace

import pytest
from toffee import ScoreboardMismatch

from suites.cache.l2.testbenches.l_credit2_decoupled.checker import OutstandingTransactions
from suites.cache.l2.testbenches.l_credit2_decoupled.coverage import QueueObservation, Snapshot
from suites.cache.l2.testbenches.l_credit2_decoupled.model import UID
from suites.cache.l2.testbenches.l_credit2_decoupled.transactions import Flit


pytestmark = [pytest.mark.selftest, pytest.mark.modelcheck]

# Verification spec, "基础 API 的最小固定历史与独立判据" and the manual
# histories used for model self-checks. Raw words, presentation fields and RAM
# words are fixed before replay. The RAM literals use the separate field
# concatenation in the design specification.
_A_FIELDS = (9, 0x401, 0x805, 0x25A, 0x5CA, 1, 0x100000000001, 1, 0, 1, 0, 1, 0x101, 0)
_Z_FIELDS = (9, 0x401, 0x805, 0x25A, 0x5CA, 0, 0x100000000001, 1, 0, 1, 0, 1, 0x101, 0)
_H_FIELDS = (9, 0x401, 0x805, 0x25A, 0x5CA, 0x10, 0x100000000001, 1, 0, 1, 0, 1, 0x101, 0)

_WORDS = {
    "A": (0x602580000000000857292D402C019, _A_FIELDS, 0x4C018054B4B94180000000000D602),
    "Z": (0x602580000000000817292D402C019, _Z_FIELDS, 0x4C018054B4B94080000000000D602),
    "H": (0x602580000000000C17292D402C019, _H_FIELDS, 0x4C018054B4B95080000000000D602),
}


@dataclass(frozen=True)
class Entry:
    uid: UID
    shape: str


@dataclass(frozen=True)
class Image:
    grant: bool = False
    credits: int = 0
    fifo: tuple[str, ...] = ()


@dataclass(frozen=True)
class Step:
    link: int
    ready: bool
    after: Image
    offer: str | None = None
    accepted: str | None = None
    completed: str | None = None
    zero_removed: str | None = None
    rejected: str | None = None
    reset: bool = False


EMPTY = Image()
QUIET = Step(0, True, EMPTY)
FIFO_ENTRIES = {
    "P": Entry(UID(0, 1), "A"),
    "A": Entry(UID(0, 2), "A"),
    "Z1": Entry(UID(0, 3), "Z"),
    "Z2": Entry(UID(0, 4), "Z"),
    "H": Entry(UID(0, 5), "H"),
}
FIFO = (
    Step(2, False, Image(True, 1), offer="P", rejected="P"),
    Step(2, True, Image(True, 1, ("A",)), offer="A", accepted="A"),
    Step(2, False, Image(True, 1, ("A", "Z1")), offer="Z1", accepted="Z1"),
    Step(2, False, Image(True, 1, ("A", "Z1", "Z2")), offer="Z2", accepted="Z2"),
    Step(0, True, Image(False, 0, ("Z1", "Z2", "H")), offer="H", accepted="H", completed="A"),
    Step(0, False, Image(False, 0, ("Z2", "H")), zero_removed="Z1"),
    Step(0, True, Image(False, 0, ("H",)), zero_removed="Z2"),
    Step(0, False, Image(False, 0, ("H",))),
    Step(0, True, EMPTY, completed="H"),
    QUIET,
    QUIET,
)
SPEND_ONLY = Step(0, True, Image(False, 0, ("A",)), offer="A", accepted="A")

FULL_ENTRIES = {f"F{i}": Entry(UID(0, i), "A") for i in range(1, 6)}
FULL = Image(False, 0, ("F1", "F2", "F3", "F4"))
FULL_PREFIX = (
    Step(2, False, Image(True, 1)),
    Step(2, False, Image(True, 2)),
    Step(2, False, Image(True, 3)),
    Step(2, False, Image(True, 4)),
    Step(2, False, Image(False, 3, ("F1",)), offer="F1", accepted="F1"),
    Step(2, False, Image(False, 2, ("F1", "F2")), offer="F2", accepted="F2"),
    Step(2, False, Image(False, 1, ("F1", "F2", "F3")), offer="F3", accepted="F3"),
    Step(2, False, FULL, offer="F4", accepted="F4"),
)
RELEASE_FULL = Step(2, True, Image(False, 0, ("F2", "F3", "F4")), completed="F1")
FULL_TAIL = (
    RELEASE_FULL,
    Step(2, False, Image(True, 1, ("F2", "F3", "F4"))),
    Step(0, True, Image(False, 0, ("F3", "F4", "F5")), offer="F5", accepted="F5", completed="F2"),
    Step(0, True, Image(False, 0, ("F4", "F5")), completed="F3"),
    Step(0, True, Image(False, 0, ("F5",)), completed="F4"),
    Step(0, True, EMPTY, completed="F5"),
    QUIET,
    QUIET,
)

RESET_ENTRIES = {
    "old": Entry(UID(0, 1), "A"),
    "new": Entry(UID(1, 1), "H"),
    "same_epoch": Entry(UID(0, 2), "H"),
}
RESET_PREFIX = (
    Step(2, False, Image(True, 1)),
    Step(2, False, Image(True, 2)),
    Step(0, False, Image(False, 1, ("old",)), offer="old", accepted="old"),
)
HOLD_RESET = Step(0, False, EMPTY, reset=True)


class Replay:
    """Convert fixed images to the production monitor's observation format."""

    def __init__(self, checker, entries):
        self.checker = checker
        self.entries = entries
        self.image = EMPTY
        self.write_address = self.read_address = 0
        assert (checker.model.epoch, checker.cycle, checker.last_edge) == (0, 0, None)
        assert checker.ledger == checker.pending == ()
        self.check_committed_image()

    def uid(self, name):
        return self.entries[name].uid if name is not None else None

    def snapshot(self, step, image, events, *, flit_word=0):
        shape = self.entries[image.fifo[0]].shape if image.fifo else "Z"
        fields = _WORDS[shape][1]
        valid = bool(image.fifo) and shape != "Z"
        return Snapshot(
            reset=step.reset,
            link_state=step.link,
            ready=step.ready,
            flit_valid=step.offer is not None,
            flit_word=flit_word,
            valid=valid,
            grant=image.grant,
            reclaim=image.credits == 0,
            fields=fields if valid else None,
            raw_opcode=fields[5],
            queue=QueueObservation(
                count=len(image.fifo),
                inflight=image.credits,
                pool=4 - image.credits,
                head_valid=bool(image.fifo),
                write_address=self.write_address,
                read_address=self.read_address,
                **events,
            ),
        )

    def check_committed_image(self):
        state = self.checker.model.state
        expected_uids = tuple(self.uid(name) for name in self.image.fifo)
        assert (state.issued, state.credits) == (self.image.grant, self.image.credits)
        assert tuple(offer.uid for offer in state.queue) == expected_uids
        assert self.checker.pending == tuple(sorted(expected_uids))

    def edge(self, step, *, wrong_fields=None, missing_write=False, stalled_write=False):
        word = 0
        ram = None
        offer = None
        if step.offer is not None:
            word, fields, ram = _WORDS[self.entries[step.offer].shape]
            flit = Flit(word, fields if wrong_fields is None else wrong_fields)
            offer = self.checker.offer(flit, probe=step.rejected is not None)
        accepted = step.accepted is not None
        removed = step.completed is not None or step.zero_removed is not None
        events = {
            "accept": accepted,
            "request": accepted,
            "write": None if missing_write else accepted,
            "read": removed,
            "write_data": ram if accepted else None,
        }
        before = self.snapshot(step, self.image, events, flit_word=word)
        self.write_address = (self.write_address + int(accepted and not stalled_write)) % 4
        self.read_address = (self.read_address + int(removed)) % 4
        after = self.snapshot(step, step.after, {}, flit_word=word)
        controls = dict(reset=step.reset, ready=step.ready, link_state=step.link)
        for snapshot in (before, after):
            self.checker.check_input(snapshot, offer=offer, **controls)
        result = self.checker.edge(before, after, offer, **controls)
        observed = (result.offered, result.accepted, result.completed, result.zero_removed, result.rejected)
        expected = (
            step.offer,
            None if missing_write else step.accepted,
            step.completed,
            step.zero_removed,
            step.rejected,
        )
        assert observed == tuple(self.uid(name) for name in expected)
        self.image = step.after
        self.check_committed_image()

    def play(self, steps):
        for step in steps:
            self.edge(step)

    def reset_control(self, asserted):
        before_cycle = self.checker.cycle
        if asserted:
            self.write_address = self.read_address = 0
        snapshot = self.snapshot(Step(0, False, EMPTY, reset=asserted), EMPTY, {})
        self.checker.check_input(snapshot, reset=asserted, ready=False, link_state=0, offer=None)
        self.checker.asynchronous(snapshot, assertion=asserted)
        assert self.checker.cycle == before_cycle
        self.image = EMPTY


def test_old_credit_fifo_and_adjacent_zero_entries(l_credit2_decoupled_reference_checker):
    replay = Replay(l_credit2_decoupled_reference_checker, FIFO_ENTRIES)
    replay.play(FIFO)
    assert l_credit2_decoupled_reference_checker.ledger == (
        (UID(0, 1), "rejected"),
        (UID(0, 2), "completed"),
        (UID(0, 3), "zero-removed"),
        (UID(0, 4), "zero-removed"),
        (UID(0, 5), "completed"),
    )
    l_credit2_decoupled_reference_checker.require_finished()


def test_spend_without_same_edge_grant(l_credit2_decoupled_reference_checker):
    replay = Replay(l_credit2_decoupled_reference_checker, FIFO_ENTRIES)
    replay.play((FIFO[0], SPEND_ONLY, Step(0, True, EMPTY, completed="A"), QUIET, QUIET))
    l_credit2_decoupled_reference_checker.require_finished()


def reject_changed_prediction(replay, monkeypatch, step, change, message):
    checker = replay.checker
    committed = checker.model.state
    predict = checker.model.predict

    def wrong_prediction(offer, **controls):
        return change(predict(offer, **controls), offer)

    monkeypatch.setattr(checker.model, "predict", wrong_prediction)
    with pytest.raises(ScoreboardMismatch, match=message):
        replay.edge(step)
    assert checker.model.state is committed


@pytest.mark.parametrize(
    ("index", "change", "message"),
    [
        pytest.param(
            0,
            lambda p, offer: replace(p, credits=0, accepted=offer, queue=(offer,)),
            "post-edge CK-DELIVER valid",
            id="borrow-current-grant",
        ),
        pytest.param(
            1,
            lambda p, _: replace(p, credits=0),
            "post-edge CK-RECLAIM credit settled",
            id="drop-concurrent-grant",
        ),
        pytest.param(
            2,
            lambda p, _: replace(p, queue=p.queue[::-1]),
            "post-edge CK-DELIVER valid",
            id="newest-before-head",
        ),
        pytest.param(
            2,
            lambda p, _: replace(p, queue=p.queue[:1], removed=p.queue[-1]),
            "post-edge CK-CAPACITY count",
            id="remove-zero-behind-head",
        ),
        pytest.param(
            5,
            lambda p, _: replace(p, queue=p.queue[1:]),
            "post-edge CK-DELIVER valid",
            id="merge-adjacent-zero-removals",
        ),
        pytest.param(
            5,
            lambda p, _: replace(p, queue=(p.removed, *p.queue), removed=None),
            "post-edge CK-CAPACITY count",
            id="zero-removal-requires-ready",
        ),
        pytest.param(
            7,
            lambda p, _: replace(p, queue=(), removed=p.head),
            "post-edge CK-DELIVER valid",
            id="truncate-opcode-to-four-bits",
        ),
    ],
)
def test_reject_wrong_fifo_prediction(l_credit2_decoupled_reference_checker, monkeypatch, index, change, message):
    replay = Replay(l_credit2_decoupled_reference_checker, FIFO_ENTRIES)
    replay.play(FIFO[:index])
    reject_changed_prediction(replay, monkeypatch, FIFO[index], change, message)


@pytest.mark.parametrize("stall_edges", [0, 2], ids=["release", "hold-full-then-release"])
def test_full_release_grants_on_following_edge(l_credit2_decoupled_reference_checker, stall_edges):
    replay = Replay(l_credit2_decoupled_reference_checker, FULL_ENTRIES)
    replay.play((*FULL_PREFIX, *((Step(2, False, FULL),) * stall_edges), *FULL_TAIL))
    assert l_credit2_decoupled_reference_checker.ledger == tuple((UID(0, i), "completed") for i in range(1, 6))
    l_credit2_decoupled_reference_checker.require_finished()


def test_reject_grant_using_post_removal_capacity(l_credit2_decoupled_reference_checker, monkeypatch):
    replay = Replay(l_credit2_decoupled_reference_checker, FULL_ENTRIES)
    replay.play(FULL_PREFIX)
    reject_changed_prediction(
        replay,
        monkeypatch,
        RELEASE_FULL,
        lambda p, _: replace(p, issued=True, credits=1),
        "post-edge CK-GRANT registered",
    )


@pytest.mark.parametrize("reset", [False, True], ids=["no-reset", "assert-hold-release"])
def test_epoch_and_completion_cleanup(l_credit2_decoupled_reference_checker, reset):
    replay = Replay(l_credit2_decoupled_reference_checker, RESET_ENTRIES)
    replay.play(RESET_PREFIX)
    assert l_credit2_decoupled_reference_checker.pending == (UID(0, 1),)
    if reset:
        replay.reset_control(True)
        replay.check_committed_image()
        assert l_credit2_decoupled_reference_checker.ledger == ((UID(0, 1), "cancelled"),)
        l_credit2_decoupled_reference_checker.require_finished()
        replay.edge(HOLD_RESET)
        replay.reset_control(False)
        replay.edge(Step(2, False, Image(True, 1)))
        next_offer, old_status = "new", "cancelled"
        assert l_credit2_decoupled_reference_checker.model.epoch == 1
    else:
        replay.edge(Step(0, True, Image(False, 1), completed="old"))
        assert l_credit2_decoupled_reference_checker.ledger == ((UID(0, 1), "completed"),)
        with pytest.raises(OutstandingTransactions, match="1 unused source credits"):
            l_credit2_decoupled_reference_checker.require_finished()
        next_offer, old_status = "same_epoch", "completed"
        assert l_credit2_decoupled_reference_checker.model.epoch == 0

    replay.play(
        (
            Step(0, True, Image(False, 0, (next_offer,)), offer=next_offer, accepted=next_offer),
            Step(0, True, EMPTY, completed=next_offer),
            QUIET,
            QUIET,
        )
    )
    assert l_credit2_decoupled_reference_checker.ledger == (
        (UID(0, 1), old_status),
        (replay.uid(next_offer), "completed"),
    )
    l_credit2_decoupled_reference_checker.require_finished()


def test_reject_state_leaking_through_reset(l_credit2_decoupled_reference_checker, monkeypatch):
    replay = Replay(l_credit2_decoupled_reference_checker, RESET_ENTRIES)
    replay.play(RESET_PREFIX)
    monkeypatch.setattr(l_credit2_decoupled_reference_checker.model, "reset", lambda: None)
    replay.reset_control(True)
    with pytest.raises(ScoreboardMismatch, match="pre-edge CK-DELIVER valid"):
        replay.edge(HOLD_RESET)


@pytest.mark.parametrize(
    ("field", "index", "bit"),
    [
        ("qos", 0, 0),
        ("srcID", 1, 0),
        ("txnID", 2, 0),
        ("fwdNID", 3, 0),
        ("fwdTxnID", 4, 0),
        ("opcode", 5, 4),
        ("addr", 6, 44),
        ("ns", 7, 0),
        ("doNotGoToSD", 8, 0),
        ("retToSrc", 9, 0),
        ("traceTag", 10, 0),
        ("mpam_perfMonGroup", 11, 0),
        ("mpam_partID", 12, 8),
        ("mpam_mpamNS", 13, 0),
    ],
    ids=[
        "qos",
        "srcID",
        "txnID",
        "fwdNID",
        "fwdTxnID",
        "opcode-bit4",
        "addr-bit44",
        "ns",
        "doNotGoToSD",
        "retToSrc",
        "traceTag",
        "mpam_perfMonGroup",
        "mpam_partID-bit8",
        "mpam_mpamNS",
    ],
)
def test_reject_single_wrong_frozen_field(l_credit2_decoupled_reference_checker, field, index, bit):
    replay = Replay(l_credit2_decoupled_reference_checker, FIFO_ENTRIES)
    replay.edge(FIFO[0])
    wrong = list(_A_FIELDS)
    wrong[index] ^= 1 << bit
    committed = l_credit2_decoupled_reference_checker.model.state
    with pytest.raises(ScoreboardMismatch, match=r"post-edge CK-DELIVER .*fields") as error:
        replay.edge(FIFO[1], wrong_fields=tuple(wrong))
    assert field in str(error.value)
    assert l_credit2_decoupled_reference_checker.model.state is committed
    assert l_credit2_decoupled_reference_checker.last_edge.before.flit_word == _WORDS["A"][0]
    assert l_credit2_decoupled_reference_checker.last_edge.after.fields == _A_FIELDS
    assert l_credit2_decoupled_reference_checker.pending == (UID(0, 2),)
    assert dict(l_credit2_decoupled_reference_checker.ledger)[UID(0, 2)] == "accepted"


@pytest.mark.parametrize("stalled_write", [False, True], ids=["correct-advance", "stuck-address"])
def test_address_comparison_requires_separate_write_evidence(l_credit2_decoupled_reference_checker, stalled_write):
    replay = Replay(l_credit2_decoupled_reference_checker, FIFO_ENTRIES)
    replay.edge(FIFO[0])
    if stalled_write:
        with pytest.raises(ScoreboardMismatch, match="CK-FIFO write_address advance"):
            replay.edge(FIFO[1], missing_write=True, stalled_write=True)
    else:
        replay.edge(FIFO[1], missing_write=True)
        with pytest.raises(OutstandingTransactions, match=r"unresolved observations .*accept/write/data"):
            l_credit2_decoupled_reference_checker.require_drained()
    assert l_credit2_decoupled_reference_checker.pending == (UID(0, 2),)
    assert dict(l_credit2_decoupled_reference_checker.ledger)[UID(0, 2)] == "offered"
