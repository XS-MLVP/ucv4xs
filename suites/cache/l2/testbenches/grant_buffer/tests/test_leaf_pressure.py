"""Leaf feedback transitions with explicitly isolated resource reservations.

The parent does not let an arbitrary producer keep H stalled or inject a
reservation above capacity. Check the pin contract without giving these
diagnostic histories production-path coverage credit.
"""

import pytest

from ..env import GrantBufferEnvironment
from ..transactions import CycleIntent, Opcode, PipeStage
from .test_scenario_templates import _task


@pytest.fixture
async def pressure_probe(grant_buffer_native_dut):
    async with GrantBufferEnvironment(grant_buffer_native_dut, capture=False) as agent:
        yield agent
        agent.require_finished()


@pytest.mark.parametrize("resource,limit", [("D", 16), ("E", 16), ("H", 10)])
async def test_isolated_resource_feedback_and_release(pressure_probe, resource, limit):
    """Fill, over-reserve one pipe stage, and check recovery with exact UID drain."""
    env = pressure_probe
    opcode = {"D": Opcode.RELEASE_ACK, "E": Opcode.GRANT, "H": Opcode.HINT_ACK}[resource]

    def check(edge, count):
        block_a, _, block_c, block_mshr = edge.feedback
        assert (block_a, block_c, block_mshr) == (
            count >= limit, resource == "D" and count >= limit, count >= limit - 1
        ), (resource, count, edge.feedback)

    for uid in range(limit):
        task = _task(uid, opcode=opcode, from_local_prefetch=resource == "H")
        offered = await env.cycle(CycleIntent(task=task))
        assert offered.ingress_accepted and offered.ingress_uid == uid
        check(offered, uid)
        if resource == "E":
            delivered = await env.cycle(CycleIntent(d_ready=True))
            assert delivered.d_fire and delivered.d_uid == uid
            check(delivered, uid + 1)

    # No extra task is admitted. Only one reservation input changes.
    empty = PipeStage()
    single = PipeStage(True, 4 if resource == "D" else 1)
    for stage in range(4):
        pipes = tuple(single if i == stage else empty for i in range(4))
        probe = await env.cycle(CycleIntent(pipes=pipes))
        assert not (probe.ingress_accepted or probe.d_fire or probe.e_fire or probe.h_fire)
        check(probe, limit + 1)
        check(await env.cycle(), limit)

    for uid in range(limit):
        edge = await env.cycle(CycleIntent(
            d_ready=resource == "D", h_ready=resource == "H",
            ack=env.grant_ack(uid) if resource == "E" else None,
        ))
        check(edge, limit - uid)
        assert (edge.d_fire, edge.e_fire, edge.h_fire) == (
            resource == "D", resource == "E", resource == "H"
        )
        if resource == "D":
            assert edge.d_uid == uid
    check(await env.cycle(), 0)
    await env.finish(observe_cycles=3)
