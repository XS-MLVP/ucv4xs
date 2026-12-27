"""Concurrent L1/CHI pipeline completion with bounded D-channel backpressure."""

from __future__ import annotations

import pytest

from suites.cache.l2.testbenches.coupled_l2.env.scenario_support import (
    accept_l1_many,
    compare_all,
    expected_line_words,
    grant_tx_req,
    grant_tx_rsp,
    l1_get,
    prepare_wire,
    send_l1_compdata,
)


_PIPE_TMAX = 1024


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.scenario("S-PIPE-CONCURRENT")
def test_concurrent_pipeline_completion_under_backpressure(coupled_l2_native_dut, ut_check):
    """Accept eight requests across all lanes, backpressure D, then drain."""

    wire = prepare_wire(coupled_l2_native_dut, node_id=0x77)
    requests = []
    for slot in range(2):
        for lane in range(4):
            address = 0x80040000 + slot * 0x10000 + lane * 0x40
            requests.append(l1_get(
                lane=lane,
                source=0x80 + slot * 4 + lane,
                address=address,
            ))
    model = {
        request.address: expected_line_words(request.address)
        for request in requests
    }
    accepted, acceptance = accept_l1_many(wire, requests)

    txreq_by_address = {}
    for _ in requests:
        flit = grant_tx_req(wire, timeout_cycles=80)
        if flit is None:
            continue
        address = (flit >> 72) & ((1 << 48) - 1)
        txreq_by_address[address] = flit
    for request in reversed(requests):
        flit = txreq_by_address.get(request.address)
        if flit is not None:
            send_l1_compdata(wire, flit, model[request.address])

    identities = {(request.lane, request.source): request.address
                  for request in requests}
    counts = dict.fromkeys(identities, 0)
    responses = {identity: [] for identity in identities}
    extras = []
    held = {}
    hold_stable = True
    side_effects = set()
    consecutive_no_progress = 0
    longest_no_progress = 0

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
    side_names = (
        "io_l2_hint_0_valid",
        "io_l2_hint_1_valid",
        "io_error_valid",
    )
    sample_names = tuple(d_names) + side_names

    cycles_used = 0
    for cycle in range(_PIPE_TMAX):
        cycles_used = cycle + 1
        if cycle < 8:
            ready = {lane: 0 for lane in range(4)}
        else:
            ready = {
                lane: int((cycle // 2 + lane) % 2 == 0)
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
                identity = (lane, payload[2])
                if identity in identities and counts[identity] < 2:
                    responses[identity].append(payload)
                    counts[identity] += 1
                else:
                    extras.append((cycle, lane, payload))
                held.pop(lane, None)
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
            consecutive_no_progress = 0 if handshake else consecutive_no_progress + 1
            longest_no_progress = max(longest_no_progress, consecutive_no_progress)
        else:
            consecutive_no_progress = 0

    unresolved = sum(2 - count for count in counts.values())
    for _ in range(4):
        sample = wire.tick(
            {f"auto_in_{lane}_d_ready": 1 for lane in range(4)},
            *sample_names,
        )
        for lane in range(4):
            prefix = f"auto_in_{lane}_d_"
            if sample.before[prefix + "valid"] and sample.before[prefix + "ready"]:
                payload = (
                    sample.before[prefix + "bits_opcode"],
                    sample.before[prefix + "bits_param"],
                    sample.before[prefix + "bits_source"],
                    sample.before[prefix + "bits_sink"],
                    sample.before[prefix + "bits_denied"],
                    sample.before[prefix + "bits_corrupt"],
                    sample.before[prefix + "bits_data"],
                )
                extras.append((cycles_used, lane, payload))

    compacks = tuple(
        grant_tx_rsp(wire, timeout_cycles=60)
        for _ in txreq_by_address
    )
    completed_sources = {
        identity[1] for identity, count in counts.items() if count == 2
    }
    payload_ok = all(
        tuple(item[-1] for item in responses[identity])
        == model[address]
        and all(item[4] == 0 and item[5] == 0 for item in responses[identity])
        for identity, address in identities.items()
    )
    ledger_ok = (
        len(accepted) == len(requests)
        and completed_sources == {request.source for request in requests}
        and set(counts.values()) == {2}
        and not extras
        and payload_ok
    )
    tmax_ok = (
        unresolved == 0
        and all(compack is not None for compack in compacks)
        and cycles_used <= _PIPE_TMAX
    )
    compare_all(ut_check, (
        ("M-PIPE-DRAIN", 0, unresolved),
        ("M-PIPE-LEDGER", True, ledger_ok),
        ("M-PIPE-SIDE", (), tuple(sorted(side_effects))),
        ("M-PIPE-STARVE", True, unresolved == 0 and longest_no_progress <= 64),
        ("M-PIPE-TMAX", (True, True), (
            unresolved == 0,
            tmax_ok,
        )),
    ))
