"""Basic real-DUT transaction through the public environment API."""

import pytest

from suites.soc.mbist.testbenches.mbist_pipe_frontend.model import pipeline_endpoint_for
from suites.soc.mbist.testbenches.mbist_pipe_frontend.transactions import DownstreamResponse, MbistRequest


@pytest.mark.api
@pytest.mark.scenario("SC-PIPE-ROUTE")
async def test_basic_pipeline_write_transaction(mbist_pipe_frontend_env):
    env = mbist_pipe_frontend_env
    await env.reset()

    request = MbistRequest(
        array=0x00,
        write_enable=True,
        byte_enable=0x2,
        address=0x15A,
        write_data=0x1234_5678_9ABC_DEF0,
        read_address=0x055,
    )
    response = DownstreamResponse(pipeline_ack_mask=0x0001)

    handle = env.offer(request, response)
    accepted = await env.accept(handle, keep_request=True)
    assert accepted.snapshot.inputs["mbist_req"] == 1
    assert accepted.snapshot.inputs["pipeline_0_ack"] == 1
    completion = await env.wait_response(accepted, max_cycles=1)

    assert completion.completed
    assert completion.ack == 1
    assert completion.response_cycle == accepted.cycle
    assert env.finish().outstanding == ()

    endpoint = pipeline_endpoint_for(request.array)
    assert endpoint is not None
    env.check_pipeline_route(
        accepted.snapshot,
        request,
        endpoint,
        matrix_id="M-PIPE-ROUTE-EDGE",
    )
    env.clear_request()
