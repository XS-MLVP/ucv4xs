"""Deterministic bus-pattern coverage for ProbeQueue."""

import pytest

from suites.memblock.dcache.testbenches.probe_queue.env.ucagent import MainPipeRequest
from suites.memblock.dcache.testbenches.probe_queue.transactions.ucagent import EvictRequest, ProbeRequest

ALL_ONES_48 = (1 << 48) - 1
ALL_ONES_50 = (1 << 50) - 1
ALL_ONES_256 = (1 << 256) - 1


def _decoded(snapshot):
    return MainPipeRequest.from_output(snapshot)


async def _fill_and_drain_probes(uca_probe_queue_env, probe):
    entry_ids = []
    for _ in range(8):
        await uca_probe_queue_env.offer_probe(probe)
    for _ in range(8):
        snapshot, _ = await uca_probe_queue_env.handshake_pipe_req(timeout_cycles=16)
        decoded = _decoded(snapshot)
        entry_ids.append(decoded.request_id)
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
            expected=(probe.alias << 12) | (probe.address & 0xFFF),
            actual=decoded.vaddr,
        )
        uca_probe_queue_env.check(
            "M-ID-ENTRY",
            expected=(decoded.request_id, 0),
            actual=(decoded.request_id, decoded.request_id >> 3),
        )
    assert sorted(entry_ids) == list(range(8))
    for entry_id in range(8):
        await uca_probe_queue_env.pulse_pipe_resp(response_id=entry_id, replay=0)
    assert uca_probe_queue_env.snapshot().output("probe_ready") == 1


async def _check_evict_pattern(uca_probe_queue_env, evict):
    if evict.kind == "tag":
        await uca_probe_queue_env.offer_tag_evict(evict)
    else:
        await uca_probe_queue_env.offer_data_evict(evict)
    snapshot, _ = await uca_probe_queue_env.handshake_pipe_req(timeout_cycles=16)
    decoded = _decoded(snapshot)
    uca_probe_queue_env.check(
        "M-EVICT-TAG-FIELDS" if evict.kind == "tag" else "M-EVICT-DATA-FIELDS",
        expected=(
            1,
            1 if evict.kind == "tag" else 0,
            0x10,
            2,
            1,
            evict.clean_only,
            evict.way_en,
            evict.addr & ~0x3F,
            evict.vaddr & ~0x3F,
            evict.probe_id,
        ),
        actual=(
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
        ),
    )
    await uca_probe_queue_env.pulse_evict_done(bits=1 if evict.kind == "tag" else 0)


@pytest.mark.scenario("S-EVICT-FIELDS")
@pytest.mark.scenario("S-LRSC-OTHER-BLOCK")
@pytest.mark.scenario("S-PROBE-ACCEPT")
@pytest.mark.scenario("S-PROBE-FIELDS")
@pytest.mark.scenario("S-PROBE-ID")
@pytest.mark.scenario("S-PROBE-VADDR")
@pytest.mark.scenario("S-ARB-RR")
async def test_bus_pattern_toggle_coverage(uca_probe_queue_env):
    async with uca_probe_queue_env:
        await uca_probe_queue_env.reset()
        for pattern in (0, ALL_ONES_48, 0):
            snap = await uca_probe_queue_env.cycle(
                lrsc_locked_block_valid=0,
                lrsc_locked_block_bits=pattern,
            )
            uca_probe_queue_env.check(
                "M-ACCEPT-IDLE",
                expected=1,
                actual=snap.output("probe_ready"),
            )
            assert snap.output("pipe_req_valid") == 0

        await _fill_and_drain_probes(
            uca_probe_queue_env,
            ProbeRequest(
                param=3,
                address=ALL_ONES_48,
                data=ALL_ONES_256,
            ),
        )
        await _fill_and_drain_probes(
            uca_probe_queue_env,
            ProbeRequest(param=0, address=0, data=0),
        )

        for kind in ("tag", "data"):
            await _check_evict_pattern(
                uca_probe_queue_env,
                EvictRequest(
                    kind=kind,
                    addr=ALL_ONES_48,
                    vaddr=ALL_ONES_50,
                    way_en=0xF,
                    clean_only=1,
                    probe=1,
                    probe_id=7,
                ),
            )
        for kind in ("tag", "data"):
            await _check_evict_pattern(
                uca_probe_queue_env,
                EvictRequest(
                    kind=kind,
                    addr=0,
                    vaddr=0,
                    way_en=0,
                    clean_only=0,
                    probe=0,
                    probe_id=0,
                ),
            )

        for _ in range(3):
            await uca_probe_queue_env.offer_probe(ProbeRequest(param=0, address=0, data=0))
            snapshot, _ = await uca_probe_queue_env.handshake_pipe_req(timeout_cycles=16)
            assert _decoded(snapshot).request_id in range(3)

        await uca_probe_queue_env.offer_data_evict(
            EvictRequest(
                kind="data",
                addr=0,
                vaddr=0,
                way_en=0,
                clean_only=0,
                probe=0,
                probe_id=0,
            )
        )
        await uca_probe_queue_env.handshake_pipe_req(timeout_cycles=16)
        await uca_probe_queue_env.pulse_evict_done(bits=0)

        await uca_probe_queue_env.offer_probe(ProbeRequest(param=0, address=0, data=0))
        snapshot, _ = await uca_probe_queue_env.handshake_pipe_req(timeout_cycles=16)
        uca_probe_queue_env.check(
            "M-ID-ENTRY",
            expected=(3, 0),
            actual=(
                _decoded(snapshot).request_id,
                _decoded(snapshot).request_id >> 3,
            ),
        )

        await uca_probe_queue_env.offer_data_evict(
            EvictRequest(
                kind="data",
                addr=0,
                vaddr=0,
                way_en=0,
                clean_only=0,
                probe=0,
                probe_id=0,
            )
        )
        await uca_probe_queue_env.handshake_pipe_req(timeout_cycles=16)
        await uca_probe_queue_env.pulse_evict_done(bits=0)

        await uca_probe_queue_env.offer_probe(ProbeRequest(param=0, address=0, data=0))
        snapshot, _ = await uca_probe_queue_env.handshake_pipe_req(timeout_cycles=16)
        uca_probe_queue_env.check(
            "M-ID-ENTRY",
            expected=(4, 0),
            actual=(
                _decoded(snapshot).request_id,
                _decoded(snapshot).request_id >> 3,
            ),
        )

        for entry_id in range(5):
            await uca_probe_queue_env.pulse_pipe_resp(response_id=entry_id, replay=0)
        assert uca_probe_queue_env.snapshot().output("probe_ready") == 1
        await uca_probe_queue_env.finish(observe_cycles=1)
