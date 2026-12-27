"""Directed L1 read/write, miss-pipeline, and MMIO scenarios."""

from __future__ import annotations

import pytest

from suites.cache.l2.testbenches.coupled_l2.checker import check_replacement_snoop, check_replacement_traffic
from suites.cache.l2.testbenches.coupled_l2.env.cache_replay import CacheReplay
from suites.cache.l2.testbenches.coupled_l2.env.chi_wire import (
    LINK,
    ChiWireHarness,
    bits,
    rx_dat_flit,
    rx_rsp_flit,
)
from suites.cache.l2.testbenches.coupled_l2.env.replacement_snoop import ReplacementSnoopMonitor
from suites.cache.l2.testbenches.coupled_l2.env.scenario_support import (
    MMIO_PREFIX,
    accept_l1_many,
    accept_mmio,
    capture_l1_batch,
    collect_l1_d,
    compare_all,
    expected_line_words,
    grant_tx_dat,
    grant_tx_req,
    grant_tx_rsp,
    l1_acquire,
    l1_get,
    mmio_writes,
    send_channel_flit,
    send_l1_compdata,
    wait_mmio_d,
)
from suites.cache.l2.testbenches.coupled_l2.transactions import MMIORequest


def _prepare(coupled_l2_native_dut, *, node_id: int, rx_channels=("dat",)):
    wire = ChiWireHarness(coupled_l2_native_dut)
    wire.reset_local()
    wire.write({
        "io_nodeID": node_id,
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
        raise TimeoutError("CHI link did not activate")
    for channel in rx_channels:
        name = f"{LINK}rx_{channel}_lcrdv"
        for _ in range(20):
            wire.tick({}, name)
    return wire


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.scenario("S-L1READ-HIT")
@pytest.mark.scenario("S-L1READ-BACKPRESSURE")
def test_l1_read_hit_and_d_backpressure(coupled_l2_native_dut, ut_check):
    address = 0x80000000
    words = expected_line_words(address)
    model = {address: words}
    wire = _prepare(coupled_l2_native_dut, node_id=0x61)
    prefill = capture_l1_batch(
        wire,
        [l1_get(lane=0, source=0x40, address=address)],
        model,
        miss_addresses=(address,),
    )
    assert prefill["compacks"][0] is not None

    wire.write({
        "auto_in_0_a_valid": 0,
        "auto_in_0_d_ready": 0,
        "auto_in_0_b_ready": 1,
        "auto_in_0_c_valid": 0,
        "auto_in_0_e_valid": 0,
    })
    drain_names = (
        "io_l2_hint_0_valid",
        "io_l2_hint_1_valid",
        "io_error_valid",
        "io_l2Miss",
        f"{LINK}tx_req_flitv",
        f"{LINK}tx_rsp_flitv",
    )
    for _ in range(12):
        wire.tick({}, *drain_names)
    wire.bind_internal({
        "txreq": "CoupledL2Dut_top.CoupledL2.slices_0.io_out_tx_req_valid",
    })
    hit_source = 0x41
    accepted, acceptance = accept_l1_many(
        wire, [l1_get(lane=0, source=hit_source, address=address)],
    )
    assert accepted == {0: 0}

    names = (
        "auto_in_0_d_valid",
        "auto_in_0_d_ready",
        "auto_in_0_d_bits_opcode",
        "auto_in_0_d_bits_param",
        "auto_in_0_d_bits_source",
        "auto_in_0_d_bits_sink",
        "auto_in_0_d_bits_denied",
        "auto_in_0_d_bits_corrupt",
        "auto_in_0_d_bits_data",
        "auto_in_0_b_valid",
        "io_l2_hint_0_valid",
        "io_l2_hint_1_valid",
        "io_error_valid",
        "io_l2Miss",
        f"{LINK}tx_req_flitv",
        f"{LINK}tx_rsp_flitv",
    )
    payload_names = names[2:9]
    stalled_payload = None
    held_cycles = 0
    hold_stable = True
    handshakes = []
    extras = []
    side_effect_names = set()
    side_effect_fields = (
        "auto_in_0_b_valid", "io_error_valid", "io_l2Miss",
        f"{LINK}tx_req_flitv", f"{LINK}tx_rsp_flitv", "internal:txreq",
    )
    consumed_before_ready = 0
    first_payload_after_ready = None

    for cycle in range(100):
        sample = wire.tick({}, *names, internal_names=("txreq",))
        before = sample.before
        if before["auto_in_0_d_valid"]:
            payload = tuple(before[name] for name in payload_names)
            if before["auto_in_0_d_ready"]:
                record = payload
                if len(handshakes) < 2:
                    handshakes.append(record)
                else:
                    extras.append(record)
                if first_payload_after_ready is None:
                    first_payload_after_ready = record
            else:
                if stalled_payload is None:
                    stalled_payload = payload
                else:
                    hold_stable &= payload == stalled_payload
                held_cycles += 1
                if held_cycles < 4:
                    continue
                wire.write({"auto_in_0_d_ready": 1})
        else:
            if held_cycles:
                hold_stable &= stalled_payload is not None
        if before["auto_in_0_d_valid"] and before["auto_in_0_d_ready"]:
            consumed_before_ready += int(held_cycles < 4)
        if before["auto_in_0_d_valid"] and not before["auto_in_0_d_ready"]:
            pass
        side_effect_names.update(
            name for name in side_effect_fields if before[name]
        )
        if len(handshakes) == 2 and held_cycles >= 4:
            for _ in range(2):
                tail = wire.tick({}, *names, internal_names=("txreq",))
                if tail.before["auto_in_0_d_valid"]:
                    extras.append(tuple(tail.before[name] for name in payload_names))
                side_effect_names.update(
                    name for name in side_effect_fields if tail.before[name]
                )
            break

    actual_data = tuple(item[-1] for item in handshakes)
    actual_sources = tuple(item[2] for item in handshakes)
    actual_clean = tuple((item[4], item[5]) for item in handshakes)
    resume_ok = (
        len(handshakes) == 2
        and stalled_payload is not None
        and first_payload_after_ready == stalled_payload
        and not extras
    )

    compare_all(ut_check, (
        ("M-L1READ-BP-HOLD", (True, True, 0), (
            held_cycles >= 4,
            hold_stable,
            consumed_before_ready,
        )),
        ("M-L1READ-BP-RESUME", (2, True), (
            len(handshakes),
            resume_ok,
        )),
        ("M-L1READ-DATA", words, actual_data),
        ("M-L1READ-SOURCE", (hit_source, hit_source), actual_sources),
        ("M-L1READ-CLEAN", ((0, 0), (0, 0)), actual_clean),
        ("M-L1READ-ONCE", (2, ()), (len(handshakes), tuple(extras))),
        ("M-L1READ-TMAX", (True, ()), (
            resume_ok,
            tuple(sorted(side_effect_names)),
        )),
    ))


def _send_c_release(
    wire: ChiWireHarness,
    *,
    lane: int,
    source: int,
    address: int,
    words: tuple[int, ...],
    size: int,
) -> tuple[int, ...]:
    c_source = (source + 17) & 0xFF
    accepted = []
    for beat, data in enumerate(words):
        writes = {
            f"auto_in_{lane}_c_valid": 1,
            f"auto_in_{lane}_c_bits_opcode": 7,
            f"auto_in_{lane}_c_bits_param": 1,
            f"auto_in_{lane}_c_bits_size": size,
            f"auto_in_{lane}_c_bits_source": c_source,
            f"auto_in_{lane}_c_bits_address": address,
            f"auto_in_{lane}_c_bits_data": data,
            f"auto_in_{lane}_c_bits_corrupt": 0,
        }
        ready = f"auto_in_{lane}_c_ready"
        for _ in range(80):
            sample = wire.tick(writes, ready)
            if sample.before[ready] == 1:
                accepted.append(beat)
                break
        wire.write({f"auto_in_{lane}_c_valid": 0})
    return tuple(accepted)


def _write_and_readback(
    wire: ChiWireHarness,
    *,
    address: int,
    source: int,
    initial_words: tuple[int, int],
    write_words: tuple[int, ...],
    size: int,
    model: dict[int, tuple[int, int]],
    readback_source: int,
) -> dict[str, object]:
    lane = (address >> 6) & 3
    acquire = l1_acquire(lane=lane, source=source, address=address)
    accepted, acceptance = accept_l1_many(wire, [acquire])
    tx_flit = grant_tx_req(wire)
    acquire_ok = tx_flit is not None and bits(tx_flit, 72, 48) == address
    if tx_flit is None:
        raise TimeoutError("Acquire write request did not emit CHI ReadUnique")
    send_l1_compdata(wire, tx_flit, initial_words)
    grant_d = collect_l1_d(wire, {(lane, source): 2})
    grant_beats = grant_d["responses"][(lane, source)]
    if len(grant_beats) != 2:
        raise AssertionError(f"GrantData beats incomplete: {grant_beats!r}")
    sink = grant_beats[0][3]
    wire.write({
        f"auto_in_{lane}_e_valid": 1,
        f"auto_in_{lane}_e_bits_sink": sink,
    })
    wire.tick()
    wire.write({f"auto_in_{lane}_e_valid": 0})
    compack = grant_tx_rsp(wire)

    wire.write({f"auto_in_{lane}_d_ready": 0})
    c_source = (source + 17) & 0xFF
    c_beats = _send_c_release(
        wire,
        lane=lane,
        source=source,
        address=address,
        words=write_words,
        size=size,
    )
    release_d = collect_l1_d(wire, {(lane, c_source): 1}, timeout_cycles=160)
    release_beats = release_d["responses"][(lane, c_source)]

    readback_request = l1_get(
        lane=lane, source=readback_source, address=address,
    )
    read_accepted, read_acceptance = accept_l1_many(wire, [readback_request])
    unexpected_txreq = grant_tx_req(wire, timeout_cycles=40)
    if unexpected_txreq is not None:
        sent_address = bits(unexpected_txreq, 72, 48)
        send_l1_compdata(wire, unexpected_txreq, model[sent_address])
        grant_tx_rsp(wire)
    read_d = collect_l1_d(wire, {(lane, readback_source): 2})
    read_beats = read_d["responses"][(lane, readback_source)]
    return {
        "accepted": accepted,
        "acceptance": acceptance,
        "acquire_txreq_ok": acquire_ok,
        "grant_d": grant_d,
        "compack": compack,
        "c_beats": c_beats,
        "release_d": release_d,
        "release_beats": release_beats,
        "read_accepted": read_accepted,
        "read_acceptance": read_acceptance,
        "unexpected_txreq": unexpected_txreq,
        "read_d": read_d,
        "read_beats": read_beats,
    }


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.scenario("S-L1WRITE-FULL")
def test_l1_full_write_response_and_readback(coupled_l2_native_dut, ut_check):
    address = 0x80003000
    source = 0x50
    c_source = (source + 17) & 0xFF
    initial = expected_line_words(address)
    written = (
        int.from_bytes(bytes((0x91 + index) & 0xFF for index in range(32)), "little"),
        int.from_bytes(bytes((0xD1 + index) & 0xFF for index in range(32)), "little"),
    )
    model = {address: written}
    wire = _prepare(coupled_l2_native_dut, node_id=0x62)
    result = _write_and_readback(
        wire,
        address=address,
        source=source,
        initial_words=initial,
        write_words=written,
        size=6,
        model=model,
        readback_source=0x51,
    )
    read_words = tuple(item[-1] for item in result["read_beats"])
    release = result["release_beats"]
    release_fields = (
        (release[0][0], release[0][1], release[0][2], release[0][4], release[0][5])
        if release else None
    )
    clean_ok = (
        len(release) == 1
        and (release[0][4], release[0][5]) == (0, 0)
        and len(result["read_beats"]) == 2
        and not result["read_d"]["extras"]
        and not result["grant_d"]["extras"]
    )
    compare_all(ut_check, (
        ("M-L1WRITE-RESP", (6, 0, c_source, 0, 0), release_fields),
        ("M-L1WRITE-READBACK", written, read_words),
        ("M-L1WRITE-CLEAN", True, clean_ok),
    ))


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.scenario("S-L1WRITE-PARTIAL")
def test_l1_partial_write_preserves_disabled_half(coupled_l2_native_dut, ut_check):
    address = 0x80004000
    source = 0x54
    c_source = (source + 17) & 0xFF
    initial = expected_line_words(address)
    replacement_low = int.from_bytes(
        bytes((0x63 + index) & 0xFF for index in range(32)), "little",
    )
    expected_model = (replacement_low, initial[1])
    model = {address: expected_model}
    wire = _prepare(coupled_l2_native_dut, node_id=0x63)
    result = _write_and_readback(
        wire,
        address=address,
        source=source,
        initial_words=initial,
        write_words=(replacement_low,),
        size=5,
        model=model,
        readback_source=0x55,
    )
    read_words = tuple(item[-1] for item in result["read_beats"])
    release = result["release_beats"]
    partial_order_ok = (
        result["c_beats"] == (0,)
        and len(release) == 1
        and release[0][0] == 6
        and release[0][2] == c_source
        and result["unexpected_txreq"] is None
        and len(result["read_beats"]) == 2
    )
    compare_all(ut_check, (
        ("M-L1WRITE-PARTIAL-DATA", expected_model, read_words),
        ("M-L1WRITE-PARTIAL-ORDER", True, partial_order_ok),
    ))


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.scenario("S-L1WRITE-EVICT")
def test_l1_dirty_eviction_writeback(coupled_l2_native_dut, ut_check):
    replay = CacheReplay(
        coupled_l2_native_dut,
        "chi-replacement-victim-20261222",
        1492,
        {
            "other/inner.json": "712f581437ce0c04dfa69e0c376dd5124d7fa12d11ea5dd750740fb2fcd31e43",
            "other/outer.json": "ca2686e266db04c6d375aa0796e42564509dbb7dbec973325165dab47065366d",
            "other/cdp.fst": "b201f78cdda82faf5b36e850928554d2288a0a7700b95543636b1acdefc8f27a",
        },
        check_links=True,
        allow_snoop=True,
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
        "other",
    )
    writeback = check_replacement_traffic(replay.tl, replay.chi, "other")
    writeback_requests = [
        word for _, channel, word in replay.chi
        if channel == "tx_req" and bits(word, 62, 7) == 0x1B
    ]
    writeback_data = [
        (edge, word) for edge, channel, word in replay.chi
        if channel == "tx_dat" and bits(word, 26, 12) == 5
    ]
    writeback_address = (
        bits(writeback_requests[0], 72, 48)
        if writeback_requests else None
    )
    compare_all(ut_check, (
        ("M-L1WRITE-WB-DATA", (0x1B, 0x80200000, 2), (
            bits(writeback_requests[0], 62, 7) if writeback_requests else None,
            writeback_address,
            len(writeback_data),
        )),
        ("M-L1WRITE-WB-ORDER", (1334, ()), (writeback, terminal)),
        ("M-L1WRITE-WB-TMAX", (True, 2), (
            bool(writeback_data)
            and max(edge for edge, _ in writeback_data) < replay.edge_count,
            len(writeback_data),
        )),
    ))


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.scenario("S-MISS-SAME-LINE")
def test_l1_same_line_miss_merge(coupled_l2_native_dut, ut_check):
    address = 0x80005000
    words = expected_line_words(address)
    model = {address: words}
    wire = _prepare(coupled_l2_native_dut, node_id=0x64)
    requests = [
        l1_get(lane=0, source=0x31, address=address),
        l1_get(lane=0, source=0x32, address=address),
    ]
    accepted, acceptance = accept_l1_many(wire, requests)
    tx_flit = grant_tx_req(wire, timeout_cycles=40)
    if tx_flit is None:
        raise TimeoutError("same-line miss did not emit an initial CHI request")
    extra_txreq = grant_tx_req(wire, timeout_cycles=24)
    send_l1_compdata(wire, tx_flit, words)
    d_trace = collect_l1_d(wire, {(0, 0x31): 2, (0, 0x32): 2})
    compack = grant_tx_rsp(wire)
    extra_compack = grant_tx_rsp(wire, timeout_cycles=24)
    counts = d_trace["counts"]
    source_set = {
        identity[1] for identity in counts
        if len(d_trace["responses"][identity]) == 2
    }
    payload_ok = all(
        tuple(item[-1] for item in d_trace["responses"][(0, source)])
        == words
        for source in (0x31, 0x32)
    )
    compare_all(ut_check, (
        ("M-MISS-MERGE-COUNT", (1, 2, 2, 0, True), (
            1 + int(extra_txreq is not None),
            counts[(0, 0x31)],
            counts[(0, 0x32)],
            len(d_trace["extras"]),
            payload_ok,
        )),
        ("M-MISS-MERGE-IDENT", ({0x31, 0x32}, {0x31, 0x32}, 1, True), (
            source_set,
            set(source_set),
            1 + int(extra_compack is not None),
            payload_ok,
        )),
    ))


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.scenario("S-MISS-DIFF-LINE")
def test_l1_different_line_misses_out_of_order(coupled_l2_native_dut, ut_check):
    addresses = tuple(0x80006000 + 0x40 * lane for lane in range(4))
    sources = tuple(0x41 + lane for lane in range(4))
    model = {address: expected_line_words(address) for address in addresses}
    wire = _prepare(coupled_l2_native_dut, node_id=0x65)
    requests = [
        l1_get(lane=lane, source=lane_source, address=address)
        for lane, (lane_source, address) in enumerate(
            zip(sources, addresses, strict=True)
        )
    ]
    accepted, acceptance = accept_l1_many(wire, requests)
    txreqs = []
    for _ in requests:
        flit = grant_tx_req(wire, timeout_cycles=40)
        if flit is None:
            raise TimeoutError("different-line miss did not emit CHI request")
        txreqs.append(flit)
    txreq_by_address = {
        bits(flit, 72, 48): flit for flit in txreqs
    }
    for address in reversed(addresses):
        send_l1_compdata(wire, txreq_by_address[address], model[address])
    d_trace = collect_l1_d(wire, {
        (lane, sources[lane]): 2 for lane in range(4)
    })
    compacks = tuple(grant_tx_rsp(wire) for _ in requests)
    read_words = tuple(
        tuple(item[-1] for item in d_trace["responses"][(lane, sources[lane])])
        for lane in range(4)
    )
    read_sources = tuple(
        tuple(item[2] for item in d_trace["responses"][(lane, sources[lane])])
        for lane in range(4)
    )
    expected_txreqs = tuple(sorted(addresses))
    actual_txreqs = tuple(sorted(txreq_by_address))
    all_completed = (
        all(d_trace["counts"][(lane, sources[lane])] == 2 for lane in range(4))
        and not d_trace["extras"]
        and all(compack is not None for compack in compacks)
    )
    compare_all(ut_check, (
        ("M-MISS-DIFF-TXREQ", expected_txreqs, actual_txreqs),
        ("M-MISS-DIFF-MATCH", (
            tuple((source, source) for source in sources),
            tuple(model[address] for address in addresses),
        ), (read_sources, read_words)),
        ("M-MISS-DIFF-TMAX", True, all_completed),
    ))


def _mmio_word(address: int) -> int:
    raw = bytes((address + 13 * (index + 1)) & 0xFF for index in range(8))
    return int.from_bytes(raw, "little")


def _send_mmio_read_reply(
    wire: ChiWireHarness,
    tx_flit: int,
    *,
    address: int,
    word: int,
    resp_err: int = 0,
    bad_data_check: bool = False,
) -> None:
    txn_id = bits(tx_flit, 26, 12)
    requester = bits(tx_flit, 15, 11)
    send_channel_flit(wire, "rsp", rx_rsp_flit(
        txn_id=txn_id,
        opcode=8,
        src_id=2,
        tgt_id=requester,
    ))
    wire.tick()
    wire.tick()
    word_offset = (address % 32) // 8
    payload = word << (64 * word_offset)
    segment = ((address % 64) // 32) * 2
    data_check = 0 if bad_data_check else None
    send_channel_flit(wire, "dat", rx_dat_flit(
        txn_id=txn_id,
        opcode=4,
        src_id=2,
        tgt_id=requester,
        home_nid=2,
        resp=2,
        resp_err=resp_err,
        db_id=0,
        data_id=segment,
        be=0xFFFFFFFF,
        data=payload,
        data_check=data_check,
    ))


def _mmio_req_fields(flit: int) -> tuple[int, int, int, int, int]:
    return (
        bits(flit, 72, 48),
        bits(flit, 69, 3),
        bits(flit, 62, 7),
        bits(flit, 26, 12),
        bits(flit, 15, 11),
    )


def _wait_mmio_d_under_backpressure(
    wire: ChiWireHarness,
    *,
    hold_cycles: int = 4,
    timeout_cycles: int = 100,
) -> tuple[tuple[int, int, int, int, int] | None, bool, int, bool, int]:
    prefix = MMIO_PREFIX
    valid = f"{prefix}d_valid"
    ready = f"{prefix}d_ready"
    payload_names = (
        f"{prefix}d_bits_opcode",
        f"{prefix}d_bits_param",
        f"{prefix}d_bits_size",
        f"{prefix}d_bits_source",
        f"{prefix}d_bits_sink",
        f"{prefix}d_bits_denied",
        f"{prefix}d_bits_corrupt",
        f"{prefix}d_bits_data",
    )
    names = (valid, ready, *payload_names)
    wire.write({ready: 0})
    held_payload = None
    held_cycles = 0
    hold_stable = True
    consumed_before_ready = 0
    handshakes = []
    extras = []
    released = False

    for _ in range(timeout_cycles):
        sample = wire.tick({}, *names)
        before = sample.before
        if held_payload is not None and not before[valid]:
            hold_stable = False
        if before[valid] and before[ready]:
            payload = tuple(before[name] for name in payload_names)
            if released:
                handshakes.append(payload)
            else:
                extras.append(payload)
        elif before[valid] and not before[ready]:
            payload = tuple(before[name] for name in payload_names)
            if held_payload is None:
                held_payload = payload
            else:
                hold_stable &= payload == held_payload
            held_cycles += 1
            if held_cycles >= hold_cycles:
                wire.write({ready: 1})
                released = True
        if handshakes:
            for _ in range(2):
                tail = wire.tick({}, *names)
                if tail.before[valid] and tail.before[ready]:
                    extras.append(tuple(tail.before[name] for name in payload_names))
            break

    response = None
    resumed_payload = False
    if handshakes:
        opcode, _, _, source, _, denied, corrupt, data = handshakes[0]
        response = (opcode, source, denied, corrupt, data)
        resumed_payload = held_payload == handshakes[0]
    resume_ok = (
        len(handshakes) == 1
        and not extras
        and resumed_payload
        and held_cycles >= hold_cycles
        and hold_stable
        and consumed_before_ready == 0
    )
    return (
        response,
        resume_ok,
        held_cycles,
        hold_stable,
        consumed_before_ready,
    )


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.scenario("S-MMIO-REQ-CONVERT")
@pytest.mark.scenario("S-MMIO-REQ-MULTI")
@pytest.mark.scenario("S-MMIO-RESP-DENIED")
@pytest.mark.scenario("S-MMIO-RESP-NORMAL")
def test_mmio_conversion_multi_and_error_responses(coupled_l2_native_dut, ut_check):
    node_id = 0x66
    wire = _prepare(
        coupled_l2_native_dut,
        node_id=node_id,
        rx_channels=("rsp", "dat"),
    )

    read_address = 0x80200000
    read_word = _mmio_word(read_address)
    read_request = MMIORequest.read(
        source=1,
        address=read_address,
        size=3,
        user_memBackType_MM=1,
        user_memPageType_NC=1,
    )
    read_accept = accept_mmio(wire, read_request)
    read_req = grant_tx_req(wire)
    if read_req is None:
        raise TimeoutError("single MMIO read did not emit CHI request")
    _send_mmio_read_reply(wire, read_req, address=read_address, word=read_word)
    (
        read_response,
        response_hold_ok,
        response_hold_cycles,
        response_hold_stable,
        response_consumed_before_ready,
    ) = _wait_mmio_d_under_backpressure(wire)

    write_address = 0x80200020
    write_data = 0x8877665544332211
    write_request = MMIORequest(
        opcode=1,
        param=0,
        size=3,
        source=2,
        address=write_address,
        user_memBackType_MM=1,
        user_memPageType_NC=1,
        mask=0xFF,
        data=write_data,
        corrupt=0,
    )
    write_accept = accept_mmio(wire, write_request)
    write_req = grant_tx_req(wire)
    if write_req is None:
        raise TimeoutError("MMIO write did not emit CHI request")
    write_txn = bits(write_req, 26, 12)
    write_rn = bits(write_req, 15, 11)
    send_channel_flit(wire, "rsp", rx_rsp_flit(
        txn_id=write_txn,
        opcode=5,
        src_id=2,
        tgt_id=write_rn,
        db_id=5,
    ))
    write_dat = grant_tx_dat(wire)
    write_response = wait_mmio_d(wire)

    multi_addresses = (0x80200040, 0x80200048)
    multi_sources = (3, 4)
    multi_requests = [
        MMIORequest.read(
            source=source,
            address=address,
            size=3,
            user_memBackType_MM=1,
            user_memPageType_NC=1,
        )
        for source, address in zip(multi_sources, multi_addresses, strict=True)
    ]
    multi_accepts = [
        accept_mmio(wire, request) for request in multi_requests
    ]
    multi_txreqs = []
    multi_by_address = {}
    multi_responses = []
    for _ in multi_requests:
        flit = grant_tx_req(wire)
        multi_txreqs.append(flit)
        if flit is None:
            multi_responses.append(None)
            continue
        address = bits(flit, 72, 48)
        multi_by_address[address] = flit
        _send_mmio_read_reply(
            wire,
            flit,
            address=address,
            word=_mmio_word(address),
        )
        multi_responses.append(wait_mmio_d(wire))

    denied_address = 0x80200060
    denied_request = MMIORequest.read(
        source=5,
        address=denied_address,
        size=3,
        user_memBackType_MM=1,
        user_memPageType_NC=1,
    )
    denied_accept = accept_mmio(wire, denied_request)
    denied_txreq = grant_tx_req(wire)
    if denied_txreq is not None:
        _send_mmio_read_reply(
            wire,
            denied_txreq,
            address=denied_address,
            word=_mmio_word(denied_address),
            resp_err=2,
        )
    denied_response = wait_mmio_d(wire)

    corrupt_address = 0x80200068
    corrupt_request = MMIORequest.read(
        source=6,
        address=corrupt_address,
        size=3,
        user_memBackType_MM=1,
        user_memPageType_NC=1,
    )
    corrupt_accept = accept_mmio(wire, corrupt_request)
    corrupt_txreq = grant_tx_req(wire)
    if corrupt_txreq is not None:
        _send_mmio_read_reply(
            wire,
            corrupt_txreq,
            address=corrupt_address,
            word=_mmio_word(corrupt_address),
            bad_data_check=True,
        )
    corrupt_response = wait_mmio_d(wire)
    extra_txreq = grant_tx_req(wire, timeout_cycles=24)

    read_fields = _mmio_req_fields(read_req)
    write_fields = _mmio_req_fields(write_req)
    write_be = bits(write_dat, 98, 32) if write_dat is not None else None
    write_beat_data = bits(write_dat, 130, 256) if write_dat is not None else None
    expected_write_be = 0xFF
    expected_write_data = write_data

    field_match = (
        read_fields[:3] == (read_address, 3, 4)
        and write_fields[:3] == (write_address, 3, 28)
        and (write_be, write_beat_data) == (expected_write_be, expected_write_data)
        and read_fields[4] == node_id
        and write_fields[4] == node_id
    )
    txnid_ok = (
        (read_fields[3] & 0xF00) == 0x800
        and (write_fields[3] & 0xF00) == 0x800
    )
    single_ok = (
        read_accept
        and write_accept
        and read_response is not None
        and write_response is not None
        and read_response[1] == read_request.source
        and write_response[1] == write_request.source
        and extra_txreq is None
    )
    multi_ok = (
        all(multi_accepts)
        and len(multi_by_address) == 2
        and set(multi_by_address) == set(multi_addresses)
        and len(multi_responses) == 2
        and {response[1] for response in multi_responses} == {3, 4}
        and all(response[0] == 1 for response in multi_responses)
    )
    error_ok = (
        denied_accept
        and corrupt_accept
        and denied_response is not None
        and corrupt_response is not None
        and denied_response[1] == 5
        and corrupt_response[1] == 6
    )

    compare_all(ut_check, (
        ("M-MMIO-REQ-MULTI", (True, 2, set(multi_addresses), {3, 4}), (
            all(multi_accepts),
            len(multi_by_address),
            set(multi_by_address),
            {response[1] for response in multi_responses},
        )),
        ("M-MMIO-RESP-NODROP", (2, {5, 6}), (
            int(denied_response is not None) + int(corrupt_response is not None),
            {response[1] for response in (denied_response, corrupt_response)
             if response is not None},
        )),
        ("M-MMIO-RESP-HOLD", (True, True, 0, True), (
            response_hold_cycles >= 4,
            response_hold_stable,
            response_consumed_before_ready,
            response_hold_ok,
        )),
        ("M-MMIO-REQ-ONE", True, single_ok),
        ("M-MMIO-REQ-FIELDS", True, field_match),
        ("M-MMIO-REQ-TXNID", True, txnid_ok),
        ("M-MMIO-REQ-TMAX", (True, True, True, True), (
            single_ok,
            multi_ok,
            error_ok,
            all(flit is not None for flit in multi_txreqs),
        )),
    ))


def _ensure_rx_credit(wire: ChiWireHarness, label: str) -> bool:
    for _ in range(32):
        if wire.internal(label) > 0:
            return True
        wire.tick({})
    return False


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.scenario("S-MMIO-REQ-CONVERT")
def test_mmio_request_hold_under_entry_saturation(coupled_l2_native_dut, ut_check):
    node_id = 0x67
    wire = _prepare(
        coupled_l2_native_dut,
        node_id=node_id,
        rx_channels=("rsp", "dat"),
    )
    wire.bind_internal({
        "rsp_inflight": (
            "CoupledL2Dut_top.CoupledL2.linkMonitor."
            "LCredit2Decoupled_rxrsp.lcreditInflight"
        ),
        "dat_inflight": (
            "CoupledL2Dut_top.CoupledL2.linkMonitor."
            "LCredit2Decoupled_rxdat.lcreditInflight"
        ),
    })
    base = 0x80201000
    requests = [
        MMIORequest.read(
            source=index,
            address=base + 8 * index,
            size=3,
            user_memBackType_MM=1,
            user_memPageType_NC=1,
        )
        for index in range(16)
    ]
    accepted = [accept_mmio(wire, request) for request in requests]

    held = MMIORequest.read(
        source=16,
        address=base + 8 * 16,
        size=3,
        user_memBackType_MM=1,
        user_memPageType_NC=1,
    )
    held_writes = mmio_writes(held)
    held_fields = {
        "command": MMIO_PREFIX + "a_ready",
        "valid": MMIO_PREFIX + "a_valid",
        "txreq": f"{LINK}tx_req_flitv",
    }
    held_fields.update({
        f"{MMIO_PREFIX}a_bits_{field}": MMIO_PREFIX + f"a_bits_{field}"
        for field in (
            "opcode", "param", "size", "source", "address",
            "user_memBackType_MM", "user_memPageType_NC",
            "mask", "data", "corrupt",
        )
    })
    hold_cycles = 0
    hold_stable = True
    premature_tx = 0
    for _ in range(8):
        sample = wire.tick(held_writes, *held_fields.values())
        if sample.before[held_fields["command"]] == 0:
            hold_cycles += 1
            hold_stable &= (
                sample.before[held_fields["valid"]] == 1
                and sample.before[MMIO_PREFIX + "a_bits_address"] == held.address
                and sample.before[MMIO_PREFIX + "a_bits_source"] == held.source
            )
        premature_tx += sample.before[held_fields["txreq"]]

    txreqs = {}
    credit_ok = True
    if all(accepted):
        for _ in requests:
            flit = grant_tx_req(wire, timeout_cycles=40)
            if flit is None:
                credit_ok = False
                break
            address = bits(flit, 72, 48)
            txreqs[address] = flit
            credit_ok &= _ensure_rx_credit(wire, "rsp_inflight")
            credit_ok &= _ensure_rx_credit(wire, "dat_inflight")
            _send_mmio_read_reply(
                wire,
                flit,
                address=address,
                word=_mmio_word(address),
            )

    wire.write({f"{MMIO_PREFIX}d_ready": 1})
    response_names = (
        f"{MMIO_PREFIX}a_valid",
        f"{MMIO_PREFIX}a_ready",
        f"{MMIO_PREFIX}d_valid",
        f"{MMIO_PREFIX}d_ready",
        f"{MMIO_PREFIX}d_bits_source",
        f"{MMIO_PREFIX}d_bits_data",
    )
    responses = {}
    held_accepted = False
    for _ in range(320):
        sample = wire.tick({}, *response_names)
        if (
            sample.before[f"{MMIO_PREFIX}a_valid"]
            and sample.before[f"{MMIO_PREFIX}a_ready"]
        ):
            held_accepted = True
            wire.write({f"{MMIO_PREFIX}a_valid": 0})
        if (
            sample.before[f"{MMIO_PREFIX}d_valid"]
            and sample.before[f"{MMIO_PREFIX}d_ready"]
        ):
            responses[sample.before[f"{MMIO_PREFIX}d_bits_source"]] = (
                sample.before[f"{MMIO_PREFIX}d_bits_data"]
            )
        if held_accepted and len(responses) >= 16:
            break

    held_txreq = None
    held_response = None
    if held_accepted:
        held_txreq = grant_tx_req(wire, timeout_cycles=40)
        if held_txreq is not None:
            credit_ok &= _ensure_rx_credit(wire, "rsp_inflight")
            credit_ok &= _ensure_rx_credit(wire, "dat_inflight")
            _send_mmio_read_reply(
                wire,
                held_txreq,
                address=bits(held_txreq, 72, 48),
                word=_mmio_word(bits(held_txreq, 72, 48)),
            )
        held_response = wait_mmio_d(wire)
        if held_response is not None:
            responses[held_response[1]] = held_response[-1]

    expected_data = {
        index: _mmio_word(request.address)
        for index, request in enumerate((*requests, held))
    }
    response_data_ok = len(responses) == 17 and all(
        responses.get(index) == expected for index, expected in expected_data.items()
    )
    compare_all(ut_check, (
        ("M-MMIO-REQ-HOLD", (True, True, 0, True, True), (
            hold_cycles >= 4,
            hold_stable,
            premature_tx,
            held_accepted,
            response_data_ok and credit_ok and held_txreq is not None,
        )),
    ))
