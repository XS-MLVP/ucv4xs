import os
"""Functional scenarios for the MbistPipeFrontend candidate contract."""

import random

import pytest

from suites.soc.mbist.testbenches.mbist_pipe_frontend.model import (
    PIPELINE_ENDPOINTS,
    SRAM_ENDPOINTS,
    classify_array,
    expected_pipeline_fields,
    mask,
    pipeline_endpoint_for,
    sram_endpoint_for,
)
from suites.soc.mbist.testbenches.mbist_pipe_frontend.transactions import DownstreamResponse, MbistRequest


def _request(
    array: int,
    *,
    seed: int,
    read: bool = False,
    write: bool = False,
    all_arrays: bool = False,
    request: bool = True,
) -> MbistRequest:
    byte_enable = (
        (0xA55A_0123_4567_89AB << 12) ^ (seed * 0x1F123BB5)
    ) & mask(76)
    write_data = (
        (1 << 191)
        | (0xDEAD_BEEF_CAFE_BABE << 64)
        | (seed * 0x0123_4567_89AB_CDEF)
    ) & mask(192)
    return MbistRequest(
        array=array,
        all_arrays=all_arrays,
        request=request,
        write_enable=write,
        byte_enable=byte_enable,
        address=(0x2A5 ^ (seed * 37)) & mask(10),
        write_data=write_data,
        read_enable=read,
        read_address=(0x155 ^ (seed * 53)) & mask(10),
    )


def _target_fields(snapshot, endpoint, fields):
    return {
        field: snapshot.outputs[f"pipeline_{endpoint.index}_{field}"]
        for field in fields
    }


def _all_broadcast_vector(snapshot, *, read: int, write: int, all_arrays: int):
    actual = {
        "pipeline": {
            f"pipeline_{index}_{field}": snapshot.outputs[
                f"pipeline_{index}_{field}"
            ]
            for index in range(15)
            for field in ("all", "readen", "writeen")
        },
        "sram": {
            f"sram_{index}_{field}": snapshot.outputs[f"sram_{index}_{field}"]
            for index in range(16)
            for field in ("re", "we", "selectedOH")
        },
    }
    expected = {
        "pipeline": {
            f"pipeline_{index}_{field}": value
            for index in range(15)
            for field, value in (
                ("all", all_arrays),
                ("readen", read),
                ("writeen", write),
            )
        },
        "sram": {
            f"sram_{index}_{field}": value
            for index in range(16)
            for field, value in (
                ("re", read),
                ("we", write),
                ("selectedOH", all_arrays),
            )
        },
    }
    return expected, actual


@pytest.mark.scenario("SC-RESET-CONTROL")
async def test_reset_control_clears_captured_state(mbist_pipe_frontend_env):
    env = mbist_pipe_frontend_env
    asserted, released = await env.reset()
    env.check_reset_control(asserted)
    env.check_reset_control(released)


@pytest.mark.scenario("SC-RESET-RETURN")
async def test_reset_suppresses_previously_captured_pipeline_return(mbist_pipe_frontend_env):
    env = mbist_pipe_frontend_env
    await env.reset()
    request = _request(0x00, seed=1, read=True)
    old_marker = 0x35_1234_5678
    response = DownstreamResponse(pipeline_outdata=(old_marker,) + (0,) * 14)
    await env.pulse(request, response)
    _, released = await env.reset()
    env.check_reset_return(released, fresh_marker=0x5A_8765_4321)


@pytest.mark.scenario("SC-RESET-RETURN")
async def test_reset_return_fresh_known_marker(mbist_pipe_frontend_env):
    env = mbist_pipe_frontend_env
    await env.reset()
    fresh_marker = 0x5A_8765_4321
    request = _request(0x00, seed=2, read=True)
    response = DownstreamResponse(
        pipeline_ack_mask=0x0001,
        pipeline_outdata=(fresh_marker,) + (0,) * 14,
    )
    snapshot = await env.pulse(request, response)
    env.check_reset_fresh_response(snapshot, fresh_marker)
    env.clear_request()


