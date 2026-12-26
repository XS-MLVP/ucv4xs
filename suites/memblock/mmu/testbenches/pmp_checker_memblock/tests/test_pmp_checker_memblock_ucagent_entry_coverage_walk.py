"""Directed native-coverage closure scenarios for PMPChecker_9.

Each PMP and PMA index is made the sole matching entry so every first-hit
priority selection arm is exercised and compared against the independent model
in ``ut_project/model.py``.  A second case drives all-ones and all-zero legal
policy/request payloads to toggle every input bit and candidate register.
"""

import pytest

from suites.memblock.mmu.testbenches.pmp_checker_memblock.env.ucagent import PMPCheckerRequest
from suites.memblock.mmu.testbenches.pmp_checker_memblock.model import (
    ADDR46_MAX,
    MASK48,
    PMAEntry,
    PMPEntry,
    make_pma_table,
    make_pmp_table,
)


def _pmp_only(index):
    entry = PMPEntry(
        cfg_l=(index >> 3) & 1,
        cfg_a=2,
        cfg_x=(index >> 2) & 1,
        cfg_w=(index >> 1) & 1,
        cfg_r=index & 1,
        addr=0,
        mask=MASK48,
    )
    return make_pmp_table({index: entry})


def _pma_only(index):
    entry = PMAEntry(
        cfg_c=index & 1,
        cfg_atomic=(index >> 1) & 1,
        cfg_a=2,
        cfg_x=(index >> 2) & 1,
        cfg_w=(index >> 3) & 1,
        cfg_r=(index >> 4) & 1,
        addr=0,
        mask=MASK48,
    )
    return make_pma_table({index: entry})


@pytest.mark.api
@pytest.mark.scenario("SC-MATCH-PRIORITY")
@pytest.mark.asyncio
async def test_every_table_entry_is_selected_and_compared(uca_pmp_checker_memblock_env):
    env = uca_pmp_checker_memblock_env
    await env.reset()
    sent = 0
    for index in range(32):
        pmp = _pmp_only(index)
        for cmd in (0, 1, 2, 7):
            await env.send(
                PMPCheckerRequest(
                    addr=0x1000,
                    cmd=cmd,
                    mode=0,
                    debug=0,
                    pmp=pmp,
                    pma=make_pma_table(),
                ),
                matrix_id="M-MATCH-PRIORITY",
            )
            sent += 1
        pma = _pma_only(index)
        for cmd in (0, 1, 2, 4, 5):
            await env.send(
                PMPCheckerRequest(
                    addr=0x1000,
                    cmd=cmd,
                    mode=0,
                    debug=0,
                    pmp=make_pmp_table(),
                    pma=pma,
                ),
                matrix_id="M-MATCH-PRIORITY",
            )
            sent += 1
    summary = await env.finish()
    assert summary.outstanding == 0
    assert (summary.offered, summary.accepted, summary.responded) == (
        sent,
        sent,
        sent,
    )


@pytest.mark.api
@pytest.mark.scenario("SC-DECODE-TABLES")
@pytest.mark.asyncio
async def test_all_ones_and_all_zero_policy_toggle(uca_pmp_checker_memblock_env):
    env = uca_pmp_checker_memblock_env
    await env.reset()
    pmp_ones = tuple(
        PMPEntry(
            cfg_l=1,
            cfg_a=3,
            cfg_x=1,
            cfg_w=1,
            cfg_r=1,
            addr=ADDR46_MAX,
            mask=MASK48,
        )
        for _ in range(32)
    )
    pma_ones = tuple(
        PMAEntry(
            cfg_c=1,
            cfg_atomic=1,
            cfg_a=3,
            cfg_x=1,
            cfg_w=1,
            cfg_r=1,
            addr=ADDR46_MAX,
            mask=MASK48,
        )
        for _ in range(32)
    )
    await env.send(
        PMPCheckerRequest(
            addr=MASK48,
            cmd=7,
            mode=3,
            debug=1,
            pmp=pmp_ones,
            pma=pma_ones,
        ),
        matrix_id="M-DECODE-TABLES",
    )
    await env.send(
        PMPCheckerRequest(
            addr=0,
            cmd=0,
            mode=0,
            debug=0,
            pmp=make_pmp_table(),
            pma=make_pma_table(),
        ),
        matrix_id="M-DECODE-TABLES",
    )
    summary = await env.finish()
    assert summary.outstanding == 0
    assert (summary.offered, summary.accepted, summary.responded) == (2, 2, 2)
