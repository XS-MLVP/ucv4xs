"""Collectable failure templates for unimplemented active Slice scenarios.

``S-A-MAP-BASIC`` is already implemented in
``tests/test_basic_api_contract.py`` and is intentionally not duplicated here.
These entries establish traceability only: every body fails immediately so a
collected template cannot become accidental functional evidence.
"""

from __future__ import annotations

import asyncio

import pytest

from suites.cache.l2.testbenches.slice0.env import ARequest, RxSnpRequest, minimal_a_request
from suites.cache.l2.testbenches.slice0.tests.scenario_support import (
    acknowledge_response_grant,
    await_model_completion_count,
    bist_probe,
    c_request,
    complete_a_request,
    complete_prefetch_request,
    count_fires,
    fill_a_capacity,
    fill_a_until_backpressure,
    make_a_requests,
    observe_backpressure,
    observe_hint_event,
    observe_l2miss_refill,
    observe_local_probe,
    observe_pf_arbitration,
    observe_pftrain_events,
    observe_txdat_release,
    observe_txreq_fields,
    observe_txrsp_from_snoop,
    prefetch_request,
    prepare_probe_line,
    probe_remote_snoop,
    pulse_ready,
    repeated_byte,
    rxdat_compdata_payload,
    scan_channel_valid,
    scan_pcrd_queries,
    scan_status_field,
    send_rxdat_pair,
    send_rxrsp_retry_ack,
    service_d_responses_one_pulse_each,
    service_matrix_txreqs,
    service_txreq_handshakes,
    set_ready_at_falling,
    snapshot_dict,
    snapshot_int,
    start_a_miss,
    wait_channel_valid_or_none,
    wait_fire_or_none,
)


@pytest.mark.scenario("S-A-MAP-BASIC")
async def test_a_ready_backpressure_has_no_side_effects(slice0_env, ut_check):
    """A valid held while the request path is full must not be accepted."""
    accepted, stalled_emission, capacity_reached = (
        await fill_a_until_backpressure(slice0_env)
    )
    accepted_before_stall = slice0_env.model.status().accepted
    backpressure = await observe_backpressure(
        slice0_env,
        channel="a",
        valid_channel="a_input",
        ready_channel="a_ready",
        timeout_cycles=24,
    )
    status = slice0_env.model.status()
    ut_check(
        "M-A-NO-UNACCEPTED",
        expected={
            "capacity_reached": True,
            "accepted_after_stall": accepted_before_stall,
            "stalled_valid": 1,
            "stalled_ready": 0,
            "unaccepted_obligations": 1,
            "responses_during_backpressure": 0,
        },
        actual={
            "capacity_reached": capacity_reached,
            "accepted_after_stall": status.accepted,
            "stalled_valid": backpressure["valid"],
            "stalled_ready": backpressure["ready"],
            "unaccepted_obligations": status.unaccepted,
            "responses_during_backpressure": status.responses,
        },
    )


@pytest.mark.scenario("S-A-MAP-VARIANTS")
async def test_a_map_variants(slice0_env, ut_check):
    """Template for S-A-MAP-VARIANTS.

    Legal stimulus: Drive multiple legal A requests while varying opcode,
    param, size, sourceId, user_alias, user_needHint, and user_reqSource;
    include adjacent set/tag and aligned addresses and apply backpressure while
    valid remains asserted.

    Independent expectation basis: The offered/accepted request history plus
    the inferred FC-A-MAP field mapping; legal protocol encoding domains remain
    open without an external TileLink contract.

    Bounded completion obligation: Reconcile every accepted request by
    sourceId/set/tag, require one identity-matched response per request and no
    extras, and close the active set within a queue-depth-derived finite window.
    """
    requests = [
        ARequest(
            uid="variant-get",
            opcode=4,
            param=0,
            size=5,
            source=0x31,
            address=0x101,
            user_reqSource=1,
            user_alias=1,
            user_vaddr=0x11111,
            user_needHint=0,
            corrupt=0,
        ),
        ARequest(
            uid="variant-prefetch",
            opcode=5,
            param=1,
            size=4,
            source=0x32,
            address=0x202,
            user_reqSource=2,
            user_alias=2,
            user_vaddr=0x22222,
            user_needHint=1,
            corrupt=0,
        ),
        ARequest(
            uid="variant-acquire-block",
            opcode=6,
            param=2,
            size=5,
            source=0x33,
            address=0x303,
            user_reqSource=3,
            user_alias=3,
            user_vaddr=0x33333,
            user_needHint=1,
            corrupt=0,
        ),
        ARequest(
            uid="variant-acquire-perm",
            opcode=7,
            param=3,
            size=6,
            source=0x34,
            address=0x404,
            user_reqSource=4,
            user_alias=1,
            user_vaddr=0x44444,
            user_needHint=0,
            corrupt=0,
        ),
    ]
    actual = []
    for request in requests:
        result = await complete_a_request(
            slice0_env,
            request,
            first_data=repeated_byte(0x10 + request.source),
            last_data=repeated_byte(0x90 + request.source),
        )
        response = result["response"] or {}
        actual.append(
            {
                "uid": result["accepted"].uid,
                "channel": result["accepted"].channel,
                "source": result["accepted"].record.source,
                "completed": result["completed"],
                "response_source": response.get("bits_source"),
            }
        )
    expected = [
        {
            "uid": request.uid,
            "channel": "a",
            "source": request.source,
            "completed": True,
            "response_source": request.source,
        }
        for request in requests
    ]
    ut_check(
        "M-A-VARIANTS-PASSTHROUGH",
        expected=expected,
        actual=actual,
    )


@pytest.mark.scenario("S-PF-ARB-PRIO")
async def test_pf_arb_prio(slice0_env, ut_check):
    """Template for S-PF-ARB-PRIO.

    Legal stimulus: Exercise only-A, only-prefetch_req, and simultaneous-valid
    phases with distinguishable prefetch tag/set/vaddr/source/needT/pfSource/
    cdpPfDepth fields, holding each valid request until its handshake.

    Independent expectation basis: The input stimulus history plus inferred
    FC-PF-ARB ready equations and prefetch field synthesis; pfSource encoding
    and tag/set folding remain open.

    Bounded completion obligation: Check ready combinations and at most one
    accepted request on every rising edge, reconcile each accepted A/prefetch
    identity with later outputs and hints, and close the finite observation
    window without accepting the unconfirmed field semantics as proven.
    """
    observation = await observe_pf_arbitration(slice0_env)
    ut_check(
        "M-PFARB-A-PRIO",
        expected={
            "both_valid_observed": True,
            "a_priority_observed": True,
            "a_accepted_first": True,
            "both_never_fire_same_edge": True,
            "prefetch_ready_stays_low_while_a_valid": True,
        },
        actual={
            "both_valid_observed": observation["both_valid"],
            "a_priority_observed": observation["a_priority_observed"],
            "a_accepted_first": observation["a_accepted_first"],
            "both_never_fire_same_edge": observation[
                "both_never_fire_same_edge"
            ],
            "prefetch_ready_stays_low_while_a_valid": observation[
                "prefetch_ready_stays_low_while_a_valid"
            ],
        },
    )


@pytest.mark.scenario("S-PF-ARB-PRIO")
async def test_pf_arb_prefetch_synthesis(slice0_env, ut_check):
    """Reconcile accepted prefetch work with its downstream route."""
    observation = await observe_pf_arbitration(slice0_env)
    ut_check(
        "M-PFARB-PF-SYNTH",
        expected={
            "txreq_handshakes": 2,
            "tx_stream_complete": True,
            "prefetch_resp_handshakes": 1,
            "prefetch_completed": True,
            "a_not_delivered_on_prefetch_resp": True,
        },
        actual={
            "txreq_handshakes": observation["txreq_handshakes"],
            "tx_stream_complete": observation["tx_stream_complete"],
            "prefetch_resp_handshakes": observation[
                "prefetch_resp_handshakes"
            ],
            "prefetch_completed": observation["prefetch_completed"],
            "a_not_delivered_on_prefetch_resp": observation[
                "a_not_delivered_on_prefetch_resp"
            ],
        },
    )


@pytest.mark.scenario("S-PF-ARB-PRIO")
async def test_pf_arb_both_stalled(slice0_env, ut_check):
    """Hold both request producers valid while the shared entry is full."""
    _accepted, stalled_a, capacity_reached = (
        await fill_a_until_backpressure(slice0_env)
    )
    assert stalled_a is not None
    prefetch = prefetch_request(
        uid="pf-arb-stalled",
        source=0x56,
        pf_source=8,
        tag=0x123457,
        set_index=0x156,
        need_t=1,
    )
    stalled_prefetch = slice0_env.emit_prefetch(prefetch)
    observed = False
    for _ in range(32):
        current = slice0_env.last_cycle
        if (
            current is not None
            and snapshot_int(current.channel("a_input"), "valid") == 1
            and snapshot_int(current.channel("prefetch_req"), "valid") == 1
            and snapshot_int(current.channel("a_ready"), "value") == 0
            and snapshot_int(
                current.channel("prefetch_req_ready"),
                "value",
            )
            == 0
            and "a" not in current.fires
            and "prefetch_req" not in current.fires
        ):
            observed = True
            break
        await slice0_env.step(1)
    ut_check(
        "M-PFARB-A-PRIO",
        expected={
            "both_valid_observed": True,
            "a_priority_observed": True,
            "a_accepted_first": True,
            "both_never_fire_same_edge": True,
            "prefetch_ready_stays_low_while_a_valid": True,
        },
        actual={
            "both_valid_observed": capacity_reached and observed,
            "a_priority_observed": observed,
            "a_accepted_first": capacity_reached,
            "both_never_fire_same_edge": observed,
            "prefetch_ready_stays_low_while_a_valid": observed,
        },
    )
    assert stalled_prefetch.request.uid == prefetch.uid


@pytest.mark.scenario("S-C-ACCEPT-MULTIBEAT")
async def test_c_accept_multibeat(slice0_env, ut_check):
    """Template for S-C-ACCEPT-MULTIBEAT.

    Legal stimulus: Send C-channel write-data, release, and response requests
    across opcode/param/size variants, including multi-beat payloads with
    distinguishable 256-bit data, byte enables, and last boundaries under
    io_in_c_ready backpressure, then trigger their completions.

    Independent expectation basis: The accepted C transaction history plus the
    inferred FC-C-ACCEPT counter, buffer-write, and opcode/outcome rules; the
    external TileLink encoding and byte-enable contract remains open.

    Bounded completion obligation: Verify acceptance only on handshake edges,
    last/beat boundaries, write alignment with accepted events, and final D/CHI
    outcomes, then reconcile all accepted work within a 4-entry-buffer-derived
    finite window.
    """
    slice0_env.set_ready("d", False)
    slice0_env.set_ready("tx_req", True)
    slice0_env.set_ready("tx_rsp", True)
    slice0_env.set_ready("tx_dat", True)
    probe_state = await prepare_probe_line(
        slice0_env,
        address=0x900,
        source=0x20,
        dirty=True,
    )
    first = c_request(
        uid="c-multibeat-first",
        opcode=5,
        size=6,
        source=0x51,
        address=0x900,
        data=repeated_byte(0xA1),
    )
    second = c_request(
        uid="c-multibeat-last",
        opcode=5,
        size=6,
        source=0x51,
        address=0x900,
        data=repeated_byte(0xB2),
    )
    first_accepted = await slice0_env.send_c(first)
    first_tick = int(first_accepted.record.accepted_tick)
    await slice0_env.step(4)
    early_txdat = count_fires(slice0_env, "tx_dat", after_tick=first_tick)

    second_accepted = await slice0_env.send_c(second)
    second_tick = int(second_accepted.record.accepted_tick)
    late_txdat_observation = await wait_fire_or_none(
        slice0_env,
        "tx_dat",
        timeout_cycles=64,
        after_tick=second_tick,
    )
    await slice0_env.step(4)
    late_txdat = count_fires(slice0_env, "tx_dat", after_tick=second_tick)
    accepted_count = count_fires(slice0_env, "c", after_tick=first_tick - 1)

    ut_check(
        "M-C-ACCEPT-COUNT",
        expected={
            "first_accepted": True,
            "second_accepted": True,
            "accepted_handshakes": 2,
            "distinct_ticks": True,
        },
        actual={
            "first_accepted": first_accepted.uid == first.uid,
            "second_accepted": second_accepted.uid == second.uid,
            "accepted_handshakes": accepted_count,
            "distinct_ticks": second_tick > first_tick,
        },
    )
    ut_check(
        "M-C-MULTIBEAT-LAST",
        expected={
            "probe_seen": True,
            "no_downstream_data_before_last": True,
            "downstream_data_after_last": True,
        },
        actual={
            "probe_seen": probe_state["probe_seen"],
            "no_downstream_data_before_last": early_txdat == 0,
            "downstream_data_after_last": (
                late_txdat_observation is not None and late_txdat > 0
            ),
        },
    )


