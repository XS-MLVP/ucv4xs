"""Native transaction-API tests for the active L2Cache verification scenarios.

Each test is linked to an active scenario in
``docs/spec/verification/l2_cache_pipeline.md``. Scripted commands and peer
levels come only from the verification specification and fixed input history;
expected lane fields are projected from the declared lane widths, and expected
return data comes from the independent reference model. Coverage is credited
only after the phase checker compares the complete stable boundary.

All local requirements are inferred port-level characterizations. Out-of-range
codes, zero-ack capture, double enables and broadcast probes do not establish
production legality, target acceptance, response validity or system completion.
"""

from dataclasses import replace
import os
import random

import pytest

from suites.soc.mbist.testbenches.l2_cache_pipeline.env.transactions import Command, Expectation, Feedback, IDLE, PortsExpected
from suites.soc.mbist.testbenches.l2_cache_pipeline.model import L2CacheModel, LANE_ARRAY_INTERVALS, LANE_VISIBLE_WIDTHS


pytestmark = pytest.mark.api

_ALL_LANES = (0, 1, 2, 3, 4)
_RANDOM_SEED = int(os.environ.get("UCV_SEED", os.environ.get("TOFFEE_UT_SEED", "1")))
_QUIET = (Feedback(0, 0),) * 5
_IDLE_PORTS = PortsExpected((IDLE,) * 5, ack=0, data=None)
_SOURCE = (
    "docs/spec/verification/l2_cache_pipeline.md#oracle-sampling; "
    "fixed scripted input history and declared lane-width table"
)


def _command(array, signature, *, req=1, broadcast=0, read=1, write=0):
    """Build one complete, width-valid command with distinguishable fields."""
    return Command(
        array=array,
        all=broadcast,
        req=req,
        writeen=write,
        readen=read,
        be=(1 << 63) | 0x180 | signature,
        addr=0x1800 | 0x300 | signature,
        indata=(1 << 255) | (1 << 148) | (1 << 147) | signature,
        addr_rd=0x1000 | 0x300 | (0x40 + signature),
    )


def _ports(captured, lanes, data, *, ack=0):
    """Project fixed captured fields onto declared visible lane widths."""
    outputs = []
    for lane, array_mask in enumerate((0x1F, 0x3F, 0x3F, 0x7F, 0x7F)):
        selected = lane in lanes
        addr_mask = 0x1FF if lane == 0 else 0x1FFF
        be_mask = (1 << 64) - 1 if lane == 0 else 0xFF
        data_mask = (1 << 256) - 1 if lane == 0 else (1 << 148) - 1
        outputs.append(
            Command(
                array=captured.array & array_mask if selected else 0,
                all=captured.all if selected else 0,
                req=captured.req,
                writeen=captured.writeen if selected else 0,
                readen=captured.readen if selected else 0,
                be=captured.be & be_mask,
                addr=captured.addr & addr_mask if selected else 0,
                indata=captured.indata & data_mask,
                addr_rd=captured.addr_rd & addr_mask if selected else 0,
            )
        )
    return PortsExpected(tuple(outputs), ack=ack, data=data)


def _with_ack(data, high=()):
    high = frozenset(high)
    return tuple(
        Feedback(int(lane in high), value) for lane, value in enumerate(data)
    )


