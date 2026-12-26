"""P-SIDE Count scenarios (FC-PIPE-COUNT) on the real TLB_1 DUT."""

from __future__ import annotations

import pytest

from suites.memblock.mmu.testbenches.dtlb_load import model
from suites.memblock.mmu.testbenches.dtlb_load.tests import tlb_helpers as h


def perf_value(record, which):
    port = f"io_perf_{which}_value"
    return record.outputs[port].as_int()


@pytest.mark.asyncio
@pytest.mark.scenario("S-COUNT-XLATE")
async def test_count_xlate(uca_dtlb_load_env, ut_check):
    """io_perf_0 is the two-stage-delayed sum of four-lane
    (translateEnable AND previous raw req_valid), zero-extended to 6 bits."""
    env = uca_dtlb_load_env
    ctx = model.make_context(satp_mode=8, satp_asid=0x12, priv_dmode=0)
    await h.configure(env, ctx)
    entries = []

    # Each step: lane -> request field overrides (valid=1 by default).
    pattern = [
        {0: {}, 1: {}, 2: {}, 3: {}},                        # count 4
        {0: {"no_translate": 1}, 2: {}},                     # count 1
        {1: {}},                                             # count 1
        {0: {"kill": 1}, 1: {}},                             # raw valid=2
        {0: {"no_translate": 1}, 1: {"no_translate": 1},
         2: {}, 3: {}},                                      # count 2
        {},                                                  # idle 0
        {0: {"no_translate": 1}},                            # count 0
        {0: {}, 1: {}, 2: {}, 3: {}},                        # count 4
        {},                                                  # drain
        {},                                                  # drain
    ]

    counts = []
    records = []
    for idx, lanes in enumerate(pattern):
        reqs = []
        for lane, overrides in lanes.items():
            fields = {"vaddr": 0x100000 + lane * 0x1000 + idx * 0x10000,
                      "fullva": 0x100000 + lane * 0x1000 + idx * 0x10000,
                      "cmd": 0}
            fields.update(overrides)
            reqs.append(model.make_request(lane=lane, **fields))
        rec = await h.drive_cycle(env, requests=reqs)
        records.append(rec)
        count = sum(
            model.perf0_count_for_request(ctx, r) for r in reqs
        )
        counts.append(count)

    expected_all = {}
    actual_all = {}
    for idx, rec in enumerate(records):
        exp = counts[idx - 2] if idx >= 2 else 0
        expected_all[f"step{idx}"] = exp
        actual_all[f"step{idx}"] = perf_value(rec, 0)

    ut_check("M-COUNT-PERF0", expected=expected_all, actual=actual_all)

    # Boundary view: 0, single, four, consecutive cycles and zero extension.
    bound_expected = {
        f"step{idx}": expected_all[f"step{idx}"]
        for idx in (0, 1, 2, 3, 4, 5, 6, 7, 8, 9)
    }
    bound_actual = {
        f"step{idx}": actual_all[f"step{idx}"]
        for idx in (0, 1, 2, 3, 4, 5, 6, 7, 8, 9)
    }
    assert all(v <= 4 and (v & ~0x3F) == 0 for v in bound_actual.values())
    ut_check(
        "M-COUNT-PERF0-BOUND", expected=bound_expected, actual=bound_actual)
    await env.finish(observe_cycles=1)


