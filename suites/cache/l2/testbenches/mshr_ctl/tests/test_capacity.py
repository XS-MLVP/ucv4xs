"""Check the independently driven Slice 0 capacity contrast on real RTL."""

from copy import deepcopy
from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.mshr_ctl.checker import CapacityChecker
from suites.cache.l2.testbenches.mshr_ctl.transactions import CapacityReplay


_CROSS_GROUP_DBIDS = (0xA58, 0xE58)
_SLOT0_DBIDS = (0x560, 0xA1F)


@pytest.mark.parametrize("reads", [14, 15])
@pytest.mark.parametrize("projection", ["outer", "inner"])
def test_capacity(mshr_ctl_capacity_replay, reads, projection):
    mshr_ctl_capacity_replay.run(CapacityReplay(reads, projection))


@pytest.mark.parametrize("window", [
    "single", "same-group", "cross-group", "high-same-group",
    "high-same-group-9-10", "high-same-group-10-11", "high-same-group-11-12",
    "high-same-group-12-13", "high-same-group-13-14",
])
def test_txreq_wait(mshr_ctl_capacity_replay, window):
    mshr_ctl_capacity_replay.run(CapacityReplay(15, "outer", txreq_wait=window))


def test_serial_local_grants_for_two_reads(mshr_ctl_capacity_replay):
    mshr_ctl_capacity_replay.run(CapacityReplay(
        14, "inner", distinct_dbids=True, read_retry=True, dual_read_retry=True,
    ))


@pytest.mark.parametrize(
    ("window", "peer_dbids"),
    [
        pytest.param("single", None, id="single"),
        pytest.param("same-group", None, id="same-group"),
        pytest.param("cross-group", None, id="cross-group"),
        pytest.param("cross-group", _CROSS_GROUP_DBIDS, id="cross-group-peer-dbid-forward"),
        pytest.param("cross-group", _CROSS_GROUP_DBIDS[::-1], id="cross-group-peer-dbid-swapped"),
        pytest.param("cross-group", (0x120, 0x520), id="cross-group-peer-dbid-bit5-bit8"),
        pytest.param("high-same-group", (0xA57, 0xBF6), id="high-same-group-peer-dbid"),
        pytest.param((1, 2), (0xD00, 0x500), id="same-half-1-2"),
        pytest.param((3, 4), (0x150, 0x4A0), id="same-half-3-4"),
        pytest.param((5, 6), (0x1A0, 0x520), id="same-half-5-6"),
        pytest.param((6, 7), (0x520, 0x200), id="same-half-6-7"),
        pytest.param((10, 11), (0x420, 0x421), id="same-half-10-11"),
        pytest.param((12, 13), (0x5A0, 0x080), id="same-half-12-13"),
    ],
)
def test_txrsp_wait(mshr_ctl_capacity_replay, window, peer_dbids):
    mshr_ctl_capacity_replay.run(CapacityReplay(
        14, "inner", distinct_dbids=True, txrsp_wait=window, peer_dbids=peer_dbids
    ))


def test_read_retry_after_matching_local_grant(mshr_ctl_capacity_replay):
    mshr_ctl_capacity_replay.run(CapacityReplay(14, "inner", distinct_dbids=True, read_retry=True))


def test_read_retry_zero_credit_type(mshr_ctl_capacity_replay):
    mshr_ctl_capacity_replay.run(
        CapacityReplay(14, "inner", distinct_dbids=True, read_retry=True, retry_credit_type=0)
    )


def test_read_retry_high_credit_type(mshr_ctl_capacity_replay):
    mshr_ctl_capacity_replay.run(
        CapacityReplay(14, "inner", distinct_dbids=True, read_retry=True, retry_credit_type=15)
    )


def test_read_retry_competes_with_new_read(mshr_ctl_capacity_replay):
    mshr_ctl_capacity_replay.run(
        CapacityReplay(14, "inner", distinct_dbids=True, read_retry=True, retry_with_new_read=True)
    )


def test_mainpipe_wait_for_grantdata(mshr_ctl_capacity_replay):
    mshr_ctl_capacity_replay.run(CapacityReplay(14, "inner", distinct_dbids=True, mainpipe_wait="single"))


def test_mainpipe_wait_for_two_grantdata_tasks(mshr_ctl_capacity_replay):
    mshr_ctl_capacity_replay.run(CapacityReplay(14, "inner", distinct_dbids=True, mainpipe_wait="same-group"))


def test_mainpipe_wait_for_cross_group_grantdata(mshr_ctl_capacity_replay):
    mshr_ctl_capacity_replay.run(CapacityReplay(14, "inner", distinct_dbids=True, mainpipe_wait="cross-group"))


