"""Replayable constrained-random ProbeQueue scenario checks."""

import random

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


def _key(snapshot):
    req = MainPipeRequest.from_output(snapshot)
    return (
        req.local_evict,
        req.local_evict_tag,
        req.cmd,
        req.addr,
        req.request_id,
    )


def _rng(request):
    return random.Random(request.config.getoption("toffee_ut_seed"))


def _random_probe(rng):
    return ProbeRequest(
        param=rng.randrange(4),
        address=rng.getrandbits(48),
        data=rng.getrandbits(256),
    )


@pytest.mark.random
@pytest.mark.scenario("S-PROBE-ACCEPT")
@pytest.mark.scenario("S-PROBE-FIELDS")
@pytest.mark.scenario("S-PROBE-ID")
@pytest.mark.scenario("S-PROBE-PARAM")
@pytest.mark.scenario("S-PROBE-VADDR")
@pytest.mark.scenario("S-PIPE-REQ-STABLE")
async def test_random_probe_fields_and_backpressure(uca_probe_queue_env, request):
    rng = _rng(request)
    async with uca_probe_queue_env:
        idle = await uca_probe_queue_env.reset()
        uca_probe_queue_env.check(
            "M-ACCEPT-IDLE",
            expected=1,
            actual=idle.output("probe_ready"),
        )
        params = [0, 1, 2, 3]
        aliases = [0, 1, 2, 3]
        rng.shuffle(params)
        rng.shuffle(aliases)
        requests = []
        for index in range(12):
            param = params[index] if index < 4 else rng.randrange(4)
            alias = aliases[index] if index < 4 else rng.randrange(4)
            need_data = rng.randrange(2)
            data = (rng.getrandbits(253) << 3) | (alias << 1) | need_data
            requests.append(
                ProbeRequest(
                    param=param,
                    address=rng.getrandbits(48),
                    data=data,
                )
            )

        structures = {}
        for index, probe in enumerate(requests):
            await uca_probe_queue_env.offer_probe(probe)
            assert uca_probe_queue_env.accepted_probe_count == index + 1
            first = await uca_probe_queue_env.wait_pipe_req(timeout_cycles=16)
            first_bits = _pipe_bits(first)
            uca_probe_queue_env.check(
                "M-ACCEPT-FIRE",
                expected=1,
                actual=first.output("pipe_req_valid"),
            )

            hold_cycles = rng.randrange(1, 5)
            held = []
            for _ in range(hold_cycles):
                before, _ = await uca_probe_queue_env.step(pipe_req_ready=0)
                held.append((before.output("pipe_req_valid"), _pipe_bits(before)))
            uca_probe_queue_env.check(
                "M-STABLE-HOLD",
                expected=((1, first_bits),) * hold_cycles,
                actual=tuple(held),
            )

            handshake, _ = await uca_probe_queue_env.handshake_pipe_req(timeout_cycles=16)
            decoded = MainPipeRequest.from_output(handshake)
            expected_vaddr = (probe.alias << 12) | (probe.address & 0xFFF)
            uca_probe_queue_env.check(
                "M-FIELDS-MAP",
                expected=(probe.param, probe.need_data, probe.address),
                actual=(
                    decoded.probe_param,
                    decoded.probe_need_data,
                    decoded.addr,
                ),
            )
            uca_probe_queue_env.check(
                "M-VADDR-ALIAS",
                expected=expected_vaddr,
                actual=decoded.vaddr,
            )
            uca_probe_queue_env.check(
                "M-VADDR-HIGH",
                expected=(expected_vaddr, probe.address),
                actual=(decoded.vaddr, decoded.addr),
            )
            uca_probe_queue_env.check(
                "M-PARAM-PASSTHROUGH",
                expected=probe.param,
                actual=decoded.probe_param,
            )
            uca_probe_queue_env.check(
                "M-ID-ENTRY",
                expected=(0, 0),
                actual=(decoded.request_id, decoded.request_id >> 3),
            )
            uca_probe_queue_env.check(
                "M-ID-ENCODING",
                expected=(0, 0, 0, 0, 0),
                actual=(
                    decoded.cmd,
                    decoded.local_evict,
                    decoded.local_evict_tag,
                    decoded.local_evict_clean_only,
                    decoded.local_evict_way_en,
                ),
            )
            uca_probe_queue_env.sample_probe_fields(handshake)
            structures.setdefault(probe.param, set()).add(
                (
                    decoded.cmd,
                    decoded.local_evict,
                    decoded.local_evict_tag,
                    decoded.local_evict_clean_only,
                    decoded.local_evict_way_en,
                )
            )

            extra = 0
            for _ in range(3):
                before, _ = await uca_probe_queue_env.step(pipe_req_ready=1)
                if (
                    before.output("pipe_req_valid") == 1
                    and before.input("pipe_req_ready") == 1
                ):
                    extra += 1
            uca_probe_queue_env.check(
                "M-FIELDS-ONCE",
                expected=(1, 0),
                actual=(
                    int(
                        handshake.output("pipe_req_valid") == 1
                        and handshake.input("pipe_req_ready") == 1
                    ),
                    extra,
                ),
            )
            uca_probe_queue_env.check(
                "M-STABLE-ONCE",
                expected=(1, 0),
                actual=(
                    int(
                        handshake.output("pipe_req_valid") == 1
                        and handshake.input("pipe_req_ready") == 1
                    ),
                    extra,
                ),
            )

            await uca_probe_queue_env.pulse_pipe_resp(
                response_id=decoded.request_id,
                replay=0,
            )
            after_release = uca_probe_queue_env.snapshot()
            uca_probe_queue_env.check(
                "M-ACCEPT-IDLE",
                expected=1,
                actual=after_release.output("probe_ready"),
            )

        uca_probe_queue_env.check(
            "M-PARAM-ISOMORPHIC",
            expected=1,
            actual=int(
                all(
                    structures.get(param) == {(0, 0, 0, 0, 0)}
                    for param in range(4)
                )
            ),
        )
        await uca_probe_queue_env.finish(observe_cycles=1)


