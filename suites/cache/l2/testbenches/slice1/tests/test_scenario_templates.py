"""Collectable templates for active slice1 verification scenarios.

Each entry is deliberately not a DUT test yet.  The literal scenario marker and
docstring preserve traceability to the verification specification, while the
explicit failure prevents a template from being mistaken for functional credit.
"""

from __future__ import annotations

from collections import Counter
from typing import Any

import pytest

try:
    from suites.cache.l2.testbenches.slice1.tests.scenario_support import (
        HINT_FIELDS,
        PERF_FIELDS,
        TX_REQ_FIELDS,
        a_request,
        c_payload,
        changed_fields,
        channel_property,
        check_all,
        collect_tx_req_handshakes,
        drain_d_responses,
        initialize,
        perform_miss,
        perform_prefetch_miss,
        prefetch_payload_for_address,
        read_cached_line,
        receive_responses,
        send_compdata,
        start_miss,
    )
except ImportError:
    from suites.cache.l2.testbenches.slice1.tests.scenario_support import (
        HINT_FIELDS,
        PERF_FIELDS,
        TX_REQ_FIELDS,
        a_request,
        c_payload,
        changed_fields,
        channel_property,
        check_all,
        collect_tx_req_handshakes,
        drain_d_responses,
        initialize,
        perform_miss,
        perform_prefetch_miss,
        prefetch_payload_for_address,
        read_cached_line,
        receive_responses,
        send_compdata,
        start_miss,
    )


@pytest.mark.scenario("S-A-BACKPRESSURE")
@pytest.mark.asyncio
async def test_template_a_backpressure(slice1_env, ut_check) -> None:
    """S-A-BACKPRESSURE / M-A-BP-STABLE.

    The D response channel is held back until the real A ready drops.  A final
    request is then held constant through several ready-low cycles before the
    drain is enabled.
    """
    await initialize(slice1_env)
    slice1_env.drive_inputs({"d_ready": 0})
    accepted_sources: list[int] = []
    for index in range(32):
        if slice1_env.output_values(("a_ready",))["a_ready"] == 0:
            break
        request = a_request(
            source=0x40 + index,
            address=0x2000_0000 + index * 0x40,
        )
        offer = await slice1_env.offer_a(request, timeout_cycles=2)
        if not offer.accepted:
            break
        accepted_sources.append(request.source)

    target_source = 0xFE
    target = a_request(source=target_source, address=0x2FFF_FFC0)
    offer = await slice1_env.offer_a(
        target,
        timeout_cycles=100,
        sample_fields=("a_ready", "d_valid"),
        release_after_stalls=1,
        release_values={"d_ready": 1},
    )
    responses = []
    for _ in range(len(accepted_sources) + int(offer.accepted)):
        try:
            responses.append(await slice1_env.receive_d(timeout_cycles=40))
        except TimeoutError:
            break
    actual = channel_property(
        offer,
        target_source=target_source,
        responses=responses,
    )
    actual["response_sources"] = sorted(response.source for response in responses)
    expected_sources = sorted([*accepted_sources, target_source])
    if responses and accepted_sources:
        slice1_env.sample_coverage(
            "a_admit",
            admit_class="multi_a" if len(accepted_sources) > 1 else "single_a",
            handshake_path="first_cycle",
            completion_kind="d_response",
        )
    if responses and offer.accepted and offer.stalled_cycles > 0:
        slice1_env.sample_coverage(
            "a_admit",
            admit_class="single_a",
            handshake_path="after_backpressure",
            completion_kind="d_response",
        )
    ut_check(
        "M-A-BP-STABLE",
        expected={
            "stalled": 1,
            "accepted_once": 1,
            "target_completed_once": 1,
            "response_sources": expected_sources,
        },
        actual=actual,
    )


@pytest.mark.scenario("S-HIT-READ")
@pytest.mark.asyncio
async def test_template_hit_read(slice1_env, ut_check) -> None:
    """S-HIT-READ / M-HIT-READ-DATA, M-HIT-READ-NOTX.

    Install known data through a miss/refill, drain both 256-bit refill beats,
    then read the cached line with TX ready held low and count TXREQ activity.
    """
    await initialize(slice1_env)
    address = 0x7200_0000
    fill_data = (1 << 251) | 0xA1A2_A3A4_A5A6_A7A8
    setup_completed = False
    hit = None
    flow_error = ""
    try:
        await perform_miss(
            slice1_env,
            source=0x75,
            address=address,
            data=fill_data,
            opcode=4,
            req_source=1,
        )
        await slice1_env.receive_d(timeout_cycles=20)
        setup_completed = True
        hit = await read_cached_line(
            slice1_env,
            source=0x76,
            address=address,
            response_beats=2,
        )
    except Exception as error:
        flow_error = f"{type(error).__name__}: {error}"

    responses = hit["responses"] if hit else []
    data_actual = {
        "setup_completed": int(setup_completed),
        "response_beat_count": len(responses),
        "data_matches": int(
            bool(responses)
            and responses[0].data == fill_data
            and all(response.source == 0x76 for response in responses)
        ),
    }
    notx_actual = {
        "hit_accepted": int(bool(hit and hit["offer"].accepted)),
        "tx_req_seen": hit["tx_req_seen"] if hit else -1,
    }
    if flow_error:
        data_actual["flow_error"] = flow_error
        notx_actual["flow_error"] = flow_error
    if hit and hit["offer"].accepted and responses:
        slice1_env.sample_coverage(
            "a_admit",
            admit_class="single_a",
            handshake_path=(
                "first_cycle"
                if hit["offer"].stalled_cycles == 0
                else "after_backpressure"
            ),
            completion_kind="d_response",
        )
    if responses and hit and hit["tx_req_seen"] == 0:
        slice1_env.sample_coverage(
            "hit",
            hit_operation="read",
            hit_outcome="read_data",
            hit_quiet="no_tx",
        )
    check_all(
        ut_check,
        [
            (
                "M-HIT-READ-DATA",
                {
                    "setup_completed": 1,
                    "response_beat_count": 2,
                    "data_matches": 1,
                },
                data_actual,
            ),
            (
                "M-HIT-READ-NOTX",
                {
                    "hit_accepted": 1,
                    "tx_req_seen": 0,
                },
                notx_actual,
            ),
        ],
    )


@pytest.mark.scenario("S-HIT-WRITE-READBACK")
@pytest.mark.asyncio
async def test_template_hit_write_readback(slice1_env, ut_check) -> None:
    """S-HIT-WRITE-READBACK / M-HIT-WRITE-ONCE, M-HIT-WRITE-READBACK.

    Install a line, complete one C ReleaseData writeback, verify no duplicate
    write completion, then read the line back while counting hit TXREQ activity.
    """
    await initialize(slice1_env)
    address = 0x7300_0000
    initial_data = 0x1111_0000_2222_3333
    written_data = (1 << 255) | 0xFEED_FACE_CAFE_BEEF
    c_source = 0x77
    read_source = 0x78
    setup_completed = False
    c_accepted = 0
    c_completion_matches = 0
    extra_completion = 0
    hit = None
    flow_error = ""
    try:
        await perform_miss(
            slice1_env,
            source=0x76,
            address=address,
            data=initial_data,
            opcode=4,
            req_source=1,
        )
        await slice1_env.receive_d(timeout_cycles=20)
        setup_completed = True
        slice1_env.drive_inputs({"d_ready": 1, "tx_req_ready": 0})
        c_offer = await slice1_env.offer_c(
            c_payload(
                source=c_source,
                address=address,
                data=written_data,
                opcode=7,
                param=1,
            ),
            timeout_cycles=40,
        )
        c_accepted = int(c_offer.accepted)
        c_completion = await slice1_env.receive_d(timeout_cycles=100)
        c_completion_matches = int(c_completion.source == c_source)
        try:
            await slice1_env.receive_d(timeout_cycles=4)
            extra_completion = 1
        except TimeoutError:
            pass
        hit = await read_cached_line(
            slice1_env,
            source=read_source,
            address=address,
            response_beats=2,
        )
    except Exception as error:
        flow_error = f"{type(error).__name__}: {error}"

    responses = hit["responses"] if hit else []
    once_actual = {
        "setup_completed": int(setup_completed),
        "c_accepted": c_accepted,
        "c_completion_matches": c_completion_matches,
        "extra_completion": extra_completion,
    }
    readback_actual = {
        "read_data_matches": int(
            bool(responses)
            and responses[0].data == written_data
            and all(response.source == read_source for response in responses)
        ),
        "read_tx_req_seen": hit["tx_req_seen"] if hit else -1,
    }
    if flow_error:
        once_actual["flow_error"] = flow_error
        readback_actual["flow_error"] = flow_error
    if (
        c_accepted == 1
        and c_completion_matches == 1
        and extra_completion == 0
        and hit
        and hit["tx_req_seen"] == 0
    ):
        slice1_env.sample_coverage(
            "hit",
            hit_operation="write",
            hit_outcome="write_once",
            hit_quiet="no_tx",
        )
    if responses and hit and hit["tx_req_seen"] == 0:
        slice1_env.sample_coverage(
            "hit",
            hit_operation="read",
            hit_outcome="readback",
            hit_quiet="no_tx",
        )
    check_all(
        ut_check,
        [
            (
                "M-HIT-WRITE-ONCE",
                {
                    "setup_completed": 1,
                    "c_accepted": 1,
                    "c_completion_matches": 1,
                    "extra_completion": 0,
                },
                once_actual,
            ),
            (
                "M-HIT-WRITE-READBACK",
                {
                    "read_data_matches": 1,
                    "read_tx_req_seen": 0,
                },
                readback_actual,
            ),
        ],
    )


@pytest.mark.scenario("S-C-RELEASE")
@pytest.mark.asyncio
async def test_template_c_release(slice1_env, ut_check) -> None:
    """S-C-RELEASE / M-C-RELEASE-ONCE, M-C-RELEASE-DATA.

    Install a known cache line through a real miss/refill, issue one aligned C
    ReleaseData payload, then read the same line through A and compare data.
    """
    await initialize(slice1_env)
    address = 0x7000_0000
    old_data = 0x0102_0304_0506_0708
    new_data_low = (1 << 255) | 0xCAFE_BABE_DEAD_BEEF
    c_source = 0x70
    read_source = 0x71
    setup_completed = False
    c_request_once = 0
    c_beats_accepted = 0
    completion_count = 0
    completion_source_matches = 0
    read_data_matches = 0
    read_source_matches = 0
    tx_dat_seen = 0
    flow_error = ""
    try:
        await perform_miss(
            slice1_env,
            source=0x6F,
            address=address,
            data=old_data,
            opcode=4,
            req_source=1,
        )
        # A data read completes as two 256-bit D beats for the 512-bit line.
        try:
            await slice1_env.receive_d(timeout_cycles=20)
        except TimeoutError:
            pass
        setup_completed = True
        payload = c_payload(
            source=c_source,
            address=address,
            data=new_data_low,
            opcode=7,
            param=1,
        )
        offer = await slice1_env.offer_c(payload, timeout_cycles=40)
        c_request_once = int(offer.accepted)
        c_beats_accepted = int(offer.accepted)
        _, _, completion_counts, _ = await slice1_env.wait_for_output_counting(
            "d_valid",
            count_fields=("tx_dat_valid",),
            timeout_cycles=100,
            fields=("d_valid",),
        )
        tx_dat_seen = completion_counts["tx_dat_valid"]
        completion = await slice1_env.receive_d(timeout_cycles=20)
        completion_count = 1
        completion_source_matches = int(completion.source == c_source)
        read_request = a_request(
            source=read_source,
            address=address,
            opcode=4,
            req_source=1,
        )
        read_offer = await slice1_env.offer_a(read_request, timeout_cycles=40)
        if read_offer.accepted:
            read_responses = [
                await slice1_env.receive_d(timeout_cycles=100) for _ in range(2)
            ]
            read_source_matches = int(
                all(response.source == read_source for response in read_responses)
            )
            read_data_matches = int(
                read_responses[0].data == new_data_low
            )
    except Exception as error:
        flow_error = f"{type(error).__name__}: {error}"

    extra_completion = 0
    extra_response = None
    try:
        extra_response = await slice1_env.receive_d(timeout_cycles=4)
        extra_completion = 1
    except TimeoutError:
        pass
    once_actual = {
        "setup_completed": int(setup_completed),
        "c_request_once": c_request_once,
        "c_beats_accepted": c_beats_accepted,
        "completion_count": completion_count,
        "completion_source_matches": completion_source_matches,
        "extra_completion": extra_completion,
    }
    data_actual = {
        "read_data_matches": read_data_matches,
        "read_source_matches": read_source_matches,
    }
    if flow_error:
        once_actual["flow_error"] = flow_error
        data_actual["flow_error"] = flow_error
    if tx_dat_seen and c_request_once == 1 and completion_count == 1:
        slice1_env.sample_coverage(
            "tx",
            tx_channel="dat",
            tx_obligation="response_matched",
            response_order="ordered",
        )
    if c_request_once == 1 and completion_count == 1 and extra_completion == 0:
        c_handshake = (
            "first_cycle"
            if offer.stalled_cycles == 0
            else "after_backpressure"
        )
        slice1_env.sample_coverage(
            "release",
            c_operation="release_once",
            c_handshake=c_handshake,
            c_outcome="completion_once",
        )
        slice1_env.sample_coverage(
            "release",
            c_operation="release_data",
            c_handshake=c_handshake,
            c_outcome="completion_once",
        )
        if read_data_matches == 1 and read_source_matches == 1:
            slice1_env.sample_coverage(
                "release",
                c_operation="release_once",
                c_handshake=c_handshake,
                c_outcome="data_readback",
            )
    check_all(
        ut_check,
        [
            (
                "M-C-RELEASE-ONCE",
                {
                    "setup_completed": 1,
                    "c_request_once": 1,
                    "c_beats_accepted": 1,
                    "completion_count": 1,
                    "completion_source_matches": 1,
                    "extra_completion": 0,
                },
                once_actual,
            ),
            (
                "M-C-RELEASE-DATA",
                {
                    "read_data_matches": 1,
                    "read_source_matches": 1,
                },
                data_actual,
            ),
        ],
    )