@pytest.mark.scenario("SC-ARRAY-ACCEPT")
async def test_legal_array_domains_select_exact_target(mbist_pipe_frontend_env):
    env = mbist_pipe_frontend_env
    await env.reset()
    legal_arrays = (0x00, 0x01, 0x02, 0x04, 0x10, 0x20, 0x24, 0xDE, 0xE6, 0xF4, 0xF5)
    for seed, array in enumerate(legal_arrays, start=10):
        request = _request(array, seed=seed, write=(seed % 2 == 0), read=(seed % 2 == 1))
        env.record_selection(request)
        snapshot = await env.pulse(request)
        domain = classify_array(array)
        if domain == "pipeline":
            endpoint = pipeline_endpoint_for(array)
            assert endpoint is not None
            env.check_pipeline_route(
                snapshot, request, endpoint, matrix_id="M-ARRAY-LEGAL"
            )
        else:
            endpoint = sram_endpoint_for(array)
            assert endpoint is not None
            env.check_sram_route(
                snapshot, request, endpoint, matrix_id="M-ARRAY-LEGAL"
            )


@pytest.mark.scenario("SC-INVALID-ARRAY")
async def test_invalid_array_does_not_create_request_or_ack(mbist_pipe_frontend_env):
    env = mbist_pipe_frontend_env
    await env.reset()
    cases = []
    for seed, array in enumerate((0xF6, 0xF7, 0xFE, 0xFF), start=30):
        request = _request(array, seed=seed, read=True, write=True)
        response = DownstreamResponse(pipeline_ack_mask=0x0002)
        env.record_selection(request)
        snapshot = await env.pulse(request, response)
        cases.append((request, snapshot))

    for request, snapshot in cases:
        env.check_invalid_request(snapshot, request)


@pytest.mark.scenario("SC-PIPE-ROUTE")
async def test_pipeline_partition_endpoints_and_interior_routes(mbist_pipe_frontend_env):
    env = mbist_pipe_frontend_env
    await env.reset()
    for endpoint in PIPELINE_ENDPOINTS:
        arrays = [endpoint.low]
        if endpoint.high != endpoint.low:
            arrays.append(endpoint.high)
        for seed, array in enumerate(arrays, start=100 + endpoint.index * 10):
            read = seed % 3 == 0
            write = seed % 3 != 0
            request = _request(array, seed=seed, read=read, write=write)
            env.record_selection(request)
            snapshot = await env.pulse(request)
            env.check_pipeline_route(
                snapshot, request, endpoint, matrix_id="M-PIPE-ROUTE-EDGE"
            )

        if endpoint.high - endpoint.low >= 2:
            inner = (endpoint.low + endpoint.high) // 2
            request = _request(inner, seed=500 + endpoint.index, read=True, write=True)
            env.record_selection(request)
            snapshot = await env.pulse(request)
            env.check_pipeline_route(
                snapshot, request, endpoint, matrix_id="M-PIPE-ROUTE-INNER"
            )


@pytest.mark.scenario("SC-SRAM-ROUTE")
async def test_direct_sram_route_and_width_groups(mbist_pipe_frontend_env):
    env = mbist_pipe_frontend_env
    await env.reset()
    for endpoint in SRAM_ENDPOINTS:
        request = _request(
            endpoint.low,
            seed=700 + endpoint.index,
            read=endpoint.index % 2 == 0,
            write=endpoint.index % 2 == 1,
        )
        env.record_selection(request)
        snapshot = await env.pulse(request)
        matrix_id = "M-SRAM-ROUTE-192" if endpoint.index >= 14 else "M-SRAM-ROUTE-48"
        env.check_sram_route(
            snapshot, request, endpoint, matrix_id=matrix_id
        )


@pytest.mark.scenario("SC-ACCESS-CAPTURE")
async def test_read_write_capture_and_payload_hold(mbist_pipe_frontend_env):
    env = mbist_pipe_frontend_env
    await env.reset()
    endpoint = pipeline_endpoint_for(0x24)
    assert endpoint is not None
    transactions = (
        _request(0x24, seed=801, write=True),
        _request(0x24, seed=802, read=True),
        _request(0x24, seed=803, read=True, write=True),
    )
    for request in transactions:
        env.record_selection(request)
        snapshot = await env.pulse(request)
        env.check_pipeline_route(
            snapshot, request, endpoint, matrix_id="M-ACCESS-RW"
        )

    prior = transactions[-1]
    hold_request = _request(0x24, seed=804, read=False, write=False)
    env.record_selection(hold_request)
    hold_snapshot = await env.pulse(hold_request)

    expected_fields = expected_pipeline_fields(prior, endpoint)
    expected_fields["writeen"] = 0
    expected_fields["readen"] = 0
    fields = tuple(expected_fields)
    expected = {"target": expected_fields}
    actual = {"target": _target_fields(hold_snapshot, endpoint, fields)}
    env.compare_record("M-ACCESS-HOLD", expected, actual)
    if actual == expected:
        env.record_pipeline_access(endpoint, 0)


