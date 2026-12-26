import pytest

from suites.memblock.dcache.testbenches.writeback_queue.env.ucagent import Request


@pytest.mark.api
@pytest.mark.scenario("S-ACCEPT")
async def test_basic_request_response_ack(uca_writeback_queue_env, ut_check):
    await uca_writeback_queue_env.reset()
    request = Request(
        addr=0x2000,
        data=(0x1234ABCD << 256) | 0x5678EF01,
        param=3,
        voluntary=1,
        hasData=1,
        corrupt=1,
    )
    await uca_writeback_queue_env.offer(request, timeout_cycles=20)
    response = await uca_writeback_queue_env.wait_response(timeout_cycles=30)

    expected = {
        "channel": request.channel,
        "opcode": 7,
        "param": request.param,
        "size": 6,
        "address": request.addr,
        "corrupt": request.corrupt,
        "beats": 2,
        "beat_data": (
            request.data & ((1 << 256) - 1),
            (request.data >> 256) & ((1 << 256) - 1),
        ),
    }
    actual = {
        "channel": response.channel,
        "opcode": response.opcode,
        "param": response.param,
        "size": response.size,
        "address": response.address,
        "corrupt": response.corrupt,
        "beats": response.beats,
        "beat_data": response.beat_data,
    }
    ut_check("M-ACC-01", expected=expected, actual=actual)

    accepted = await uca_writeback_queue_env.ack(response.source, channel=response.channel)
    assert accepted
    await uca_writeback_queue_env.finish(timeout_cycles=20, observe_cycles=2)
