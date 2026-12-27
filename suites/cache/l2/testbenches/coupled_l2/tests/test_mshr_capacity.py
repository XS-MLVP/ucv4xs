"""Controlled 14/15-entry MSHR admission, snoop reservation and retirement."""

from dataclasses import replace

import pytest
from toffee import ScoreboardMismatch

from suites.cache.l2.testbenches.coupled_l2.checker import check_mshr_capacity_states, check_mshr_capacity_traffic
from suites.cache.l2.testbenches.coupled_l2.env.cache_replay import CacheReplay
from suites.cache.l2.testbenches.coupled_l2.env.mshr_capacity import MshrCapacityMonitor, VECTORS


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


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.parametrize("count", tuple(VECTORS))
@pytest.mark.scenario("S-MISS-DIFF-LINE")
def test_mshr_capacity(coupled_l2_native_dut, count, record_property, ut_check):
    inner, outer, waveform = VECTORS[count]
    replay = CacheReplay(
        coupled_l2_native_dut, "mshr-capacity-20261222", 1552,
        {f"{count}/inner.json": inner, f"{count}/outer.json": outer,
         f"{count}/cdp.fst": waveform},
        check_links=True, allow_snoop=True, allow_probes=True,
    )
    monitor = MshrCapacityMonitor(replay)
    replay.run((monitor.observe,))
    assert replay.reset_release == 9
    replay.check_link_drain()
    assert replay.credits == {
        "tx_req": 4, "rx_dat": 15, "tx_rsp": 4,
        "rx_rsp": 15, "tx_dat": 4, "rx_snp": 4,
    }
    samples = [row for row in monitor.samples if row.edge >= 12]
    peak, a_blocked, b_blocked = check_mshr_capacity_states(samples, count)
    check_mshr_capacity_traffic(replay.tl, replay.chi, count)

    # Omitting pipeline load must be detected before all demand slots are live.
    if count == 15:
        index = 1156 - 12
        row = samples[index]
        assert len(row.slots) == 14 and sum(row.pipeline) == 1
        missing_pipeline_load = replace(row, blocked=(0, 0))
        with pytest.raises(AssertionError, match="MSHR block A/B"):
            check_mshr_capacity_states(
                [*samples[:index], missing_pipeline_load, *samples[index + 1:]], count,
            )

    index = 1186 - 12
    row = samples[index]
    slot, *fields = row.allocation
    wrong_slot = replace(row, allocation=(slot ^ 1, *fields))
    with pytest.raises(AssertionError, match="MSHR allocation slot"):
        check_mshr_capacity_states([*samples[:index], wrong_slot, *samples[index + 1:]], count)

    index = next(i for i, (_, channel, _) in enumerate(replay.chi) if channel == "tx_req")
    edge, channel, word = replay.chi[index]
    wrong_identity = (edge, channel, word ^ (1 << 26))
    with pytest.raises(AssertionError, match="CHI TxnID for live slot"):
        check_mshr_capacity_traffic(
            replay.tl, [*replay.chi[:index], wrong_identity, *replay.chi[index + 1:]], count,
        )
    index = next(i for i, event in enumerate(replay.tl) if event.channel == "e")
    with pytest.raises(AssertionError, match="MSHR capacity missing event"):
        check_mshr_capacity_traffic([*replay.tl[:index], *replay.tl[index + 1:]], replay.chi, count)

    _record_all(ut_check, (
        ("M-MISS-DIFF-FULL", (count + 1, True, count == 15), (
            peak, bool(a_blocked), bool(b_blocked),
        )),
        ("M-MISS-DIFF-TMAX", (4 * (count + 1) + 2, 4 * (count + 1) + 2), (
            len(replay.tl), len(replay.chi),
        )),
    ))
    replay.record(record_property)
    record_property("mshr_reserved_snoop_slot", slot)
    record_property("mshr_peak", peak)
    record_property("mshr_a_blocked_edges", a_blocked)
    record_property("mshr_b_blocked_edges", b_blocked)