@pytest.mark.parametrize("first_slot", [
    pytest.param(1, id="1-2"),
    pytest.param(3, id="3-4"),
    pytest.param(5, id="5-6"),
    pytest.param(6, id="6-7"),
])
def test_mainpipe_wait_for_low_pair(mshr_ctl_capacity_replay, first_slot):
    mshr_ctl_capacity_replay.run(CapacityReplay(14, "inner", distinct_dbids=True,
                                    mainpipe_low_pair=first_slot))


@pytest.mark.parametrize(
    ("reads", "slot0_dbids"),
    [
        pytest.param(14, None, id="14"),
        pytest.param(15, None, id="15"),
        pytest.param(14, _SLOT0_DBIDS, id="slot0-two-generations"),
    ],
)
def test_compack_uses_peer_dbid(mshr_ctl_capacity_replay, reads, slot0_dbids):
    mshr_ctl_capacity_replay.run(CapacityReplay(reads, "inner", distinct_dbids=True, slot0_dbids=slot0_dbids))


@pytest.mark.modelcheck
@pytest.mark.parametrize("stale_ack", [False, True], ids=["current-dbid", "stale-dbid"])
def test_slot0_compack_checker_control(stale_ack):
    checker = CapacityChecker(CapacityReplay(14, "inner", distinct_dbids=True, slot0_dbids=_SLOT0_DBIDS))
    first, second = checker.ledger.reads[:2]
    for read in (first, second):
        offer = read.issue + 3
        txreq = replace(checker.ledger.expected(offer), txreq_inputs=((0,), (0,)))
        checker._compare_txreq(offer, txreq)
        ack_edge = read.first_data + 2
        sample = replace(checker.ledger.expected(ack_edge), txrsp_inputs=((0,), (0,)), txrsp_trace=0)
        if stale_ack and read == second:
            stale = replace(sample, txrsp=(1, 2, _SLOT0_DBIDS[0], 2))
            with pytest.raises(AssertionError, match=f"capacity edge {ack_edge} TXRSP identity/ready"):
                checker._compare_ack(ack_edge, stale)
            assert checker._accepted_ack == {first: first.first_data + 2}
            assert checker._pending_ack == {second.slot: second}
            return
        checker._compare_ack(ack_edge, sample)
    assert checker._accepted_ack == {first: first.first_data + 2, second: second.first_data + 2}
    assert not checker._pending_ack


@pytest.mark.modelcheck
def test_capacity_checker_controls():
    replay = CapacityReplay(15, "outer")
    checker = CapacityChecker(replay)
    control = CapacityChecker(CapacityReplay(14, "outer"))
    mutations = {
        1156: ("block", (False, False)),  # ignore the valid reservation in S2
        1185: ("block", (True, False)),   # treat the 15-read history as the 14-read control
        1186: ("block", (True, False)),   # drop S3 from the reservation count
        1188: ("probe_data", 1),         # wrong Probe payload for this clean line
        1202: ("probe_ack_errors", (0, 1)),
        1205: ("block", (True, False)),   # release before the final pipeline reservation clears
        1233: ("data_response", (1, 0, 4, 2, 0, 2)),  # route slot 0's second generation to slot 1
        1235: ("grant_status", (0, 0, 1)),  # report corrupt data for a successful CompData
        1243: ("pipe_task", (1, 1, 2, 0x2008, 5, 64, 0, 1)),  # wrong recipient
    }
    for edge in range(12, replay.length):
        for active_checker in (checker, control):
            sample = active_checker.ledger.expected(edge)
            if sample.allocation is not None and sample.next_slot is None:
                next_sample = active_checker.ledger.expected(edge + 1)
                new_slot, = set(next_sample.slots).difference(sample.slots)
                sample = replace(sample, next_slot=new_slot.slot)
            if active_checker is checker and edge in mutations:
                field, value = mutations[edge]
                with pytest.raises(AssertionError, match=f"capacity edge {edge} {field}:"):
                    checker.compare(edge, replace(sample, **{field: value}))
            active_checker.compare(edge, sample)
    for active_checker in (checker, control):
        active_checker.finish()


@pytest.mark.modelcheck
def test_peer_dbid_checker_control():
    checker = CapacityChecker(CapacityReplay(14, "inner", distinct_dbids=True))
    for edge in range(12, checker.ledger.replay.length):
        sample = checker.ledger.expected(edge)
        if sample.allocation is not None:
            sample = replace(sample, next_slot=checker.ledger.expected(edge + 1).slots[-1].slot)
        if edge == 1234:
            wrong_ack = replace(sample, txrsp=(1, 2, 0, 2))
            with pytest.raises(AssertionError, match="capacity edge 1234 txrsp"):
                checker.compare(edge, wrong_ack)
        checker.compare(edge, sample)
    checker.finish()


