import random

import pytest

from suites.memblock.dcache.testbenches.writeback_queue.env.ucagent import Request

DATA_MASK = (1 << 256) - 1


def seed_from(request):
    return int(request.config.getoption("toffee_ut_seed"))


def expected_view(request):
    data = (
        (0,)
        if not request.hasData
        else (
            request.data & DATA_MASK,
            (request.data >> 256) & DATA_MASK,
        )
    )
    return {
        "channel": request.channel,
        "opcode": request.opcode,
        "param": request.param,
        "size": 6,
        "address": request.addr,
        "corrupt": request.corrupt,
        "beats": request.beats,
        "beat_data": data,
    }


def response_view(response):
    return {
        "channel": response.channel,
        "opcode": response.opcode,
        "param": response.param,
        "size": response.size,
        "address": response.address,
        "corrupt": response.corrupt,
        "beats": response.beats,
        "beat_data": response.beat_data,
    }


def random_block(rng, used, channel):
    block = (rng.randrange(0x1000, 0x100000) & ~1) | channel
    while block in used:
        block = (rng.randrange(0x1000, 0x100000) & ~1) | channel
    used.add(block)
    return block


def random_request(rng, block, voluntary=None):
    has_data = rng.randrange(2)
    if voluntary is None:
        voluntary = rng.randrange(2)
    return Request(
        addr=block << 6,
        data=rng.getrandbits(512) if has_data else 0,
        param=rng.randrange(8),
        voluntary=voluntary,
        hasData=has_data,
        corrupt=rng.randrange(2),
    )


async def collect_responses(uca_writeback_queue_env, rng, count):
    responses = []
    for _ in range(200):
        uca_writeback_queue_env.set_c_ready(0, rng.randrange(2))
        uca_writeback_queue_env.set_c_ready(1, rng.randrange(2))
        await uca_writeback_queue_env.step(1)
        while uca_writeback_queue_env.responses and len(responses) < count:
            responses.append(uca_writeback_queue_env.responses.popleft())
        if len(responses) == count:
            break
    if len(responses) < count:
        uca_writeback_queue_env.set_c_ready_all(1)
        responses.extend(
            await uca_writeback_queue_env.wait_responses(count - len(responses), timeout_cycles=200)
        )
    return responses


@pytest.mark.random
@pytest.mark.scenario("S-CONCURRENT")
async def test_random_concurrent_mixed_requests(uca_writeback_queue_env, ut_check, request):
    rng = random.Random(seed_from(request) ^ 0x5C0C)
    await uca_writeback_queue_env.reset()
    count = rng.randrange(3, 7)
    used = set()
    requests = [
        random_request(rng, random_block(rng, used, index % 2))
        for index in range(count)
    ]
    by_addr = {item.addr: item for item in requests}
    uca_writeback_queue_env.set_c_ready_all(0)
    for item in requests:
        await uca_writeback_queue_env.offer(item, timeout_cycles=10)

    responses = await collect_responses(uca_writeback_queue_env, rng, count)
    assert len(responses) == count
    seen = []
    for response in responses:
        matched = by_addr[response.address]
        ut_check(
            "M-ARB-02",
            expected=expected_view(matched),
            actual=response_view(response),
        )
        seen.append(response.address)
    ut_check(
        "M-ARB-01",
        expected={
            "completed_addresses": sorted(by_addr),
            "each_once": True,
        },
        actual={
            "completed_addresses": sorted(seen),
            "each_once": len(seen) == len(set(seen)) == count,
        },
    )

    ack_order = list(responses)
    rng.shuffle(ack_order)
    waiting = {
        response.source for response in responses if response.request.voluntary
    }
    for response in ack_order:
        if not response.request.voluntary:
            continue
        if rng.randrange(2):
            wrong = (response.source + 1) & 0x3F
            while wrong in waiting or wrong == response.source:
                wrong = (wrong + 1) & 0x3F
            ready = await uca_writeback_queue_env.ack(wrong, response.channel)
            assert not ready
        assert await uca_writeback_queue_env.ack(response.source, response.channel)
        waiting.discard(response.source)
    await uca_writeback_queue_env.finish(timeout_cycles=20, observe_cycles=2)


@pytest.mark.random
@pytest.mark.scenario("S-BACKPRESSURE")
async def test_random_backpressure_stream(uca_writeback_queue_env, ut_check, request):
    rng = random.Random(seed_from(request) ^ 0x0BBA)
    await uca_writeback_queue_env.reset()
    used = set()
    requests = [
        random_request(rng, random_block(rng, used, 0), voluntary=1),
        random_request(rng, random_block(rng, used, 1), voluntary=1),
    ]
    requests[0] = Request(
        addr=requests[0].addr,
        data=0,
        param=requests[0].param,
        voluntary=1,
        hasData=0,
        corrupt=requests[0].corrupt,
    )
    requests[1] = Request(
        addr=requests[1].addr,
        data=requests[1].data,
        param=requests[1].param,
        voluntary=1,
        hasData=1,
        corrupt=requests[1].corrupt,
    )
    by_addr = {item.addr: item for item in requests}
    uca_writeback_queue_env.set_c_ready_all(0)
    for item in requests:
        await uca_writeback_queue_env.offer(item, timeout_cycles=10)

    responses = await collect_responses(uca_writeback_queue_env, rng, 2)
    assert len(responses) == 2
    for response in responses:
        matched = by_addr[response.address]
        unit = "M-BP-02" if matched.hasData else "M-BP-01"
        ut_check(
            unit,
            expected=expected_view(matched),
            actual=response_view(response),
        )
        assert await uca_writeback_queue_env.ack(response.source, response.channel)
    await uca_writeback_queue_env.finish(timeout_cycles=20, observe_cycles=2)