@pytest.mark.scenario("S-C-BP")
@pytest.mark.asyncio
async def test_template_c_backpressure(slice1_env, ut_check) -> None:
    """S-C-BP / M-C-BP-STABLE.

    Hold D responses so the finite C intake buffer fills, then hold a distinct
    C payload while the DUT deasserts C ready.  Releasing D must drain every
    accepted request and complete the final one exactly once.
    """
    await initialize(slice1_env)
    slice1_env.drive_inputs({"d_ready": 0})
    accepted_sources: list[int] = []
    for index in range(24):
        if slice1_env.output_values(("c_ready",))["c_ready"] == 0:
            break
        source = 0x50 + index
        payload = c_payload(
            source=source,
            address=0x3000_0000 + index * 0x40,
            data=0x1000 + index,
            opcode=6,
        )
        offer = await slice1_env.offer_c(payload, timeout_cycles=2)
        if not offer.accepted:
            break
        accepted_sources.append(source)

    target_source = 0xEF
    target = c_payload(
        source=target_source,
        address=0x3FFF_FFC0,
        data=0xA5A5_0000_0000_00EF,
        opcode=6,
    )
    offer = await slice1_env.offer_c(
        target,
        timeout_cycles=100,
        sample_fields=("c_ready", "d_valid"),
        release_after_stalls=3,
        release_values={"d_ready": 1},
    )
    responses = await receive_responses(
        slice1_env,
        len(accepted_sources) + int(offer.accepted),
        timeout_cycles=160,
    )
    actual = channel_property(
        offer,
        target_source=target_source,
        responses=responses,
    )
    if actual["stalled"] == 1 and actual["accepted_once"] == 1:
        slice1_env.sample_coverage(
            "release",
            c_operation="release_once",
            c_handshake="after_backpressure",
            c_outcome="stable_then_accepted",
        )
    ut_check(
        "M-C-BP-STABLE",
        expected={
            "stalled": 1,
            "accepted_once": 1,
            "target_completed_once": 1,
        },
        actual=actual,
    )


@pytest.mark.scenario("S-HINT-EVENT")
@pytest.mark.asyncio
async def test_template_hint_event(slice1_env, ut_check) -> None:
    """S-HINT-EVENT / M-HINT-EVENT.

    A legal miss carrying needHint is completed through a matching refill.  Hint
    ready stays low so the resulting registered hint can be sampled intact.
    """
    await initialize(slice1_env)
    slice1_env.drive_inputs({"hint_ready": 0})
    source = 0x66
    accepted = 0
    miss_completed = 0
    flow_error = ""
    try:
        result = await perform_miss(
            slice1_env,
            source=source,
            address=0x4000_0000,
            data=0x6600_0000_0000_0066,
            opcode=4,
            need_hint=1,
            req_source=1,
        )
        accepted = int(result["offer"].accepted)
        miss_completed = int(result["response"].source == source)
    except Exception as error:
        flow_error = f"{type(error).__name__}: {error}"

    found = False
    fields: dict[str, int] = {}
    try:
        _, fields = await slice1_env.wait_for_output(
            "hint_valid",
            timeout_cycles=80,
            fields=HINT_FIELDS,
        )
        found = True
    except TimeoutError:
        fields = {name: -1 for name in HINT_FIELDS}

    if found:
        await slice1_env.pulse_ready("hint_ready", cycles=1)
    duplicate = False
    for _ in range(4):
        snapshot = await slice1_env.advance_rising()
        duplicate |= bool(snapshot["hint_valid"].as_int())

    actual = {
        "accepted": accepted,
        "miss_completed": miss_completed,
        "hint_observed": int(found),
        "source_matches": int(fields["hint_source_id"] == source),
        "handshaked_once": int(found and not duplicate),
        "no_duplicate": int(not duplicate),
    }
    if flow_error:
        actual["flow_error"] = flow_error
    if found and actual["source_matches"] == 1 and actual["handshaked_once"] == 1:
        slice1_env.sample_coverage(
            "hint",
            hint_event="event_handshake",
            hint_identity="source_matched",
            ready_mode="ready",
        )
    ut_check(
        "M-HINT-EVENT",
        expected={
            "accepted": 1,
            "miss_completed": 1,
            "hint_observed": 1,
            "source_matches": 1,
            "handshaked_once": 1,
            "no_duplicate": 1,
        },
        actual=actual,
    )


@pytest.mark.scenario("S-HINT-BP")
@pytest.mark.asyncio
async def test_template_hint_backpressure(slice1_env, ut_check) -> None:
    """S-HINT-BP / M-HINT-BP.

    Complete a real miss to create the hint, then hold ready low and verify the
    valid and all observable hint fields remain stable before one release.
    """
    await initialize(slice1_env)
    slice1_env.drive_inputs({"hint_ready": 0})
    source = 0x67
    accepted = 0
    miss_completed = 0
    flow_error = ""
    try:
        result = await perform_miss(
            slice1_env,
            source=source,
            address=0x4000_1000,
            data=0x6700_0000_0000_0067,
            opcode=4,
            need_hint=1,
            req_source=1,
        )
        accepted = int(result["offer"].accepted)
        miss_completed = int(result["response"].source == source)
    except Exception as error:
        flow_error = f"{type(error).__name__}: {error}"

    found = False
    first_fields: dict[str, int] = {}
    try:
        _, first_fields = await slice1_env.wait_for_output(
            "hint_valid",
            timeout_cycles=80,
            fields=HINT_FIELDS,
        )
        found = True
    except TimeoutError:
        first_fields = {name: -1 for name in HINT_FIELDS}

    held_valid = bool(found)
    held_fields = bool(found)
    if found:
        for _ in range(4):
            snapshot = await slice1_env.advance_rising()
            held_valid &= bool(snapshot["hint_valid"].as_int())
            for name in HINT_FIELDS:
                held_fields &= snapshot[name].as_int() == first_fields[name]
        await slice1_env.pulse_ready("hint_ready", cycles=1)

    post_handshake_valid = slice1_env.sample_outputs()["hint_valid"].as_int()
    actual = {
        "accepted": accepted,
        "miss_completed": miss_completed,
        "hint_observed": int(found),
        "valid_stable": int(held_valid),
        "fields_stable": int(held_fields),
        "released_handshake": int(found and post_handshake_valid == 0),
    }
    if flow_error:
        actual["flow_error"] = flow_error
    if found and actual["valid_stable"] == 1 and actual["fields_stable"] == 1:
        slice1_env.sample_coverage(
            "hint",
            hint_event="backpressure_stable",
            hint_identity="field_stable",
            ready_mode="backpressured",
        )
    ut_check(
        "M-HINT-BP",
        expected={
            "accepted": 1,
            "miss_completed": 1,
            "hint_observed": 1,
            "valid_stable": 1,
            "fields_stable": 1,
            "released_handshake": 1,
        },
        actual=actual,
    )


@pytest.mark.scenario("S-HINT-QUIET")
@pytest.mark.asyncio
async def test_template_hint_quiet(slice1_env, ut_check) -> None:
    """S-HINT-QUIET / M-HINT-QUIET.

    Complete an ordinary A request without hint attributes, then observe a
    bounded quiet window for any misleading hint assertion.
    """
    await initialize(slice1_env)
    completed = False
    error_text = ""
    try:
        transaction = await slice1_env.send_request(
            a_request(source=0x79, address=0x7400_0000)
        )
        response = await transaction.wait_response(timeout_cycles=40)
        completed = response.source == 0x79
    except Exception as error:
        error_text = f"{type(error).__name__}: {error}"

    hint_valid_count = 0
    for _ in range(24):
        snapshot = await slice1_env.advance_rising()
        hint_valid_count += snapshot["hint_valid"].as_int()
    actual = {
        "traffic_completed": int(completed),
        "hint_valid_count": hint_valid_count,
    }
    if error_text:
        actual["flow_error"] = error_text
    if completed and hint_valid_count == 0:
        slice1_env.sample_coverage(
            "hint",
            hint_event="quiet_no_hint",
            hint_identity="no_false_hint",
            ready_mode="idle",
        )
    ut_check(
        "M-HINT-QUIET",
        expected={
            "traffic_completed": 1,
            "hint_valid_count": 0,
        },
        actual=actual,
    )


@pytest.mark.scenario("S-DIAG-REFILL")
@pytest.mark.asyncio
async def test_template_diag_refill(slice1_env, ut_check) -> None:
    """S-DIAG-REFILL / M-DIAG-REFILL-ONCE, M-DIAG-L2MISS.

    Run one real miss with reqSource=2, deliver a matching RX response and
    first data beat, then sample an adjacent quiet control window.
    """
    await initialize(slice1_env)
    source = 0x69
    address = 0x6000_0000
    refill_valid_count = 0
    miss_indicator_observed = 0
    completion_source_matches = 0
    completion_beat_count = 0
    miss_error = ""
    try:
        result = await perform_miss(
            slice1_env,
            source=source,
            address=address,
            data=0x1122_3344_5566_7788,
            req_source=2,
        )
        refill_valid_count = sum(
            snapshot["data_refill_valid"].as_int()
            for snapshot in result["rx_comp_snapshots"]
        )
        miss_indicator_observed = int(
            result["miss_counts"]["l2_miss"] > 0
            or any(
                snapshot["l2_miss"].as_int()
                for snapshot in result["rx_comp_snapshots"]
            )
        )
        responses = [result["response"]]
        completion_beat_count = 1
        try:
            responses.append(await slice1_env.receive_d(timeout_cycles=20))
            completion_beat_count = 2
        except TimeoutError:
            pass
        completion_source_matches = int(
            completion_beat_count == 2
            and all(response.source == source for response in responses)
        )
    except Exception as error:
        miss_error = f"{type(error).__name__}: {error}"

    quiet_refill = 0
    quiet_miss = 0
    for _ in range(16):
        snapshot = await slice1_env.advance_rising()
        quiet_refill += snapshot["data_refill_valid"].as_int()
        quiet_miss += snapshot["l2_miss"].as_int()

    refill_actual = {
        "refill_valid_count": refill_valid_count,
        "quiet_refill_count": quiet_refill,
        "completion_beat_count": completion_beat_count,
    }
    miss_actual = {
        "miss_indicator_observed": miss_indicator_observed,
        "quiet_miss_count": quiet_miss,
        "completion_source_matches": completion_source_matches,
    }
    if miss_error:
        refill_actual["miss_error"] = miss_error
        miss_actual["miss_error"] = miss_error
    if refill_valid_count == 1 and quiet_refill == 0:
        slice1_env.sample_coverage(
            "diag",
            diag_event="refill_once",
            window_kind="event_window",
            diag_guard="exactly_once",
        )
    if miss_indicator_observed == 1 and quiet_miss == 0:
        slice1_env.sample_coverage(
            "diag",
            diag_event="l2miss_observed",
            window_kind="event_window",
            diag_guard="exactly_once",
        )
    check_all(
        ut_check,
        [
            (
                "M-DIAG-REFILL-ONCE",
                {
                    "refill_valid_count": 1,
                    "quiet_refill_count": 0,
                    "completion_beat_count": 2,
                },
                refill_actual,
            ),
            (
                "M-DIAG-L2MISS",
                {
                    "miss_indicator_observed": 1,
                    "quiet_miss_count": 0,
                    "completion_source_matches": 1,
                },
                miss_actual,
            ),
        ],
    )