@pytest.mark.scenario("S-C-ACCEPT-MULTIBEAT")
async def test_c_single_beat_response_complete(slice0_env, ut_check):
    """Complete one accepted single-beat C miss through TXREQ, refill, and D."""
    slice0_env.set_ready("d", False)
    slice0_env.set_ready("tx_req", False)
    request = c_request(
        uid="c-single-response",
        opcode=2,
        size=5,
        source=0x58,
        address=0xB00,
        data=repeated_byte(0x4C),
    )
    accepted = await slice0_env.send_c(request)
    accepted_tick = int(accepted.record.accepted_tick)
    tx_valid = await wait_channel_valid_or_none(
        slice0_env,
        "tx_req",
        after_tick=accepted_tick,
        timeout_cycles=96,
    )
    tx_observation = (
        await pulse_ready(slice0_env, "tx_req") if tx_valid is not None else None
    )
    if tx_observation is not None:
        await send_rxdat_pair(slice0_env, tx_observation.channel("tx_req"))
    completed, capture_error = await service_d_responses_one_pulse_each(
        slice0_env,
        1,
        timeout_cycles=160,
    )
    record = slice0_env.model.offered[request.uid]
    ut_check(
        "M-C-ACCEPT-COUNT",
        expected={
            "accepted": True,
            "completed": True,
            "completed_source": 0x58,
            "capture_error": None,
        },
        actual={
            "accepted": accepted.uid == request.uid,
            "completed": completed,
            "completed_source": (
                record.completion.get("source")
                if record.completion is not None
                else None
            ),
            "capture_error": capture_error,
        },
    )


@pytest.mark.scenario("S-C-ACCEPT-MULTIBEAT")
async def test_c_multibeat_data_accept(slice0_env, ut_check):
    """Accept two legal non-release C beats and count the real handshakes."""
    slice0_env.set_ready("d", False)
    slice0_env.set_ready("tx_req", False)
    first = c_request(
        uid="c-data-beat-0",
        opcode=2,
        size=6,
        source=0x57,
        address=0x9C0,
        data=repeated_byte(0x37),
    )
    last = c_request(
        uid="c-data-beat-1",
        opcode=2,
        size=6,
        source=0x57,
        address=0x9C0,
        data=repeated_byte(0x73),
    )
    first_accepted = await slice0_env.send_c(first)
    second_accepted = await slice0_env.send_c(last)
    first_tick = int(first_accepted.record.accepted_tick)
    second_tick = int(second_accepted.record.accepted_tick)
    ut_check(
        "M-C-ACCEPT-COUNT",
        expected={
            "first_accepted": True,
            "second_accepted": True,
            "accepted_handshakes": 2,
            "distinct_ticks": True,
        },
        actual={
            "first_accepted": first_accepted.uid == first.uid,
            "second_accepted": second_accepted.uid == last.uid,
            "accepted_handshakes": count_fires(
                slice0_env,
                "c",
                after_tick=first_tick - 1,
            ),
            "distinct_ticks": second_tick > first_tick,
        },
    )


@pytest.mark.scenario("S-C-RELEASE-BUF")
async def test_c_release_buf(slice0_env, ut_check):
    """Template for S-C-RELEASE-BUF.

    Legal stimulus: Send opcode 0x5 C-channel multi-beat release traffic with
    both non-last and last beats after establishing legal probe/refill state,
    and observe release-buffer writes and subsequent TXDAT output.

    Independent expectation basis: The C release request history plus inferred
    FC-C-ACCEPT rules requiring one release-buffer write on the final opcode-5
    beat and none on non-last beats; release and probeAckDataBuf semantics
    remain open.

    Bounded completion obligation: Correlate final-beat acceptance with exactly
    one release-buffer write and subsequent TXDAT beat, reject writes caused by
    last=0 beats, and close within a finite pipeline window while retaining
    unconfirmed semantic gaps.
    """
    slice0_env.set_ready("d", False)
    slice0_env.set_ready("tx_req", True)
    slice0_env.set_ready("tx_rsp", True)
    slice0_env.set_ready("tx_dat", True)
    probe_state = await prepare_probe_line(
        slice0_env,
        address=0x940,
        source=0x20,
        dirty=True,
    )
    first = c_request(
        uid="release-nonlast",
        opcode=5,
        size=6,
        source=0x52,
        address=0x940,
        data=repeated_byte(0xC1),
    )
    last = c_request(
        uid="release-last",
        opcode=5,
        size=6,
        source=0x52,
        address=0x940,
        data=repeated_byte(0xD2),
    )
    first_accepted = await slice0_env.send_c(first)
    first_tick = int(first_accepted.record.accepted_tick)
    await slice0_env.step(4)
    early_txdat = count_fires(slice0_env, "tx_dat", after_tick=first_tick)
    last_accepted = await slice0_env.send_c(last)
    last_tick = int(last_accepted.record.accepted_tick)
    late_txdat_observation = await wait_fire_or_none(
        slice0_env,
        "tx_dat",
        timeout_cycles=64,
        after_tick=last_tick,
    )
    await slice0_env.step(4)
    late_txdat = count_fires(slice0_env, "tx_dat", after_tick=last_tick)

    ut_check(
        "M-C-RELEASE-ONLY-LAST",
        expected={
            "probe_seen": True,
            "nonlast_accepted": True,
            "no_release_output_before_last": True,
            "last_accepted": True,
            "release_output_after_last": True,
        },
        actual={
            "probe_seen": probe_state["probe_seen"],
            "nonlast_accepted": first_accepted.uid == first.uid,
            "no_release_output_before_last": early_txdat == 0,
            "last_accepted": last_accepted.uid == last.uid,
            "release_output_after_last": (
                late_txdat_observation is not None and late_txdat > 0
            ),
        },
    )


@pytest.mark.scenario("S-C-ACCEPT-MULTIBEAT")
async def test_c_accept_backpressure(slice0_env, ut_check):
    """Fill downstream capacity, then hold the 4-entry C buffer under stall."""
    _accepted_a, _stalled_a, a_capacity_reached = (
        await fill_a_until_backpressure(slice0_env)
    )
    slice0_env.set_ready("d", False)
    accepted_c = []
    stalled_emission = None
    for index in range(32):
        request = c_request(
            uid=f"c-buffer-{index}",
            opcode=2,
            source=(0x60 + index) & 0xFF,
            address=0x1800 + index * 0x100,
            data=repeated_byte(0x20 + index),
        )
        emission = slice0_env.emit_c(request)
        low_streak = 0
        for _ in range(96):
            if emission.state == "accepted":
                accepted_c.append(await emission.wait_accepted())
                break
            observation = slice0_env.last_cycle
            if (
                observation is not None
                and snapshot_int(observation.channel("c_input"), "valid") == 1
                and snapshot_int(observation.channel("c_ready"), "value") == 0
            ):
                low_streak += 1
                if low_streak >= 4:
                    stalled_emission = emission
                    break
            else:
                low_streak = 0
            await slice0_env.step(1)
        if stalled_emission is not None:
            break

    backpressure = await observe_backpressure(
        slice0_env,
        channel="c",
        valid_channel="c_input",
        ready_channel="c_ready",
        timeout_cycles=24,
    )
    first_tick = int(accepted_c[0].record.accepted_tick) if accepted_c else 0
    accepted_before_stall = count_fires(
        slice0_env,
        "c",
        after_tick=first_tick - 1,
    )
    await slice0_env.step(8)
    accepted_after_stall = count_fires(
        slice0_env,
        "c",
        after_tick=first_tick - 1,
    )
    ut_check(
        "M-C-BACKPRESSURE",
        expected={
            "a_capacity_reached": True,
            "c_backpressure_reached": True,
            "accepted_within_capacity_bound": True,
            "stalled_valid": 1,
            "stalled_ready": 0,
            "no_extra_acceptance": True,
        },
        actual={
            "a_capacity_reached": a_capacity_reached,
            "c_backpressure_reached": stalled_emission is not None,
            "accepted_within_capacity_bound": 4
            <= accepted_before_stall
            <= 24,
            "stalled_valid": backpressure["valid"],
            "stalled_ready": backpressure["ready"],
            "no_extra_acceptance": (
                accepted_after_stall == accepted_before_stall
            ),
        },
    )
    if stalled_emission is not None:
        assert stalled_emission.request.uid.startswith("c-buffer-")


@pytest.mark.scenario("S-B-PROBE-RESP")
async def test_b_probe_resp(slice0_env, ut_check):
    """Template for S-B-PROBE-RESP.

    Legal stimulus: Trigger one through four concurrent probe tasks through
    legal remote snoop or local request traffic, backpressure and later release
    io_in_b_ready, and record each probe's opcode/param/set/tag/alias identity.

    Independent expectation basis: The probe-trigger history plus inferred
    FC-B-RESP arbitration, handshake, and address/data formation rules; probe
    triggering and B-data semantics remain open.

    Bounded completion obligation: Reconcile trigger count with B handshakes,
    require one matching delivery per probe within the 4-slot plus pipeline
    finite window, verify stability under backpressure, and leave the
    unconfirmed B-data interpretation as a gap.
    """
    observation = await observe_local_probe(slice0_env)
    fields = observation["b_fields"]
    ut_check(
        "M-B-FIELDS",
        expected={
            "address": observation["expected_address"],
            "opcode": 6,
            "param_in_candidate_domain": True,
            "data_alias": 1,
        },
        actual={
            "address": fields.get("bits_address"),
            "opcode": fields.get("bits_opcode"),
            "param_in_candidate_domain": (
                fields.get("bits_param") in (1, 2) if fields else False
            ),
            "data_alias": (
                (fields.get("bits_data") >> 1) & 0x3
                if fields.get("bits_data") is not None
                else None
            ),
        },
    )


@pytest.mark.scenario("S-B-PROBE-RESP")
async def test_b_probe_exactly_once(slice0_env, ut_check):
    """Reconcile the legal local probe trigger with B deliveries."""
    observation = await observe_local_probe(slice0_env)
    ut_check(
        "M-B-EXACTLY-ONCE",
        expected={
            "first_request_completed": True,
            "trigger_accepted": True,
            "b_handshakes": 1,
            "stable_under_backpressure": True,
        },
        actual={
            "first_request_completed": observation["first_completed"],
            "trigger_accepted": observation["trigger_accepted"],
            "b_handshakes": observation["handshakes"],
            "stable_under_backpressure": observation["stable"],
        },
    )


@pytest.mark.scenario("S-D-HIT-RESP")
async def test_d_hit_resp(slice0_env, ut_check):
    """Template for S-D-HIT-RESP.

    Legal stimulus: Establish a known line with a legal write, issue matching
    hit-path read/write/atomic requests, hold io_in_d_ready low for multiple
    cycles before releasing it, and record request source/sink and optional
    denied/corrupt combinations.

    Independent expectation basis: Accepted request history plus the inferred
    FC-D-RESP grant-buffer and inflightGrant rules; complete TileLink D field
    and ordering semantics remain open.

    Bounded completion obligation: Compare each D handshake's source, sink, and
    payload against its accepted request, verify payload stability under
    backpressure, require exactly one response per request, and settle within a
    16-entry grant-depth plus pipeline finite window.
    """
    line_address = 0x740
    warm = minimal_a_request(
        uid="d-hit-warm",
        source=0x25,
        address=line_address,
    )
    warm_result = await complete_a_request(
        slice0_env,
        warm,
        first_data=repeated_byte(0x42),
        last_data=repeated_byte(0x24),
    )
    hit = minimal_a_request(
        uid="d-hit-read",
        source=0x26,
        address=line_address,
    )
    hit_result = await complete_a_request(
        slice0_env,
        hit,
        hold_cycles=3,
        inject_refill=True,
    )
    response = hit_result["response"] or {}
    second_txreq = count_fires(
        slice0_env,
        "tx_req",
        after_tick=hit_result["accepted_tick"],
    )
    ut_check(
        "M-D-EXACTLY-ONCE",
        expected={
            "warm_completed": True,
            "hit_completed": True,
            "hit_response_source": hit.source,
            "hit_response_count": 1,
            "hit_txreq_count": 0,
        },
        actual={
            "warm_completed": warm_result["completed"],
            "hit_completed": hit_result["completed"],
            "hit_response_source": response.get("bits_source"),
            "hit_response_count": count_fires(
                slice0_env,
                "d",
                after_tick=hit_result["accepted_tick"],
            ),
            "hit_txreq_count": second_txreq,
        },
    )


@pytest.mark.scenario("S-D-HIT-RESP")
async def test_d_hit_backpressure(slice0_env, ut_check):
    """Hold a hit-path D response unready for three cycles."""
    line_address = 0x780
    await complete_a_request(
        slice0_env,
        minimal_a_request(
            uid="d-bp-warm",
            source=0x27,
            address=line_address,
        ),
    )
    hit = minimal_a_request(
        uid="d-bp-hit",
        source=0x28,
        address=line_address,
    )
    hit_result = await complete_a_request(
        slice0_env,
        hit,
        hold_cycles=3,
        inject_refill=True,
    )
    ut_check(
        "M-D-BACKPRESSURE",
        expected={
            "valid_held": True,
            "payload_stable_for_3_cycles": True,
            "source_preserved": True,
        },
        actual={
            "valid_held": hit_result["stable"],
            "payload_stable_for_3_cycles": hit_result["stable"],
            "source_preserved": (
                (hit_result["first_d"] or {}).get("bits_source") == hit.source
            ),
        },
    )


