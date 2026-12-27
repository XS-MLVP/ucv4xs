"""Same-address replacement snoop at two timings and an independent-set control."""

import pytest
from toffee import ScoreboardMismatch

from suites.cache.l2.testbenches.coupled_l2.checker import check_replacement_snoop, check_replacement_traffic
from suites.cache.l2.testbenches.coupled_l2.coverage import CoupledL2Coverage, Observation, SamplePhase
from suites.cache.l2.testbenches.coupled_l2.env.cache_replay import CacheReplay
from suites.cache.l2.testbenches.coupled_l2.env.chi_wire import LINK, ChiWireHarness, bits
from suites.cache.l2.testbenches.coupled_l2.env.replacement_snoop import ReplacementSnoopMonitor
from suites.cache.l2.testbenches.coupled_l2.env.scenario_support import (
    accept_l1_many,
    capture_l1_batch,
    collect_l1_d,
    compare_all,
    expected_line_words,
    l1_bits,
    l1_get,
    send_l1_compdata,
)
from suites.cache.l2.testbenches.coupled_l2.model import replacement_released_lines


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


VECTORS = {
    "edge": (
        "d35d2e4a8e8cdc676f78db1af964ffcba862455fc2f4301542761b3a54badb27",
        "7cf364eaf5b4db7aface49702268f53ea097c71c65bd1622aa4e70de16d5dad3",
        "669c4db8be27ed8198a69886a384cc4eb78789fbd8da4181c209e6e3b5df457c",
    ),
    "later": (
        "6f94fa34a57e68d931e80da3021e4fb66e1b9fc711caa4a955b5a125c891e0a4",
        "9ea8c0520edd338a26add62b18137181dfa43c1d32d3d0ac0ec89aa17790ea70",
        "ef808e53080bf3f66217d6fcbd9d187781865ca469d872fbe9553d5208251a9e",
    ),
    "other": (
        "712f581437ce0c04dfa69e0c376dd5124d7fa12d11ea5dd750740fb2fcd31e43",
        "ca2686e266db04c6d375aa0796e42564509dbb7dbec973325165dab47065366d",
        "b201f78cdda82faf5b36e850928554d2288a0a7700b95543636b1acdefc8f27a",
    ),
}


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.parametrize("case", tuple(VECTORS))
@pytest.mark.scenario("S-DIRMETA-EVICT")
@pytest.mark.scenario("S-REPLACE-FILL")
def test_replacement_victim(coupled_l2_native_dut, case, record_property, ut_check):
    inner, outer, waveform = VECTORS[case]
    replay = CacheReplay(
        coupled_l2_native_dut, "chi-replacement-victim-20261222", 1492,
        {f"{case}/inner.json": inner, f"{case}/outer.json": outer,
         f"{case}/cdp.fst": waveform},
        check_links=True, allow_snoop=True,
    )
    monitor = ReplacementSnoopMonitor(replay)
    replay.run((monitor.observe,))
    assert replay.reset_release == 9
    replay.check_link_drain()
    assert replay.credits == {
        "tx_req": 4, "rx_dat": 15, "tx_rsp": 4, "rx_rsp": 15, "tx_dat": 4, "rx_snp": 4,
    }

    terminal = monitor.terminal_slots()
    accepted = check_replacement_snoop(
        monitor.received, monitor.tasks, monitor.captures, monitor.window, terminal, case,
    )
    writeback = check_replacement_traffic(replay.tl, replay.chi, case)

    wrong_victim = {**monitor.window, 1329: {**monitor.window[1329], "metaTag": 8208}}
    with pytest.raises(AssertionError, match="replacement victim and queue state"):
        check_replacement_snoop(
            monitor.received, monitor.tasks, monitor.captures, wrong_victim, terminal, case,
        )
    if case == "edge":
        wrong_timing = {**monitor.window, 1329: {**monitor.window[1329], "valid": 1}}
        with pytest.raises(AssertionError, match="replacement snoop task valid"):
            check_replacement_snoop(
                monitor.received, monitor.tasks, monitor.captures, wrong_timing, terminal, case,
            )

    def change_flit(edge, bit):
        return [(at, channel, word ^ (1 << bit) if at == edge else word)
                for at, channel, word in replay.chi]

    with pytest.raises(AssertionError, match="replacement victim address"):
        check_replacement_traffic(replay.tl, change_flit(writeback, 72 + 18), case)
    with pytest.raises(AssertionError, match="empty byte enables|CopyBack byte enable"):
        check_replacement_traffic(replay.tl, change_flit(1389, 98), case)
    with pytest.raises(AssertionError, match="replacement missing tx_dat flit"):
        check_replacement_traffic(replay.tl, [row for row in replay.chi if row[0] != 1390], case)

    coverage = CoupledL2Coverage()
    coverage.sample(Observation("SC-CACHE-EVICT", "dirty_victim", writeback, SamplePhase.RISE,
                                "checked dirty victim address and downstream bytes"))
    if case != "other":
        coverage.sample(Observation("SC-CACHE-EVICT", "concurrent_probe", accepted, SamplePhase.RISE,
                                    "checked replacement snoop acceptance and data transfer"))
    expected_after_meta = 3 if case == "other" else 0
    expected_invalidate_dirty = 0 if case == "other" else 1
    lines = replacement_released_lines()
    writeback_requests = [
        (edge, word) for edge, channel, word in replay.chi
        if edge == writeback and channel == "tx_req"
    ]
    writeback_data = [
        (edge, word) for edge, channel, word in replay.chi
        if channel == "tx_dat" and bits(word, 26, 12) == 5
    ]
    dirty_writeback_ok = (
        len(writeback_requests) == 1
        and bits(writeback_requests[0][1], 72, 48) == lines[0].pa
        and len(writeback_data) == 2
    )
    last_activity = max(
        [event.edge for event in replay.tl]
        + [edge for edge, _, _ in replay.chi]
    )
    replacement_tmax_ok = (
        terminal == ()
        and writeback < replay.edge_count
        and last_activity < replay.edge_count
    )
    _record_all(ut_check, (
        ("M-DIRMETA-STALE", (0, expected_after_meta, ()), (
            monitor.window[1329]["dirHit"],
            monitor.window[1336]["meta_state"],
            terminal,
        )),
        ("M-DIRMETA-WB-ORDER", (1, expected_invalidate_dirty, True), (
            monitor.window[1329]["w_replResp"],
            monitor.window[1335]["invalidate_dirty"],
            writeback > 0,
        )),
        ("M-REPLACE-DIRTY-WB", True, dirty_writeback_ok),
        ("M-REPLACE-TMAX", True, replacement_tmax_ok),
    ))
    replay.record(record_property)
    record_property("replacement_snoop_accepted", accepted)
    record_property("replacement_victim_writeback", writeback)


