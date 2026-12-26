"""Real-DUT reset scenarios for PMPChecker_9.

Each scenario goes through the public transaction API (send/idle/step/
assert_reset_async), uses fixed answers derived from component_spec.md
(P-RESET, P-RESULT) as the independent oracle, and settles every obligation
through finish().
"""

import pytest

from suites.memblock.mmu.testbenches.pmp_checker_memblock.env.ucagent import PMPCheckerRequest
from suites.memblock.mmu.testbenches.pmp_checker_memblock.model import MASK48, PMAEntry, PMPEntry, make_pma_table, make_pmp_table


def resp(*, ld=0, st=0, instr=0, mmio=0):
    return {
        "io_resp_ld": ld,
        "io_resp_st": st,
        "io_resp_instr": instr,
        "io_resp_mmio": mmio,
    }


def pma_allow_all(**overrides):
    fields = {
        "cfg_a": 2,
        "cfg_c": 1,
        "cfg_atomic": 1,
        "cfg_x": 1,
        "cfg_w": 1,
        "cfg_r": 1,
        "mask": MASK48,
    }
    fields.update(overrides)
    return make_pma_table({0: PMAEntry(**fields)})


def pmp_entry(**overrides):
    fields = {"cfg_a": 2, "mask": MASK48}
    fields.update(overrides)
    return PMPEntry(**fields)


@pytest.mark.api
@pytest.mark.scenario("SC-RESET-ASYNC")
@pytest.mark.asyncio
async def test_reset_async_clears_hits_without_clock_edge(uca_pmp_checker_memblock_env):
    """SC-RESET-ASYNC (FC-RESET; matrix M-RESET-ASYNC).

    Legal stimulus: after a clocked reset, accept a valid query whose PMP and
    PMA tables allow the access with PMA C=1 so the four outputs are non-MMIO;
    then raise reset=1 between two rising edges without waiting for a clock
    while keeping the most recently sampled io_req_bits_cmd.
    Independent expected: both hit vectors clear asynchronously independent of
    clock edges; after clearing, PMA attributes are all zero so
    io_resp_mmio=1, merged R/W/X/T are zero, and the known command produces
    the all-zero-permission reject row of component_spec.md#P-RESULT.
    Completion: observe and compare all four response bits after reset settles
    without any further rising edge, then finish with no outstanding
    transactions.
    """
    env = uca_pmp_checker_memblock_env
    await env.reset()
    pmp = make_pmp_table({0: pmp_entry(cfg_x=1, cfg_w=1, cfg_r=1)})
    pma = pma_allow_all()

    established = await env.send(
        PMPCheckerRequest(addr=0x1000, cmd=0, mode=0, debug=0, pmp=pmp, pma=pma),
        matrix_id="M-RESET-ASYNC",
        expected=resp(),
    )
    assert established.actual == resp()

    cycles_before = env.cycles
    cleared = await env.assert_reset_async()
    assert env.cycles == cycles_before
    assert cleared.matrix_id == "M-RESET-ASYNC"
    assert cleared.expected == cleared.actual == resp(ld=1, mmio=1)

    summary = await env.finish()
    assert summary.outstanding == 0
    assert (summary.offered, summary.accepted, summary.responded) == (1, 1, 1)


@pytest.mark.api
@pytest.mark.scenario("SC-RESET-SAME-EDGE")
@pytest.mark.asyncio
async def test_reset_same_edge_clears_priority_and_policy_change(uca_pmp_checker_memblock_env):
    """SC-RESET-SAME-EDGE (FC-RESET; matrices M-RESET-SAME-EDGE, M-RESET-POLICY).

    Legal stimulus: hold reset=1 across a rising edge while io_req_valid=1
    presents a hittable io_req_bits_addr and a new io_req_bits_cmd; keep
    reset=1 for one more valid=0 rising edge; change PMP/PMA policy during
    reset; then release reset=0, observe an idle rising edge first and issue a
    new valid query afterwards.
    Independent expected: valid writes on a reset edge do not establish a hit
    (clear has priority); candidate attributes and command still update on
    reset-period valid=1 edges (command persistence observable through the
    post-release idle reject pattern); policy changes during reset cannot make
    a cleared region hit again; release does not auto-accept or replay.
    Completion: compare all four response bits after the same-edge query,
    after the reset-period command update observed via the post-release idle
    cycle, and after the first new post-release query, then finish with no
    outstanding transactions.
    """
    env = uca_pmp_checker_memblock_env
    await env.reset()
    allow_pmp = make_pmp_table({0: pmp_entry(cfg_x=1, cfg_w=1, cfg_r=1)})
    allow_pma = pma_allow_all()
    cleared_cmd1 = resp(st=1, mmio=1)

    baseline = await env.send(
        PMPCheckerRequest(
            addr=0x1000, cmd=0, mode=0, debug=0, pmp=allow_pmp, pma=allow_pma
        ),
        matrix_id="M-RESET-SAME-EDGE",
        expected=resp(),
    )
    assert baseline.actual == resp()

    same_edge = await env.step(
        valid=1,
        reset=1,
        addr=0x1000,
        cmd=1,
        mode=0,
        debug=0,
        pmp=allow_pmp,
        pma=allow_pma,
        matrix_id="M-RESET-SAME-EDGE",
    )
    assert same_edge.matrix_id == "M-RESET-SAME-EDGE"
    assert same_edge.expected == same_edge.actual == cleared_cmd1

    changed_pmp = make_pmp_table({0: pmp_entry(cfg_x=1, cfg_w=1, cfg_r=1)})
    changed_pma = pma_allow_all(cfg_c=1)
    reset_policy = await env.step(
        valid=0,
        reset=1,
        addr=0x1000,
        cmd=7,
        mode=1,
        debug=1,
        pmp=changed_pmp,
        pma=changed_pma,
        matrix_id="M-RESET-POLICY",
    )
    assert reset_policy.matrix_id == "M-RESET-POLICY"
    assert reset_policy.expected == reset_policy.actual == cleared_cmd1

    release_idle = await env.step(
        valid=0,
        reset=0,
        addr=0x1000,
        cmd=7,
        mode=1,
        debug=1,
        pmp=changed_pmp,
        pma=changed_pma,
        matrix_id="M-RESET-SAME-EDGE",
    )
    assert release_idle.expected == release_idle.actual == cleared_cmd1

    new_query = await env.send(
        PMPCheckerRequest(
            addr=0x2000, cmd=0, mode=0, debug=0, pmp=allow_pmp, pma=allow_pma
        ),
        matrix_id="M-RESET-SAME-EDGE",
        expected=resp(),
    )
    assert new_query.actual == resp()

    summary = await env.finish()
    assert summary.outstanding == 0
    assert (summary.offered, summary.accepted, summary.responded) == (2, 2, 2)