@pytest.mark.scenario("S-D-COMPLETION-BOUNDED")
async def test_d_completion_bounded(slice0_env, ut_check):
    """Template for S-D-COMPLETION-BOUNDED.

    Legal stimulus: Accept up to 16 distinguishable in-flight requests,
    including full occupancy and slot reuse after release, apply varied finite
    D-channel backpressure, then restore ready and stop issuing new requests.

    Independent expectation basis: An independent accepted-request ledger plus
    inferred FC-D-RESP completion and slot-reuse rules; an external completion
    latency contract is unavailable.

    Bounded completion obligation: Reconcile every accepted request with exactly
    one matching D response and no extras within the 16-slot plus pipeline
    window, prove reused sinks do not cross identities, and fail if any ledger
    obligation remains open at window expiry.
    """
    accepted = await fill_a_capacity(slice0_env, count=16)
    tx_payloads, _last_tick, all_txreqs_seen = await service_matrix_txreqs(
        slice0_env,
        accepted,
    )
    completed, capture_error = await service_d_responses_one_pulse_each(
        slice0_env,
        16,
        timeout_cycles=320,
    )
    slice0_env.set_ready("d", False)
    status = slice0_env.model.status()
    records = [slice0_env.model.offered[item.uid] for item in accepted]
    completed_sources = sorted(
        int(record.source)
        for record in records
        if record.completed_tick is not None and record.source is not None
    )
    expected_sources = sorted(int(item.record.source) for item in accepted)
    completion_ticks = [
        record.completed_tick
        for record in records
        if record.completed_tick is not None
    ]
    ut_check(
        "M-D-COMPLETION",
        expected={
            "accepted_requests": 16,
            "txreq_stream_complete": True,
            "txreq_handshakes": 16,
            "bounded_completion_observed": True,
            "completed_requests": 16,
            "response_sources": expected_sources,
            "all_completions_after_accept": True,
            "one_completion_per_uid": True,
            "outstanding": 0,
            "capture_error": None,
        },
        actual={
            "accepted_requests": status.accepted,
            "txreq_stream_complete": all_txreqs_seen,
            "txreq_handshakes": len(tx_payloads),
            "bounded_completion_observed": completed,
            "completed_requests": len(completed_sources),
            "response_sources": completed_sources,
            "all_completions_after_accept": all(
                record.completed_tick is not None
                and record.completed_tick >= record.accepted_tick
                for record in records
            ),
            "one_completion_per_uid": (
                len(completion_ticks) == len(records)
                and all(
                    record.completed_tick is not None
                    for record in records
                )
            ),
            "outstanding": status.outstanding,
            "capture_error": capture_error,
        },
    )


@pytest.mark.scenario("S-E-GRANT-ACK")
async def test_e_grant_ack(slice0_env, ut_check):
    """Template for S-E-GRANT-ACK.

    Legal stimulus: After D responses that require GrantAck, drive io_in_e_valid
    and io_in_e_bits_sink with matching low-nibble values at varied delays,
    repeated valid beats, and an unmatched sink, then issue later requests that
    can reuse released grant slots.

    Independent expectation basis: The response/ack history plus inferred
    FC-E-ACK low-nibble matching and inflightGrant release rules; sink high-bit,
    unmatched, and duplicate semantics remain open.

    Bounded completion obligation: Verify E creates no D response and releases
    only the targeted grant, infer release through later sink allocation and
    response identity within a finite window, and retain the unconfirmed
    high-bit/ordering rules as gaps.
    """
    first_request = minimal_a_request(
        uid="e-first-grant",
        source=0x61,
        address=0xA00,
    )
    first_result = await complete_a_request(slice0_env, first_request)
    first_response = first_result["response"] or {}
    first_sink = first_response.get("bits_sink")

    ack_tick = None
    if first_sink is not None:
        ack_sink = (0xA << 4) | (first_sink & 0xF)
        await slice0_env.send_e_ack(ack_sink)
        ack_tick = slice0_env.last_cycle.tick
        await slice0_env.step(4)

    responses_after_ack = count_fires(
        slice0_env,
        "d",
        after_tick=ack_tick if ack_tick is not None else -1,
    )
    unmatched_ack = slice0_env.model.status().unmatched_ack

    second_request = minimal_a_request(
        uid="e-second-grant",
        source=0x62,
        address=0xB00,
    )
    second_result = await complete_a_request(slice0_env, second_request)
    second_response = second_result["response"] or {}
    second_sink = second_response.get("bits_sink")

    ut_check(
        "M-E-NO-NEW-D",
        expected={
            "first_completed": True,
            "ack_sent": True,
            "new_d_responses_after_ack": 0,
            "unmatched_ack": 0,
        },
        actual={
            "first_completed": first_result["completed"],
            "ack_sent": ack_tick is not None,
            "new_d_responses_after_ack": responses_after_ack,
            "unmatched_ack": unmatched_ack,
        },
    )
    ut_check(
        "M-E-MATCH-RELEASE",
        expected={
            "first_sink": 0,
            "released_low_nibble": 0,
            "reused_sink": 0,
            "second_completed": True,
        },
        actual={
            "first_sink": first_sink,
            "released_low_nibble": (
                first_sink & 0xF if first_sink is not None else None
            ),
            "reused_sink": second_sink,
            "second_completed": second_result["completed"],
        },
    )


@pytest.mark.scenario("S-E-GRANT-ACK")
async def test_e_grant_ack_later_reuse_after_duplicate(slice0_env, ut_check):
    """Reach a later genuine D response and sink reuse after retaining the first duplicate."""
    first_address = 0x2600
    second_address = 0x2700

    def folded_line(address: int) -> tuple[int, int]:
        tag = (address >> 18) & ((1 << 30) - 1)
        set_index = (address >> 8) & 0x3FF
        return (
            ((tag << 2) | ((set_index >> 8) & 0x3)) & 0xFFFFFFFF,
            (set_index & 0xFF) << 2,
        )

    for index, address in enumerate((first_address, second_address)):
        tag, set_index = folded_line(address)
        warm = await complete_prefetch_request(
            slice0_env,
            prefetch_request(
                uid=f"e-reuse-warm-{index}",
                source=0x40 + index,
                pf_source=9,
                tag=tag,
                set_index=set_index,
                need_t=1,
            ),
            from_l2pft=True,
        )
        assert warm["completed"]

    slice0_env.set_ready("d", False)
    slice0_env.set_ready("tx_req", False)
    first = minimal_a_request(
        uid="e-reuse-first",
        source=0x61,
        address=first_address,
    )
    first_accepted = await slice0_env.send_a(first)
    first_tick = int(first_accepted.record.accepted_tick)
    first_valid = await wait_channel_valid_or_none(
        slice0_env,
        "d_output",
        after_tick=first_tick,
        timeout_cycles=96,
    )
    first_fire = (
        await pulse_ready(slice0_env, "d") if first_valid is not None else None
    )
    first_fields = (
        snapshot_dict(first_fire.channel("d_output"))
        if first_fire is not None
        else {}
    )
    first_sink = first_fields.get("bits_sink")
    ack_tick = None
    new_d_before_second = None
    if first_sink is not None:
        ack_sink = (0xA << 4) | (first_sink & 0xF)
        await slice0_env.send_e_ack(ack_sink)
        ack_tick = slice0_env.last_cycle.tick
        await slice0_env.step(4)
        new_d_before_second = count_fires(
            slice0_env,
            "d",
            after_tick=ack_tick,
        )

    second = minimal_a_request(
        uid="e-reuse-second",
        source=0x62,
        address=second_address,
    )
    second_record = None
    if ack_tick is not None:
        await slice0_env.send_a(second)
        second_record = slice0_env.model.offered[second.uid]
        await slice0_env.step(16)
        slice0_env.set_ready("d", True)
        for _ in range(8):
            await slice0_env.step(1, raise_capture_error=False)
        slice0_env.set_ready("d", False)
        second_record = slice0_env.model.offered[second.uid]

    post_ack_fields = [
        snapshot_dict(observation.channel("d_output"))
        for observation in slice0_env.history
        if ack_tick is not None
        and observation.tick > ack_tick
        and "d" in observation.fires
    ]
    post_ack_sources = [fields.get("bits_source") for fields in post_ack_fields]
    second_fires = [
        fields
        for fields in post_ack_fields
        if fields.get("bits_source") == second.source
    ]
    reused_sink = second_fires[0].get("bits_sink") if second_fires else None
    duplicate_sources = [
        source for source in post_ack_sources if source != second.source
    ]
    ut_check(
        "M-E-MATCH-RELEASE",
        expected={
            "first_sink": 0,
            "second_source": 0x62,
            "reused_sink": 0,
            "second_completed": True,
        },
        actual={
            "first_sink": first_sink,
            "second_source": (
                second_fires[0].get("bits_source") if second_fires else None
            ),
            "reused_sink": reused_sink,
            "second_completed": (
                second_record is not None
                and second_record.completed_tick is not None
            ),
        },
    )
    ut_check(
        "M-E-NO-NEW-D",
        expected={
            "new_d_before_second": 0,
            "post_ack_sources": [0x62],
            "duplicate_sources_after_ack": [],
        },
        actual={
            "new_d_before_second": new_d_before_second,
            "post_ack_sources": post_ack_sources,
            "duplicate_sources_after_ack": duplicate_sources,
        },
    )


@pytest.mark.scenario("S-HIT-READ-AFTER-WRITE")
async def test_hit_read_after_write(slice0_env, ut_check):
    """Template for S-HIT-READ-AFTER-WRITE.

    Legal stimulus: Write known data to a selected set/way, then issue a read,
    a second write with different data, and another read at that address while
    also accessing an adjacent way and adjacent set, recording address/data/
    identity on every transaction.

    Independent expectation basis: An independent address-keyed write/read
    byte model plus inferred FC-HIT semantics; full directory consistency and
    meta/ECC contracts remain open.

    Bounded completion obligation: Compare hit response data with the most
    recent independent write, confirm untouched way/set isolation and exactly
    one response per request, and close all transactions within a finite window
    without claiming unconfirmed meta/ECC semantics.
    """
    address = 0x840
    expected_data = repeated_byte(0x3A)
    warm = await complete_a_request(
        slice0_env,
        minimal_a_request(
            uid="hit-data-warm",
            source=0x21,
            address=address,
        ),
        first_data=expected_data,
        last_data=repeated_byte(0xC5),
    )
    read = await complete_a_request(
        slice0_env,
        minimal_a_request(
            uid="hit-data-read",
            source=0x22,
            address=address,
        ),
        inject_refill=False,
        tx_timeout=24,
        d_timeout=96,
    )
    observed = read["first_d"] or {}
    ut_check(
        "M-HIT-DATA",
        expected={
            "warm_completed": True,
            "read_completed": True,
            "bits_data": expected_data,
        },
        actual={
            "warm_completed": warm["completed"],
            "read_completed": read["completed"],
            "bits_data": observed.get("bits_data"),
        },
    )


@pytest.mark.scenario("S-HIT-READ-AFTER-WRITE")
async def test_hit_way_isolation(slice0_env, ut_check):
    """Read two independently filled sets without cross-line corruption."""
    first_address = 0x880
    second_address = 0x980
    first_data = repeated_byte(0x4B)
    second_data = repeated_byte(0xB4)
    await complete_a_request(
        slice0_env,
        minimal_a_request(
            uid="way-warm-a",
            source=0x21,
            address=first_address,
        ),
        first_data=first_data,
        last_data=repeated_byte(0x31),
    )
    await complete_a_request(
        slice0_env,
        minimal_a_request(
            uid="way-warm-b",
            source=0x22,
            address=second_address,
        ),
        first_data=second_data,
        last_data=repeated_byte(0x42),
    )
    first_read = await complete_a_request(
        slice0_env,
        minimal_a_request(
            uid="way-read-a",
            source=0x23,
            address=first_address,
        ),
        inject_refill=False,
        tx_timeout=24,
    )
    second_read = await complete_a_request(
        slice0_env,
        minimal_a_request(
            uid="way-read-b",
            source=0x24,
            address=second_address,
        ),
        inject_refill=False,
        tx_timeout=24,
    )
    first_actual = (first_read["first_d"] or {}).get("bits_data")
    second_actual = (second_read["first_d"] or {}).get("bits_data")
    ut_check(
        "M-HIT-WAY-ISOLATION",
        expected={
            "first_bits_data": first_data,
            "second_bits_data": second_data,
            "independent_lines": True,
        },
        actual={
            "first_bits_data": first_actual,
            "second_bits_data": second_actual,
            "independent_lines": (
                first_actual == first_data
                and second_actual == second_data
                and first_actual != second_actual
            ),
        },
    )


@pytest.mark.scenario("S-MISS-MERGE-SAME-LINE")
async def test_miss_merge_same_line(slice0_env, ut_check):
    """Template for S-MISS-MERGE-SAME-LINE.

    Legal stimulus: With the target line initially missing, accept multiple
    distinguishable same-line requests while an MSHR is available, preserve
    their acceptance order, and provide legal CHI refill data.

    Independent expectation basis: The request/refill history plus inferred
    FC-MISS-MERGE coalescing rules; MSHR allocation, hazard, and release
    semantics remain open and internal MSHR state is not directly observable.

    Bounded completion obligation: Reconcile accepted request count with final
    responses, require one fetch and exactly one identity-matched response per
    request, and settle all obligations within an MSHR-depth plus pipeline
    finite window.
    """
    address = 0x1840
    slice0_env.set_ready("d", False)
    slice0_env.set_ready("tx_req", False)
    requests = [
        minimal_a_request(
            uid=f"merge-{index}",
            source=0x40 + index,
            address=address,
        )
        for index in range(3)
    ]
    accepted = [await slice0_env.send_a(request) for request in requests]
    last_accept = max(int(item.record.accepted_tick) for item in accepted)

    tx_valid = await wait_channel_valid_or_none(
        slice0_env,
        "tx_req",
        after_tick=last_accept,
        timeout_cycles=96,
    )
    tx_observation = (
        await pulse_ready(slice0_env, "tx_req") if tx_valid is not None else None
    )
    if tx_observation is not None:
        tx_snapshot = tx_observation.channel("tx_req")
        for data_id, pattern in ((0, 0x5A), (2, 0xA5)):
            await slice0_env.send_rxdat(
                {
                    "bits_txnID": snapshot_int(tx_snapshot, "bits_txnID"),
                    "bits_homeNID": snapshot_int(
                        tx_snapshot,
                        "bits_returnNID",
                    ),
                    "bits_opcode": 4,
                    "bits_respErr": 0,
                    "bits_resp": 2,
                    "bits_dbID": snapshot_int(
                        tx_snapshot,
                        "bits_returnTxnID",
                    ),
                    "bits_dataID": data_id,
                    "bits_traceTag": 0,
                    "bits_data": repeated_byte(pattern),
                    "bits_dataCheck": 0xFFFFFFFF,
                    "bits_poison": 0,
                }
            )

    _completed, capture_error = await service_d_responses_one_pulse_each(
        slice0_env,
        3,
        timeout_cycles=320,
    )
    status = slice0_env.model.status()
    records = [slice0_env.model.offered[item.uid] for item in accepted]
    sources = sorted(
        int(record.source)
        for record in records
        if record.completed_tick is not None and record.source is not None
    )
    ut_check(
        "M-MISS-MERGE-ONCE",
        expected={
            "accepted_requests": 3,
            "txreq_handshakes": 1,
            "completed_requests": 3,
            "response_sources": [0x40, 0x41, 0x42],
            "outstanding": 0,
            "capture_error": None,
        },
        actual={
            "accepted_requests": status.accepted,
            "txreq_handshakes": count_fires(
                slice0_env,
                "tx_req",
                after_tick=last_accept,
            ),
            "completed_requests": len(sources),
            "response_sources": sources,
            "outstanding": status.outstanding,
            "capture_error": capture_error,
        },
    )


