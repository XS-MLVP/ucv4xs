"""Constrained sampling of local MBIST dispatch, payload and return histories."""

from dataclasses import replace
from itertools import count, product
import os
from random import Random

import pytest

from ._fixture_lifecycle_6_2 import _native_seed
from ..transactions import Command
from .test_mbist_scenarios import _ALL_LANES, _Scenario, _ports, _with_ack


# The interior codes extend the directed endpoint vectors in the DUT spec.
_INTERIOR_CODES = (
    range(0x01, 0x10),
    range(0x12, 0x22),
    range(0x24, 0x34),
    range(0x36, 0x46),
    range(0x48, 0x58),
)
_PEER_WIDTHS = (256, 148, 148, 148, 148)


def _scenario_rng(native_dut, record_property):
    requested_seed = int(os.environ.get("UCV_SEED", "1"))
    effective_seed = _native_seed(native_dut)
    assert effective_seed == requested_seed
    # The runner records this property in cases.json as declared_native_seed.
    record_property("toffee_ut_seed", effective_seed)
    print(f"scenario PRNG seed={requested_seed}, linked Verilator seed={effective_seed}")
    return Random(requested_seed)


def _random_command(rng, serial, lane, *, read, write, broadcast=0, req=1):
    # Alternate a visible bit pair in each field and keep the two addresses
    # distinct after truncation. All other payload bits are sampled freely.
    tag = 1 + serial % 2
    return Command(
        array=rng.choice(_INTERIOR_CODES[lane]),
        all=broadcast,
        req=req,
        writeen=write,
        readen=read,
        be=(rng.getrandbits(62) << 2) | tag,
        addr=(rng.getrandbits(11) << 2) | tag,
        indata=(rng.getrandbits(254) << 2) | tag,
        addr_rd=(rng.getrandbits(11) << 2) | (3 - tag),
    )


def _random_feedback(rng, serial):
    # Each peer owns one exclusive low bit. The next signature also changes
    # for the same peer. The top bits distinguish full-width and narrow data.
    data = tuple(
        (1 << (width - 1))
        | (rng.getrandbits(width - 7) << 6)
        | ((serial % 2) << 5)
        | (1 << lane)
        for lane, width in enumerate(_PEER_WIDTHS)
    )
    return _with_ack(data)


@pytest.mark.random
@pytest.mark.scenario("S-CLOCK-PHASE", "S-INGRESS-HIT", "S-PAYLOAD-SINGLE", "S-RETURN-OLD")
async def test_random_single_lane_history(env, native_dut, reference_model, record_property):
    """Sample all old/new lane pairs and a different hit held idle after each."""
    rng = _scenario_rng(native_dut, record_property)
    pairs = list(product(_ALL_LANES, repeat=2))
    rng.shuffle(pairs)
    sequence = count()
    previous_lane = 0  # Known ingress after the registered fixture reset.

    async with env() as agent:
        scenario = _Scenario(agent, "CK-RETURN", "127–157, 159–181, 199–213, 277–282")
        for index, (old_lane, new_lane) in enumerate(pairs):
            read = index % 2
            old = _random_command(rng, next(sequence), old_lane, read=1 - read, write=read)
            new = _random_command(rng, next(sequence), new_lane, read=read, write=1 - read)
            idle_lane = rng.choice(tuple(lane for lane in _ALL_LANES if lane != new_lane))
            idle = _random_command(
                rng, next(sequence), idle_lane, read=1 - read, write=read, req=0,
            )

            old_peers = _random_feedback(rng, 3 * index)
            new_peers = _random_feedback(rng, 3 * index + 1)
            idle_peers = _random_feedback(rng, 3 * index + 2)
            old_data = reference_model(previous_lane=previous_lane, feedback=old_peers)
            new_data = reference_model(previous_lane=old_lane, feedback=new_peers)
            old_ports = _ports(old, (old_lane,), old_data)
            new_ports = _ports(new, (new_lane,), new_data)
            idle_ports = _ports(replace(new, req=0), (new_lane,), new_data)

            await scenario.cycle(old, old_ports, feedback=old_peers)
            await scenario.settle(command=new, feedback=new_peers)
            await scenario.cycle(new, new_ports, feedback=new_peers)
            await scenario.settle(command=idle, feedback=idle_peers)
            await scenario.cycle(idle, idle_ports, feedback=idle_peers)
            previous_lane = new_lane

        scenario.finish(3 * len(pairs))
        print(f"ordered lane pairs={pairs}, compared rises={scenario.rises}, last tick={scenario.tick}")


@pytest.mark.random
@pytest.mark.scenario("S-DISPATCH-ALL", "S-PAYLOAD-DOUBLE", "S-RETURN-ALL")
async def test_random_broadcast_payload_and_return(env, native_dut, reference_model, record_property):
    """Cross each broadcast group, req value and active enable pattern."""
    rng = _scenario_rng(native_dut, record_property)
    crosses = list(product(_ALL_LANES, (0, 1), ((1, 0), (0, 1), (1, 1))))
    rng.shuffle(crosses)
    sequence = count()
    previous_lane = 0

    async with env() as agent:
        scenario = _Scenario(agent, "CK-DISPATCH", "127–157, 159–181, 199–213, 279–282, 292–295")
        for index, (broadcast_lane, req, (read, write)) in enumerate(crosses):
            single_lanes = tuple(lane for lane in _ALL_LANES if lane != broadcast_lane)
            before_lane, after_lane = rng.sample(single_lanes, 2)
            before = _random_command(rng, next(sequence), before_lane, read=1, write=0)
            broadcast = _random_command(
                rng, next(sequence), broadcast_lane, read=read, write=write, broadcast=1, req=req,
            )
            after = _random_command(rng, next(sequence), after_lane, read=0, write=1)

            before_peers = _random_feedback(rng, 3 * index)
            broadcast_peers = _random_feedback(rng, 3 * index + 1)
            after_peers = _random_feedback(rng, 3 * index + 2)
            before_data = reference_model(previous_lane=previous_lane, feedback=before_peers)
            broadcast_data = reference_model(previous_lane=before_lane, feedback=broadcast_peers)
            after_data = reference_model(previous_lane=broadcast_lane, feedback=after_peers)
            before_ports = _ports(before, (before_lane,), before_data)
            broadcast_ports = _ports(broadcast, _ALL_LANES, broadcast_data)
            after_ports = _ports(after, (after_lane,), after_data)

            await scenario.cycle(before, before_ports, feedback=before_peers)
            await scenario.settle(command=broadcast, feedback=broadcast_peers)
            await scenario.cycle(broadcast, broadcast_ports, feedback=broadcast_peers)
            await scenario.settle(command=after, feedback=after_peers)
            await scenario.cycle(after, after_ports, feedback=after_peers)
            previous_lane = after_lane

        scenario.finish(3 * len(crosses))
        print(f"broadcast crosses={crosses}, compared rises={scenario.rises}, last tick={scenario.tick}")