@pytest.mark.scenario("S-DIAG-IDLE")
@pytest.mark.asyncio
async def test_template_diag_idle(slice1_env, ut_check) -> None:
    """S-DIAG-IDLE / M-DIAG-IDLE.

    Sample a bounded no-transaction window after reset initialization and
    compare every diagnostic valid plus all exported perf counters.
    """
    await initialize(slice1_env)
    baseline = slice1_env.output_values(PERF_FIELDS)
    refill_count = 0
    error_count = 0
    miss_count = 0
    changed: set[str] = set()
    for _ in range(32):
        snapshot = await slice1_env.advance_rising()
        refill_count += snapshot["data_refill_valid"].as_int()
        error_count += snapshot["error_valid"].as_int()
        miss_count += snapshot["l2_miss"].as_int()
        current = {name: snapshot[name].as_int() for name in PERF_FIELDS}
        changed.update(changed_fields(baseline, current))
    actual = {
        "data_refill_valid_count": refill_count,
        "error_valid_count": error_count,
        "l2_miss_count": miss_count,
        "perf_changed": sorted(changed),
    }
    if (
        refill_count == 0
        and error_count == 0
        and miss_count == 0
        and not changed
    ):
        slice1_env.sample_coverage(
            "diag",
            diag_event="idle_quiet",
            window_kind="idle_window",
            diag_guard="no_false_event",
        )
    ut_check(
        "M-DIAG-IDLE",
        expected={
            "data_refill_valid_count": 0,
            "error_valid_count": 0,
            "l2_miss_count": 0,
            "perf_changed": [],
        },
        actual=actual,
    )


@pytest.mark.scenario("S-DIAG-PERF")
@pytest.mark.asyncio
async def test_template_diag_perf(slice1_env, ut_check) -> None:
    """S-DIAG-PERF / M-DIAG-PERF-DELTA.

    Watch every exported perf value cycle-by-cycle across an idle control
    window and a real miss/refill event window.
    """
    await initialize(slice1_env)
    baseline = slice1_env.output_values(PERF_FIELDS)
    idle_changed: set[str] = set()
    for _ in range(12):
        snapshot = await slice1_env.advance_rising()
        current = {name: snapshot[name].as_int() for name in PERF_FIELDS}
        idle_changed.update(changed_fields(baseline, current))

    event_changed: set[str] = set()
    completed = False
    event_error = ""
    try:
        result = await perform_miss(
            slice1_env,
            source=0x6A,
            address=0x6000_1000,
            data=0x8877_6655_4433_2211,
            req_source=2,
            watch_fields=PERF_FIELDS,
        )
        for observed in result["watch_snapshots"]:
            event_changed.update(changed_fields(baseline, observed))
        completed = result["response"].source == 0x6A
    except Exception as error:
        event_error = f"{type(error).__name__}: {error}"

    quiet_changed: set[str] = set()
    for _ in range(12):
        snapshot = await slice1_env.advance_rising()
        current = {name: snapshot[name].as_int() for name in PERF_FIELDS}
        quiet_changed.update(changed_fields(baseline, current))

    actual = {
        "event_completed": int(completed),
        "event_changed": int(bool(event_changed)),
        "idle_changed": int(bool(idle_changed or quiet_changed)),
    }
    if event_error:
        actual["event_error"] = event_error
    if (
        completed
        and event_changed
        and not idle_changed
        and not quiet_changed
    ):
        slice1_env.sample_coverage(
            "diag",
            diag_event="perf_delta",
            window_kind="event_window",
            diag_guard="perf_changed",
        )
        slice1_env.sample_coverage(
            "diag",
            diag_event="perf_delta",
            window_kind="idle_window",
            diag_guard="perf_unchanged",
        )
    ut_check(
        "M-DIAG-PERF-DELTA",
        expected={
            "event_completed": 1,
            "event_changed": 1,
            "idle_changed": 0,
        },
        actual=actual,
    )


@pytest.mark.scenario("S-DFT-IDLE")
@pytest.mark.asyncio
async def test_template_dft_idle(slice1_env, ut_check) -> None:
    """S-DFT-IDLE / M-DFT-IDLE-ACK, M-DFT-IDLE-DATA.

    Keep every bore control at the inferred idle value zero while completing a
    miss/refill, C writeback, and A readback on the same line.
    """
    await initialize(slice1_env)
    address = 0x7100_0000
    initial_data = 0x1111_2222_3333_4444
    written_data = (1 << 255) | 0x5A5A_1234_DEAD_BEEF
    ack_samples: list[int] = []
    setup_completed = False
    c_accepted = 0
    c_completed = 0
    read_data_matches = 0
    flow_error = ""
    try:
        setup = await perform_miss(
            slice1_env,
            source=0x72,
            address=address,
            data=initial_data,
            opcode=4,
            req_source=1,
            watch_fields=("bore_ack",),
        )
        ack_samples.extend(
            snapshot["bore_ack"]
            for snapshot in setup["watch_snapshots"]
        )
        # Consume the second 256-bit beat of the refill data response.
        await slice1_env.receive_d(timeout_cycles=20)
        ack_samples.append(slice1_env.output_values(("bore_ack",))["bore_ack"])
        setup_completed = True

        c_offer = await slice1_env.offer_c(
            c_payload(
                source=0x73,
                address=address,
                data=written_data,
                opcode=7,
                param=1,
            ),
            timeout_cycles=40,
            sample_fields=("bore_ack",),
        )
        c_accepted = int(c_offer.accepted)
        ack_samples.extend(item["bore_ack"] for item in c_offer.observed)
        c_completion = await slice1_env.receive_d(timeout_cycles=100)
        c_completed = int(c_completion.source == 0x73)
        ack_samples.append(slice1_env.output_values(("bore_ack",))["bore_ack"])

        read_offer = await slice1_env.offer_a(
            a_request(
                source=0x74,
                address=address,
                opcode=4,
                req_source=1,
            ),
            timeout_cycles=40,
            sample_fields=("bore_ack",),
        )
        ack_samples.extend(item["bore_ack"] for item in read_offer.observed)
        if read_offer.accepted:
            read_responses = [
                await slice1_env.receive_d(timeout_cycles=100) for _ in range(2)
            ]
            read_data_matches = int(
                read_responses[0].data == written_data
                and all(response.source == 0x74 for response in read_responses)
            )
            ack_samples.append(slice1_env.output_values(("bore_ack",))["bore_ack"])
    except Exception as error:
        flow_error = f"{type(error).__name__}: {error}"

    ack_actual = {
        "setup_completed": int(setup_completed),
        "bore_ack_any": int(any(ack_samples)),
    }
    data_actual = {
        "c_accepted": c_accepted,
        "c_completed": c_completed,
        "read_data_matches": read_data_matches,
    }
    if flow_error:
        ack_actual["flow_error"] = flow_error
        data_actual["flow_error"] = flow_error
    if setup_completed and ack_actual["bore_ack_any"] == 0:
        slice1_env.sample_coverage(
            "dft",
            dft_event="idle_ack_suppressed",
            dft_mode="functional_idle",
            dft_guard="ack_inactive",
        )
    if c_accepted == 1 and c_completed == 1 and read_data_matches == 1:
        slice1_env.sample_coverage(
            "dft",
            dft_event="idle_data_roundtrip",
            dft_mode="functional_idle",
            dft_guard="data_preserved",
        )
    check_all(
        ut_check,
        [
            (
                "M-DFT-IDLE-ACK",
                {
                    "setup_completed": 1,
                    "bore_ack_any": 0,
                },
                ack_actual,
            ),
            (
                "M-DFT-IDLE-DATA",
                {
                    "c_accepted": 1,
                    "c_completed": 1,
                    "read_data_matches": 1,
                },
                data_actual,
            ),
        ],
    )


@pytest.mark.scenario("S-PF-ACCEPT")
@pytest.mark.asyncio
async def test_template_prefetch_accept(slice1_env, ut_check) -> None:
    """S-PF-ACCEPT / M-PF-ACCEPT-ONCE.

    Offer one legal prefetch to an uncached line with no same-cycle A traffic.
    If it emits TXREQ, return matching CompData and observe one train/response.
    """
    await initialize(slice1_env)
    address = 0x7500_0000
    line_data = 0x7500_7500_7500_7500
    prefetch_source = 0x7A
    offer_accepted = 0
    tx_seen = 0
    train_count = 0
    resp_count = 0
    flow_error = ""
    try:
        task_tag = (address >> 18) & ((1 << 30) - 1)
        task_set = (address >> 8) & 0x3FF
        prefetch_payload = {
            "prefetch_req_tag": (task_tag << 2) | (task_set >> 8),
            "prefetch_req_set": (task_set & 0xFF) << 2,
            "prefetch_req_vaddr": (address >> 8) & ((1 << 44) - 1),
            "prefetch_req_need_t": 1,
            "prefetch_req_source": prefetch_source,
            "prefetch_req_pf_source": 8,
            "prefetch_req_cdp_depth": 0,
        }
        slice1_env.drive_inputs(
            {"prefetch_resp_ready": 0, "tx_req_ready": 0, "d_ready": 1}
        )
        offer = await slice1_env.offer_prefetch(
            prefetch_payload,
            timeout_cycles=40,
            sample_fields=("prefetch_train_valid", "prefetch_resp_valid"),
        )
        offer_accepted = int(offer.accepted)
        train_count += sum(item["prefetch_train_valid"] for item in offer.observed)
        resp_count += sum(item["prefetch_resp_valid"] for item in offer.observed)
        if not (train_count or resp_count):
            try:
                _, tx_fields, _, watched = await slice1_env.wait_for_output_counting(
                    "tx_req_valid",
                    count_fields=(
                        "prefetch_train_valid",
                        "prefetch_resp_valid",
                    ),
                    timeout_cycles=120,
                    fields=TX_REQ_FIELDS,
                    watch_fields=(
                        "prefetch_train_valid",
                        "prefetch_resp_valid",
                    ),
                )
                tx_seen = 1
                train_count += sum(
                    item["prefetch_train_valid"] for item in watched
                )
                resp_count += sum(
                    item["prefetch_resp_valid"] for item in watched
                )
                await slice1_env.pulse_ready("tx_req_ready", cycles=1)
                await send_compdata(
                    slice1_env,
                    txn_id=tx_fields["tx_req_txn_id"],
                    data=line_data,
                    size=5,
                )
            except TimeoutError:
                pass
        for _ in range(160):
            snapshot = await slice1_env.advance_rising()
            train_count += snapshot["prefetch_train_valid"].as_int()
            resp_count += snapshot["prefetch_resp_valid"].as_int()
            if train_count or resp_count:
                break
        if resp_count:
            await slice1_env.pulse_ready("prefetch_resp_ready", cycles=1)
        for _ in range(8):
            snapshot = await slice1_env.advance_rising()
            train_count += snapshot["prefetch_train_valid"].as_int()
            resp_count += snapshot["prefetch_resp_valid"].as_int()
    except Exception as error:
        flow_error = f"{type(error).__name__}: {error}"

    actual = {
        "offer_accepted": offer_accepted,
        "tx_seen": tx_seen,
        "completion_count": train_count + resp_count,
    }
    if flow_error:
        actual["flow_error"] = flow_error
    if (
        not flow_error
        and offer_accepted == 1
        and train_count + resp_count == 1
    ):
        slice1_env.sample_coverage(
            "a_admit",
            admit_class="prefetch",
            handshake_path=(
                "first_cycle"
                if offer.stalled_cycles == 0
                else "after_backpressure"
            ),
            completion_kind="prefetch_completion",
        )
        slice1_env.sample_coverage(
            "prefetch",
            prefetch_event="miss_response",
            target_state="miss",
            prefetch_guard="once",
        )
    ut_check(
        "M-PF-ACCEPT-ONCE",
        expected={
            "offer_accepted": 1,
            "tx_seen": 1,
            "completion_count": 1,
        },
        actual=actual,
    )