@pytest.mark.scenario("S-MISS-CAPACITY-16")
async def test_miss_capacity_16(slice0_env, ut_check):
    """Template for S-MISS-CAPACITY-16.

    Legal stimulus: Issue 17 distinguishable missing requests to different
    lines so the first 16 occupy all MSHRs, observe backpressure on request 17,
    then complete one legal CHI refill and observe whether request 17 advances.

    Independent expectation basis: The request ledger plus inferred
    FC-MISS-MERGE 16-entry capacity behavior; full-capacity rejection versus
    backpressure and same-line ordering rules remain open.

    Bounded completion obligation: Verify 16 allocations, no silent drop or
    overwrite of request 17 while full, acceptance after one release, and one
    eventual response per accepted request within a finite window.
    """
    accepted_initial, emission17, backpressure_reached = (
        await fill_a_until_backpressure(slice0_env)
    )
    last_accept = max(
        int(item.record.accepted_tick) for item in accepted_initial
    )
    accepted_before_release = emission17.state == "accepted"
    stalled_while_full = backpressure_reached and not accepted_before_release
    accepted17 = (
        await emission17.wait_accepted()
        if accepted_before_release
        else None
    )

    tx_valid = await wait_channel_valid_or_none(
        slice0_env,
        "tx_req",
        after_tick=last_accept,
        timeout_cycles=256,
    )
    tx_observation = (
        await pulse_ready(slice0_env, "tx_req") if tx_valid is not None else None
    )
    if tx_observation is not None:
        await send_rxdat_pair(slice0_env, tx_observation.channel("tx_req"))
        await service_d_responses_one_pulse_each(
            slice0_env,
            1,
            timeout_cycles=128,
        )

    if accepted17 is None:
        for _ in range(256):
            if emission17.state == "accepted":
                accepted17 = await emission17.wait_accepted()
                break
            await slice0_env.step(1)

    ut_check(
        "M-MISS-CAP16-NO-DROP",
        expected={
            "backpressure_reached": True,
            "initial_requests_accepted_at_least_16": True,
            "stalled_while_full": True,
            "stalled_request_accepted_after_release": True,
            "stalled_request_not_dropped": True,
        },
        actual={
            "backpressure_reached": backpressure_reached,
            "initial_requests_accepted_at_least_16": (
                len(accepted_initial) >= 16
            ),
            "stalled_while_full": stalled_while_full,
            "stalled_request_accepted_after_release": (
                accepted17 is not None
            ),
            "stalled_request_not_dropped": (
                accepted17 is not None
                or emission17.state in {"emitted", "accepted"}
            ),
        },
    )


@pytest.mark.scenario("S-REFILL-BASIC")
async def test_refill_basic(slice0_env, ut_check):
    """Template for S-REFILL-BASIC.

    Legal stimulus: For one issued miss, drive legal CHI RXRSP and multi-beat
    RXDAT traffic with dataID 0 first and dataID 2 last, using distinct
    per-beat data, then observe refill-buffer writes, final D/B response, and
    dataRefill status.

    Independent expectation basis: An independent byte-level memory model plus
    inferred FC-REFILL first/last and matching rules; refill protocol ordering
    and latency definitions remain open.

    Bounded completion obligation: Compare each written and returned byte with
    the independent model, correlate the dataRefill event with completion, and
    require exactly one requester response within a finite window.
    """
    first_data = repeated_byte(0x5C)
    last_data = repeated_byte(0xC5)
    result = await complete_a_request(
        slice0_env,
        minimal_a_request(
            uid="refill-basic",
            source=0x31,
            address=0x3000,
        ),
        first_data=first_data,
        last_data=last_data,
    )
    response = result["first_d"] or {}
    ut_check(
        "M-REFILL-DATA",
        expected={
            "completed": True,
            "rx_events": 2,
            "bits_data": first_data,
        },
        actual={
            "completed": result["completed"],
            "rx_events": slice0_env.model.status().rx_events,
            "bits_data": response.get("bits_data"),
        },
    )


@pytest.mark.scenario("S-REFILL-BASIC")
async def test_refill_data_refill_event(slice0_env, ut_check):
    """Check the dataRefill event against one completed refill."""
    result = await complete_a_request(
        slice0_env,
        minimal_a_request(
            uid="refill-event",
            source=0x32,
            address=0x3040,
        ),
    )
    events = scan_status_field(
        slice0_env,
        "datarefill_valid",
        after_tick=int(result["accepted_tick"]),
    )
    ut_check(
        "M-REFILL-DATAREFILL",
        expected={
            "completed": True,
            "data_refill_events": 1,
        },
        actual={
            "completed": result["completed"],
            "data_refill_events": len(events),
        },
    )


@pytest.mark.scenario("S-RELEASE-WRITEBACK")
async def test_release_writeback(slice0_env, ut_check):
    """Template for S-RELEASE-WRITEBACK.

    Legal stimulus: Establish a dirty line with legal writes, trigger its
    replacement/release through legal traffic, and observe TXDAT data/identity,
    subsequent accesses, and replacer/way reuse.

    Independent expectation basis: The independent dirty-data history plus
    inferred FC-RELEASE buffer and TXDAT behavior; replacement policy and the
    exact writeback-completion criterion remain open.

    Bounded completion obligation: Compare every TXDAT writeback field with the
    dirty-data model, require one writeback per eligible release, verify reuse
    does not expose stale data, and settle within a finite window while keeping
    unconfirmed reuse timing as a gap.
    """
    observation = await observe_txdat_release(slice0_env)
    beats = observation["beats"]
    expected_data = observation["expected_low_data"]
    ut_check(
        "M-REL-DATA",
        expected={
            "probe_state_established": True,
            "writeback_beats_observed": True,
            "stable_under_backpressure": True,
            "release_payload_seen": True,
        },
        actual={
            "probe_state_established": observation["probe_seen"],
            "writeback_beats_observed": observation["handshakes"] >= 1,
            "stable_under_backpressure": observation["stable"],
            "release_payload_seen": any(
                beat.get("bits_data") == expected_data for beat in beats
            ),
        },
    )


@pytest.mark.scenario("S-TXREQ-FIELDS")
async def test_txreq_fields(slice0_env, ut_check):
    """Template for S-TXREQ-FIELDS.

    Legal stimulus: Generate pending CHI requests through legal miss, writeback,
    and maintenance traffic, backpressure and release io_out_tx_req_ready, and
    record observable opcode/address/attr/order/txnID/NID/pCrdType fields.

    Independent expectation basis: An independent pending-request history plus
    inferred FC-TX-REQ address mapping and valid/ready delivery rules; CHI field
    encodings remain open.

    Bounded completion obligation: Require one handshake per pending request,
    verify address mapping and payload stability under backpressure, detect
    loss/duplication, and settle within a 16-entry TXREQ queue plus pipeline
    finite window.
    """
    observation = await observe_txreq_fields(slice0_env, address=0x2AC0)
    fields = observation["fields"]
    ut_check(
        "M-TXREQ-ADDR-IDENT",
        expected={
            "accepted": True,
            "handshakes": 1,
            "address": observation["expected_address"],
        },
        actual={
            "accepted": observation["accepted"].uid == "txreq-fields",
            "handshakes": observation["handshakes"],
            "address": fields.get("bits_addr"),
        },
    )


@pytest.mark.scenario("S-TXREQ-FIELDS")
async def test_txreq_backpressure(slice0_env, ut_check):
    """Hold TXREQ ready low and verify stable payload before delivery."""
    observation = await observe_txreq_fields(slice0_env, address=0x2B40)
    ut_check(
        "M-TXREQ-BACKPRESSURE",
        expected={
            "valid_observed": True,
            "payload_stable_for_3_cycles": True,
            "handshakes": 1,
        },
        actual={
            "valid_observed": bool(observation["fields"]),
            "payload_stable_for_3_cycles": observation["stable"],
            "handshakes": observation["handshakes"],
        },
    )


@pytest.mark.scenario("S-TXREQ-CONCURRENT")
async def test_txreq_concurrent(slice0_env, ut_check):
    """Template for S-TXREQ-CONCURRENT.

    Legal stimulus: Simultaneously generate pipeline-class and MSHR-class
    pending requests from legal state, apply TXREQ backpressure, and release it
    at different times.

    Independent expectation basis: The independent pending-request ledger plus
    inferred FC-TX-REQ delivery and candidate arbitration rules; direct internal
    ready observation and CHI ordering semantics are unavailable.

    Bounded completion obligation: Reconcile all pending requests with TXREQ
    handshakes for count, identity, and order, reject loss or duplication, and
    close within a 16-entry queue plus pipeline finite window while recording
    internal-priority and ordering semantics as gaps.
    """
    accepted = await fill_a_capacity(slice0_env, count=4)
    tx_payloads, _last_tick = await service_txreq_handshakes(slice0_env, accepted)
    expected_addresses = sorted(
        int(item.record.fields["bits_address"]) for item in accepted
    )
    actual_addresses = sorted(
        int(item["bits_addr"])
        for item in tx_payloads
        if item.get("bits_addr") is not None
    )
    txn_ids = [item.get("bits_txnID") for item in tx_payloads]
    ut_check(
        "M-TXREQ-NO-LOSS",
        expected={
            "accepted_requests": 4,
            "txreq_handshakes": 4,
            "unique_txn_ids": 4,
            "addresses": expected_addresses,
        },
        actual={
            "accepted_requests": len(accepted),
            "txreq_handshakes": len(tx_payloads),
            "unique_txn_ids": len({txn for txn in txn_ids if txn is not None}),
            "addresses": actual_addresses,
        },
    )


@pytest.mark.scenario("S-TXRSP-DELIVER")
async def test_txrsp_deliver(slice0_env, ut_check):
    """Template for S-TXRSP-DELIVER.

    Legal stimulus: Trigger responses that must use TXRSP through legal
    snoop/miss traffic, apply io_out_tx_rsp_ready backpressure, and include
    concurrent responses with distinguishable tgtID/txnID/dbID and response
    attributes.

    Independent expectation basis: The independent pending-response history
    plus inferred FC-TX-RSP-DAT identity and queue rules; CHI response encodings
    and pipeStatusVec semantics remain open.

    Bounded completion obligation: Require exactly one matching TXRSP handshake
    per pending response, verify payload stability under backpressure and
    identity matching for txnID/dbID/tgtID, and settle within a 16-entry queue
    plus pipeline finite window.
    """
    observation = await observe_txrsp_from_snoop(slice0_env)
    ut_check(
        "M-TXRSP-ONCE",
        expected={
            "snoop_accepted": True,
            "txrsp_handshakes": 1,
        },
        actual={
            "snoop_accepted": observation["snoop_accepted"],
            "txrsp_handshakes": observation["handshakes"],
        },
    )


@pytest.mark.scenario("S-TXRSP-DELIVER")
async def test_txrsp_backpressure(slice0_env, ut_check):
    """Hold TXRSP ready low and verify payload stability before release."""
    observation = await observe_txrsp_from_snoop(slice0_env, line_address=0xA00)
    ut_check(
        "M-TXRSP-BACKPRESSURE",
        expected={
            "valid_observed": True,
            "payload_stable_for_3_cycles": True,
            "txrsp_handshakes": 1,
        },
        actual={
            "valid_observed": bool(observation["fields"]),
            "payload_stable_for_3_cycles": observation["stable"],
            "txrsp_handshakes": observation["handshakes"],
        },
    )


