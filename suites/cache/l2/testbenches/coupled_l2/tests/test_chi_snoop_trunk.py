"""Controlled HN probes of four L1-owned lines with clean and dirty returns."""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.coupled_l2.checker import check_trunk_probe_burst
from suites.cache.l2.testbenches.coupled_l2.coverage import CoupledL2Coverage, Observation, SamplePhase
from suites.cache.l2.testbenches.coupled_l2.env.cache_replay import CacheReplay
from suites.cache.l2.testbenches.coupled_l2.model import trunk_probe_lines


VECTORS = {
    "burst0": ("5b1b9f16989d261bb5f197be7617754d39a07cfe0fe6c9c4a0831f2a124432a2",
               "e1f5c4a6f7d5df3be509ba26b1de16259b0d38438e3a909416a55879f6404b30"),
    "burst60": ("ea70341bf8fd8559ae2a5ebd87e18fb7b9110fe5117c27e31d4025a25261cd1a",
                "fbe5806a6d52cdb50f8e7112a1ca1084e4b88fc7a93316f56ddb1120dd628a7b"),
}


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.parametrize("case", tuple(VECTORS))
def test_trunk_probe_backpressure(coupled_l2_native_dut, case, record_property):
    inner_sha, parent_sha = VECTORS[case]
    replay = CacheReplay(
        coupled_l2_native_dut, "chi-snp-burst-20261222", 1712,
        {"SHA256SUMS": "153958b874807b75d0aacf358fee2871db26980a102f691033d7561906247521",
         f"{case}/inner.json": inner_sha},
        projection_source=parent_sha, check_links=True, allow_snoop=True, allow_probes=True,
    )
    replay.run()
    replay.check_link_drain()
    lines = trunk_probe_lines()
    wait = case == "burst60"
    holds = check_trunk_probe_burst(replay.tl, replay.chi, replay.probe_offers, lines, wait=wait)
    assert replay.edge_count - 1 - max(replay.tl[-1].edge, replay.chi[-1][0]) >= 16

    first, ready = replay.probe_offers[0]
    bad_offer = replace(first, fields={**first.fields, "address": first.fields["address"] ^ (1 << 40)})
    with pytest.raises(AssertionError, match="unknown probe B address"):
        check_trunk_probe_burst(replay.tl, replay.chi, [(bad_offer, ready), *replay.probe_offers[1:]],
                                lines, wait=wait)
    first_c = next(i for i, event in enumerate(replay.tl) if event.channel == "c")
    without_data = replay.tl[:first_c] + replay.tl[first_c + 1:]
    with pytest.raises(AssertionError, match="ProbeAck beat count"):
        check_trunk_probe_burst(without_data, replay.chi, replay.probe_offers, lines, wait=wait)
    first_dat = next(i for i, (_, ch, _) in enumerate(replay.chi) if ch == "tx_dat")
    wrong_parity = replay.chi.copy()
    edge, channel, word = wrong_parity[first_dat]
    wrong_parity[first_dat] = (edge, channel, word ^ (1 << 386))
    with pytest.raises(AssertionError, match="SnpRespData byte enables/payload/parity/poison"):
        check_trunk_probe_burst(replay.tl, wrong_parity, replay.probe_offers, lines, wait=wait)
    if wait:
        ready_edge = next(i for i, (_, ready) in enumerate(replay.probe_offers) if not ready)
        cheated = replay.probe_offers.copy()
        cheated[ready_edge] = cheated[ready_edge][0], True
        with pytest.raises(AssertionError, match="probe B valid-only waits and one acceptance"):
            check_trunk_probe_burst(replay.tl, replay.chi, cheated, lines, wait=True)

    coverage = CoupledL2Coverage()
    for line, waited in zip(lines, holds, strict=True):
        b, = [event for event in replay.tl if event.channel == "b" and
              event.fields["address"] == line.pa]
        coverage.sample(Observation(
            "SC-L1-B-PROBE", "held_then_accepted" if waited else "immediate_accept",
            b.edge, SamplePhase.RISE, "checked B handshake and matching C obligations",
        ))
        c = [event for event in replay.tl if event.channel == "c" and
             event.fields["address"] == line.pa]
        outcomes = ("data_first", "data_last") if line.write_byte else ("no_data",)
        for event, outcome in zip(c, outcomes, strict=True):
            coverage.sample(Observation(
                "SC-L1-C-PROBE", outcome, event.edge, SamplePhase.RISE,
                "checked C handshake, data beat and matching SnpResp",
            ))
        if not line.write_byte:
            response, = [edge for edge, channel, word in replay.chi
                         if channel == "tx_rsp" and (word >> 38) & 31 == 1
                         and (word >> 26) & 4095 == line.txn_id]
            coverage.sample(Observation(
                "SC-CHI-TXN", "single_segment", response, SamplePhase.RISE,
                "SnpResp after checked B and C",
            ))
    replay.record(record_property)
    record_property("probe_b_wait_edges_per_line", holds)
    record_property("probe_c_beats", sum(event.channel == "c" for event in replay.tl))


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
def test_snoop_receive_credit_overlap(coupled_l2_native_dut, record_property):
    """Compress the legal HN request spacing while retaining all L1 obligations."""
    from suites.cache.l2.testbenches.coupled_l2.checker import check_receive_credit
    from suites.cache.l2.testbenches.coupled_l2.env.cache_replay import retime_receive_inputs

    inner_sha, parent_sha = VECTORS["burst0"]
    replay = CacheReplay(
        coupled_l2_native_dut, "chi-snp-burst-20261222", 1712,
        {"SHA256SUMS": "153958b874807b75d0aacf358fee2871db26980a102f691033d7561906247521",
         "burst0/inner.json": inner_sha},
        projection_source=parent_sha, check_links=True, allow_snoop=True, allow_probes=True,
    )
    schedule = (1222, 1224, 1226, 1228)
    original = retime_receive_inputs(replay, "rx_snp", schedule)
    assert tuple(edge for edge, _ in original) == (1222, 1230, 1238, 1246)
    prefix = "linkMonitor.LCredit2Decoupled_rxsnp."
    pins = replay.internal(tuple(prefix + name for name in (
        "lcreditPool", "lcreditInflight", "lcreditOut",
    )))
    samples = []

    def observe(edge):
        samples.append((edge, *replay.sample(pins),
                        replay.value("io_lcreditCHI_rx_snp_flitv"),
                        replay.value("io_lcreditCHI_rx_snp_lcrdv")))

    replay.run((observe,))
    replay.check_link_drain()
    assert replay.reset_release == 9
    holds = check_trunk_probe_burst(replay.tl, replay.chi, replay.probe_offers,
                                    trunk_probe_lines(), wait=False)
    overlap = check_receive_credit(samples, schedule, require_overlap=True, capacity=4, channel="SNP")
    edge = overlap[0]
    damaged = [(row[0], row[1] + 1, *row[2:]) if row[0] == edge else row for row in samples]
    with pytest.raises(AssertionError, match="SNP credit state"):
        check_receive_credit(damaged, schedule, require_overlap=True, capacity=4, channel="SNP")
    with pytest.raises(AssertionError, match="SNP credit simultaneous"):
        check_receive_credit(samples, schedule, require_overlap=False, capacity=4, channel="SNP")
    coverage = CoupledL2Coverage()
    for edge, _, _, _, valid, returned in samples:
        if valid:
            coverage.sample(Observation("SC-CHI-LINK", "rx_with_credit", edge,
                                        SamplePhase.RISE, "checked RX SNP link credit ledger"))
        if returned and edge > schedule[0]:
            coverage.sample(Observation("SC-CHI-LINK", "rx_credit_recovered", edge,
                                        SamplePhase.RISE, "checked registered SNP credit return"))
    replay.record(record_property)
    record_property("derived_snoop_send_edges", schedule)
    record_property("snoop_credit_overlap_edges", overlap)
    record_property("probe_b_wait_edges_per_line", holds)
