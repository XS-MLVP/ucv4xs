"""Clean distinct-set probes with a bounded public B stall."""

import pytest

from suites.cache.l2.testbenches.coupled_l2.checker import check_mshr_capacity_traffic, check_probe_queue
from suites.cache.l2.testbenches.coupled_l2.env.cache_replay import CacheReplay
from suites.cache.l2.testbenches.coupled_l2.model import mshr_capacity_requests
from suites.cache.l2.testbenches.coupled_l2.env.mshr_capacity import VECTORS


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.parametrize("schedule", ["held", "open", "initial"])
def test_pending_probes(coupled_l2_native_dut, schedule, record_property):
    release = 1350 if schedule == "open" else 1408
    initial = schedule == "initial"
    inner, outer, waveform = VECTORS[14]
    replay = CacheReplay(
        coupled_l2_native_dut, "mshr-capacity-20261222", 1552,
        {"SHA256SUMS": "826ce6bdcbea2dcb16f059eb120af32e05f2092b60c8d06a93ac1c4d2613bfd6",
         "14/inner.json": inner, "14/outer.json": outer, "14/cdp.fst": waveform},
        check_links=True, allow_snoop=True, allow_probes=True,
    )
    changes = replay.changes
    for edge in (1180, 1182, 1183, 1202, 1203, 1209, 1210):
        del changes[edge]
    lines = mshr_capacity_requests(14)[:8 if initial else 9]
    requests = {}
    for index, line in enumerate(lines):
        uid = 0x630 + index
        edge = 1352 + 4 * index + (12 if index and not initial else 0)
        word = (2 << 4) | (uid << 15) | (7 << 50) | ((line.pa >> 3) << 55) | (1 << 101)
        requests[line.pa] = edge, uid, word
        changes[edge - 2] = {"io_lcreditCHI_rx_snp_flitpend": 1}
        changes[edge] = {"io_lcreditCHI_rx_snp_flitv": 1, "io_lcreditCHI_rx_snp_flit": word}
        changes[edge + 1] = {"io_lcreditCHI_rx_snp_flitpend": 0, "io_lcreditCHI_rx_snp_flitv": 0,
                             "io_lcreditCHI_rx_snp_flit": 0}
    # Complete a leading probe before holding the next independent burst.
    if initial:
        changes.setdefault(1350, {})["auto_in_0_b_ready"] = 0
    else:
        changes.setdefault(1366, {})["auto_in_0_b_ready"] = int(release == 1350)
    changes.setdefault(release, {})["auto_in_0_b_ready"] = 1
    controller = "slices_0.mshrCtl."
    arb = controller + "source_b_arb.lowArb."
    pins = replay.internal(tuple(arb + field for field in (
        "valids", "io_out_ready", "chosenOH", "rrGrantMask", "pendingMask",
    )) + tuple(controller + f"sourceB.probes_{i}_valid" for i in range(4)))
    history = []

    def respond(edge):
        if edge < 1350:
            return
        history.append((edge, *replay.sample(pins), replay.value("io_lcreditCHI_rx_snp_lcrdv")))
        if replay.probe_offers and replay.probe_offers[-1][0].edge == edge and replay.probe_offers[-1][1]:
            address = replay.probe_offers[-1][0].fields["address"]
            assert address in requests
            changes.setdefault(edge + 6, {}).update({
                "auto_in_0_c_valid": 1, "auto_in_0_c_bits_opcode": 4,
                "auto_in_0_c_bits_param": 1, "auto_in_0_c_bits_size": 6,
                "auto_in_0_c_bits_source": 81, "auto_in_0_c_bits_address": address,
                "auto_in_0_c_bits_data": 0,
            })
            changes.setdefault(edge + 7, {})["auto_in_0_c_valid"] = 0
        if replay.chi and replay.chi[-1][:2] == (edge, "tx_rsp"):
            changes.setdefault(edge + 1, {})["io_lcreditCHI_tx_rsp_lcrdv"] = 1
            changes.setdefault(edge + 2, {})["io_lcreditCHI_tx_rsp_lcrdv"] = 0

    replay.run((respond,))
    replay.check_link_drain()
    check_mshr_capacity_traffic(replay.tl[:60], replay.chi[:60], 14, setup_only=True)
    check_probe_queue(replay.tl[60:], replay.chi[60:], requests, history, release)
    replay.record(record_property)
