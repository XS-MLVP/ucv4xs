"""Functional scenario entry templates for PMPChecker.

Each entry is collected by pytest and linked to a real scenario ID from
``docs/spec/verification/PMPChecker.md``.  The docstring records the legal
stimulus, the independent expected result (P-MATCH/P-RESP from
``PMPChecker/component_spec.md`` and the independent linear model in
``ut_project/model.py``) and the completion condition.

These are templates only: the unimplemented bodies intentionally fail with
``assert False, "Not implemented"`` so a placeholder can never be mistaken for
a passing DUT result.  Scenario S-PRIORITY-NOHIT and S-COMB-STATELESS are
already implemented in ``test_basic_api.py``; the out-of-domain scenario
S-COMB-SAMPLING-TIMING is intentionally not given a real-DUT entry.
"""

import pytest

from suites.memblock.mmu.testbenches.pmp_checker.env.ucagent import PMAEntry, PMPEntry, build_config


def _addr_field(base):
    """Return the 46-bit entry address field whose base B equals ``base``."""
    return (base >> 12) << 10


@pytest.mark.scenario("S-DISABLE-SHADOW")
async def test_disable_shadow(uca_pmp_checker_env, ut_check):
    """S-DISABLE-SHADOW (FC-REGION-DISABLE; M-DISABLE-SHADOW-NOTSELECT/FIELDS).

    Stimulus: drive io_req_bits_addr at an overlapping address and at an
    address covered only by a disabled entry, cmd 0/1/2; set lower index i to
    cfg_a=0 with opposite r/w/x/c/atomic and higher j>i to cfg_a=1 or 2 with
    distinct permissions, c=1, atomic=1; stable binary combinational inputs.

    Expected: the enabled entry j is selected at the overlap; five response
    bits follow j and the command; disabled entry i fields never affect any
    output; disabled-only address behaves as a miss (PMP default R/W/X=H, PMA
    all zero, mmio=1, atomic=0).

    Completion: compare all five outputs in one stable snapshot for the
    overlap, disabled-only and control addresses against the independent model.
    """
    env = uca_pmp_checker_env
    pmp_overrides = {
        0: PMPEntry(
            cfg_l=0,
            cfg_a=0,
            cfg_r=0,
            cfg_w=0,
            cfg_x=0,
            addr=_addr_field(0x2000),
            mask=0xFFFFFFFFFFFF,
        ),
        1: PMPEntry(
            cfg_l=0,
            cfg_a=1,
            cfg_r=1,
            cfg_w=1,
            cfg_x=1,
            addr=_addr_field(0x3000),
        ),
        2: PMPEntry(
            cfg_l=0,
            cfg_a=0,
            cfg_r=1,
            cfg_w=0,
            cfg_x=1,
            addr=_addr_field(0x5000),
            mask=0xFFFFFFFFFFFF,
        ),
    }
    pma_overrides = {
        0: PMAEntry(
            cfg_c=0,
            cfg_atomic=0,
            cfg_a=0,
            cfg_r=0,
            cfg_w=0,
            cfg_x=0,
            addr=_addr_field(0x2000),
            mask=0xFFFFFFFFFFFF,
        ),
        1: PMAEntry(
            cfg_c=1,
            cfg_atomic=1,
            cfg_a=1,
            cfg_r=1,
            cfg_w=1,
            cfg_x=1,
            addr=_addr_field(0x3000),
        ),
        2: PMAEntry(
            cfg_c=0,
            cfg_atomic=1,
            cfg_a=0,
            cfg_r=1,
            cfg_w=0,
            cfg_x=1,
            addr=_addr_field(0x5000),
            mask=0xFFFFFFFFFFFF,
        ),
    }
    config = build_config(
        mode=0, debug=0, pmp_overrides=pmp_overrides, pma_overrides=pma_overrides
    )
    for cmd in (0, 1, 2):
        for addr in (0x2000, 0x5000, 0x9000):
            await env.check(
                addr=addr,
                cmd=cmd,
                config=config,
                matrix_ids=[
                    "M-DISABLE-SHADOW-NOTSELECT",
                    "M-DISABLE-SHADOW-FIELDS",
                ],
            )


@pytest.mark.scenario("S-DISABLE-LOWER")
async def test_disable_lower(uca_pmp_checker_env, ut_check):
    """S-DISABLE-LOWER (FC-REGION-DISABLE; M-DISABLE-LOWER-BOUND).

    Stimulus: drive A at B_{i-1}-1, B_{i-1}, B_i-1 and B_i with cmd=0; entry
    i-1 is cfg_a=0 with a distinguishable permission and non-zero addr; entry
    i is cfg_a=1 with another distinguishable permission.

    Expected: entry i range is B_{i-1}<=A<B_i, so A=B_{i-1} and A=B_i-1 hit
    entry i while A=B_{i-1}-1 and A=B_i miss; the disabled entry i-1 is never
    selected.

    Completion: compare all five outputs at the four addresses in one stable
    snapshot each against the independent linear-scan model.
    """
    env = uca_pmp_checker_env
    pmp_overrides = {
        0: PMPEntry(
            cfg_l=0,
            cfg_a=0,
            cfg_r=1,
            cfg_w=1,
            cfg_x=1,
            addr=_addr_field(0x2000),
        ),
        1: PMPEntry(
            cfg_l=0,
            cfg_a=1,
            cfg_r=1,
            cfg_w=0,
            cfg_x=0,
            addr=_addr_field(0x4000),
        ),
    }
    pma_overrides = {
        0: PMAEntry(
            cfg_c=1,
            cfg_atomic=1,
            cfg_a=0,
            cfg_r=1,
            cfg_w=1,
            cfg_x=1,
            addr=_addr_field(0x2000),
        ),
        1: PMAEntry(
            cfg_c=1,
            cfg_atomic=1,
            cfg_a=1,
            cfg_r=1,
            cfg_w=0,
            cfg_x=1,
            addr=_addr_field(0x4000),
        ),
    }
    config = build_config(
        mode=0, debug=0, pmp_overrides=pmp_overrides, pma_overrides=pma_overrides
    )
    for addr in (0x1FFF, 0x2000, 0x3FFF, 0x4000):
        await env.check(
            addr=addr,
            cmd=0,
            config=config,
            matrix_ids=["M-DISABLE-LOWER-BOUND"],
        )


