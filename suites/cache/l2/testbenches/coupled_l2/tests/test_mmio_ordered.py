"""Bounded ordered NC MMIO read/write and independently timed D acceptance."""

import pytest

from suites.cache.l2.testbenches.coupled_l2.checker import (
    check_mmio_ordered, check_mmio_receipt_overlap, check_mmio_retry, check_mmio_three_reads,
)
from suites.cache.l2.testbenches.coupled_l2.coverage import CoupledL2Coverage, Observation, SamplePhase
from suites.cache.l2.testbenches.coupled_l2.env.cache_replay import CacheReplay
from suites.cache.l2.testbenches.coupled_l2.env.mmio import MmioMonitor, MmioReadHome


VECTORS = {
    "read": (
        "931134b0d496b5e173a61751f48fc170b464986dafcfc386cb81219d8f3b7343",
        "7a96e997c5e4e579d173f66b610bdada3e3b140bce22b1895dcd417b083c15c9",
        "08f1de206e7620c0e48bef35205539130937fdde7cafdf9ed99d641b5ba15092",
    ),
    "late": (
        "b0f6eb024a36580002c2719c5f31ea02bafb33670b122314171eeab110adae60",
        "dbbc02593d99a51b286f5416fb8e54fbc8a77e5bc4ada7b569a26297c4e7679d",
        "b4d2eb061c7e458cbded83bc257bcf6ab25c9937f29b5f0de82d557f5471276b",
    ),
    "hold": (
        "404c9ceac58b32921fc86a39ea58b782ccf6308943dd7a199bfc15cab7ba09da",
        "0a14285647dd161b9ae8cb09474407ab6ba37da52221ecccfa87ffbee363eaa3",
        "987ba802ce32b5f753808bba52103e527105626578d41e9a0cc2b721758a0a6f",
    ),
    "store": (
        "3bcad1f909079785f9951d7f2606a026ce92fb08839a9157e7d886fd3c1bffe1",
        "88648573ff85e54371a0c9d9855ec92cd333de90ac080f65a2c2a52cd1e9664c",
        "b4f686becfd7cc327d6885990f6db095a13ece10589832158fe0df6cfb00edfe",
    ),
}


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.parametrize("case", ["read", "late", "hold", "store", "read_wait", "store_wait"])
def test_mmio_ordered(coupled_l2_native_dut, case, record_property):
    base = case.removesuffix("_wait")
    inner, outer, parent = VECTORS[base]
    replay = CacheReplay(
        coupled_l2_native_dut, "mmio-bridge-ordered-20261222", 1222,
        {"SHA256SUMS": "9052e885788f49024166fb94823c59a528e0a222b27ce1f9424139e68b75177d",
         f"{base}/inner.json": inner, f"{base}/outer.json": outer,
         f"{base}/cdp.fst": parent}, check_links=True,
    )
    wait = case.endswith("_wait")
    write = base == "store"
    late = base == "late"
    if wait:
        # A true wait at the CoupledL2 D boundary. The supplied "hold" waits
        # at the parent buffer only; the derived history applies to this DUT.
        ready = "auto_mmioBridge_mmio_in_d_ready"
        assert all(delta.get(ready, 1) == 1
                   for edge, delta in replay.changes.items() if 1076 <= edge <= 1084)
        replay.changes.setdefault(1076, {})[ready] = 0
        replay.changes.setdefault(1084, {})[ready] = 1
    monitor = MmioMonitor(replay)
    replay.run((monitor.observe,))
    replay.check_link_drain()
    assert replay.reset_release == 9
    assert not replay.tl
    args = (monitor.a, monitor.d, monitor.local, monitor.allocations, monitor.states)
    mode = dict(write=write, late=late, wait=wait)
    terminals = check_mmio_ordered(*args, replay.chi, **mode)

    for bit in (26, 69, 72, 122):
        wrong = replay.chi.copy()
        edge, channel, word = wrong[0]
        wrong[0] = edge, channel, word ^ (1 << bit)
        with pytest.raises(AssertionError, match="MMIO CHI flit sequence"):
            check_mmio_ordered(*args, wrong, **mode)
    with pytest.raises(AssertionError, match="MMIO CHI flit sequence"):
        check_mmio_ordered(*args, replay.chi[:-1], **mode)
    bad_alloc = [(monitor.allocations[0][0], 1), *monitor.allocations[1:]]
    with pytest.raises(AssertionError, match="MMIO entry allocation"):
        check_mmio_ordered(monitor.a, monitor.d, monitor.local, bad_alloc,
                           monitor.states, replay.chi, **mode)
    edge, ready, fields = monitor.d[0]
    bad_d = [(edge, ready, (*fields[:2], fields[2] ^ 1, *fields[3:])), *monitor.d[1:]]
    with pytest.raises(AssertionError, match="MMIO public D field"):
        check_mmio_ordered(monitor.a, bad_d, monitor.local, monitor.allocations,
                           monitor.states, replay.chi, **mode)
    first_terminal = terminals[0][1]
    bad_state = [(edge, 1, *fields) if edge == first_terminal else (edge, ready, *fields)
                 for edge, ready, *fields in monitor.states]
    with pytest.raises(AssertionError, match="MMIO entry availability"):
        check_mmio_ordered(monitor.a, monitor.d, monitor.local, monitor.allocations,
                           bad_state, replay.chi, **mode)
    index = next(i for i, row in enumerate(replay.chi) if row[1] == ("tx_dat" if write else "rx_dat"))
    for bit in (79, 98, 130, 386):
        wrong = replay.chi.copy()
        edge, channel, word = wrong[index]
        wrong[index] = edge, channel, word ^ (1 << bit)
        with pytest.raises(AssertionError, match="MMIO CHI flit sequence"):
            check_mmio_ordered(*args, wrong, **mode)

    coverage = CoupledL2Coverage()
    for number, (start, terminal, downstream, first, last) in enumerate(terminals):
        kind = "write_ack" if write else "read_data"
        history = "after_wait" if first < last else "immediate"
        outcome = ("write_after_stall" if write else "read_after_stall") if first < last else kind
        coverage.sample(Observation("SC-MMIO-D-NORMAL", outcome, last, SamplePhase.RISE,
                                    "checked public D and entry response", (kind, history)))
        coverage.sample(Observation("SC-MMIO-D-ERROR", "normal", last, SamplePhase.RISE,
                                    "checked normal D denied/corrupt"))
        if downstream != last:
            coverage.sample(Observation(
                "SC-MMIO-RETURN", "upstream_first" if last < downstream else "downstream_first",
                terminal, SamplePhase.RISE, "checked independent D and downstream obligations",
            ))
        if number:
            coverage.sample(Observation("SC-MMIO-RETURN", "entry_reused", start,
                                        SamplePhase.RISE, "checked entry 0 new request after retirement"))
    for row in monitor.local["chi_rx_rsp"]:
        coverage.sample(Observation("SC-CHI-ROUTE", "mmio_rsp", row[0], SamplePhase.RISE,
                                    "checked target MMIO entry RSP"))
    for row in monitor.local["chi_rx_dat"]:
        coverage.sample(Observation("SC-CHI-ROUTE", "mmio_dat", row[0], SamplePhase.RISE,
                                    "checked target MMIO entry DAT"))
    replay.record(record_property)
    record_property("mmio_entry_terminals", terminals)
    record_property("mmio_acceptance_and_return", {"allocations": monitor.allocations, "d": monitor.d})