class _Scenario:
    """Drive one finite scenario through the registered transaction API."""

    def __init__(self, agent, scenario, checkpoint):
        self.agent = agent
        self.source = f"{_SOURCE}; scenario {scenario}"
        self.checked = frozenset({checkpoint})
        self.outputs = _IDLE_PORTS
        self.clock = 0
        self.rises = 0
        self.tick = 0

    def _expect(self, outputs, credit):
        previous_full = self.outputs.data is not None
        can_credit = credit and previous_full and outputs.data is not None
        return Expectation(
            outputs,
            self.source,
            self.checked if can_credit else frozenset(),
        )

    async def settle(self, *, command=None, feedback=None, outputs=None, credit=False):
        if outputs is None:
            outputs = self.outputs
        boundary = await self.agent.settle(
            self._expect(outputs, credit),
            command=command,
            feedback=feedback,
        )
        assert (
            boundary.phase,
            boundary.tick,
            boundary.snapshot.clock,
            boundary.uid,
        ) == ("interedge", self.tick, self.clock, None)
        self.outputs = outputs
        return boundary

    async def fall(self, *, credit=False):
        boundary = await self.agent.fall(self._expect(self.outputs, credit))
        self.tick += 1
        assert (
            boundary.phase,
            boundary.tick,
            boundary.snapshot.clock,
            boundary.uid,
        ) == ("fall", self.tick, 0, None)
        self.clock = 0
        return boundary

    async def reset(self, asserted, outputs):
        boundary = await self.agent.reset(asserted, self._expect(outputs, True))
        phase = "assert" if asserted else "release"
        assert (
            boundary.phase,
            boundary.tick,
            boundary.snapshot.clock,
            boundary.uid,
        ) == (phase, self.tick, self.clock, None)
        self.outputs = outputs
        return boundary

    async def cycle(
        self,
        command,
        outputs,
        *,
        feedback=_QUIET,
        pre=None,
        credit=True,
    ):
        if self.clock:
            await self.fall()
        await self.settle(
            command=command,
            feedback=feedback,
            outputs=pre,
        )
        boundary = await self.agent.rise(self._expect(outputs, credit))
        self.tick += 1 if self.rises else 2
        self.rises += 1
        assert (
            boundary.phase,
            boundary.tick,
            boundary.snapshot.clock,
            boundary.uid,
        ) == ("rise", self.tick, 1, self.rises)
        self.clock = 1
        self.outputs = outputs
        return boundary

    def finish(self, rises):
        assert self.rises == rises
        self.agent.finish()
        print(f"Compared {rises} planned local rises through tick {self.tick}")


@pytest.mark.scenario("S-CLOCK-PHASE")
async def test_clock_phase_capture(l2_cache_pipeline_env):
    """Verify interedge, falling-edge and rising-edge sampling boundaries."""
    seed = _command(0x11, 1)
    updated = _command(0x47, 2, read=0, write=1)
    first_feedback = _with_ack((1 << 205, 0x21, 0x31, 0x41, 0x51))
    next_feedback = _with_ack((0x12, 0x22, 0x32, 0x42, 0x52))
    old = _ports(seed, (1,), 1 << 205)
    new = _ports(updated, (4,), 0x22)
    async with l2_cache_pipeline_env() as agent:
        scenario = _Scenario(agent, "S-CLOCK-PHASE", "CK-INPUT-KNOWN")
        await scenario.cycle(seed, old, feedback=first_feedback)
        await scenario.settle(
            command=updated,
            feedback=next_feedback,
            credit=True,
        )
        await scenario.fall(credit=True)
        await scenario.cycle(updated, new, feedback=next_feedback)
        scenario.finish(2)


@pytest.mark.scenario("S-INGRESS-HIT")
async def test_ingress_hit_and_idle_hold(l2_cache_pipeline_env):
    """Capture a hit control group, then hold it while req falls to zero."""
    seed = _command(0x23, 22)
    hit = _command(0x35, 23, read=0, write=1)
    idle = _command(0x47, 24, req=0)
    async with l2_cache_pipeline_env() as agent:
        scenario = _Scenario(agent, "S-INGRESS-HIT", "CK-INGRESS")
        await scenario.cycle(seed, _ports(seed, (2,), 0))
        await scenario.cycle(hit, _ports(hit, (3,), 0))
        await scenario.settle(command=idle)
        await scenario.cycle(idle, _ports(replace(hit, req=0), (3,), 0))
        scenario.finish(3)


@pytest.mark.scenario("S-INGRESS-MISS")
async def test_ingress_miss_samples_req_only(l2_cache_pipeline_env):
    """Keep the captured control history while an out-of-range req rises."""
    seed = _command(0x22, 25)
    idle = _command(0x10, 26, req=0)
    miss = _command(0x59, 27, read=0, write=1)
    held = _ports(replace(seed, req=0), (1,), 0)
    async with l2_cache_pipeline_env() as agent:
        scenario = _Scenario(agent, "S-INGRESS-MISS", "CK-INGRESS")
        await scenario.cycle(seed, _ports(seed, (1,), 0))
        await scenario.cycle(idle, held)
        await scenario.settle(command=miss)
        await scenario.cycle(miss, _ports(seed, (1,), 0))
        scenario.finish(3)


@pytest.mark.scenario("S-INGRESS-ALL")
async def test_ingress_all_qualifies_without_req(l2_cache_pipeline_env):
    """Capture and broadcast control fields when all=1 and req=0."""
    seed = _command(0x11, 3)
    broadcast = _command(0x59, 4, req=0, broadcast=1, read=0, write=1)
    async with l2_cache_pipeline_env() as agent:
        scenario = _Scenario(agent, "S-INGRESS-ALL", "CK-INGRESS")
        await scenario.cycle(seed, _ports(seed, (1,), 0))
        await scenario.settle(command=broadcast)
        await scenario.cycle(broadcast, _ports(broadcast, _ALL_LANES, 0))
        await scenario.settle()
        scenario.finish(2)