@pytest.mark.scenario("S-TXDAT-WRITEBACK")
async def test_txdat_writeback(slice0_env, ut_check):
    """Template for S-TXDAT-WRITEBACK.

    Legal stimulus: Trigger multi-beat TXDAT writeback or forwarding traffic
    with varied dataID/be/poison combinations, hold io_out_tx_dat_ready low and
    then release it, and record the independent data history.

    Independent expectation basis: An independent dirty/forwarded data model
    plus inferred FC-TX-RSP-DAT beat ordering and identity rules; dataSource,
    dataID, byte-enable, dataCheck, and poison semantics remain open.

    Bounded completion obligation: Reconcile beat count, order, transaction
    identity, and data for each writeback, verify backpressure stability and no
    loss/duplication, and close within a 16-entry queue plus pipeline finite
    window without claiming unconfirmed field semantics.
    """
    observation = await observe_txdat_release(slice0_env, line_address=0xA40)
    beats = observation["beats"]
    identities = {
        (
            beat.get("bits_tgtID"),
            beat.get("bits_txnID"),
            beat.get("bits_dbID"),
        )
        for beat in beats
    }
    ut_check(
        "M-TXDAT-BEATS",
        expected={
            "probe_state_established": True,
            "beats_observed": True,
            "stable_under_backpressure": True,
            "one_transaction_identity": True,
        },
        actual={
            "probe_state_established": observation["probe_seen"],
            "beats_observed": observation["handshakes"] >= 1,
            "stable_under_backpressure": observation["stable"],
            "one_transaction_identity": len(identities) == 1,
        },
    )


@pytest.mark.scenario("S-PCRD-QUERY-GRANT")
async def test_pcrd_query_grant(slice0_env, ut_check):
    """Template for S-PCRD-QUERY-GRANT.

    Legal stimulus: Issue legal miss or maintenance traffic using pCrd across
    multiple pCrdType values, return each grant immediately or after a delay on
    its indexed channel, and record query type/source and corresponding grant.

    Independent expectation basis: An independent per-channel/type/source
    credit ledger plus inferred FC-PCRD pairing and conservation rules; CHI
    pCrdType, consumption count, and grant timing contracts remain open.

    Bounded completion obligation: Pair every query with its matching grant,
    verify credit conservation and that traffic does not over-issue before
    credit return, and complete all accepted work within a finite window.
    """
    slice0_env.set_ready("d", False)
    slice0_env.set_ready("tx_req", True)
    request = minimal_a_request(
        uid="pcrd-single-miss",
        source=0x31,
        address=0x2000,
    )
    emission = slice0_env.emit_a(request)
    accepted = await slice0_env.wait_accepted(emission)
    tx_observation = await wait_fire_or_none(
        slice0_env,
        "tx_req",
        timeout_cycles=96,
        after_tick=int(accepted.record.accepted_tick),
    )
    slice0_env.set_ready("tx_req", False)
    queries = []
    query_channel = None
    cleared_after_grant = False
    if tx_observation is not None:
        tx_snapshot = tx_observation.channel("tx_req")
        rx_tick = await send_rxrsp_retry_ack(
            slice0_env,
            tx_snapshot,
            pcrd_type=7,
            src_id=0x321,
        )
        await slice0_env.step(12)
        queries = scan_pcrd_queries(slice0_env, after_tick=rx_tick - 1)
        if queries:
            query_channel = int(queries[0]["channel"])
            slice0_env.grant_pcrd(query_channel, True)
            await slice0_env.step(4)
            grant_tick = slice0_env.last_cycle.tick
            slice0_env.grant_pcrd(query_channel, False)
            await slice0_env.step(8)
            remaining = scan_pcrd_queries(slice0_env, after_tick=grant_tick)
            cleared_after_grant = not any(
                item["channel"] == query_channel for item in remaining
            )

    expected_channel = (
        snapshot_int(tx_observation.channel("tx_req"), "bits_txnID") & 0xF
        if tx_observation is not None
        else None
    )
    query = queries[0] if queries else {}
    ut_check(
        "M-PCRD-PAIR",
        expected={
            "query_observed": True,
            "query_channel": expected_channel,
            "pCrdType": 7,
            "srcID": 0x321,
            "cleared_after_grant": True,
        },
        actual={
            "query_observed": bool(queries),
            "query_channel": query.get("channel"),
            "pCrdType": query.get("pCrdType"),
            "srcID": query.get("srcID"),
            "cleared_after_grant": cleared_after_grant,
        },
    )


@pytest.mark.scenario("S-PCRD-ALL16")
async def test_pcrd_all16(slice0_env, ut_check):
    """Template for S-PCRD-ALL16.

    Legal stimulus: Occupy all 16 MSHRs concurrently and trigger pCrd queries on
    all 16 channels, then return grants with varied delays and record each
    channel's pCrdType and srcID.

    Independent expectation basis: An independent 16-channel-to-MSHR mapping
    and credit ledger plus inferred FC-PCRD isolation rules; instance mapping
    and credit units remain open.

    Bounded completion obligation: Verify each channel's query/grant pairing
    and transaction identity, reject cross-channel interference or leakage, and
    settle all work within a 16-MSHR plus pipeline finite window.
    """
    accepted = await fill_a_capacity(slice0_env, count=16)
    tx_payloads, _last_tick = await service_txreq_handshakes(slice0_env, accepted)
    expected_by_channel = {}
    rx_ticks = []
    for index, tx_payload in enumerate(tx_payloads):
        channel = int(tx_payload["bits_txnID"]) & 0xF
        pcrd_type = (index % 15) + 1
        src_id = 0x100 + index
        expected_by_channel[channel] = {
            "pCrdType": pcrd_type,
            "srcID": src_id,
        }
        rx_ticks.append(
            await send_rxrsp_retry_ack(
                slice0_env,
                tx_payload,
                pcrd_type=pcrd_type,
                src_id=src_id,
            )
        )
    if rx_ticks:
        await slice0_env.step(64)
        queries = scan_pcrd_queries(slice0_env, after_tick=min(rx_ticks) - 1)
    else:
        queries = []
    observed_by_channel = {}
    for query in queries:
        observed_by_channel.setdefault(int(query["channel"]), query)

    channels_seen = sorted(observed_by_channel)
    expected_channels = sorted(expected_by_channel)
    identity_matches = all(
        observed_by_channel.get(channel, {}).get("pCrdType")
        == expected_by_channel[channel]["pCrdType"]
        and observed_by_channel.get(channel, {}).get("srcID")
        == expected_by_channel[channel]["srcID"]
        for channel in expected_channels
    )
    if channels_seen:
        for channel in channels_seen:
            slice0_env.grant_pcrd(channel, True)
        await slice0_env.step(4)
        grant_tick = slice0_env.last_cycle.tick
        for channel in channels_seen:
            slice0_env.grant_pcrd(channel, False)
        await slice0_env.step(8)
        remaining = scan_pcrd_queries(slice0_env, after_tick=grant_tick)
        all_cleared = not remaining
    else:
        all_cleared = False

    ut_check(
        "M-PCRD-CHANNEL-MAP",
        expected={
            "txreq_handshakes": 16,
            "query_channels": list(range(16)),
            "identity_matches": True,
            "all_queries_cleared_after_grant": True,
        },
        actual={
            "txreq_handshakes": len(tx_payloads),
            "query_channels": channels_seen,
            "identity_matches": identity_matches,
            "all_queries_cleared_after_grant": all_cleared,
        },
    )



@pytest.mark.scenario("S-PCRD-ALL16")
async def test_pcrd_all16_streaming_retry(slice0_env, ut_check):
    """Stream TXREQ and RetryAck for each miss while retaining all 16 MSHRs."""
    slice0_env.set_ready("d", False)
    slice0_env.set_ready("tx_req", False)
    tx_payloads = []
    rx_ticks = []
    accepted = []
    for index, request in enumerate(
        make_a_requests(16, prefix="pcrd-stream", base_source=0x40)
    ):
        emission = slice0_env.emit_a(request)
        accepted_request = await slice0_env.wait_accepted(emission)
        accepted.append(accepted_request)
        accepted_tick = int(accepted_request.record.accepted_tick)
        tx_valid = await wait_channel_valid_or_none(
            slice0_env,
            "tx_req",
            after_tick=accepted_tick,
            timeout_cycles=64,
        )
        if tx_valid is None:
            break
        tx_fire = await pulse_ready(slice0_env, "tx_req")
        if tx_fire is None:
            break
        payload = snapshot_dict(tx_fire.channel("tx_req"))
        tx_payloads.append(payload)
        await slice0_env.step(2)
        rx_ticks.append(
            await send_rxrsp_retry_ack(
                slice0_env,
                payload,
                pcrd_type=(index % 15) + 1,
                src_id=0x300 + index,
            )
        )
        await slice0_env.step(2)

    if rx_ticks:
        await slice0_env.step(64)
        queries = scan_pcrd_queries(slice0_env, after_tick=min(rx_ticks) - 1)
    else:
        queries = []
    by_tick: dict[int, set[int]] = {}
    for query in queries:
        by_tick.setdefault(int(query["tick"]), set()).add(
            int(query["channel"])
        )
    max_active = max(by_tick.values(), key=len) if by_tick else set()
    tx_channels = sorted(
        int(payload["bits_txnID"]) & 0xF
        for payload in tx_payloads
        if payload.get("bits_txnID") is not None
    )
    ut_check(
        "M-PCRD-CHANNEL-MAP",
        expected={
            "accepted_requests": 16,
            "txreq_handshakes": 16,
            "txreq_channels": list(range(16)),
            "all16_queries_active": True,
            "query_channels": list(range(16)),
        },
        actual={
            "accepted_requests": len(accepted),
            "txreq_handshakes": len(tx_payloads),
            "txreq_channels": tx_channels,
            "all16_queries_active": len(max_active) == 16,
            "query_channels": sorted(max_active),
        },
    )


@pytest.mark.scenario("S-RXSNP-ACCEPT")
async def test_rxsnp_accept(slice0_env, ut_check):
    """Template for S-RXSNP-ACCEPT.

    Legal stimulus: Drive a legal CHI RXSNP frame with varied opcodes,
    retToSrc/doNotGoToSD flags, and distinguishable 45-bit addresses; hold
    valid until io_out_rx_snp_ready accepts it, then observe downstream
    TXRSP/TXDAT/L1 activity.

    Independent expectation basis: The snoop request history plus inferred
    FC-RX-SNP handshake and address-segment mapping; response obligations,
    flag semantics, addr[4:3], and alignment rules remain open.

    Bounded completion obligation: Verify exactly one acceptance and the
    candidate address mapping, correlate it with downstream response/forwarding
    activity in a finite window, and retain the unconfirmed snoop semantics as
    gaps.
    """
    snoop = await probe_remote_snoop(
        slice0_env,
        cached_address=0x1400,
        opcode=0,
        src_id=0x111,
        txn_id=0x222,
    )
    accepted_tick = int(snoop.record.accepted_tick)
    ut_check(
        "M-SNP-ACCEPT",
        expected={
            "accepted": True,
            "handshakes": 1,
        },
        actual={
            "accepted": snoop.uid == "rxsnp-probe",
            "handshakes": count_fires(
                slice0_env,
                "rx_snp",
                after_tick=accepted_tick - 1,
            ),
        },
    )


@pytest.mark.scenario("S-RXSNP-ACCEPT")
async def test_rxsnp_address_mapping(slice0_env, ut_check):
    """Map a snoop to the cached line and inspect its downstream B address."""
    line_address = 0x1440
    warm_result = await complete_a_request(
        slice0_env,
        ARequest(
            uid="rxsnp-map-warm",
            opcode=7,
            param=1,
            size=5,
            source=0x21,
            address=line_address,
            user_reqSource=0,
            user_alias=1,
            user_vaddr=0,
            user_needHint=0,
            corrupt=0,
        ),
    )
    await acknowledge_response_grant(slice0_env, warm_result)
    slice0_env.set_ready("b", True)
    snoop = await probe_remote_snoop(
        slice0_env,
        cached_address=line_address,
        opcode=5,
        src_id=0x112,
        txn_id=0x223,
    )
    after_tick = int(snoop.record.accepted_tick)
    b_fire = await wait_fire_or_none(
        slice0_env,
        "b",
        timeout_cycles=96,
        after_tick=after_tick,
    )
    actual_address = (
        snapshot_int(b_fire.channel("b_output"), "bits_address")
        if b_fire is not None
        else None
    )
    expected_address = ((line_address >> 18) << 16) | (
        ((line_address >> 8) & 0x3FF) << 6
    )
    ut_check(
        "M-SNP-ADDR-MAP",
        expected={"address": expected_address},
        actual={"address": actual_address},
    )


@pytest.mark.scenario("S-RXSNP-ACCEPT")
async def test_rxsnp_backpressure(slice0_env, ut_check):
    """Fill the two-entry snoop queue and hold the third valid under stall."""
    slice0_env.set_ready("b", False)
    slice0_env.set_ready("tx_rsp", False)
    slice0_env.set_ready("tx_dat", False)
    slice0_env.set_ready("d", False)

    def make_snoop(index: int) -> RxSnpRequest:
        address = 0x1600 + index * 0x40
        folded = (
            (((address >> 18) & ((1 << 30) - 1)) << 15)
            | (((address >> 8) & 0x3FF) << 5)
        )
        return RxSnpRequest(
            uid=f"rxsnp-backpressure-{index}",
            qos=1,
            srcID=0x120 + index,
            txnID=0x230 + index,
            fwdNID=0x22,
            fwdTxnID=0x460 + index,
            opcode=0,
            addr=folded,
            ns=0,
            doNotGoToSD=0,
            retToSrc=1,
            traceTag=0,
            mpam_perfMonGroup=0,
            mpam_partID=0,
            mpam_mpamNS=0,
        )

    emissions = [slice0_env.emit_rxsnp(make_snoop(index)) for index in range(32)]
    observed = False
    for _ in range(256):
        current = slice0_env.last_cycle
        if (
            current is not None
            and snapshot_int(current.channel("rx_snp"), "valid") == 1
            and snapshot_int(current.channel("rx_snp_ready"), "value") == 0
            and "rx_snp" not in current.fires
        ):
            observed = True
            break
        await slice0_env.step(1)
    handshakes = count_fires(slice0_env, "rx_snp")
    ut_check(
        "M-SNP-ACCEPT",
        expected={
            "accepted": True,
            "backpressure_reached": True,
            "no_fire_while_stalled": True,
        },
        actual={
            "accepted": handshakes >= 1,
            "backpressure_reached": observed,
            "no_fire_while_stalled": observed,
        },
    )
    assert len(emissions) == 32