@pytest.mark.modelcheck
def test_txreq_wait_checker_controls():
    first = 1116
    replay = CapacityReplay(15, "outer", txreq_wait="same-group")
    for internal_accepts, address, failure in (
        ((0,), 0x20080040, "internal accepts"),
        ((), 0x20080080, "TXREQ payload"),
    ):
        checker = CapacityChecker(replay)
        sample = replace(checker.ledger.expected(first), txreq_inputs=((0,), internal_accepts),
                         txreq=(0, 0, 7, address, 1, 1))
        with pytest.raises(AssertionError, match=f"capacity edge {first}.*{failure}"):
            checker._compare_txreq(first, sample)
    checker = CapacityChecker(replay)
    with pytest.raises(AssertionError, match="CompData withheld"):
        checker.before_response(1233)


@pytest.mark.modelcheck
def test_high_txreq_wait_checker_controls():
    checker = CapacityChecker(CapacityReplay(15, "outer", txreq_wait="high-same-group"))
    ledger = checker.ledger
    first, second = ledger.reads[9:11]
    wait = ledger.wait_edges
    stalled = replace(ledger.expected(wait.start), txreq=(0, *first.txreq_payload()),
                      txreq_inputs=((first.slot,), ()))
    wrong_accept = replace(stalled, txreq_inputs=((first.slot,), (first.slot,)))
    with pytest.raises(AssertionError, match="internal accepts"):
        deepcopy(checker)._compare_txreq(wait.start, wrong_accept)
    checker._compare_txreq(wait.start, stalled)

    both = (first.slot, second.slot)
    opening = replace(ledger.expected(wait.stop), txreq_inputs=(both, (first.slot,)),
                      txreq=(1, *first.txreq_payload()))
    mixed = replace(opening, txreq=(1, first.slot, *second.txreq_payload()[1:]))
    with pytest.raises(AssertionError, match="TXREQ payload"):
        deepcopy(checker)._compare_txreq(wait.stop, mixed)

    for chosen, remaining in ((first, second), (second, first)):
        control = deepcopy(checker)
        control._compare_txreq(wait.stop, replace(
            opening, txreq_inputs=(both, (chosen.slot,)), txreq=(1, *chosen.txreq_payload()),
        ))
        with pytest.raises(AssertionError, match="TXREQ candidates"):
            deepcopy(control)._compare_txreq(wait.stop + 1, replace(
                opening, txreq_inputs=((), ()), txreq=None,
            ))
        control._compare_txreq(wait.stop + 1, replace(
            opening, txreq_inputs=((remaining.slot,), (remaining.slot,)),
            txreq=(1, *remaining.txreq_payload()),
        ))
        assert control._accepted_txreq == {chosen: wait.stop, remaining: wait.stop + 1}


@pytest.mark.modelcheck
def test_serial_local_grants_checker_controls():
    checker = CapacityChecker(CapacityReplay(
        14, "inner", distinct_dbids=True, read_retry=True, dual_read_retry=True,
    ))
    ledger = checker.ledger
    first, second = ledger.retries
    for read in ledger.retries:
        ack, _, _ = ledger.retries[read]
        with pytest.raises(AssertionError, match="RetryAck withheld"):
            checker.before_response(ack)
        checker._accepted_txreq[read] = read.issue + 3
        checker.before_response(ack)

    _, grant, kind = ledger.retries[first]
    _, later_grant, later_kind = ledger.retries[second]
    queries = ((first.slot, ledger.retry_home, kind), (second.slot, ledger.retry_home, later_kind))
    idle = ledger.expected(grant)
    waiting = replace(idle, credit_queries=queries)
    checker._compare_retry_credit(grant - 1, waiting)
    checker.before_response(grant)
    with pytest.raises(AssertionError, match="local grant identity/count"):
        checker._compare_retry_credit(grant, replace(waiting, credit_grants=(second.slot,)))
    checker._compare_retry_credit(grant, replace(waiting, credit_grants=(first.slot,)))

    def reissue(read, credit):
        payload = read.txreq_payload()
        return replace(idle, txreq=(1, *payload[:3], 0, payload[4]),
                       txreq_inputs=((read.slot,), (read.slot,)),
                       request_credit=(ledger.retry_home, credit, 6))

    with pytest.raises(AssertionError, match="TXREQ candidates"):
        deepcopy(checker)._compare_txreq(grant + 1, reissue(second, later_kind))
    with pytest.raises(AssertionError, match="retry target or credit mismatch"):
        deepcopy(checker)._compare_txreq(grant + 1, reissue(first, later_kind))
    checker._compare_txreq(grant + 1, reissue(first, kind))
    with pytest.raises(AssertionError, match="TXREQ candidates"):
        deepcopy(checker)._compare_txreq(grant + 2, reissue(first, kind))

    with pytest.raises(AssertionError, match="credit query identity"):
        checker._compare_retry_credit(grant + 1, idle)
    checker._compare_retry_credit(grant + 1, replace(idle, credit_queries=queries[1:]))
    with pytest.raises(AssertionError, match="CompData withheld"):
        checker.before_response(second.first_data + 1)
    checker.before_response(later_grant)
    checker._compare_retry_credit(later_grant, replace(
        idle, credit_queries=queries[1:], credit_grants=(second.slot,),
    ))
    checker._compare_txreq(later_grant + 1, reissue(second, later_kind))
    checker.before_response(second.first_data + 1)