@pytest.mark.scenario("S-PAYLOAD-SINGLE")
async def test_payload_single_enables_capture_both_sides(l2_cache_pipeline_env):
    """Read-only and write-only enables each capture all four payload fields."""
    seed = _command(0x08, 28)
    read = _command(0x09, 29)
    write = _command(0x0A, 30, read=0, write=1)
    async with l2_cache_pipeline_env() as agent:
        scenario = _Scenario(agent, "S-PAYLOAD-SINGLE", "CK-PAYLOAD")
        await scenario.cycle(seed, _ports(seed, (0,), 0))
        await scenario.cycle(read, _ports(read, (0,), 0))
        await scenario.settle(command=write)
        await scenario.cycle(write, _ports(write, (0,), 0))
        await scenario.settle()
        scenario.finish(3)


@pytest.mark.scenario("S-PAYLOAD-DOUBLE")
async def test_payload_double_enable_and_next_capture(l2_cache_pipeline_env):
    """Capture on a double-enable edge, then overwrite on the next hit edge."""
    seed = _command(0x0B, 31)
    both = _command(0x0C, 32, write=1)
    single = _command(0x0D, 33, read=0, write=1)
    async with l2_cache_pipeline_env() as agent:
        scenario = _Scenario(agent, "S-PAYLOAD-DOUBLE", "CK-PAYLOAD")
        await scenario.cycle(seed, _ports(seed, (0,), 0))
        await scenario.cycle(both, _ports(both, (0,), 0))
        await scenario.cycle(single, _ports(single, (0,), 0))
        scenario.finish(3)


@pytest.mark.scenario("S-PAYLOAD-HOLD")
async def test_payload_holds_when_either_capture_condition_fails(l2_cache_pipeline_env):
    """Hold payload on an active edge with no enable and on an inactive miss."""
    seed = _command(0x0E, 34)
    idle = _command(0x0F, 35, read=0)
    miss = _command(0x59, 36, write=1)
    held = _ports(replace(seed, array=idle.array, readen=0), (0,), 0)
    async with l2_cache_pipeline_env() as agent:
        scenario = _Scenario(agent, "S-PAYLOAD-HOLD", "CK-PAYLOAD")
        await scenario.cycle(seed, _ports(seed, (0,), 0))
        await scenario.cycle(idle, held)
        await scenario.cycle(miss, held)
        scenario.finish(3)


@pytest.mark.scenario("S-NOACK-OVERWRITE")
async def test_noack_first_and_consecutive_overwrite(l2_cache_pipeline_env):
    """Overwrite control and payload on two adjacent rises while ack stays low."""
    seed = _command(0x10, 37)
    first = _command(0x11, 38, read=0, write=1)
    second = _command(0x23, 39)
    async with l2_cache_pipeline_env() as agent:
        scenario = _Scenario(agent, "S-NOACK-OVERWRITE", "CK-NOACK")
        await scenario.cycle(seed, _ports(seed, (0,), 0), credit=False)
        await scenario.cycle(first, _ports(first, (1,), 0))
        await scenario.cycle(second, _ports(second, (2,), 0))
        await scenario.settle()
        scenario.finish(3)


@pytest.mark.scenario("S-NOACK-BREAK")
async def test_noack_ineligible_edge_breaks_overwrite_sequence(l2_cache_pipeline_env):
    """Insert an A=0 hold edge between a zero-ack overwrite and a fresh one."""
    seed = _command(0x10, 40)
    first = _command(0x22, 41, read=0, write=1)
    miss = _command(0x59, 42)
    restart = _command(0x34, 43)
    first_ports = _ports(first, (1,), 0)
    async with l2_cache_pipeline_env() as agent:
        scenario = _Scenario(agent, "S-NOACK-BREAK", "CK-NOACK")
        await scenario.cycle(seed, _ports(seed, (0,), 0), credit=False)
        await scenario.cycle(first, first_ports)
        await scenario.cycle(miss, first_ports)
        await scenario.cycle(restart, _ports(restart, (2,), 0))
        scenario.finish(4)