@pytest.mark.scenario("S-RANGE-BOUNDS")
async def test_range_bounds(uca_pmp_checker_env, ut_check):
    """S-RANGE-BOUNDS (FC-REGION-RANGE; M-RANGE-ENDPOINT-LOW/HIGH/FIRST-ZERO).

    Stimulus: drive A at 0, B_0-1, B_0, B_1-1, B_1, B_1+1 with cmd 0/1/2;
    configure cfg_a=1 range entries with distinct r/w/x/c/atomic for adjacent
    entries; stable binary combinational inputs.

    Expected: entry 0 hits iff 0<=A<B_0; entry i>0 hits iff
    B_{i-1}<=A<B_i; lower bound inclusive, upper bound exclusive; hit entry's
    permissions/attributes appear in the five response bits, misses use default.

    Completion: compare all five outputs at every endpoint address in one
    stable snapshot each against the independent interval model.
    """
    env = uca_pmp_checker_env
    pmp_overrides = {
        0: PMPEntry(
            cfg_l=0,
            cfg_a=1,
            cfg_r=1,
            cfg_w=0,
            cfg_x=1,
            addr=_addr_field(0x4000),
        ),
        1: PMPEntry(
            cfg_l=0,
            cfg_a=1,
            cfg_r=0,
            cfg_w=1,
            cfg_x=0,
            addr=_addr_field(0x8000),
        ),
    }
    pma_overrides = {
        0: PMAEntry(
            cfg_c=1,
            cfg_atomic=0,
            cfg_a=1,
            cfg_r=1,
            cfg_w=0,
            cfg_x=1,
            addr=_addr_field(0x4000),
        ),
        1: PMAEntry(
            cfg_c=0,
            cfg_atomic=1,
            cfg_a=1,
            cfg_r=0,
            cfg_w=1,
            cfg_x=0,
            addr=_addr_field(0x8000),
        ),
    }
    config = build_config(
        mode=0, debug=0, pmp_overrides=pmp_overrides, pma_overrides=pma_overrides
    )
    address_cells = (
        (0x0, ["M-RANGE-FIRST-ZERO", "M-RANGE-ENDPOINT-LOW"]),
        (0x3FFF, ["M-RANGE-ENDPOINT-LOW"]),
        (0x4000, ["M-RANGE-ENDPOINT-LOW", "M-RANGE-ENDPOINT-HIGH"]),
        (0x7FFF, ["M-RANGE-ENDPOINT-LOW"]),
        (0x8000, ["M-RANGE-ENDPOINT-HIGH"]),
        (0x8001, ["M-RANGE-ENDPOINT-HIGH"]),
    )
    for addr, ids in address_cells:
        for cmd in (0, 1, 2):
            await env.check(
                addr=addr, cmd=cmd, config=config, matrix_ids=ids
            )


@pytest.mark.scenario("S-RANGE-EMPTY")
async def test_range_empty(uca_pmp_checker_env, ut_check):
    """S-RANGE-EMPTY (FC-REGION-RANGE; M-RANGE-EMPTY).

    Stimulus: drive A over inverted B_{i-1}>B_i and equal B_{i-1}==B_i
    cfg_a=1 range entries; give entry i distinguishable permissions and keep
    the remaining entries non-hitting as a control; stable binary inputs.

    Expected: an inverted or equal range is empty and never hits; the output is
    determined by another hitting entry or the defaults, never entry i's
    permissions/attributes.

    Completion: compare all five outputs on the empty-range addresses in one
    stable snapshot each against the independent interval model.
    """
    env = uca_pmp_checker_env
    inverted_cfg = build_config(
        mode=0,
        debug=0,
        pmp_overrides={
            0: PMPEntry(
                cfg_l=0,
                cfg_a=1,
                cfg_r=1,
                cfg_w=0,
                cfg_x=1,
                addr=_addr_field(0x6000),
            ),
            1: PMPEntry(
                cfg_l=0,
                cfg_a=1,
                cfg_r=0,
                cfg_w=1,
                cfg_x=0,
                addr=_addr_field(0x4000),
            ),
        },
        pma_overrides={
            0: PMAEntry(
                cfg_c=1,
                cfg_atomic=0,
                cfg_a=1,
                cfg_r=1,
                cfg_w=0,
                cfg_x=1,
                addr=_addr_field(0x6000),
            ),
            1: PMAEntry(
                cfg_c=0,
                cfg_atomic=1,
                cfg_a=1,
                cfg_r=0,
                cfg_w=1,
                cfg_x=0,
                addr=_addr_field(0x4000),
            ),
        },
    )
    equal_cfg = build_config(
        mode=0,
        debug=0,
        pmp_overrides={
            0: PMPEntry(
                cfg_l=0,
                cfg_a=1,
                cfg_r=1,
                cfg_w=0,
                cfg_x=1,
                addr=_addr_field(0x4000),
            ),
            1: PMPEntry(
                cfg_l=0,
                cfg_a=1,
                cfg_r=0,
                cfg_w=1,
                cfg_x=0,
                addr=_addr_field(0x4000),
            ),
        },
        pma_overrides={
            0: PMAEntry(
                cfg_c=1,
                cfg_atomic=0,
                cfg_a=1,
                cfg_r=1,
                cfg_w=0,
                cfg_x=1,
                addr=_addr_field(0x4000),
            ),
            1: PMAEntry(
                cfg_c=0,
                cfg_atomic=1,
                cfg_a=1,
                cfg_r=0,
                cfg_w=1,
                cfg_x=0,
                addr=_addr_field(0x4000),
            ),
        },
    )
    for config, addrs in (
        (inverted_cfg, (0x2000, 0x4000, 0x5000, 0x6000)),
        (equal_cfg, (0x2000, 0x4000)),
    ):
        for addr in addrs:
            for cmd in (0, 1, 2):
                await env.check(
                    addr=addr,
                    cmd=cmd,
                    config=config,
                    matrix_ids=["M-RANGE-EMPTY"],
                )


@pytest.mark.scenario("S-RANGE-DISABLED-LOWER")
async def test_range_disabled_lower(uca_pmp_checker_env, ut_check):
    """S-RANGE-DISABLED-LOWER (FC-REGION-RANGE; M-RANGE-DISABLED-LOWER).

    Stimulus: drive A at B_{i-1}-1 and B_{i-1} with cmd=0; entry i-1 is
    cfg_a=0 (disabled) with a non-zero addr forming B_{i-1}; entry i is
    cfg_a=1 with distinguishable permissions/attributes.

    Expected: entry i's lower bound still uses the disabled predecessor's
    B_{i-1}: A=B_{i-1}-1 misses entry i and A=B_{i-1} hits entry i; the
    disabled predecessor itself never hits.

    Completion: compare all five outputs at both addresses in one stable
    snapshot each against the independent interval model.
    """
    env = uca_pmp_checker_env
    pmp_overrides = {
        0: PMPEntry(
            cfg_l=0,
            cfg_a=0,
            cfg_r=1,
            cfg_w=1,
            cfg_x=1,
            addr=_addr_field(0x6000),
        ),
        1: PMPEntry(
            cfg_l=0,
            cfg_a=1,
            cfg_r=0,
            cfg_w=1,
            cfg_x=0,
            addr=_addr_field(0x8000),
        ),
    }
    pma_overrides = {
        0: PMAEntry(
            cfg_c=1,
            cfg_atomic=0,
            cfg_a=0,
            cfg_r=1,
            cfg_w=1,
            cfg_x=1,
            addr=_addr_field(0x6000),
        ),
        1: PMAEntry(
            cfg_c=1,
            cfg_atomic=1,
            cfg_a=1,
            cfg_r=1,
            cfg_w=0,
            cfg_x=1,
            addr=_addr_field(0x8000),
        ),
    }
    config = build_config(
        mode=0, debug=0, pmp_overrides=pmp_overrides, pma_overrides=pma_overrides
    )
    for addr in (0x5FFF, 0x6000):
        await env.check(
            addr=addr,
            cmd=0,
            config=config,
            matrix_ids=["M-RANGE-DISABLED-LOWER"],
        )