@pytest.mark.modelcheck
def test_txrsp_wait_checker_controls():
    replay = CapacityReplay(14, "inner", distinct_dbids=True, txrsp_wait="same-group")
    checker = CapacityChecker(replay)
    first, second = checker.ledger.reads[1:3]
    checker._accepted_txreq = {first: 1116, second: 1119}
    first_ack = (0, 2, checker.ledger.dbid(first), 2)
    wait = replace(checker.ledger.expected(1234), txrsp=first_ack,
                   txrsp_inputs=((0,), ()), txrsp_trace=0)
    checker._compare_ack(1234, wait)
    overlap = replace(wait, txrsp_inputs=((0,), (0,)))
    with pytest.raises(AssertionError, match="TXRSP internal accepts"):
        checker._compare_ack(1235, overlap)
    checker._compare_ack(1235, wait)
    first_offer = replace(wait, txrsp=(1, *first_ack[1:]), txrsp_inputs=((0, 1), (0,)))
    wrong_home = replace(first_offer, txrsp=(1, 3, first_ack[2], 2))
    with pytest.raises(AssertionError, match="TXRSP identity/ready"):
        deepcopy(checker)._compare_ack(1236, wrong_home)
    truncated = replace(first_offer, txrsp=(1, 2, first_ack[2] & 0xF, 2))
    with pytest.raises(AssertionError, match="TXRSP identity/ready"):
        deepcopy(checker)._compare_ack(1236, truncated)
    checker._compare_ack(1236, first_offer)
    with pytest.raises(AssertionError, match="TXRSP identity/ready"):
        checker._compare_ack(1237, replace(first_offer, txrsp_inputs=((1,), (0,))))
    checker._compare_ack(1237, replace(first_offer, txrsp=(1, 2, checker.ledger.dbid(second), 2),
                                      txrsp_inputs=((1,), (1,))))
    assert set(checker._accepted_ack) == {first, second}

    before_close = checker.ledger.expected(1237)
    slots = tuple(replace(slot, will_free=True) if slot.slot == first.slot else slot
                  for slot in before_close.slots)
    with pytest.raises(AssertionError, match="premature release"):
        checker._compare_read_completion(1237, replace(before_close, slots=slots))


@pytest.mark.modelcheck
def test_cross_group_txrsp_checker_controls():
    replay = CapacityReplay(14, "inner", distinct_dbids=True, txrsp_wait="cross-group")
    checker = CapacityChecker(replay)
    ledger = checker.ledger
    first, second = ledger.reads[8:10]
    checker._accepted_txreq = {read: read.issue + 3 for read in (first, second)}
    wait = ledger.ack_wait_edges
    checker._compare_ack(wait.start, replace(ledger.expected(wait.start),
                         txrsp=(0, 2, ledger.dbid(first), 2),
                         txrsp_inputs=((first.slot,), ()), txrsp_trace=0))

    candidates = (first.slot, second.slot)
    both = replace(ledger.expected(wait.stop), txrsp=(1, 2, ledger.dbid(second), 2),
                   txrsp_inputs=(candidates, (second.slot,)), txrsp_trace=0)
    for wrong_ack, wrong_accepts, failure in (
        ((1, 2, ledger.dbid(second) & 0xF, 2), (second.slot,), "identity/ready"),
        ((1, 2, ledger.dbid(second), 2), (first.slot,), "internal accepts"),
    ):
        with pytest.raises(AssertionError, match=f"TXRSP {failure}"):
            deepcopy(checker)._compare_ack(wait.stop, replace(
                both, txrsp=wrong_ack, txrsp_inputs=(candidates, wrong_accepts)
            ))

    for selected, remaining in ((first, second), (second, first)):
        control = deepcopy(checker)
        control._compare_ack(wait.stop, replace(both, txrsp=(1, 2, ledger.dbid(selected), 2),
                             txrsp_inputs=(candidates, (selected.slot,))))
        assert set(control._accepted_ack) == {selected}

        tail = replace(both, txrsp=(1, 2, ledger.dbid(remaining), 2),
                       txrsp_inputs=((remaining.slot,), (remaining.slot,)))
        lost = replace(tail, txrsp=None, txrsp_inputs=((), ()))
        with pytest.raises(AssertionError, match="TXRSP candidates"):
            deepcopy(control)._compare_ack(wait.stop + 1, lost)
        control._compare_ack(wait.stop + 1, tail)
        assert set(control._accepted_ack) == {first, second}