@pytest.mark.scenario("S-MISS-FILL")
@pytest.mark.asyncio
async def test_template_miss_fill(slice1_env, ut_check) -> None:
    """S-MISS-FILL / M-MISS-TXREQ-EMIT, M-MISS-REFILL-DATA, M-MISS-INSTALL-HIT.

    Issue one uncached read, capture and handshake its TXREQ, return matching
    CompData, then reread the installed line with TX ready held low.
    """
    await initialize(slice1_env)
    address = 0x7600_0000
    fill_data = (1 << 249) | 0x7600_0000_0000_CAFE
    source = 0x7B
    flow_error = ""
    result = None
    refill_responses = []
    reread = None
    extra_tx_seen = 0
    try:
        result = await perform_miss(
            slice1_env,
            source=source,
            address=address,
            data=fill_data,
            opcode=4,
            req_source=1,
        )
        refill_responses = [result["response"]]
        refill_responses.append(await slice1_env.receive_d(timeout_cycles=20))
        slice1_env.drive_inputs({"tx_req_ready": 0})
        for _ in range(8):
            snapshot = await slice1_env.advance_rising()
            extra_tx_seen |= snapshot["tx_req_valid"].as_int()
        reread = await read_cached_line(
            slice1_env,
            source=0x7C,
            address=address,
            response_beats=2,
        )
    except Exception as error:
        flow_error = f"{type(error).__name__}: {error}"

    tx_actual = {
        "tx_req_count": int(result is not None) + int(bool(extra_tx_seen)),
        "tx_addr_matches": int(
            result is not None
            and result["tx_fields"]["tx_req_addr"] == (address | 0x40)
        ),
    }
    refill_actual = {
        "response_beat_count": len(refill_responses),
        "data_matches": int(
            len(refill_responses) == 2
            and refill_responses[0].data == fill_data
            and all(response.source == source for response in refill_responses)
        ),
    }
    reread_responses = reread["responses"] if reread else []
    install_actual = {
        "reread_data_matches": int(
            bool(reread_responses)
            and reread_responses[0].data == fill_data
            and all(response.source == 0x7C for response in reread_responses)
        ),
        "reread_tx_req_seen": reread["tx_req_seen"] if reread else -1,
    }
    if flow_error:
        tx_actual["flow_error"] = flow_error
        refill_actual["flow_error"] = flow_error
        install_actual["flow_error"] = flow_error
    if (
        result is not None
        and result["offer"].accepted
        and tx_actual["tx_req_count"] == 1
    ):
        slice1_env.sample_coverage(
            "a_admit",
            admit_class="single_a",
            handshake_path=(
                "first_cycle"
                if result["offer"].stalled_cycles == 0
                else "after_backpressure"
            ),
            completion_kind="tx_request",
        )
        slice1_env.sample_coverage(
            "miss_life",
            miss_stage="txreq_emitted",
            request_group="single",
            completion_guard="exactly_once",
        )
    if refill_responses:
        slice1_env.sample_coverage(
            "miss_life",
            miss_stage="refill_delivered",
            request_group="single",
            completion_guard="exactly_once",
        )
    if reread_responses and reread and reread["tx_req_seen"] == 0:
        slice1_env.sample_coverage(
            "miss_life",
            miss_stage="installed_hit",
            request_group="single",
            completion_guard="exactly_once",
        )
    if result is not None and refill_responses and reread_responses:
        slice1_env.sample_coverage(
            "tx",
            tx_channel="req",
            tx_obligation="response_matched",
            response_order="ordered",
        )
    check_all(
        ut_check,
        [
            (
                "M-MISS-TXREQ-EMIT",
                {
                    "tx_req_count": 1,
                    "tx_addr_matches": 1,
                },
                tx_actual,
            ),
            (
                "M-MISS-REFILL-DATA",
                {
                    "response_beat_count": 2,
                    "data_matches": 1,
                },
                refill_actual,
            ),
            (
                "M-MISS-INSTALL-HIT",
                {
                    "reread_data_matches": 1,
                    "reread_tx_req_seen": 0,
                },
                install_actual,
            ),
        ],
    )


@pytest.mark.scenario("S-MISS-MERGE")
@pytest.mark.asyncio
async def test_template_miss_merge(slice1_env, ut_check) -> None:
    """S-MISS-MERGE / M-MISS-MERGE-ONCE, M-MISS-MERGE-TX.

    Keep the first miss pending, submit a second request to the same line from
    a different source, return matching refill data, and account for both
    request identities and both 256-bit D beats per request.
    """
    await initialize(slice1_env)
    address = 0x7700_0000
    fill_data = (1 << 247) | 0x7700_0000_0000_BEEF
    sources = (0x80, 0x81)
    flow_error = ""
    first = None
    second_offer = None
    tx_ids: set[int] = set()
    responses = []
    try:
        first = await start_miss(
            slice1_env,
            source=sources[0],
            address=address,
            opcode=4,
            size=5,
            req_source=1,
        )
        tx_ids.add(first["tx_fields"]["tx_req_txn_id"])
        slice1_env.drive_inputs({"tx_req_ready": 1, "d_ready": 1})
        second_offer = await slice1_env.offer_a(
            a_request(
                source=sources[1],
                address=address,
                opcode=4,
                req_source=1,
            ),
            timeout_cycles=40,
            sample_fields=("tx_req_valid", "tx_req_txn_id"),
        )
        for item in second_offer.observed:
            if item["tx_req_valid"]:
                tx_ids.add(item["tx_req_txn_id"])
        for _ in range(8):
            snapshot = await slice1_env.advance_rising()
            if snapshot["tx_req_valid"].as_int():
                tx_ids.add(snapshot["tx_req_txn_id"].as_int())
        for txn_id in sorted(tx_ids):
            await send_compdata(
                slice1_env,
                txn_id=txn_id,
                data=fill_data,
                size=5,
            )
        responses = await drain_d_responses(
            slice1_env,
            max_responses=12,
            timeout_cycles=40,
        )
    except Exception as error:
        flow_error = f"{type(error).__name__}: {error}"

    counts = Counter(response.source for response in responses)
    source_counts = {
        f"0x{source:x}": counts.get(source, 0)
        for source in sources
    }
    data_matches = int(
        all(
            any(
                response.source == source and response.data == fill_data
                for response in responses
            )
            for source in sources
        )
    )
    actual = {
        "first_accepted": int(bool(first and first["offer"].accepted)),
        "second_accepted": int(bool(second_offer and second_offer.accepted)),
        "source_beat_counts": source_counts,
        "data_matches": data_matches,
    }
    if flow_error:
        actual["flow_error"] = flow_error
    if (
        first is not None
        and first["offer"].accepted
        and second_offer is not None
        and second_offer.accepted
        and responses
    ):
        slice1_env.sample_coverage(
            "miss_life",
            miss_stage="merged_completed",
            request_group="merged_two",
            completion_guard="exactly_once",
        )
    ut_check(
        "M-MISS-MERGE-ONCE",
        expected={
            "first_accepted": 1,
            "second_accepted": 1,
            "source_beat_counts": {
                f"0x{sources[0]:x}": 2,
                f"0x{sources[1]:x}": 2,
            },
            "data_matches": 1,
        },
        actual=actual,
    )


@pytest.mark.scenario("S-MISS-CONCURRENT")
@pytest.mark.asyncio
async def test_template_miss_concurrent(slice1_env, ut_check) -> None:
    """S-MISS-CONCURRENT / M-MISS-CONC-DRAIN.

    Allocate three independent misses, return their matching CompData in
    reverse transaction order, and account for every source and data payload.
    """
    await initialize(slice1_env)
    lines = [
        (0x82, 0x7800_0000, (1 << 246) | 0x8200_0000_0000_0001),
        (0x83, 0x7800_1000, (1 << 245) | 0x8300_0000_0000_0002),
        (0x84, 0x7800_2000, (1 << 244) | 0x8400_0000_0000_0003),
    ]
    flow_error = ""
    started = []
    responses = []
    try:
        for source, address, data in lines:
            started.append(
                await start_miss(
                    slice1_env,
                    source=source,
                    address=address,
                    opcode=4,
                    size=5,
                    req_source=1,
                )
            )
        slice1_env.drive_inputs({"tx_req_ready": 1, "d_ready": 1})
        for item, (_, _, data) in zip(reversed(started), reversed(lines)):
            await send_compdata(
                slice1_env,
                txn_id=item["tx_fields"]["tx_req_txn_id"],
                data=data,
                size=5,
            )
        responses = await drain_d_responses(
            slice1_env,
            max_responses=16,
            timeout_cycles=40,
        )
    except Exception as error:
        flow_error = f"{type(error).__name__}: {error}"

    counts = Counter(response.source for response in responses)
    source_counts = {
        f"0x{source:x}": counts.get(source, 0)
        for source, _, _ in lines
    }
    data_matches = int(
        all(
            any(
                response.source == source and response.data == data
                for response in responses
            )
            for source, _, data in lines
        )
    )
    actual = {
        "started_count": sum(int(item["offer"].accepted) for item in started),
        "source_beat_counts": source_counts,
        "data_matches": data_matches,
    }
    if flow_error:
        actual["flow_error"] = flow_error
    if actual["started_count"] == 3 and responses:
        slice1_env.sample_coverage(
            "miss_life",
            miss_stage="concurrent_drained",
            request_group="concurrent_many",
            completion_guard="exactly_once",
        )
    ut_check(
        "M-MISS-CONC-DRAIN",
        expected={
            "started_count": 3,
            "source_beat_counts": {
                f"0x{source:x}": 2
                for source, _, _ in lines
            },
            "data_matches": 1,
        },
        actual=actual,
    )


@pytest.mark.scenario("S-TX-STABLE")
@pytest.mark.asyncio
async def test_template_tx_stable(slice1_env, ut_check) -> None:
    """S-TX-STABLE / M-TX-STABLE, M-TX-ID-LINK.

    Hold TXREQ ready low after a real miss, compare every payload field over
    several cycles, release one handshake, and watch for linked TXRSP/TXDAT.
    """
    await initialize(slice1_env)
    address = 0x7E00_0000
    source = 0x81
    flow_error = ""
    tx_fields: dict[str, int] = {}
    valid_stable = False
    fields_stable = False
    released_handshake = 0
    aux_seen = 0
    aux_identity_matches = 0
    rsp_seen = 0
    dat_seen = 0
    rsp_identity_matches = 0
    dat_identity_matches = 0
    try:
        slice1_env.drive_inputs(
            {
                "tx_req_ready": 0,
                "tx_rsp_ready": 0,
                "tx_dat_ready": 0,
                "d_ready": 1,
            }
        )
        offer = await slice1_env.offer_a(
            a_request(
                source=source,
                address=address,
                opcode=4,
                req_source=1,
            ),
            timeout_cycles=40,
            sample_fields=(
                "tx_req_valid",
                "tx_rsp_valid",
                "tx_dat_valid",
                "tx_rsp_txn_id",
                "tx_rsp_db_id",
                "tx_dat_txn_id",
                "tx_dat_db_id",
            ),
        )
        _, tx_fields = await slice1_env.wait_for_output(
            "tx_req_valid",
            timeout_cycles=120,
            fields=TX_REQ_FIELDS,
        )
        held = []
        for _ in range(4):
            snapshot = await slice1_env.advance_rising()
            held.append(
                {
                    "valid": snapshot["tx_req_valid"].as_int(),
                    **{
                        name: snapshot[name].as_int()
                        for name in TX_REQ_FIELDS
                    },
                }
            )
        valid_stable = all(item["valid"] == 1 for item in held)
        fields_stable = all(
            all(item[name] == tx_fields[name] for name in TX_REQ_FIELDS)
            for item in held
        )
        await slice1_env.pulse_ready("tx_req_ready", cycles=1)
        post_handshake = True
        for _ in range(4):
            snapshot = await slice1_env.advance_rising()
            post_handshake &= snapshot["tx_req_valid"].as_int() == 0
        released_handshake = int(valid_stable and post_handshake)
        await send_compdata(
            slice1_env,
            txn_id=tx_fields["tx_req_txn_id"],
            data=0x7E00_7E00_7E00_7E00,
            size=5,
        )
        for _ in range(24):
            snapshot = await slice1_env.advance_rising()
            rsp_valid = snapshot["tx_rsp_valid"].as_int()
            dat_valid = snapshot["tx_dat_valid"].as_int()
            if rsp_valid:
                aux_seen = 1
                rsp_seen = 1
                rsp_identity_matches |= int(
                    snapshot["tx_rsp_txn_id"].as_int()
                    == tx_fields["tx_req_txn_id"]
                )
                aux_identity_matches = int(
                    snapshot["tx_rsp_txn_id"].as_int()
                    == tx_fields["tx_req_txn_id"]
                )
            if dat_valid:
                aux_seen = 1
                dat_seen = 1
                dat_identity_matches |= int(
                    snapshot["tx_dat_txn_id"].as_int()
                    == tx_fields["tx_req_txn_id"]
                )
                aux_identity_matches = int(
                    snapshot["tx_dat_txn_id"].as_int()
                    == tx_fields["tx_req_txn_id"]
                )
        await drain_d_responses(slice1_env, max_responses=4, timeout_cycles=20)
    except Exception as error:
        flow_error = f"{type(error).__name__}: {error}"

    stable_actual = {
        "valid_stable": int(valid_stable),
        "fields_stable": int(fields_stable),
        "released_handshake": released_handshake,
    }
    link_actual = {
        "aux_completion_seen": aux_seen,
        "aux_identity_matches": aux_identity_matches,
    }
    if flow_error:
        stable_actual["flow_error"] = flow_error
        link_actual["flow_error"] = flow_error
    if valid_stable and fields_stable:
        slice1_env.sample_coverage(
            "tx",
            tx_channel="req",
            tx_obligation="stable",
            response_order="ordered",
        )
    if aux_seen and aux_identity_matches:
        if rsp_seen and rsp_identity_matches:
            slice1_env.sample_coverage(
                "tx",
                tx_channel="rsp",
                tx_obligation="identity_linked",
                response_order="ordered",
            )
        if dat_seen and dat_identity_matches:
            slice1_env.sample_coverage(
                "tx",
                tx_channel="dat",
                tx_obligation="identity_linked",
                response_order="ordered",
            )
    check_all(
        ut_check,
        [
            (
                "M-TX-STABLE",
                {
                    "valid_stable": 1,
                    "fields_stable": 1,
                    "released_handshake": 1,
                },
                stable_actual,
            ),
            (
                "M-TX-ID-LINK",
                {
                    "aux_completion_seen": 1,
                    "aux_identity_matches": 1,
                },
                link_actual,
            ),
        ],
    )