@pytest.mark.scenario("S-DISPATCH-EDGE")
async def test_dispatch_group_boundaries_and_unselected_fields(l2_cache_pipeline_env):
    """Sweep all ten lane endpoints, the 0x11/0x51 alias pair and hold fields."""
    endpoints = (
        (0x00, 0),
        (0x10, 0),
        (0x11, 1),
        (0x22, 1),
        (0x23, 2),
        (0x34, 2),
        (0x35, 3),
        (0x46, 3),
        (0x47, 4),
        (0x58, 4),
    )
    seed = _command(0x01, 1)
    alias = _command(0x11, 20)
    vectors = [
        (_command(code, index), lane)
        for index, (code, lane) in enumerate(endpoints, 2)
    ] + [(alias, 1), (replace(alias, array=0x51), 4)]
    async with l2_cache_pipeline_env() as agent:
        scenario = _Scenario(agent, "S-DISPATCH-EDGE", "CK-DISPATCH")
        await scenario.cycle(seed, _ports(seed, (0,), 0))
        for command, lane in vectors:
            await scenario.cycle(command, _ports(command, (lane,), 0))
            await scenario.settle()
        scenario.finish(1 + len(vectors))


@pytest.mark.scenario("S-DISPATCH-59")
async def test_dispatch_59_single_hold_then_broadcast(l2_cache_pipeline_env):
    """Hold a lane-0 selection on 0x59, then broadcast the same miss code."""
    seed = _command(0x10, 5, read=0, write=1)
    miss = _command(0x59, 6, req=0)
    broadcast = _command(0x59, 7, req=0, broadcast=1)
    async with l2_cache_pipeline_env() as agent:
        scenario = _Scenario(agent, "S-DISPATCH-59", "CK-DISPATCH")
        await scenario.cycle(seed, _ports(seed, (0,), 0))
        await scenario.settle()
        await scenario.cycle(miss, _ports(replace(seed, req=0), (0,), 0))
        await scenario.settle()
        await scenario.cycle(broadcast, _ports(broadcast, _ALL_LANES, 0))
        await scenario.settle()
        scenario.finish(3)


@pytest.mark.scenario("S-DISPATCH-7F")
async def test_dispatch_7f_single_hold_then_broadcast(l2_cache_pipeline_env):
    """Hold a lane-4 selection on 0x7f, then broadcast with req high."""
    seed = _command(0x47, 8)
    miss = _command(0x7F, 9, req=0, read=0, write=1)
    broadcast = _command(0x7F, 10, broadcast=1, read=0, write=1)
    async with l2_cache_pipeline_env() as agent:
        scenario = _Scenario(agent, "S-DISPATCH-7F", "CK-DISPATCH")
        await scenario.cycle(seed, _ports(seed, (4,), 0))
        await scenario.settle()
        await scenario.cycle(miss, _ports(replace(seed, req=0), (4,), 0))
        await scenario.settle()
        await scenario.cycle(broadcast, _ports(broadcast, _ALL_LANES, 0))
        await scenario.settle()
        scenario.finish(3)


@pytest.mark.scenario("S-DISPATCH-ALL")
async def test_dispatch_all_preserves_per_lane_precision(l2_cache_pipeline_env):
    """Exercise both broadcast req values and every visible truncation bit."""
    seed = _command(0x10, 11)
    base = _command(0x11, 12, broadcast=1)
    high = replace(
        base,
        addr=base.addr ^ (1 << 9),
        addr_rd=base.addr_rd ^ (1 << 9),
        be=base.be ^ (1 << 8),
        indata=base.indata ^ (1 << 148),
    )
    low = replace(
        base,
        addr=base.addr ^ (1 << 8),
        addr_rd=base.addr_rd ^ (1 << 8),
        be=base.be ^ (1 << 7),
        indata=base.indata ^ (1 << 147),
    )
    vectors = (
        replace(base, req=0),
        base,
        base,
        high,
        base,
        replace(base, array=0x51),
        base,
        low,
    )
    async with l2_cache_pipeline_env() as agent:
        scenario = _Scenario(agent, "S-DISPATCH-ALL", "CK-DISPATCH")
        await scenario.cycle(seed, _ports(seed, (0,), 0))
        for command in vectors:
            await scenario.cycle(command, _ports(command, _ALL_LANES, 0))
            await scenario.settle()
        scenario.finish(1 + len(vectors))