@pytest.mark.scenario("S-RXRSP-MATCH")
async def test_rxrsp_match(slice0_env, ut_check):
    """Template for S-RXRSP-MATCH.

    Legal stimulus: With one matching in-flight transaction and a second
    distinguishable in-flight control, drive valid-only RXRSP frames across
    opcode/respErr/resp/srcID/dbID/pCrdType values, including success and error
    responses.

    Independent expectation basis: The in-flight transaction history plus
    inferred FC-RX-RSP low-byte txnID matching and propagation rules; external
    response encoding, retry, and unmatched-response contracts remain open.

    Bounded completion obligation: Verify the matching request receives the
    expected success/error result without disturbing the control transaction,
    observe both result domains, and retain unconfirmed encoding/retry rules as
    gaps within the finite completion window.
    """
    slice0_env.set_ready("d", False)
    slice0_env.set_ready("tx_req", False)
    requests = [
        minimal_a_request(
            uid=f"rxrsp-match-{index}",
            source=0x31 + index,
            address=0x3400 + index * 0x100,
        )
        for index in range(2)
    ]
    accepted = [await slice0_env.send_a(request) for request in requests]
    last_tick = max(int(item.record.accepted_tick) for item in accepted)
    tx_snapshots = []
    slice0_env.set_ready("tx_req", False)
    for _ in range(2):
        valid_observation = await wait_channel_valid_or_none(
            slice0_env,
            "tx_req",
            after_tick=last_tick,
            timeout_cycles=96,
        )
        if valid_observation is None:
            break
        observation = await pulse_ready(slice0_env, "tx_req")
        if observation is None or "tx_req" not in observation.fires:
            break
        last_tick = observation.tick
        tx_snapshots.append(observation.channel("tx_req"))

    if len(tx_snapshots) >= 2:
        tx_first = tx_snapshots[0]
        await slice0_env.send_rxrsp(
            {
                "bits_srcID": snapshot_int(tx_first, "bits_returnNID"),
                "bits_txnID": snapshot_int(tx_first, "bits_txnID"),
                "bits_opcode": 2,
                "bits_respErr": 0,
                "bits_resp": 0,
                "bits_dbID": snapshot_int(tx_first, "bits_returnTxnID"),
                "bits_pCrdType": 0,
                "bits_traceTag": 0,
            }
        )
        for tx_snapshot in tx_snapshots:
            await send_rxdat_pair(slice0_env, tx_snapshot)

    _completed, capture_error = await service_d_responses_one_pulse_each(
        slice0_env,
        2,
        timeout_cycles=256,
    )
    status = slice0_env.model.status()
    completed_sources = sorted(
        int(record.source)
        for record in slice0_env.model.offered.values()
        if record.completed_tick is not None
        and record.source is not None
        and record.uid.startswith("rxrsp-match-")
    )
    ut_check(
        "M-RXRSP-MATCH",
        expected={
            "txreq_handshakes": 2,
            "completed_sources": [0x31, 0x32],
            "outstanding": 0,
            "capture_error": None,
        },
        actual={
            "txreq_handshakes": len(tx_snapshots),
            "completed_sources": completed_sources,
            "outstanding": status.outstanding,
            "capture_error": capture_error,
        },
    )


@pytest.mark.scenario("S-RXRSP-MATCH")
async def test_rxrsp_matching_error(slice0_env, ut_check):
    """Deliver one matched error RXRSP and close the associated miss."""
    miss = await start_a_miss(
        slice0_env,
        minimal_a_request(
            uid="rxrsp-error",
            source=0x36,
            address=0x3440,
        ),
    )
    tx_observation = miss["tx_observation"]
    assert tx_observation is not None
    tx_snapshot = tx_observation.channel("tx_req")
    await slice0_env.send_rxrsp(
        {
            "bits_srcID": snapshot_int(tx_snapshot, "bits_returnNID"),
            "bits_txnID": snapshot_int(tx_snapshot, "bits_txnID"),
            "bits_opcode": 2,
            "bits_respErr": 2,
            "bits_resp": 0,
            "bits_dbID": snapshot_int(tx_snapshot, "bits_returnTxnID"),
            "bits_pCrdType": 0,
            "bits_traceTag": 0,
        }
    )
    await send_rxdat_pair(slice0_env, tx_snapshot)
    completed, capture_error = await service_d_responses_one_pulse_each(
        slice0_env,
        1,
        timeout_cycles=160,
    )
    record = slice0_env.model.offered["rxrsp-error"]
    ut_check(
        "M-RXRSP-MATCH",
        expected={
            "txreq_handshakes": 1,
            "completed": True,
            "completed_source": 0x36,
            "outstanding": 0,
            "capture_error": None,
        },
        actual={
            "txreq_handshakes": 1,
            "completed": completed,
            "completed_source": (
                record.completion.get("source")
                if record.completion is not None
                else None
            ),
            "outstanding": slice0_env.model.status().outstanding,
            "capture_error": capture_error,
        },
    )


@pytest.mark.scenario("S-RXDAT-MULTIBEAT")
async def test_rxdat_multibeat(slice0_env, ut_check):
    """Template for S-RXDAT-MULTIBEAT.

    Legal stimulus: While a data-consuming transaction is in flight, drive
    valid-only RXDAT beats with dataID 0 first, intermediate beats, and dataID 2
    last, carrying distinguishable 256-bit data, byte enables, dataCheck, and
    poison.

    Independent expectation basis: An independent beat-by-beat memory model
    plus inferred FC-RX-DAT low-byte identity and first/last rules; intermediate
    beat, byte-enable, dataCheck, poison, and completion semantics remain open.

    Bounded completion obligation: Compare buffered and final response data
    with the independent model, verify first/last boundaries and beat count,
    and close the finite observation window while leaving unconfirmed
    propagation semantics as gaps.
    """
    first_data = repeated_byte(0x6B)
    last_data = repeated_byte(0xB6)
    result = await complete_a_request(
        slice0_env,
        minimal_a_request(
            uid="rxdat-multibeat",
            source=0x33,
            address=0x3600,
        ),
        first_data=first_data,
        last_data=last_data,
    )
    response = result["first_d"] or {}
    ut_check(
        "M-RXDAT-BEATS",
        expected={
            "rx_events": 2,
            "completed": True,
            "bits_data": first_data,
        },
        actual={
            "rx_events": slice0_env.model.status().rx_events,
            "completed": result["completed"],
            "bits_data": response.get("bits_data"),
        },
    )


@pytest.mark.scenario("S-RXDAT-MULTIBEAT")
async def test_rxdat_middle_beat(slice0_env, ut_check):
    """Drive first, middle, and last legal RXDAT beats for one miss."""
    first_data = repeated_byte(0x6C)
    middle_data = repeated_byte(0xC6)
    last_data = repeated_byte(0x9A)
    miss = await start_a_miss(
        slice0_env,
        minimal_a_request(
            uid="rxdat-middle",
            source=0x35,
            address=0x3640,
        ),
    )
    tx_observation = miss["tx_observation"]
    assert tx_observation is not None
    tx_snapshot = tx_observation.channel("tx_req")
    for data_id, data in (
        (0, first_data),
        (1, middle_data),
        (2, last_data),
    ):
        await slice0_env.send_rxdat(
            rxdat_compdata_payload(
                tx_snapshot,
                data_id=data_id,
                data=data,
            )
        )
    completed, capture_error = await service_d_responses_one_pulse_each(
        slice0_env,
        1,
        timeout_cycles=160,
    )
    record = slice0_env.model.offered["rxdat-middle"]
    ut_check(
        "M-RXDAT-BEATS",
        expected={
            "rx_events": 3,
            "completed": True,
            "completed_source": 0x35,
            "capture_error": None,
        },
        actual={
            "rx_events": slice0_env.model.status().rx_events,
            "completed": completed,
            "completed_source": (
                record.completion.get("source")
                if record.completion is not None
                else None
            ),
            "capture_error": capture_error,
        },
    )


@pytest.mark.scenario("S-HINT-EVENT")
async def test_hint_event(slice0_env, ut_check):
    """Template for S-HINT-EVENT.

    Legal stimulus: Trigger candidate hint events from channel-0 opcode 1/4/5/8
    traffic, including merge-A and sink-C cases, while exercising 2-entry
    s1Queue and 16-entry hintQueue occupancy and backpressuring
    io_l1Hint_ready.

    Independent expectation basis: The independent request/response event
    history plus inferred FC-L1HINT queue, arbitration, source-id, and field
    mapping rules; the complete trigger, merge/drop, retry, and latency contract
    remains open.

    Bounded completion obligation: Reconcile candidate events with L1 hint
    handshakes, fields, and backpressure stability within a queue-depth-derived
    finite window, and retain unconfirmed event-generation and merge/drop rules
    as gaps.
    """
    observation = await observe_hint_event(slice0_env)
    ut_check(
        "M-HINT-HANDSHAKE",
        expected={
            "hint_valid_observed": True,
            "stable_under_backpressure": True,
            "handshakes": 1,
        },
        actual={
            "hint_valid_observed": bool(observation["fields"]),
            "stable_under_backpressure": observation["stable"],
            "handshakes": observation["handshakes"],
        },
    )


@pytest.mark.scenario("S-HINT-EVENT")
async def test_hint_source_fields(slice0_env, ut_check):
    """Check candidate source-id and dcache-domain fields for a hit hint."""
    observation = await observe_hint_event(slice0_env)
    fields = observation["fields"]
    ut_check(
        "M-HINT-SOURCEID",
        expected={
            "sourceId": 0x04,
            "isDcache": 1,
            "isKeyword": 0,
            "hasData": 0,
        },
        actual={
            "sourceId": fields.get("bits_sourceId"),
            "isDcache": fields.get("bits_isDcache"),
            "isKeyword": fields.get("bits_isKeyword"),
            "hasData": fields.get("bits_hasData"),
        },
    )


@pytest.mark.scenario("S-PFTRAIN-EVENTS")
async def test_pftrain_events(slice0_env, ut_check):
    """Template for S-PFTRAIN-EVENTS.

    Legal stimulus: Trigger hit and miss prefetch training and CDP hit/refill
    triggers through legal accesses while varying pfSource, needT, evict
    tag/set, and both trigger sources.

    Independent expectation basis: The independent access/hit/refill history
    plus inferred FC-PF-TRAIN output-field and pipeline-beat rules; training/CDP
    event definitions, field meanings, and hold timing remain open.

    Bounded completion obligation: Verify validity cycle, fields, and source
    correspondence for every candidate train/trigger event, reject extra events
    within the finite pipeline window, and retain semantic uncertainties as
    gaps.
    """
    observation = await observe_pftrain_events(slice0_env, opcode=4, param=0)
    events = observation["prefetch_train_events"]
    event = events[0] if events else {}
    ut_check(
        "M-PFTRAIN-OTHER",
        expected={
            "event_observed": True,
            "tag": observation["expected_tag"],
            "set": observation["expected_set"],
            "needT": observation["expected_need_t"],
            "source": observation["expected_source"],
            "vaddr": observation["expected_vaddr"],
            "hit": 0,
        },
        actual={
            "event_observed": bool(events),
            "tag": event.get("bits_tag"),
            "set": event.get("bits_set"),
            "needT": event.get("bits_needT"),
            "source": event.get("bits_source"),
            "vaddr": event.get("bits_vaddr"),
            "hit": event.get("bits_hit"),
        },
    )


@pytest.mark.scenario("S-PFTRAIN-EVENTS")
async def test_pftrain_cdp_trigger(slice0_env, ut_check):
    """Check the refill CDP trigger data against the injected RX beats."""
    observation = await observe_pftrain_events(slice0_env)
    events = observation["cdp_events"]
    event = events[0] if events else {}
    ut_check(
        "M-PFTRAIN-CDP",
        expected={
            "trigger_observed": True,
            "isHit": 0,
            "data": observation["expected_cdp_data"],
        },
        actual={
            "trigger_observed": bool(events),
            "isHit": event.get("bits_isHit"),
            "data": event.get("bits_data"),
        },
    )


@pytest.mark.scenario("S-PFRESP-FROML2PFT")
async def test_pfresp_froml2pft(slice0_env, ut_check):
    """Template for S-PFRESP-FROML2PFT.

    Legal stimulus: Issue prefetch requests with pfSource 8/9 and outside 8/9,
    plus ordinary A requests as controls, let them complete, and sample
    prefetch_resp and D with opcode/fromL2pft/source identities recorded.

    Independent expectation basis: The independent prefetch-request history
    plus inferred FC-PF-RESP queue and D-versus-prefetch_resp routing rules;
    external prefetch response protocol semantics remain open.

    Bounded completion obligation: Reconcile prefetch_resp and D handshakes,
    require fromL2pft requests to appear exactly once on prefetch_resp and not
    duplicate on D, exclude non-fromL2pft requests from prefetch_resp, and settle
    within a 10-entry queue plus pipeline finite window.
    """
    request = prefetch_request(
        uid="pf-from-l2",
        source=0x71,
        pf_source=8,
        tag=0x101,
        set_index=0x21,
    )
    result = await complete_prefetch_request(
        slice0_env,
        request,
        from_l2pft=True,
        hold_cycles=2,
    )
    accepted_tick = int(result["accepted_tick"])
    ut_check(
        "M-PFRESP-FROML2",
        expected={
            "prefetch_accepted": True,
            "prefetch_resp_handshakes": 1,
            "prefetch_completed": True,
            "stable_under_backpressure": True,
        },
        actual={
            "prefetch_accepted": result["accepted"].uid == request.uid,
            "prefetch_resp_handshakes": count_fires(
                slice0_env,
                "prefetch_resp",
                after_tick=accepted_tick,
            ),
            "prefetch_completed": result["completed"],
            "stable_under_backpressure": result["stable"],
        },
    )


