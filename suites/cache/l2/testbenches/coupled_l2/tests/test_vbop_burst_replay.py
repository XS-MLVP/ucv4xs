"""Exercise the controlled four-slice VBOP buffer and split read completion."""

import json

import pytest

from suites.cache.l2.testbenches.coupled_l2.checker import check_burst_chi, check_burst_training, check_vbop_burst
from suites.cache.l2.testbenches.coupled_l2.env.cache_replay import CacheReplay
from suites.cache.l2.testbenches.coupled_l2.env.vbop_burst import VbopBurstMonitor
from suites.cache.l2.testbenches.coupled_l2.model import burst_training_lines, vbop_burst_offers


BURST_INPUTS = {
    "review.md": "fcdcf75205ffeca09eb69c0c8383ef0f962bcae674c04e69fc8255ca494ee953",
    "burst3/inner.json": "96fe2f535df0da48f49dbb4bfc8408e7615f5a7f05237b104107a179c9073e99",
    "burst3/outer.json": "f265ba99c631e8af9490b6fa36081a4228b768da0b1ab8d29b0e8baab76c0b78",
    "burst3/wb.fst": "1485cb0b650b592bc47a1eacdabd0743b3a06a06a6743d23c1ddb890da38e29c",
}
BURST_EDGES = 68325


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
def test_stream_competes_with_vbop(coupled_l2_native_dut, record_property):
    """Fill all 16 slots while Stream wins bank 0, then settle every VBOP read."""
    replay = CacheReplay(coupled_l2_native_dut, "burst-2220-20261222", BURST_EDGES, BURST_INPUTS)
    monitor = VbopBurstMonitor(replay)
    replay.run((monitor.observe,), tlb_observer=monitor.observe_tlb)
    replay.record(record_property)

    demand = check_burst_training(monitor, replay.tl, tuple(burst_training_lines()))
    receipts = check_vbop_burst(monitor, tuple(vbop_burst_offers()))
    prefetch = {pa: (edge, BURST_EDGES, BURST_EDGES) for pa, edge in receipts.items()}
    settled = check_burst_chi(replay.chi, demand, prefetch)
    report = {f"{pa:#x}": [settled[pa].txn, settled[pa].dbid, settled[pa].request,
                            settled[pa].first, settled[pa].ack, settled[pa].last]
              for pa in prefetch}
    record_property("vbop_prefetch_txn_dbid_req_first_ack_last", json.dumps(report, sort_keys=True))

    first_prefetch = min((settled[pa] for pa in prefetch), key=lambda read: read.request)
    controls = [
        (first_prefetch.request, "tx_req", 69, "CHI read opcode/address/size"),
        (first_prefetch.first, "rx_dat", 65, "CompData.*identity"),
        (first_prefetch.first, "rx_dat", 79, "CompData.*identity"),
        (first_prefetch.first, "rx_dat", 98, "CompData.*response/payload"),
        (first_prefetch.first, "rx_dat", 130, "CompData.*response/payload"),
        (first_prefetch.first, "rx_dat", 386, "CompData.*response/payload"),
        (first_prefetch.first, "rx_dat", 418, "CompData.*response/payload"),
        (first_prefetch.ack, "tx_rsp", 38, "CompAck DBID/endpoint"),
    ]
    for when, channel, bit, diagnostic in controls:
        index, = (i for i, (edge, kind, _) in enumerate(replay.chi)
                  if edge == when and kind == channel)
        edge, kind, flit = replay.chi[index]
        bad = replay.chi.copy()
        bad[index] = (edge, kind, flit ^ (1 << bit))
        with pytest.raises(AssertionError, match=diagnostic):
            check_burst_chi(bad, demand, prefetch)

    for when, channel in ((first_prefetch.last, "rx_dat"), (first_prefetch.ack, "tx_rsp")):
        shortened = [(edge, kind, flit) for edge, kind, flit in replay.chi
                     if (edge, kind) != (when, channel)]
        assert len(shortened) == len(replay.chi) - 1
        with pytest.raises(AssertionError, match="CHI unsettled TxnIDs/DBIDs"):
            check_burst_chi(shortened, demand, prefetch)

    record_property("checked_training_stream_slots_rejected_translated_reads_controls",
                    "2220/620/16/4/8/16/10")
