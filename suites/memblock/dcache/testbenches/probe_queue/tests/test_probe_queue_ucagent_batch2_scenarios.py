"""Second batch of implemented ProbeQueue verification scenarios."""

import pytest

from suites.memblock.dcache.testbenches.probe_queue.env.ucagent import MainPipeRequest
from suites.memblock.dcache.testbenches.probe_queue.transactions.ucagent import EvictRequest, ProbeRequest


def _pipe_bits(snapshot):
    req = MainPipeRequest.from_output(snapshot)
    return (
        req.local_evict,
        req.local_evict_tag,
        req.local_evict_clean_only,
        req.local_evict_way_en,
        req.probe_param,
        req.probe_need_data,
        req.cmd,
        req.vaddr,
        req.addr,
        req.request_id,
    )


@pytest.mark.scenario("S-PROBE-PARAM")
async def test_probe_param(uca_probe_queue_env):
    async with uca_probe_queue_env:
        await uca_probe_queue_env.reset()
        params = []
        structures = []
        observed = []
        for param in range(4):
            request = ProbeRequest(
                param=param,
                address=0x10000 + param * 0x40,
                data=1 | (param << 8),
            )
            await uca_probe_queue_env.offer_probe(request)
            snapshot, _ = await uca_probe_queue_env.handshake_pipe_req()
            observed.append(snapshot)
            decoded = MainPipeRequest.from_output(snapshot)
            params.append(decoded.probe_param)
            structures.append(
                (
                    decoded.cmd,
                    decoded.local_evict,
                    decoded.local_evict_tag,
                    decoded.local_evict_clean_only,
                    decoded.local_evict_way_en,
                    decoded.probe_need_data,
                )
            )
        uca_probe_queue_env.check(
            "M-PARAM-PASSTHROUGH",
            expected=(0, 1, 2, 3),
            actual=tuple(params),
        )
        uca_probe_queue_env.check(
            "M-PARAM-ISOMORPHIC",
            expected=((0, 0, 0, 0, 0, 1),) * 4,
            actual=tuple(structures),
        )
        for snapshot in observed:
            uca_probe_queue_env.sample_probe_fields(snapshot)
        await uca_probe_queue_env.finish(observe_cycles=1)


@pytest.mark.scenario("S-PROBE-VADDR")
async def test_probe_vaddr(uca_probe_queue_env):
    async with uca_probe_queue_env:
        await uca_probe_queue_env.reset()
        low = 0xABC
        requests = []
        for alias in range(4):
            address = ((alias + 1) << 40) | ((alias + 2) << 28) | low
            data = alias << 1
            requests.append(ProbeRequest(param=alias, address=address, data=data))
        shared_address = 0x123400000ABC
        requests.append(
            ProbeRequest(param=1, address=shared_address, data=0)
        )
        requests.append(
            ProbeRequest(
                param=2,
                address=shared_address,
                data=0xABCDEF123456789 << 3,
            )
        )
        actual_pairs = []
        expected_vaddrs = []
        observed = []
        for request in requests:
            await uca_probe_queue_env.offer_probe(request)
            snapshot, _ = await uca_probe_queue_env.handshake_pipe_req()
            observed.append(snapshot)
            decoded = MainPipeRequest.from_output(snapshot)
            expected_vaddr = (request.alias << 12) | (request.address & 0xFFF)
            expected_vaddrs.append(expected_vaddr)
            actual_pairs.append((decoded.vaddr, decoded.addr))
        uca_probe_queue_env.check(
            "M-VADDR-ALIAS",
            expected=tuple(expected_vaddrs[:4]),
            actual=tuple(pair[0] for pair in actual_pairs[:4]),
        )
        uca_probe_queue_env.check(
            "M-VADDR-HIGH",
            expected=(
                (expected_vaddrs[4], shared_address),
                (expected_vaddrs[5], shared_address),
            ),
            actual=(actual_pairs[4], actual_pairs[5]),
        )
        for snapshot in observed:
            uca_probe_queue_env.sample_probe_fields(snapshot)
        await uca_probe_queue_env.finish(observe_cycles=1)


