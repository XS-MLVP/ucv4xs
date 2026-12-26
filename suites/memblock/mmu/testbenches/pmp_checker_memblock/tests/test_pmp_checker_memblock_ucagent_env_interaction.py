"""Environment self-checks that a known PMPChecker_9 query is driven and read."""

import pytest

from suites.memblock.mmu.testbenches.pmp_checker_memblock.model import MASK48, PMAEntry, PMPEntry, make_pma_table, make_pmp_table


def _allow_all_tables():
    pmp = make_pmp_table(
        {
            0: PMPEntry(cfg_a=2, cfg_x=1, cfg_w=1, cfg_r=1, mask=MASK48),
        }
    )
    pma = make_pma_table(
        {
            0: PMAEntry(
                cfg_a=2,
                cfg_c=1,
                cfg_atomic=1,
                cfg_x=1,
                cfg_w=1,
                cfg_r=1,
                mask=MASK48,
            ),
        }
    )
    return pmp, pma


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_real_query_and_idle_hold(uca_pmp_checker_memblock_env):
    env = uca_pmp_checker_memblock_env
    await env.reset()
    pmp, pma = _allow_all_tables()
    first = await env.query(
        addr=0x1000,
        cmd=0,
        pmp=pmp,
        pma=pma,
        matrix_id="M-SAMPLE-ACCEPT",
    )
    assert first.expected == first.actual
    assert first.actual == {
        "io_resp_ld": 0,
        "io_resp_st": 0,
        "io_resp_instr": 0,
        "io_resp_mmio": 0,
    }
    held = await env.idle(
        addr=0x2000,
        cmd=1,
        pmp=make_pmp_table(),
        pma=make_pma_table(),
        matrix_id="M-SAMPLE-HOLD-IDLE",
    )
    assert held.expected == first.actual
    assert held.actual == first.actual


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_known_reject_matches_independent_model(uca_pmp_checker_memblock_env):
    env = uca_pmp_checker_memblock_env
    await env.reset()
    pmp = make_pmp_table(
        {
            0: PMPEntry(cfg_a=2, cfg_x=1, cfg_w=0, cfg_r=0, mask=MASK48),
        }
    )
    pma = make_pma_table(
        {
            0: PMAEntry(
                cfg_a=2,
                cfg_c=1,
                cfg_atomic=0,
                cfg_x=1,
                cfg_w=1,
                cfg_r=1,
                mask=MASK48,
            ),
        }
    )
    result = await env.query(
        addr=0x1234,
        cmd=7,
        pmp=pmp,
        pma=pma,
        matrix_id="M-SAMPLE-ACCEPT",
    )
    assert result.actual == {
        "io_resp_ld": 1,
        "io_resp_st": 0,
        "io_resp_instr": 0,
        "io_resp_mmio": 0,
    }


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_async_reset_clears_between_edges(uca_pmp_checker_memblock_env):
    env = uca_pmp_checker_memblock_env
    await env.reset()
    pmp, pma = _allow_all_tables()
    accepted = await env.query(
        addr=0x1000,
        cmd=0,
        pmp=pmp,
        pma=pma,
        matrix_id="M-SAMPLE-ACCEPT",
    )
    assert accepted.actual == {
        "io_resp_ld": 0,
        "io_resp_st": 0,
        "io_resp_instr": 0,
        "io_resp_mmio": 0,
    }
    cleared = await env.assert_reset_async()
    assert cleared.expected == cleared.actual
    assert cleared.actual == {
        "io_resp_ld": 1,
        "io_resp_st": 0,
        "io_resp_instr": 0,
        "io_resp_mmio": 1,
    }
