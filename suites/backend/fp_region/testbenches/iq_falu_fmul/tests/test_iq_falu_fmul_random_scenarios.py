"""Constrained-random scenario tests for IssueQueueFaluFmul (real native DUT).

Each test uses the ``rng`` fixture, seeded with the ToffeeUT requested seed
(``--toffee-ut-seed``), to pick a legal stimulus inside a large identity/order
or gating-parameter space, and compares the *first* independent expectation
derived from the accepted ``P-ISSUE`` / ``P-WAKE-READY`` contracts -- never from
the observed DUT output.

Random sampling is used only where it adds a real input/history/combination
space:

* ``SC-ISSUE-OLDEST`` / ``SC-ISSUE-SINGLE``: a random set of ready fast items
  with distinct identities and ages.  The independent oracle is the enqueue
  order (oldest-first), and the test checks that the single deq port emits each
  identity exactly once, in that order, at most one per cycle.
* ``SC-READY-BUSYTABLE-MASK``: random ``latency`` / ``fpWen`` / ``fuType[23]`` /
  conflict-bit combinations.  The independent oracle is the confirmed mask rule
  ``fpWen & ~fuType[23] & ((busyTable >> (latency+4)) & 1)``.

Simple or finite behaviours (two-lane accept, flush-suppress, single boundary
capacities, reset, the three-branch flush hit set that already has a confirmed
static candidate) are enumerated by the directed suites instead of being
retrofitted with random tests.

The real native seed used by the fixture is recorded in ``cases.json``
(``declared_native_seed``); that declaration is reproducibility metadata, not a
claim that a native argv seed was proven to change the reset-initialised state.
"""

import pytest

import suites.backend.fp_region.testbenches.iq_falu_fmul.transactions as tx


BUSY_CONFLICT = 0x10


def _outputs(snapshot):
    return snapshot.outputs_plain()


def _deq(snapshot):
    return _outputs(snapshot)["deq"]


def _issued(snapshots):
    return [_deq(snapshot) for snapshot in snapshots if _deq(snapshot)["valid"]]


def _ready(robidx, *, pdest, fu_type=0x201, fp_wen=1, latency=0):
    return tx.EnqRequest.minimal(
        robIdx_value=robidx,
        pdest=pdest,
        fuType=fu_type,
        opcode=0x10,
        uopIdx=1,
        latency=latency,
        fpWen=fp_wen,
        srcState=(1, 1, 1),
    )


async def _enqueue_sequential(env, requests, *, busy):
    """Enqueue one ready item per empty staging port and let it transfer."""

    for request in requests:
        await env.apply_cycle(enq=(request,), busy_table=busy)
        await env.apply_cycle(busy_table=busy)


# ---------------------------------------------------------------------------
# G-ISSUE: random oldest identity order through the single deq port
# ---------------------------------------------------------------------------


@pytest.mark.random
@pytest.mark.scenario("SC-ISSUE-OLDEST", "SC-ISSUE-SINGLE")
async def test_random_oldest_issue_order_is_single_and_preserved(iq_falu_fmul__env, iq_falu_fmul__rng):
    """Random ready-fast set issues oldest-first, once each, one per cycle."""

    env = iq_falu_fmul__env
    rng = iq_falu_fmul__rng
    busy = tx.BusyTableRead(BUSY_CONFLICT)
    count = rng.randint(3, 10)
    values = rng.sample(range(0x20, 0xF0), count)
    pdests = rng.sample(range(1, 17), count)
    items = [_ready(value, pdest=pdest) for value, pdest in zip(values, pdests)]
    print(f"random issue: count={count} order={values} pdest={pdests}")

    await env.reset()
    await _enqueue_sequential(env, items, busy=busy)

    hold = await env.apply_cycle(busy_table=busy)
    assert _outputs(hold.snapshot)["validNum"] == count, (
        f"occupancy after enqueue: expected {count}, got "
        f"{_outputs(hold.snapshot)['validNum']}"
    )
    assert _deq(hold.snapshot)["valid"] == 0, "busy-gated items issued while held"

    clear = await env.apply_cycle()
    snapshots = [clear.snapshot, *await env.observe(count + 3)]

    # SC-ISSUE-SINGLE: at most one identity per cycle.
    per_cycle = [[_deq(snapshot)["robIdx_value"]] if _deq(snapshot)["valid"] else []
                 for snapshot in snapshots]
    assert all(len(ids) <= 1 for ids in per_cycle), per_cycle

    issued = _issued(snapshots)
    got = [item["robIdx_value"] for item in issued]
    # Independent oldest model: ready items keep enqueue age, so order == enqueue.
    assert got == values, f"oldest-first order violated: expected {values}, got {got}"
    assert len(got) == len(set(got)), f"an identity issued more than once: {got}"
    for item in issued:
        assert item["fuType"] == 0x201