def _post_replay_get(coupled_l2_native_dut, request, *, expect_miss):
    wire = ChiWireHarness(coupled_l2_native_dut)
    wire.write({
        "reset": 0,
        f"{LINK}rxsactive": 1,
        f"{LINK}syscoack": 1,
        f"{LINK}tx_linkactiveack": 1,
        f"{LINK}rx_linkactivereq": 1,
    })
    for lane in range(4):
        wire.write({
            f"auto_in_{lane}_a_valid": 0,
            f"auto_in_{lane}_b_ready": 1,
            f"auto_in_{lane}_c_valid": 0,
            f"auto_in_{lane}_d_ready": 0,
            f"auto_in_{lane}_e_valid": 0,
        })
    writes = l1_bits(request)
    writes[f"auto_in_{request.lane}_a_valid"] = 1
    a_ready = f"auto_in_{request.lane}_a_ready"
    txreq_valid = f"{LINK}tx_req_flitv"
    txreq_flit = f"{LINK}tx_req_flit"
    txreq = None
    accepted = False
    for _ in range(240):
        sample = wire.tick(writes, a_ready, txreq_valid, txreq_flit)
        if sample.before[txreq_valid] and txreq is None:
            txreq = sample.before[txreq_flit]
        if sample.before[a_ready]:
            accepted = True
            wire.write({f"auto_in_{request.lane}_a_valid": 0})
            break
    if not accepted:
        raise TimeoutError("post-replay L1 request was not accepted")

    wait_cycles = 120 if expect_miss else 32
    for _ in range(wait_cycles):
        sample = wire.tick({}, txreq_valid, txreq_flit)
        if sample.before[txreq_valid] and txreq is None:
            txreq = sample.before[txreq_flit]
            if expect_miss:
                break
    if expect_miss:
        return {"txreq": txreq, "words": (), "extras": ()}
    if txreq is not None:
        return {"txreq": txreq, "words": (), "extras": ()}
    trace = collect_l1_d(
        wire,
        {(request.lane, request.source): 2},
        timeout_cycles=120,
    )
    words = tuple(
        item[-1]
        for item in trace["responses"][(request.lane, request.source)]
    )
    return {"txreq": None, "words": words, "extras": tuple(trace["extras"])}


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.parametrize("case", ("edge", "later"))
@pytest.mark.scenario("S-REPLACE-FILL")
@pytest.mark.scenario("S-REPLACE-HISTORY")
def test_replacement_history_post_readback(coupled_l2_native_dut, case, record_property, ut_check):
    inner, outer, waveform = VECTORS[case]
    replay = CacheReplay(
        coupled_l2_native_dut, "chi-replacement-victim-20261222", 1492,
        {f"{case}/inner.json": inner, f"{case}/outer.json": outer,
         f"{case}/cdp.fst": waveform},
        check_links=True, allow_snoop=True,
    )
    monitor = ReplacementSnoopMonitor(replay)
    replay.run((monitor.observe,))
    assert replay.reset_release == 9
    replay.check_link_drain()
    terminal = monitor.terminal_slots()
    check_replacement_snoop(
        monitor.received,
        monitor.tasks,
        monitor.captures,
        monitor.window,
        terminal,
        case,
    )
    check_replacement_traffic(replay.tl, replay.chi, case)
    lines = replacement_released_lines()

    new_result = _post_replay_get(
        coupled_l2_native_dut,
        l1_get(lane=0, source=0xA0, address=lines[8].pa),
        expect_miss=False,
    )
    retained_result = _post_replay_get(
        coupled_l2_native_dut,
        l1_get(lane=0, source=0xA1, address=lines[1].pa),
        expect_miss=False,
    )
    victim_result = _post_replay_get(
        coupled_l2_native_dut,
        l1_get(lane=0, source=0xA2, address=lines[0].pa),
        expect_miss=True,
    )
    new_ok = (
        new_result["txreq"] is None
        and new_result["words"] == lines[8].data
        and not new_result["extras"]
    )
    retained_ok = (
        retained_result["txreq"] is None
        and retained_result["words"] == lines[1].data
        and not retained_result["extras"]
    )
    victim_ok = (
        victim_result["txreq"] is not None
        and bits(victim_result["txreq"], 72, 48) == lines[0].pa
    )
    history_ok = new_ok and retained_ok and victim_ok
    compare_all(ut_check, (
        ("M-REPLACE-HIT-AFTER", (True, True, True), (
            new_ok,
            retained_ok,
            victim_ok,
        )),
        ("M-REPLACE-HISTORY-SAFE", True, history_ok),
    ))
    replay.record(record_property)
    record_property("replacement_post_readback", {
        "new": new_ok,
        "retained": retained_ok,
        "victim_miss": victim_ok,
    })


