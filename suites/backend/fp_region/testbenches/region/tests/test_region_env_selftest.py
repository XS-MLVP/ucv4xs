"""Paired positive/negative self-checks for the FltRegionModule test env.

Each selftest fixes one legal observation and derives single-field negative
controls from the same snapshot. The controls must fail at the target
comparison (ut_check matrix id), while the selftest itself passes.
"""
from __future__ import annotations

import copy

import pytest
from toffee import Bin, CoverGroupDef, CoverPointDef

from suites.backend.fp_region.testbenches.region.checker import (
    change_pdest,
    check_expected_records,
    check_writebacks,
    expected_wb,
    flip_data_bit,
    normalize_writebacks,
)
from suites.backend.fp_region.testbenches.region.transactions import FMT_F32, FU_FALU, Uop, make_opcode


AUX_GROUP = CoverGroupDef(
    "env_selftest_aux",
    (
        CoverPointDef(
            "observed_ok",
            {"good": Bin.values(1), "bad": Bin.values(0)},
            description="Auxiliary selftest group; capture=False so not part of DUT coverage",
        ),
    ),
)


async def _dispatch_fadd(env):
    await env.preload_reg(1, 0xFFFFFFFF3F800000, port=6)  # 1.0f32
    await env.preload_reg(2, 0xFFFFFFFF40000000, port=7)  # 2.0f32
    env.events.clear()
    uop = Uop(
        fuType=FU_FALU,
        opcode=make_opcode(0, FMT_F32),
        psrc_0=1,
        psrc_1=2,
        pdest=10,
        rob_value=20,
        latency=1,
    )
    await env.dispatch_uop(0, 0, uop)
    for _ in range(20):
        if any(e.kind == "fpWbNext" and e.rob_value == 20 for e in env.events):
            break
        await env.cycles(1)
    return env.events


@pytest.mark.asyncio
@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_sampling_positive_and_negative(region__env, ut_check):
    """One real FADD snapshot matches the independent value; a single-bit or
    identity mutation must fail at the same matrix comparison point."""
    env = region__env
    events = await _dispatch_fadd(env)
    records = normalize_writebacks(events)
    assert len(records) == 1, f"expected one writeback, got {records}"

    expected = [expected_wb(pdest=10, data=0xFFFFFFFF40400000, rob_value=20)]
    check_writebacks(ut_check, "M-FALU-FADD", expected, events)

    wrong_value = flip_data_bit(expected, bit=0)
    with pytest.raises(Exception) as exc:
        check_writebacks(ut_check, "M-FALU-FADD", wrong_value, events)
    assert "M-FALU-FADD" in str(exc.value)

    wrong_identity = change_pdest(expected, pdest=11)
    with pytest.raises(Exception) as exc:
        check_writebacks(ut_check, "M-FALU-FADD", wrong_identity, events)
    assert "M-FALU-FADD" in str(exc.value)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_completion_obligation_positive_and_negative(ut_check):
    """Completion checks reject missing, duplicated and swapped obligations
    even when the observed total record count is kept unchanged."""
    expected = [
        expected_wb(pdest=1, data=0x100, rob_value=7),
        expected_wb(pdest=2, data=0x200, rob_value=8),
    ]
    positive = copy.deepcopy(expected)
    check_expected_records(ut_check, "M-DEP-ISSUE", expected, positive)

    missing = expected[:1]
    with pytest.raises(Exception) as exc:
        check_expected_records(ut_check, "M-DEP-ISSUE", expected, missing)
    assert "M-DEP-ISSUE" in str(exc.value)

    duplicated = [expected[0], expected[0]]
    with pytest.raises(Exception) as exc:
        check_expected_records(ut_check, "M-DEP-ISSUE", expected, duplicated)
    assert "M-DEP-ISSUE" in str(exc.value)

    swapped = [dict(expected[0], rob_value=8), dict(expected[1], rob_value=7)]
    with pytest.raises(Exception) as exc:
        check_expected_records(ut_check, "M-DEP-ISSUE", expected, swapped)
    assert "M-DEP-ISSUE" in str(exc.value)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_aux_coverage_sampling_hits_and_misses():
    """Coverage sampling records exactly the observed bin, isolated from DUT
    coverage because the auxiliary group is instantiated capture=False."""
    group = AUX_GROUP.instantiate("env_selftest_aux.instance", capture=False)
    initial = group.report()["points"][0]["counts"]
    assert initial == {"good": 0, "bad": 0}

    group.sample({"observed_ok": 1})
    after_good = group.report()["points"][0]["counts"]
    assert after_good == {"good": 1, "bad": 0}

    group.sample({"observed_ok": 0})
    after_bad = group.report()["points"][0]["counts"]
    assert after_bad == {"good": 1, "bad": 1}