@pytest.mark.scenario("S-PROBE-ID")
async def test_probe_id(uca_probe_queue_env):
    async with uca_probe_queue_env:
        await uca_probe_queue_env.reset()
        ids = []
        encodings = []
        observed = []
        for i in range(8):
            request = ProbeRequest(
                param=i % 4,
                address=0x20000 + i * 0x40,
                data=(i & 1) | ((i % 4) << 1),
            )
            await uca_probe_queue_env.offer_probe(request)
            snapshot, _ = await uca_probe_queue_env.handshake_pipe_req()
            observed.append(snapshot)
            decoded = MainPipeRequest.from_output(snapshot)
            ids.append((decoded.request_id, decoded.request_id >> 3))
            encodings.append(
                (
                    decoded.cmd,
                    decoded.local_evict,
                    decoded.local_evict_tag,
                    decoded.local_evict_clean_only,
                    decoded.local_evict_way_en,
                )
            )
        uca_probe_queue_env.check(
            "M-ID-ENTRY",
            expected=tuple((i, 0) for i in range(8)),
            actual=tuple(ids),
        )
        uca_probe_queue_env.check(
            "M-ID-ENCODING",
            expected=((0, 0, 0, 0, 0),) * 8,
            actual=tuple(encodings),
        )
        for snapshot in observed:
            uca_probe_queue_env.sample_probe_fields(snapshot)
        await uca_probe_queue_env.finish(observe_cycles=1)


@pytest.mark.scenario("S-PIPE-REQ-STABLE")
async def test_pipe_req_stable(uca_probe_queue_env):
    async with uca_probe_queue_env:
        await uca_probe_queue_env.reset()
        request = ProbeRequest(param=2, address=0x3100, data=0x5)
        await uca_probe_queue_env.offer_probe(request)
        first = await uca_probe_queue_env.wait_pipe_req(timeout_cycles=16)
        first_bits = _pipe_bits(first)
        held = []
        for _ in range(5):
            before, _ = await uca_probe_queue_env.step(pipe_req_ready=0)
            held.append((before.output("pipe_req_valid"), _pipe_bits(before)))
        uca_probe_queue_env.check(
            "M-STABLE-HOLD",
            expected=((1, first_bits),) * 5,
            actual=tuple(held),
        )
        uca_probe_queue_env.coverage.sample_stability("hold_ready0")
        handshake, _ = await uca_probe_queue_env.handshake_pipe_req()
        handshake_count = int(
            handshake.output("pipe_req_valid") == 1
            and handshake.input("pipe_req_ready") == 1
        )
        extra = 0
        for _ in range(8):
            before, _ = await uca_probe_queue_env.step(pipe_req_ready=1)
            if (
                before.output("pipe_req_valid") == 1
                and before.input("pipe_req_ready") == 1
            ):
                extra += 1
        uca_probe_queue_env.check(
            "M-STABLE-ONCE",
            expected=(1, 0),
            actual=(handshake_count, extra),
        )
        uca_probe_queue_env.coverage.sample_stability("single_consume")
        await uca_probe_queue_env.finish(observe_cycles=1)