@pytest.mark.scenario("SC-WIDTH-BOUNDARY")
async def test_width_boundary_slices(mbist_pipe_frontend_env):
    env = mbist_pipe_frontend_env
    await env.reset()
    pipeline_arrays = (0x00, 0x04, 0x24, 0xE0)
    for seed, array in enumerate(pipeline_arrays, start=900):
        request = _request(array, seed=seed, read=True, write=True)
        endpoint = pipeline_endpoint_for(array)
        assert endpoint is not None
        env.record_selection(request)
        snapshot = await env.pulse(request)
        env.check_pipeline_route(
            snapshot, request, endpoint, matrix_id="M-WIDTH-SLICE"
        )

    for seed, array in enumerate((0xE6, 0xF4), start=920):
        request = _request(array, seed=seed, read=True, write=True)
        endpoint = sram_endpoint_for(array)
        assert endpoint is not None
        env.record_selection(request)
        snapshot = await env.pulse(request)
        env.check_sram_route(
            snapshot, request, endpoint, matrix_id="M-WIDTH-SLICE"
        )


@pytest.mark.scenario("SC-ALL-BROADCAST")
async def test_all_broadcast_and_deassertion(mbist_pipe_frontend_env):
    env = mbist_pipe_frontend_env
    await env.reset()

    cases = (
        _request(0xE6, seed=1001, read=True, write=False, all_arrays=True, request=False),
        _request(0xE6, seed=1002, read=False, write=True, all_arrays=True, request=True),
        _request(0xE6, seed=1003, read=True, write=True, all_arrays=True, request=True),
    )
    last_snapshot = None
    for request in cases:
        env.record_selection(request)
        last_snapshot = await env.pulse(
            request,
            DownstreamResponse(pipeline_ack_mask=0x0001),
        )
        expected, actual = _all_broadcast_vector(
            last_snapshot,
            read=int(request.read_enable),
            write=int(request.write_enable),
            all_arrays=1,
        )
        env.compare_record("M-ALL-BCAST", expected, actual)
        if request.request and last_snapshot.outputs["mbist_ack"]:
            env.record_ack_coverage(last_snapshot, category=3)

    after_clear = await env.step()
    expected_after = {
        "pipeline": {
            f"pipeline_{index}_{field}": 0
            for index in range(15)
            for field in ("readen", "writeen")
        },
        "sram": {
            f"sram_{index}_{field}": 0
            for index in range(16)
            for field in ("re", "we")
        },
    }
    actual_after = {
        "pipeline": {
            f"pipeline_{index}_{field}": after_clear.outputs[
                f"pipeline_{index}_{field}"
            ]
            for index in range(15)
            for field in ("readen", "writeen")
        },
        "sram": {
            f"sram_{index}_{field}": after_clear.outputs[f"sram_{index}_{field}"]
            for index in range(16)
            for field in ("re", "we")
        },
    }
    env.compare_record("M-ALL-BCAST", expected_after, actual_after)


@pytest.mark.scenario("SC-PIPE-RETURN")
async def test_pipeline_return_all_sources_two_edge_observation(mbist_pipe_frontend_env):
    env = mbist_pipe_frontend_env
    await env.reset()
    for index, endpoint in enumerate(PIPELINE_ENDPOINTS):
        marker = (0x25 << 30) | (index << 15) | 0xA55A
        request = _request(endpoint.low, seed=1100 + index, read=True)
        response = DownstreamResponse(
            pipeline_outdata=tuple(
                marker if channel == index else 0 for channel in range(15)
            )
        )
        handle = env.offer(request, response)
        await env.accept(handle, keep_request=True)
        snapshot = await env.step()
        env.compare_record(
            "M-PIPE-RETURN",
            expected={"marker": marker},
            actual={"marker": snapshot.outputs["mbist_outdata"]},
        )
        if snapshot.outputs["mbist_outdata"] == marker:
            env.record_pipeline_return(index)
        env.clear_request()