def _controlled_read_replay(coupled_l2_native_dut, base):
    inner, outer, parent = VECTORS[base]
    return CacheReplay(
        coupled_l2_native_dut, "mmio-bridge-ordered-20261222", 1222,
        {"SHA256SUMS": "9052e885788f49024166fb94823c59a528e0a222b27ce1f9424139e68b75177d",
         f"{base}/inner.json": inner, f"{base}/outer.json": outer,
         f"{base}/cdp.fst": parent}, check_links=True,
    )


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
def test_mmio_ordered_retry(coupled_l2_native_dut, record_property):
    replay = _controlled_read_replay(coupled_l2_native_dut, "read")
    monitor = MmioMonitor(replay)
    home = MmioReadHome(replay, retry_type=10)
    observe_credit, consumed, pending = _observe_credit(replay, 0)

    replay.run((monitor.observe, home.observe, observe_credit))
    replay.check_link_drain()
    assert not replay.tl and replay.reset_release == 9
    args = (monitor.a, monitor.d, monitor.local, monitor.allocations, monitor.states)
    delivery = check_mmio_retry(*args, replay.chi, consumed, pending, 10)

    for index, bit, reason in (
        (0, 122, "wire identity"),
        (1, 26, "RetryAck identity"),
        (2, 15, "PCrdGrant identity"),
        (2, 66, "PCrdGrant identity"),
        (3, 125, "wire identity"),
        (5, 130, "CompData identity"),
    ):
        wrong = replay.chi.copy()
        edge, channel, word = wrong[index]
        wrong[index] = (edge, channel, word ^ (1 << bit))
        with pytest.raises(AssertionError, match=reason):
            check_mmio_retry(*args, wrong, consumed, pending, 10)
    with pytest.raises(AssertionError, match="event sequence"):
        check_mmio_retry(*args, replay.chi[:2] + replay.chi[3:], consumed, pending, 10)
    early = replay.chi.copy()
    early[3] = (replay.chi[2][0], *early[3][1:])
    with pytest.raises(AssertionError, match="retry prerequisites"):
        check_mmio_retry(*args, early, consumed, pending, 10)
    with pytest.raises(AssertionError, match="dequeue count"):
        check_mmio_retry(*args, replay.chi, [], pending, 10)

    coverage = CoupledL2Coverage()
    for outcome, edge in (
        ("matching_waiter", consumed[0][0]),
        ("protocol_credit_consumed", consumed[0][0]),
        ("retried", replay.chi[3][0]),
    ):
        coverage.sample(Observation("SC-CHI-RETRY", outcome, edge, SamplePhase.RISE,
                                     "checked ordered MMIO retry through shared credit queue"))
    replay.record(record_property)
    record_property("checked_ordered_mmio_retry", {"dequeue": consumed, "delivery": delivery,
                                                     "accepted_mmio": monitor.allocations})


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
def test_mmio_read_receipt_overlap(coupled_l2_native_dut, record_property):
    replay = _controlled_read_replay(coupled_l2_native_dut, "late")
    first, second = MmioMonitor(replay), MmioMonitor(replay, entry=1)
    home = MmioReadHome(replay, delayed_receipt=1133)
    replay.run((first.observe, second.observe, home.observe))
    replay.check_link_drain()
    assert not replay.tl and replay.reset_release == 9
    deliveries = check_mmio_receipt_overlap(first, second, replay.chi)

    for index, reason in ((3, "wire identity"), (4, "ReadReceipt response identity"),
                          (5, "CompData identity")):
        wrong = replay.chi.copy()
        edge, channel, word = wrong[index]
        wrong[index] = (edge, channel, word ^ (1 << 26))
        with pytest.raises(AssertionError, match=reason):
            check_mmio_receipt_overlap(first, second, wrong)
    early = replay.chi.copy()
    early[3] = (replay.chi[2][0], *early[3][1:])
    with pytest.raises(AssertionError, match="overlap sequencing"):
        check_mmio_receipt_overlap(first, second, early)
    replay.record(record_property)
    record_property("checked_mmio_receipt_overlap", {"allocations": first.allocations,
                                                       "deliveries": deliveries})