@pytest.mark.scenario("S-ACK-OR")
async def test_ack_or_uses_all_lanes_and_sampled_req(l2_cache_pipeline_env):
    """Sweep every ack pattern under captured req=0 and req=1 histories."""
    patterns = (
        (),
        (0,),
        (1,),
        (2,),
        (3,),
        (4,),
        (1, 3),
        _ALL_LANES,
        (),
    )
    idle_req = _command(0x10, 13, req=0, broadcast=1)
    active_req = _command(0x10, 14)
    async with l2_cache_pipeline_env() as agent:
        scenario = _Scenario(agent, "S-ACK-OR", "CK-ACK")
        for req, command, lanes in (
            (0, idle_req, _ALL_LANES),
            (1, active_req, (0,)),
        ):
            await scenario.cycle(command, _ports(command, lanes, 0))
            for high in patterns:
                peers = _with_ack((0, 0, 0, 0, 0), high)
                expected = _ports(
                    command,
                    lanes,
                    0,
                    ack=int(bool(req and high)),
                )
                await scenario.settle(
                    feedback=peers,
                    outputs=expected,
                    credit=True,
                )
        scenario.finish(2)


@pytest.mark.scenario("S-ACK-HISTORY")
async def test_ack_history_with_unselected_and_broadcast_peer(l2_cache_pipeline_env):
    """Check live ack while captured req/all/enable histories change."""
    seed = _command(0x10, 15)
    broadcast = _command(0x11, 16, broadcast=1, read=0)
    miss = _command(0x59, 17, read=0, write=1)
    idle = _command(0x11, 18, req=0)
    peers = _with_ack((0, 0, 0, 0, 0), (4,))
    async with l2_cache_pipeline_env() as agent:
        scenario = _Scenario(agent, "S-ACK-HISTORY", "CK-ACK")
        await scenario.cycle(seed, _ports(seed, (0,), 0))
        await scenario.settle(
            feedback=peers,
            outputs=_ports(seed, (0,), 0, ack=1),
            credit=True,
        )
        await scenario.settle(command=idle, credit=True)
        await scenario.settle(
            command=replace(broadcast, req=0),
            credit=True,
        )
        held_payload = replace(
            seed,
            array=broadcast.array,
            all=1,
            writeen=0,
            readen=0,
        )
        await scenario.cycle(
            broadcast,
            _ports(held_payload, _ALL_LANES, 0, ack=1),
            feedback=peers,
        )
        await scenario.cycle(
            miss,
            _ports(held_payload, _ALL_LANES, 0, ack=1),
            feedback=peers,
        )
        await scenario.cycle(
            idle,
            _ports(replace(held_payload, req=0), _ALL_LANES, 0),
            feedback=peers,
        )
        scenario.finish(4)


@pytest.mark.scenario("S-RETURN-OLD")
async def test_return_uses_old_lane_and_zero_extends_narrow_data(
    l2_cache_pipeline_env, l2_cache_pipeline_reference_model
):
    """Sample every old lane and both 0<->1 transitions with width extension."""
    seed = _command(0x10, 50)
    vectors = (
        (0x11, 1, 0),
        (0x10, 0, 1),
        (0x23, 2, 0),
        (0x35, 3, 2),
        (0x47, 4, 3),
        (0x10, 0, 4),
    )
    async with l2_cache_pipeline_env() as agent:
        scenario = _Scenario(agent, "S-RETURN-OLD", "CK-RETURN")
        await scenario.cycle(seed, _ports(seed, (0,), 0))
        for index, (array, target, previous) in enumerate(vectors, 1):
            command = _command(array, index)
            data = ((1 << 255) | index,) + tuple(
                (1 << 147) | (lane << 8) | index for lane in range(1, 5)
            )
            peers = _with_ack(data)
            expected = l2_cache_pipeline_reference_model(
                previous_lane=previous,
                feedback=peers,
            )
            await scenario.cycle(
                command,
                _ports(command, (target,), expected),
                feedback=peers,
            )
            await scenario.settle(
                feedback=_with_ack(tuple(value ^ 0x80 for value in data)),
                credit=True,
            )
        scenario.finish(1 + len(vectors))


@pytest.mark.scenario("S-RETURN-ALL")
async def test_return_broadcast_history_selects_one_old_lane(
    l2_cache_pipeline_env, l2_cache_pipeline_reference_model
):
    """Use the pre-edge broadcast group, not all feedback or read/ack gates."""
    broadcast = _command(0x23, 51, broadcast=1)
    next_command = _command(0x47, 52, read=0, write=1)
    peers = _with_ack((1 << 240, 1 << 7, 1 << 147, 1 << 15, 1 << 127))
    expected = l2_cache_pipeline_reference_model(previous_lane=2, feedback=peers)
    async with l2_cache_pipeline_env() as agent:
        scenario = _Scenario(agent, "S-RETURN-ALL", "CK-RETURN")
        await scenario.cycle(broadcast, _ports(broadcast, _ALL_LANES, 0))
        await scenario.cycle(
            next_command,
            _ports(next_command, (4,), expected),
            feedback=peers,
        )
        scenario.finish(2)