def _issue_clean_replacement(wire, request, source_by_address, model):
    wire.write({
        "reset": 0,
        f"{LINK}rxsactive": 1,
        f"{LINK}syscoack": 1,
        f"{LINK}tx_linkactiveack": 1,
        f"{LINK}rx_linkactivereq": 1,
    })
    for lane in range(4):
        wire.write({
            f"auto_in_{lane}_a_valid": 0,
            f"auto_in_{lane}_b_ready": 0,
            f"auto_in_{lane}_c_valid": 0,
            f"auto_in_{lane}_d_ready": 0,
            f"auto_in_{lane}_e_valid": 0,
        })
    for channel in ("tx_req", "tx_dat", "tx_rsp"):
        for _ in range(4):
            wire.write({f"{LINK}{channel}_lcrdv": 1})
            wire.tick({})
        wire.write({f"{LINK}{channel}_lcrdv": 0})

    accepted, acceptance = accept_l1_many(wire, [request])
    for lane in range(4):
        wire.write({f"auto_in_{lane}_b_ready": 0})

    names = []
    for lane in range(4):
        prefix = f"auto_in_{lane}_"
        names.extend((
            prefix + "b_valid",
            prefix + "b_ready",
            prefix + "b_bits_opcode",
            prefix + "b_bits_param",
            prefix + "b_bits_address",
            prefix + "b_bits_data",
            prefix + "c_valid",
            prefix + "c_ready",
        ))
    names.extend((
        f"{LINK}tx_req_flitv",
        f"{LINK}tx_req_flit",
        f"{LINK}tx_dat_flitv",
        f"{LINK}tx_dat_flit",
        f"{LINK}tx_rsp_flitv",
        f"{LINK}tx_rsp_flit",
    ))

    pending_c = None
    probes = []
    unknown_probes = []
    txreqs = []
    txdats = []
    txrsps = []
    demand_tx = None
    quiet = 0
    cycles_used = 0

    for cycle in range(512):
        cycles_used = cycle + 1
        writes = {}
        if pending_c is None:
            for lane in range(4):
                writes[f"auto_in_{lane}_b_ready"] = 1
                writes[f"auto_in_{lane}_c_valid"] = 0
        else:
            for lane in range(4):
                writes[f"auto_in_{lane}_b_ready"] = 0
                writes[f"auto_in_{lane}_c_valid"] = 0
            lane, address, original_source = pending_c
            writes.update({
                f"auto_in_{lane}_c_valid": 1,
                f"auto_in_{lane}_c_bits_opcode": 4,
                f"auto_in_{lane}_c_bits_param": 1,
                f"auto_in_{lane}_c_bits_size": 6,
                f"auto_in_{lane}_c_bits_source": (original_source + 17) & 0xFF,
                f"auto_in_{lane}_c_bits_address": address,
                f"auto_in_{lane}_c_bits_data": 0,
                f"auto_in_{lane}_c_bits_corrupt": 0,
            })
        sample = wire.tick(writes, *names)
        before = sample.before

        if before[f"{LINK}tx_req_flitv"]:
            flit = before[f"{LINK}tx_req_flit"]
            txreqs.append(flit)
            if bits(flit, 72, 48) == request.address and demand_tx is None:
                demand_tx = flit
        if before[f"{LINK}tx_dat_flitv"]:
            txdats.append(before[f"{LINK}tx_dat_flit"])
        if before[f"{LINK}tx_rsp_flitv"]:
            txrsps.append(before[f"{LINK}tx_rsp_flit"])

        probe_this_cycle = False
        if pending_c is None:
            for lane in range(4):
                prefix = f"auto_in_{lane}_b_"
                if before[prefix + "valid"] and before[prefix + "ready"]:
                    probe_this_cycle = True
                    address = before[prefix + "bits_address"]
                    probes.append((
                        cycle,
                        lane,
                        address,
                        before[prefix + "bits_opcode"],
                        before[prefix + "bits_param"],
                    ))
                    original_source = source_by_address.get(address)
                    if original_source is None:
                        unknown_probes.append(address)
                        original_source = 0x55
                    pending_c = (lane, address, original_source)
                    wire.write({f"auto_in_{lane}_b_ready": 0})
                    break
        else:
            lane = pending_c[0]
            if before[f"auto_in_{lane}_c_valid"] and before[f"auto_in_{lane}_c_ready"]:
                pending_c = None
                wire.write({
                    f"auto_in_{lane}_c_valid": 0,
                    f"auto_in_{lane}_b_ready": 1,
                })

        if demand_tx is not None and pending_c is None and not probe_this_cycle:
            quiet += 1
            if quiet >= 4:
                break
        else:
            quiet = 0

    read_words = ()
    demand_extras = ()
    if demand_tx is not None:
        send_l1_compdata(wire, demand_tx, model[request.address])
        trace = collect_l1_d(
            wire,
            {(request.lane, request.source): 2},
            timeout_cycles=160,
        )
        read_words = tuple(
            item[-1]
            for item in trace["responses"][(request.lane, request.source)]
        )
        demand_extras = tuple(trace["extras"])
        for _ in range(8):
            tail = wire.tick(
                {},
                f"{LINK}tx_req_flitv",
                f"{LINK}tx_req_flit",
                f"{LINK}tx_dat_flitv",
                f"{LINK}tx_dat_flit",
            )
            if tail.before[f"{LINK}tx_req_flitv"]:
                txreqs.append(tail.before[f"{LINK}tx_req_flit"])
            if tail.before[f"{LINK}tx_dat_flitv"]:
                txdats.append(tail.before[f"{LINK}tx_dat_flit"])

    demand_ok = (
        read_words == model[request.address]
        and not demand_extras
    )
    clean_nowb = (
        len(accepted) == 1
        and len(txreqs) == 1
        and bits(txreqs[0], 72, 48) == request.address
        and not txdats
        and not unknown_probes
        and demand_ok
        and cycles_used <= 512
    )
    return {
        "clean_nowb": clean_nowb,
        "cycles": cycles_used,
        "probes": tuple(probes),
        "unknown_probes": tuple(unknown_probes),
        "txreqs": tuple(txreqs),
        "txdats": tuple(txdats),
        "txrsps": tuple(txrsps),
        "demand_words": read_words,
    }


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.scenario("S-REPLACE-FILL")
def test_clean_replacement_does_not_writeback(coupled_l2_native_dut, record_property, ut_check):
    wire = ChiWireHarness(coupled_l2_native_dut)
    wire.reset_local()
    wire.write({
        "io_nodeID": 0x78,
        **{f"auto_in_{lane}_b_ready": 1 for lane in range(4)},
    })
    for _ in range(1030):
        wire.step()
    wire.write({
        f"{LINK}rxsactive": 1,
        f"{LINK}syscoack": 1,
        f"{LINK}tx_linkactiveack": 1,
        f"{LINK}rx_linkactivereq": 1,
    })
    for _ in range(24):
        sample = wire.tick(
            {},
            f"{LINK}tx_linkactivereq",
            f"{LINK}tx_linkactiveack",
            f"{LINK}rx_linkactiveack",
            f"{LINK}txsactive",
        )
        if (
            sample.before[f"{LINK}tx_linkactivereq"]
            and sample.before[f"{LINK}tx_linkactiveack"]
            and sample.before[f"{LINK}rx_linkactiveack"]
            and sample.before[f"{LINK}txsactive"]
        ):
            break
    else:
        raise TimeoutError("clean replacement link did not activate")
    wire.write({
        "io_pfCtrlFromCore_l2_pf_master_en": 0,
        "io_pfCtrlFromCore_l2_pf_recv_en": 0,
        "io_pfCtrlFromCore_l2_pbop_en": 0,
        "io_pfCtrlFromCore_l2_vbop_en": 0,
        "io_pfCtrlFromCore_l2_cdp_en": 0,
        "io_pfCtrlFromCore_l2_pf_delay_latency": 0,
    })
    for _ in range(4):
        wire.tick({})

    addresses = tuple(0x80300000 + 0x40000 * index for index in range(9))
    model = {address: expected_line_words(address) for address in addresses}
    source_by_address = {}
    fill_ok = True
    for index, address in enumerate(addresses[:8]):
        source = 0x90 + index
        source_by_address[address] = source
        result = capture_l1_batch(
            wire,
            [l1_get(lane=0, source=source, address=address)],
            model,
            miss_addresses=(address,),
        )
        read_words = tuple(
            item[-1]
            for item in result["d_trace"]["responses"][(0, source)]
        )
        fill_ok &= (
            read_words == model[address]
            and not result["d_trace"]["extras"]
            and result["compacks"][0] is not None
        )

    new_request = l1_get(lane=0, source=0x98, address=addresses[8])
    result = _issue_clean_replacement(
        wire,
        new_request,
        source_by_address,
        model,
    )
    txreq_addresses = tuple(
        bits(flit, 72, 48) for flit in result["txreqs"]
    )
    demand_requests = [
        flit for flit in result["txreqs"]
        if bits(flit, 72, 48) == addresses[8]
        and bits(flit, 62, 7) in (0x26, 0x7)
    ]
    writeback_requests = [
        flit for flit in result["txreqs"]
        if bits(flit, 62, 7) in (0x15, 0x1B)
    ]
    record_property("clean_replacement_result", {
        "cycles": result["cycles"],
        "probes": result["probes"],
        "unknown_probes": result["unknown_probes"],
        "txreq_addresses": tuple(hex(address) for address in txreq_addresses),
        "txreq_fields": tuple(
            (hex(bits(flit, 72, 48)), bits(flit, 62, 7), bits(flit, 26, 12))
            for flit in result["txreqs"]
        ),
        "writeback_opcode_count": len(writeback_requests),
        "txdat_count": len(result["txdats"]),
        "txrsp_count": len(result["txrsps"]),
        "demand_words_match": result["demand_words"] == model[addresses[8]],
    })
    compare_all(ut_check, (
        ("M-REPLACE-CLEAN-NOWB", (True,) * 7, (
            fill_ok,
            len(demand_requests) == 1,
            not writeback_requests,
            not result["txdats"],
            not result["unknown_probes"],
            result["demand_words"] == model[addresses[8]],
            result["cycles"] <= 512,
        )),
    ))