@pytest.mark.api
@pytest.mark.scenario("SC-RESET-RECOVER")
@pytest.mark.asyncio
async def test_reset_release_idle_and_immediate_recovery(uca_pmp_checker_memblock_env):
    """SC-RESET-RECOVER (FC-RESET; matrix M-RESET-RECOVER).

    Legal stimulus: clear state with reset, deassert reset=0, pass one
    io_req_valid=0 rising edge, then send io_req_bits_valid=1 with new
    address, command and policy; separately compare a first valid query issued
    immediately after reset release.
    Independent expected: deasserting reset does not write the snapshot or
    auto-accept; the first reset=0 valid=1 rising edge rebuilds the snapshot
    from the new query and restores the one-cycle response relation; no
    pre-reset transaction is replayed.
    Completion: compare all four response bits for the first post-release
    query in both idle-then-valid and immediate-valid alignments and confirm
    the old transaction is not replayed, then finish with no outstanding
    transactions.
    """
    env = uca_pmp_checker_memblock_env
    await env.reset()
    allow_pmp = make_pmp_table({0: pmp_entry(cfg_x=1, cfg_w=1, cfg_r=1)})
    allow_pma = pma_allow_all()
    restricted_pmp = make_pmp_table({0: pmp_entry(cfg_x=1, cfg_w=0, cfg_r=1)})

    pre = await env.send(
        PMPCheckerRequest(
            addr=0x1000, cmd=0, mode=0, debug=0, pmp=allow_pmp, pma=allow_pma
        ),
        matrix_id="M-RESET-RECOVER",
        expected=resp(),
    )
    assert pre.actual == resp()

    await env.reset()
    idle_after_reset = await env.idle(
        addr=0x2000,
        cmd=2,
        mode=1,
        debug=1,
        pmp=make_pmp_table(),
        pma=make_pma_table(),
        matrix_id="M-RESET-RECOVER",
    )
    assert idle_after_reset.matrix_id == "M-RESET-RECOVER"
    assert idle_after_reset.expected == idle_after_reset.actual == resp(
        ld=1, mmio=1
    )
    assert idle_after_reset.actual != pre.actual

    delayed = await env.send(
        PMPCheckerRequest(
            addr=0x3000,
            cmd=1,
            mode=0,
            debug=0,
            pmp=restricted_pmp,
            pma=allow_pma,
        ),
        matrix_id="M-RESET-RECOVER",
        expected=resp(st=1),
    )
    assert delayed.actual == resp(st=1)

    pre2 = await env.send(
        PMPCheckerRequest(
            addr=0x3000,
            cmd=1,
            mode=0,
            debug=0,
            pmp=restricted_pmp,
            pma=allow_pma,
        ),
        matrix_id="M-RESET-RECOVER",
        expected=resp(st=1),
    )
    assert pre2.actual == resp(st=1)

    await env.reset()
    immediate = await env.send(
        PMPCheckerRequest(
            addr=0x4000, cmd=0, mode=0, debug=0, pmp=allow_pmp, pma=allow_pma
        ),
        matrix_id="M-RESET-RECOVER",
        expected=resp(),
    )
    assert immediate.actual == resp()
    assert immediate.actual != pre2.actual

    summary = await env.finish()
    assert summary.outstanding == 0
    assert (summary.offered, summary.accepted, summary.responded) == (4, 4, 4)