@pytest.mark.scenario("S-RESVSET-SELECTED")
async def test_resvset_selected(uca_probe_queue_env):
    async with uca_probe_queue_env:
        blocked_observations = []
        restore_observations = []
        for kind in ("probe", "tag", "data"):
            await uca_probe_queue_env.reset()
            if kind == "probe":
                await uca_probe_queue_env.offer_probe(
                    ProbeRequest(param=2, address=0x8800, data=0x1)
                )
            elif kind == "tag":
                await uca_probe_queue_env.offer_tag_evict(
                    EvictRequest(
                        kind="tag",
                        addr=0x8800,
                        vaddr=0x8800,
                        way_en=0x3,
                        clean_only=0,
                        probe=0,
                        probe_id=2,
                    )
                )
            else:
                await uca_probe_queue_env.offer_data_evict(
                    EvictRequest(
                        kind="data",
                        addr=0x8840,
                        vaddr=0x8840,
                        way_en=0xC,
                        clean_only=1,
                        probe=0,
                        probe_id=3,
                    )
                )
            original = await uca_probe_queue_env.wait_pipe_req(timeout_cycles=16)
            original_bits = _pipe_bits(original)
            _, after_block = await uca_probe_queue_env.step(
                update_resv_set=1, pipe_req_ready=0
            )
            before_blocked, after_release = await uca_probe_queue_env.step(pipe_req_ready=0)
            blocked_observations.append(
                (
                    after_block.output("pipe_req_valid"),
                    before_blocked.output("pipe_req_valid"),
                )
            )
            restored_valid = after_release.output("pipe_req_valid")
            handshake, _ = await uca_probe_queue_env.handshake_pipe_req()
            restored_bits = _pipe_bits(handshake)
            extra = 0
            for _ in range(2):
                before, _ = await uca_probe_queue_env.step(pipe_req_ready=1)
                if before.output("pipe_req_valid") == 1:
                    extra += 1
            restore_observations.append(
                (
                    restored_valid,
                    int(
                        handshake.output("pipe_req_valid") == 1
                        and handshake.input("pipe_req_ready") == 1
                    ),
                    int(restored_bits == original_bits),
                    extra,
                )
            )
        uca_probe_queue_env.check(
            "M-RESVSET-BLOCK",
            expected=((0, 0), (0, 0), (0, 0)),
            actual=tuple(blocked_observations),
        )
        for kind, observation in zip(("probe", "tag", "data"), blocked_observations):
            if observation == (0, 0):
                uca_probe_queue_env.coverage.sample_resvset(f"selected_{kind}_blocked")
        uca_probe_queue_env.check(
            "M-RESVSET-RESTORE",
            expected=((1, 1, 1, 0),) * 3,
            actual=tuple(restore_observations),
        )
        uca_probe_queue_env.coverage.sample_resvset("selected_released")
        await uca_probe_queue_env.finish(observe_cycles=1)


@pytest.mark.scenario("S-PIPE-RESP")
async def test_pipe_resp(uca_probe_queue_env):
    async with uca_probe_queue_env:
        await uca_probe_queue_env.reset()
        await uca_probe_queue_env.offer_probe(ProbeRequest(param=0, address=0x9000, data=0))
        first, _ = await uca_probe_queue_env.handshake_pipe_req()
        await uca_probe_queue_env.offer_probe(ProbeRequest(param=1, address=0x9040, data=1))
        second, _ = await uca_probe_queue_env.handshake_pipe_req()
        second_bits = _pipe_bits(second)

        await uca_probe_queue_env.pulse_pipe_resp(response_id=0, replay=0)
        stale_replay0 = 0
        for _ in range(4):
            before, _ = await uca_probe_queue_env.step(pipe_req_ready=1)
            if (
                before.output("pipe_req_valid") == 1
                and before.input("pipe_req_ready") == 1
            ):
                stale_replay0 += 1
        await uca_probe_queue_env.offer_probe(ProbeRequest(param=2, address=0x9080, data=0))
        p2, _ = await uca_probe_queue_env.handshake_pipe_req()
        p2_id = MainPipeRequest.from_output(p2).request_id
        uca_probe_queue_env.check(
            "M-RESP-REPLAY0",
            expected=(0, 0),
            actual=(stale_replay0, p2_id),
        )
        uca_probe_queue_env.coverage.sample_pipe_resp("replay0")

        await uca_probe_queue_env.pulse_pipe_resp(response_id=7, replay=1)
        stale_mismatch = 0
        for _ in range(4):
            before, _ = await uca_probe_queue_env.step(pipe_req_ready=1)
            if (
                before.output("pipe_req_valid") == 1
                and before.input("pipe_req_ready") == 1
            ):
                stale_mismatch += 1
        await uca_probe_queue_env.offer_probe(ProbeRequest(param=3, address=0x90C0, data=1))
        p3, _ = await uca_probe_queue_env.handshake_pipe_req()
        p3_id = MainPipeRequest.from_output(p3).request_id
        uca_probe_queue_env.check(
            "M-RESP-MISMATCH",
            expected=(0, 2),
            actual=(stale_mismatch, p3_id),
        )
        uca_probe_queue_env.coverage.sample_pipe_resp("mismatch")

        await uca_probe_queue_env.pulse_pipe_resp(response_id=1, replay=1)
        reissue, _ = await uca_probe_queue_env.handshake_pipe_req(timeout_cycles=16)
        reissue_bits = _pipe_bits(reissue)
        reissue_count = int(
            reissue.output("pipe_req_valid") == 1
            and reissue.input("pipe_req_ready") == 1
        )
        extra = 0
        for _ in range(4):
            before, _ = await uca_probe_queue_env.step(pipe_req_ready=1)
            if (
                before.output("pipe_req_valid") == 1
                and before.input("pipe_req_ready") == 1
            ):
                extra += 1
        await uca_probe_queue_env.pulse_pipe_resp(response_id=1, replay=0)
        stale_final = 0
        for _ in range(4):
            before, _ = await uca_probe_queue_env.step(pipe_req_ready=1)
            if (
                before.output("pipe_req_valid") == 1
                and before.input("pipe_req_ready") == 1
            ):
                stale_final += 1
        await uca_probe_queue_env.offer_probe(ProbeRequest(param=0, address=0x9100, data=0))
        p4, _ = await uca_probe_queue_env.handshake_pipe_req()
        p4_id = MainPipeRequest.from_output(p4).request_id
        uca_probe_queue_env.check(
            "M-RESP-REPLAY1",
            expected=(second_bits, 1, 0),
            actual=(reissue_bits, reissue_count, extra),
        )
        uca_probe_queue_env.coverage.sample_pipe_resp("replay1")
        uca_probe_queue_env.check(
            "M-RESP-REPLAY0",
            expected=(0, 1),
            actual=(stale_final, p4_id),
        )
        await uca_probe_queue_env.finish(observe_cycles=1)