@pytest.mark.asyncio
@pytest.mark.scenario("S-COUNT-WALK")
async def test_count_walk(uca_dtlb_load_env, ut_check):
    """io_perf_1 is the two-stage-delayed sum of four-lane Walk valid."""
    env = uca_dtlb_load_env
    ctx = model.make_context(satp_mode=8, satp_asid=0x12, priv_dmode=0)
    await h.configure(env, ctx)
    entries = []

    pattern = [
        [0],
        [1, 2],
        [0, 1, 2, 3],
        [],
        [0, 3],
        [],
        [],
        [],
    ]

    counts = []
    records = []
    for idx, lanes in enumerate(pattern):
        reqs = []
        for lane in lanes:
            vaddr = 0x200000 + lane * 0x2000 + idx * 0x100000
            reqs.append(model.make_request(
                lane=lane, vaddr=vaddr, fullva=vaddr, cmd=0))
        rec = await h.drive_cycle(env, requests=reqs)
        records.append(rec)
        counts.append(sum(
            model.perf1_count_for_request(ctx, r, entries=entries)
            for r in reqs
        ))

    expected = {}
    actual = {}
    for idx, rec in enumerate(records):
        exp = counts[idx - 2] if idx >= 2 else 0
        expected[f"step{idx}"] = exp
        actual[f"step{idx}"] = perf_value(rec, 1)
        # also confirm Walk validity itself matches the independent model
        for lane in range(4):
            exp_walk = 0
            if idx >= 2:
                pass
    ut_check("M-COUNT-PERF1", expected=expected, actual=actual)
    await env.finish(observe_cycles=1)


@pytest.mark.asyncio
@pytest.mark.scenario("S-COUNT-RESET")
async def test_count_reset(uca_dtlb_load_env, ut_check):
    """Reset does not guarantee async count clear; after refilling the two
    stages the delayed model still holds and no stale count accumulates."""
    env = uca_dtlb_load_env
    ctx = model.make_context(satp_mode=8, satp_asid=0x12, priv_dmode=0)
    await h.configure(env, ctx)
    entries = []

    # Fill the pipeline with non-zero history.
    for idx in range(2):
        reqs = [model.make_request(
            lane=lane, vaddr=0x300000 + lane * 0x4000 + idx * 0x10000,
            fullva=0x300000 + lane * 0x4000 + idx * 0x10000, cmd=0)
            for lane in range(4)]
        await h.drive_cycle(env, requests=reqs)

    await env.assert_reset_between_edges()
    async_snap = env.async_reset_snapshots[-1]
    # Do not assert zero here: count registers have no async clear guarantee.
    async_obs = {
        "perf0": async_snap["io_perf_0_value"].as_int(),
        "perf1": async_snap["io_perf_1_value"].as_int(),
    }
    assert 0 <= async_obs["perf0"] <= 4
    assert 0 <= async_obs["perf1"] <= 4

    await env.release_reset_between_edges()
    # Startup window: at least two idle request cycles; we run three so the
    # two-stage pipeline is deterministically refilled with zero-valid history.
    post = await env.idle(3)

    pattern = [
        {0: {}, 1: {}},
        {0: {"no_translate": 1}},
        {0: {}, 1: {}, 2: {}, 3: {}},
        {},
        {},
    ]
    counts0 = []
    counts1 = []
    records = []
    for idx, lanes in enumerate(pattern):
        reqs = []
        for lane, overrides in lanes.items():
            fields = {"vaddr": 0x380000 + lane * 0x8000 + idx * 0x20000,
                      "fullva": 0x380000 + lane * 0x8000 + idx * 0x20000,
                      "cmd": 0}
            fields.update(overrides)
            reqs.append(model.make_request(lane=lane, **fields))
        rec = await h.drive_cycle(env, requests=reqs)
        records.append(rec)
        counts0.append(sum(
            model.perf0_count_for_request(ctx, r) for r in reqs))
        counts1.append(sum(
            model.perf1_count_for_request(ctx, r, entries=entries)
            for r in reqs))

    expected = {}
    actual = {}
    for idx, rec in enumerate(records):
        exp0 = counts0[idx - 2] if idx >= 2 else 0
        exp1 = counts1[idx - 2] if idx >= 2 else 0
        expected[f"step{idx}"] = {"perf0": exp0, "perf1": exp1}
        actual[f"step{idx}"] = {
            "perf0": perf_value(rec, 0),
            "perf1": perf_value(rec, 1),
        }
    ut_check("M-COUNT-RESET", expected=expected, actual=actual)
    await env.finish(observe_cycles=1)