@pytest.mark.random
@pytest.mark.scenario("S-ALLOC-ORDER")
@pytest.mark.scenario("S-ENTRY-BUSY")
@pytest.mark.scenario("S-PIPE-RESP")
@pytest.mark.scenario("S-PROBE-ACCEPT")
@pytest.mark.scenario("S-PROBE-FIELDS")
@pytest.mark.scenario("S-PROBE-ID")
async def test_random_alloc_replay_histories(uca_probe_queue_env, request):
    rng = _rng(request)
    async with uca_probe_queue_env:
        idle = await uca_probe_queue_env.reset()
        uca_probe_queue_env.check(
            "M-ACCEPT-IDLE",
            expected=1,
            actual=idle.output("probe_ready"),
        )
        busy = {}
        for entry_id in range(8):
            probe = _random_probe(rng)
            await uca_probe_queue_env.offer_probe(probe)
            snapshot, _ = await uca_probe_queue_env.handshake_pipe_req(timeout_cycles=16)
            decoded = MainPipeRequest.from_output(snapshot)
            uca_probe_queue_env.check(
                "M-ALLOC-LOWEST",
                expected=entry_id,
                actual=decoded.request_id,
            )
            uca_probe_queue_env.check(
                "M-ID-ENTRY",
                expected=(entry_id, 0),
                actual=(decoded.request_id, decoded.request_id >> 3),
            )
            uca_probe_queue_env.check(
                "M-FIELDS-MAP",
                expected=(probe.param, probe.need_data, probe.address),
                actual=(
                    decoded.probe_param,
                    decoded.probe_need_data,
                    decoded.addr,
                ),
            )
            busy[entry_id] = (probe, _pipe_bits(snapshot))

        extra = _random_probe(rng)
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
        assert uca_probe_queue_env.accepted_probe_count == 8

        for _ in range(18):
            if busy:
                response_id = rng.choice(sorted(busy))
                _, stored_bits = busy[response_id]
                if rng.random() < 0.3:
                    await uca_probe_queue_env.pulse_pipe_resp(
                        response_id=response_id,
                        replay=1,
                    )
                    reissue, _ = await uca_probe_queue_env.handshake_pipe_req(timeout_cycles=16)
                    extra_reissues = 0
                    for _ in range(2):
                        observed, _ = await uca_probe_queue_env.step(pipe_req_ready=1)
                        if (
                            observed.output("pipe_req_valid") == 1
                            and observed.input("pipe_req_ready") == 1
                        ):
                            extra_reissues += 1
                    uca_probe_queue_env.check(
                        "M-RESP-REPLAY1",
                        expected=(stored_bits, 1, 0),
                        actual=(
                            _pipe_bits(reissue),
                            1,
                            extra_reissues,
                        ),
                    )
                else:
                    await uca_probe_queue_env.pulse_pipe_resp(
                        response_id=response_id,
                        replay=0,
                    )
                    del busy[response_id]
                    stale = 0
                    for _ in range(2):
                        observed, _ = await uca_probe_queue_env.step(pipe_req_ready=1)
                        if (
                            observed.output("pipe_req_valid") == 1
                            and observed.input("pipe_req_ready") == 1
                        ):
                            stale += 1
                    uca_probe_queue_env.check(
                        "M-RESP-REPLAY0",
                        expected=0,
                        actual=stale,
                    )

            if busy and rng.random() < 0.25:
                free_ids = [entry_id for entry_id in range(8) if entry_id not in busy]
                if free_ids:
                    mismatch_id = rng.choice(free_ids)
                    await uca_probe_queue_env.pulse_pipe_resp(
                        response_id=mismatch_id,
                        replay=1,
                    )
                    stale = 0
                    for _ in range(2):
                        observed, _ = await uca_probe_queue_env.step(pipe_req_ready=1)
                        if (
                            observed.output("pipe_req_valid") == 1
                            and observed.input("pipe_req_ready") == 1
                        ):
                            stale += 1
                    uca_probe_queue_env.check(
                        "M-RESP-MISMATCH",
                        expected=0,
                        actual=stale,
                    )

            if len(busy) < 8 and (not busy or rng.random() < 0.65):
                probe = _random_probe(rng)
                expected_id = min(
                    entry_id for entry_id in range(8) if entry_id not in busy
                )
                busy_before = set(busy)
                await uca_probe_queue_env.offer_probe(probe)
                snapshot, _ = await uca_probe_queue_env.handshake_pipe_req(timeout_cycles=16)
                decoded = MainPipeRequest.from_output(snapshot)
                uca_probe_queue_env.check(
                    "M-ALLOC-LOWEST",
                    expected=expected_id,
                    actual=decoded.request_id,
                )
                uca_probe_queue_env.check(
                    "M-BUSY-HOLD",
                    expected=(expected_id, 0),
                    actual=(
                        decoded.request_id,
                        int(decoded.request_id in busy_before),
                    ),
                )
                uca_probe_queue_env.check(
                    "M-ID-ENTRY",
                    expected=(expected_id, 0),
                    actual=(decoded.request_id, decoded.request_id >> 3),
                )
                uca_probe_queue_env.check(
                    "M-FIELDS-MAP",
                    expected=(probe.param, probe.need_data, probe.address),
                    actual=(
                        decoded.probe_param,
                        decoded.probe_need_data,
                        decoded.addr,
                    ),
                )
                busy[expected_id] = (probe, _pipe_bits(snapshot))

        for response_id in sorted(busy):
            await uca_probe_queue_env.pulse_pipe_resp(response_id=response_id, replay=0)
            del busy[response_id]

        stale = 0
        for _ in range(3):
            observed, _ = await uca_probe_queue_env.step(pipe_req_ready=1)
            if (
                observed.output("pipe_req_valid") == 1
                and observed.input("pipe_req_ready") == 1
            ):
                stale += 1
        uca_probe_queue_env.check(
            "M-RESP-REPLAY0",
            expected=0,
            actual=stale,
        )
        drained = uca_probe_queue_env.snapshot()
        uca_probe_queue_env.check(
            "M-ACCEPT-IDLE",
            expected=1,
            actual=drained.output("probe_ready"),
        )

        final_probe = _random_probe(rng)
        await uca_probe_queue_env.offer_probe(final_probe)
        snapshot, _ = await uca_probe_queue_env.handshake_pipe_req(timeout_cycles=16)
        reused_id = MainPipeRequest.from_output(snapshot).request_id
        uca_probe_queue_env.check(
            "M-ALLOC-REUSE",
            expected=(1, 0),
            actual=(drained.output("probe_ready"), reused_id),
        )
        uca_probe_queue_env.check(
            "M-BUSY-REUSE",
            expected=(0, 0),
            actual=(0, reused_id),
        )
        await uca_probe_queue_env.finish(observe_cycles=1)