@pytest.mark.scenario("S-REPLAY-RETRY")
async def test_replay_retry(uca_probe_queue_env):
    async with uca_probe_queue_env:
        await uca_probe_queue_env.reset()
        await uca_probe_queue_env.offer_probe(ProbeRequest(param=1, address=0x9200, data=0x3))
        first, _ = await uca_probe_queue_env.handshake_pipe_req()
        first_bits = _pipe_bits(first)

        tag = EvictRequest(
            kind="tag",
            addr=0x9300,
            vaddr=0x9300,
            way_en=0x3,
            clean_only=0,
            probe=0,
            probe_id=0,
        )
        data = EvictRequest(
            kind="data",
            addr=0x9340,
            vaddr=0x9340,
            way_en=0xC,
            clean_only=1,
            probe=0,
            probe_id=1,
        )
        await uca_probe_queue_env.offer_tag_evict(tag)
        await uca_probe_queue_env.offer_data_evict(data)
        await uca_probe_queue_env.handshake_pipe_req()
        await uca_probe_queue_env.handshake_pipe_req()

        await uca_probe_queue_env.pulse_pipe_resp(response_id=0, replay=1)
        interlock_count = 0
        ready_pair = None
        for _ in range(5):
            before, _ = await uca_probe_queue_env.step(pipe_req_ready=1)
            if ready_pair is None:
                ready_pair = (
                    before.output("tag_evict_ready"),
                    before.output("data_evict_ready"),
                )
            if (
                before.output("pipe_req_valid") == 1
                and before.input("pipe_req_ready") == 1
            ):
                interlock_count += 1
        uca_probe_queue_env.check(
            "M-RETRY-INTERLOCK",
            expected=(0, 0, 0),
            actual=(interlock_count, *ready_pair),
        )
        uca_probe_queue_env.coverage.sample_replay_retry("evict_busy_suppress")

        await uca_probe_queue_env.pulse_evict_done(bits=1)
        await uca_probe_queue_env.pulse_evict_done(bits=0)
        after_done = uca_probe_queue_env.snapshot()
        reissued_ready_pair = (
            after_done.output("tag_evict_ready"),
            after_done.output("data_evict_ready"),
        )
        reissue, _ = await uca_probe_queue_env.handshake_pipe_req(timeout_cycles=16)
        reissue_bits = _pipe_bits(reissue)
        reissue_count = int(
            reissue.output("pipe_req_valid") == 1
            and reissue.input("pipe_req_ready") == 1
        )
        extra = 0
        for _ in range(4):
            before, _ = await uca_probe_queue_env.step(pipe_req_ready=1)
            if (
                before.output("pipe_req_valid") == 1
                and before.input("pipe_req_ready") == 1
            ):
                extra += 1
        await uca_probe_queue_env.pulse_pipe_resp(response_id=0, replay=0)
        stale = 0
        for _ in range(4):
            before, _ = await uca_probe_queue_env.step(pipe_req_ready=1)
            if (
                before.output("pipe_req_valid") == 1
                and before.input("pipe_req_ready") == 1
            ):
                stale += 1
        await uca_probe_queue_env.offer_probe(ProbeRequest(param=2, address=0x9380, data=0))
        reused, _ = await uca_probe_queue_env.handshake_pipe_req()
        reused_id = MainPipeRequest.from_output(reused).request_id
        uca_probe_queue_env.check(
            "M-RETRY-REISSUE",
            expected=(first_bits, 1, 0, 0, 0, (1, 1)),
            actual=(
                reissue_bits,
                reissue_count,
                extra,
                stale,
                reused_id,
                reissued_ready_pair,
            ),
        )
        uca_probe_queue_env.coverage.sample_replay_retry("reissued")
        await uca_probe_queue_env.finish(observe_cycles=1)