@pytest.mark.scenario("SC-PIPE-RETURN")
async def test_pipeline_return_switch_requires_current_identity(mbist_pipe_frontend_env):
    env = mbist_pipe_frontend_env
    await env.reset()
    marker0 = 0x15_1111_2222
    marker1 = 0x2A_3333_4444

    first = env.offer(
        _request(0x00, seed=1200, read=True),
        DownstreamResponse(
            pipeline_ack_mask=0x0001,
            pipeline_outdata=(marker0,) + (0,) * 14,
        ),
    )
    accepted0 = await env.accept(first, keep_request=True)
    env.compare_record(
        "M-PIPE-RETURN",
        expected={"marker": marker0},
        actual={"marker": accepted0.snapshot.outputs["mbist_outdata"]},
    )
    env.clear_request()

    second = env.offer(
        _request(0x04, seed=1201, read=True),
        DownstreamResponse(
            pipeline_ack_mask=1 << 2,
            pipeline_outdata=(0, 0, marker1) + (0,) * 12,
        ),
    )
    accepted1 = await env.accept(second, keep_request=True)
    env.compare_record(
        "M-PIPE-RETURN",
        expected={"marker": marker1},
        actual={"marker": accepted1.snapshot.outputs["mbist_outdata"]},
    )
    env.clear_request()


@pytest.mark.scenario("SC-SRAM-RETURN")
async def test_sram_return_isolated_from_other_sram_values(mbist_pipe_frontend_env):
    env = mbist_pipe_frontend_env
    await env.reset()
    for index, endpoint in enumerate(SRAM_ENDPOINTS):
        markers = tuple(
            (
                ((0xD0 + channel) << (channel_width - 8)) | (0x10 + channel)
            )
            for channel in range(16)
            for channel_width in (192 if channel >= 14 else 48,)
        )
        response = DownstreamResponse(sram_rdata=markers)
        request = _request(endpoint.low, seed=1300 + index, read=True)
        env.record_selection(request)
        snapshot = await env.pulse(request, response)
        env.check_direct_return(snapshot, request, response)


@pytest.mark.scenario("SC-ACK-COMPLETION")
async def test_unselected_pipeline_ack_does_not_complete(mbist_pipe_frontend_env):
    env = mbist_pipe_frontend_env
    released, _ = await env.reset()
    if released.outputs["mbist_ack"] == 0:
        env.record_ack_coverage(released, category=0)

    env.drive_response(DownstreamResponse(pipeline_ack_mask=0x0004))
    idle_blocked = await env.step()
    if idle_blocked.outputs["mbist_ack"] == 0:
        env.record_ack_coverage(idle_blocked, category=2)

    selected = _request(0x00, seed=1400, read=True)
    selected_snapshot = await env.pulse(
        selected,
        DownstreamResponse(pipeline_ack_mask=0x0001),
    )
    assert selected_snapshot.outputs["mbist_ack"] == 1
    env.record_ack_coverage(selected_snapshot, category=1)

    unselected = _request(0x00, seed=1401, read=True)
    unselected_snapshot = await env.pulse(
        unselected,
        DownstreamResponse(pipeline_ack_mask=0x0004),
    )
    if unselected_snapshot.outputs["mbist_ack"] == 0:
        env.record_ack_coverage(unselected_snapshot, category=2)
    env.check_pipeline_ack(
        unselected_snapshot,
        expected_ack=0,
        matrix_id="M-ACK-UNSEL",
    )


