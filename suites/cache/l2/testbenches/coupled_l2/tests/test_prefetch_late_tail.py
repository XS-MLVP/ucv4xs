"""Check terminal obligations when 52 VBOP reads acknowledge before their tails."""

import json

import pytest

from suites.cache.l2.testbenches.coupled_l2.checker import (
    check_burst_chi,
    check_burst_training,
    check_delayed_prefetch_ingress,
    check_hot_gets,
    check_read_tl,
)
from suites.cache.l2.testbenches.coupled_l2.env.cache_replay import CacheReplay, ROOT
from suites.cache.l2.testbenches.coupled_l2.env.chi_wire import bits
from suites.cache.l2.testbenches.coupled_l2.env.scenario_support import compare_all
from suites.cache.l2.testbenches.coupled_l2.env.vbop_burst import VbopBurstMonitor
from suites.cache.l2.testbenches.coupled_l2.model import GetExpectation, delayed_prefetch_targets, delayed_prefetch_training


_SOURCE = "prefetch-52-get-20261222"
_EDGES = 69273
_FILES = {
    "clean-six/inner.json": "0f9826582b1b71838e2cda6958c8fb2a01b7aa35767ba69a1437ebde59f917dc",
    "clean-six/outer.json": "ad3b4efdf04307618b00e2e7572316c5995d8ad26c22184e541de25d28b827dd",
    "clean-six/parent.fst": "09ce4b68a55ae38c8b84aaca26e501e63357e53f27a00870ab57c214c151d7e6",
    "clean-six.json": "b81b631a38049c2e62392484f9c6471e50fd4b8b8d68bf7fdec517de0733cbb1",
}


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
def test_early_compack_late_tail_with_hot_gets(coupled_l2_native_dut, record_property):
    replay = CacheReplay(coupled_l2_native_dut, _SOURCE, _EDGES, _FILES, check_links=True)
    monitor = VbopBurstMonitor(replay)
    replay.run((monitor.observe,), tlb_observer=monitor.observe_tlb)

    training = tuple(delayed_prefetch_training())
    goals = delayed_prefetch_targets()
    demand = check_burst_training(monitor, replay.tl[:6 * len(training)], training)
    prefetch = check_delayed_prefetch_ingress(monitor, goals, _EDGES)
    settled = check_burst_chi(replay.chi, demand, prefetch)
    delayed = sorted((settled[pa] for pa in goals), key=lambda read: read.last)
    schedule = json.loads((ROOT / "operator_inputs" / _SOURCE / "clean-six.json").read_text())
    assert [read.address for read in delayed] == [goals[index] for index in schedule["order"]]
    first_tail = delayed[0].last
    assert [read.last for read in delayed] == list(range(first_tail, first_tail + len(goals)))

    hot = tuple(GetExpectation(pa, (0, 0), 144 + index) for index, pa in enumerate(
        (0x810B6340, 0x810B6640, 0x810B6540, 0x810B6240)
    ))
    hot_events = replay.tl[6 * len(training):]
    check_hot_gets(hot_events, hot)
    assert all(settled[line.pa].last < hot_events[0].edge for line in hot)
    assert hot_events[0].edge < delayed[-1].last < hot_events[-1].edge
    replay.check_link_drain()
    assert _EDGES - 1 - max(hot_events[-1].edge, delayed[-1].last) >= 32

    # Exercise all fields at one terminal beat in each lane. The checker
    # must keep the data obligation live even though CompAck was accepted.
    rejected = 0
    for lane in range(4):
        selected = next(read for read in delayed if (read.address >> 6) & 3 == lane)
        index, = (i for i, (edge, channel, _) in enumerate(replay.chi)
                  if edge == selected.last and channel == "rx_dat")
        edge, channel, word = replay.chi[index]
        for bit, diagnostic in (
            (4, "identity"), (26, "identity|unmatched CompData"),
            (49, "response/payload"), (53, "response/payload"), (55, "response/payload"),
            (65, "identity"), (79, "identity"), (98, "response/payload"),
            (130, "response/payload"), (386, "response/payload"), (418, "response/payload"),
        ):
            altered = replay.chi.copy()
            altered[index] = edge, channel, word ^ (1 << bit)
            with pytest.raises(AssertionError, match=diagnostic):
                check_burst_chi(altered, demand, prefetch)
            rejected += 1
        with pytest.raises(AssertionError, match="CHI unsettled TxnIDs/DBIDs"):
            check_burst_chi(replay.chi[:index] + replay.chi[index + 1:], demand, prefetch)
        rejected += 1

    replay.record(record_property)
    record_property("checked_training_prefetch_hot_controls", f"2252/52/4/{rejected}")
    record_property("prefetch_txn_dbid_first_ack_last", json.dumps([
        (read.address, read.txn, read.dbid, read.first, read.ack, read.last) for read in delayed
    ]))


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.scenario("S-PFTRAIN-ENABLE")
def test_training_causes_prefetch_and_preserves_demand(
    coupled_l2_native_dut, record_property, ut_check,
):
    """Compare public CHI prefetch consequences and demand payloads."""

    replay = CacheReplay(coupled_l2_native_dut, _SOURCE, _EDGES, _FILES, check_links=True)
    tlb_edges = []

    def observe_tlb(edge):
        tlb_edges.append(edge)

    replay.run(tlb_observer=observe_tlb)
    replay.check_link_drain()
    assert replay.reset_release == 9

    training = tuple(delayed_prefetch_training())
    goals = tuple(delayed_prefetch_targets())
    goal_set = set(goals)
    nobreak_ok = True
    try:
        for index, line in enumerate(training):
            check_read_tl(
                replay.tl[6 * index:6 * (index + 1)],
                line,
                index,
            )

        hot = tuple(GetExpectation(pa, (0, 0), 144 + index) for index, pa in enumerate(
            (0x810B6340, 0x810B6640, 0x810B6540, 0x810B6240)
        ))
        hot_events = replay.tl[6 * len(training):]
        check_hot_gets(hot_events, hot)
    except AssertionError:
        hot = ()
        hot_events = ()
        nobreak_ok = False

    observed_txreqs = tuple(
        bits(word, 72, 48)
        for _, channel, word in replay.chi
        if channel == "tx_req"
    )
    observed_prefetch = tuple(
        address for address in observed_txreqs if address in goal_set
    )
    demand_addresses = {line.pa for line in training}
    demand_addresses.update(line.pa for line in hot)
    unexpected_txreqs = tuple(
        address for address in observed_txreqs
        if address not in goal_set and address not in demand_addresses
    )
    cause_ok = (
        len(observed_prefetch) == len(goals)
        and set(observed_prefetch) == goal_set
        and not unexpected_txreqs
        and all(0x80000000 <= address < 0x82000000 for address in observed_prefetch)
    )
    compare_all(ut_check, (
        ("M-PFTRAIN-CAUSE", (True, tuple(sorted(goals))), (
            cause_ok,
            tuple(sorted(observed_prefetch)),
        )),
        ("M-PFTRAIN-NOBREAK", True, nobreak_ok),
    ))
    replay.record(record_property)
    record_property("training_prefetch_txreq_count", len(observed_prefetch))
    record_property("training_unexpected_txreqs", unexpected_txreqs)
    record_property("training_tlb_request_edges", tuple(tlb_edges))
