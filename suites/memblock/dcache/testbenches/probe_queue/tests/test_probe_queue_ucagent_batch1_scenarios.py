"""First batch of implemented ProbeQueue verification scenarios."""

import pytest

from suites.memblock.dcache.testbenches.probe_queue.env.ucagent import MainPipeRequest
from suites.memblock.dcache.testbenches.probe_queue.transactions.ucagent import EvictRequest, ProbeRequest


def _key(snapshot):
    req = MainPipeRequest.from_output(snapshot)
    return (
        req.local_evict,
        req.local_evict_tag,
        req.cmd,
        req.addr,
        req.request_id,
    )


def _probe_key(index, address, request_id):
    return (0, 0, 0, address, request_id)


@pytest.mark.scenario("S-ALLOC-ORDER")
async def test_alloc_order(uca_probe_queue_env):
    async with uca_probe_queue_env:
        await uca_probe_queue_env.reset()
        requests = [
            ProbeRequest(
                param=i % 4,
                address=0x1000 + i * 0x40,
                data=(i & 1) | ((i % 4) << 1),
            )
            for i in range(8)
        ]
        for request in requests:
            await uca_probe_queue_env.offer_probe(request)
        observed = {}
        for _ in range(8):
            snapshot, _ = await uca_probe_queue_env.handshake_pipe_req()
            decoded = MainPipeRequest.from_output(snapshot)
            observed[decoded.addr] = decoded.request_id
        expected_lowest = tuple(sorted((req.address, i) for i, req in enumerate(requests)))
        actual_lowest = tuple(sorted(observed.items()))
        uca_probe_queue_env.check("M-ALLOC-LOWEST", expected=expected_lowest, actual=actual_lowest)
        uca_probe_queue_env.coverage.sample_alloc("lowest_order")

        extra = ProbeRequest(param=3, address=0x9000, data=0x3)
        before, after = await uca_probe_queue_env.step(
            probe_valid=1,
            probe_param=extra.param,
            probe_address=extra.address,
            probe_data=extra.data,
            pipe_req_ready=0,
        )
        uca_probe_queue_env.check(
            "M-ALLOC-FULL",
            expected=(0, 0, 0),
            actual=(
                before.output("probe_ready"),
                after.output("probe_ready"),
                after.output("pipe_req_valid"),
            ),
        )
        uca_probe_queue_env.coverage.sample_alloc("full_reject")

        await uca_probe_queue_env.pulse_pipe_resp(response_id=0, replay=0)
        ready_after_release = uca_probe_queue_env.snapshot().output("probe_ready")
        await uca_probe_queue_env.offer_probe(ProbeRequest(param=1, address=0x9040, data=0))
        snapshot, _ = await uca_probe_queue_env.handshake_pipe_req()
        reused_id = MainPipeRequest.from_output(snapshot).request_id
        uca_probe_queue_env.check(
            "M-ALLOC-REUSE",
            expected=(1, 0),
            actual=(ready_after_release, reused_id),
        )
        uca_probe_queue_env.coverage.sample_alloc("reuse_after_resp")
        await uca_probe_queue_env.finish(observe_cycles=1)