@pytest.mark.scenario("S-MASK-PARTIAL")
async def test_mask_partial(uca_pmp_checker_env, ut_check):
    """S-MASK-PARTIAL (FC-REGION-MASK; M-MASK-PARTIAL-MATCH/NOMATCH/CODE23-EQ).

    Stimulus: drive A matching and not matching (A & ~mask)==(B & ~mask),
    including toggling bits covered by mask=1, with cmd 0/1/2; configure the
    hit entry as cfg_a=2 and cfg_a=3 in two stable groups using the same
    partial mask and distinguishable r/w/x/c/atomic.

    Expected: cfg_a=2 and cfg_a=3 both use (A & ~mask)==(B & ~mask); mask=1
    bits are ignored (flipping them does not change the hit); mismatch on a
    compared bit misses; cfg_a=2 and 3 produce identical outputs for identical
    inputs.

    Completion: compare all five outputs for cfg_a=2/3 match, mismatch and
    ignored-bit-flip samples in one stable snapshot each.
    """
    env = uca_pmp_checker_env
    base = 0x10000
    mask = 0xFF

    def _cfg(cfg_a):
        pmp = {
            0: PMPEntry(
                cfg_l=0,
                cfg_a=cfg_a,
                cfg_r=1,
                cfg_w=0,
                cfg_x=1,
                addr=_addr_field(base),
                mask=mask,
            )
        }
        pma = {
            0: PMAEntry(
                cfg_c=0,
                cfg_atomic=1,
                cfg_a=cfg_a,
                cfg_r=1,
                cfg_w=1,
                cfg_x=0,
                addr=_addr_field(base),
                mask=mask,
            )
        }
        return build_config(
            mode=0, debug=0, pmp_overrides=pmp, pma_overrides=pma
        )

    results = {2: [], 3: []}
    for cfg_a in (2, 3):
        config = _cfg(cfg_a)
        for addr, cmd, cell in (
            (0x10000, 0, "M-MASK-PARTIAL-MATCH"),
            (0x100AB, 1, "M-MASK-PARTIAL-MATCH"),
            (0x10100, 2, "M-MASK-PARTIAL-NOMATCH"),
        ):
            ids = [cell]
            if cfg_a == 3:
                ids.append("M-MASK-CODE23-EQ")
            ev = await env.check(
                addr=addr, cmd=cmd, config=config, matrix_ids=ids
            )
            results[cfg_a].append(ev.actual.as_tuple())
    assert results[2] == results[3]


@pytest.mark.scenario("S-MASK-ALLONES")
async def test_mask_allones(uca_pmp_checker_env, ut_check):
    """S-MASK-ALLONES (FC-REGION-MASK; M-MASK-ALLONES).

    Stimulus: drive A at multiple addresses unrelated to B; set one entry to
    cfg_a=2 or 3 with mask=0xFFFF_FFFF_FFFF and distinguishable
    r/w/x/c/atomic, ensuring no earlier index hits.

    Expected: with an all-ones mask (A & ~mask)==(B & ~mask) is always 0==0,
    so the entry hits for every A and the outputs reflect its permissions and
    attributes.

    Completion: compare all five outputs for multiple unrelated A in one
    stable snapshot each against the independent mask model.
    """
    env = uca_pmp_checker_env
    base = 0x10000
    config = build_config(
        mode=0,
        debug=0,
        pmp_overrides={
            0: PMPEntry(
                cfg_l=0,
                cfg_a=2,
                cfg_r=1,
                cfg_w=0,
                cfg_x=1,
                addr=_addr_field(base),
                mask=0xFFFFFFFFFFFF,
            )
        },
        pma_overrides={
            0: PMAEntry(
                cfg_c=1,
                cfg_atomic=0,
                cfg_a=2,
                cfg_r=1,
                cfg_w=1,
                cfg_x=0,
                addr=_addr_field(base),
                mask=0xFFFFFFFFFFFF,
            )
        },
    )
    for addr in (0x0, 0x1234, 0xABCDEF0000, 0x38021000):
        for cmd in (0, 1, 2):
            await env.check(
                addr=addr, cmd=cmd, config=config, matrix_ids=["M-MASK-ALLONES"]
            )


@pytest.mark.scenario("S-MASK-ADDR-LOW")
async def test_mask_addr_low(uca_pmp_checker_env, ut_check):
    """S-MASK-ADDR-LOW (FC-REGION-MASK; M-MASK-ITEM-LOW10/MASK-REQ-LOW12).

    Stimulus: drive A with varying low 12 bits (0x000/0xFFF etc.) and high
    bits; set a cfg_a=2 or 3 entry's addr[9:0] to non-zero (e.g. 10'h3FF) with
    addr[45:10] forming B; set mask low bits to 0 (requires request low 12
    bits zero) and to 1 (ignores request low 12 bits).

    Expected: entry addr[9:0] does not affect B (B low 12 bits are zero), so
    non-zero addr[9:0] does not change matching; with mask low bit 0 the
    request low 12 bits must be zero to hit, so changing A low 12 bits changes
    the hit; with mask low bit 1 request low 12 bits are ignored.

    Completion: compare all five outputs for non-zero item addr[9:0], varying
    request low 12 bits and both mask low settings in one stable snapshot each.
    """
    env = uca_pmp_checker_env
    base = 0x10000
    item_addr = _addr_field(base) | 0x3FF

    def _cfg(mask):
        pmp = {
            0: PMPEntry(
                cfg_l=0,
                cfg_a=2,
                cfg_r=1,
                cfg_w=0,
                cfg_x=1,
                addr=item_addr,
                mask=mask,
            )
        }
        pma = {
            0: PMAEntry(
                cfg_c=1,
                cfg_atomic=0,
                cfg_a=2,
                cfg_r=1,
                cfg_w=1,
                cfg_x=0,
                addr=item_addr,
                mask=mask,
            )
        }
        return build_config(
            mode=0, debug=0, pmp_overrides=pmp, pma_overrides=pma
        )

    cfg_exact = _cfg(0)
    cfg_lowmasked = _cfg(0xFFF)
    await env.check(
        addr=0x10000,
        cmd=0,
        config=cfg_exact,
        matrix_ids=["M-MASK-ITEM-LOW10", "M-MASK-REQ-LOW12"],
    )
    await env.check(
        addr=0x10FFF,
        cmd=1,
        config=cfg_exact,
        matrix_ids=["M-MASK-REQ-LOW12"],
    )
    await env.check(
        addr=0x10001,
        cmd=2,
        config=cfg_exact,
        matrix_ids=["M-MASK-REQ-LOW12"],
    )
    await env.check(
        addr=0x10000,
        cmd=0,
        config=cfg_lowmasked,
        matrix_ids=["M-MASK-ITEM-LOW10", "M-MASK-REQ-LOW12"],
    )
    await env.check(
        addr=0x10FFF,
        cmd=1,
        config=cfg_lowmasked,
        matrix_ids=["M-MASK-REQ-LOW12"],
    )


