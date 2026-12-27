"""Controlled E.b snoops with status-only and data-returning histories."""

from collections import Counter

import pytest

from suites.cache.l2.testbenches.coupled_l2.checker import check_clean_snoop_readback, check_snoop_txdat_enqueue
from suites.cache.l2.testbenches.coupled_l2.env.cache_replay import CacheReplay
from suites.cache.l2.testbenches.coupled_l2.model import CONTROLLED_HN_LINE, GetExpectation, clean_snoop_history


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
def test_clean_snoop_readback(coupled_l2_native_dut, record_property):
    replay = CacheReplay(
        coupled_l2_native_dut, "chi-snoop-readback-20261222", 2822,
        {"SHA256SUMS": "2aaeb12e927cc86fe9c61408408625e07796f88e67b06da4417d12fa88151cd6",
         "run2/inner.json": "c1ad2af7dc1116fea97a48bf6f97bf7515f68a1ab1d9832210ead3d5db54e33c"},
        projection_source="9caffef22519f732707d21ec590f555f8442de2625ff4f5e1f92cb44f293adc1",
        check_links=True, allow_snoop=True,
    )
    histories = tuple(
        (GetExpectation(0x80000000 + 64 * index, CONTROLLED_HN_LINE), clean_snoop_history(index))
        for index in range(8)
    )
    tasks = tuple(replay.internal(tuple(f"slices_{lane}.txdat.{name}" for name in (
        "io_in_ready", "io_in_valid", "io_in_bits_task_chiOpcode", "io_in_bits_task_tgtID",
        "io_in_bits_task_txnID", "io_in_bits_task_dbID", "io_in_bits_data_data",
    ))) for lane in range(4))
    enqueued = []

    def observe(edge):
        for lane, pins in enumerate(tasks):
            ready, valid, opcode, target, txn_id, dbid, data = replay.sample(pins)
            if ready and valid:
                enqueued.append((edge, lane, opcode, target, txn_id, dbid, data))

    replay.run((observe,))
    replies = check_clean_snoop_readback(replay.tl, replay.chi, histories)
    check_snoop_txdat_enqueue(enqueued, replies)
    replay.check_link_drain()
    assert Counter(channel for _, channel, _ in replay.chi) == {
        "tx_req": 14, "rx_dat": 28, "rx_snp": 10, "tx_dat": 4, "tx_rsp": 22,
    }
    assert replay.edge_count - 1 - max(replay.tl[-1].edge, replay.chi[-1][0]) >= 32

    edits = {
        "rx_snp": ((4, "SNP"), (15, "SNP"), (50, "SNP"), (55, "SNP"), (102, "SNP")),
        "rx_dat": ((26, "CompData.*identity"), (79, "CompData.*identity"),
                   (130, "CompData.*payload"), (386, "CompData.*payload")),
        "tx_dat": ((4, "SnpRespData TgtID"), (26, "SnpRespData TgtID"),
                   (55, "SnpRespData TgtID"), (79, "SnpRespData TgtID"),
                   (98, "SnpRespData byte"), (130, "SnpRespData byte"),
                   (386, "SnpRespData byte"), (418, "SnpRespData byte")),
    }
    controls = 0
    for index, (edge, channel, word) in enumerate(replay.chi):
        for bit, label in edits.get(channel, ()):
            changed = replay.chi.copy()
            changed[index] = edge, channel, word ^ (1 << bit)
            with pytest.raises(AssertionError, match=label):
                check_clean_snoop_readback(replay.tl, changed, histories)
            controls += 1
    drop = next(index for index, row in enumerate(replay.chi) if row[1] == "tx_dat")
    with pytest.raises(AssertionError, match="snoop CHI sequence"):
        check_clean_snoop_readback(replay.tl, replay.chi[:drop] + replay.chi[drop + 1:], histories)
    damaged = [(*enqueued[0][:5], enqueued[0][5] ^ 0x10, enqueued[0][6]), *enqueued[1:]]
    with pytest.raises(AssertionError, match="task DBID delivery"):
        check_snoop_txdat_enqueue(damaged, replies)
    replay.record(record_property)
    record_property("checked_snoops_and_bad_copies", f"10; {controls + 2}")
    record_property("accepted_txdat_edge_lane_opcode_target_txnid_dbid",
                    str([task[:6] for task in enqueued]))
