"""Seeded ordinary MSHR exchange with a fixed leaf-level event schedule."""

from random import Random

import pytest

from suites.cache.l2.testbenches.request_arb.transactions import ExpectedSidebands, Feedback, Task


def _payload(rng):
    # Vary address and identity data only. Keep the directed operation and
    # all replacement, retry, merge, read and write qualifiers fixed.
    return {
        field: rng.getrandbits(Task.field_widths[field])
        for field in ("tag", "set", "off", "mshrId", "sourceId", "vaddr", "alias")
    }


async def _edge(request_arb_env, model, *, capture=None, emit=None, waiting=None):
    accepted = {"M": capture.uid} if capture is not None else {}
    plan = model.edge(
        accepted=accepted,
        emit_mshr=emit is not None,
        directory_fire=False,
        check_buffers=True,
        sidebands=ExpectedSidebands(False, emit if emit is not None else waiting),
    )
    observed = await request_arb_env.edge(plan)
    assert observed.accepted == accepted
    assert observed.response == emit
    assert observed.mshr_hint == emit
    assert observed.sink_c_hint is None
    return observed


@pytest.mark.random
@pytest.mark.scenario(
    "S-MSHR-SLOT", "S-PIPE-CAPTURE", "S-HINT-EVENT", "S-INPUT-STABLE", "S-WAIT-SAMPLE"
)
@pytest.mark.parametrize(
    ("same_address", "same_id"),
    [
        pytest.param(True, True, id="same-address-and-id"),
        pytest.param(True, False, id="same-address"),
        pytest.param(False, True, id="same-id"),
        pytest.param(False, False, id="distinct-address-and-id"),
    ],
)
async def test_seeded_ordinary_mshr_exchange(
    request_arb_env, request_arb_model, request_arb_toffee_seed, same_address, same_id
):
    """Cross key aliasing with held offers, slot exchange and first responses.

    The input plan uses the ordinary MSHR history from the verification spec
    and test_mshr_wait_release_and_same_edge_refill. P-MSHR and P-STALL give the
    inferred local event timing. Parent allocation and retirement stay open.
    """
    rng = Random(request_arb_toffee_seed)
    holds = rng.sample(range(1, 9), k=4)
    model = request_arb_model
    busy = Feedback(directory_ready=False, mainpipe_g=True)
    held = Feedback(directory_ready=False, mainpipe_g=True, hint_full=True)

    for episode, wait_edges in enumerate(holds):
        old_fields = _payload(rng)
        new_fields = _payload(rng)
        # A changed set guarantees a different address. Alternate same-bank
        # and cross-bank histories for each distinct-address identity class.
        new_fields["set"] = old_fields["set"] ^ (2 if episode % 2 == 0 else 1)
        if same_address:
            for field in ("tag", "set", "off"):
                new_fields[field] = old_fields[field]
        id_delta = rng.randrange(1, 1 << Task.field_widths["mshrId"])
        new_fields["mshrId"] = old_fields["mshrId"] ^ (0 if same_id else id_delta)
        new_fields["sourceId"] = old_fields["sourceId"] ^ rng.randrange(
            1, 1 << Task.field_widths["sourceId"]
        )
        old = Task.with_fields((episode, "old"), mshrTask=1, channel=1, opcode=8, **old_fields)
        new = Task.with_fields((episode, "new"), mshrTask=1, **new_fields)
        shared_bank = (old_fields["set"] % 2) == (new_fields["set"] % 2)

        request_arb_env.feedback(busy)
        model.offer("M", old)
        request_arb_env.offer("M", old)
        await _edge(request_arb_env, model, capture=old)

        request_arb_env.feedback(held)
        model.offer("M", new)
        request_arb_env.offer("M", new)
        for _ in range(wait_edges):
            observed = await _edge(request_arb_env, model, waiting=old)
            assert observed.offered_task("M") == new

        request_arb_env.feedback(busy)
        exchange = await _edge(request_arb_env, model, capture=new, emit=old)
        assert exchange.offered_task("M") == new
        if shared_bank:
            await _edge(request_arb_env, model, waiting=new)
        await _edge(request_arb_env, model, emit=new)
        # Each episode must drain at the scheduled edge, followed by two
        # checked empty edges to catch late or duplicate side effects.
        model.finish()
        await _edge(request_arb_env, model)
        await _edge(request_arb_env, model)

    request_arb_env.feedback(Feedback())
    await request_arb_env.finish(observe_cycles=2)
