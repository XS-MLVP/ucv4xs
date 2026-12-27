"""Reproducible constrained-random DUT scenarios.

The random generator is seeded from the same ``toffee_ut_seed`` option passed to
the native Verilator fixture.  Expected values come only from the accepted
request history and independent digest/byte mappings.
"""

from __future__ import annotations

import os
import random

import pytest

from suites.cache.l2.testbenches.coupled_l2.coverage import CoupledL2Coverage
from suites.cache.l2.testbenches.coupled_l2.env.chi_wire import LINK, bits, rx_dat_flit, rx_rsp_flit
from suites.cache.l2.testbenches.coupled_l2.env.scenario_support import (
    MMIO_PREFIX,
    accept_l1_many,
    accept_mmio,
    capture_l1_batch,
    collect_l1_d,
    compare_all,
    expected_line_words,
    grant_tx_req,
    grant_tx_rsp,
    l1_get,
    prepare_wire,
    send_channel_flit,
    send_l1_compdata,
)
from suites.cache.l2.testbenches.coupled_l2.transactions import MMIORequest


_PIPE_TMAX = 1024


def _requested_seed(pytestconfig) -> int:
    seed = pytestconfig.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    return 1 if seed is None else int(seed)


def _random_l1_address(rng: random.Random, lane: int, used: set[int]) -> int:
    """Return a 64-byte-aligned address whose bits[7:6] select the target slice."""

    for _ in range(128):
        address = 0x80000000 | (rng.randrange(1 << 18) << 8) | (lane << 6)
        if address not in used:
            used.add(address)
            return address
    raise RuntimeError("could not generate a unique randomized L1 address")


def _mmio_req_fields(flit: int) -> tuple[int, int, int, int, int]:
    return (
        bits(flit, 72, 48),
        bits(flit, 69, 3),
        bits(flit, 62, 7),
        bits(flit, 26, 12),
        bits(flit, 15, 11),
    )