@pytest.mark.scenario("S-PRIORITY-FIRSTHIT")
async def test_priority_firsthit(uca_pmp_checker_env, ut_check):
    """S-PRIORITY-FIRSTHIT (FC-REGION-PRIORITY; M-PRIORITY-MININDEX).

    Stimulus: drive A onto multiple overlapping same-table candidates with
    cmd 0/1/2; place overlapping hits at indices 0/1 and at 30/31, with the
    first entry restrictive/denying and the later entry permissive.

    Expected: each table independently selects the minimum hit index (0 or
    30); a denied or restricted first entry is not replaced by a later entry;
    outputs depend only on the first entry and the command, with no merging
    from later entries.

    Completion: compare all five outputs for first-denied and first-allowed
    overlapping samples in one stable snapshot each, covering first and last
    entries, against the independent scan model.
    """
    env = uca_pmp_checker_env
    addr = 0x2000
    first_denied_cfg = build_config(
        mode=0,
        debug=0,
        pmp_overrides={
            0: PMPEntry(
                cfg_l=0,
                cfg_a=2,
                cfg_r=0,
                cfg_w=0,
                cfg_x=0,
                addr=_addr_field(addr),
                mask=0,
            ),
            1: PMPEntry(
                cfg_l=0,
                cfg_a=2,
                cfg_r=1,
                cfg_w=1,
                cfg_x=1,
                addr=_addr_field(addr),
                mask=0,
            ),
        },
        pma_overrides={
            0: PMAEntry(
                cfg_c=0,
                cfg_atomic=0,
                cfg_a=2,
                cfg_r=0,
                cfg_w=0,
                cfg_x=0,
                addr=_addr_field(addr),
                mask=0,
            ),
            1: PMAEntry(
                cfg_c=1,
                cfg_atomic=1,
                cfg_a=2,
                cfg_r=1,
                cfg_w=1,
                cfg_x=1,
                addr=_addr_field(addr),
                mask=0,
            ),
        },
    )
    last_addr = 0x3000
    first_allowed_cfg = build_config(
        mode=0,
        debug=0,
        pmp_overrides={
            30: PMPEntry(
                cfg_l=0,
                cfg_a=2,
                cfg_r=1,
                cfg_w=1,
                cfg_x=1,
                addr=_addr_field(last_addr),
                mask=0,
            ),
            31: PMPEntry(
                cfg_l=0,
                cfg_a=2,
                cfg_r=0,
                cfg_w=0,
                cfg_x=0,
                addr=_addr_field(last_addr),
                mask=0,
            ),
        },
        pma_overrides={
            30: PMAEntry(
                cfg_c=1,
                cfg_atomic=1,
                cfg_a=2,
                cfg_r=1,
                cfg_w=1,
                cfg_x=1,
                addr=_addr_field(last_addr),
                mask=0,
            ),
            31: PMAEntry(
                cfg_c=0,
                cfg_atomic=0,
                cfg_a=2,
                cfg_r=0,
                cfg_w=0,
                cfg_x=0,
                addr=_addr_field(last_addr),
                mask=0,
            ),
        },
    )
    last_only_addr = 0x4000
    last_only_cfg = build_config(
        mode=0,
        debug=0,
        pmp_overrides={
            31: PMPEntry(
                cfg_l=0,
                cfg_a=2,
                cfg_r=1,
                cfg_w=0,
                cfg_x=1,
                addr=_addr_field(last_only_addr),
                mask=0,
            )
        },
        pma_overrides={
            31: PMAEntry(
                cfg_c=1,
                cfg_atomic=1,
                cfg_a=2,
                cfg_r=1,
                cfg_w=1,
                cfg_x=0,
                addr=_addr_field(last_only_addr),
                mask=0,
            )
        },
    )
    for cmd in (0, 1, 2):
        await env.check(
            addr=addr,
            cmd=cmd,
            config=first_denied_cfg,
            matrix_ids=["M-PRIORITY-MININDEX"],
        )
        await env.check(
            addr=last_addr,
            cmd=cmd,
            config=first_allowed_cfg,
            matrix_ids=["M-PRIORITY-MININDEX"],
        )
        await env.check(
            addr=last_only_addr,
            cmd=cmd,
            config=last_only_cfg,
            matrix_ids=["M-PRIORITY-MININDEX"],
        )


@pytest.mark.scenario("S-PRIORITY-CROSS")
async def test_priority_cross(uca_pmp_checker_env, ut_check):
    """S-PRIORITY-CROSS (FC-REGION-PRIORITY; M-PRIORITY-CROSS).

    Stimulus: drive A hitting PMP table index i and PMA table index j (i!=j)
    with cmd 0/1/2; configure both tables to hit at A with different
    permissions/attributes, e.g. PMP allows read but not write and PMA allows
    write but not read with c/atomic set.

    Expected: each table independently selects its minimum hit index (possibly
    different indices); R/W/X is the bitwise AND of the two selected entries'
    permissions (no cross-entry merge); C/T come from the selected PMA entry.

    Completion: compare all five outputs for the cross combinations in one
    stable snapshot each against the independent dual-table scan model.
    """
    env = uca_pmp_checker_env
    addr = 0x2000
    cross_configs = (
        build_config(
            mode=0,
            debug=0,
            pmp_overrides={
                0: PMPEntry(
                    cfg_l=0,
                    cfg_a=2,
                    cfg_r=1,
                    cfg_w=1,
                    cfg_x=0,
                    addr=_addr_field(addr),
                    mask=0,
                )
            },
            pma_overrides={
                2: PMAEntry(
                    cfg_c=1,
                    cfg_atomic=1,
                    cfg_a=2,
                    cfg_r=1,
                    cfg_w=0,
                    cfg_x=1,
                    addr=_addr_field(addr),
                    mask=0,
                )
            },
        ),
        build_config(
            mode=0,
            debug=0,
            pmp_overrides={
                1: PMPEntry(
                    cfg_l=0,
                    cfg_a=2,
                    cfg_r=0,
                    cfg_w=1,
                    cfg_x=1,
                    addr=_addr_field(addr),
                    mask=0,
                )
            },
            pma_overrides={
                3: PMAEntry(
                    cfg_c=0,
                    cfg_atomic=1,
                    cfg_a=2,
                    cfg_r=1,
                    cfg_w=1,
                    cfg_x=0,
                    addr=_addr_field(addr),
                    mask=0,
                )
            },
        ),
    )
    for config in cross_configs:
        for cmd in (0, 1, 2):
            await env.check(
                addr=addr,
                cmd=cmd,
                config=config,
                matrix_ids=["M-PRIORITY-CROSS"],
            )


@pytest.mark.scenario("S-PRIORITY-HLOCK")
async def test_priority_hlock(uca_pmp_checker_env, ut_check):
    """S-PRIORITY-HLOCK (FC-REGION-PRIORITY; M-PRIORITY-HLOCK).

    Stimulus: drive A hitting a same-table first entry (cfg_l=1, restricted
    r/w/x) and a later entry (cfg_l=0, wider permissions) with cmd 0/1/2;
    drive mode H=1 and an H=0 control.

    Expected: the first entry is still selected; H=1 bypass applies only to
    the selected first entry (blocked by cfg_l=1) and must not merge bypass
    from the later cfg_l=0 entry; H=0 has no bypass.

    Completion: compare all five outputs for H=0 and H=1 overlapping samples
    in one stable snapshot each against the independent dual-table model.
    """
    env = uca_pmp_checker_env
    addr = 0x2000
    pmp_overrides = {
        0: PMPEntry(
            cfg_l=1,
            cfg_a=2,
            cfg_r=0,
            cfg_w=0,
            cfg_x=0,
            addr=_addr_field(addr),
            mask=0,
        ),
        1: PMPEntry(
            cfg_l=0,
            cfg_a=2,
            cfg_r=1,
            cfg_w=1,
            cfg_x=1,
            addr=_addr_field(addr),
            mask=0,
        ),
    }
    pma_overrides = {
        0: PMAEntry(
            cfg_c=1,
            cfg_atomic=1,
            cfg_a=2,
            cfg_r=1,
            cfg_w=1,
            cfg_x=1,
            addr=_addr_field(addr),
            mask=0,
        )
    }
    for mode in (0, 2):
        config = build_config(
            mode=mode,
            debug=0,
            pmp_overrides=pmp_overrides,
            pma_overrides=pma_overrides,
        )
        for cmd in (0, 1, 2):
            await env.check(
                addr=addr,
                cmd=cmd,
                config=config,
                matrix_ids=["M-PRIORITY-HLOCK"],
            )