@pytest.mark.scenario("S-RESET")
async def test_reset(uca_probe_queue_env):
    async with uca_probe_queue_env:
        await uca_probe_queue_env.reset()
        for i in range(8):
            await uca_probe_queue_env.offer_probe(
                ProbeRequest(
                    param=i % 4,
                    address=0x40000 + i * 0x40,
                    data=(i & 1) | ((i % 4) << 1),
                )
            )
        await uca_probe_queue_env.offer_tag_evict(
            EvictRequest(
                kind="tag",
                addr=0x50000,
                vaddr=0x50000,
                way_en=0x1,
                clean_only=0,
                probe=0,
                probe_id=0,
            )
        )
        await uca_probe_queue_env.offer_data_evict(
            EvictRequest(
                kind="data",
                addr=0x50040,
                vaddr=0x50040,
                way_en=0x2,
                clean_only=0,
                probe=0,
                probe_id=1,
            )
        )
        pre_reset = await uca_probe_queue_env.wait_pipe_req(timeout_cycles=16)
        assert pre_reset.output("pipe_req_valid") == 1
        assert pre_reset.output("probe_ready") == 0
        assert pre_reset.output("tag_evict_ready") == 0
        assert pre_reset.output("data_evict_ready") == 0

        released = await uca_probe_queue_env.reset(hold_cycles=2, release_cycles=1)
        stale = 0
        for _ in range(4):
            before, _ = await uca_probe_queue_env.step(pipe_req_ready=0)
            if before.output("pipe_req_valid") == 1:
                stale += 1
        uca_probe_queue_env.check(
            "M-RESET-CLEAR",
            expected=(1, 1, 1, 0, 0),
            actual=(
                released.output("probe_ready"),
                released.output("tag_evict_ready"),
                released.output("data_evict_ready"),
                released.output("pipe_req_valid"),
                stale,
            ),
        )
        uca_probe_queue_env.coverage.sample_reset("in_flight_reset")

        await uca_probe_queue_env.offer_probe(ProbeRequest(param=3, address=0x60000, data=0x2))
        emitted = await uca_probe_queue_env.wait_pipe_req(timeout_cycles=16)
        handshake, _ = await uca_probe_queue_env.handshake_pipe_req()
        decoded = MainPipeRequest.from_output(handshake)
        uca_probe_queue_env.check(
            "M-RESET-RECOVER",
            expected=(3, 0, 0x60000, 0, 1),
            actual=(
                decoded.probe_param,
                decoded.probe_need_data,
                decoded.addr,
                decoded.request_id,
                int(
                    emitted.output("pipe_req_valid") == 1
                    and handshake.output("pipe_req_valid") == 1
                    and handshake.input("pipe_req_ready") == 1
                ),
            ),
        )
        uca_probe_queue_env.coverage.sample_reset("recover_after_reset")
        await uca_probe_queue_env.finish(observe_cycles=1)
