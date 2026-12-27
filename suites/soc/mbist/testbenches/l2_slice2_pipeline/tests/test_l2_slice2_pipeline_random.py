"""Seed-driven constrained random scenarios for the L2Slice_2 leaf.

The input history is constrained to the typed 35-port leaf interface documented
in the inferred verification contract. Expected values always come from the
frozen ``ReferenceModel``; this module never derives an expectation from a live
DUT observation. The native constructor seed is supplied by the project
``toffee_seed`` fixture, and the same value drives the test-local PRNG so a
targeted run and a full run use the same reproducible history.
"""

from dataclasses import replace
import random

import pytest

from suites.soc.mbist.testbenches.l2_slice2_pipeline.transactions import ChildResponse, IDLE_COMMAND, Inputs


LANE0_ARRAYS = tuple(range(0x35, 0x3F))
LANE1_ARRAYS = tuple(range(0x3F, 0x47))
MISS_ARRAYS = (0x00, 0x34, 0x47, 0x7F)
ACK_PAIRS = ((0, 0), (1, 0), (0, 1), (1, 1))


def _random_command(rng, *, force_mode=None):
    mode = force_mode or rng.choice(
        ("route0", "route1", "broadcast", "miss", "idle")
    )
    if mode == "route0":
        array = rng.choice(LANE0_ARRAYS)
        all_bit, req_bit = 0, 1
    elif mode == "route1":
        array = rng.choice(LANE1_ARRAYS)
        all_bit, req_bit = 0, 1
    elif mode == "broadcast":
        array = rng.randrange(1 << 7)
        all_bit, req_bit = 1, rng.choice((0, 1))
    elif mode == "miss":
        array = rng.choice(MISS_ARRAYS)
        all_bit, req_bit = 0, 1
    else:
        array = rng.randrange(1 << 7)
        all_bit, req_bit = 0, 0

    enable_code = rng.randrange(4)
    writeen = enable_code & 1
    readen = (enable_code >> 1) & 1
    be = rng.getrandbits(8)
    addr = rng.getrandbits(13)
    addr_rd = rng.getrandbits(13)
    indata = rng.getrandbits(148)
    return replace(
        IDLE_COMMAND,
        array=array,
        all=all_bit,
        req=req_bit,
        writeen=writeen,
        be=be,
        addr=addr,
        indata=indata,
        readen=readen,
        addr_rd=addr_rd,
    )


def _random_inputs(rng, *, force_mode=None):
    command = _random_command(rng, force_mode=force_mode)
    ack0, ack1 = rng.choice(ACK_PAIRS)
    return Inputs(
        command,
        ChildResponse(ack0, rng.getrandbits(148)),
        ChildResponse(ack1, rng.getrandbits(137)),
    )


async def _cycle(agent, model, inputs, *, reset=0):
    before = model.outputs(inputs, reset=reset)
    next_model, after = model.step(inputs, reset=reset)
    await agent.cycle(inputs, before=before, after=after)
    return next_model


async def _mid(agent, model, inputs, *, reset=0):
    await agent.inter_edge(
        inputs,
        expected=model.outputs(inputs, reset=reset),
    )


@pytest.mark.random
@pytest.mark.scenario(
    "SC-PAYLOAD-KNOWN",
    "SC-ACK-KNOWN",
    "SC-RETURN-KNOWN",
)
async def test_random_payload_ack_return_and_hold_sequences(
    l2_slice2_pipeline_env,
    l2_slice2_pipeline_leaf_model,
    l2_slice2_pipeline_toffee_seed,
    record_property,
):
    """Run reproducible mixed payload, ACK, and readback histories on the DUT."""
    rng = random.Random(l2_slice2_pipeline_toffee_seed)
    cycle_count = 64
    mid_count = 16

    async with l2_slice2_pipeline_env as agent:
        model = l2_slice2_pipeline_leaf_model.after_reset()
        model = await _cycle(
            agent,
            model,
            _random_inputs(rng, force_mode="route0"),
        )

        for index in range(cycle_count):
            if index < mid_count:
                # A low-phase change must affect live ACK only and must not
                # leak a new command or return word into registered outputs.
                await _mid(agent, model, _random_inputs(rng))
            model = await _cycle(agent, model, _random_inputs(rng))

        receipt = agent.finish()

    assert receipt.checked_windows == 2 + 2 * cycle_count + mid_count
    record_property("random_prng_seed", l2_slice2_pipeline_toffee_seed)
    record_property("random_cycle_count", cycle_count)
    record_property("random_mid_count", mid_count)


@pytest.mark.random
@pytest.mark.scenario(
    "SC-RESET-KNOWN",
    "SC-PAYLOAD-KNOWN",
    "SC-RETURN-KNOWN",
)
async def test_random_reset_recovery_sequences(
    l2_slice2_pipeline_env,
    l2_slice2_pipeline_leaf_model,
    l2_slice2_pipeline_toffee_seed,
    record_property,
):
    """Interleave reset assertion, in-reset edges, release, and recovery."""
    rng = random.Random(l2_slice2_pipeline_toffee_seed ^ 0x52E1)
    reset_rounds = 10
    checked_cycles = 0

    async with l2_slice2_pipeline_env as agent:
        model = l2_slice2_pipeline_leaf_model.after_reset()
        first = _random_inputs(rng, force_mode="route0")
        await agent.issue_request(
            first,
            before=model.outputs(first),
            after=(next_model := model.step(first)[0]).outputs(first),
        )
        model = next_model
        checked_cycles += 1

        for _ in range(reset_rounds):
            for _ in range(rng.randint(1, 3)):
                model = await _cycle(agent, model, _random_inputs(rng))
                checked_cycles += 1

            assertion_inputs = _random_inputs(rng)
            await _mid(agent, model, assertion_inputs)
            cleared = model.reset_asserted()
            await agent.set_reset(
                True,
                expected=cleared.outputs(assertion_inputs, reset=1),
            )
            model = cleared

            for _ in range(rng.randint(1, 2)):
                model = await _cycle(
                    agent,
                    model,
                    _random_inputs(rng),
                    reset=1,
                )
                checked_cycles += 1

            release_inputs = _random_inputs(rng)
            await _mid(agent, model, release_inputs, reset=1)
            await agent.set_reset(
                False,
                expected=model.outputs(release_inputs, reset=0),
            )

            for _ in range(rng.randint(1, 3)):
                model = await _cycle(agent, model, _random_inputs(rng))
                checked_cycles += 1

        receipt = agent.finish()

    expected_windows = 2 * checked_cycles + reset_rounds * (2 + 2)
    assert receipt.checked_windows == expected_windows
    record_property("random_prng_seed", l2_slice2_pipeline_toffee_seed)
    record_property("random_reset_rounds", reset_rounds)