@pytest.mark.scenario("S-RETURN-HOLD")
async def test_return_holds_on_ineligible_edge_with_ack_high(l2_cache_pipeline_env):
    """Hold nonzero return on an A=0 edge even when pre-edge ack is high."""
    seed = _command(0x47, 53)
    idle = _command(0x10, 54, req=0)
    seed_data = (1 << 221) | 0x91
    seed_feedback = _with_ack((seed_data, 0x21, 0x31, 0x41, 0x51))
    changed = _with_ack((0x102, 0x104, 0x108, 0x110, 0x120), (4,))
    async with l2_cache_pipeline_env() as agent:
        scenario = _Scenario(agent, "S-RETURN-HOLD", "CK-RETURN")
        await scenario.cycle(
            seed,
            _ports(seed, (4,), seed_data),
            feedback=seed_feedback,
        )
        await scenario.settle(
            feedback=changed,
            outputs=_ports(seed, (4,), seed_data, ack=1),
        )
        await scenario.cycle(
            idle,
            _ports(replace(seed, req=0), (4,), seed_data),
            feedback=changed,
        )
        await scenario.settle(
            feedback=_with_ack(
                (0x202, 0x204, 0x208, 0x210, 0x220),
                (4,),
            ),
            credit=True,
        )
        scenario.finish(2)


@pytest.mark.scenario("S-EMPTY-HOLD")
async def test_empty_old_selection_holds_when_capture_disabled(l2_cache_pipeline_env):
    """Hold a nonzero return after an empty pre-edge selection with A=0."""
    seed = _command(0x11, 19)
    empty = _command(0x59, 20, req=0, broadcast=1)
    idle = _command(0x10, 21, req=0)
    peers = _with_ack((0x101, 0x102, 0x104, 0x108, 0x110))
    broadcast = _ports(empty, _ALL_LANES, 0x102)
    async with l2_cache_pipeline_env() as agent:
        scenario = _Scenario(agent, "S-EMPTY-HOLD", "CK-EMPTY")
        await scenario.cycle(
            seed,
            _ports(seed, (1,), 0x101),
            feedback=peers,
        )
        await scenario.cycle(empty, broadcast, feedback=peers)
        await scenario.cycle(idle, broadcast, feedback=peers)
        scenario.finish(3)


@pytest.mark.scenario("S-EMPTY-ZERO")
async def test_empty_old_selection_captures_zero_when_qualified(l2_cache_pipeline_env):
    """Capture zero from an empty old selection while A=1 dispatches a hit."""
    seed = _command(0x11, 19)
    empty = _command(0x59, 20, req=0, broadcast=1)
    hit = _command(0x10, 21)
    peers = _with_ack((0x101, 0x102, 0x104, 0x108, 0x110))
    async with l2_cache_pipeline_env() as agent:
        scenario = _Scenario(agent, "S-EMPTY-ZERO", "CK-EMPTY")
        await scenario.cycle(
            seed,
            _ports(seed, (1,), 0x101),
            feedback=peers,
        )
        await scenario.cycle(
            empty,
            _ports(empty, _ALL_LANES, 0x102),
            feedback=peers,
        )
        await scenario.cycle(hit, _ports(hit, (0,), 0), feedback=peers)
        scenario.finish(3)


@pytest.mark.scenario("S-RESET-ASSERT")
async def test_reset_assertion_clears_ingress_without_clock_edge(l2_cache_pipeline_env):
    """Assert reset between edges without clearing the nonzero return."""
    seed = _command(0x46, 44)
    seed_data = (1 << 203) | 0x76
    feedback_data = (seed_data, 0x21, 0x31, 0x41, 0x51)
    async with l2_cache_pipeline_env() as agent:
        scenario = _Scenario(agent, "S-RESET-ASSERT", "CK-RESET")
        await scenario.cycle(
            seed,
            _ports(seed, (3,), seed_data),
            feedback=_with_ack(feedback_data),
        )
        await scenario.settle(
            feedback=_with_ack(feedback_data, (3,)),
            outputs=_ports(seed, (3,), seed_data, ack=1),
            credit=True,
        )
        cleared = await scenario.reset(
            1,
            replace(_IDLE_PORTS, data=seed_data),
        )
        assert cleared.snapshot.clock == 1
        assert cleared.snapshot.reset == 1
        assert cleared.snapshot.ack == 0
        assert cleared.snapshot.lanes == (IDLE,) * 5
        assert cleared.snapshot.data == seed_data
        scenario.finish(1)