@pytest.mark.random
@pytest.mark.scenario("S-EVICT-FIELDS")
async def test_random_evict_fields(uca_probe_queue_env, request):
    rng = _rng(request)
    async with uca_probe_queue_env:
        await uca_probe_queue_env.reset()
        for kind in ("tag", "data"):
            for _ in range(3):
                addr = (rng.getrandbits(42) << 6) | rng.randrange(1, 64)
                vaddr = (rng.getrandbits(44) << 6) | rng.randrange(1, 64)
                evict = EvictRequest(
                    kind=kind,
                    addr=addr,
                    vaddr=vaddr,
                    way_en=rng.randrange(16),
                    clean_only=rng.randrange(2),
                    probe=rng.randrange(2),
                    probe_id=rng.randrange(8),
                )
                if kind == "tag":
                    await uca_probe_queue_env.offer_tag_evict(evict)
                else:
                    await uca_probe_queue_env.offer_data_evict(evict)
                snapshot, _ = await uca_probe_queue_env.handshake_pipe_req(timeout_cycles=16)
                decoded = MainPipeRequest.from_output(snapshot)
                expected = (
                    1,
                    1 if kind == "tag" else 0,
                    0x10,
                    2,
                    1,
                    evict.clean_only,
                    evict.way_en,
                    evict.addr & ~0x3F,
                    evict.vaddr & ~0x3F,
                    evict.probe_id,
                )
                actual = (
                    decoded.local_evict,
                    decoded.local_evict_tag,
                    decoded.cmd,
                    decoded.probe_param,
                    decoded.probe_need_data,
                    decoded.local_evict_clean_only,
                    decoded.local_evict_way_en,
                    decoded.addr,
                    decoded.vaddr,
                    decoded.request_id,
                )
                checkpoint = (
                    "M-EVICT-TAG-FIELDS"
                    if kind == "tag"
                    else "M-EVICT-DATA-FIELDS"
                )
                uca_probe_queue_env.check(checkpoint, expected=expected, actual=actual)
                await uca_probe_queue_env.pulse_evict_done(bits=1 if kind == "tag" else 0)
        await uca_probe_queue_env.finish(observe_cycles=1)


