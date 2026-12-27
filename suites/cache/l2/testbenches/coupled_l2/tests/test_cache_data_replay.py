"""Directed CoupledL2 data histories derived from frozen parent input vectors."""

from collections import Counter
from dataclasses import replace

import pytest
from toffee import ScoreboardMismatch

from suites.cache.l2.testbenches.coupled_l2.checker import (
    CacheStorageChecker,
    OffsetTrainingChecker,
    check_cache_route,
    check_copyback_beat,
    check_copyback_chi,
    check_copyback_tl,
    check_grant,
    check_public_grant_acks,
    check_read_chi,
    check_read_tl,
)
from suites.cache.l2.testbenches.coupled_l2.coverage import CoupledL2Coverage, Observation, SamplePhase
from suites.cache.l2.testbenches.coupled_l2.env.cache_replay import CacheReplay, GrantAckMonitor
from suites.cache.l2.testbenches.coupled_l2.model import copyback_cache_lines, hot_cache_lines, reverse_cache_lines


HOT_INPUTS = {
    "review.md": "e34f4d68017e10894cc294f101eabab0dd39f89cfa09835e18d539b155e15111",
    "twice/inner.json": "2e81ca3b779b39d6ef20973ca6f992d2ffa9a7fe102b068fc90359d3b261385b",
    "twice/outer.json": "192ecf2f39ba2270838c36d95a7da2c3d81140ea5e132653e43c96ab6f2e60e7",
    "twice/parent.fst": "a9647e93290b42357fd3111fb1421297921c590488bceb08a39fa09075d0b492",
    "twice/check.csv": "b1e8b021cbe08f4a4d2659fd894d9aad0222433a71875d5f4d5a6241d8bd3898",
}


def _record_all(ut_check, rows):
    first_failure = None
    for matrix_id, expected, actual in rows:
        try:
            ut_check(matrix_id, expected=expected, actual=actual)
        except ScoreboardMismatch as error:
            if first_failure is None:
                first_failure = error
    if first_failure is not None:
        raise first_failure