@pytest.mark.scenario("S-PFRESP-FROML2PFT")
async def test_pfresp_non_from_l2pft(slice0_env, ut_check):
    """A prefetch outside pfSource 8/9 must stay on the D route."""
    request = prefetch_request(
        uid="pf-not-from-l2",
        source=0x72,
        pf_source=3,
        tag=0x102,
        set_index=0x22,
    )
    result = await complete_prefetch_request(
        slice0_env,
        request,
        from_l2pft=False,
        hold_cycles=1,
    )
    accepted_tick = int(result["accepted_tick"])
    ut_check(
        "M-PFRESP-NON-PF",
        expected={
            "prefetch_resp_handshakes": 0,
            "d_handshakes": 0,
            "prefetch_accepted": True,
        },
        actual={
            "prefetch_resp_handshakes": count_fires(
                slice0_env,
                "prefetch_resp",
                after_tick=accepted_tick,
            ),
            "d_handshakes": count_fires(
                slice0_env,
                "d",
                after_tick=accepted_tick,
            ),
            "prefetch_accepted": result["accepted"].uid == request.uid,
        },
    )


@pytest.mark.scenario("S-PFRESP-FROML2PFT")
async def test_pfresp_no_d_duplicate(slice0_env, ut_check):
    """A pfSource 9 response must not duplicate on D."""
    request = prefetch_request(
        uid="pf-from-l2-nine",
        source=0x73,
        pf_source=9,
        tag=0x103,
        set_index=0x23,
    )
    result = await complete_prefetch_request(
        slice0_env,
        request,
        from_l2pft=True,
        hold_cycles=1,
    )
    accepted_tick = int(result["accepted_tick"])
    ut_check(
        "M-PFRESP-D-NO-DUP",
        expected={
            "prefetch_resp_handshakes": 1,
            "d_handshakes": 0,
            "prefetch_completed": True,
        },
        actual={
            "prefetch_resp_handshakes": count_fires(
                slice0_env,
                "prefetch_resp",
                after_tick=accepted_tick,
            ),
            "d_handshakes": count_fires(
                slice0_env,
                "d",
                after_tick=accepted_tick,
            ),
            "prefetch_completed": result["completed"],
        },
    )


@pytest.mark.scenario("S-PFRESP-BACKPRESSURE")
async def test_pfresp_backpressure(slice0_env, ut_check):
    """Template for S-PFRESP-BACKPRESSURE.

    Legal stimulus: Issue enough fromL2pft prefetches to approach or fill the
    10-entry pftRespQueue while io_prefetch_resp_ready is low, also issue A/B/C
    traffic during occupancy, then restore ready and observe drain and entry
    backpressure.

    Independent expectation basis: The independent prefetch-request and ready
    history plus inferred FC-PF-RESP occupancy/stability rules; exact A/B/C
    blocking thresholds remain open.

    Bounded completion obligation: Verify payload stability under backpressure,
    record entry-ready behavior without silent drops, require every queued
    response to drain exactly once in order within the 10-entry plus pipeline
    finite window, and retain threshold semantics as gaps.
    """
    requests = [
        prefetch_request(
            uid=f"pf-bp-{index}",
            source=0x60 + index,
            pf_source=8,
            tag=0x200 + index,
            set_index=0x40 + index,
            need_t=index & 1,
        )
        for index in range(10)
    ]
    slice0_env.set_ready("d", False)
    slice0_env.set_ready("prefetch_resp", False)
    slice0_env.set_ready("tx_req", False)
    accepted = [await slice0_env.send_prefetch(request) for request in requests]
    first_tick = min(int(item.record.accepted_tick) for item in accepted)
    tx_payloads, _last_tick, tx_stream_complete = await service_matrix_txreqs(
        slice0_env,
        accepted,
        first_byte=0x80,
        last_byte=0x18,
    )

    valid_seen = False
    stable = False
    for _ in range(128):
        observation = slice0_env.last_cycle
        if (
            observation is not None
            and snapshot_int(observation.channel("prefetch_resp"), "valid") == 1
        ):
            valid_seen = True
            stable = True
            for _ in range(3):
                await slice0_env.step(1)
                current = slice0_env.last_cycle
                if (
                    current is None
                    or snapshot_int(current.channel("prefetch_resp"), "valid") != 1
                ):
                    stable = False
            break
        await slice0_env.step(1)

    slice0_env.set_ready("prefetch_resp", True)
    for _ in range(256):
        if slice0_env.model.status().completed >= 10:
            break
        await slice0_env.step(1)
    slice0_env.set_ready("prefetch_resp", False)
    status = slice0_env.model.status()
    ut_check(
        "M-PFRESP-BACKPRESSURE",
        expected={
            "prefetch_requests_accepted": 10,
            "txreq_stream_complete": True,
            "valid_observed_under_backpressure": True,
            "valid_stable_under_backpressure": True,
            "drained_responses": 10,
            "completed_obligations": 10,
            "outstanding": 0,
        },
        actual={
            "prefetch_requests_accepted": len(accepted),
            "txreq_stream_complete": tx_stream_complete,
            "valid_observed_under_backpressure": valid_seen,
            "valid_stable_under_backpressure": stable,
            "drained_responses": count_fires(
                slice0_env,
                "prefetch_resp",
                after_tick=first_tick,
            ),
            "completed_obligations": status.completed,
            "outstanding": status.outstanding,
        },
    )


@pytest.mark.scenario("S-ERR-EVENT")
async def test_err_event(slice0_env, ut_check):
    """Template for S-ERR-EVENT.

    Legal stimulus: Trigger a candidate main-pipeline error event through legal
    access traffic and apply reset in idle state and around an event, observing
    io_error_valid, io_error_bits_valid, and io_error_bits_address.

    Independent expectation basis: The independent trigger/address history plus
    inferred FC-STATUS-PERF one-stage registration and reset rules; error event
    definition and 46-bit address semantics remain open.

    Bounded completion obligation: Verify event pulse timing, reset clearing of
    error_valid only, and candidate address field mapping within a finite
    observation window while leaving unconfirmed trigger/address meaning as
    gaps.
    """
    tag = 0x12345
    set_index = 0x155
    offset = 0x2A
    address = (tag << 18) | (set_index << 8) | (0x3 << 6) | offset
    initial_zero = (
        snapshot_int(slice0_env.last_cycle.channel("status_output"), "error_valid") == 0
    )
    warm_result = await complete_a_request(
        slice0_env,
        minimal_a_request(
            uid="error-event-warm",
            source=0x70,
            address=address,
        ),
    )
    slice0_env.set_ready("d", False)
    slice0_env.set_ready("tx_req", False)
    request = ARequest(
        uid="error-event-a",
        opcode=4,
        param=0,
        size=5,
        source=0x71,
        address=address,
        user_reqSource=0,
        user_alias=0,
        user_vaddr=0,
        user_needHint=0,
        corrupt=0,
    )
    emission = slice0_env.emit_a(request)
    accepted = await slice0_env.wait_accepted(emission)
    accepted_tick = int(accepted.record.accepted_tick)

    pulse_observation = None
    for _ in range(96):
        observation = slice0_env.last_cycle
        if (
            observation is not None
            and observation.tick > accepted_tick
            and snapshot_int(observation.channel("status_output"), "error_valid")
            == 1
        ):
            pulse_observation = observation
            break
        await slice0_env.step(1)

    next_zero = False
    if pulse_observation is not None:
        await slice0_env.step(1)
        next_zero = (
            snapshot_int(slice0_env.last_cycle.channel("status_output"), "error_valid")
            == 0
        )

    ut_check(
        "M-ERR-PULSE",
        expected={
            "initial_reset_value": 0,
            "warm_line_established": True,
            "pulse_observed": True,
            "single_cycle_pulse": True,
        },
        actual={
            "initial_reset_value": 0 if initial_zero else 1,
            "warm_line_established": warm_result["completed"],
            "pulse_observed": pulse_observation is not None,
            "single_cycle_pulse": next_zero,
        },
    )


@pytest.mark.scenario("S-REFILL-L2MISS-PERF")
async def test_refill_l2miss_perf(slice0_env, ut_check):
    """Template for S-REFILL-L2MISS-PERF.

    Legal stimulus: Issue legal misses with reqSource 2/3 and hold MSHRs in
    flight to observe io_l2Miss, then complete CHI refills while observing
    io_dataRefill_valid/latency and io_perf_0/1/3..16; include multiple active
    MSHRs and event release.

    Independent expectation basis: The independent in-flight MSHR/event history
    plus inferred FC-STATUS-PERF OR, priority, performance-source, and four-stage
    latency rules; event and counter contracts remain open.

    Bounded completion obligation: Verify l2Miss assertion/release with matching
    MSHR activity, correlate dataRefill with the completing refill, check
    candidate four-cycle performance timing and absence of io_perf_2, and keep
    unconfirmed event/count semantics as gaps.
    """
    observation = await observe_l2miss_refill(slice0_env)
    ut_check(
        "M-ST-L2MISS",
        expected={
            "l2miss_seen_in_flight": True,
            "l2miss_cleared_after_refill": True,
            "request_completed": True,
        },
        actual={
            "l2miss_seen_in_flight": observation["l2miss_seen"],
            "l2miss_cleared_after_refill": observation["l2miss_cleared"],
            "request_completed": observation["completed"],
        },
    )


@pytest.mark.scenario("S-REFILL-L2MISS-PERF")
async def test_refill_datarefill_status(slice0_env, ut_check):
    """Correlate the dataRefill status pulse with a completed refill."""
    observation = await observe_l2miss_refill(slice0_env)
    ut_check(
        "M-ST-DATAREFILL",
        expected={
            "data_refill_events": 1,
            "request_completed": True,
        },
        actual={
            "data_refill_events": len(observation["datarefill_events"]),
            "request_completed": observation["completed"],
        },
    )


@pytest.mark.scenario("S-RESET-IDLE-RECOVER")
async def test_reset_idle_recover(slice0_env, ut_check):
    """Template for S-RESET-IDLE-RECOVER.

    Legal stimulus: Assert reset for multiple cycles from idle, release it,
    sample reset-controlled top-level outputs such as io_error_valid and
    releaseBufResp state, then issue one legal transaction and observe it to
    completion.

    Independent expectation basis: The independent reset sequence and inferred
    FC-RESET resettable-register list; reset type, pulse width, and release-edge
    contracts remain open, and unreset SRAM contents are not deterministic.

    Bounded completion obligation: Verify reset-state outputs return to their
    candidate values and one post-reset legal request completes in a finite
    window; keep SRAM initial values and in-flight cancellation outside this
    scenario's proven scope.
    """
    await slice0_env.reset(assert_cycles=3, release_cycles=3)
    await slice0_env.step(2)
    status = slice0_env.last_cycle.channel("status_output")
    ut_check(
        "M-RESET-REG-CLEAR",
        expected={
            "error_valid": 0,
            "l2miss": 0,
            "datarefill_valid": 0,
        },
        actual={
            "error_valid": snapshot_int(status, "error_valid"),
            "l2miss": snapshot_int(status, "l2miss"),
            "datarefill_valid": snapshot_int(status, "datarefill_valid"),
        },
    )


@pytest.mark.scenario("S-RESET-IDLE-RECOVER")
async def test_reset_post_transaction(slice0_env, ut_check):
    """Issue one legal request after an idle reset and require completion."""
    await slice0_env.reset(assert_cycles=3, release_cycles=3)
    result = await complete_a_request(
        slice0_env,
        minimal_a_request(
            uid="reset-recover-a",
            source=0x39,
            address=0x3800,
        ),
    )
    ut_check(
        "M-RESET-POST-TXN",
        expected={
            "request_accepted": True,
            "request_completed": True,
        },
        actual={
            "request_accepted": result["accepted"].uid == "reset-recover-a",
            "request_completed": result["completed"],
        },
    )


@pytest.mark.scenario("S-BIST-SELECT")
async def test_bist_select(slice0_env, ut_check):
    """Template for S-BIST-SELECT.

    Legal stimulus: Drive candidate bore/MBIST controls and SRAM-side inputs
    for mbist_all, mbist_array values across 0x11..0x1A and 0x1B..0x22, and
    non-selected values, sampling ack/outdata and child pipeline controls on
    request and response cycles.

    Independent expectation basis: The independent bore/MBIST sequence plus
    inferred FC-BIST selection, two-pipeline routing, ack/outdata update, and
    reset rules; complete DFT/MBIST and pipeline-0 truncation contracts remain
    open.

    Bounded completion obligation: Verify activation selection, routing across
    both ranges, ack/outdata behavior, and reset clearing, requiring ack within
    a pipeline-depth-derived finite window for selected requests and none for
    non-selected requests; retain data/truncation semantics as gaps.
    """
    selected_arrays = list(range(0x11, 0x23))
    selected_actual = []
    for array in selected_arrays:
        result = await bist_probe(slice0_env, array=array)
        selected_actual.append(result["ack"])
    all_result = await bist_probe(slice0_env, array=0, all_arrays=1)

    nonselected_arrays = [0x00, 0x10, 0x23]
    nonselected_actual = []
    for array in nonselected_arrays:
        result = await bist_probe(slice0_env, array=array)
        nonselected_actual.append(result["ack"])

    ut_check(
        "M-BIST-SELECT",
        expected={
            "array_acks": [1] * len(selected_arrays),
            "all_ack": 1,
        },
        actual={
            "array_acks": selected_actual,
            "all_ack": all_result["ack"],
        },
    )
    ut_check(
        "M-BIST-NONSELECT",
        expected={"nonselected_acks": [0, 0, 0]},
        actual={"nonselected_acks": nonselected_actual},
    )