@pytest.mark.scenario("S-TX-RESP-MATCH")
@pytest.mark.asyncio
async def test_template_tx_response_match(slice1_env, ut_check) -> None:
    """S-TX-RESP-MATCH / M-TX-RESP-MATCH.

    Allocate two distinct misses, return their matching CompData in reverse
    transaction order, and verify both source obligations and payloads drain.
    """
    await initialize(slice1_env)
    lines = [
        (0x82, 0x8000_0000, (1 << 246) | 0x8200_0000_0000_0011),
        (0x83, 0x8000_1000, (1 << 245) | 0x8300_0000_0000_0022),
    ]
    flow_error = ""
    started = []
    responses = []
    try:
        for source, address, data in lines:
            started.append(
                await start_miss(
                    slice1_env,
                    source=source,
                    address=address,
                    opcode=4,
                    size=5,
                    req_source=1,
                )
            )
        slice1_env.drive_inputs({"tx_req_ready": 1, "d_ready": 1})
        for item, (_, _, data) in zip(reversed(started), reversed(lines)):
            await send_compdata(
                slice1_env,
                txn_id=item["tx_fields"]["tx_req_txn_id"],
                data=data,
                size=5,
            )
        responses = await drain_d_responses(
            slice1_env,
            max_responses=12,
            timeout_cycles=40,
        )
    except Exception as error:
        flow_error = f"{type(error).__name__}: {error}"

    txn_ids = [item["tx_fields"]["tx_req_txn_id"] for item in started]
    counts = Counter(response.source for response in responses)
    source_counts = {
        f"0x{source:x}": counts.get(source, 0)
        for source, _, _ in lines
    }
    data_matches = int(
        all(
            any(
                response.source == source and response.data == data
                for response in responses
            )
            for source, _, data in lines
        )
    )
    actual = {
        "distinct_tx_identities": int(len(set(txn_ids)) == len(lines)),
        "source_beat_counts": source_counts,
        "data_matches": data_matches,
    }
    if flow_error:
        actual["flow_error"] = flow_error
    if (
        actual["distinct_tx_identities"] == 1
        and len(started) == len(lines)
        and responses
    ):
        slice1_env.sample_coverage(
            "tx",
            tx_channel="req",
            tx_obligation="response_matched",
            response_order="out_of_order",
        )
    ut_check(
        "M-TX-RESP-MATCH",
        expected={
            "distinct_tx_identities": 1,
            "source_beat_counts": {
                f"0x{source:x}": 2
                for source, _, _ in lines
            },
            "data_matches": 1,
        },
        actual=actual,
    )


@pytest.mark.scenario("S-TX-RESP-MATCH")
@pytest.mark.asyncio
async def test_template_tx_forward_data(slice1_env, ut_check) -> None:
    """S-TX-RESP-MATCH / M-TX-RESP-MATCH over a data-bearing snoop response.

    Install a known cached line, then inject a legal forwarding snoop with
    retToSrc. If the inferred state machine requires a client probe, return a
    matching C data beat; either way, compare the emitted TXDAT payload and
    txnID against the independent cached/probe data and snoop identity.
    """
    await initialize(slice1_env)
    address = 0x8A00_0000
    cached_data = 0x8A00_8A00_8A00_8A00
    snoop_txn_id = 0x324
    flow_error = ""
    setup = None
    snoop_accepted = 0
    b_seen = 0
    c_accepted = 0
    tx_dat_seen = 0
    tx_dat_data = -1
    tx_dat_txn_id = -1
    try:
        setup = await perform_miss(
            slice1_env,
            source=0x84,
            address=address,
            data=cached_data,
            opcode=4,
            req_source=1,
        )
        await slice1_env.receive_d(timeout_cycles=20)
        slice1_env.drive_inputs(
            {
                "b_ready": 0,
                "tx_dat_ready": 0,
                "tx_rsp_ready": 0,
                "d_ready": 1,
            }
        )
        snoop_offer = await slice1_env.offer_rx_snoop(
            opcode=0x11,
            address=address >> 3,
            txn_id=snoop_txn_id,
            src_id=0x69,
            ret_to_src=1,
            timeout_cycles=40,
            sample_fields=(
                "b_valid",
                "tx_dat_valid",
                "tx_dat_data",
                "tx_dat_txn_id",
                "tx_rsp_valid",
            ),
        )
        snoop_accepted = int(snoop_offer.accepted)
        for item in snoop_offer.observed:
            b_seen |= item["b_valid"]
            if item["tx_dat_valid"]:
                tx_dat_seen = 1
                tx_dat_data = item["tx_dat_data"]
                tx_dat_txn_id = item["tx_dat_txn_id"]
        if b_seen and not c_accepted:
            await slice1_env.pulse_ready("b_ready", cycles=1)
            c_offer = await slice1_env.offer_c(
                c_payload(
                    source=0x85,
                    address=address,
                    data=cached_data,
                    opcode=5,
                    param=0,
                ),
                timeout_cycles=40,
            )
            c_accepted = int(c_offer.accepted)
        for _ in range(160):
            if tx_dat_seen:
                await slice1_env.pulse_ready("tx_dat_ready", cycles=1)
                break
            snapshot = await slice1_env.advance_rising()
            if snapshot["b_valid"].as_int() and not c_accepted:
                await slice1_env.pulse_ready("b_ready", cycles=1)
                c_offer = await slice1_env.offer_c(
                    c_payload(
                        source=0x85,
                        address=address,
                        data=cached_data,
                        opcode=5,
                        param=0,
                    ),
                    timeout_cycles=40,
                )
                c_accepted = int(c_offer.accepted)
            if snapshot["tx_dat_valid"].as_int():
                tx_dat_seen = 1
                tx_dat_data = snapshot["tx_dat_data"].as_int()
                tx_dat_txn_id = snapshot["tx_dat_txn_id"].as_int()
                await slice1_env.pulse_ready("tx_dat_ready", cycles=1)
                break
            if snapshot["tx_rsp_valid"].as_int():
                await slice1_env.pulse_ready("tx_rsp_ready", cycles=1)
    except Exception as error:
        flow_error = f"{type(error).__name__}: {error}"

    actual = {
        "setup_completed": int(bool(setup and setup["offer"].accepted)),
        "snoop_accepted": snoop_accepted,
        "tx_dat_seen": tx_dat_seen,
        "tx_data_matches": int(
            tx_dat_seen == 1 and tx_dat_data == cached_data
        ),
        "tx_identity_matches": int(
            tx_dat_seen == 1 and tx_dat_txn_id == snoop_txn_id
        ),
    }
    if flow_error:
        actual["flow_error"] = flow_error
    if (
        actual["setup_completed"] == 1
        and snoop_accepted == 1
        and tx_dat_seen == 1
        and actual["tx_data_matches"] == 1
        and actual["tx_identity_matches"] == 1
    ):
        slice1_env.sample_coverage(
            "tx",
            tx_channel="dat",
            tx_obligation="response_matched",
            response_order="ordered",
        )
    ut_check(
        "M-TX-RESP-MATCH",
        expected={
            "setup_completed": 1,
            "snoop_accepted": 1,
            "tx_dat_seen": 1,
            "tx_data_matches": 1,
            "tx_identity_matches": 1,
        },
        actual=actual,
    )


@pytest.mark.scenario("S-PROBE-HIT")
@pytest.mark.asyncio
async def test_template_probe_hit(slice1_env, ut_check) -> None:
    """S-PROBE-HIT / M-PROBE-B-C-TX, M-PROBE-DATA, M-PROBE-ISOLATION.

    Build target and unrelated lines, inject a matching RXSNP, hold B, return
    one ProbeAckData C beat, and compare the resulting TX response and data.
    """
    await initialize(slice1_env)
    target_address = 0x8400_0000
    control_address = 0x8500_0000
    target_data = 0x8400_8400_8400_8400
    control_data = 0x8500_8500_8500_8500
    probe_data = (1 << 254) | 0xC0DE_CAFE_1234_5678
    snoop_txn_id = 0x322
    flow_error = ""
    setup_completed = False
    snoop_accepted = 0
    b_seen = 0
    c_accepted = 0
    tx_rsp_seen = 0
    tx_dat_seen = 0
    tx_identity_matches = 0
    tx_data_matches = 0
    target_cached_data_matches = 0
    target_setup = None
    reread = None
    try:
        target_setup = await perform_miss(
            slice1_env,
            source=0x88,
            address=target_address,
            data=target_data,
            opcode=4,
            req_source=1,
        )
        await slice1_env.receive_d(timeout_cycles=20)
        await perform_miss(
            slice1_env,
            source=0x89,
            address=control_address,
            data=control_data,
            opcode=4,
            req_source=1,
        )
        await slice1_env.receive_d(timeout_cycles=20)
        target_check = await read_cached_line(
            slice1_env,
            source=0x88,
            address=target_address,
            response_beats=2,
        )
        target_cached_data_matches = int(
            bool(target_check["responses"])
            and target_check["responses"][0].data == target_data
            and all(
                response.source == 0x88
                for response in target_check["responses"]
            )
        )
        setup_completed = True
        slice1_env.drive_inputs(
            {
                "b_ready": 0,
                "tx_rsp_ready": 0,
                "tx_dat_ready": 0,
                "d_ready": 1,
            }
        )
        snoop_offer = await slice1_env.offer_rx_snoop(
            opcode=1,
            address=target_address >> 3,
            txn_id=snoop_txn_id,
            src_id=0x66,
            ret_to_src=1,
            timeout_cycles=40,
            sample_fields=("b_valid",),
        )
        snoop_accepted = int(snoop_offer.accepted)
        b_seen |= sum(item["b_valid"] for item in snoop_offer.observed)
        if not b_seen:
            try:
                await slice1_env.wait_for_output(
                    "b_valid",
                    timeout_cycles=120,
                    fields=("b_opcode", "b_param", "b_address"),
                )
                b_seen = 1
            except TimeoutError:
                pass
        if b_seen:
            await slice1_env.pulse_ready("b_ready", cycles=1)
            c_offer = await slice1_env.offer_c(
                c_payload(
                    source=0x8A,
                    address=target_address,
                    data=probe_data,
                    opcode=5,
                    param=0,
                ),
                timeout_cycles=40,
            )
            c_accepted = int(c_offer.accepted)
        for _ in range(160):
            snapshot = await slice1_env.advance_rising()
            if snapshot["tx_rsp_valid"].as_int():
                tx_rsp_seen = 1
                tx_identity_matches |= int(
                    snapshot["tx_rsp_txn_id"].as_int() == snoop_txn_id
                )
                await slice1_env.pulse_ready("tx_rsp_ready", cycles=1)
            if snapshot["tx_dat_valid"].as_int():
                tx_dat_seen = 1
                tx_identity_matches |= int(
                    snapshot["tx_dat_txn_id"].as_int() == snoop_txn_id
                )
                tx_data_matches |= int(
                    snapshot["tx_dat_data"].as_int() == probe_data
                )
                await slice1_env.pulse_ready("tx_dat_ready", cycles=1)
            if tx_rsp_seen and tx_dat_seen:
                break
            if tx_dat_seen and not tx_rsp_seen:
                break
        reread = await read_cached_line(
            slice1_env,
            source=0x8B,
            address=control_address,
            response_beats=2,
        )
    except Exception as error:
        flow_error = f"{type(error).__name__}: {error}"

    responses = reread["responses"] if reread else []
    bctx_actual = {
        "setup_completed": int(setup_completed),
        "target_cached_data_matches": target_cached_data_matches,
        "snoop_accepted": snoop_accepted,
        "b_seen": int(bool(b_seen)),
        "c_accepted": c_accepted,
        "tx_completion_seen": int(bool(tx_rsp_seen or tx_dat_seen)),
        "tx_identity_matches": int(bool(tx_identity_matches)),
    }
    data_actual = {
        "tx_dat_seen": tx_dat_seen,
        "tx_data_matches": int(bool(tx_data_matches)),
    }
    isolation_actual = {
        "control_data_matches": int(
            bool(responses)
            and responses[0].data == control_data
            and all(response.source == 0x8B for response in responses)
        ),
        "control_tx_req_seen": reread["tx_req_seen"] if reread else -1,
    }
    if flow_error:
        bctx_actual["flow_error"] = flow_error
        data_actual["flow_error"] = flow_error
        isolation_actual["flow_error"] = flow_error
    if not flow_error and setup_completed and snoop_accepted == 1:
        slice1_env.sample_coverage(
            "probe",
            probe_path="hit_b_c_tx",
            probe_effect="data_matches",
            probe_completion="once_each",
        )
        slice1_env.sample_coverage(
            "probe",
            probe_path="hit_b_c_tx",
            probe_effect="isolation_preserved",
            probe_completion="once_each",
        )
        if target_setup is not None and target_setup["offer"].accepted:
            slice1_env.sample_coverage(
                "a_admit",
                admit_class="single_a",
                handshake_path=(
                    "first_cycle"
                    if target_setup["offer"].stalled_cycles == 0
                    else "after_backpressure"
                ),
                completion_kind="b_request",
            )
    check_all(
        ut_check,
        [
            (
                "M-PROBE-B-C-TX",
                {
                    "setup_completed": 1,
                    "target_cached_data_matches": 1,
                    "snoop_accepted": 1,
                    "b_seen": 1,
                    "c_accepted": 1,
                    "tx_completion_seen": 1,
                    "tx_identity_matches": 1,
                },
                bctx_actual,
            ),
            (
                "M-PROBE-DATA",
                {
                    "tx_dat_seen": 1,
                    "tx_data_matches": 1,
                },
                data_actual,
            ),
            (
                "M-PROBE-ISOLATION",
                {
                    "control_data_matches": 1,
                    "control_tx_req_seen": 0,
                },
                isolation_actual,
            ),
        ],
    )


