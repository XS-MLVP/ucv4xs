"""Targeted real-DUT experiments for static review candidates.

Each test drives legal transactions through the public env API, compares all
four response bits against fixed answers from PMPChecker_9/component_spec.md,
and settles every offered request through env.finish().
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
@pytest.mark.scenario("SC-MATCH-MODE0")
@pytest.mark.scenario("SC-MATCH-PRIORITY")
@pytest.mark.asyncio
async def test_pma_slot31_miss_uses_zero_default_and_hit_uses_slot31_attrs(uca_pmp_checker_memblock_env):
    env = uca_pmp_checker_memblock_env
    await env.reset()
    pmp = make_pmp_table({0: pmp_entry(cfg_x=1, cfg_w=1, cfg_r=1)})

    disabled_slot31 = make_pma_table(
        {
            31: PMAEntry(
                cfg_a=0,
                cfg_c=1,
                cfg_atomic=1,
                cfg_x=1,
                cfg_w=1,
                cfg_r=1,
                mask=MASK48,
            )
        }
    )
    for cmd, expected in {
        0: resp(ld=1, mmio=1),
        4: resp(ld=1, mmio=1),
    }.items():
        result = await env.send(
            PMPCheckerRequest(
                addr=0x1000,
                cmd=cmd,
                mode=0,
                debug=0,
                pmp=pmp,
                pma=disabled_slot31,
            ),
            matrix_id="M-MATCH-MODE0",
            expected=expected,
        )
        assert result.actual == expected

    slot31_only = make_pma_table(
        {
            31: PMAEntry(
                cfg_a=2,
                cfg_c=1,
                cfg_atomic=0,
                cfg_x=0,
                cfg_w=0,
                cfg_r=1,
                mask=MASK48,
            )
        }
    )
    for cmd, expected in {
        0: resp(),
        1: resp(st=1),
        2: resp(instr=1),
        3: resp(),
        4: resp(ld=1),
    }.items():
        result = await env.send(
            PMPCheckerRequest(
                addr=0x1000,
                cmd=cmd,
                mode=0,
                debug=0,
                pmp=pmp,
                pma=slot31_only,
            ),
            matrix_id="M-MATCH-PRIORITY",
            expected=expected,
        )
        assert result.actual == expected

    summary = await env.finish()
    assert summary.outstanding == 0
    assert (summary.offered, summary.accepted, summary.responded) == (7, 7, 7)


@pytest.mark.api
@pytest.mark.scenario("SC-SAMPLE-HOLD")
@pytest.mark.asyncio
async def test_held_debug_window_result_not_recomputed_from_idle_inputs(uca_pmp_checker_memblock_env):
    env = uca_pmp_checker_memblock_env
    await env.reset()
    pmp = make_pmp_table({0: pmp_entry(cfg_x=1, cfg_w=1, cfg_r=1)})
    pma = pma_allow_all()

    allowed = await env.send(
        PMPCheckerRequest(
            addr=0x38020000, cmd=0, mode=0, debug=1, pmp=pmp, pma=pma
        ),
        matrix_id="M-SAMPLE-HOLD-NORETRO",
        expected=resp(),
    )
    assert allowed.actual == resp()

    held_allowed = await env.idle(
        addr=0x38020000,
        cmd=0,
        mode=0,
        debug=0,
        pmp=pmp,
        pma=pma,
        matrix_id="M-SAMPLE-HOLD-NORETRO",
    )
    assert held_allowed.expected == held_allowed.actual == resp()

    blocked = await env.send(
        PMPCheckerRequest(
            addr=0x38020000, cmd=0, mode=0, debug=0, pmp=pmp, pma=pma
        ),
        matrix_id="M-SAMPLE-HOLD-NORETRO",
        expected=resp(ld=1, mmio=1),
    )
    assert blocked.actual == resp(ld=1, mmio=1)

    held_blocked = await env.idle(
        addr=0x38020000,
        cmd=0,
        mode=0,
        debug=1,
        pmp=pmp,
        pma=pma,
        matrix_id="M-SAMPLE-HOLD-NORETRO",
    )
    assert held_blocked.expected == held_blocked.actual == resp(ld=1, mmio=1)

    outside = await env.send(
        PMPCheckerRequest(
            addr=0x1000, cmd=0, mode=0, debug=0, pmp=pmp, pma=pma
        ),
        matrix_id="M-SAMPLE-HOLD-NORETRO",
        expected=resp(),
    )
    assert outside.actual == resp()

    held_outside = await env.idle(
        addr=0x38020000,
        cmd=0,
        mode=0,
        debug=0,
        pmp=make_pmp_table(),
        pma=make_pma_table(),
        matrix_id="M-SAMPLE-HOLD-NORETRO",
    )
    assert held_outside.expected == held_outside.actual == resp()

    summary = await env.finish()
    assert summary.outstanding == 0
    assert (summary.offered, summary.accepted, summary.responded) == (3, 3, 3)


@pytest.mark.api
@pytest.mark.scenario("SC-DECODE-CMD")
@pytest.mark.scenario("SC-DECODE-MMIO")
@pytest.mark.asyncio
async def test_read_decode_precedence_cmd4_cmd7_and_pma_permission(uca_pmp_checker_memblock_env):
    env = uca_pmp_checker_memblock_env
    await env.reset()
    pmp = make_pmp_table({0: pmp_entry(cfg_x=1, cfg_w=1, cfg_r=1)})

    pma_all = pma_allow_all()
    for cmd in range(8):
        result = await env.send(
            PMPCheckerRequest(
                addr=0x1000, cmd=cmd, mode=0, debug=0, pmp=pmp, pma=pma_all
            ),
            matrix_id="M-DECODE-CMD",
            expected=resp(),
        )
        assert result.actual == resp()

    pma_no_atomic = pma_allow_all(cfg_atomic=0)
    for cmd, expected in {
        4: resp(ld=1),
        5: resp(st=1),
        7: resp(),
    }.items():
        result = await env.send(
            PMPCheckerRequest(
                addr=0x1000, cmd=cmd, mode=0, debug=0, pmp=pmp, pma=pma_no_atomic
            ),
            matrix_id="M-DECODE-CMD",
            expected=expected,
        )
        assert result.actual == expected

    pma_no_read = pma_allow_all(cfg_r=0)
    for cmd, expected in {
        0: resp(ld=1),
        4: resp(ld=1),
        7: resp(ld=1),
    }.items():
        result = await env.send(
            PMPCheckerRequest(
                addr=0x1000, cmd=cmd, mode=0, debug=0, pmp=pmp, pma=pma_no_read
            ),
            matrix_id="M-DECODE-CMD",
            expected=expected,
        )
        assert result.actual == expected

    pma_no_exec = pma_allow_all(cfg_x=0)
    for cmd, expected in {
        2: resp(instr=1),
        7: resp(instr=1),
    }.items():
        result = await env.send(
            PMPCheckerRequest(
                addr=0x1000, cmd=cmd, mode=0, debug=0, pmp=pmp, pma=pma_no_exec
            ),
            matrix_id="M-DECODE-CMD",
            expected=expected,
        )
        assert result.actual == expected

    pma_no_read_no_exec = pma_allow_all(cfg_r=0, cfg_x=0)
    result = await env.send(
        PMPCheckerRequest(
            addr=0x1000, cmd=7, mode=0, debug=0, pmp=pmp, pma=pma_no_read_no_exec
        ),
        matrix_id="M-DECODE-CMD",
        expected=resp(ld=1, instr=1),
    )
    assert result.actual == resp(ld=1, instr=1)

    pma_no_read_no_atomic = pma_allow_all(cfg_r=0, cfg_atomic=0)
    result = await env.send(
        PMPCheckerRequest(
            addr=0x1000, cmd=5, mode=0, debug=0, pmp=pmp, pma=pma_no_read_no_atomic
        ),
        matrix_id="M-DECODE-CMD",
        expected=resp(st=1),
    )
    assert result.actual == resp(st=1)

    summary = await env.finish()
    assert summary.outstanding == 0
    assert (summary.offered, summary.accepted, summary.responded) == (18, 18, 18)
