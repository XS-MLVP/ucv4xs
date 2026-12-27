"""Exercise a same-set, different-tag arrival around a legal line replay."""

from ucv.runtime import historical_path

import hashlib
import json
from pathlib import Path

import pytest

from suites.cache.l2.testbenches.l2top.checker import SameSetLedger, check_same_set_data, check_short_request_buffer_allocation, copyback_field
from suites.cache.l2.testbenches.l2top.env import replay_public_inputs
from suites.cache.l2.testbenches.l2top.env.driver import RequestBufferDriver, SameSetDriver
from suites.cache.l2.testbenches.l2top.env.request_buffer import RequestBufferMonitor
from suites.cache.l2.testbenches.l2top.transactions import PEER_DAT, SameSetRequest


INPUT = (
    historical_path("l2", "l2top")
    / "operator_inputs" / "dual-issue-20261217" / "dual-outer" / "dual1.json"
)
PREFIX_SHA256 = "38807572227586b7245b3a2ebf69d49d53df7d59e2bc51eaa035eadbdc78b662"
START = 1062
EDGE_COUNT = 1400
X, Y = 0x80040000, 0x80080000
DATA = {
    X: tuple(copyback_field(flit, 130, 256) for flit in PEER_DAT),
    Y: (
        0x3A4C5E60728496A8BADCEEF011234557799BBDDFF00E1D2C3B4A5968778695A4,
        0xEEDDCBBA897867564534231201FFEEDDCCBBAA998877665544332211A5B6C7D8,
    ),
}


@pytest.mark.parametrize("overlap", [
    pytest.param(True, id="overlap"),
    pytest.param(False, id="spaced"),
])
def test_same_set_distinct_tags(l2top_registered_l2top, record_property, overlap):
    run_same_set(l2top_registered_l2top, record_property, overlap=overlap)


@pytest.mark.parametrize("delay", [
    pytest.param(38, id="short"),
    pytest.param(160, id="long"),
])
def test_request_buffer_wait_for_fill(l2top_registered_l2top, record_property, delay):
    ledger = run_same_set(l2top_registered_l2top, record_property, overlap=True, first_response_delay=delay)
    req_edge, txn = ledger.requests_seen[X]
    acquire_edge = ledger.accepted["acquire_x"]
    first_dat_edge, address, dat_txn, beat = ledger.chi_data.completed_beats[0]
    assert (address, dat_txn, beat) == (X, txn, 0)
    assert req_edge < acquire_edge < first_dat_edge, ("first fill must follow accepted Acquire", ledger.events)
    assert first_dat_edge >= req_edge + delay, ("first fill earlier than peer schedule", ledger.events)


def run_same_set(l2top_registered_l2top, record_property, *, overlap, first_response_delay=None):
    assert (X >> 6) & 0xfff == (Y >> 6) & 0xfff == 0 and X >> 18 != Y >> 18
    requests = {
        "get_x": SameSetRequest(2, 0, X),
        "acquire_x": SameSetRequest(0, 0, X),
        "get_y": SameSetRequest(2, 1 if overlap else 0, Y),
    }
    raw = INPUT.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == PREFIX_SHA256
    prefix = {
        int(edge): values for edge, values in json.loads(raw)["changes"].items()
        if int(edge) < START
    }
    ledger = SameSetLedger(requests, DATA, overlap=overlap, first_response_delay=first_response_delay)
    driver = SameSetDriver(ledger, START)
    try:
        replay_public_inputs(
            l2top_registered_l2top, prefix, EDGE_COUNT, ledger.observe, drive=driver.prepare,
        )
        ledger.finish(EDGE_COUNT)
    finally:
        print("same-set public handshakes", ledger.events)
        record_property("same_set_events", json.dumps(ledger.events))
    with pytest.raises(AssertionError, match="get_y D beat 0 payload"):
        check_same_set_data("get_y", DATA[X][0], 0, DATA[Y])
    return ledger


@pytest.mark.parametrize("wait_edges", [pytest.param(2, id="short"), pytest.param(40, id="long")])
def test_request_buffer_third_slot(l2top_registered_l2top, record_property, wait_edges):
    check_request_buffer_slot(l2top_registered_l2top, record_property, (X, Y, 0x800C0000), wait_edges, 16)


@pytest.mark.parametrize("wait_edges", [pytest.param(2, id="short"), pytest.param(62, id="long")])
def test_request_buffer_fourth_slot(l2top_registered_l2top, record_property, wait_edges):
    check_request_buffer_slot(
        l2top_registered_l2top, record_property, (X, Y, 0x800C0000, 0x80100000), wait_edges, 32,
        bypass=wait_edges == 2,
    )


def test_request_buffer_fourth_slot_short_allocation(l2top_registered_l2top, record_property):
    check_request_buffer_slot(
        l2top_registered_l2top, record_property, (X, Y, 0x800C0000, 0x80100000), 17, 32,
        short_allocation=True,
    )