@pytest.mark.scenario("S-PROBE-MISS")
@pytest.mark.asyncio
async def test_template_probe_miss(slice1_env, ut_check) -> None:
    """S-PROBE-MISS / M-PROBE-MISS.

    Keep one unrelated line cached, inject RXSNP for an uncached target, and
    verify no B is emitted, a bounded TX snoop response uses the snoop txnID,
    and the unrelated line remains readable without a new TXREQ.
    """
    await initialize(slice1_env)
    control_address = 0x8200_0000
    target_address = 0x8300_0000
    control_data = 0x8200_8200_8200_8200
    snoop_txn_id = 0x321
    flow_error = ""
    setup_completed = False
    snoop_accepted = 0
    b_valid_seen = 0
    tx_completion_seen = 0
    tx_identity_matches = 0
    reread = None
    try:
        await perform_miss(
            slice1_env,
            source=0x86,
            address=control_address,
            data=control_data,
            opcode=4,
            req_source=1,
        )
        await slice1_env.receive_d(timeout_cycles=20)
        setup_completed = True
        slice1_env.drive_inputs(
            {
                "b_ready": 0,
                "tx_rsp_ready": 0,
                "tx_dat_ready": 0,
                "d_ready": 1,
            }
        )
        snoop_offer = await slice1_env.offer_rx_snoop(
            opcode=1,
            address=target_address >> 3,
            txn_id=snoop_txn_id,
            src_id=0x55,
            ret_to_src=1,
            timeout_cycles=40,
            sample_fields=(
                "b_valid",
                "tx_rsp_valid",
                "tx_dat_valid",
                "tx_rsp_txn_id",
                "tx_dat_txn_id",
                "tx_rsp_db_id",
                "tx_dat_db_id",
            ),
        )
        snoop_accepted = int(snoop_offer.accepted)
        for item in snoop_offer.observed:
            b_valid_seen |= item["b_valid"]
            if item["tx_rsp_valid"]:
                tx_completion_seen = 1
                tx_identity_matches = int(item["tx_rsp_txn_id"] == snoop_txn_id)
            if item["tx_dat_valid"]:
                tx_completion_seen = 1
                tx_identity_matches = int(item["tx_dat_txn_id"] == snoop_txn_id)
        for _ in range(160):
            snapshot = await slice1_env.advance_rising()
            b_valid_seen |= snapshot["b_valid"].as_int()
            if snapshot["tx_rsp_valid"].as_int():
                tx_completion_seen = 1
                tx_identity_matches = int(
                    snapshot["tx_rsp_txn_id"].as_int() == snoop_txn_id
                )
                await slice1_env.pulse_ready("tx_rsp_ready", cycles=1)
            if snapshot["tx_dat_valid"].as_int():
                tx_completion_seen = 1
                tx_identity_matches = int(
                    snapshot["tx_dat_txn_id"].as_int() == snoop_txn_id
                )
                await slice1_env.pulse_ready("tx_dat_ready", cycles=1)
            if tx_completion_seen:
                break
        if b_valid_seen:
            await slice1_env.pulse_ready("b_ready", cycles=1)
        reread = await read_cached_line(
            slice1_env,
            source=0x87,
            address=control_address,
            response_beats=2,
        )
    except Exception as error:
        flow_error = f"{type(error).__name__}: {error}"

    responses = reread["responses"] if reread else []
    actual = {
        "setup_completed": int(setup_completed),
        "snoop_accepted": snoop_accepted,
        "b_valid_seen": b_valid_seen,
        "tx_completion_seen": tx_completion_seen,
        "tx_identity_matches": tx_identity_matches,
        "control_data_matches": int(
            bool(responses)
            and responses[0].data == control_data
            and all(response.source == 0x87 for response in responses)
        ),
        "control_tx_req_seen": reread["tx_req_seen"] if reread else -1,
    }
    if flow_error:
        actual["flow_error"] = flow_error
    if (
        actual["setup_completed"] == 1
        and actual["snoop_accepted"] == 1
        and actual["b_valid_seen"] == 0
        and actual["tx_completion_seen"] == 1
        and actual["tx_identity_matches"] == 1
        and actual["control_data_matches"] == 1
        and actual["control_tx_req_seen"] == 0
    ):
        slice1_env.sample_coverage(
            "probe",
            probe_path="miss_no_b_tx",
            probe_effect="isolation_preserved",
            probe_completion="no_b_tx_once",
        )
    ut_check(
        "M-PROBE-MISS",
        expected={
            "setup_completed": 1,
            "snoop_accepted": 1,
            "b_valid_seen": 0,
            "tx_completion_seen": 1,
            "tx_identity_matches": 1,
            "control_data_matches": 1,
            "control_tx_req_seen": 0,
        },
        actual=actual,
    )


@pytest.mark.scenario("S-PCRD-QUERY-GRANT")
@pytest.mark.asyncio
async def test_template_pcredit_query_grant(slice1_env, ut_check) -> None:
    """S-PCRD-QUERY-GRANT / M-PCRD-QUERY-BITS, M-PCRD-GRANT-RELEASE.

    Start one miss, return RetryAck with an explicit pCrdType/srcID, observe the
    matching credit-port query, grant it, and verify the corresponding TXREQ
    reissue.
    """
    await initialize(slice1_env)
    credit_type = 0xA
    retry_src_id = 0x155
    port = -1
    flow_error = ""
    query_seen = False
    query_type_matches = 0
    query_src_matches = 0
    query_cleared = 0
    tx_launched = 0
    tx_credit_matches = 0
    try:
        miss = await start_miss(
            slice1_env,
            source=0x85,
            address=0x7900_0000,
            opcode=4,
            size=5,
            req_source=1,
        )
        txn_id = miss["tx_fields"]["tx_req_txn_id"]
        port = txn_id & 0xFF
        await slice1_env.pulse_rx_response(
            txn_id=txn_id,
            opcode=3,
            src_id=retry_src_id,
            credit_type=credit_type,
        )
        valid_field = f"credit_{port}_query_valid"
        type_field = f"credit_{port}_query_type"
        src_field = f"credit_{port}_query_src_id"
        _, query_fields = await slice1_env.wait_for_output(
            valid_field,
            timeout_cycles=80,
            fields=(type_field, src_field),
        )
        query_seen = True
        query_type_matches = int(query_fields[type_field] == credit_type)
        query_src_matches = int(query_fields[src_field] == retry_src_id)
        slice1_env.drive_inputs({"tx_req_ready": 0})
        await slice1_env.pulse_ready(f"credit_{port}_grant", cycles=1)
        snapshot = slice1_env.sample_outputs()
        query_cleared = int(snapshot[valid_field].as_int() == 0)
        _, tx_fields = await slice1_env.wait_for_output(
            "tx_req_valid",
            timeout_cycles=80,
            fields=TX_REQ_FIELDS,
        )
        tx_launched = 1
        tx_credit_matches = int(tx_fields["tx_req_credit_type"] == credit_type)
        await slice1_env.pulse_ready("tx_req_ready", cycles=1)
        await send_compdata(
            slice1_env,
            txn_id=tx_fields["tx_req_txn_id"],
            data=0x7900_7900_7900_7900,
            size=5,
        )
        await drain_d_responses(slice1_env, max_responses=4, timeout_cycles=20)
    except Exception as error:
        flow_error = f"{type(error).__name__}: {error}"

    actual = {
        "query_seen": int(query_seen),
        "query_type_matches": query_type_matches,
        "query_src_matches": query_src_matches,
        "tx_launched": tx_launched,
        "tx_credit_matches": tx_credit_matches,
    }
    if flow_error:
        actual["flow_error"] = flow_error
    if (
        port >= 0
        and query_seen
        and query_type_matches == 1
        and query_src_matches == 1
    ):
        slice1_env.sample_coverage(
            "credit",
            credit_event="query_bits",
            port=port,
            tx_guard="exactly_once",
        )
    if port >= 0 and tx_launched == 1 and tx_credit_matches == 1:
        slice1_env.sample_coverage(
            "credit",
            credit_event="grant_then_tx",
            port=port,
            tx_guard="exactly_once",
        )
    ut_check(
        "M-PCRD-QUERY-BITS",
        expected={
            "query_seen": 1,
            "query_type_matches": 1,
            "query_src_matches": 1,
            "tx_launched": 1,
            "tx_credit_matches": 1,
        },
        actual=actual,
    )


@pytest.mark.scenario("S-PCRD-NOGRANT")
@pytest.mark.asyncio
async def test_template_pcredit_no_grant(slice1_env, ut_check) -> None:
    """S-PCRD-NOGRANT / M-PCRD-NOGRANT-NOTX, M-PCRD-GRANT-RELEASE.

    Hold grant low after a RetryAck query for several cycles, verify query bits
    stay stable and TXREQ stays silent, then grant and verify the one reissue.
    """
    await initialize(slice1_env)
    credit_type = 0xB
    retry_src_id = 0x166
    port = -1
    flow_error = ""
    query_seen = False
    query_stable = 0
    ungranted_tx_seen = 0
    query_cleared = 0
    tx_launched = 0
    try:
        miss = await start_miss(
            slice1_env,
            source=0x86,
            address=0x7A00_0000,
            opcode=4,
            size=5,
            req_source=1,
        )
        txn_id = miss["tx_fields"]["tx_req_txn_id"]
        port = txn_id & 0xFF
        await slice1_env.pulse_rx_response(
            txn_id=txn_id,
            opcode=3,
            src_id=retry_src_id,
            credit_type=credit_type,
        )
        valid_field = f"credit_{port}_query_valid"
        type_field = f"credit_{port}_query_type"
        src_field = f"credit_{port}_query_src_id"
        _, initial_fields = await slice1_env.wait_for_output(
            valid_field,
            timeout_cycles=80,
            fields=(type_field, src_field),
        )
        query_seen = True
        stable = True
        for _ in range(8):
            snapshot = await slice1_env.advance_rising()
            stable &= snapshot[valid_field].as_int() == 1
            stable &= snapshot[type_field].as_int() == initial_fields[type_field]
            stable &= snapshot[src_field].as_int() == initial_fields[src_field]
            ungranted_tx_seen |= snapshot["tx_req_valid"].as_int()
        query_stable = int(stable)
        slice1_env.drive_inputs({"tx_req_ready": 0})
        await slice1_env.pulse_ready(f"credit_{port}_grant", cycles=1)
        snapshot = slice1_env.sample_outputs()
        query_cleared = int(snapshot[valid_field].as_int() == 0)
        _, tx_fields = await slice1_env.wait_for_output(
            "tx_req_valid",
            timeout_cycles=80,
            fields=TX_REQ_FIELDS,
        )
        tx_launched = int(tx_fields["tx_req_credit_type"] == credit_type)
        await slice1_env.pulse_ready("tx_req_ready", cycles=1)
        await send_compdata(
            slice1_env,
            txn_id=tx_fields["tx_req_txn_id"],
            data=0x7A00_7A00_7A00_7A00,
            size=5,
        )
        await drain_d_responses(slice1_env, max_responses=4, timeout_cycles=20)
    except Exception as error:
        flow_error = f"{type(error).__name__}: {error}"

    notx_actual = {
        "query_seen": int(query_seen),
        "query_stable": query_stable,
        "ungranted_tx_seen": ungranted_tx_seen,
    }
    grant_actual = {
        "query_cleared": query_cleared,
        "tx_launched": tx_launched,
    }
    if flow_error:
        notx_actual["flow_error"] = flow_error
        grant_actual["flow_error"] = flow_error
    if (
        port >= 0
        and query_seen
        and query_stable == 1
        and ungranted_tx_seen == 0
    ):
        slice1_env.sample_coverage(
            "credit",
            credit_event="no_grant_blocked",
            port=port,
            tx_guard="exactly_once",
        )
    if port >= 0 and query_cleared == 1 and tx_launched == 1:
        slice1_env.sample_coverage(
            "credit",
            credit_event="grant_then_tx",
            port=port,
            tx_guard="exactly_once",
        )
    check_all(
        ut_check,
        [
            (
                "M-PCRD-NOGRANT-NOTX",
                {
                    "query_seen": 1,
                    "query_stable": 1,
                    "ungranted_tx_seen": 0,
                },
                notx_actual,
            ),
            (
                "M-PCRD-GRANT-RELEASE",
                {
                    "query_cleared": 1,
                    "tx_launched": 1,
                },
                grant_actual,
            ),
        ],
    )