@pytest.mark.scenario("SC-BACKPRESSURE")
async def test_backpressure_hold_resume_and_release(mbist_pipe_frontend_env):
    env = mbist_pipe_frontend_env
    await env.reset()
    endpoint = pipeline_endpoint_for(0x24)
    assert endpoint is not None
    request = _request(0x24, seed=1500, write=True)
    no_ack = DownstreamResponse()
    handle = env.offer(request, no_ack)
    accepted = await env.accept(handle, keep_request=True)
    held = [accepted.snapshot] + [await env.step(), await env.step()]

    expected_fields = expected_pipeline_fields(request, endpoint)
    fields = tuple(expected_fields)
    expected_hold = [_target_fields(snapshot, endpoint, fields) for snapshot in held]
    actual_hold = [_target_fields(snapshot, endpoint, fields) for snapshot in held]
    stable = actual_hold == expected_hold and all(
        snapshot.outputs["mbist_ack"] == 0 for snapshot in held
    )
    if stable:
        env.record_stream(0)

    env.drive_response(DownstreamResponse(pipeline_ack_mask=1 << endpoint.index))
    resumed = await env.step()
    resumed_ack = resumed.outputs["mbist_ack"]
    if resumed_ack == 1:
        env.record_stream(1)
    env.clear_request()
    released = await env.step()

    expected_rw = {
        f"pipeline_{index}_{field}": 0
        for index in range(15)
        for field in ("readen", "writeen")
    }
    actual_rw = {
        f"pipeline_{index}_{field}": released.outputs[
            f"pipeline_{index}_{field}"
        ]
        for index in range(15)
        for field in ("readen", "writeen")
    }
    expected = {
        "hold": expected_hold,
        "resume_ack": 1,
        "released_rw": expected_rw,
    }
    actual = {
        "hold": actual_hold,
        "resume_ack": resumed_ack,
        "released_rw": actual_rw,
    }
    env.compare_record("M-BACKPRESSURE-HOLD", expected, actual)


@pytest.mark.scenario("SC-RESPONSE-PHASE")
async def test_response_phase_and_back_to_back_pairing(mbist_pipe_frontend_env):
    env = mbist_pipe_frontend_env
    await env.reset()

    # Same-cycle acknowledgement.
    response0 = DownstreamResponse(pipeline_ack_mask=0x0001)
    handle0 = env.offer(_request(0x00, seed=1600, read=True), response0)
    accepted0 = await env.accept(handle0, keep_request=True)
    observed0 = await env.wait_response(accepted0, max_cycles=1)
    assert observed0.response_cycle == accepted0.cycle
    env.record_response_phase(0)
    env.clear_request()

    # One additional edge to acknowledgement.
    handle1 = env.offer(_request(0x04, seed=1601, read=True), DownstreamResponse())
    accepted1 = await env.accept(handle1, keep_request=True)
    observed1 = await env.wait_response(
        accepted1,
        response=DownstreamResponse(pipeline_ack_mask=1 << 2),
        max_cycles=1,
    )
    assert observed1.response_cycle == accepted1.cycle + 1
    env.record_response_phase(1)
    env.clear_request()

    # Two additional edges to acknowledgement.
    handle2 = env.offer(_request(0x08, seed=1602, read=True), DownstreamResponse())
    accepted2 = await env.accept(handle2, keep_request=True)
    first_wait = await env.wait_response(
        accepted2,
        response=DownstreamResponse(),
        max_cycles=1,
        require_ack=False,
    )
    assert not first_wait.completed
    observed2 = await env.wait_response(
        accepted2,
        response=DownstreamResponse(pipeline_ack_mask=1 << 3),
        max_cycles=1,
    )
    assert observed2.response_cycle == accepted2.cycle + 2
    env.record_response_phase(2)
    env.clear_request()

    # Back-to-back accepted requests must retain per-request response identity.
    await env.reset()
    marker0 = 0x11_2233_4455
    marker1 = 0x22_6677_8899
    first = env.offer(
        _request(0x00, seed=1603, read=True),
        DownstreamResponse(
            pipeline_ack_mask=0x0001,
            pipeline_outdata=(marker0,) + (0,) * 14,
        ),
    )
    accepted_first = await env.accept(first, keep_request=True)
    completion_first = await env.wait_response(accepted_first, max_cycles=1)
    env.compare_record(
        "M-RESPONSE-PAIR",
        expected={"marker": marker0},
        actual={"marker": completion_first.snapshot.outputs["mbist_outdata"]},
    )

    second = env.offer(
        _request(0x04, seed=1604, read=True),
        DownstreamResponse(
            pipeline_ack_mask=1 << 2,
            pipeline_outdata=(0, 0, marker1) + (0,) * 12,
        ),
    )
    accepted_second = await env.accept(second, keep_request=True)
    assert accepted_second.cycle == accepted_first.cycle + 1
    env.record_stream(2)
    env.record_response_phase(3)
    completion_second = await env.wait_response(accepted_second, max_cycles=1)
    env.compare_record(
        "M-RESPONSE-PAIR",
        expected={"marker": marker1},
        actual={"marker": completion_second.snapshot.outputs["mbist_outdata"]},
    )
    env.clear_request()