@pytest.mark.scenario("S-WINDOW-ENDPOINTS")
async def test_window_endpoints(uca_pmp_checker_env, ut_check):
    """S-WINDOW-ENDPOINTS (FC-WINDOW; M-WINDOW-IN-LOW/IN-HIGH/OUT-BELOW/OUT-ABOVE/DBG1).

    Stimulus: drive A at 0x3801FFFF, 0x38020000, 0x38020FFF and 0x38021000
    with cmd 0/1/2; make both tables full-hit at those addresses with C=T=1
    and distinguishable permissions; drive io_check_env_debug 0 and 1.

    Expected: only when 0x38020000<=A<0x38021000 and debug=0 are both tables
    forced empty (mmio=1, atomic=0, PMP default R/W/X=H, ignoring C=T=1);
    0x3801FFFF and 0x38021000 are not gated; in-window debug=1 restores the
    configuration (mmio=0, atomic=1 and configured permissions).

    Completion: compare all five outputs for the four addresses x two debug
    values (eight groups) in one stable snapshot each against the independent
    gating model.
    """
    env = uca_pmp_checker_env
    pmp_overrides = {
        0: PMPEntry(
            cfg_l=0,
            cfg_a=2,
            cfg_r=1,
            cfg_w=1,
            cfg_x=1,
            addr=0,
            mask=0xFFFFFFFFFFFF,
        )
    }
    pma_overrides = {
        0: PMAEntry(
            cfg_c=1,
            cfg_atomic=1,
            cfg_a=2,
            cfg_r=1,
            cfg_w=1,
            cfg_x=1,
            addr=0,
            mask=0xFFFFFFFFFFFF,
        )
    }
    address_cells = (
        (0x3801FFFF, "M-WINDOW-OUT-BELOW"),
        (0x38020000, "M-WINDOW-IN-LOW"),
        (0x38020FFF, "M-WINDOW-IN-HIGH"),
        (0x38021000, "M-WINDOW-OUT-ABOVE"),
    )
    for addr, cell in address_cells:
        for debug in (0, 1):
            config = build_config(
                mode=0,
                debug=debug,
                pmp_overrides=pmp_overrides,
                pma_overrides=pma_overrides,
            )
            ids = [cell]
            if debug == 1:
                ids.append("M-WINDOW-DBG1")
            for cmd in (0, 1, 2):
                await env.check(
                    addr=addr, cmd=cmd, config=config, matrix_ids=ids
                )


@pytest.mark.scenario("S-WINDOW-HLOCK")
async def test_window_hlock(uca_pmp_checker_env, ut_check):
    """S-WINDOW-HLOCK (FC-WINDOW; M-WINDOW-HLOCK).

    Stimulus: drive A=0x38020000 (inside window) with cmd 0/1/2; configure
    hitting entries in both tables, with PMP cfg_l=0/1 and different r/w/x;
    drive mode H=0/1 and debug=0/1.

    Expected: inside the window with debug=0 both tables are empty and PMP
    R/W/X defaults to H (H=1 allow, H=0 deny) without applying configured
    bypass; with debug=1 the configuration is restored and PMP bypass depends
    on cfg_l and H, and bypass does not change PMA attributes.

    Completion: compare all five outputs for debug 0/1 x H 0/1 x cfg_l 0/1 in
    one stable snapshot each against the independent gating/permission model.
    """
    env = uca_pmp_checker_env
    addr = 0x38020000
    pma_overrides = {
        0: PMAEntry(
            cfg_c=1,
            cfg_atomic=1,
            cfg_a=2,
            cfg_r=1,
            cfg_w=1,
            cfg_x=1,
            addr=0,
            mask=0xFFFFFFFFFFFF,
        )
    }
    for locked in (0, 1):
        for h in (0, 1):
            for debug in (0, 1):
                config = build_config(
                    mode=2 if h else 0,
                    debug=debug,
                    pmp_overrides={
                        0: PMPEntry(
                            cfg_l=locked,
                            cfg_a=2,
                            cfg_r=0,
                            cfg_w=0,
                            cfg_x=0,
                            addr=0,
                            mask=0xFFFFFFFFFFFF,
                        )
                    },
                    pma_overrides=pma_overrides,
                )
                for cmd in (0, 1, 2):
                    await env.check(
                        addr=addr,
                        cmd=cmd,
                        config=config,
                        matrix_ids=["M-WINDOW-HLOCK"],
                    )


@pytest.mark.scenario("S-PMP-BYPASS")
async def test_pmp_bypass(uca_pmp_checker_env, ut_check):
    """S-PMP-BYPASS (FC-PMP-PERM; M-PMP-BYPASS/LOCK/MODE0).

    Stimulus: drive A hitting a PMP entry with cmd 0/1/2/7 to expose R/W/X;
    configure that entry with cfg_l=0/1 and r/w/x combinations; drive
    mode[1:0]=00/01/10/11 (H=0/1, mode[0]=0/1).

    Expected: R_pmp=cfg_r|(H&~l), W_pmp and X_pmp likewise; H=1 with l=0
    bypasses all three permissions to 1; l=1 keeps cfg_r/w/x; flipping
    mode[0] does not change the result; unselected denial bits are always 0.

    Completion: compare all five outputs for the l x r/w/x x mode[1:0] x cmd
    combinations in one stable snapshot each against the independent model.
    """
    env = uca_pmp_checker_env
    addr = 0x2000
    pma_overrides = {
        0: PMAEntry(
            cfg_c=1,
            cfg_atomic=0,
            cfg_a=1,
            cfg_r=1,
            cfg_w=1,
            cfg_x=1,
            addr=_addr_field(0x4000),
        )
    }
    for locked in (0, 1):
        for r, w, x in ((0, 0, 0), (1, 0, 1), (0, 1, 0), (1, 1, 1)):
            configs = {
                mode: build_config(
                    mode=mode,
                    debug=0,
                    pmp_overrides={
                        0: PMPEntry(
                            cfg_l=locked,
                            cfg_a=1,
                            cfg_r=r,
                            cfg_w=w,
                            cfg_x=x,
                            addr=_addr_field(0x4000),
                        )
                    },
                    pma_overrides=pma_overrides,
                )
                for mode in range(4)
            }
            for cmd in (0, 1, 2, 7):
                results = {}
                for mode in range(4):
                    ids = ["M-PMP-BYPASS" if locked == 0 else "M-PMP-LOCK"]
                    ids.append("M-PMP-MODE0")
                    ev = await env.check(
                        addr=addr,
                        cmd=cmd,
                        config=configs[mode],
                        matrix_ids=ids,
                    )
                    results[mode] = ev.actual.as_tuple()
                assert results[0] == results[1]
                assert results[2] == results[3]


@pytest.mark.scenario("S-PMP-MISS")
async def test_pmp_miss(uca_pmp_checker_env, ut_check):
    """S-PMP-MISS (FC-PMP-PERM; M-PMP-MISS).

    Stimulus: drive A missing the PMP table with cmd 0/1/2/7; configure PMA to
    distinguish R/W/X; drive mode[1:0]=00/01/10/11.

    Expected: on a PMP miss R_pmp=W_pmp=X_pmp=H (from mode[1]); mode[0] has
    no effect; PMA hit/miss follows its own rule; the output reflects H ANDed
    with the PMA permissions.

    Completion: compare all five outputs for the four modes and command
    combinations in one stable snapshot each against the independent model.
    """
    env = uca_pmp_checker_env
    addr = 0x2000
    pma_overrides = {
        0: PMAEntry(
            cfg_c=1,
            cfg_atomic=1,
            cfg_a=1,
            cfg_r=1,
            cfg_w=0,
            cfg_x=1,
            addr=_addr_field(0x4000),
        )
    }
    for mode in range(4):
        config = build_config(
            mode=mode, debug=0, pma_overrides=pma_overrides
        )
        for cmd in (0, 1, 2, 7):
            await env.check(
                addr=addr,
                cmd=cmd,
                config=config,
                matrix_ids=["M-PMP-MISS"],
            )