@pytest.mark.scenario("S-RESET-HIGH")
async def test_reset_high_preserves_or_samples_return_by_qualification(l2_cache_pipeline_env):
    """Keep ingress cleared under reset high and check A=0/A=1 return behavior."""
    seed = _command(0x47, 45)
    idle = _command(0x10, 46, req=0)
    hit = _command(0x23, 47, read=0, write=1)
    seed_data = (1 << 209) | 0x77
    next_data = (1 << 210) | 0x87
    seed_feedback = _with_ack((seed_data, 0x22, 0x32, 0x42, 0x52))
    next_feedback = _with_ack(
        (next_data, 0x23, 0x33, 0x43, 0x53),
        (2,),
    )
    cleared = replace(_IDLE_PORTS, data=seed_data)
    async with l2_cache_pipeline_env() as agent:
        scenario = _Scenario(agent, "S-RESET-HIGH", "CK-RESET")
        await scenario.cycle(
            seed,
            _ports(seed, (4,), seed_data),
            feedback=seed_feedback,
        )
        await scenario.reset(1, cleared)
        await scenario.cycle(idle, cleared, feedback=next_feedback)
        await scenario.cycle(
            hit,
            replace(cleared, data=next_data),
            feedback=next_feedback,
        )
        scenario.finish(3)


@pytest.mark.scenario("S-RESET-RELEASE")
@pytest.mark.parametrize(
    "high",
    [(), (4,)],
    ids=["quiet", "residual-high"],
)
async def test_reset_release_waits_for_first_recovery_edge(l2_cache_pipeline_env, high):
    """Release reset without sampling, then capture one recovery edge."""
    seed = _command(0x34, 48)
    recovery = _command(0x11, 49, read=0, write=1)
    seed_data = (1 << 213) | 0x78
    recovery_data = (1 << 214) | 0x88
    seed_feedback = _with_ack((seed_data, 0x24, 0x34, 0x44, 0x54))
    recovery_feedback = _with_ack(
        (recovery_data, 0x25, 0x35, 0x45, 0x55),
        high,
    )
    cleared = replace(_IDLE_PORTS, data=seed_data)
    async with l2_cache_pipeline_env() as agent:
        scenario = _Scenario(agent, "S-RESET-RELEASE", "CK-RESET")
        await scenario.cycle(
            seed,
            _ports(seed, (2,), seed_data),
            feedback=seed_feedback,
        )
        await scenario.reset(1, cleared)
        await scenario.fall()
        await scenario.settle(
            command=recovery,
            feedback=recovery_feedback,
        )
        await scenario.reset(0, cleared)
        await scenario.cycle(
            recovery,
            _ports(
                recovery,
                (1,),
                recovery_data,
                ack=int(bool(high)),
            ),
            feedback=recovery_feedback,
        )
        scenario.finish(2)


@pytest.mark.random(seed=_RANDOM_SEED)
@pytest.mark.scenario("S-INIT-ISOLATE")
@pytest.mark.parametrize(
    'l2_cache_pipeline_startup_reset',
    [0],
    ids=["random-startup"],
    indirect=True,
)
async def test_init_isolate_records_startup_and_reset_effect(l2_cache_pipeline_env):
    """Observe random startup ingress before any edge, then verify reset clear."""
    source = (
        "docs/spec/verification/l2_cache_pipeline.md#S-INIT-ISOLATE; "
        "actual build seed and edge-free startup observation"
    )
    widths = (7, 1, 1, 1, 64, 13, 256, 1, 13)
    seed = os.environ.get("UCV_SEED", os.environ.get("TOFFEE_UT_SEED", "1"))
    async with l2_cache_pipeline_env(capture=False, startup_expect=None) as agent:
        startup = agent.startup_boundary()
        assert (startup.phase, startup.tick, startup.sequence) == (
            "baseline",
            0,
            0,
        )
        assert startup.snapshot.clock == 0
        assert startup.snapshot.reset == 0
        ingress = startup.startup_ingress
        assert isinstance(ingress, tuple)
        assert len(ingress) == len(widths)
        assert all(
            type(value) is int and 0 <= value < 1 << width
            for value, width in zip(ingress, widths, strict=True)
        )

        partial = Expectation(
            PortsExpected((IDLE,) * 5, ack=0, data=None),
            source,
        )
        cleared = await agent.reset(1, partial)
        assert (cleared.phase, cleared.snapshot.reset) == ("assert", 1)
        assert cleared.snapshot.lanes == (IDLE,) * 5
        assert cleared.snapshot.ack == 0
        agent.finish()
        print(
            f"startup seed={seed}; edge-free initial ingress widths are valid; "
            "reset asserted with no clock edge cleared all ingress while the "
            "unreset return remained excluded from comparison; initial-writer "
            "isolation remains an observation gap"
        )