def _read_history(replay, storage, lines):
    assert len(replay.tl) == 6 * len(lines), ("TL ledger length", len(replay.tl))
    assert len(replay.chi) == 4 * sum(line.cold for line in lines), ("CHI ledger length", len(replay.chi))
    reports = []
    previous_terminal = -1
    chi_start = 0
    for index, line in enumerate(lines):
        tl = replay.tl[6 * index:6 * (index + 1)]
        check_read_tl(tl, line, index)
        assert previous_terminal < tl[0].edge, (index, "new A before old ReleaseAck")
        previous_terminal = tl[-1].edge
        if not line.cold:
            continue
        chi = replay.chi[chi_start:chi_start + 4]
        dbid = (index + 1) % 256
        tid = check_read_chi(chi, line, dbid, line.data)
        assert tl[0].edge < chi[0][0] < chi[2][0] < tl[1].edge, (index, "cold A/CHI/D order")
        assert chi[-1][0] < previous_terminal, (index, "live DBID at retirement")
        reports.append((tid, dbid))
        chi_start += 4
    slots = storage.check(lines, replay.tl)
    return reports, slots


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.scenario("S-DATA-REFILL")
def test_four_slice_hot_reads(coupled_l2_native_dut, record_property, ut_check):
    """Fill 192 distinct lines once, release them cleanly, and read them all back."""
    replay = CacheReplay(coupled_l2_native_dut, "data-ways-384-20261218", 10447, HOT_INPUTS)
    storage = CacheStorageChecker(replay)
    lines = tuple(hot_cache_lines())
    grant_ack = GrantAckMonitor(replay)
    replay.run((storage.observe, grant_ack.observe))
    traffic, slots = _read_history(replay, storage, lines)
    check_public_grant_acks(replay.tl, grant_ack.events)
    assert {lane: sum(event.lane == lane for event in grant_ack.events) for lane in range(4)} == {
        0: 96, 1: 96, 2: 96, 3: 96,
    }
    assert set(grant_ack.idle_edges) == {0, 1, 2, 3}
    first, *tail = grant_ack.events
    controls = (
        (tail, "count"), ([first, first, *tail], "count"),
        ([replace(first, lane=first.lane ^ 1), *tail], "port"),
        ([replace(first, fields={"sink": first.fields["sink"] ^ 0x80}), *tail], "full sink"),
        ([replace(first, fields={"sink": first.fields["sink"] ^ 1}), *tail], "full sink"),
        ([replace(first, edge=replay.tl[2].edge), *tail], "order"),
    )
    for bad_events, diagnostic in controls:
        with pytest.raises(AssertionError, match=f"public GrantAck {diagnostic}"):
            check_public_grant_acks(replay.tl, bad_events)
    coverage = CoupledL2Coverage()
    grant_ack.sample_qualified(coverage)
    e_group = coverage.groups["G-L1-E"].report()
    assert e_group["samples"] == 388
    record_property("checked_public_grant_ack_events_idle_controls", "384/4/6")
    assert len(traffic) == slots == 192
    assert {(request["lane"], request["set"], request["way"]) for request in storage.requests} == {
        (lane, set_id, way) for lane in range(4) for set_id in (0, 1023, 341, 682, 511, 512)
        for way in range(8)
    }
    first_hot = 192
    grant = replay.tl[6 * first_hot + 1]
    line = lines[first_hot]
    with pytest.raises(AssertionError, match="lane route"):
        check_cache_route((replace(grant, lane=grant.lane ^ 1),), 1, line, first_hot)
    with pytest.raises(AssertionError, match="GrantData data"):
        check_grant(replace(grant, fields={**grant.fields, "data": grant.fields["data"] ^ 1}),
                    line, grant.fields["param"], grant.fields["sink"], line.data[0])
    for index, line in enumerate(lines):
        _, _, last, _, release, release_ack = replay.tl[6 * index:6 * (index + 1)]
        coverage.sample(Observation(
            "SC-CACHE-DATA", "cold_refill" if line.cold else "hot_reuse", last.edge,
            SamplePhase.RISE, "checked DataStorage and GrantData delivery",
        ))
        coverage.sample(Observation("SC-L1-C-RELEASE", "clean_release", release.edge,
                                    SamplePhase.RISE, "checked clean C and ReleaseAck"))
        coverage.sample(Observation("SC-L1-D-BEATS", "single_no_data", release_ack.edge,
                                    SamplePhase.RISE, "checked unique ReleaseAck"))
    refill_dat = [word for _, channel, word in replay.chi if channel == "rx_dat"]
    refill_be = {(word >> 98) & 0xFFFFFFFF for word in refill_dat}
    refill_data_ids = {(word >> 79) & 0x3 for word in refill_dat}
    _record_all(ut_check, (
        ("M-DATA-REFILL-2BEAT", (192, 384, 192), (
            len(traffic), len(refill_dat), slots,
        )),
        ("M-DATA-REFILL-BE", (384, {0xFFFFFFFF}, {0, 2}), (
            len(refill_dat), refill_be, refill_data_ids,
        )),
    ))
    replay.record(record_property)
    record_property("checked_ds_writes_reads_and_bad_copies", "192/192/2")

# Frozen Prefetcher.scala configuration, lines 310–347.
PBOP_OFFSETS = (
    -32, -30, -27, -25, -24, -20, -18, -16, -15, -12,
    -10, -9, -8, -6, -5, -4, -3, -2, -1, 1,
    2, 3, 4, 5, 6, 8, 9, 10, 12, 15,
    16, 18, 20, 24, 25, 27, 30,
)
VBOP_OFFSETS = (
    -117, -147, -91, 117, 147, 91, -256, -250, -243, -240,
    -225, -216, -200, -192, -180, -162, -160, -150, -144, -135,
    -128, -125, -120, -108, -100, -96, -90, -81, -80, -75,
    -72, -64, -60, -54, -50, -48, -45, -40, -36, 32,
    36, 40, 45, 48, 50, 54, 60, 64, 72, 75,
    80, 81, 90, 96, 100, 108, 120, 125, 128, 135,
    144, 150, 160, 162, 180, 192, 200, 216, 225, 240,
    243, 250,
)