@pytest.mark.modelcheck
def test_cross_group_peer_dbid_checker_controls():
    for dbids in (_CROSS_GROUP_DBIDS, _CROSS_GROUP_DBIDS[::-1]):
        replay = CapacityReplay(14, "inner", distinct_dbids=True,
                                txrsp_wait="cross-group", peer_dbids=dbids)
        checker = CapacityChecker(replay)
        ledger = checker.ledger
        first, second = ledger.reads[8:10]
        checker._accepted_txreq = {read: read.issue + 3 for read in (first, second)}
        wait = ledger.ack_wait_edges

        waiting = replace(ledger.expected(wait.start), txrsp=(0, 2, dbids[0], 2),
                          txrsp_inputs=((first.slot,), ()), txrsp_trace=0)
        with pytest.raises(AssertionError, match="TXRSP identity/ready"):
            deepcopy(checker)._compare_ack(
                wait.start, replace(waiting, txrsp=(0, 2, dbids[0] ^ (1 << 10), 2))
            )
        checker._compare_ack(wait.start, waiting)

        candidates = (first.slot, second.slot)
        for winner in (0, 1):
            selected, remaining = (first, second)[winner], (first, second)[1 - winner]
            offered_dbid, remaining_dbid = dbids[winner], dbids[1 - winner]
            control = deepcopy(checker)
            sample = replace(ledger.expected(wait.stop), txrsp=(1, 2, offered_dbid, 2),
                             txrsp_inputs=(candidates, (selected.slot,)), txrsp_trace=0)
            # The other DBID is also live. Only the full identity ties the
            # public handshake to the slot that actually consumed it.
            with pytest.raises(AssertionError, match="TXRSP internal accepts"):
                deepcopy(control)._compare_ack(
                    wait.stop, replace(sample, txrsp=(1, 2, offered_dbid ^ (1 << 10), 2))
                )
            control._compare_ack(wait.stop, sample)
            assert set(control._accepted_ack) == {selected}
            control._compare_ack(wait.stop + 1, replace(
                sample, txrsp=(1, 2, remaining_dbid, 2),
                txrsp_inputs=((remaining.slot,), (remaining.slot,))
            ))
            assert set(control._accepted_ack) == {first, second}


@pytest.mark.modelcheck
def test_high_same_group_txrsp_checker_controls():
    replay = CapacityReplay(14, "inner", distinct_dbids=True, txrsp_wait="high-same-group",
                            peer_dbids=(0xA57, 0xBF6))
    checker = CapacityChecker(replay)
    ledger = checker.ledger
    first, second = ledger.reads[9:11]
    checker._accepted_txreq = {read: read.issue + 3 for read in (first, second)}
    wait = ledger.ack_wait_edges
    waiting = replace(ledger.expected(wait.start), txrsp=(0, 2, ledger.dbid(first), 2),
                      txrsp_inputs=((first.slot,), ()), txrsp_trace=0)
    for edge in wait:
        checker._compare_ack(edge, waiting)
    assert not checker._accepted_ack

    pair = (first.slot, second.slot)
    both = replace(waiting, txrsp=(1, 2, ledger.dbid(second), 2),
                   txrsp_inputs=(pair, (second.slot,)))
    with pytest.raises(AssertionError, match="TXRSP identity/ready"):
        deepcopy(checker)._compare_ack(wait.stop, replace(both, txrsp=(1, 2, 0xA56, 2)))
    with pytest.raises(AssertionError, match="TXRSP candidates"):
        deepcopy(checker)._compare_ack(wait.stop, replace(both, txrsp_inputs=((7, *pair), (7,))))

    for chosen, remaining in ((first, second), (second, first)):
        control = deepcopy(checker)
        control._compare_ack(wait.stop, replace(
            both, txrsp=(1, 2, ledger.dbid(chosen), 2), txrsp_inputs=(pair, (chosen.slot,))
        ))
        with pytest.raises(AssertionError, match="TXRSP candidates"):
            deepcopy(control)._compare_ack(wait.stop + 1, replace(
                both, txrsp=None, txrsp_inputs=((), ())
            ))
        control._compare_ack(wait.stop + 1, replace(
            both, txrsp=(1, 2, ledger.dbid(remaining), 2),
            txrsp_inputs=((remaining.slot,), (remaining.slot,))
        ))
        assert control._accepted_ack == {chosen: wait.stop, remaining: wait.stop + 1}

    feedback = first.first_data + 6
    with pytest.raises(AssertionError, match="replacement feedback withheld"):
        checker.before_response(feedback)
    checker._accepted_grants[first] = first.first_data + 3
    checker.before_response(feedback)