def _seeded_rng():
    """Use the same requested seed that the native fixture forwards to Verilator."""
    return random.Random(_RANDOM_SEED)


def _random_feedback(rng):
    """Generate width-valid, nonzero and pairwise-distinct five-lane feedback."""
    values = []
    for _, _, _, _, width in LANE_VISIBLE_WIDTHS:
        while True:
            value = rng.getrandbits(width) | (1 << (width - 1))
            if value not in values:
                values.append(value)
                break
    return tuple(
        Feedback(rng.getrandbits(1), value) for value in values
    )


def _random_payload(rng):
    return {
        "be": rng.getrandbits(64),
        "addr": rng.getrandbits(13),
        "indata": rng.getrandbits(256),
        "addr_rd": rng.getrandbits(13),
    }


@pytest.mark.random(seed=_RANDOM_SEED)
@pytest.mark.scenario("S-DISPATCH-ALL")
async def test_random_broadcast_payload_and_feedback(l2_cache_pipeline_env):
    """Vary wide payload, broadcast controls and five-lane feedback under seed."""
    rng = _seeded_rng()
    state = L2CacheModel.post_reset()
    iterations = 12
    async with l2_cache_pipeline_env() as agent:
        scenario = _Scenario(agent, "S-DISPATCH-ALL", "CK-DISPATCH")
        for index in range(iterations):
            if index % 4 == 0:
                array = 0x11
            elif index % 4 == 1:
                array = 0x51
            else:
                array = rng.randrange(0x80)
            read, write = ((1, 0), (0, 1))[rng.getrandbits(1)]
            command = Command(
                array=array,
                all=1,
                req=rng.getrandbits(1),
                writeen=write,
                readen=read,
                **_random_payload(rng),
            )
            feedback = _random_feedback(rng)
            pre = state.observe(feedback)
            step = state.on_rising_edge(command, feedback)
            await scenario.cycle(
                command,
                step.outputs,
                feedback=feedback,
                pre=pre,
            )
            state = step.model
        changed_feedback = _random_feedback(rng)
        await scenario.settle(
            feedback=changed_feedback,
            outputs=state.observe(changed_feedback),
            credit=True,
        )
        scenario.finish(iterations)


@pytest.mark.random(seed=_RANDOM_SEED)
@pytest.mark.scenario("S-RETURN-OLD")
async def test_random_old_lane_return_history(l2_cache_pipeline_env, l2_cache_pipeline_reference_model):
    """Vary old-lane history, full-width return data and post-edge feedback."""
    rng = _seeded_rng()
    state = L2CacheModel.post_reset()
    iterations = 12
    previous_lane = None
    async with l2_cache_pipeline_env() as agent:
        scenario = _Scenario(agent, "S-RETURN-OLD", "CK-RETURN")
        for _ in range(iterations):
            lane = rng.randrange(5)
            while lane == previous_lane:
                lane = rng.randrange(5)
            low, high, _ = LANE_ARRAY_INTERVALS[lane]
            read, write = ((1, 0), (0, 1))[rng.getrandbits(1)]
            command = Command(
                array=rng.randrange(low, high + 1),
                all=0,
                req=1,
                writeen=write,
                readen=read,
                **_random_payload(rng),
            )
            feedback = _random_feedback(rng)
            pre = state.observe(feedback)
            step = state.on_rising_edge(command, feedback)
            expected = l2_cache_pipeline_reference_model(
                previous_lane=(previous_lane if previous_lane is not None else 0),
                feedback=feedback,
            )
            assert step.outputs.data == expected
            await scenario.cycle(
                command,
                step.outputs,
                feedback=feedback,
                pre=pre,
            )
            state = step.model
            previous_lane = lane
        changed_feedback = _random_feedback(rng)
        await scenario.settle(
            feedback=changed_feedback,
            outputs=state.observe(changed_feedback),
            credit=True,
        )
        scenario.finish(iterations)