def _send_mmio_read_reply(
    wire,
    tx_flit: int,
    *,
    address: int,
    word: int,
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
    segment = ((address % 64) // 32) * 2
    send_channel_flit(wire, "dat", rx_dat_flit(
        txn_id=txn_id,
        opcode=4,
        src_id=2,
        tgt_id=requester,
        home_nid=2,
        resp=2,
        db_id=0,
        data_id=segment,
        be=0xFFFFFFFF,
        data=word << (64 * word_offset),
    ))


def _wait_mmio_d_under_random_backpressure(
    wire,
    *,
    hold_cycles: int,
    timeout_cycles: int = 160,
):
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
    held_count = 0
    hold_stable = True
    consumed_before_ready = 0
    released = False

    for _ in range(timeout_cycles):
        sample = wire.tick({}, *names)
        before = sample.before
        if held_payload is not None and not before[valid]:
            hold_stable = False
        if before[valid]:
            payload = tuple(before[name] for name in payload_names)
            if before[ready]:
                if released:
                    return (
                        payload,
                        held_payload,
                        held_count,
                        hold_stable,
                        consumed_before_ready,
                    )
                consumed_before_ready += 1
            else:
                if held_payload is None:
                    held_payload = payload
                else:
                    hold_stable &= payload == held_payload
                held_count += 1
                if held_count >= hold_cycles:
                    wire.write({ready: 1})
                    released = True
        elif released:
            hold_stable = False

    return None, held_payload, held_count, hold_stable, consumed_before_ready


@pytest.mark.parametrize("coupled_l2_native_dut", ["parent_reset"], indirect=True)
@pytest.mark.random
@pytest.mark.scenario("S-L1A-CONCURRENT")
@pytest.mark.scenario("S-L1A-MULTI-SOURCE")
@pytest.mark.scenario("S-MISS-DIFF-LINE")
@pytest.mark.scenario("S-PIPE-CONCURRENT")
def test_random_l1_concurrent_distinct_misses(
    coupled_l2_native_dut,
    pytestconfig,
    record_property,
    ut_check,
):
    seed = _requested_seed(pytestconfig)
    rng = random.Random(seed)
    per_lane_count = [rng.randrange(2, 4) for _ in range(4)]
    source_values = iter(rng.sample(range(0x10, 0x70), sum(per_lane_count)))
    used_addresses: set[int] = set()
    lane_requests = []
    for lane, count in enumerate(per_lane_count):
        lane_requests.append([
            l1_get(
                lane=lane,
                source=next(source_values),
                address=_random_l1_address(rng, lane, used_addresses),
            )
            for _ in range(count)
        ])

    requests = []
    for slot in range(max(per_lane_count)):
        for lane, lane_items in enumerate(lane_requests):
            if slot < len(lane_items):
                requests.append(lane_items[slot])

    model = {
        request.address: expected_line_words(request.address)
        for request in requests
    }
    identities = {
        (request.lane, request.source): request.address
        for request in requests
    }
    record_property("random_seed", seed)
    record_property(
        "random_requests",
        ",".join(
            f"{request.lane}:{request.source:02x}:{request.address:x}"
            for request in requests
        ),
    )

    wire = prepare_wire(coupled_l2_native_dut, node_id=0x71)
    accepted, acceptance = accept_l1_many(
        wire,
        requests,
        timeout_cycles=500,
    )

    txreqs = [
        grant_tx_req(wire, timeout_cycles=100)
        for _ in requests
    ]
    req_edge = wire.cycle - 1
    txreq_by_address = {}
    txreq_addresses = []
    for flit in txreqs:
        if flit is None:
            continue
        txreq_addresses.append(bits(flit, 72, 48))
        txreq_by_address.setdefault(txreq_addresses[-1], flit)

    response_order = list(requests)
    rng.shuffle(response_order)
    for request in response_order:
        flit = txreq_by_address.get(request.address)
        if flit is not None:
            send_l1_compdata(wire, flit, model[request.address])

    counts = dict.fromkeys(identities, 0)
    responses = {identity: [] for identity in identities}
    extras = []
    held = {}
    hold_stable = True
    side_effects = set()
    side_names = (
        "io_l2_hint_0_valid",
        "io_l2_hint_1_valid",
        "io_error_valid",
    )
    d_names = []
    for lane in range(4):
        prefix = f"auto_in_{lane}_d_"
        d_names.extend((
            prefix + "valid",
            prefix + "ready",
            prefix + "bits_opcode",
            prefix + "bits_param",
            prefix + "bits_source",
            prefix + "bits_sink",
            prefix + "bits_denied",
            prefix + "bits_corrupt",
            prefix + "bits_data",
        ))
    sample_names = tuple(d_names) + side_names

    initial_stall = rng.randrange(2, 8)
    ready_period = rng.randrange(2, 6)
    ready_phase = rng.randrange(2 * ready_period)
    cycles_used = 0
    consecutive_no_progress = 0
    longest_no_progress = 0

    for cycle in range(_PIPE_TMAX):
        cycles_used = cycle + 1
        if cycle < initial_stall:
            ready = {lane: 0 for lane in range(4)}
        else:
            ready = {
                lane: int(
                    (
                        cycle - initial_stall + ready_phase + lane
                    ) % (2 * ready_period) < ready_period
                )
                for lane in range(4)
            }
        sample = wire.tick(
            {f"auto_in_{lane}_d_ready": ready[lane] for lane in range(4)},
            *sample_names,
        )
        handshake = False
        for lane in range(4):
            prefix = f"auto_in_{lane}_d_"
            valid = sample.before[prefix + "valid"]
            d_ready = sample.before[prefix + "ready"]
            payload = (
                sample.before[prefix + "bits_opcode"],
                sample.before[prefix + "bits_param"],
                sample.before[prefix + "bits_source"],
                sample.before[prefix + "bits_sink"],
                sample.before[prefix + "bits_denied"],
                sample.before[prefix + "bits_corrupt"],
                sample.before[prefix + "bits_data"],
            )
            if valid and d_ready:
                handshake = True
                prior = held.pop(lane, None)
                if prior is not None:
                    hold_stable &= prior == payload
                identity = (lane, payload[2])
                if (
                    identity in identities
                    and counts[identity] < 2
                ):
                    responses[identity].append(payload)
                    counts[identity] += 1
                else:
                    extras.append((cycle, lane, payload))
            elif valid and not d_ready:
                if lane in held:
                    hold_stable &= held[lane] == payload
                else:
                    held[lane] = payload
        for name in side_names:
            if sample.before[name]:
                side_effects.add(name)

        unresolved = sum(2 - count for count in counts.values())
        if unresolved == 0:
            break
        if any(ready.values()):
            consecutive_no_progress = (
                0 if handshake else consecutive_no_progress + 1
            )
            longest_no_progress = max(
                longest_no_progress,
                consecutive_no_progress,
            )
        else:
            consecutive_no_progress = 0

    for _ in range(4):
        sample = wire.tick(
            {f"auto_in_{lane}_d_ready": 1 for lane in range(4)},
            *sample_names,
        )
        for lane in range(4):
            prefix = f"auto_in_{lane}_d_"
            if sample.before[prefix + "valid"] and sample.before[prefix + "ready"]:
                extras.append((
                    cycles_used,
                    lane,
                    sample.before[prefix + "bits_source"],
                ))

    ledger_edge = wire.cycle - 1  # Last sampled D drain edge.
    compacks = tuple(
        grant_tx_rsp(wire, timeout_cycles=80)
        for _ in txreq_by_address
    )
    hint_observations = tuple(
        sorted(name for name in side_effects if name.startswith("io_l2_hint_"))
    )
    error_observations = tuple(
        sorted(name for name in side_effects if not name.startswith("io_l2_hint_"))
    )
    record_property("random_hint_observations", ",".join(hint_observations))
    record_property(
        "random_error_observations",
        ",".join(error_observations),
    )
    unresolved = sum(2 - count for count in counts.values())
    completed_identities = {
        identity for identity, count in counts.items() if count == 2
    }
    payload_ok = all(
        len(responses[identity]) == 2
        and tuple(item[-1] for item in responses[identity])
        == model[address]
        and all(
            item[2] == identity[1]
            and item[4] == 0
            and item[5] == 0
            for item in responses[identity]
        )
        for identity, address in identities.items()
    )
    concurrent_ok = (
        len(accepted) == len(requests)
        and acceptance["stable"]
        and {lane for (lane, _source) in completed_identities}
        == {0, 1, 2, 3}
    )
    tmax_ok = (
        unresolved == 0
        and all(compack is not None for compack in compacks)
        and cycles_used <= _PIPE_TMAX
    )
    ledger_ok = (
        concurrent_ok
        and len(completed_identities) == len(identities)
        and payload_ok
        and not extras
    )

    compare_all(ut_check, (
        ("M-L1A-CONC-EACH", True, concurrent_ok),
        ("M-L1A-CONC-CROSSTALK", ((), ()), (
            tuple(extras),
            error_observations,
        )),
        ("M-L1A-MULTI-COUNT", True, all(
            counts[identity] == 2 for identity in identities
        )),
        ("M-L1A-MULTI-IDENT", (
            set(identities),
            set(identities),
        ), (
            completed_identities,
            {identity for identity in counts if counts[identity] == 2},
        )),
        ("M-MISS-DIFF-TXREQ", tuple(sorted(model)), tuple(sorted(txreq_addresses))),
        ("M-MISS-DIFF-MATCH", True, payload_ok),
        ("M-MISS-DIFF-TMAX", True, tmax_ok),
        ("M-PIPE-DRAIN", 0, unresolved),
        ("M-PIPE-LEDGER", True, ledger_ok),
        ("M-PIPE-SIDE", (), error_observations),
        ("M-PIPE-STARVE", True, (
            unresolved == 0 and longest_no_progress <= 256
        )),
        ("M-PIPE-TMAX", (True, True), (unresolved == 0, tmax_ok)),
    ))
    coverage = CoupledL2Coverage()
    tap = "auto_in_[0..3]_d_{valid,ready,bits_source,bits_data} and accepted A identities"
    if ledger_ok and unresolved == 0 and len(accepted) == len(requests):
        coverage.sample_matrix("M-PIPE-LEDGER", cycle=ledger_edge, tap=tap)
        coverage.sample_matrix("M-L1A-CONC-IDENTITY", cycle=ledger_edge, tap=tap)
        coverage.sample_matrix("M-L1A-MULTI-COUNT", cycle=ledger_edge, tap=tap)
        if response_order != requests:
            coverage.sample_matrix("M-MISS-DIFF-ROUTE", cycle=ledger_edge, tap=tap)
    if sorted(txreq_addresses) == sorted(model):
        coverage.sample_matrix("M-MISS-DIFF-REQ", cycle=req_edge, tap=f"{LINK}tx_req_flitv and {LINK}tx_req_flit[119:72]")


@pytest.mark.parametrize("coupled_l2_native_dut", ["parent_reset"], indirect=True)
@pytest.mark.random
@pytest.mark.scenario("S-L1READ-HIT")
@pytest.mark.scenario("S-L1READ-BACKPRESSURE")
@pytest.mark.scenario("S-DATA-REFILL")
def test_random_read_hit_backpressure_and_refill(
    coupled_l2_native_dut,
    pytestconfig,
    record_property,
    ut_check,
):
    seed = _requested_seed(pytestconfig)
    rng = random.Random(seed)
    lane = rng.randrange(4)
    address = _random_l1_address(rng, lane, set())
    words = expected_line_words(address)
    prefill_source, hit_source = rng.sample(range(0x20, 0x70), 2)
    hold_target = rng.randrange(2, 9)
    model = {address: words}
    record_property("random_seed", seed)
    record_property("random_lane", lane)
    record_property("random_address", f"{address:x}")
    record_property("random_prefill_source", f"{prefill_source:02x}")
    record_property("random_hit_source", f"{hit_source:02x}")
    record_property("random_hold_cycles", hold_target)
    record_property(
        "random_refill_words",
        f"{words[0]:064x}:{words[1]:064x}",
    )

    wire = prepare_wire(
        coupled_l2_native_dut,
        node_id=0x72,
        rx_channels=("dat",),
    )
    prefill = capture_l1_batch(
        wire,
        [l1_get(lane=lane, source=prefill_source, address=address)],
        model,
        miss_addresses=(address,),
    )
    prefill_responses = prefill["d_trace"]["responses"][(lane, prefill_source)]
    prefill_words = tuple(item[-1] for item in prefill_responses)

    wire.write({
        f"auto_in_{lane}_a_valid": 0,
        f"auto_in_{lane}_d_ready": 0,
        f"auto_in_{lane}_b_ready": 1,
        f"auto_in_{lane}_c_valid": 0,
        f"auto_in_{lane}_e_valid": 0,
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
        "txreq": f"CoupledL2Dut_top.CoupledL2.slices_{lane}.io_out_tx_req_valid",
    })
    accepted, acceptance = accept_l1_many(
        wire,
        [l1_get(lane=lane, source=hit_source, address=address)],
    )

    names = (
        f"auto_in_{lane}_d_valid",
        f"auto_in_{lane}_d_ready",
        f"auto_in_{lane}_d_bits_opcode",
        f"auto_in_{lane}_d_bits_param",
        f"auto_in_{lane}_d_bits_source",
        f"auto_in_{lane}_d_bits_sink",
        f"auto_in_{lane}_d_bits_denied",
        f"auto_in_{lane}_d_bits_corrupt",
        f"auto_in_{lane}_d_bits_echo_isKeyword",
        f"auto_in_{lane}_d_bits_data",
        f"auto_in_{lane}_b_valid",
        "io_l2_hint_0_valid",
        "io_l2_hint_1_valid",
        "io_error_valid",
        "io_l2Miss",
        f"{LINK}tx_req_flitv",
        f"{LINK}tx_rsp_flitv",
    )
    payload_names = names[2:10]
    resume_edges = []
    stalled_payload = None
    held_cycles = 0
    hold_stable = True
    consumed_before_ready = 0
    handshakes = []
    extras = []
    side_effect_names = set()
    side_effect_fields = (
        f"auto_in_{lane}_b_valid",
        "io_error_valid",
        "io_l2Miss",
        f"{LINK}tx_req_flitv",
        f"{LINK}tx_rsp_flitv",
        "internal:txreq",
    )

    for _ in range(160):
        sample = wire.tick({}, *names, internal_names=("txreq",))
        before = sample.before
        if before[names[0]]:
            payload = tuple(before[name] for name in payload_names)
            if before[names[1]]:
                if len(handshakes) < 2:
                    handshakes.append(payload)
                    resume_edges.append(wire.cycle - 1)
                else:
                    extras.append(payload)
                if held_cycles < hold_target:
                    consumed_before_ready += 1
            else:
                if stalled_payload is None:
                    stalled_payload = payload
                else:
                    hold_stable &= payload == stalled_payload
                held_cycles += 1
                if held_cycles >= hold_target:
                    wire.write({f"auto_in_{lane}_d_ready": 1})
        elif held_cycles and not handshakes:
            hold_stable = False

        side_effect_names.update(
            name for name in side_effect_fields if before[name]
        )
        if len(handshakes) == 2 and held_cycles >= hold_target:
            for _ in range(2):
                tail = wire.tick({}, *names, internal_names=("txreq",))
                if tail.before[names[0]] and tail.before[names[1]]:
                    extras.append(tuple(
                        tail.before[name] for name in payload_names
                    ))
                side_effect_names.update(
                    name for name in side_effect_fields
                    if tail.before[name]
                )
            break

    actual_data = tuple(item[-1] for item in handshakes)
    actual_sources = tuple(item[2] for item in handshakes)
    actual_clean = tuple((item[4], item[5]) for item in handshakes)
    resumed_payload_ok = (
        len(handshakes) == 2
        and stalled_payload is not None
        and handshakes[0] == stalled_payload
        and not extras
    )
    resume_ok = resumed_payload_ok and len(accepted) == 1

    compare_all(ut_check, (
        ("M-DATA-REFILL-2BEAT", words, prefill_words),
        ("M-L1READ-BP-HOLD", (True, True, 0), (
            held_cycles >= hold_target,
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
    coverage = CoupledL2Coverage()
    tap = f"auto_in_{lane}_d_valid, d_ready and d_bits including source, echo_isKeyword and data"
    if resume_ok and len(resume_edges) == 2:
        coverage.sample_matrix("M-L1READ-BP-RESUME", cycle=resume_edges[0], tap=tap)
        if hold_stable and held_cycles >= hold_target and consumed_before_ready == 0:
            coverage.sample_matrix("M-L1READ-BP-HOLD", cycle=resume_edges[0], tap=tap)
        coverage.sample_matrix("M-L1READ-DATA", cycle=resume_edges[-1], tap=tap)
        coverage.sample_matrix("M-L1READ-IDENTITY", cycle=resume_edges[-1], tap=tap)
        if actual_data == prefill_words == words and not side_effect_names:
            coverage.sample_matrix("M-DATA-REFILL-READBACK", cycle=resume_edges[-1], tap=tap)


@pytest.mark.parametrize("coupled_l2_native_dut", ["parent_reset"], indirect=True)
@pytest.mark.random
@pytest.mark.scenario("S-MISS-SAME-LINE")
def test_random_same_line_miss_merge(
    coupled_l2_native_dut,
    pytestconfig,
    record_property,
    ut_check,
):
    seed = _requested_seed(pytestconfig)
    rng = random.Random(seed)
    lane = rng.randrange(4)
    address = _random_l1_address(rng, lane, set())
    words = expected_line_words(address)
    model = {address: words}
    sources = rng.sample(range(0x20, 0x70), rng.randrange(2, 5))
    requests = [
        l1_get(lane=lane, source=source, address=address)
        for source in sources
    ]
    record_property("random_seed", seed)
    record_property("random_lane", lane)
    record_property("random_address", f"{address:x}")
    record_property(
        "random_sources",
        ",".join(f"{source:02x}" for source in sources),
    )

    wire = prepare_wire(coupled_l2_native_dut, node_id=0x73)
    accepted, acceptance = accept_l1_many(wire, requests, timeout_cycles=240)
    tx_flit = grant_tx_req(wire, timeout_cycles=60)
    extra_txreq = grant_tx_req(wire, timeout_cycles=24)
    if tx_flit is not None:
        send_l1_compdata(wire, tx_flit, words)
    d_trace = collect_l1_d(
        wire,
        {(lane, source): 2 for source in sources},
        timeout_cycles=360,
    )
    merge_edge = wire.cycle - 1  # collect_l1_d includes the post-response quiet window.
    compack = grant_tx_rsp(wire, timeout_cycles=60)
    extra_compack = grant_tx_rsp(wire, timeout_cycles=24)

    counts = d_trace["counts"]
    responded_sources = {
        identity[1]
        for identity, payloads in d_trace["responses"].items()
        if len(payloads) == 2
    }
    accepted_sources = {
        requests[index].source for index in accepted
    }
    payload_ok = all(
        tuple(item[-1] for item in d_trace["responses"][(lane, source)])
        == words
        for source in sources
    )
    compare_all(ut_check, (
        ("M-MISS-MERGE-COUNT", (1, 0, True), (
            0 if tx_flit is None else 1,
            int(extra_txreq is not None),
            (
                tx_flit is not None
                and compack is not None
                and extra_compack is None
                and not d_trace["extras"]
                and all(counts[(lane, source)] == 2 for source in sources)
            ),
        )),
        ("M-MISS-MERGE-IDENT", (set(sources), set(sources), True), (
            accepted_sources,
            responded_sources,
            payload_ok and acceptance["stable"],
        )),
    ))
    if accepted_sources == responded_sources == set(sources) and not d_trace["extras"]:
        coverage = CoupledL2Coverage()
        tap = f"auto_in_{lane}_d_valid, d_ready, d_bits_source and d_bits_data per accepted source"
        coverage.sample_matrix("M-MISS-MERGE-COUNT", cycle=merge_edge, tap=tap)
        coverage.sample_matrix("M-MISS-MERGE-IDENTITY", cycle=merge_edge, tap=tap)


@pytest.mark.parametrize("coupled_l2_native_dut", ["parent_reset"], indirect=True)
@pytest.mark.random
@pytest.mark.scenario("S-MMIO-REQ-CONVERT")
@pytest.mark.scenario("S-MMIO-REQ-MULTI")
@pytest.mark.scenario("S-MMIO-RESP-NORMAL")
def test_random_mmio_requests_responses_and_backpressure(
    coupled_l2_native_dut,
    pytestconfig,
    record_property,
    ut_check,
):
    seed = _requested_seed(pytestconfig)
    rng = random.Random(seed)
    node_id = 0x74
    request_count = rng.randrange(4, 7)
    sources = rng.sample(range(1, 32), request_count)
    used_addresses: set[int] = set()
    requests = []
    words = {}
    for source in sources:
        while True:
            address = 0x80200000 + rng.randrange(128) * 8
            if address not in used_addresses:
                used_addresses.add(address)
                break
        words[source] = rng.getrandbits(64)
        requests.append(MMIORequest.read(
            source=source,
            address=address,
            size=3,
            user_memBackType_MM=1,
            user_memPageType_NC=1,
        ))
    rng.shuffle(requests)
    hold_targets = {
        request.source: rng.randrange(1, 7)
        for request in requests
    }
    record_property("random_seed", seed)
    record_property(
        "random_mmio_requests",
        ",".join(
            f"{request.source:02x}:{request.address:x}:{words[request.source]:016x}:"
            f"{hold_targets[request.source]}"
            for request in requests
        ),
    )

    wire = prepare_wire(
        coupled_l2_native_dut,
        node_id=node_id,
        rx_channels=("rsp", "dat"),
    )
    records = []
    for request in requests:
        accepted = accept_mmio(
            wire,
            request,
            timeout_cycles=80,
            d_ready=0,
        )
        tx_flit = grant_tx_req(wire, timeout_cycles=80)
        response = None
        held_payload = None
        held_count = 0
        hold_stable = True
        consumed_before_ready = 0
        if tx_flit is not None:
            _send_mmio_read_reply(
                wire,
                tx_flit,
                address=request.address,
                word=words[request.source],
            )
            (
                response,
                held_payload,
                held_count,
                hold_stable,
                consumed_before_ready,
            ) = _wait_mmio_d_under_random_backpressure(
                wire,
                hold_cycles=hold_targets[request.source],
            )
        records.append({
            "response_edge": wire.cycle - 1 if response is not None else None,
            "request": request,
            "accepted": accepted,
            "tx_flit": tx_flit,
            "response": response,
            "held_payload": held_payload,
            "held_count": held_count,
            "hold_stable": hold_stable,
            "consumed_before_ready": consumed_before_ready,
        })

    wire.write({f"{MMIO_PREFIX}d_ready": 1})
    extra_d = []
    extra_names = (
        f"{MMIO_PREFIX}d_valid",
        f"{MMIO_PREFIX}d_ready",
        f"{MMIO_PREFIX}d_bits_source",
        f"{MMIO_PREFIX}d_bits_data",
    )
    for _ in range(2):
        sample = wire.tick({}, *extra_names)
        if sample.before[extra_names[0]] and sample.before[extra_names[1]]:
            extra_d.append((sample.before[extra_names[2]], sample.before[extra_names[3]]))
    d_drain_edge = wire.cycle - 1
    extra_txreq = grant_tx_req(wire, timeout_cycles=24)

    tx_fields_by_address = {}
    tx_field_records = []
    for record in records:
        request = record["request"]
        flit = record["tx_flit"]
        if flit is not None:
            fields = _mmio_req_fields(flit)
            tx_field_records.append((request, fields))
            tx_fields_by_address.setdefault(fields[0], fields)

    field_match = (
        len(tx_field_records) == request_count
        and all(
            fields[0] == request.address
            and fields[1] == 3
            and fields[2] == 4
            and fields[4] == node_id
            for request, fields in tx_field_records
        )
    )
    txnid_ok = (
        len(tx_field_records) == request_count
        and all((fields[3] & 0xF00) == 0x800 for _, fields in tx_field_records)
    )
    response_contract_ok = True
    hold_contract_ok = True
    response_sources = set()
    observed_data = {}
    for record in records:
        request = record["request"]
        payload = record["response"]
        if payload is None:
            response_contract_ok = False
            hold_contract_ok = False
            continue
        opcode, _param, size, source, _sink, denied, corrupt, data = payload
        response_sources.add(source)
        observed_data[source] = data
        response_contract_ok &= (
            opcode == 1
            and size == 3
            and source == request.source
            and denied == 0
            and corrupt == 0
            and data == words[request.source]
        )
        hold_contract_ok &= (
            record["held_payload"] == payload
            and record["held_count"] >= hold_targets[request.source]
            and record["hold_stable"]
            and record["consumed_before_ready"] == 0
        )

    all_accepted = all(record["accepted"] for record in records)
    all_txreqs = all(record["tx_flit"] is not None for record in records)
    tmax_ok = (
        all_accepted
        and all_txreqs
        and response_contract_ok
        and len(response_sources) == request_count
        and extra_txreq is None
        and not extra_d
    )
    compare_all(ut_check, (
        ("M-MMIO-REQ-ONE", True, all_accepted and all_txreqs),
        ("M-MMIO-REQ-FIELDS", True, field_match),
        ("M-MMIO-REQ-TXNID", True, txnid_ok),
        ("M-MMIO-REQ-TMAX", True, tmax_ok),
        ("M-MMIO-REQ-MULTI", True, (
            all_accepted
            and len(tx_fields_by_address) == request_count
            and set(tx_fields_by_address) == used_addresses
            and response_sources == set(sources)
        )),
        ("M-MMIO-RESP-ONE", (request_count, 0), (
            sum(record["response"] is not None for record in records),
            len(extra_d),
        )),
        ("M-MMIO-RESP-SOURCE", set(sources), response_sources),
        ("M-MMIO-RESP-DATA", words, observed_data),
        ("M-MMIO-RESP-HOLD", (True, 0), (
            hold_contract_ok,
            sum(record["consumed_before_ready"] for record in records),
        )),
    ))
    if tmax_ok and records:
        coverage = CoupledL2Coverage()
        tap = f"{MMIO_PREFIX}d_valid, d_ready, d_bits_source and d_bits_data"
        coverage.sample_matrix("M-MMIO-RESP-COUNT", cycle=d_drain_edge, tap=tap)
        for record in records:
            edge = record["response_edge"]
            if edge is not None and record["held_count"] > 0 and record["hold_stable"]:
                coverage.sample_matrix("M-MMIO-RESP-BP", cycle=edge, tap=tap)
                coverage.sample_matrix("M-MMIO-RESP-DATA", cycle=edge, tap=tap)