def _observe_credit(replay, slot):
    queue = replay.internal(tuple("pCrdQueue_s3.io_deq_" + name for name in (
        "ready", "valid", "bits_srcID", "bits_pCrdType",
    )))
    entry = replay.internal(tuple(f"mmioBridge.entries_{slot}.io_pCrd_" + name for name in (
        "grant", "query_valid", "query_bits_srcID", "query_bits_pCrdType",
    )))
    consumed, pending = [], []

    def observe_credit(edge):
        take, valid, source, kind = replay.sample(queue)
        grant, waiting, query_source, query_type = replay.sample(entry)
        if take or grant:
            consumed.append((edge, valid, source, kind, grant))
            assert take and grant, (edge, "MMIO shared dequeue must be consumed at entry")
        if waiting:
            pending.append((edge, query_source, query_type))

    return observe_credit, consumed, pending


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.parametrize("early", [True, False, "retry"], ids=["overlap", "late", "retry"])
def test_mmio_instruction_source(coupled_l2_native_dut, early, record_property):
    retry = early == "retry"
    early = bool(early)
    replay = _controlled_read_replay(coupled_l2_native_dut, "late")
    # Controlled CoupledL2 projection of the separate instruction source.
    # InstrUncacheEntry emits one aligned 8-byte Get. TLXbar_5 maps its
    # outer source 0 to 0x10 and routes this main-memory address to the bridge.
    instruction_pa, instruction_va = 0x80200058, 0x81010058
    assert instruction_pa % 8 == 0 and instruction_va % 8 == 0
    assert instruction_va >> 12 != instruction_pa >> 12
    assert instruction_va % 4096 == instruction_pa % 4096
    third_edge = 1129 if early else 1180
    third_slot = 2 if early else 0
    reads = [
        (1065, 0, 0, 0x80200000),
        (1125, 1, 1, 0x80200028),
        (third_edge, third_slot, 0x10, instruction_pa),
    ]
    prefix = MmioMonitor.PREFIX + "a_"
    fields = {"valid": 1, "bits_opcode": 4, "bits_param": 0, "bits_size": 3,
              "bits_source": 0x10, "bits_address": instruction_pa, "bits_mask": 255,
              "bits_data": 0, "bits_corrupt": 0, "bits_user_memBackType_MM": 1,
              "bits_user_memPageType_NC": 1}
    assert not any(name.startswith(prefix) for edge, changes in replay.changes.items()
                   if edge >= third_edge for name in changes)
    replay.changes.setdefault(third_edge, {}).update({prefix + name: value for name, value in fields.items()})
    entries = [MmioMonitor(replay, entry=slot) for slot in range(3)]
    home = MmioReadHome(replay, delayed_receipt=1133,
                        retry_type=10 if retry else None, retry_slot=2,
                        read_slots={address: slot for _, slot, _, address in reads})

    def retire_instruction_offer(edge):
        if edge >= third_edge and replay.value(prefix + "valid") and replay.value(prefix + "ready"):
            replay.changes.setdefault(edge + 1, {})[prefix + "valid"] = 0

    callbacks = [entry.observe for entry in entries] + [home.observe, retire_instruction_offer]
    credit = None
    if retry:
        observe_credit, consumed, pending = _observe_credit(replay, 2)
        callbacks.append(observe_credit)
        credit = consumed, pending
    replay.run(tuple(callbacks))
    replay.check_link_drain()
    assert not replay.tl and replay.reset_release == 9
    a = entries[0].a
    delivered = check_mmio_three_reads(entries, a, replay.chi, reads, early=early, retry_credit=credit)


    if retry:
        indices = [i for i, (_, channel, word) in enumerate(replay.chi)
                   if word >> 26 & 4095 == 0x802 or (channel == "rx_rsp" and word >> 38 & 15 == 7)]
        for index, bit, reason in (
            (indices[0], 26, "wire identity"), (indices[1], 15, "RetryAck identity"),
            (indices[2], 66, "PCrdGrant identity"), (indices[3], 122, "wire identity"),
        ):
            wrong = replay.chi.copy()
            edge, channel, word = wrong[index]
            wrong[index] = edge, channel, word ^ (1 << bit)
            with pytest.raises(AssertionError, match=reason):
                check_mmio_three_reads(entries, a, wrong, reads, early=True, retry_credit=credit)
        early_req = replay.chi.copy()
        early_req[indices[3]] = consumed[0][0], *early_req[indices[3]][1:]
        with pytest.raises(AssertionError, match="retry prerequisites"):
            check_mmio_three_reads(entries, a, early_req, reads, early=True, retry_credit=credit)
        replay.record(record_property)
        record_property("checked_instruction_retry", {"deliveries": delivered, "dequeue": consumed})
        return

    start, ready, payload = a[-1]
    wrong_source = [*a[:-1], (start, ready, (*payload[:2], 0, *payload[3:]))]
    with pytest.raises(AssertionError, match="public A source"):
        check_mmio_three_reads(entries, wrong_source, replay.chi, reads, early=early)
    request_index = next(i for i, (edge, _, _) in enumerate(replay.chi)
                         if edge == next(row[3] for row in delivered if row[1] == 0x10))
    edge, channel, word = replay.chi[request_index]
    if early:
        wrong = replay.chi.copy()
        wrong[request_index] = edge, channel, word ^ (2 << 26)
        with pytest.raises(AssertionError, match="wire identity"):
            check_mmio_three_reads(entries, a, wrong, reads, early=early)
        wrong[request_index] = 1133, channel, word
        with pytest.raises(AssertionError, match="local accept before prior receipt"):
            check_mmio_three_reads(entries, a, wrong, reads, early=early)
    old_receipt_index = next(index for index, (_, channel, _) in enumerate(replay.chi)
                             if channel == "rx_rsp")
    without_receipt = replay.chi[:old_receipt_index] + replay.chi[old_receipt_index + 1:]
    with pytest.raises(AssertionError, match="flit count"):
        check_mmio_three_reads(entries, a, without_receipt, reads, early=early)
    replay.record(record_property)
    record_property("checked_mmio_instruction_source", {
        "allocations": entries[0].allocations, "deliveries": delivered,
        "controlled_instruction_mapping": (instruction_va, instruction_pa, 0, 0x10),
    })