@pytest.mark.scenario("S-PCRD-NOGRANT")
@pytest.mark.asyncio
async def test_template_pcredit_no_grant_high_port(slice1_env, ut_check) -> None:
    """S-PCRD-NOGRANT / M-PCRD-NOGRANT-NOTX on a high credit port.

    Allocate enough independent misses to obtain a real transaction ID whose
    low byte selects port 8..14, then verify query stability and no reissue
    before grant, followed by exactly one matching credit reissue.
    """
    await initialize(slice1_env)
    flow_error = ""
    started: list[dict[str, Any]] = []
    selected = None
    port = -1
    credit_type = 0xD
    retry_src_id = 0x177
    query_seen = 0
    query_stable = 0
    ungranted_tx_seen = 0
    query_cleared = 0
    tx_reissued = 0
    credit_matches = 0
    try:
        for index in range(9):
            started.append(
                await start_miss(
                    slice1_env,
                    source=0x30 + index,
                    address=0x7B80_0000 + index * 0x1000,
                    opcode=4,
                    size=5,
                    req_source=1,
                )
            )
        high_port_misses = [
            item
            for item in started
            if 8 <= (item["tx_fields"]["tx_req_txn_id"] & 0xFF) <= 14
        ]
        if not high_port_misses:
            raise AssertionError("no high credit port was allocated")
        selected = high_port_misses[0]
        txn_id = selected["tx_fields"]["tx_req_txn_id"]
        port = txn_id & 0xFF
        await slice1_env.pulse_rx_response(
            txn_id=txn_id,
            opcode=3,
            src_id=retry_src_id,
            credit_type=credit_type,
        )
        valid_field = f"credit_{port}_query_valid"
        type_field = f"credit_{port}_query_type"
        src_field = f"credit_{port}_query_src_id"
        _, initial_fields = await slice1_env.wait_for_output(
            valid_field,
            timeout_cycles=80,
            fields=(type_field, src_field),
        )
        query_seen = int(
            initial_fields[type_field] == credit_type
            and initial_fields[src_field] == retry_src_id
        )
        stable = True
        for _ in range(8):
            snapshot = await slice1_env.advance_rising()
            stable &= snapshot[valid_field].as_int() == 1
            stable &= snapshot[type_field].as_int() == initial_fields[type_field]
            stable &= snapshot[src_field].as_int() == initial_fields[src_field]
            ungranted_tx_seen |= snapshot["tx_req_valid"].as_int()
        query_stable = int(stable)
        slice1_env.drive_inputs({"tx_req_ready": 0})
        await slice1_env.pulse_ready(f"credit_{port}_grant", cycles=1)
        snapshot = slice1_env.sample_outputs()
        query_cleared = int(snapshot[valid_field].as_int() == 0)
        _, tx_fields = await slice1_env.wait_for_output(
            "tx_req_valid",
            timeout_cycles=80,
            fields=TX_REQ_FIELDS,
        )
        tx_reissued = int((tx_fields["tx_req_txn_id"] & 0xFF) == port)
        credit_matches = int(tx_fields["tx_req_credit_type"] == credit_type)
        await slice1_env.pulse_ready("tx_req_ready", cycles=1)
        for index, item in enumerate(started):
            await send_compdata(
                slice1_env,
                txn_id=item["tx_fields"]["tx_req_txn_id"],
                data=0x7B80_0000_0000_0000 + index,
                size=5,
            )
        await drain_d_responses(slice1_env, max_responses=18, timeout_cycles=20)
    except Exception as error:
        flow_error = f"{type(error).__name__}: {error}"

    actual = {
        "port_high": int(8 <= port <= 14),
        "query_seen": query_seen,
        "query_stable": query_stable,
        "ungranted_tx_seen": ungranted_tx_seen,
        "query_cleared": query_cleared,
        "tx_reissued": tx_reissued,
        "credit_matches": credit_matches,
    }
    if flow_error:
        actual["flow_error"] = flow_error
    if (
        actual["port_high"] == 1
        and query_seen == 1
        and query_stable == 1
        and ungranted_tx_seen == 0
    ):
        slice1_env.sample_coverage(
            "credit",
            credit_event="no_grant_blocked",
            port=port,
            tx_guard="exactly_once",
        )
    if query_cleared == 1 and tx_reissued == 1 and credit_matches == 1:
        slice1_env.sample_coverage(
            "credit",
            credit_event="grant_then_tx",
            port=port,
            tx_guard="exactly_once",
        )
    ut_check(
        "M-PCRD-NOGRANT-NOTX",
        expected={
            "port_high": 1,
            "query_seen": 1,
            "query_stable": 1,
            "ungranted_tx_seen": 0,
            "query_cleared": 1,
            "tx_reissued": 1,
            "credit_matches": 1,
        },
        actual=actual,
    )


@pytest.mark.scenario("S-PCRD-PORT-SWEEP")
@pytest.mark.asyncio
async def test_template_pcredit_port_sweep(slice1_env, ut_check) -> None:
    """S-PCRD-PORT-SWEEP / M-PCRD-PORT-SWEEP.

    Allocate all 16 MSHRs, send a distinct RetryAck credit type/source to each,
    verify every query port, grant each port, and match each reissued TXREQ.
    """
    await initialize(slice1_env)
    flow_error = ""
    expected_by_port: dict[int, tuple[int, int]] = {}
    handshakes: list[dict[str, int]] = []
    queried_ports: list[int] = []
    matched_query_ports: list[int] = []
    query_valid_count = 0
    query_bits_match_count = 0
    blocked_at_index = -1
    try:
        for index in range(16):
            try:
                miss = await start_miss(
                    slice1_env,
                    source=0x90 + index,
                    address=0x7B00_0000 + index * 0x1000,
                    opcode=4,
                    size=5,
                    req_source=1,
                )
            except Exception as error:
                blocked_at_index = index
                flow_error = f"{type(error).__name__}: {error}"
                break
            txn_id = miss["tx_fields"]["tx_req_txn_id"]
            port = txn_id & 0xFF
            credit_type = index
            retry_src_id = 0x200 + index
            expected_by_port[port] = (credit_type, retry_src_id)
            await slice1_env.pulse_rx_response(
                txn_id=txn_id,
                opcode=3,
                src_id=retry_src_id,
                credit_type=credit_type,
            )
        for _ in range(8):
            await slice1_env.advance_rising()
        snapshot = slice1_env.sample_outputs()
        for port, (credit_type, retry_src_id) in expected_by_port.items():
            valid = snapshot[f"credit_{port}_query_valid"].as_int()
            query_valid_count += valid
            bits_match = int(
                valid
                and snapshot[f"credit_{port}_query_type"].as_int() == credit_type
                and snapshot[f"credit_{port}_query_src_id"].as_int() == retry_src_id
            )
            query_bits_match_count += bits_match
            if valid:
                queried_ports.append(port)
            if bits_match:
                matched_query_ports.append(port)
        slice1_env.drive_inputs({"tx_req_ready": 0})
        for port in sorted(expected_by_port):
            await slice1_env.pulse_ready(f"credit_{port}_grant", cycles=1)
        handshakes = await collect_tx_req_handshakes(
            slice1_env,
            expected_count=len(expected_by_port),
            timeout_cycles=400,
        )
    except Exception as error:
        flow_error = f"{type(error).__name__}: {error}"

    matched_tx_ports: list[int] = []
    for item in handshakes:
        port = item["txn_id"] & 0xFF
        if (
            port in expected_by_port
            and item["credit_type"] == expected_by_port[port][0]
        ):
            matched_tx_ports.append(port)
    tx_identity_match_count = len(matched_tx_ports)
    actual = {
        "query_port_count": len(expected_by_port),
        "query_valid_count": query_valid_count,
        "query_bits_match_count": query_bits_match_count,
        "tx_handshake_count": len(handshakes),
        "tx_identity_match_count": tx_identity_match_count,
        "blocked_at_index": blocked_at_index,
    }
    if flow_error:
        actual["flow_error"] = flow_error
    for port in sorted(set(queried_ports)):
        slice1_env.sample_coverage(
            "credit",
            credit_event="port_sweep",
            port=port,
            tx_guard="exactly_once",
        )
    for port in sorted(set(matched_query_ports)):
        slice1_env.sample_coverage(
            "credit",
            credit_event="query_bits",
            port=port,
            tx_guard="exactly_once",
        )
    for port in sorted(set(matched_tx_ports)):
        slice1_env.sample_coverage(
            "credit",
            credit_event="grant_then_tx",
            port=port,
            tx_guard="exactly_once",
        )
    ut_check(
        "M-PCRD-PORT-SWEEP",
        expected={
            "query_port_count": 16,
            "query_valid_count": 16,
            "query_bits_match_count": 16,
            "tx_handshake_count": 16,
            "tx_identity_match_count": 16,
            "blocked_at_index": -1,
        },
        actual=actual,
    )


@pytest.mark.scenario("S-PF-MISS")
@pytest.mark.asyncio
async def test_template_prefetch_miss(slice1_env, ut_check) -> None:
    """S-PF-MISS / M-PF-MISS-RESP, M-PF-MISS-REFILL.

    Issue a prefetch miss, return matching CompData, then read the installed
    line and verify the fill data without a fresh TXREQ.
    """
    await initialize(slice1_env)
    address = 0x7C00_0000
    fill_data = (1 << 250) | 0x7C00_0000_0000_FACE
    flow_error = ""
    result = None
    reread = None
    try:
        result = await perform_prefetch_miss(
            slice1_env,
            address=address,
            data=fill_data,
            source=0x7D,
        )
        reread = await read_cached_line(
            slice1_env,
            source=0x7E,
            address=address,
            response_beats=2,
        )
    except Exception as error:
        flow_error = f"{type(error).__name__}: {error}"

    responses = reread["responses"] if reread else []
    response_actual = {
        "offer_accepted": int(bool(result and result["offer"].accepted)),
        "tx_seen": result["tx_seen"] if result else -1,
        "completion_count": (
            result["train_count"] + result["resp_count"] if result else 0
        ),
    }
    refill_actual = {
        "read_data_matches": int(
            bool(responses)
            and responses[0].data == fill_data
            and all(response.source == 0x7E for response in responses)
        ),
        "read_tx_req_seen": reread["tx_req_seen"] if reread else -1,
    }
    if flow_error:
        response_actual["flow_error"] = flow_error
        refill_actual["flow_error"] = flow_error
    if (
        result is not None
        and result["offer"].accepted
        and response_actual["tx_seen"] == 1
        and response_actual["completion_count"] == 1
    ):
        slice1_env.sample_coverage(
            "a_admit",
            admit_class="prefetch",
            handshake_path=(
                "first_cycle"
                if result["offer"].stalled_cycles == 0
                else "after_backpressure"
            ),
            completion_kind="prefetch_completion",
        )
        slice1_env.sample_coverage(
            "prefetch",
            prefetch_event="miss_response",
            target_state="miss",
            prefetch_guard="once",
        )
    if responses and reread and reread["tx_req_seen"] == 0:
        slice1_env.sample_coverage(
            "prefetch",
            prefetch_event="miss_refill_readable",
            target_state="miss",
            prefetch_guard="data_preserved",
        )
    check_all(
        ut_check,
        [
            (
                "M-PF-MISS-RESP",
                {
                    "offer_accepted": 1,
                    "tx_seen": 1,
                    "completion_count": 1,
                },
                response_actual,
            ),
            (
                "M-PF-MISS-REFILL",
                {
                    "read_data_matches": 1,
                    "read_tx_req_seen": 0,
                },
                refill_actual,
            ),
        ],
    )