@pytest.mark.scenario("S-PMP-NOTPMA")
async def test_pmp_notpma(uca_pmp_checker_env, ut_check):
    """S-PMP-NOTPMA (FC-PMP-PERM; M-PMP-NOTPMA).

    Stimulus: drive A hitting both PMP (cfg_l=0, r/w/x=0) and PMA (r/w/x=0,
    c/atomic arbitrary) with cmd 0/1/2 and mode H=1; add a control with PMA
    r/w/x=1.

    Expected: H=1 bypass widens the PMP permissions to 1, but final R/W/X is
    still ANDed with PMA, so all-zero PMA permissions give R/W/X=0 (denials
    not bypassed); all-one PMA gives R/W/X=1; mmio/atomic depend only on PMA
    c/atomic and are unaffected by PMP bypass.

    Completion: compare all five outputs for both PMA permission controls in
    one stable snapshot each against the independent dual-table model.
    """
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
    pma_zero = {
        0: PMAEntry(
            cfg_c=1,
            cfg_atomic=1,
            cfg_a=1,
            cfg_r=0,
            cfg_w=0,
            cfg_x=0,
            addr=_addr_field(0x4000),
        )
    }
    pma_all = {
        0: PMAEntry(
            cfg_c=0,
            cfg_atomic=1,
            cfg_a=1,
            cfg_r=1,
            cfg_w=1,
            cfg_x=1,
            addr=_addr_field(0x4000),
        )
    }
    for pma_overrides in (pma_zero, pma_all):
        config = build_config(
            mode=2,
            debug=0,
            pmp_overrides=pmp_overrides,
            pma_overrides=pma_overrides,
        )
        for cmd in (0, 1, 2):
            await env.check(
                addr=addr,
                cmd=cmd,
                config=config,
                matrix_ids=["M-PMP-NOTPMA"],
            )


@pytest.mark.scenario("S-PMA-ATTR-SCAN")
async def test_pma_attr_scan(uca_pmp_checker_env, ut_check):
    """S-PMA-ATTR-SCAN (FC-PMA-ATTR; M-PMA-ATTR-32).

    Stimulus: drive A hitting a fixed PMA entry with cmd 0/1/2 to expose
    R/W/X; scan the selected PMA entry through all 32 r/w/x/c/atomic
    combinations; configure PMP hit with H=1, l=0 or all-allowed so results
    are distinguishable.

    Expected: PMA returns the selected entry's r/w/x/c/atomic; io_resp_mmio=~C,
    io_resp_atomic=T; R/W/X=PMP permissions AND PMA permissions; all five
    outputs match the independent model.

    Completion: compare all five outputs for all 32 PMA attribute combinations
    in one stable snapshot each against the independent dual-table model.
    """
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
        for cmd in (0, 1, 2):
            await env.check(
                addr=addr,
                cmd=cmd,
                config=config,
                matrix_ids=["M-PMA-ATTR-32"],
            )


@pytest.mark.scenario("S-PMA-MISS")
async def test_pma_miss(uca_pmp_checker_env, ut_check):
    """S-PMA-MISS (FC-PMA-ATTR; M-PMA-MISS).

    Stimulus: drive A missing the PMA table with cmd 0..7; configure PMP hit
    or miss and drive mode H=0/1.

    Expected: on a PMA miss pma_r/w/x/c/atomic are all 0, giving mmio=1,
    atomic=0 and R/W/X=0 through the AND; read/write/fetch denials follow the
    command and permissions, and command 3 reports none of those three denials.

    Completion: compare all five outputs for PMP hit/miss, H=0/1 and cmd 0..7
    in one stable snapshot each against the independent dual-table model.
    """
    env = uca_pmp_checker_env
    addr = 0x2000
    pmp_hit = {
        0: PMPEntry(
            cfg_l=0,
            cfg_a=1,
            cfg_r=1,
            cfg_w=1,
            cfg_x=1,
            addr=_addr_field(0x4000),
        )
    }
    for has_pmp_hit in (True, False):
        for h in (0, 1):
            mode = 2 if h else 0
            config = build_config(
                mode=mode,
                debug=0,
                pmp_overrides=pmp_hit if has_pmp_hit else {},
            )
            for cmd in range(8):
                await env.check(
                    addr=addr,
                    cmd=cmd,
                    config=config,
                    matrix_ids=["M-PMA-MISS"],
                )


@pytest.mark.scenario("S-PMA-AND-CROSS")
async def test_pma_and_cross(uca_pmp_checker_env, ut_check):
    """S-PMA-AND-CROSS (FC-PMA-ATTR; M-PMA-AND).

    Stimulus: drive A; configure the four PMP hit/miss x PMA hit/miss crosses
    with different r/w/x and c/atomic; drive cmd 0/1/2.

    Expected: R=R_pmp&pma_r, W=W_pmp&pma_w, X=X_pmp&pma_x bitwise AND;
    C=pma_c and T=pma_atomic from PMA only; the four crosses match the
    independent model with no cross-entry merging.

    Completion: compare all five outputs for the four hit crosses in one
    stable snapshot each against the independent dual-table model.
    """
    env = uca_pmp_checker_env
    addr = 0x2000
    for pmp_hit in (True, False):
        for pma_hit in (True, False):
            pmp_overrides = {}
            if pmp_hit:
                pmp_overrides[0] = PMPEntry(
                    cfg_l=0,
                    cfg_a=1,
                    cfg_r=1,
                    cfg_w=0,
                    cfg_x=1,
                    addr=_addr_field(0x4000),
                )
            pma_overrides = {}
            if pma_hit:
                pma_overrides[0] = PMAEntry(
                    cfg_c=1,
                    cfg_atomic=1,
                    cfg_a=1,
                    cfg_r=1,
                    cfg_w=1,
                    cfg_x=0,
                    addr=_addr_field(0x4000),
                )
            config = build_config(
                mode=0,
                debug=0,
                pmp_overrides=pmp_overrides,
                pma_overrides=pma_overrides,
            )
            for cmd in (0, 1, 2):
                await env.check(
                    addr=addr,
                    cmd=cmd,
                    config=config,
                    matrix_ids=["M-PMA-AND"],
                )


