"""Targeted probes for static-review candidates S-PRIO-TREE-1 and S-DEFAULT-31-1.

Each probe is a real-DUT functional check with an independent expected value
computed from the linear-scan model in ``ut_project/model.py`` (derived from
``PMPChecker/component_spec.md`` P-MATCH/P-RESP).  The probes only add the
distinguishing stimulus that the existing scenario suite did not cover.
"""

import pytest

from suites.memblock.mmu.testbenches.pmp_checker.env.ucagent import PMAEntry, PMPEntry, build_config


def _addr_field(base):
    return (base >> 12) << 10


@pytest.mark.scenario("S-PRIORITY-FIRSTHIT")
async def test_priority_cross_group_boundaries(uca_pmp_checker_env, ut_check):
    """S-PRIORITY-FIRSTHIT cross-group overlaps and middle-group odd-only hits.

    Overlaps at indices 15/16, 23/24 and 27/28 exercise the aggregate-group
    boundaries 0..15, 16..23, 24..27 and 28..31; odd-only hits at 17 and 25
    exercise odd-index selection inside the middle groups.  Each overlapping
    pair gives the lower index opposite permissions/attributes to the higher
    index so that selecting the wrong index changes all five response bits.
    """
    env = uca_pmp_checker_env
    addr = 0x2000
    field = _addr_field(addr)

    def _pair_config(lower, upper, lower_allowed):
        def _pmp(allowed):
            return PMPEntry(
                cfg_l=0,
                cfg_a=2,
                cfg_r=1 if allowed else 0,
                cfg_w=1 if allowed else 0,
                cfg_x=1 if allowed else 0,
                addr=field,
                mask=0,
            )

        def _pma(allowed):
            return PMAEntry(
                cfg_c=1 if allowed else 0,
                cfg_atomic=1 if allowed else 0,
                cfg_a=2,
                cfg_r=1 if allowed else 0,
                cfg_w=1 if allowed else 0,
                cfg_x=1 if allowed else 0,
                addr=field,
                mask=0,
            )

        return build_config(
            mode=0,
            debug=0,
            pmp_overrides={
                lower: _pmp(lower_allowed),
                upper: _pmp(not lower_allowed),
            },
            pma_overrides={
                lower: _pma(lower_allowed),
                upper: _pma(not lower_allowed),
            },
        )

    for lower, upper, lower_allowed in (
        (15, 16, False),
        (23, 24, True),
        (27, 28, False),
    ):
        config = _pair_config(lower, upper, lower_allowed)
        for cmd in (0, 1, 2):
            await env.check(
                addr=addr,
                cmd=cmd,
                config=config,
                matrix_ids=["M-PRIORITY-MININDEX"],
            )

    for index, pmp_rwx, pma_attrs in (
        (17, (1, 0, 1), (1, 1, 0, 0, 1)),
        (25, (0, 1, 0), (0, 0, 1, 0, 1)),
    ):
        pma_r, pma_w, pma_x, pma_c, pma_t = pma_attrs
        config = build_config(
            mode=0,
            debug=0,
            pmp_overrides={
                index: PMPEntry(
                    cfg_l=0,
                    cfg_a=2,
                    cfg_r=pmp_rwx[0],
                    cfg_w=pmp_rwx[1],
                    cfg_x=pmp_rwx[2],
                    addr=field,
                    mask=0,
                )
            },
            pma_overrides={
                index: PMAEntry(
                    cfg_c=pma_c,
                    cfg_atomic=pma_t,
                    cfg_a=2,
                    cfg_r=pma_r,
                    cfg_w=pma_w,
                    cfg_x=pma_x,
                    addr=field,
                    mask=0,
                )
            },
        )
        for cmd in (0, 1, 2):
            await env.check(
                addr=addr,
                cmd=cmd,
                config=config,
                matrix_ids=["M-PRIORITY-MININDEX"],
            )