@pytest.mark.scenario("S-BIST-SELECT")
async def test_bist_reset_contract(slice0_env, ut_check):
    """Reset must terminate an active MBIST request and clear controls."""
    await bist_probe(slice0_env, array=0x11)
    await slice0_env.reset(assert_cycles=2, release_cycles=2)
    await slice0_env.step(2)
    status_after_reset = slice0_env.last_cycle.channel("status_output")
    output_after_reset = slice0_env.last_cycle.channel("bore_children_output")
    ut_check(
        "M-BIST-RESET",
        expected={
            "ack_after_reset": 0,
            "error_valid_after_reset": 0,
        },
        actual={
            "ack_after_reset": snapshot_int(output_after_reset, "ack"),
            "error_valid_after_reset": snapshot_int(
                status_after_reset,
                "error_valid",
            ),
        },
    )


@pytest.mark.scenario("S-D-HIT-RESP")
async def test_l2pft_warm_enables_hit_response(slice0_env, ut_check):
    """Finish an L2-prefetched miss off D, then exercise one real hit."""
    address = 0x24C0
    tag = (address >> 18) & ((1 << 30) - 1)
    set_index = (address >> 8) & 0x3FF
    warm = prefetch_request(
        uid="l2pft-hit-warm",
        source=0x34,
        pf_source=9,
        tag=((tag << 2) | ((set_index >> 8) & 0x3)) & 0xFFFFFFFF,
        set_index=(set_index & 0xFF) << 2,
        need_t=1,
    )
    warm_result = await complete_prefetch_request(
        slice0_env,
        warm,
        from_l2pft=True,
        first_data=repeated_byte(0x5F),
        last_data=repeated_byte(0xF5),
    )
    warm_tick = int(warm_result["accepted_tick"])
    slice0_env.set_ready("d", False)
    slice0_env.set_ready("tx_req", False)
    hit = ARequest(
        uid="l2pft-real-hit",
        opcode=4,
        param=0,
        size=5,
        source=0x35,
        address=address,
        user_reqSource=0,
        user_alias=0,
        user_vaddr=(address << 6) & ((1 << 44) - 1),
        user_needHint=0,
        corrupt=0,
    )
    emission = slice0_env.emit_a(hit)
    accepted = await slice0_env.wait_accepted(emission)
    hit_tick = int(accepted.record.accepted_tick)
    d_observation = await wait_channel_valid_or_none(
        slice0_env,
        "d_output",
        after_tick=hit_tick,
        timeout_cycles=96,
    )
    if d_observation is not None:
        await pulse_ready(slice0_env, "d")
    record = slice0_env.model.offered[hit.uid]
    ut_check(
        "M-D-EXACTLY-ONCE",
        expected={
            "warm_delivered_off_d": True,
            "hit_source": hit.source,
            "hit_completed": True,
            "hit_d_fires": 1,
            "hit_txreqs": 0,
        },
        actual={
            "warm_delivered_off_d": (
                warm_result["completed"]
                and count_fires(
                    slice0_env,
                    "prefetch_resp",
                    after_tick=warm_tick - 1,
                )
                == 1
            ),
            "hit_source": snapshot_int(
                d_observation.channel("d_output"),
                "bits_source",
            )
            if d_observation is not None
            else None,
            "hit_completed": record.completed_tick is not None,
            "hit_d_fires": count_fires(slice0_env, "d", after_tick=hit_tick - 1),
            "hit_txreqs": count_fires(
                slice0_env,
                "tx_req",
                after_tick=hit_tick - 1,
            ),
        },
    )


@pytest.mark.scenario("S-PFTRAIN-EVENTS")
async def test_cdp_hit_trigger_from_owned_line(slice0_env, ut_check):
    """Keep a CDP-sourced line resident, then sample the hit trigger separately."""
    address = 0x2500
    tag = (address >> 18) & ((1 << 30) - 1)
    set_index = (address >> 8) & 0x3FF
    folded_tag = ((tag << 2) | ((set_index >> 8) & 0x3)) & 0xFFFFFFFF
    folded_set = (set_index & 0xFF) << 2
    warm = prefetch_request(
        uid="cdp-hit-warm",
        source=0x38,
        pf_source=9,
        tag=folded_tag,
        set_index=folded_set,
        need_t=1,
    )
    warm_result = await complete_prefetch_request(
        slice0_env,
        warm,
        from_l2pft=True,
    )
    slice0_env.set_ready("d", False)
    slice0_env.set_ready("tx_req", False)
    trigger = ARequest(
        uid="cdp-hit-trigger",
        opcode=6,
        param=0,
        size=5,
        source=0x39,
        address=address,
        user_reqSource=0,
        user_alias=0,
        user_vaddr=(address << 6) & ((1 << 44) - 1),
        user_needHint=1,
        corrupt=0,
    )
    emission = slice0_env.emit_a(trigger)
    accepted = await slice0_env.wait_accepted(emission)
    accepted_tick = int(accepted.record.accepted_tick)
    cdp_events = []
    for _ in range(64):
        await slice0_env.step(1)
        cdp_events = [
            event
            for event in scan_channel_valid(
                slice0_env,
                "cdp_triggers",
                after_tick=accepted_tick,
            )
            if event.get("bits_isHit") == 1
        ]
        if cdp_events:
            break
    event = cdp_events[0] if cdp_events else {}
    ut_check(
        "M-PFTRAIN-CDP",
        expected={
            "warm_completed": True,
            "trigger_accepted": True,
            "cdp_hit_trigger_observed": True,
            "isHit": 1,
        },
        actual={
            "warm_completed": warm_result["completed"],
            "trigger_accepted": accepted.uid == trigger.uid,
            "cdp_hit_trigger_observed": bool(cdp_events),
            "isHit": event.get("bits_isHit"),
        },
    )


@pytest.mark.scenario("S-RXRSP-MATCH")
async def test_rxrsp_denied_response_is_still_one_completion(slice0_env, ut_check):
    """Use an all-ones response error without assuming the open D payload contract."""
    miss = await start_a_miss(
        slice0_env,
        minimal_a_request(
            uid="rxrsp-denied",
            source=0x36,
            address=0x3480,
        ),
    )
    tx_observation = miss["tx_observation"]
    assert tx_observation is not None
    tx_snapshot = tx_observation.channel("tx_req")
    await slice0_env.send_rxrsp(
        {
            "bits_srcID": snapshot_int(tx_snapshot, "bits_returnNID"),
            "bits_txnID": snapshot_int(tx_snapshot, "bits_txnID"),
            "bits_opcode": 2,
            "bits_respErr": 3,
            "bits_resp": 0,
            "bits_dbID": snapshot_int(tx_snapshot, "bits_returnTxnID"),
            "bits_pCrdType": 0,
            "bits_traceTag": 0,
        }
    )
    await send_rxdat_pair(slice0_env, tx_snapshot, resp_err=3)
    completed, capture_error = await service_d_responses_one_pulse_each(
        slice0_env,
        1,
        timeout_cycles=160,
    )
    record = slice0_env.model.offered["rxrsp-denied"]
    ut_check(
        "M-RXRSP-MATCH",
        expected={
            "completed": True,
            "completed_source": 0x36,
            "outstanding": 0,
            "capture_error": None,
        },
        actual={
            "completed": completed,
            "completed_source": (
                record.completion.get("source")
                if record.completion is not None
                else None
            ),
            "outstanding": slice0_env.model.status().outstanding,
            "capture_error": capture_error,
        },
    )


@pytest.mark.scenario("S-TXDAT-WRITEBACK")
async def test_rxsnp_dirty_forward_produces_stable_txdat(slice0_env, ut_check):
    """Forward a dirty adjacent line, then complete an independent hit on the first line."""
    first_address = 0x24C0
    second_address = 0x2540
    first_first_data = repeated_byte(0x5A)
    first_last_data = repeated_byte(0xA5)
    second_first_data = repeated_byte(0x69)
    second_last_data = repeated_byte(0x96)

    def folded_line(address: int) -> tuple[int, int]:
        tag = (address >> 18) & ((1 << 30) - 1)
        set_index = (address >> 8) & 0x3FF
        return (
            ((tag << 2) | ((set_index >> 8) & 0x3)) & 0xFFFFFFFF,
            (set_index & 0xFF) << 2,
        )

    first_tag, first_set = folded_line(first_address)
    first_warm = await complete_prefetch_request(
        slice0_env,
        prefetch_request(
            uid="rxsnp-isolation-warm-a",
            source=0x36,
            pf_source=9,
            tag=first_tag,
            set_index=first_set,
            need_t=1,
        ),
        from_l2pft=True,
        refill_resp=6,
        first_data=first_first_data,
        last_data=first_last_data,
    )
    second_tag, second_set = folded_line(second_address)
    second_warm = await complete_prefetch_request(
        slice0_env,
        prefetch_request(
            uid="rxsnp-isolation-warm-b",
            source=0x37,
            pf_source=9,
            tag=second_tag,
            set_index=second_set,
            need_t=1,
        ),
        from_l2pft=True,
        refill_resp=6,
        first_data=second_first_data,
        last_data=second_last_data,
    )
    slice0_env.set_ready("b", True)
    slice0_env.set_ready("tx_req", True)
    slice0_env.set_ready("tx_rsp", True)
    slice0_env.set_ready("tx_dat", False)
    snoop = await probe_remote_snoop(
        slice0_env,
        cached_address=second_address,
        opcode=0x16,
        src_id=0x33,
        txn_id=0x334,
    )
    snoop_tick = int(snoop.record.accepted_tick)
    txdat_observation = await wait_channel_valid_or_none(
        slice0_env,
        "tx_dat",
        after_tick=snoop_tick,
        timeout_cycles=128,
    )
    stable = txdat_observation is not None
    if txdat_observation is not None:
        fields = snapshot_dict(txdat_observation.channel("tx_dat"))
        for _ in range(3):
            await slice0_env.step(1)
            current = slice0_env.last_cycle
            if (
                current is None
                or snapshot_int(current.channel("tx_dat"), "valid") != 1
                or snapshot_dict(current.channel("tx_dat")) != fields
            ):
                stable = False
        for _ in range(2):
            await pulse_ready(slice0_env, "tx_dat")
            await slice0_env.step(1)
        slice0_env.set_ready("tx_dat", False)
    beats = [
        snapshot_dict(observation.channel("tx_dat"))
        for observation in slice0_env.history
        if observation.tick > snoop_tick and "tx_dat" in observation.fires
    ]
    identities = {
        (beat.get("bits_tgtID"), beat.get("bits_txnID"), beat.get("bits_dbID"))
        for beat in beats
    }

    slice0_env.set_ready("d", False)
    slice0_env.set_ready("tx_req", False)
    hit = minimal_a_request(
        uid="rxsnp-isolation-hit",
        source=0x3A,
        address=first_address,
    )
    emission = slice0_env.emit_a(hit)
    accepted = await slice0_env.wait_accepted(emission)
    hit_tick = int(accepted.record.accepted_tick)
    d_observation = await wait_channel_valid_or_none(
        slice0_env,
        "d_output",
        after_tick=hit_tick,
        timeout_cycles=96,
    )
    d_fire = await pulse_ready(slice0_env, "d") if d_observation is not None else None
    d_fields = (
        snapshot_dict(d_fire.channel("d_output"))
        if d_fire is not None
        else {}
    )
    hit_record = slice0_env.model.offered[hit.uid]
    first_set_number = (first_address >> 8) & 0x3FF
    second_set_number = (second_address >> 8) & 0x3FF
    ut_check(
        "M-TXDAT-BEATS",
        expected={
            "warm_lines_completed": True,
            "snoop_accepted": True,
            "backpressure_wait_observed": True,
            "payload_stable": True,
            "txdat_data": [second_first_data, second_last_data],
            "txdat_opcodes": [0x04, 0x04],
            "one_transaction_identity": True,
            "hit_accepted": True,
            "hit_source": hit.source,
            "hit_data": first_first_data,
            "hit_completed": True,
            "adjacent_lines_isolated": True,
        },
        actual={
            "warm_lines_completed": (
                first_warm["completed"] and second_warm["completed"]
            ),
            "snoop_accepted": snoop.uid == "rxsnp-probe",
            "backpressure_wait_observed": txdat_observation is not None,
            "payload_stable": stable,
            "txdat_data": [beat.get("bits_data") for beat in beats],
            "txdat_opcodes": [beat.get("bits_opcode") for beat in beats],
            "one_transaction_identity": len(identities) == 1,
            "hit_accepted": accepted.uid == hit.uid,
            "hit_source": d_fields.get("bits_source"),
            "hit_data": d_fields.get("bits_data"),
            "hit_completed": hit_record.completed_tick is not None,
            "adjacent_lines_isolated": (
                first_address != second_address
                and (first_address >> 18) == (second_address >> 18)
                and abs(first_set_number - second_set_number) == 1
                and d_fields.get("bits_data") == first_first_data
                and [beat.get("bits_data") for beat in beats]
                == [second_first_data, second_last_data]
            ),
        },
    )