@pytest.mark.scenario("S-PMA-ATTR-PERSIST")
async def test_pma_attr_persist(uca_pmp_checker_env, ut_check):
    """S-PMA-ATTR-PERSIST (FC-PMA-ATTR; M-PMA-ATTR-PERSIST).

    Stimulus: drive A hitting a PMA entry with c=0/1 and atomic=0/1 each;
    drive cmd 0..7 and construct denied cases such as cmd=0 with R=0 and cmd=4
    with T=0; keep PMP/PMA configuration stable and binary.

    Expected: io_resp_mmio=~C and io_resp_atomic=T persist under all commands
    regardless of ld/st/instr denial bits; even a denied access keeps
    mmio/atomic rather than clearing them.

    Completion: compare all five outputs for denied and allowed samples in one
    stable snapshot each against the independent dual-table model.
    """
    env = uca_pmp_checker_env
    addr = 0x2000
    for c in (0, 1):
        for t in (0, 1):
            denied_cfg = build_config(
                mode=0,
                debug=0,
                pmp_overrides={
                    0: PMPEntry(
                        cfg_l=0,
                        cfg_a=1,
                        cfg_r=0,
                        cfg_w=0,
                        cfg_x=0,
                        addr=_addr_field(0x4000),
                    )
                },
                pma_overrides={
                    0: PMAEntry(
                        cfg_c=c,
                        cfg_atomic=t,
                        cfg_a=1,
                        cfg_r=1,
                        cfg_w=1,
                        cfg_x=1,
                        addr=_addr_field(0x4000),
                    )
                },
            )
            allowed_cfg = build_config(
                mode=0,
                debug=0,
                pmp_overrides={
                    0: PMPEntry(
                        cfg_l=0,
                        cfg_a=1,
                        cfg_r=1,
                        cfg_w=1,
                        cfg_x=1,
                        addr=_addr_field(0x4000),
                    )
                },
                pma_overrides={
                    0: PMAEntry(
                        cfg_c=c,
                        cfg_atomic=t,
                        cfg_a=1,
                        cfg_r=1,
                        cfg_w=1,
                        cfg_x=1,
                        addr=_addr_field(0x4000),
                    )
                },
            )
            for cmd in range(8):
                await env.check(
                    addr=addr,
                    cmd=cmd,
                    config=denied_cfg,
                    matrix_ids=["M-PMA-ATTR-PERSIST"],
                )
            for cmd in (0, 1, 2, 4, 5, 7):
                await env.check(
                    addr=addr,
                    cmd=cmd,
                    config=allowed_cfg,
                    matrix_ids=["M-PMA-ATTR-PERSIST"],
                )