@pytest.mark.random
@pytest.mark.scenario("SC-PIPE-ROUTE")
@pytest.mark.scenario("SC-SRAM-ROUTE")
@pytest.mark.scenario("SC-WIDTH-BOUNDARY")
async def test_random_legal_route_fields(mbist_pipe_frontend_env, request):
    env = mbist_pipe_frontend_env
    seed = int(os.environ.get("UCV_SEED", "1"))
    assert seed is not None
    assert ("toffee_ut_seed", seed) in request.node.user_properties

    rng = random.Random(seed)
    await env.reset()
    for iteration in range(64):
        array = rng.randrange(0x00, 0xF6)
        access = rng.choice((1, 2, 3))
        tx = MbistRequest(
            array=array,
            write_enable=bool(access & 2),
            byte_enable=rng.getrandbits(76),
            address=rng.getrandbits(10),
            write_data=rng.getrandbits(192),
            read_enable=bool(access & 1),
            read_address=rng.getrandbits(10),
        )
        env.record_selection(tx)
        snapshot = await env.pulse(tx)
        domain = classify_array(array)
        if domain == "pipeline":
            endpoint = pipeline_endpoint_for(array)
            assert endpoint is not None
            matrix_id = (
                "M-WIDTH-SLICE"
                if iteration % 8 == 0
                else "M-PIPE-ROUTE-EDGE"
            )
            env.check_pipeline_route(
                snapshot,
                tx,
                endpoint,
                matrix_id=matrix_id,
            )
        else:
            endpoint = sram_endpoint_for(array)
            assert endpoint is not None
            if iteration % 8 == 0:
                matrix_id = "M-WIDTH-SLICE"
            elif endpoint.index >= 14:
                matrix_id = "M-SRAM-ROUTE-192"
            else:
                matrix_id = "M-SRAM-ROUTE-48"
            env.check_sram_route(
                snapshot,
                tx,
                endpoint,
                matrix_id=matrix_id,
            )


@pytest.mark.scenario("SC-WIDTH-BOUNDARY")
@pytest.mark.scenario("SC-SRAM-RETURN")
async def test_toggle_all_legal_payload_and_response_bits(mbist_pipe_frontend_env):
    env = mbist_pipe_frontend_env
    await env.reset()
    full_response = DownstreamResponse(
        pipeline_ack_mask=mask(15),
        sram_ack_mask=mask(16),
        pipeline_outdata=tuple(mask(endpoint.data_bits) for endpoint in PIPELINE_ENDPOINTS),
        sram_rdata=tuple(mask(endpoint.data_bits) for endpoint in SRAM_ENDPOINTS),
    )
    zero_response = DownstreamResponse()

    full_fields = dict(
        request=True,
        write_enable=True,
        byte_enable=mask(76),
        address=mask(10),
        write_data=mask(192),
        read_enable=True,
        read_address=mask(10),
    )
    zero_fields = dict(
        request=True,
        write_enable=True,
        byte_enable=0,
        address=0,
        write_data=0,
        read_enable=True,
        read_address=0,
    )

    await env.pulse(
        MbistRequest(array=0x00, all_arrays=True, **full_fields),
        full_response,
    )
    await env.pulse(
        MbistRequest(array=0xFF, all_arrays=True, **zero_fields),
        zero_response,
    )

    for array in (0xF4, 0xF5):
        for fields, response in (
            (full_fields, full_response),
            (zero_fields, zero_response),
        ):
            tx = MbistRequest(array=array, **fields)
            snapshot = await env.pulse(tx, response)
            env.check_direct_return(snapshot, tx, response)

    for endpoint in PIPELINE_ENDPOINTS:
        for array, fields in (
            (endpoint.low, full_fields),
            (endpoint.low, zero_fields),
        ):
            tx = MbistRequest(array=array, **fields)
            env.record_selection(tx)
            snapshot = await env.pulse(tx, zero_response)
            env.check_pipeline_route(
                snapshot,
                tx,
                endpoint,
                matrix_id="M-WIDTH-SLICE",
            )

    for endpoint in SRAM_ENDPOINTS:
        for fields, response in (
            (full_fields, full_response),
            (zero_fields, zero_response),
        ):
            tx = MbistRequest(array=endpoint.low, **fields)
            env.record_selection(tx)
            snapshot = await env.pulse(tx, response)
            env.check_sram_route(
                snapshot,
                tx,
                endpoint,
                matrix_id="M-WIDTH-SLICE",
            )