@pytest.mark.scenario("S-ARB-RR")
async def test_arb_rr(uca_probe_queue_env):
    async with uca_probe_queue_env:
        await uca_probe_queue_env.reset()
        probes = [
            ProbeRequest(
                param=i % 4,
                address=0x2000 + i * 0x40,
                data=(i & 1) | ((i % 4) << 1),
            )
            for i in range(8)
        ]
        for request in probes:
            await uca_probe_queue_env.offer_probe(request)
        tag = EvictRequest(
            kind="tag",
            addr=0x3000,
            vaddr=0x3000,
            way_en=0x3,
            clean_only=1,
            probe=0,
            probe_id=5,
        )
        data = EvictRequest(
            kind="data",
            addr=0x3040,
            vaddr=0x3040,
            way_en=0xC,
            clean_only=0,
            probe=0,
            probe_id=6,
        )
        await uca_probe_queue_env.offer_tag_evict(tag)
        await uca_probe_queue_env.offer_data_evict(data)

        expected_source0 = _probe_key(0, probes[0].address, 0)
        stable = []
        for _ in range(3):
            before, _ = await uca_probe_queue_env.step(pipe_req_ready=0)
            stable.append((before.output("pipe_req_valid"), _key(before)))
        uca_probe_queue_env.check(
            "M-ARB-BACKPRESSURE",
            expected=((1, expected_source0),) * 3,
            actual=tuple(stable),
        )
        uca_probe_queue_env.coverage.sample_arbitration("backpressure")

        order = []
        for _ in range(10):
            snapshot, _ = await uca_probe_queue_env.handshake_pipe_req()
            order.append(_key(snapshot))
        expected_order = [
            _probe_key(i, probes[i].address, i) for i in range(8)
        ] + [(1, 1, 0x10, 0x3000, 5), (1, 0, 0x10, 0x3040, 6)]
        uca_probe_queue_env.check("M-ARB-ORDER", expected=tuple(expected_order), actual=tuple(order))
        uca_probe_queue_env.coverage.sample_arbitration("multi_valid")
        uca_probe_queue_env.check(
            "M-ARB-ALLSERVED",
            expected=(10, 10),
            actual=(len(order), len(set(order))),
        )
        uca_probe_queue_env.coverage.sample_arbitration("all_served")
        await uca_probe_queue_env.finish(observe_cycles=1)


@pytest.mark.scenario("S-ENTRY-BUSY")
async def test_entry_busy(uca_probe_queue_env):
    async with uca_probe_queue_env:
        await uca_probe_queue_env.reset()
        await uca_probe_queue_env.offer_probe(ProbeRequest(param=1, address=0x4000, data=0))
        snapshot, _ = await uca_probe_queue_env.handshake_pipe_req()
        id0 = MainPipeRequest.from_output(snapshot).request_id
        await uca_probe_queue_env.offer_probe(ProbeRequest(param=2, address=0x4040, data=1))
        snapshot, _ = await uca_probe_queue_env.handshake_pipe_req()
        id1 = MainPipeRequest.from_output(snapshot).request_id
        uca_probe_queue_env.check("M-BUSY-HOLD", expected=(0, 1), actual=(id0, id1))
        uca_probe_queue_env.coverage.sample_entry_busy("busy_hold")

        await uca_probe_queue_env.pulse_pipe_resp(response_id=id0, replay=0)
        await uca_probe_queue_env.offer_probe(ProbeRequest(param=3, address=0x4080, data=0))
        snapshot, _ = await uca_probe_queue_env.handshake_pipe_req()
        id2 = MainPipeRequest.from_output(snapshot).request_id
        uca_probe_queue_env.check("M-BUSY-REUSE", expected=(0, 0), actual=(id0, id2))
        uca_probe_queue_env.coverage.sample_entry_busy("reuse_after_resp")
        await uca_probe_queue_env.finish(observe_cycles=1)