@pytest.mark.scenario("S-CMD-TRUTH-TABLE")
async def test_cmd_truth_table(uca_pmp_checker_env, ut_check):
    """S-CMD-TRUTH-TABLE (FC-CMD-DECODE; M-CMD-LD/ST/INSTR/UNSELECTED).

    Stimulus: drive A and cmd 0..7; construct all 32 R/W/X/C/T values via
    PMP/PMA configuration and mode; for each cmd 0..7 form 256 stable input
    groups; stable binary combinational inputs.

    Expected: per P-RESP truth table: 0:(~R,0,0), 1:(0,~W,0), 2/6:(0,0,~X),
    3:(0,0,0), 4:(~R|~T,0,0), 5:(0,~W|~T,0), 7:(~R,0,~X); unselected denial
    bits always 0; io_resp_mmio=~C and io_resp_atomic=T in the same snapshot.

    Completion: compare all five outputs for all 32x8=256 input groups in one
    stable snapshot each against the independent truth-table model
    (exhaustive, not sampled).
    """
    env = uca_pmp_checker_env
    addr = 0x2000
    for value in range(32):
        r = value & 1
        w = (value >> 1) & 1
        x = (value >> 2) & 1
        c = (value >> 3) & 1
        t = (value >> 4) & 1
        config = build_config(
            mode=2,
            debug=0,
            pmp_overrides={
                0: PMPEntry(
                    cfg_l=0,
                    cfg_a=1,
                    cfg_r=0,
                    cfg_w=0,
                    cfg_x=0,
                    addr=_addr_field(0x4000),
                )
            },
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
            if cmd in (0, 4):
                ids = ["M-CMD-LD", "M-CMD-UNSELECTED"]
            elif cmd in (1, 5):
                ids = ["M-CMD-ST", "M-CMD-UNSELECTED"]
            elif cmd in (2, 6):
                ids = ["M-CMD-INSTR", "M-CMD-UNSELECTED"]
            elif cmd == 3:
                ids = ["M-CMD-UNSELECTED"]
            else:
                ids = ["M-CMD-LD", "M-CMD-INSTR", "M-CMD-UNSELECTED"]
            await env.check(
                addr=addr, cmd=cmd, config=config, matrix_ids=ids
            )


@pytest.mark.scenario("S-CMD-CMD3")
async def test_cmd_cmd3(uca_pmp_checker_env, ut_check):
    """S-CMD-CMD3 (FC-CMD-DECODE; M-CMD-CMD3).

    Stimulus: drive io_req_bits_cmd=3 and address A; configure both tables
    empty (R/W/X/C/T=0) and also both tables hitting with arbitrary
    permissions/attributes; stable binary combinational inputs.

    Expected: for cmd 3 io_resp_ld=io_resp_st=io_resp_instr=0 even with both
    tables empty or R/W/X/T=0; io_resp_mmio=~C and io_resp_atomic=T still
    follow the attributes.

    Completion: compare all five outputs for the empty and hitting
    configurations in one stable snapshot each against the independent model.
    """
    env = uca_pmp_checker_env
    addr = 0x2000
    empty_cfg = build_config(mode=0, debug=0)
    await env.check(
        addr=0, cmd=3, config=empty_cfg, matrix_ids=["M-CMD-CMD3"]
    )
    hit_cfg_a = build_config(
        mode=0,
        debug=0,
        pmp_overrides={
            0: PMPEntry(
                cfg_l=0,
                cfg_a=1,
                cfg_r=0,
                cfg_w=0,
                cfg_x=0,
                addr=_addr_field(0x4000),
            )
        },
        pma_overrides={
            0: PMAEntry(
                cfg_c=0,
                cfg_atomic=1,
                cfg_a=1,
                cfg_r=0,
                cfg_w=0,
                cfg_x=0,
                addr=_addr_field(0x4000),
            )
        },
    )
    await env.check(
        addr=addr, cmd=3, config=hit_cfg_a, matrix_ids=["M-CMD-CMD3"]
    )
    hit_cfg_b = build_config(
        mode=2,
        debug=0,
        pmp_overrides={
            0: PMPEntry(
                cfg_l=0,
                cfg_a=1,
                cfg_r=0,
                cfg_w=0,
                cfg_x=0,
                addr=_addr_field(0x4000),
            )
        },
        pma_overrides={
            0: PMAEntry(
                cfg_c=1,
                cfg_atomic=0,
                cfg_a=1,
                cfg_r=0,
                cfg_w=0,
                cfg_x=0,
                addr=_addr_field(0x4000),
            )
        },
    )
    await env.check(
        addr=addr, cmd=3, config=hit_cfg_b, matrix_ids=["M-CMD-CMD3"]
    )


@pytest.mark.scenario("S-CMD-ATOMIC")
async def test_cmd_atomic(uca_pmp_checker_env, ut_check):
    """S-CMD-ATOMIC (FC-CMD-DECODE; M-CMD-NORMAL-T0/ATOMIC-T/7-DUAL).

    Stimulus: drive A and cmd 0/1/2/4/5/6/7; construct T=0 and T=1 with
    distinguishable R/W/X; stable binary combinational inputs.

    Expected: cmd4 ld=~R|~T (T=0 denies ld even when R=1); cmd5 st=~W|~T;
    normal commands 0/1/2/6/7 are not additionally denied by T=0; cmd7 reports
    both ld and instr denials when R=0 and X=0; unselected bits always 0.

    Completion: compare all five outputs for T=0/1 x distinguishable R/W/X and
    the listed commands in one stable snapshot each against the independent
    truth-table model.
    """
    env = uca_pmp_checker_env
    addr = 0x2000
    for t in (0, 1):
        for r, w, x in ((1, 1, 1), (0, 1, 0), (1, 0, 1), (0, 0, 0)):
            config = build_config(
                mode=2,
                debug=0,
                pmp_overrides={
                    0: PMPEntry(
                        cfg_l=0,
                        cfg_a=1,
                        cfg_r=0,
                        cfg_w=0,
                        cfg_x=0,
                        addr=_addr_field(0x4000),
                    )
                },
                pma_overrides={
                    0: PMAEntry(
                        cfg_c=0,
                        cfg_atomic=t,
                        cfg_a=1,
                        cfg_r=r,
                        cfg_w=w,
                        cfg_x=x,
                        addr=_addr_field(0x4000),
                    )
                },
            )
            for cmd in (0, 1, 2, 4, 5, 6, 7):
                ids = []
                if t == 0 and cmd in (0, 1, 2, 6, 7):
                    ids.append("M-CMD-NORMAL-T0")
                if cmd in (4, 5):
                    ids.append("M-CMD-ATOMIC-T")
                if cmd == 7:
                    ids.append("M-CMD-7-DUAL")
                await env.check(
                    addr=addr, cmd=cmd, config=config, matrix_ids=ids
                )


@pytest.mark.scenario("S-COMB-STATELESS")
async def test_comb_single_input_changes_and_repeat(uca_pmp_checker_env, ut_check):
    """S-COMB-STATELESS (FC-COMBINATIONAL; M-COMB-RECOMPUTE/NOHISTORY/REPEAT).

    Stimulus: drive a sequence of stable binary input groups where consecutive
    groups change only one input category at a time (address, command, mode,
    debug, one table entry) and also repeat identical groups back to back.
    The address moves into the debug window so the debug and lock changes are
    observable in the response.

    Expected: every group's five response bits follow the independent
    combinational model for the current input only; repeated groups return the
    same response; no earlier denial or attribute is inherited.

    Completion: compare all five outputs in one stable snapshot for each group
    against the independent model and verify repeated groups are identical.
    """

    env = uca_pmp_checker_env
    def _config(*, mode, debug, pmp_l):
        return build_config(
            mode=mode,
            debug=debug,
            pmp_overrides={
                0: PMPEntry(
                    cfg_l=pmp_l,
                    cfg_a=2,
                    cfg_r=1,
                    cfg_w=0,
                    cfg_x=1,
                    addr=0,
                    mask=0xFFFFFFFFFFFF,
                )
            },
            pma_overrides={
                0: PMAEntry(
                    cfg_c=1,
                    cfg_atomic=1,
                    cfg_a=2,
                    cfg_r=1,
                    cfg_w=1,
                    cfg_x=0,
                    addr=0,
                    mask=0xFFFFFFFFFFFF,
                )
            },
        )

    outside = 0x2000
    inside = 0x38020000

    first = await env.check(
        addr=outside,
        cmd=0,
        config=_config(mode=0, debug=0, pmp_l=0),
        matrix_ids=["M-COMB-RECOMPUTE"],
    )
    assert first.actual.as_tuple() == (0, 0, 0, 0, 1)

    repeated = await env.check(
        addr=outside,
        cmd=0,
        config=_config(mode=0, debug=0, pmp_l=0),
        matrix_ids=["M-COMB-REPEAT"],
    )
    assert repeated.actual.as_tuple() == first.actual.as_tuple()

    await env.check(
        addr=outside + 1,
        cmd=0,
        config=_config(mode=0, debug=0, pmp_l=0),
        matrix_ids=["M-COMB-RECOMPUTE", "M-COMB-NOHISTORY"],
    )

    await env.check(
        addr=outside + 1,
        cmd=1,
        config=_config(mode=0, debug=0, pmp_l=0),
        matrix_ids=["M-COMB-RECOMPUTE", "M-COMB-NOHISTORY"],
    )

    mode_changed = await env.check(
        addr=outside + 1,
        cmd=1,
        config=_config(mode=2, debug=0, pmp_l=0),
        matrix_ids=["M-COMB-RECOMPUTE", "M-COMB-NOHISTORY"],
    )
    assert mode_changed.actual.as_tuple() == (0, 0, 0, 0, 1)

    gated = await env.check(
        addr=inside,
        cmd=1,
        config=_config(mode=2, debug=0, pmp_l=0),
        matrix_ids=["M-COMB-RECOMPUTE", "M-COMB-NOHISTORY"],
    )
    assert gated.actual.as_tuple() == (0, 1, 0, 1, 0)

    debug_changed = await env.check(
        addr=inside,
        cmd=1,
        config=_config(mode=2, debug=1, pmp_l=0),
        matrix_ids=["M-COMB-RECOMPUTE", "M-COMB-NOHISTORY"],
    )
    assert debug_changed.actual.as_tuple() == (0, 0, 0, 0, 1)

    entry_changed = await env.check(
        addr=inside,
        cmd=1,
        config=_config(mode=2, debug=1, pmp_l=1),
        matrix_ids=["M-COMB-RECOMPUTE", "M-COMB-NOHISTORY"],
    )
    assert entry_changed.actual.as_tuple() == (0, 1, 0, 0, 1)

    repeated_entry = await env.check(
        addr=inside,
        cmd=1,
        config=_config(mode=2, debug=1, pmp_l=1),
        matrix_ids=["M-COMB-REPEAT"],
    )
    assert repeated_entry.actual.as_tuple() == entry_changed.actual.as_tuple()

    await env.check(
        addr=inside,
        cmd=2,
        config=_config(mode=2, debug=1, pmp_l=1),
        matrix_ids=["M-COMB-RECOMPUTE", "M-COMB-NOHISTORY"],
    )

    await env.check(
        addr=inside + 1,
        cmd=2,
        config=_config(mode=2, debug=1, pmp_l=1),
        matrix_ids=["M-COMB-RECOMPUTE", "M-COMB-NOHISTORY"],
    )


@pytest.mark.scenario("S-PRIORITY-FIRSTHIT")
async def test_high_index_addr_toggle_coverage(uca_pmp_checker_env, ut_check):
    """Legal high-index selection checks that toggle entry address bits.

    Stimulus: in one DUT session drive stable groups with PMP index 29 and PMA
    index 19 enabled as cfg_a=2 exact-match mask entries.  The first groups set
    both entry address fields to _addr_field(0xC0000000000), exercising entry
    address bits 40/41, and the request uses the same 48-bit address; the later
    groups set both entry addresses and the request to zero.  All other entries
    stay disabled, mode=0, debug=0.

    Expected: the independent linear-scan model (P-MATCH/P-RESP) selects index
    29 in PMP and index 19 in PMA for every group; with PMP r/w/x=1/0/1 and PMA
    r/w/x/c/atomic=1/1/0/1/1 the five response bits are checked for cmd 0/1/2
    on both groups.

    Completion: compare all five outputs in one stable snapshot for every group
    and command against the independent model.
    """
    env = uca_pmp_checker_env
    match_base = 0xC0000000000
    for base, cmd in (
        (match_base, 0),
        (match_base, 1),
        (match_base, 2),
        (0, 0),
        (0, 1),
        (0, 2),
    ):
        field = _addr_field(base)
        config = build_config(
            mode=0,
            debug=0,
            pmp_overrides={
                29: PMPEntry(
                    cfg_l=0,
                    cfg_a=2,
                    cfg_r=1,
                    cfg_w=0,
                    cfg_x=1,
                    addr=field,
                    mask=0,
                )
            },
            pma_overrides={
                19: PMAEntry(
                    cfg_c=1,
                    cfg_atomic=1,
                    cfg_a=2,
                    cfg_r=1,
                    cfg_w=1,
                    cfg_x=0,
                    addr=field,
                    mask=0,
                )
            },
        )
        await env.check(
            addr=base,
            cmd=cmd,
            config=config,
            matrix_ids=["M-PRIORITY-MININDEX"],
        )
