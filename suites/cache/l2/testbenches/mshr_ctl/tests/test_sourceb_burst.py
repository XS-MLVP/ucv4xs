"""Check the fixed four-address snoop burst on the registered RTL."""

from copy import deepcopy
from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.mshr_ctl.checker import SourceBBurstChecker
from suites.cache.l2.testbenches.mshr_ctl.env.replay import audit_burst_projections
from suites.cache.l2.testbenches.mshr_ctl.transactions import CapacitySample, SourceBBurstReplay, SourceBBurstSample


@pytest.mark.parametrize("delay", [60, 0], ids=["burst60", "burst0"])
@pytest.mark.parametrize("projection", ["inner", "outer"])
def test_sourceb_burst(mshr_ctl_sourceb_burst, delay, projection):
    mshr_ctl_sourceb_burst.run(SourceBBurstReplay(delay, projection))


def test_sourceb_full_queue(mshr_ctl_sourceb_burst):
    mshr_ctl_sourceb_burst.run(SourceBBurstReplay(60, "inner", hold_four=True))


def test_mixed_snoop_mainpipe_wait(mshr_ctl_sourceb_burst):
    mshr_ctl_sourceb_burst.run(SourceBBurstReplay(60, "inner", mixed_snoops="late"))


def test_earlier_mixed_snoop_mainpipe_wait(mshr_ctl_sourceb_burst):
    mshr_ctl_sourceb_burst.run(SourceBBurstReplay(60, "inner", mixed_snoops="early"))


@pytest.mark.modelcheck
def test_burst_projection_valid_domains():
    differing_changes = (
        0, 1064, 1065, 1075, 1080, 1104, 1105, 1144, 1145, 1184, 1185,
        1226, 1234, 1242, 1250, 1414, 1464, 1514, 1564,
    )
    for delay in (0, 60):
        assert audit_burst_projections(delay) == differing_changes


@pytest.mark.modelcheck
def test_burst_checker_controls():
    checker = SourceBBurstChecker(SourceBBurstReplay(60, "inner"))
    dirty, clean = checker.ledger.lines[2:]
    checker.live = {0: (dirty, "snoop"), 1: (clean, "snoop")}
    checker.enqueued = {dirty: 1243, clean: 1251}
    channels = CapacitySample(
        slots=(), pipeline=(False, False), block=(False, False), next_slot=None,
        allocation=None, data_response=None, completion_response=None, probe_ack=None,
        probe_enqueue=None, probe_send=(0, *dirty.b_payload[:3]), txreq=None,
        txrsp=None, pipe_task=None, snoop_response=None, probe_data=0,
    )
    stalled = SourceBBurstSample(channels, None, None, None, False)
    checker._probe(1282, stalled)
    with pytest.raises(AssertionError, match="C before matching B"):
        checker.before_response(1330)
    with pytest.raises(AssertionError, match="sampled readiness"):
        checker._probe(1282, replace(stalled, channels=replace(
            channels, probe_send=(1, *dirty.b_payload[:3]),
        )))
    with pytest.raises(AssertionError, match="B payload"):
        checker._probe(1282, replace(stalled, channels=replace(channels, probe_data=1)))

    transfer = replace(stalled, b_ready=True, channels=replace(
        channels, probe_send=(1, *dirty.b_payload[:3]),
    ))
    checker._probe(1283, transfer)
    with pytest.raises(AssertionError, match="queued obligations"):
        checker._probe(1284, replace(stalled, channels=replace(channels, probe_send=None)))
    checker._probe(1284, replace(stalled, channels=replace(
        channels, probe_send=(0, *clean.b_payload[:3]),
    )))
    with pytest.raises(AssertionError, match="B payload"):
        checker._probe(1301, transfer)  # stale third probe offered for the fourth line
    checker._probe(1301, replace(transfer, channels=replace(
        channels, probe_send=(1, *clean.b_payload[:3]),
    )))

    checker.before_response(1330)
    good = replace(channels, probe_ack=(dirty.set_index, dirty.tag, 5, 1, 0), probe_ack_errors=(0, 0))
    with pytest.raises(AssertionError, match="C address/opcode/param/last"):
        checker._responses(1330, replace(good, probe_ack=(dirty.set_index, dirty.tag, 4, 1, 1)))
    checker._responses(1330, good)
    reply_channels = replace(channels, pipe_task=(1, 0, dirty.set_index, dirty.tag, 0, 0, 0, 1),
                             snoop_response=(2, dirty.snoop_id, 0, 1, 4))
    reply = replace(stalled, channels=reply_channels, snoop_route=4)
    with pytest.raises(AssertionError, match="before final C"):
        checker._snoop_response(1330, reply)
    checker._responses(1331, replace(good, probe_ack=(dirty.set_index, dirty.tag, 5, 1, 1)))
    with pytest.raises(AssertionError, match="route/identity/resp"):
        checker._snoop_response(1332, replace(reply, snoop_route=2))
    with pytest.raises(AssertionError, match="route/identity/resp"):
        checker._snoop_response(1332, replace(reply, channels=replace(
            reply_channels, snoop_response=(2, clean.snoop_id, 0, 1, 4),
        )))
    checker._snoop_response(1332, reply)

    clean_c = replace(good, probe_ack=(clean.set_index, clean.tag, 4, 1, 1))
    with pytest.raises(AssertionError, match="C address/opcode/param/last"):
        deepcopy(checker)._responses(1348, replace(
            clean_c, probe_ack=(clean.set_index, clean.tag, 5, 1, 1),
        ))
    checker._responses(1348, clean_c)
    clean_reply = replace(stalled, snoop_route=2, channels=replace(
        channels, pipe_task=(1, 1, clean.set_index, clean.tag, 0, 0, 0, 1),
        snoop_response=(2, clean.snoop_id, 0, 1, 0),
    ))
    checker._snoop_response(1349, clean_reply)
    assert set(checker.replied) == {dirty, clean}