@pytest.mark.scenario("S-EVICT-ACCEPT")
async def test_evict_accept(uca_probe_queue_env):
    async with uca_probe_queue_env:
        idle = await uca_probe_queue_env.reset()
        uca_probe_queue_env.check(
            "M-EVICT-IDLE",
            expected=(1, 1),
            actual=(
                idle.output("tag_evict_ready"),
                idle.output("data_evict_ready"),
            ),
        )
        tag = EvictRequest(
            kind="tag",
            addr=0x5000,
            vaddr=0x5000,
            way_en=1,
            clean_only=0,
            probe=0,
            probe_id=1,
        )
        data = EvictRequest(
            kind="data",
            addr=0x5040,
            vaddr=0x5040,
            way_en=2,
            clean_only=0,
            probe=0,
            probe_id=2,
        )
        await uca_probe_queue_env.offer_tag_evict(tag)
        await uca_probe_queue_env.offer_data_evict(data)
        before, after = await uca_probe_queue_env.step(
            tag_evict_valid=1,
            tag_evict_addr=tag.addr,
            tag_evict_vaddr=tag.vaddr,
            tag_evict_way_en=tag.way_en,
            tag_evict_clean_only=tag.clean_only,
            tag_evict_probe=tag.probe,
            tag_evict_probe_id=tag.probe_id,
            data_evict_valid=1,
            data_evict_addr=data.addr,
            data_evict_vaddr=data.vaddr,
            data_evict_way_en=data.way_en,
            data_evict_clean_only=data.clean_only,
            data_evict_probe=data.probe,
            data_evict_probe_id=data.probe_id,
            pipe_req_ready=0,
        )
        uca_probe_queue_env.check(
            "M-EVICT-BUSY",
            expected=(0, 0, 0, 0, 2),
            actual=(
                before.output("tag_evict_ready"),
                before.output("data_evict_ready"),
                after.output("tag_evict_ready"),
                after.output("data_evict_ready"),
                uca_probe_queue_env.accepted_evict_count,
            ),
        )
        uca_probe_queue_env.coverage.sample_evict_accept("tag_accept")
        uca_probe_queue_env.coverage.sample_evict_accept("data_accept")
        uca_probe_queue_env.coverage.sample_evict_accept("tag_busy_reject")
        uca_probe_queue_env.coverage.sample_evict_accept("data_busy_reject")
        await uca_probe_queue_env.handshake_pipe_req()
        await uca_probe_queue_env.handshake_pipe_req()
        await uca_probe_queue_env.pulse_evict_done(bits=1)
        await uca_probe_queue_env.pulse_evict_done(bits=0)
        released = uca_probe_queue_env.snapshot()
        uca_probe_queue_env.check(
            "M-EVICT-IDLE",
            expected=(1, 1),
            actual=(
                released.output("tag_evict_ready"),
                released.output("data_evict_ready"),
            ),
        )
        await uca_probe_queue_env.finish(observe_cycles=1)