@pytest.mark.random
@pytest.mark.scenario("S-ARB-RR")
async def test_random_arb_rr_backpressure(uca_probe_queue_env, request):
    rng = _rng(request)
    async with uca_probe_queue_env:
        await uca_probe_queue_env.reset()
        probes = []
        for entry_id in range(8):
            probe = _random_probe(rng)
            probes.append(probe)
            await uca_probe_queue_env.offer_probe(probe)
        tag = EvictRequest(
            kind="tag",
            addr=rng.getrandbits(48),
            vaddr=rng.getrandbits(50),
            way_en=rng.randrange(16),
            clean_only=rng.randrange(2),
            probe=0,
            probe_id=rng.randrange(8),
        )
        data = EvictRequest(
            kind="data",
            addr=rng.getrandbits(48),
            vaddr=rng.getrandbits(50),
            way_en=rng.randrange(16),
            clean_only=rng.randrange(2),
            probe=0,
            probe_id=rng.randrange(8),
        )
        await uca_probe_queue_env.offer_tag_evict(tag)
        await uca_probe_queue_env.offer_data_evict(data)

        expected_order = tuple(
            [(0, 0, 0, probe.address, entry_id) for entry_id, probe in enumerate(probes)]
            + [
                (1, 1, 0x10, tag.addr & ~0x3F, tag.probe_id),
                (1, 0, 0x10, data.addr & ~0x3F, data.probe_id),
            ]
        )
        first = await uca_probe_queue_env.wait_pipe_req(timeout_cycles=16)
        first_key = _key(first)
        hold_cycles = rng.randrange(1, 5)
        held = []
        for _ in range(hold_cycles):
            before, _ = await uca_probe_queue_env.step(pipe_req_ready=0)
            held.append((before.output("pipe_req_valid"), _key(before)))
        uca_probe_queue_env.check(
            "M-ARB-BACKPRESSURE",
            expected=((1, first_key),) * hold_cycles,
            actual=tuple(held),
        )

        order = []
        for _ in range(10):
            snapshot, _ = await uca_probe_queue_env.handshake_pipe_req(timeout_cycles=16)
            order.append(_key(snapshot))
        uca_probe_queue_env.check(
            "M-ARB-ORDER",
            expected=expected_order,
            actual=tuple(order),
        )
        uca_probe_queue_env.check(
            "M-ARB-ALLSERVED",
            expected=(10, 10),
            actual=(len(order), len(set(order))),
        )
        await uca_probe_queue_env.finish(observe_cycles=1)