@pytest.mark.modelcheck
def test_mixed_snoop_mainpipe_checker_controls():
    checker = SourceBBurstChecker(SourceBBurstReplay(60, "inner", mixed_snoops="late"))
    dirty, clean = checker.ledger.mixed_pair
    checker.live = {2: (dirty, "snoop"), 3: (clean, "snoop")}
    checker.c_done = {dirty, clean}
    channels = CapacitySample(
        slots=(), pipeline=(False, False), block=(False, False), next_slot=None,
        allocation=None, data_response=None, completion_response=None, probe_ack=None,
        probe_enqueue=None, probe_send=None, txreq=None, txrsp=None,
        pipe_task=(0, 2, dirty.set_index, dirty.tag, 0, 0, 0, 1),
        snoop_response=(2, dirty.snoop_id, 0, 1, 4), mainpipe_inputs=((2, 3), ()),
    )
    waiting = SourceBBurstSample(channels, None, 4, None, True, mainpipe_ready=False)
    first, second = checker.ledger.replay.mixed_window.accepts
    with pytest.raises(AssertionError, match="MainPipe internal accepts"):
        checker._check_mixed_mainpipe(first - 1, replace(waiting, channels=replace(
            channels, mainpipe_inputs=((2, 3), (2,)),
        )))
    checker._check_mixed_mainpipe(first - 1, waiting)
    checker._snoop_response(first - 1, waiting)
    assert checker.mixed_accepts == checker.replied == {}

    for won, left, slot, remaining_slot in ((dirty, clean, 2, 3), (clean, dirty, 3, 2)):
        control = deepcopy(checker)
        route, home, txn, opcode, resp = won.snoop_reply
        accepted = replace(waiting, snoop_route=route, mainpipe_ready=True, channels=replace(
            channels, pipe_task=(1, slot, won.set_index, won.tag, 0, 0, 0, 1),
            snoop_response=(home, txn, 0, opcode, resp), mainpipe_inputs=((2, 3), (slot,)),
        ))
        for bad_route, bad_response in (
            (route, (home, left.snoop_id, 0, opcode, resp)),
            (route, (home ^ 1, txn, 0, opcode, resp)),
            (left.snoop_reply[0], (home, txn, 0, opcode, left.snoop_reply[-1])),
        ):
            with pytest.raises(AssertionError, match="route/identity/resp"):
                control._snoop_response(first, replace(
                    accepted, snoop_route=bad_route,
                    channels=replace(accepted.channels, snoop_response=bad_response),
                ))
        control._check_mixed_mainpipe(first, accepted)
        control._snoop_response(first, accepted)
        assert control.mixed_accepts == {first: won}
        with pytest.raises(AssertionError, match="ineligible MainPipe candidate"):
            control._check_mixed_mainpipe(second, accepted)

        route, home, txn, opcode, resp = left.snoop_reply
        last = replace(accepted, snoop_route=route, channels=replace(
            accepted.channels, pipe_task=(1, remaining_slot, left.set_index, left.tag, 0, 0, 0, 1),
            snoop_response=(home, txn, 0, opcode, resp),
            mainpipe_inputs=((remaining_slot,), (remaining_slot,)),
        ))
        control._check_mixed_mainpipe(second, last)
        control._snoop_response(second, last)
        assert control.replied == {won: first, left: second}


@pytest.mark.modelcheck
def test_full_queue_checker_controls():
    replay = SourceBBurstReplay(60, "inner", hold_four=True)
    checker = SourceBBurstChecker(replay)
    line = checker.ledger.lines[0]
    channels = CapacitySample(
        slots=(), pipeline=(False, False), block=(False, False), next_slot=None,
        allocation=None, data_response=None, completion_response=None, probe_ack=None,
        probe_enqueue=None, probe_send=(0, *line.b_payload[:3]), txreq=None,
        txrsp=None, pipe_task=None, snoop_response=None, probe_data=0,
    )
    checker.enqueued = dict(zip(checker.ledger.lines, range(1227, 1252, 8)))
    edge = replay.full_hold.stop - 1
    full = SourceBBurstSample(channels, None, None, None, False, False)
    with pytest.raises(AssertionError, match="SourceB enqueue ready"):
        checker._probe(edge, replace(full, enqueue_ready=True))
    with pytest.raises(AssertionError, match="sampled readiness"):
        checker._probe(edge, replace(full, channels=replace(
            channels, probe_send=(1, *line.b_payload[:3]),
        )))
    checker._probe(edge, full)
    assert checker.full_edges == [edge] and not checker.probed
    with pytest.raises(AssertionError, match="obligations after drain"):
        checker._probe(replay.drain_window.stop, full)