@pytest.mark.scenario("S-EVICT-FIELDS")
async def test_evict_fields(uca_probe_queue_env):
    async with uca_probe_queue_env:
        await uca_probe_queue_env.reset()
        tag = EvictRequest(
            kind="tag",
            addr=0x1237,
            vaddr=0x1235,
            way_en=0x5,
            clean_only=1,
            probe=0,
            probe_id=3,
        )
        await uca_probe_queue_env.offer_tag_evict(tag)
        snapshot, _ = await uca_probe_queue_env.handshake_pipe_req()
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
        uca_probe_queue_env.coverage.sample_evict_fields("tag_fields")
        data = EvictRequest(
            kind="data",
            addr=0x5679,
            vaddr=0x567B,
            way_en=0xA,
            clean_only=1,
            probe=0,
            probe_id=5,
        )
        await uca_probe_queue_env.offer_data_evict(data)
        snapshot, _ = await uca_probe_queue_env.handshake_pipe_req()
        request = MainPipeRequest.from_output(snapshot)
        uca_probe_queue_env.check(
            "M-EVICT-DATA-FIELDS",
            expected=(1, 0, 0x10, 2, 1, 1, 0xA, 0x5640, 0x5640, 5),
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
        uca_probe_queue_env.coverage.sample_evict_fields("data_fields")
        await uca_probe_queue_env.finish(observe_cycles=1)


@pytest.mark.scenario("S-EVICT-DONE")
async def test_evict_done(uca_probe_queue_env):
    async with uca_probe_queue_env:
        await uca_probe_queue_env.reset()
        tag = EvictRequest(
            kind="tag",
            addr=0x6000,
            vaddr=0x6000,
            way_en=1,
            clean_only=0,
            probe=0,
            probe_id=0,
        )
        data = EvictRequest(
            kind="data",
            addr=0x6040,
            vaddr=0x6040,
            way_en=2,
            clean_only=0,
            probe=0,
            probe_id=1,
        )
        await uca_probe_queue_env.offer_tag_evict(tag)
        await uca_probe_queue_env.offer_data_evict(data)
        await uca_probe_queue_env.handshake_pipe_req()
        await uca_probe_queue_env.handshake_pipe_req()
        await uca_probe_queue_env.pulse_evict_done(bits=1)
        after_tag = uca_probe_queue_env.snapshot()
        await uca_probe_queue_env.pulse_evict_done(bits=0)
        after_data = uca_probe_queue_env.snapshot()
        uca_probe_queue_env.check(
            "M-EVICT-DONE-BITS",
            expected=(1, 0, 1, 1),
            actual=(
                after_tag.output("tag_evict_ready"),
                after_tag.output("data_evict_ready"),
                after_data.output("tag_evict_ready"),
                after_data.output("data_evict_ready"),
            ),
        )
        uca_probe_queue_env.coverage.sample_evict_done("tag_bits1")
        uca_probe_queue_env.coverage.sample_evict_done("data_bits0")

        await uca_probe_queue_env.reset()
        await uca_probe_queue_env.offer_tag_evict(tag)
        await uca_probe_queue_env.handshake_pipe_req()
        done_snapshot = await uca_probe_queue_env.pulse_evict_done(bits=1)
        valid_after = []
        for _ in range(4):
            before, after = await uca_probe_queue_env.step(pipe_req_ready=1)
            valid_after.append(before.output("pipe_req_valid"))
            valid_after.append(after.output("pipe_req_valid"))
        uca_probe_queue_env.check(
            "M-EVICT-DONE-NOPROBE",
            expected=(1, 0, 0, 0, 0, 0, 0, 0, 0),
            actual=(
                done_snapshot.output("tag_evict_ready"),
                *valid_after,
            ),
        )
        uca_probe_queue_env.coverage.sample_evict_done("probe0_no_reissue")

        await uca_probe_queue_env.reset()
        probe = ProbeRequest(param=1, address=0x6400, data=0x3)
        await uca_probe_queue_env.offer_probe(probe)
        snapshot, _ = await uca_probe_queue_env.handshake_pipe_req()
        probe_id = MainPipeRequest.from_output(snapshot).request_id
        retry_evict = EvictRequest(
            kind="tag",
            addr=0x6440,
            vaddr=0x6440,
            way_en=3,
            clean_only=0,
            probe=1,
            probe_id=probe_id,
        )
        await uca_probe_queue_env.offer_tag_evict(retry_evict)
        await uca_probe_queue_env.handshake_pipe_req()
        await uca_probe_queue_env.pulse_evict_done(bits=1)
        retry_snapshot, _ = await uca_probe_queue_env.handshake_pipe_req()
        retry = MainPipeRequest.from_output(retry_snapshot)
        uca_probe_queue_env.check(
            "M-EVICT-DONE-PROBE",
            expected=(probe_id, 0, probe.param, probe.need_data, probe.address, 0),
            actual=(
                retry.request_id,
                retry.local_evict,
                retry.probe_param,
                retry.probe_need_data,
                retry.addr,
                retry.cmd,
            ),
        )
        uca_probe_queue_env.coverage.sample_evict_done("probe1_reissue")
        await uca_probe_queue_env.finish(observe_cycles=1)


@pytest.mark.scenario("S-EVICT-RESP-ARB")
async def test_evict_resp_arb(uca_probe_queue_env):
    async with uca_probe_queue_env:
        await uca_probe_queue_env.reset()
        await uca_probe_queue_env.offer_probe(ProbeRequest(param=0, address=0x7000, data=0))
        snapshot, _ = await uca_probe_queue_env.handshake_pipe_req()
        tag_probe_id = MainPipeRequest.from_output(snapshot).request_id
        await uca_probe_queue_env.offer_probe(ProbeRequest(param=1, address=0x7040, data=1))
        snapshot, _ = await uca_probe_queue_env.handshake_pipe_req()
        data_probe_id = MainPipeRequest.from_output(snapshot).request_id

        tag = EvictRequest(
            kind="tag",
            addr=0x7100,
            vaddr=0x7100,
            way_en=1,
            clean_only=0,
            probe=1,
            probe_id=tag_probe_id,
        )
        data = EvictRequest(
            kind="data",
            addr=0x7140,
            vaddr=0x7140,
            way_en=2,
            clean_only=0,
            probe=1,
            probe_id=data_probe_id,
        )
        await uca_probe_queue_env.offer_tag_evict(tag)
        await uca_probe_queue_env.handshake_pipe_req()
        await uca_probe_queue_env.offer_data_evict(data)
        await uca_probe_queue_env.handshake_pipe_req()

        held = {
            "pipe_resp_valid": 1,
            "pipe_resp_id": 7,
            "pipe_resp_replay": 0,
            "pipe_req_ready": 0,
        }
        await uca_probe_queue_env.step(**held)
        await uca_probe_queue_env.step(**held, evict_done_valid=1, evict_done_bits=1)
        await uca_probe_queue_env.step(**held, evict_done_valid=1, evict_done_bits=0)
        deferred = []
        for _ in range(2):
            _, after = await uca_probe_queue_env.step(**held)
            deferred.append(
                (
                    after.output("tag_evict_ready"),
                    after.output("data_evict_ready"),
                    after.output("pipe_req_valid"),
                )
            )
        uca_probe_queue_env.check(
            "M-EVICT-RESP-DEFER",
            expected=((0, 0, 0), (0, 0, 0)),
            actual=tuple(deferred),
        )
        uca_probe_queue_env.coverage.sample_evict_resp_arb("defer")

        await uca_probe_queue_env.step(pipe_resp_valid=0, pipe_req_ready=0)
        first, _ = await uca_probe_queue_env.handshake_pipe_req()
        first_id = MainPipeRequest.from_output(first).request_id
        second, _ = await uca_probe_queue_env.handshake_pipe_req()
        second_id = MainPipeRequest.from_output(second).request_id
        uca_probe_queue_env.check(
            "M-EVICT-RESP-PRIORITY",
            expected=(tag_probe_id, data_probe_id),
            actual=(first_id, second_id),
        )
        uca_probe_queue_env.coverage.sample_evict_resp_arb("tag_first")
        uca_probe_queue_env.coverage.sample_evict_resp_arb("data_after")
        await uca_probe_queue_env.finish(observe_cycles=1)


@pytest.mark.scenario("S-LRSC-BLOCK")
async def test_lrsc_block(uca_probe_queue_env):
    async with uca_probe_queue_env:
        await uca_probe_queue_env.reset()
        block_a = 0x8000
        probe_addr = block_a + 0x10
        before, _ = await uca_probe_queue_env.step(
            lrsc_locked_block_valid=1,
            lrsc_locked_block_bits=block_a,
            probe_valid=1,
            probe_param=1,
            probe_address=probe_addr,
            probe_data=0x1,
            pipe_req_ready=1,
        )
        accepted = before.output("probe_ready")
        suppressed = []
        for _ in range(3):
            _, after = await uca_probe_queue_env.step(
                lrsc_locked_block_valid=1,
                lrsc_locked_block_bits=block_a,
                pipe_req_ready=1,
            )
            suppressed.append(after.output("pipe_req_valid"))
        uca_probe_queue_env.check(
            "M-LRSC-SUPPRESS",
            expected=(1, 0, 0, 0),
            actual=(accepted, *suppressed),
        )
        uca_probe_queue_env.coverage.sample_lrsc("same_blocked")
        snapshot, _ = await uca_probe_queue_env.handshake_pipe_req(
            inputs={"lrsc_locked_block_valid": 0}
        )
        request = MainPipeRequest.from_output(snapshot)
        extra = []
        for _ in range(4):
            before, _ = await uca_probe_queue_env.step(
                lrsc_locked_block_valid=0,
                pipe_req_ready=1,
            )
            extra.append(before.output("pipe_req_valid"))
        uca_probe_queue_env.check(
            "M-LRSC-RELEASE",
            expected=(0, probe_addr, 0, 0, 0, 0, 0),
            actual=(request.request_id, request.addr, request.cmd, *extra),
        )
        uca_probe_queue_env.coverage.sample_lrsc("same_released")

        await uca_probe_queue_env.reset()
        block_b = 0x8040
        probe_addr_b = block_b + 0x8
        await uca_probe_queue_env.offer_probe(
            ProbeRequest(param=2, address=probe_addr_b, data=0)
        )
        seen = False
        for _ in range(8):
            _, after = await uca_probe_queue_env.step(pipe_req_ready=0)
            if after.output("pipe_req_valid") == 1:
                seen = True
                break
        assert seen
        _, blocked = await uca_probe_queue_env.step(
            lrsc_locked_block_valid=1,
            lrsc_locked_block_bits=block_b,
            pipe_req_ready=0,
        )
        suppressed = [blocked.output("pipe_req_valid")]
        for _ in range(2):
            _, after = await uca_probe_queue_env.step(
                lrsc_locked_block_valid=1,
                lrsc_locked_block_bits=block_b,
                pipe_req_ready=0,
            )
            suppressed.append(after.output("pipe_req_valid"))
        uca_probe_queue_env.check(
            "M-LRSC-SUPPRESS",
            expected=(0, 0, 0),
            actual=tuple(suppressed),
        )
        snapshot, _ = await uca_probe_queue_env.handshake_pipe_req(
            inputs={"lrsc_locked_block_valid": 0}
        )
        request = MainPipeRequest.from_output(snapshot)
        extra = []
        for _ in range(4):
            before, _ = await uca_probe_queue_env.step(
                lrsc_locked_block_valid=0,
                pipe_req_ready=1,
            )
            extra.append(before.output("pipe_req_valid"))
        uca_probe_queue_env.check(
            "M-LRSC-RELEASE",
            expected=(0, probe_addr_b, 0, 0, 0, 0, 0),
            actual=(request.request_id, request.addr, request.cmd, *extra),
        )
        await uca_probe_queue_env.finish(observe_cycles=1)


@pytest.mark.scenario("S-LRSC-OTHER-BLOCK")
async def test_lrsc_other_block(uca_probe_queue_env):
    async with uca_probe_queue_env:
        await uca_probe_queue_env.reset()
        lock_block = 0x9400
        probe_addr = 0x9000
        before, _ = await uca_probe_queue_env.step(
            lrsc_locked_block_valid=1,
            lrsc_locked_block_bits=lock_block,
            probe_valid=1,
            probe_param=3,
            probe_address=probe_addr,
            probe_data=0x2,
            pipe_req_ready=0,
        )
        accepted = before.output("probe_ready")
        snapshot, _ = await uca_probe_queue_env.handshake_pipe_req(
            inputs={
                "lrsc_locked_block_valid": 1,
                "lrsc_locked_block_bits": lock_block,
            }
        )
        request = MainPipeRequest.from_output(snapshot)
        uca_probe_queue_env.check(
            "M-LRSC-OTHER",
            expected=(1, 0, probe_addr, 0),
            actual=(
                accepted,
                request.request_id,
                request.addr,
                request.cmd,
            ),
        )
        uca_probe_queue_env.coverage.sample_lrsc("other_allowed")
        await uca_probe_queue_env.finish(observe_cycles=1)


@pytest.mark.scenario("S-PERF")
async def test_perf(uca_probe_queue_env):
    def bucket(occupancy):
        if occupancy < 2:
            return (1, 0, 0, 0)
        if occupancy == 2:
            return (0, 0, 0, 0)
        if occupancy <= 4:
            return (0, 1, 0, 0)
        if occupancy <= 6:
            return (0, 0, 1, 0)
        return (0, 0, 0, 1)

    async with uca_probe_queue_env:
        await uca_probe_queue_env.reset()
        for _ in range(4):
            await uca_probe_queue_env.step(pipe_req_ready=0)
        occupied = 0
        events = [0, 0]
        occupancies = [0, 0]

        async def record(**inputs):
            nonlocal occupied
            before, after = await uca_probe_queue_env.step(**inputs)
            index = len(events)
            occupancies.append(occupied)
            event = int(
                before.input("pipe_req_ready") == 1
                and before.output("pipe_req_valid") == 1
            )
            events.append(event)
            expected_pulse = events[index - 1]
            expected_buckets = bucket(occupancies[index - 2])
            actual_pulse = after.output("perf_0_value")
            actual_buckets = (
                after.output("perf_1_value"),
                after.output("perf_2_value"),
                after.output("perf_3_value"),
                after.output("perf_4_value"),
            )
            uca_probe_queue_env.check(
                "M-PERF-PULSE",
                expected=(index, expected_pulse),
                actual=(index, actual_pulse),
            )
            uca_probe_queue_env.check(
                "M-PERF-BUCKETS",
                expected=(index, expected_buckets),
                actual=(index, actual_buckets),
            )
            if actual_pulse == expected_pulse == 1:
                uca_probe_queue_env.coverage.sample_perf("handshake_pulse")
            if actual_buckets == expected_buckets:
                occupancy = occupancies[index - 2]
                if occupancy < 2:
                    uca_probe_queue_env.coverage.sample_perf("bucket_lt2")
                elif occupancy == 2:
                    uca_probe_queue_env.coverage.sample_perf("occupancy_2_none")
                elif occupancy <= 4:
                    uca_probe_queue_env.coverage.sample_perf("bucket_3_4")
                elif occupancy <= 6:
                    uca_probe_queue_env.coverage.sample_perf("bucket_5_6")
                else:
                    uca_probe_queue_env.coverage.sample_perf("bucket_gt6")
            if (
                before.input("probe_valid") == 1
                and before.output("probe_ready") == 1
            ):
                occupied += 1
            if (
                before.input("pipe_resp_valid") == 1
                and before.input("pipe_resp_replay") == 0
            ):
                occupied -= 1
            return before, after

        for i in range(8):
            request = ProbeRequest(
                param=i % 4,
                address=0x1000 + i * 0x40,
                data=(i & 1) | ((i % 4) << 1),
            )
            await record(
                probe_valid=1,
                probe_param=request.param,
                probe_address=request.address,
                probe_data=request.data,
                pipe_req_ready=0,
            )

        handshakes = 0
        for _ in range(30):
            before, _ = await record(pipe_req_ready=1)
            if (
                before.input("pipe_req_ready") == 1
                and before.output("pipe_req_valid") == 1
            ):
                handshakes += 1
            if handshakes == 8:
                break
        assert handshakes == 8
        for _ in range(2):
            await record(pipe_req_ready=0)
        for i in range(6):
            await record(
                pipe_resp_valid=1,
                pipe_resp_id=i,
                pipe_resp_replay=0,
                pipe_req_ready=0,
            )
        for _ in range(4):
            await record(pipe_req_ready=0)
        for i in range(6, 8):
            await record(
                pipe_resp_valid=1,
                pipe_resp_id=i,
                pipe_resp_replay=0,
                pipe_req_ready=0,
            )
        for _ in range(4):
            await record(pipe_req_ready=0)
        await uca_probe_queue_env.finish(observe_cycles=1)