REVERSE_INPUTS = {
    "review.md": "d8e5c9347cd687a0b10e8d65b2fc0c9ff791cc577f1fd8ba6f2b37dfd18bc436",
    "reverse/inner.json": "6021a77be0dde9629e0a35d7c9302ee981586c1534261ca99ab36730a2337905",
    "reverse/outer.json": "92f56405c40e862c825ca2ae965caae0906b5ce8863289185dade6a6913f93d9",
    "reverse/parent.fst": "9bb15805b9535cfb1c59dbcc2a5b09f5c440668505a30c6a395113a03bf949cc",
    "Prefetcher.scala": "f8238e083cecf8f80ab776c6498c906181b71f2e3d5ed390ea481e201ee56a04",
    "BestOffsetPrefetch.scala": "9b0c734e6b353206f741338fde0fe61a17ed44ebdf85834af87e93fef8608885",
}


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
def test_reverse_cold_reads_and_bop_training(coupled_l2_native_dut, record_property):
    """Replay serialized cold fills and independently predict PBOP/VBOP scoring."""
    replay = CacheReplay(coupled_l2_native_dut, "reverse-384-20261218", 12943, REVERSE_INPUTS)
    lines = tuple(reverse_cache_lines())
    storage = CacheStorageChecker(replay)
    physical = OffsetTrainingChecker(replay, "pbop", PBOP_OFFSETS, 7, tuple(line.pa for line in lines))
    virtual = OffsetTrainingChecker(replay, "vbop", VBOP_OFFSETS, 10, tuple(line.va for line in lines))
    replay.run((storage.observe, physical.observe, virtual.observe))
    traffic, slots = _read_history(replay, storage, lines)
    assert len(traffic) == slots == 384
    assert [dbid for _, dbid in traffic[254:257]] == [255, 0, 1]
    # _read_history has closed each CompAck before the next line is issued.
    assert len({dbid for _, dbid in traffic[:256]}) == 256
    assert [dbid for _, dbid in traffic[256:]] == list(range(1, 129))

    request_edges = [event.edge for event in replay.tl[::6]]
    hits = physical.finish(request_edges), virtual.finish(request_edges)
    assert hits == (194, 129)
    for training in (physical, virtual):
        observed, expected, opposite_sign = training.sign_control
        with pytest.raises(AssertionError, match="training request"):
            training.check_request((*observed[:2], opposite_sign), expected)
        observed, expected = training.match_control
        with pytest.raises(AssertionError, match="RR reply ptr/match"):
            training.check_reply((observed[0], observed[1] ^ 1), expected)
    replay.record(record_property)
    record_property("checked_cold_fills", 384)
    record_property("checked_pbop_vbop_rr_hits", "194/129")