@pytest.mark.modelcheck
def test_adjacent_same_half_txrsp_checker_controls():
    checker = CapacityChecker(CapacityReplay(
        14, "inner", distinct_dbids=True, txrsp_wait=(1, 2), peer_dbids=(0xD00, 0x500),
    ))
    ledger = checker.ledger
    first, second = ledger.reads[2:4]
    wait = ledger.ack_wait_edges
    for read, edge in ((first, wait.start - 1), (second, wait.stop - 1)):
        with pytest.raises(AssertionError, match="CompData withheld"):
            checker.before_response(edge)
        checker._accepted_txreq[read] = read.issue + 3
        checker.before_response(edge)

    waiting = replace(
        ledger.expected(wait.start), txrsp=(0, 2, ledger.dbid(first), 2),
        txrsp_inputs=((first.slot,), ()), txrsp_trace=0,
    )
    with pytest.raises(AssertionError, match="TXRSP internal accepts"):
        deepcopy(checker)._compare_ack(
            wait.start, replace(waiting, txrsp_inputs=((first.slot,), (first.slot,))),
        )
    for edge in wait:
        checker._compare_ack(edge, waiting)

    candidates = (first.slot, second.slot)
    for chosen, remaining in ((first, second), (second, first)):
        control = deepcopy(checker)
        dbid = ledger.dbid(chosen)
        opening = replace(waiting, txrsp=(1, 2, dbid, 2),
                          txrsp_inputs=(candidates, (chosen.slot,)))
        with pytest.raises(AssertionError, match="TXRSP internal accepts"):
            deepcopy(control)._compare_ack(
                wait.stop, replace(opening, txrsp=(1, 2, dbid ^ (1 << 11), 2)),
            )
        control._compare_ack(wait.stop, opening)
        tail = replace(opening, txrsp=(1, 2, ledger.dbid(remaining), 2),
                       txrsp_inputs=((remaining.slot,), (remaining.slot,)))
        with pytest.raises(AssertionError, match="TXRSP candidates"):
            deepcopy(control)._compare_ack(
                wait.stop + 1, replace(tail, txrsp=None, txrsp_inputs=((), ())),
            )
        control._compare_ack(wait.stop + 1, tail)
        assert control._accepted_ack == {chosen: wait.stop, remaining: wait.stop + 1}


@pytest.mark.modelcheck
def test_read_retry_checker_controls():
    replay = CapacityReplay(14, "inner", distinct_dbids=True, read_retry=True)
    checker = CapacityChecker(replay)
    ledger = checker.ledger
    read = ledger.retry_read
    with pytest.raises(AssertionError, match="RetryAck withheld"):
        checker.before_response(ledger.retry_ack_edge)
    checker._accepted_txreq[read] = read.issue + 3
    checker.before_response(ledger.retry_ack_edge)

    edge = ledger.retry_grant_edge
    sample = ledger.expected(edge)
    wrong_query = ((read.slot, ledger.retry_home, ledger.credit_type ^ 1),)
    with pytest.raises(AssertionError, match="credit query identity"):
        checker._compare_retry_credit(edge - 1, replace(sample, credit_queries=wrong_query))
    with pytest.raises(AssertionError, match="local PCrdGrant withheld"):
        checker.before_response(edge)
    query = ((read.slot, ledger.retry_home, ledger.credit_type),)
    checker._compare_retry_credit(edge - 1, replace(sample, credit_queries=query))
    checker.before_response(edge)
    with pytest.raises(AssertionError, match="local grant identity/count"):
        checker._compare_retry_credit(edge, replace(sample, credit_queries=query, credit_grants=(1,)))
    checker._compare_retry_credit(edge, replace(sample, credit_queries=query, credit_grants=(0,)))

    waiting = replace(ledger.expected(edge - 1), txreq=(1, read.slot, 7, read.address >> 2, 0, 1),
                      txreq_inputs=((read.slot,), (read.slot,)), request_credit=(2, 10, 6))
    with pytest.raises(AssertionError, match="TXREQ candidates"):
        checker._compare_txreq(edge - 1, waiting)
    with pytest.raises(AssertionError, match="CompData withheld"):
        checker.before_response(read.first_data + 1)
    checker._compare_txreq(edge + 1, waiting)
    checker.before_response(read.first_data + 1)
    with pytest.raises(AssertionError, match="TXREQ candidates"):
        checker._compare_txreq(edge + 2, waiting)