def check_request_buffer_slot(
    l2top_registered_l2top, record_property, addresses, wait_edges, threshold, *,
    bypass=False, short_allocation=False,
):
    names = "xyzw"[:len(addresses)]
    assert len({pa >> 18 for pa in addresses}) == len(addresses)
    assert {pa & 0x3FFFF for pa in addresses} == {0}
    requests = {
        f"{kind}_{name}": SameSetRequest(lane, source, address)
        for kind, lane in (("get", 2), ("acquire", 0))
        for source, (name, address) in enumerate(zip(names, addresses, strict=True))
    }
    alternate_payloads = (
        (int.from_bytes(bytes(range(128, 160)), "little"), int.from_bytes(bytes(range(192, 224)), "little")),
        (int.from_bytes(bytes(range(32, 64)), "little"), int.from_bytes(bytes(range(96, 128)), "little")),
    )
    payloads = DATA | dict(zip(addresses[2:], alternate_payloads[:len(addresses) - 2], strict=True))
    raw = INPUT.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == PREFIX_SHA256
    prefix = {int(edge): values for edge, values in json.loads(raw)["changes"].items() if int(edge) < START}
    ledger = SameSetLedger(requests, payloads, overlap=True)
    driver = RequestBufferDriver(ledger, START, wait_edges, addresses[-1])
    monitor = RequestBufferMonitor(l2top_registered_l2top, len(addresses))

    def observe(edge, read):
        ledger.observe(edge, read)
        if edge >= START:
            monitor.sample(edge)

    try:
        replay_public_inputs(l2top_registered_l2top, prefix, EDGE_COUNT, observe, drive=driver.prepare)
        ledger.finish_requests(EDGE_COUNT)
        match = [(address >> 18, 0, 0x40 + source) for source, address in enumerate(addresses)]
        candidates = [
            edge for edge, ingress, slots in monitor.samples
            if ingress == match[-1] and not slots[-1][0] and [slot[1:4] for slot in slots[:-1]] == match[:-1]
            and all(slot[0] for slot in slots[:-1])
        ]
        assert len(candidates) == 1, ("accepted input with lower slots live", candidates)
        start, = candidates
        entries = [(edge, slots[-1]) for edge, _, slots in monitor.samples
                   if slots[-1][0] and slots[-1][1:4] == match[-1]]
        if bypass:
            assert monitor.routing[start] == (1, 0, match[-1]) and not entries, (
                "fourth accepted request must bypass to the same output identity", start, monitor.routing[start], entries,
            )
            print(f"fourth request accepted and bypassed at {start} with three lower slots live")
        else:
            assert monitor.routing[start][:2] == (0, 1), ("target slot allocation", start, monitor.routing[start])
            assert entries and entries[0][0] == start + 1
            assert [edge for edge, _ in entries] == list(range(start + 1, start + 1 + len(entries)))
            assert [slot[4] for _, slot in entries] == list(range(1, len(entries) + 1))
            waiting = [(edge, slot) for edge, slot in entries if not slot[-1] and (slot[-2] or slot[-3])]
            assert waiting, ("target slot must report an actual dependency", entries)
            assert (len(waiting) >= threshold) == (wait_edges >= threshold), ("slot wait threshold", waiting)
            assert (max(slot[4] for _, slot in entries) >= threshold) == (wait_edges >= threshold)
            print(f"slot {len(addresses) - 1} accepted at {start}, peak timer {entries[-1][1][4]}")
        for name, address in zip(names, addresses, strict=True):
            _, txn = ledger.requests_seen[address]
            assert [beat for _, pa, received, beat in ledger.chi_data.completed_beats
                    if pa == address and received == txn] == [0, 1]
            assert ledger.e_edges[f"acquire_{name}"] > ledger.d_beats[f"acquire_{name}"][-1]
        if short_allocation:
            window = check_short_request_buffer_allocation(
                ledger, monitor.samples, monitor.routing, monitor.outgoing, match, wait_edges,
            )
            record_property("request_buffer_short_allocation", json.dumps(window))
            print("Slot 3 ingress, DAT0/1, MSHR clear, output, release, wait count:", window)
            start, _, _, _, retire, _, _ = window
            initial_index = next(index for index, sample in enumerate(monitor.samples) if sample[0] == start + 1)
            edge, ingress, slots = monitor.samples[initial_index]
            _, txn = ledger.requests_seen[addresses[-1]]
            mshr_id = txn & 0xff
            wrong_wait = 1 << ((mshr_id + 1) % 16)
            wrong_slot = (*slots[3][:5], wrong_wait, *slots[3][6:])
            wrong_samples = monitor.samples.copy()
            wrong_samples[initial_index] = (edge, ingress, (*slots[:3], wrong_slot))
            with pytest.raises(AssertionError, match="slot-3 MSHR dependency identity") as failure:
                check_short_request_buffer_allocation(
                    ledger, wrong_samples, monitor.routing, monitor.outgoing, match, wait_edges,
                )
            assert failure.value.args == (("slot-3 MSHR dependency identity", edge, wrong_wait, 1 << mshr_id),)
            with pytest.raises(AssertionError, match="slot-3 allocation required"):
                check_short_request_buffer_allocation(
                    ledger, monitor.samples, monitor.routing | {start: (1, 0, match[-1])},
                    monitor.outgoing, match, wait_edges,
                )
            with pytest.raises(AssertionError, match="slot-3 output identity"):
                check_short_request_buffer_allocation(
                    ledger, monitor.samples, monitor.routing,
                    monitor.outgoing | {retire: (*match[-1][:2], match[0][2])}, match, wait_edges,
                )
            with pytest.raises(AssertionError, match="unique slot-3 output"):
                check_short_request_buffer_allocation(
                    ledger, monitor.samples, monitor.routing,
                    monitor.outgoing | {retire + 1: match[-1]}, match, wait_edges,
                )
        uid = f"acquire_{names[-1]}"
        with pytest.raises(AssertionError, match=f"{uid} D beat 1 payload"):
            check_same_set_data(uid, payloads[addresses[-1]][0], 1, payloads[addresses[-1]])
    finally:
        record_property("request_buffer_handshakes", json.dumps(ledger.events))
        record_property("request_buffer_samples", json.dumps(monitor.samples))
        print("RequestBuffer events:", ledger.events)
        print("RequestBuffer allocation samples:", [
            (edge, ingress, tuple(slot[:5] for slot in slots))
            for edge, ingress, slots in monitor.samples if ingress or any(slot[4] in (1, threshold) for slot in slots)
        ])