COPYBACK_INPUTS = {
    "review.md": "38bc1418c9be984b14c4a53c88e4d51de08353c41dd749ec8fee4eaf645be0f9",
    "stripe/inner.json": "6c1f1efb8f375b40d6dd49beb060829ba63c85bc8a7e552e12d4e9d5c2d8baa2",
    "stripe/outer.json": "26e54b4480c43201096bf8bb9b7693a654fdd61bbdd87d11c5552c08ca833d0c",
    "stripe/wb.fst": "b4f08b94c7c9008739b2bf8d11716c6b6d74236a3d7db4835a20a88e8172a21d",
}


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.scenario("S-CHI-TX-MULTI")
@pytest.mark.scenario("S-CHI-TX-CREDIT")
def test_four_slice_copyback(coupled_l2_native_dut, record_property, ut_check):
    """Acquire, write, release and CBOFlush 16 dirty lines per slice."""
    replay = CacheReplay(
        coupled_l2_native_dut, "copybanks-64-20261218", 5509, COPYBACK_INPUTS,
        check_links=True,
    )
    replay.run()
    lines = tuple(copyback_cache_lines())
    assert len(replay.tl) == 9 * len(lines), ("writeback TL ledger length", len(replay.tl))
    assert len(replay.chi) == 10 * len(lines), ("writeback CHI ledger length", len(replay.chi))
    previous_terminal = -1
    dirty_beats = 0
    bad_copies = 0
    controls = (
        (1 << 26, "TxnID"),
        (1 << 79, "DataID"),
        (1 << 98, "byte enable"),
        (1 << 386, "byte parity"),
        (1 << 418, "poison"),
        ((1 << 130) | (1 << 386), "payload"),
    )
    for index, line in enumerate(lines):
        tl = replay.tl[9 * index:9 * (index + 1)]
        chi = replay.chi[10 * index:10 * (index + 1)]
        check_copyback_tl(tl, line, index)
        dbid = check_copyback_chi(chi, line, index)
        assert previous_terminal < tl[0].edge < chi[0][0] < chi[2][0] < tl[1].edge
        assert chi[3][0] < tl[6].edge < tl[7].edge < chi[4][0]
        assert chi[8][0] < chi[9][0] < tl[8].edge
        previous_terminal = tl[8].edge
        for beat, ((_, _, flit), payload) in enumerate(zip(chi[7:9], line.data, strict=True)):
            assert payload != 0
            dirty_beats += 1
            for mask, field in controls:
                with pytest.raises(AssertionError, match=f"CopyBack {field}"):
                    check_copyback_beat(flit ^ mask, dbid, beat, payload)
                bad_copies += 1
    assert dirty_beats == 128 and bad_copies == 768
    assert replay.edge_count - 1 - previous_terminal >= 30
    coverage = CoupledL2Coverage()
    for index, _ in enumerate(lines):
        tl = replay.tl[9 * index:9 * (index + 1)]
        for event in tl:
            if event.channel == "c" and event.fields["opcode"] == 7:
                coverage.sample(Observation("SC-L1-C-RELEASE", "data_release", event.edge,
                                            SamplePhase.RISE, "checked ReleaseData and CopyBack payload"))
    replay.check_link_drain()
    tx_events = [(edge, channel, word) for edge, channel, word in replay.chi
                 if channel.startswith("tx_")]
    tx_counts = Counter(channel for _, channel, _ in tx_events)
    per_channel_edges = {
        channel: [edge for edge, name, _ in tx_events if name == channel]
        for channel in tx_counts
    }
    no_channel_duplicate_edge = all(
        len(edges) == len(set(edges)) for edges in per_channel_edges.values()
    )
    last_tx = max(edge for edge, _, _ in tx_events)
    credit_drain_ok = replay.check_links and all(
        replay.credits[channel] == expected
        for channel, expected in replay.first_credit.items()
    )
    _record_all(ut_check, (
        ("M-CHI-TX-ONE", (True, 384), (no_channel_duplicate_edge, len(tx_events))),
        ("M-CHI-TX-NODUP", {"tx_req": 192, "tx_rsp": 64, "tx_dat": 128}, tx_counts),
        ("M-CHI-TX-STARVE", True, replay.edge_count - 1 - last_tx >= 30),
        ("M-CHI-TX-CREDIT", True, credit_drain_ok),
        ("M-CHI-TX-CHANNEL", (64, 128), (
            tx_counts["tx_rsp"], tx_counts["tx_dat"],
        )),
    ))
    replay.record(record_property)
    record_property("checked_writebacks_beats_bad_copies", "64/128/768")