# ---------------------------------------------------------------------------
# G-READY: random busy-table mask combinations
# ---------------------------------------------------------------------------


@pytest.mark.random
@pytest.mark.scenario("SC-READY-BUSYTABLE-MASK")
async def test_random_busytable_mask_gate_matches_contract(iq_falu_fmul__env, iq_falu_fmul__rng):
    """Random fpWen/fuType[23]/latency/conflict combinations match the mask rule."""

    # The confirmed mask is a truth table over fpWen and fuType[23] crossed with
    # conflict presence; constrain the set to cover both gated and masked-off
    # outcomes, and randomise latency (hence conflict bit), identity and order.
    env = iq_falu_fmul__env
    rng = iq_falu_fmul__rng
    configs = [(1, 0, 1), (1, 0, 0), (1, 1, 1), (0, 0, 1), (0, 1, 1)]
    rng.shuffle(configs)

    for iteration, (fp_wen, futype23, has_conflict) in enumerate(configs):
        latency = rng.randint(0, 7)
        conflicted_bit = latency + 4
        busy_value = (1 << conflicted_bit) if has_conflict else 0
        fu_type = 0x201 | ((1 << 23) if futype23 else 0)
        robidx = rng.randint(0x30, 0xE0)
        pdest = rng.randint(1, 16)
        # Confirmed P-WAKE-READY mask rule; the conflict bit is guaranteed set
        # exactly when has_conflict is 1, so this is the full independent oracle.
        expected_gate = bool(fp_wen and not futype23 and has_conflict)
        print(
            f"random busytable[{iteration}]: latency={latency} fpWen={fp_wen} "
            f"fuType23={futype23} has_conflict={has_conflict} "
            f"busy=0x{busy_value:X} expect_gate={expected_gate}"
        )

        item = _ready(robidx, pdest=pdest, fu_type=fu_type,
                      fp_wen=fp_wen, latency=latency)
        busy = tx.BusyTableRead(busy_value)

        await env.reset()
        first = await env.apply_cycle(enq=(item,), busy_table=busy)
        second = await env.apply_cycle(busy_table=busy)

        if expected_gate:
            third = await env.apply_cycle(busy_table=busy)
            for snapshot in (first.snapshot, second.snapshot, third.snapshot):
                assert _deq(snapshot)["valid"] == 0, (
                    "masked item issued while the conflict bit was set"
                )
            # The same-edge snapshot still reflects the pre-accept occupancy; the
            # accepted item is counted from the following edge onward.
            assert _outputs(second.snapshot)["validNum"] == 1
            assert _outputs(third.snapshot)["validNum"] == 1
            clear = await env.apply_cycle()  # busy released
            issued = _issued([clear.snapshot, *await env.observe(2)])
            assert issued and issued[0]["robIdx_value"] == robidx, (
                "gated item did not issue after the conflict was released"
            )
        else:
            issued = _issued([first.snapshot, second.snapshot])
            assert issued and issued[0]["robIdx_value"] == robidx, (
                "unmasked item was wrongly gated by the busy table"
            )
            assert len(issued) == 1, f"item issued more than once: {issued}"
            assert issued[0]["fuType"] == fu_type