@pytest.mark.modelcheck
def test_read_retry_zero_credit_type_checker_controls():
    replay = CapacityReplay(14, "inner", distinct_dbids=True, read_retry=True, retry_credit_type=0)
    checker = CapacityChecker(replay)
    ledger = checker.ledger
    read = ledger.retry_read
    checker._accepted_txreq[read] = read.issue + 3
    edge = ledger.retry_grant_edge
    idle = ledger.expected(ledger.retry_ack_edge - 1)
    query = ((read.slot, ledger.retry_home, 0),)
    checker._compare_retry_credit(ledger.retry_ack_edge - 1, idle)
    with pytest.raises(AssertionError, match="credit query identity"):
        checker._compare_retry_credit(ledger.retry_ack_edge - 1, replace(idle, credit_queries=query))
    with pytest.raises(AssertionError, match="local PCrdGrant withheld"):
        checker.before_response(edge)
    with pytest.raises(AssertionError, match="credit query identity"):
        checker._compare_retry_credit(edge - 1, replace(idle, credit_queries=((read.slot, 0, 0),)))
    checker._compare_retry_credit(edge - 1, replace(idle, credit_queries=query))
    checker.before_response(edge)
    matched = replace(idle, credit_queries=query, credit_grants=(read.slot,))
    with pytest.raises(AssertionError, match="local grant identity/count"):
        checker._compare_retry_credit(edge, replace(matched, credit_grants=(read.slot + 1,)))
    retry = replace(idle, txreq=(1, read.slot, 7, read.address >> 2, 0, 1),
                    txreq_inputs=((read.slot,), (read.slot,)), request_credit=(2, 0, 6))
    with pytest.raises(AssertionError, match="TXREQ candidates"):
        checker._compare_txreq(edge, retry)
    checker._compare_retry_credit(edge, matched)
    with pytest.raises(AssertionError, match="retry target or credit mismatch"):
        deepcopy(checker)._compare_txreq(edge + 1, replace(retry, request_credit=(2, 10, 6)))
    checker._compare_txreq(edge + 1, retry)
    checker.before_response(read.first_data + 1)
    with pytest.raises(AssertionError, match="TXREQ candidates"):
        checker._compare_txreq(edge + 2, retry)


@pytest.mark.modelcheck
def test_read_retry_high_credit_type_checker_control():
    replay = CapacityReplay(14, "inner", distinct_dbids=True, read_retry=True, retry_credit_type=15)
    checker = CapacityChecker(replay)
    ledger = checker.ledger
    read = ledger.retry_read
    checker._accepted_txreq[read] = read.issue + 3
    edge = ledger.retry_grant_edge + 1
    offer = replace(ledger.expected(edge), txreq=(1, read.slot, 7, read.address >> 2, 0, 1),
                    txreq_inputs=((read.slot,), (read.slot,)), request_credit=(2, 15, 6))
    with pytest.raises(AssertionError, match="retry target or credit mismatch"):
        checker._compare_txreq(edge, replace(offer, request_credit=(2, 10, 6)))
    checker._compare_txreq(edge, offer)
    checker.before_response(read.first_data + 1)


@pytest.mark.modelcheck
def test_mainpipe_pair_checker_controls():
    for window in ("same-group", "cross-group"):
        _check_mainpipe_pair_controls(CapacityReplay(14, "inner", distinct_dbids=True,
                                                     mainpipe_wait=window))
    _check_mainpipe_pair_controls(CapacityReplay(14, "inner", distinct_dbids=True,
                                                 mainpipe_low_pair=3))


