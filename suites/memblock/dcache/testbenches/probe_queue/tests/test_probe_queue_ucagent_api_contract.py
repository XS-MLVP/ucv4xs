"""Contract checks for the ProbeQueue public transaction API."""

import pytest

from suites.memblock.dcache.testbenches.probe_queue.env.ucagent import MainPipeRequest
from suites.memblock.dcache.testbenches.probe_queue.transactions.ucagent import EvictRequest, PipeResponse, ProbeRequest


@pytest.mark.selftest
def test_transaction_validation_contract():
    with pytest.raises(TypeError):
        ProbeRequest(param=1, address=0)
    with pytest.raises(TypeError):
        ProbeRequest(param=1, address=0, data=0, unknown=1)
    with pytest.raises(TypeError):
        ProbeRequest(param=True, address=0, data=0)
    with pytest.raises(ValueError):
        ProbeRequest(param=4, address=0, data=0)
    with pytest.raises(ValueError):
        ProbeRequest(param=0, address=1 << 48, data=0)
    with pytest.raises(ValueError):
        ProbeRequest(param=0, address=0, data=1 << 256)
    with pytest.raises(ValueError):
        EvictRequest(kind="other", addr=0, vaddr=0, way_en=0)
    with pytest.raises(ValueError):
        EvictRequest(kind="tag", addr=0, vaddr=0, way_en=16)
    with pytest.raises(ValueError):
        PipeResponse(response_id=8)

    probe = ProbeRequest(param=2, address=0x1234, data=0x5)
    assert probe.alias == 2
    assert probe.need_data == 1


@pytest.mark.api
@pytest.mark.scenario("S-PROBE-ACCEPT")
@pytest.mark.scenario("S-PROBE-FIELDS")
async def test_env_probe_transaction_api(uca_probe_queue_env):
    async with uca_probe_queue_env:
        idle = await uca_probe_queue_env.reset()
        uca_probe_queue_env.check(
            "M-ACCEPT-IDLE",
            expected=1,
            actual=idle.output("probe_ready"),
        )
        uca_probe_queue_env.coverage.sample_accept("idle_ready")
        await uca_probe_queue_env.offer_probe(ProbeRequest(param=2, address=0x1234, data=0x5))
        assert uca_probe_queue_env.accepted_probe_count == 1
        snapshot, _ = await uca_probe_queue_env.handshake_pipe_req(timeout_cycles=16)
        request = MainPipeRequest.from_output(snapshot)
        uca_probe_queue_env.check(
            "M-FIELDS-MAP",
            expected=(2, 1, 0x1234),
            actual=(request.probe_param, request.probe_need_data, request.addr),
        )
        uca_probe_queue_env.check(
            "M-ACCEPT-FIRE",
            expected=1,
            actual=snapshot.output("pipe_req_valid"),
        )
        extra = 0
        for _ in range(4):
            before, _ = await uca_probe_queue_env.step(pipe_req_ready=1)
            if (
                before.output("pipe_req_valid") == 1
                and before.input("pipe_req_ready") == 1
            ):
                extra += 1
        uca_probe_queue_env.check(
            "M-FIELDS-ONCE",
            expected=(1, 0),
            actual=(uca_probe_queue_env.accepted_probe_count, extra),
        )
        await uca_probe_queue_env.finish(observe_cycles=1)
        assert uca_probe_queue_env.last_snapshot.input("reset") == 0
        assert uca_probe_queue_env.last_snapshot.input("pipe_resp_valid") == 0


@pytest.mark.api
@pytest.mark.scenario("S-EVICT-ACCEPT")
@pytest.mark.scenario("S-EVICT-FIELDS")
async def test_env_evict_transaction_api(uca_probe_queue_env):
    async with uca_probe_queue_env:
        await uca_probe_queue_env.reset()
        await uca_probe_queue_env.offer_tag_evict(
            addr=0x1237,
            vaddr=0x1235,
            way_en=0x5,
            clean_only=1,
            probe=0,
            probe_id=3,
        )
        assert uca_probe_queue_env.accepted_evict_count == 1
        snapshot = await uca_probe_queue_env.wait_pipe_req(timeout_cycles=16)
        request = MainPipeRequest.from_output(snapshot)
        uca_probe_queue_env.check(
            "M-EVICT-TAG-FIELDS",
            expected=(1, 1, 0x10, 2, 1, 1, 0x5, 0x1200, 0x1200, 3),
            actual=(
                request.local_evict,
                request.local_evict_tag,
                request.cmd,
                request.probe_param,
                request.probe_need_data,
                request.local_evict_clean_only,
                request.local_evict_way_en,
                request.addr,
                request.vaddr,
                request.request_id,
            ),
        )
        await uca_probe_queue_env.finish(observe_cycles=1)