@pytest.mark.scenario("S-PMA-MISS")
@pytest.mark.scenario("S-PMA-ATTR-SCAN")
async def test_pma_index31_gate_and_default(uca_pmp_checker_env, ut_check):
    """S-DEFAULT-31-1: disabled index 31 attributes must not leak into a miss.

    First configure index 31 disabled (cfg_a=0) but with nonzero r/w/x/c/atomic
    and all other entries non-hitting; an empty selection must still output
    mmio=1 and atomic=0 for every c/atomic combination and command 0..7.
    Then configure only index 31 hitting with each c/atomic combination to
    confirm index 31's own attributes are selected through the last-item path.
    """
    env = uca_pmp_checker_env
    addr = 0x2000
    field = _addr_field(addr)

    for c in (0, 1):
        for t in (0, 1):
            disabled_config = build_config(
                mode=0,
                debug=0,
                pma_overrides={
                    31: PMAEntry(
                        cfg_c=c,
                        cfg_atomic=t,
                        cfg_a=0,
                        cfg_r=1,
                        cfg_w=1,
                        cfg_x=1,
                        addr=field,
                        mask=0,
                    )
                },
            )
            for cmd in range(8):
                await env.check(
                    addr=addr,
                    cmd=cmd,
                    config=disabled_config,
                    matrix_ids=["M-PMA-MISS"],
                )

            hit_config = build_config(
                mode=0,
                debug=0,
                pmp_overrides={
                    31: PMPEntry(
                        cfg_l=0,
                        cfg_a=2,
                        cfg_r=0,
                        cfg_w=0,
                        cfg_x=0,
                        addr=field,
                        mask=0,
                    )
                },
                pma_overrides={
                    31: PMAEntry(
                        cfg_c=c,
                        cfg_atomic=t,
                        cfg_a=2,
                        cfg_r=1,
                        cfg_w=1,
                        cfg_x=1,
                        addr=field,
                        mask=0,
                    )
                },
            )
            for cmd in (0, 1, 2):
                await env.check(
                    addr=addr,
                    cmd=cmd,
                    config=hit_config,
                    matrix_ids=["M-PMA-ATTR-32"],
                )


@pytest.mark.scenario("S-MASK-ADDR-LOW")
async def test_mask_addr_low_cfg_a3(uca_pmp_checker_env, ut_check):
    """S-ADDR-LOW-1 with cfg_a=3: item addr[9:0] nonzero and low-12 mask."""
    env = uca_pmp_checker_env
    base = 0x10000
    item_addr = _addr_field(base) | 0x3FF

    def _cfg(mask):
        return build_config(
            mode=0,
            debug=0,
            pmp_overrides={
                0: PMPEntry(
                    cfg_l=0,
                    cfg_a=3,
                    cfg_r=1,
                    cfg_w=0,
                    cfg_x=1,
                    addr=item_addr,
                    mask=mask,
                )
            },
            pma_overrides={
                0: PMAEntry(
                    cfg_c=1,
                    cfg_atomic=0,
                    cfg_a=3,
                    cfg_r=1,
                    cfg_w=1,
                    cfg_x=0,
                    addr=item_addr,
                    mask=mask,
                )
            },
        )

    cfg_exact = _cfg(0)
    cfg_lowmasked = _cfg(0xFFF)
    for addr, cmd, config, ids in (
        (0x10000, 0, cfg_exact, ["M-MASK-ITEM-LOW10", "M-MASK-REQ-LOW12"]),
        (0x10FFF, 1, cfg_exact, ["M-MASK-REQ-LOW12"]),
        (0x10001, 2, cfg_exact, ["M-MASK-REQ-LOW12"]),
        (0x10000, 0, cfg_lowmasked, ["M-MASK-ITEM-LOW10", "M-MASK-REQ-LOW12"]),
        (0x10FFF, 1, cfg_lowmasked, ["M-MASK-REQ-LOW12"]),
    ):
        await env.check(addr=addr, cmd=cmd, config=config, matrix_ids=ids)


@pytest.mark.scenario("S-PMA-ATTR-SCAN")
async def test_pma_attr_all_combos_all_cmds(uca_pmp_checker_env, ut_check):
    """S-ATTR-INDEP-1: all 32 PMA attribute combos crossed with cmd 0..7."""
    env = uca_pmp_checker_env
    addr = 0x2000
    pmp_overrides = {
        0: PMPEntry(
            cfg_l=0,
            cfg_a=1,
            cfg_r=0,
            cfg_w=0,
            cfg_x=0,
            addr=_addr_field(0x4000),
        )
    }
    for value in range(32):
        r = value & 1
        w = (value >> 1) & 1
        x = (value >> 2) & 1
        c = (value >> 3) & 1
        t = (value >> 4) & 1
        config = build_config(
            mode=2,
            debug=0,
            pmp_overrides=pmp_overrides,
            pma_overrides={
                0: PMAEntry(
                    cfg_c=c,
                    cfg_atomic=t,
                    cfg_a=1,
                    cfg_r=r,
                    cfg_w=w,
                    cfg_x=x,
                    addr=_addr_field(0x4000),
                )
            },
        )
        for cmd in range(8):
            await env.check(
                addr=addr,
                cmd=cmd,
                config=config,
                matrix_ids=["M-PMA-ATTR-32"],
            )