@pytest.mark.parametrize("held", [True, False], ids=["held", "open"])
def test_pending_sourceb_probes(mshr_ctl_pending_probe_replay, held):
    from suites.cache.l2.testbenches.mshr_ctl.transactions import PendingProbeReplay

    mshr_ctl_pending_probe_replay.run(PendingProbeReplay(held))


@pytest.mark.modelcheck
def test_pending_sourceb_checker_controls():
    from suites.cache.l2.testbenches.mshr_ctl.checker import PendingProbeChecker
    from suites.cache.l2.testbenches.mshr_ctl.model import PendingProbeLedger
    from suites.cache.l2.testbenches.mshr_ctl.transactions import PendingProbeReplay

    replay = PendingProbeReplay(held=True)
    checker = PendingProbeChecker(replay, PendingProbeLedger(replay))
    reads = checker.ledger.fills.reads
    acquisitions = [(read.issue, 6, 1, 6, read.source, read.address, 0) for read in reads]
    checker.check_parent_acquires(acquisitions)
    for index in (0, len(reads) - 1):
        for offset in (-1, 1):
            shifted = acquisitions.copy()
            edge, *payload = shifted[index]
            shifted[index] = (edge + offset, *payload)
            with pytest.raises(AssertionError, match="parent A acceptance edge"):
                checker.check_parent_acquires(shifted)

    missing_last = acquisitions[:-1]
    with pytest.raises(ValueError, match=r"argument 2 is shorter"):
        checker.check_parent_acquires(missing_last)
    with pytest.raises(ValueError, match=r"argument 2 is longer"):
        checker.check_parent_acquires([*acquisitions, acquisitions[-1]])
    repeated_instead_of_last = [*missing_last, missing_last[-1]]
    with pytest.raises(AssertionError, match="parent A acceptance edge"):
        checker.check_parent_acquires(repeated_instead_of_last)

    queued, first, second = checker.ledger.lines[-3:]
    checker.live = {3: (queued, "snoop"), 4: (first, "snoop"), 5: (second, "snoop")}
    checker.enqueued[queued] = 1390
    channels = CapacitySample(
        slots=(), pipeline=(False, False), block=(False, False), next_slot=None,
        allocation=None, data_response=None, completion_response=None, probe_ack=None,
        probe_enqueue=(first.set_index, first.tag, 6, 2),
        probe_send=(1, *queued.b_payload[:3]), txreq=None, txrsp=None, pipe_task=None,
        snoop_response=None, probe_data=0,
    )
    release = SourceBBurstSample(
        channels, None, None, None, True, enqueue_ready=True,
        enqueue_contenders=((4, 5), (4,)), queue_depth=1,
    )
    wrong_owner = replace(channels, probe_enqueue=(second.set_index, second.tag, 6, 2))
    with pytest.raises(AssertionError, match="accepted owner"):
        deepcopy(checker)._probe(1409, replace(release, channels=wrong_owner))
    with pytest.raises(AssertionError, match="duplicate SourceB candidate"):
        checker._probe(1409, replace(release, enqueue_contenders=((4, 4, 5), (4,))))
    early_c = replace(channels, probe_ack=(first.set_index, first.tag, 4, 1, 1), probe_ack_errors=(0, 0))
    with pytest.raises(AssertionError, match="C before matching B"):
        checker._responses(1409, early_c)

    for winner_slot, winner, left_slot, left in ((4, first, 5, second), (5, second, 4, first)):
        control = deepcopy(checker)
        control._probe(1409, replace(
            release, enqueue_contenders=((4, 5), (winner_slot,)),
            channels=replace(channels, probe_enqueue=(winner.set_index, winner.tag, 6, 2)),
        ))
        following = replace(
            release, enqueue_contenders=((left_slot,), (left_slot,)),
            channels=replace(channels, probe_enqueue=(left.set_index, left.tag, 6, 2),
                             probe_send=(1, *winner.b_payload[:3])),
        )
        with pytest.raises(AssertionError, match="pending SourceB obligations"):
            deepcopy(control)._probe(1410, replace(following, enqueue_contenders=((), ())))
        with pytest.raises(AssertionError, match="duplicate or ineligible"):
            deepcopy(control)._probe(1410, replace(following, enqueue_contenders=((left_slot,), (winner_slot,))))
        control._probe(1410, following)
        assert control.enqueued == {queued: 1390, winner: 1409, left: 1410}
