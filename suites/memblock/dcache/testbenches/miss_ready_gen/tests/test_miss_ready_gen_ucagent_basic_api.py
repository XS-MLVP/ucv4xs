import pytest

from suites.memblock.dcache.testbenches.miss_ready_gen.env.ucagent import zero_bits
from suites.memblock.dcache.testbenches.miss_ready_gen.transactions.ucagent import ChannelRequest


@pytest.mark.api
@pytest.mark.asyncio
@pytest.mark.scenario("SC-001")
async def test_basic_channel_send(uca_miss_ready_gen_env):
    uca_miss_ready_gen_env.reset()
    bits = zero_bits(0)
    bits["source"] = 0x5
    bits["cmd"] = 0x1A
    bits["addr"] = 0x123456789ABC
    bits["store_data"] = (1 << 400) | 0x55
    request = ChannelRequest(channel=0, valid=1, bits=bits, downstream_ready=1)
    response = await uca_miss_ready_gen_env.send(request, matrix_id="M-001")
    assert response.offered is True
    assert response.accepted is True
    assert response.responded is True
    assert response.in_ready == 1
    assert response.queryMQ_valid == 1
    assert response.bits == bits
    assert uca_miss_ready_gen_env.finish() == {"offered": 1, "accepted": 1, "responded": 1, "completed": 4}


@pytest.mark.api
@pytest.mark.asyncio
@pytest.mark.scenario("SC-002")
async def test_basic_backpressure_ready(uca_miss_ready_gen_env):
    uca_miss_ready_gen_env.reset()
    bits = zero_bits(1)
    bits["source"] = 0xA
    bits["isSpecMiss"] = 1
    request = ChannelRequest(channel=1, valid=1, bits=bits, downstream_ready=0)
    response = await uca_miss_ready_gen_env.send(request, matrix_id="M-002")
    assert response.offered is True
    assert response.accepted is False
    assert response.responded is True
    assert response.in_ready == 0
    assert response.queryMQ_valid == 1
    assert response.bits == bits
    assert uca_miss_ready_gen_env.finish() == {"offered": 1, "accepted": 0, "responded": 1, "completed": 4}