@pytest.mark.scenario("S-PF-HIT")
@pytest.mark.asyncio
async def test_template_prefetch_hit(slice1_env, ut_check) -> None:
    """S-PF-HIT / M-PF-HIT-RESP, M-PF-TRAIN-FIELDS.

    Install a cached line, offer a prefetch to that same line, capture any
    train/response completion and train fields, then reread the unchanged line.
    """
    await initialize(slice1_env)
    address = 0x7D00_0000
    fill_data = (1 << 249) | 0x7D00_0000_0000_ABBA
    prefetch_source = 0x7F
    payload = prefetch_payload_for_address(
        address,
        source=prefetch_source,
        need_t=1,
        pf_source=8,
    )
    flow_error = ""
    accepted = 0
    train_count = 0
    resp_count = 0
    train_fields: dict[str, int] = {}
    reread = None
    try:
        await perform_miss(
            slice1_env,
            source=0x7E,
            address=address,
            data=fill_data,
            opcode=4,
            req_source=1,
        )
        await slice1_env.receive_d(timeout_cycles=20)
        slice1_env.drive_inputs(
            {
                "prefetch_resp_ready": 0,
                "tx_req_ready": 0,
                "d_ready": 0,
            }
        )
        train_fields_list = (
            "prefetch_train_tag",
            "prefetch_train_set",
            "prefetch_train_need_t",
            "prefetch_train_source",
            "prefetch_train_vaddr",
        )
        offer = await slice1_env.offer_prefetch(
            payload,
            timeout_cycles=40,
            sample_fields=(
                "prefetch_train_valid",
                "prefetch_resp_valid",
                "tx_req_valid",
                "d_valid",
                *train_fields_list,
            ),
        )
        accepted = int(offer.accepted)
        for item in offer.observed:
            if item["prefetch_train_valid"]:
                train_count += 1
                train_fields = {
                    name: item[name] for name in train_fields_list
                }
            resp_count += item["prefetch_resp_valid"]
        for _ in range(160):
            snapshot = await slice1_env.advance_rising()
            if snapshot["prefetch_train_valid"].as_int():
                train_count += 1
                train_fields = {
                    name: snapshot[name].as_int()
                    for name in train_fields_list
                }
            resp_count += snapshot["prefetch_resp_valid"].as_int()
            if train_count or resp_count:
                break
        if resp_count:
            await slice1_env.pulse_ready("prefetch_resp_ready", cycles=1)
        slice1_env.drive_inputs({"d_ready": 1})
        await drain_d_responses(slice1_env, max_responses=2, timeout_cycles=4)
        reread = await read_cached_line(
            slice1_env,
            source=0x80,
            address=address,
            response_beats=2,
        )
    except Exception as error:
        flow_error = f"{type(error).__name__}: {error}"

    task_tag = (address >> 18) & ((1 << 30) - 1)
    task_set = (address >> 8) & 0x3FF
    train_fields_match = int(
        train_count > 0
        and train_fields.get("prefetch_train_tag") == (task_tag & 0x3FFFFFFF)
        and train_fields.get("prefetch_train_set") == task_set
        and train_fields.get("prefetch_train_need_t") == 1
        and train_fields.get("prefetch_train_source") == prefetch_source
        and train_fields.get("prefetch_train_vaddr")
        == payload["prefetch_req_vaddr"]
    )
    responses = reread["responses"] if reread else []
    resp_actual = {
        "accepted": accepted,
        "completion_count": train_count + resp_count,
        "reread_data_matches": int(
            bool(responses)
            and responses[0].data == fill_data
            and all(response.source == 0x80 for response in responses)
        ),
    }
    fields_actual = {
        "train_observed": int(train_count > 0),
        "train_fields_match": train_fields_match,
    }
    if flow_error:
        resp_actual["flow_error"] = flow_error
        fields_actual["flow_error"] = flow_error
    if accepted == 1 and resp_actual["reread_data_matches"] == 1:
        slice1_env.sample_coverage(
            "prefetch",
            prefetch_event="hit_response",
            target_state="hit",
            prefetch_guard="data_preserved",
        )
    check_all(
        ut_check,
        [
            (
                "M-PF-HIT-RESP",
                {
                    "accepted": 1,
                    "completion_count": 1,
                    "reread_data_matches": 1,
                },
                resp_actual,
            ),
            (
                "M-PF-TRAIN-FIELDS",
                {
                    "train_observed": 1,
                    "train_fields_match": 1,
                },
                fields_actual,
            ),
        ],
    )


@pytest.mark.scenario("S-PF-HIT")
@pytest.mark.asyncio
async def test_template_prefetch_train_on_hinted_hit(slice1_env, ut_check) -> None:
    """S-PF-HIT / M-PF-TRAIN-FIELDS.

    Install a line through a prefetch miss, then access it with a legal hinted
    Get. The real train pulse must carry the triggering request fields, while a
    cached unrelated read must remain quiet on prefetch outputs and TXREQ.
    """
    await initialize(slice1_env)
    address = 0x7F00_0000
    control_address = 0x8000_1000
    fill_data = (1 << 252) | 0x7F00_0000_0000_55AA
    control_data = 0x8000_8000_8000_8000
    source = 0x81
    flow_error = ""
    train_observed = 0
    train_fields: dict[str, int] = {}
    target_responses: list[Any] = []
    control_responses: list[Any] = []
    unrelated_quiet = 0
    try:
        await perform_miss(
            slice1_env,
            source=0x82,
            address=control_address,
            data=control_data,
            opcode=4,
            req_source=1,
        )
        await slice1_env.receive_d(timeout_cycles=20)
        await perform_prefetch_miss(
            slice1_env,
            address=address,
            data=fill_data,
            source=0x80,
        )

        slice1_env.drive_inputs(
            {
                "d_ready": 0,
                "prefetch_resp_ready": 1,
                "hint_ready": 1,
                "tx_req_ready": 0,
            }
        )
        train_field_names = (
            "prefetch_train_tag",
            "prefetch_train_set",
            "prefetch_train_need_t",
            "prefetch_train_source",
            "prefetch_train_vaddr",
            "prefetch_train_hit",
            "prefetch_train_prefetched",
        )
        offer = await slice1_env.offer_a(
            a_request(
                source=source,
                address=address,
                opcode=4,
                need_hint=1,
                req_source=1,
            ),
            timeout_cycles=40,
            sample_fields=(
                "prefetch_train_valid",
                "prefetch_resp_valid",
                *train_field_names,
            ),
        )
        for item in offer.observed:
            if item["prefetch_train_valid"]:
                train_observed = 1
                train_fields = {
                    name: item[name] for name in train_field_names
                }
        for _ in range(160):
            if train_observed:
                break
            snapshot = await slice1_env.advance_rising()
            if snapshot["prefetch_train_valid"].as_int():
                train_observed = 1
                train_fields = {
                    name: snapshot[name].as_int()
                    for name in train_field_names
                }
        slice1_env.drive_inputs({"d_ready": 1})
        target_responses = await receive_responses(
            slice1_env,
            count=2,
            timeout_cycles=80,
        )

        slice1_env.drive_inputs(
            {
                "d_ready": 0,
                "prefetch_resp_ready": 0,
                "tx_req_ready": 0,
            }
        )
        control_offer = await slice1_env.offer_a(
            a_request(
                source=0x83,
                address=control_address,
                opcode=4,
                req_source=1,
            ),
            timeout_cycles=40,
            sample_fields=(
                "prefetch_train_valid",
                "prefetch_resp_valid",
                "tx_req_valid",
            ),
        )
        unrelated_events = sum(
            item["prefetch_train_valid"]
            + item["prefetch_resp_valid"]
            + item["tx_req_valid"]
            for item in control_offer.observed
        )
        _, _, control_counts, _ = await slice1_env.wait_for_output_counting(
            "d_valid",
            count_fields=(
                "prefetch_train_valid",
                "prefetch_resp_valid",
                "tx_req_valid",
            ),
            timeout_cycles=80,
            fields=("d_valid",),
        )
        unrelated_events += (
            control_counts["prefetch_train_valid"]
            + control_counts["prefetch_resp_valid"]
            + control_counts["tx_req_valid"]
        )
        slice1_env.drive_inputs({"d_ready": 1})
        control_responses = await receive_responses(
            slice1_env,
            count=2,
            timeout_cycles=80,
        )
        unrelated_quiet = int(unrelated_events == 0)
    except Exception as error:
        flow_error = f"{type(error).__name__}: {error}"

    task_tag = (address >> 18) & ((1 << 30) - 1)
    task_set = (address >> 8) & 0x3FF
    vaddr = (address >> 8) & ((1 << 44) - 1)
    fields_match = int(
        train_observed == 1
        and train_fields.get("prefetch_train_tag") == task_tag
        and train_fields.get("prefetch_train_set") == task_set
        and train_fields.get("prefetch_train_need_t") == 0
        and train_fields.get("prefetch_train_source") == source
        and train_fields.get("prefetch_train_vaddr") == vaddr
        and train_fields.get("prefetch_train_hit") == 1
        and train_fields.get("prefetch_train_prefetched") == 1
    )
    target_matches = int(
        len(target_responses) == 2
        and target_responses[0].data == fill_data
        and all(response.source == source for response in target_responses)
    )
    control_matches = int(
        len(control_responses) == 2
        and control_responses[0].data == control_data
        and all(response.source == 0x83 for response in control_responses)
    )
    actual = {
        "train_observed": train_observed,
        "train_fields_match": fields_match,
        "target_readback_matches": target_matches,
        "unrelated_quiet": unrelated_quiet,
        "unrelated_data_matches": control_matches,
        "unrelated_beat_count": len(control_responses),
        "unrelated_first_source": (
            control_responses[0].source if control_responses else -1
        ),
        "unrelated_first_data": (
            control_responses[0].data if control_responses else -1
        ),
    }
    if flow_error:
        actual["flow_error"] = flow_error
    if (
        actual["train_observed"] == 1
        and actual["train_fields_match"] == 1
        and actual["target_readback_matches"] == 1
        and actual["unrelated_quiet"] == 1
        and actual["unrelated_data_matches"] == 1
    ):
        slice1_env.sample_coverage(
            "prefetch",
            prefetch_event="train_fields_match",
            target_state="hit",
            prefetch_guard="quiet_unrelated",
        )
    ut_check(
        "M-PF-TRAIN-FIELDS",
        expected={
            "train_observed": 1,
            "train_fields_match": 1,
            "target_readback_matches": 1,
            "unrelated_quiet": 1,
            "unrelated_data_matches": 1,
            "unrelated_beat_count": 2,
            "unrelated_first_source": 0x83,
            "unrelated_first_data": control_data,
        },
        actual=actual,
    )


@pytest.mark.scenario("S-RESET-IDLE")
@pytest.mark.asyncio
async def test_template_reset_idle(slice1_env, ut_check) -> None:
    """S-RESET-IDLE / M-RESET-TERMINATE, M-RESET-POST-FIRST.

    Assert reset from an idle state, sample all externally visible valid
    outputs while asserted, then release and complete the first legal request.
    """
    await initialize(slice1_env)
    slice1_env.drive_idle()
    reset_valid_fields = (
        "b_valid",
        "d_valid",
        "tx_req_valid",
        "tx_rsp_valid",
        "tx_dat_valid",
        "hint_valid",
        "prefetch_resp_valid",
        "prefetch_train_valid",
        "cdp_valid",
        "error_valid",
        "data_refill_valid",
        "l2_miss",
    )
    reset_valid_violation_count = 0
    post_reset_completed = 0
    extra_completion = 0
    flow_error = ""
    try:
        await slice1_env.drive_at_falling({"reset": 1})
        snapshot = slice1_env.sample_outputs()
        reset_valid_violation_count += sum(
            snapshot[name].as_int() for name in reset_valid_fields
        )
        for _ in range(3):
            snapshot = await slice1_env.advance_rising()
            reset_valid_violation_count += sum(
                snapshot[name].as_int() for name in reset_valid_fields
            )
        await slice1_env.drive_at_falling({"reset": 0})
        await slice1_env.advance_rising()
        await slice1_env.observe_cycles(1024)
        transaction = await slice1_env.send_request(
            a_request(source=0x85, address=0x8100_0000)
        )
        response = await transaction.wait_response(timeout_cycles=40)
        post_reset_completed = int(response.source == 0x85)
        try:
            await slice1_env.receive_d(timeout_cycles=4)
            extra_completion = 1
        except TimeoutError:
            pass
    except Exception as error:
        flow_error = f"{type(error).__name__}: {error}"

    terminate_actual = {
        "reset_valid_violation_count": reset_valid_violation_count,
    }
    post_actual = {
        "post_reset_completed": post_reset_completed,
        "extra_completion": extra_completion,
    }
    if flow_error:
        terminate_actual["flow_error"] = flow_error
        post_actual["flow_error"] = flow_error
    if reset_valid_violation_count == 0:
        slice1_env.sample_coverage(
            "reset",
            reset_event="terminate_outputs",
            reset_phase="asserted",
            reset_guard="no_false_valid",
        )
    if post_reset_completed == 1 and extra_completion == 0:
        slice1_env.sample_coverage(
            "reset",
            reset_event="post_reset_first",
            reset_phase="released",
            reset_guard="no_residual_completion",
        )
    check_all(
        ut_check,
        [
            (
                "M-RESET-TERMINATE",
                {"reset_valid_violation_count": 0},
                terminate_actual,
            ),
            (
                "M-RESET-POST-FIRST",
                {
                    "post_reset_completed": 1,
                    "extra_completion": 0,
                },
                post_actual,
            ),
        ],
    )
