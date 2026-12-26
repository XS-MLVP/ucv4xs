"""Final batch of implemented ProbeQueue verification scenarios."""

import pytest

from suites.memblock.dcache.testbenches.probe_queue.env.ucagent import MainPipeRequest
from suites.memblock.dcache.testbenches.probe_queue.transactions.ucagent import ProbeRequest


@pytest.mark.scenario("S-UPDATE-RESV")
async def test_update_resv(uca_probe_queue_env):
    async with uca_probe_queue_env:
        await uca_probe_queue_env.reset()
        requests = [
            ProbeRequest(param=0, address=0x7000, data=0x1),
            ProbeRequest(param=1, address=0x7040, data=0x2),
            ProbeRequest(param=2, address=0x7080, data=0x7),
        ]
        for request in requests:
            await uca_probe_queue_env.offer_probe(request)
        selected = await uca_probe_queue_env.wait_pipe_req(timeout_cycles=16)
        assert selected.output("pipe_req_valid") == 1

        before_pulse, after_pulse = await uca_probe_queue_env.step(
            update_resv_set=1, pipe_req_ready=0
        )
        before_blocked, after_release = await uca_probe_queue_env.step(pipe_req_ready=0)
        block_handshakes = int(
            before_pulse.output("pipe_req_valid") == 1
            and before_pulse.input("pipe_req_ready") == 1
        ) + int(
            after_pulse.output("pipe_req_valid") == 1
            and after_pulse.input("pipe_req_ready") == 1
        ) + int(
            before_blocked.output("pipe_req_valid") == 1
            and before_blocked.input("pipe_req_ready") == 1
        ) + int(
            after_release.output("pipe_req_valid") == 1
            and after_release.input("pipe_req_ready") == 1
        )
        uca_probe_queue_env.check(
            "M-RESV-BLOCK",
            expected=(1, 0, 0, 0),
            actual=(
                before_pulse.output("pipe_req_valid"),
                after_pulse.output("pipe_req_valid"),
                before_blocked.output("pipe_req_valid"),
                block_handshakes,
            ),
        )
        uca_probe_queue_env.coverage.sample_resvset("update_blocked_next")

        restored = []
        for _ in range(3):
            snapshot, _ = await uca_probe_queue_env.handshake_pipe_req(timeout_cycles=16)
            request = MainPipeRequest.from_output(snapshot)
            restored.append(
                (
                    request.request_id,
                    request.probe_param,
                    request.probe_need_data,
                    request.addr,
                    request.vaddr,
                )
            )
        extra = 0
        for _ in range(4):
            before, _ = await uca_probe_queue_env.step(pipe_req_ready=1)
            if (
                before.output("pipe_req_valid") == 1
                and before.input("pipe_req_ready") == 1
            ):
                extra += 1
        expected_mapping = tuple(
            (
                i,
                request.param,
                request.need_data,
                request.address,
                (request.alias << 12) | (request.address & 0xFFF),
            )
            for i, request in enumerate(requests)
        )
        uca_probe_queue_env.check(
            "M-RESV-RESTORE",
            expected=(1, expected_mapping, 0),
            actual=(
                after_release.output("pipe_req_valid"),
                tuple(sorted(restored)),
                extra,
            ),
        )
        uca_probe_queue_env.coverage.sample_resvset("update_restored")
        await uca_probe_queue_env.finish(observe_cycles=1)
