"""Native ordinary Get checks through the public RequestBuffer transaction API."""

import pytest

from suites.cache.l2.testbenches.request_buffer.transactions import Expect, Request, Response, Window


# Frozen SinkA payload from the 271-dut-0 input history, edge 1063.
GET = Request(
    set=0,
    tag=0x2001,
    sourceId=144,
    off=0,
    alias=0,
    vaddr=0,
    opcode=4,
    param=0,
    size=6,
    corrupt=0,
    fromL2pft=0,
    needHint=0,
    cdpPfDepth=0,
    reqSource=1,
)
GET_UID = (0, GET.sourceId, 0)
GET_TASK = GET.task(GET_UID)


@pytest.mark.api
@pytest.mark.scenario("S-FLOW", "S-TARGET")
async def test_get_idle_direct_transfer(request_buffer_env):
    """In an empty window with service, the accepted Get transfers on its offer edge."""
    assert request_buffer_env.first_response(GET_UID) is None

    edge = await request_buffer_env.cycle(
        Window(request=GET, ready=True),
        Expect(accept=True, output=True, target=GET_UID),
    )

    assert edge.offered == edge.accepted == GET_TASK
    assert edge.target == edge.transferred == GET_TASK
    assert not edge.merge_valid
    assert request_buffer_env.first_response(GET_UID) == Response(GET_UID, edge.cycle, GET, transferred=True)
    await request_buffer_env.finish(minimum=1, observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-FLOW", "S-STORE", "S-TARGET")
async def test_get_recovers_after_service_backpressure(request_buffer_env):
    """Accept once, hold service for three edges, then deliver the pending Get."""
    assert request_buffer_env.first_response(GET_UID) is None

    # The verification contract fixes the service window. It permits the first
    # presentation on any of the three stalled edges.
    stalled = [await request_buffer_env.cycle(Window(request=GET, ready=False), Expect(accept=True))]
    for _ in range(2):
        stalled.append(await request_buffer_env.cycle(Window(ready=False), Expect(accept=False)))

    assert [edge.offered for edge in stalled] == [GET_TASK, None, None]
    assert [edge.accepted for edge in stalled] == [GET_TASK, None, None]
    assert all(edge.transferred is None and not edge.merge_valid for edge in stalled)

    presentations = [edge for edge in stalled if edge.target is not None]
    assert presentations, "the accepted Get was never presented while service was held"
    assert all(edge.target == GET_TASK for edge in presentations)
    first = Response(GET_UID, presentations[0].cycle, GET, transferred=False)
    assert request_buffer_env.first_response(GET_UID) == first

    resumed = await request_buffer_env.cycle(
        Window(ready=True), Expect(accept=False, output=True, target=GET_UID)
    )
    assert resumed.offered is None and resumed.accepted is None
    assert resumed.target == resumed.transferred == GET_TASK
    assert not resumed.merge_valid
    assert request_buffer_env.first_response(GET_UID) == first
    await request_buffer_env.finish(minimum=1, observe_cycles=1)