def _check_mainpipe_pair_controls(replay):
    checker = CapacityChecker(replay)
    first, second = checker.ledger.paired_grant_reads
    accept = checker.ledger.mainpipe_accepts[0]
    checker._completed_data.update((first, second))
    candidates = (first.slot, second.slot)
    task, status = checker.ledger.grant_task(first, ready=False)
    waiting = replace(checker.ledger.expected(accept), pipe_task=task, grant_status=status,
                      mainpipe_inputs=(candidates, ()))
    checker._compare_paired_mainpipe(accept - 1, waiting)
    with pytest.raises(AssertionError, match="MainPipe internal accepts"):
        deepcopy(checker)._compare_paired_mainpipe(
            accept - 1, replace(waiting, mainpipe_inputs=(candidates, (first.slot,)))
        )
    assert checker.grant_read_accepted_at(accept - 1) is None

    for offered in (first, second):
        control = deepcopy(checker)
        task, status = control.ledger.grant_task(offered, ready=True)
        selected = replace(waiting, pipe_task=task, grant_status=status,
                           mainpipe_inputs=(candidates, (offered.slot,)))
        wrong_source = (*task[:5], task[5] ^ 1, *task[6:])
        with pytest.raises(AssertionError, match="MainPipe GrantData identity"):
            deepcopy(control)._compare_paired_mainpipe(accept, replace(selected, pipe_task=wrong_source))
        control._compare_paired_mainpipe(accept, selected)
        control._record_grant_task(accept, selected)
        assert control.grant_read_accepted_at(accept) == offered
        with pytest.raises(AssertionError, match="MainPipe candidates"):
            control._compare_paired_mainpipe(accept + 1, selected)
        other = second if offered == first else first
        last_accept = control.ledger.mainpipe_accepts[-1]
        task, status = control.ledger.grant_task(other, ready=True)
        remaining = replace(waiting, pipe_task=task, grant_status=status,
                            mainpipe_inputs=((other.slot,), (other.slot,)))
        control._compare_paired_mainpipe(last_accept, remaining)
        control._record_grant_task(last_accept, remaining)
        assert control.grant_read_accepted_at(last_accept) == other

        if replay.mainpipe_low_pair is not None:
            feedback_edge = last_accept + 3
            control._next_edge = feedback_edge
            feedback = replace(control.ledger.expected(feedback_edge, control._accepted_grants),
                               txreq_inputs=((), ()), txrsp_inputs=((), ()))
            stale = replace(feedback, replacement_feedback=(offered.slot, 0))
            with pytest.raises(AssertionError, match="replacement_feedback"):
                deepcopy(control).compare(feedback_edge, stale)
            control.compare(feedback_edge, feedback)


@pytest.mark.modelcheck
def test_retry_new_read_checker_control():
    checker = CapacityChecker(CapacityReplay(14, "inner", distinct_dbids=True, read_retry=True,
                                              retry_with_new_read=True))
    ledger = checker.ledger
    retry, new_read = ledger.retry_read, ledger.competing_read
    checker._accepted_txreq[retry] = retry.issue + 3
    edge = ledger.retry_grant_edge + 1
    offer = replace(ledger.expected(edge), txreq=(1, *new_read.txreq_payload()),
                    request_credit=(0, 0, 6),
                    txreq_inputs=((retry.slot, new_read.slot), (new_read.slot,)))
    lost_retry = replace(offer, txreq_inputs=((new_read.slot,), (new_read.slot,)))
    with pytest.raises(AssertionError, match="TXREQ candidates"):
        deepcopy(checker)._compare_txreq(edge, lost_retry)
    checker._compare_txreq(edge, offer)
    with pytest.raises(AssertionError, match="CompData withheld"):
        checker.before_response(retry.first_data + 1)
    retry_offer = replace(offer, txreq=(1, retry.slot, 7, retry.address >> 2, 0, 1),
                          request_credit=(ledger.retry_home, ledger.credit_type, 6),
                          txreq_inputs=((retry.slot,), (retry.slot,)))
    checker._compare_txreq(edge + 1, retry_offer)
    checker.before_response(retry.first_data + 1)


def test_compack_uses_slot14_peer_dbid(mshr_ctl_capacity_replay):
    mshr_ctl_capacity_replay.run(CapacityReplay(15, "outer", last_read_dbid=0x1A0))


@pytest.mark.modelcheck
def test_slot14_peer_dbid_checker_control():
    checker = CapacityChecker(CapacityReplay(15, "outer", last_read_dbid=0x1A0))
    read = checker.ledger.reads[-1]
    ack_edge = read.first_data + 2
    checker._accepted_txreq[read] = read.issue + 3
    expected = replace(checker.ledger.expected(ack_edge),
                       txrsp_inputs=((read.slot,), (read.slot,)), txrsp_trace=0)
    bad_dbid = checker.ledger.dbid(read) ^ (1 << 8)
    with pytest.raises(AssertionError, match="identity/ready"):
        deepcopy(checker)._compare_ack(ack_edge, replace(expected, txrsp=(1, 2, bad_dbid, 2)))
    checker._compare_ack(ack_edge, expected)
    assert checker._accepted_ack == {read: ack_edge}
