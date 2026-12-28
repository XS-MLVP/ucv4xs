"""Controlled positive/negative checks for the Region coverage and checker paths."""

from dataclasses import replace

import pytest
from toffee import ScoreboardMismatch

from suites.backend.int_region.testbenches.region.checker import (
    check_fixed_mismatch,
    check_fixed_same,
    check_vsetivli,
    check_vsetivli_vtype_fields,
)
from suites.backend.int_region.testbenches.region.coverage import make_vset_coverage
from suites.backend.int_region.testbenches.region.env import RegionEnv
from suites.backend.int_region.testbenches.region.model import VType, expected_fixed_vlmax, expected_vsetivli
from suites.backend.int_region.testbenches.region.transactions import AcceptedVSet, VSetRequest, VSetResponse


def _legal_response(cycle=1):
    return VSetResponse(
        cycle=cycle,
        vtype_valid=1,
        vtype_illegal=0,
        vtype_vma=0,
        vtype_vta=0,
        vtype_vsew=0,
        vtype_vlmul=0,
        exu_valid=1,
        pdest=0x21,
        pdest_vl=1,
        to_int_rf_valid=1,
        to_vl_rf_valid=1,
        to_vl_rf_bits=1,
    )


def _idle_outputs():
    return {
        "dispatch_ready": 0,
        "vtype_valid": 0,
        "vtype_illegal": 0,
        "vtype_vma": 0,
        "vtype_vta": 0,
        "vtype_vsew": 0,
        "vtype_vlmul": 0,
        "exu_valid": 0,
        "pdest": 0,
        "pdest_vl": 0,
        "to_int_rf_valid": 0,
        "to_vl_rf_valid": 0,
        "to_vl_rf_bits": 0,
    }


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_checker_accepts_independent_legal_sample(region_check):
    ut_check = region_check
    request = VSetRequest(uid=1, kind="vsetivli", vsew=0, avl=1)
    expected = expected_vsetivli(request)
    coverage = make_vset_coverage("selftest.legal", capture=False)
    sample = check_vsetivli(request, expected, _legal_response(), ut_check, coverage)
    assert sample is None
    report = coverage.report()
    points = {point["name"]: point for point in report["points"]}
    assert points["vtype_case"]["counts"]["e8_m1"] == 1
    assert points["vl_case"]["counts"]["avl_le_vlmax"] == 1


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_coverage_counts_reached_case_despite_output_failure(region_check):
    ut_check = region_check
    request = VSetRequest(uid=8, kind="vsetivli", vsew=0, avl=1)
    expected = expected_vsetivli(request)
    coverage = make_vset_coverage("selftest.reach", capture=False)
    broken = replace(_legal_response(), vtype_valid=0)
    with pytest.raises(ScoreboardMismatch, match="M-VSET-VTYPE-FIELDS"):
        check_vsetivli_vtype_fields(request, expected, broken, ut_check, coverage)
    report = coverage.report()
    points = {point["name"]: point for point in report["points"]}
    assert points["vtype_case"]["counts"]["e8_m1"] == 1
    assert points["vtype_observation"]["counts"]["invalid_low"] == 1


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_checker_rejects_single_vl_error(region_check):
    ut_check = region_check
    request = VSetRequest(uid=2, kind="vsetivli", vsew=0, avl=1)
    expected = expected_vsetivli(request)
    coverage = make_vset_coverage("selftest.vl-error", capture=False)
    broken = replace(_legal_response(), to_vl_rf_bits=0)
    with pytest.raises(ScoreboardMismatch, match="M-VSET-VL-AVL"):
        check_vsetivli(request, expected, broken, ut_check, coverage)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_fixed_mismatch_rejects_legal_acceptance(region_check):
    ut_check = region_check
    request = VSetRequest(uid=3, kind="vsetvl_x0_x0", vsew=0, rd_is_zero=True)
    expected = expected_fixed_vlmax(
        request, old_vtype=VType(vsew=1, vlmul=0), old_vl=1
    )
    coverage = make_vset_coverage("selftest.mismatch-error", capture=False)
    accepted_legally = replace(
        _legal_response(),
        vtype_valid=1,
        vtype_illegal=0,
        vtype_vsew=0,
        pdest=0,
        to_int_rf_valid=0,
    )
    with pytest.raises(ScoreboardMismatch, match="M-VSET-FIXED-MISMATCH"):
        check_fixed_mismatch(
            request,
            expected,
            old_vl=1,
            response=accepted_legally,
            ut_check=ut_check,
            coverage=coverage,
        )


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_fixed_same_rejects_changed_vtype(region_check):
    ut_check = region_check
    request = VSetRequest(uid=4, kind="vsetvl_x0_x0", vsew=1, rd_is_zero=True)
    expected = expected_fixed_vlmax(
        request, old_vtype=VType(vsew=1, vlmul=0), old_vl=1
    )
    coverage = make_vset_coverage("selftest.same-error", capture=False)
    rejected = replace(
        _legal_response(),
        vtype_valid=1,
        vtype_illegal=1,
        vtype_vsew=0,
        pdest=0,
        to_int_rf_valid=0,
        to_vl_rf_bits=0,
    )
    with pytest.raises(ScoreboardMismatch, match="M-VSET-FIXED-SAME"):
        check_fixed_same(request, expected, rejected, ut_check, coverage)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_finish_accepts_quiet_tail_and_rejects_extra_response():
    silent = object.__new__(RegionEnv)
    silent.cycle = 0
    silent.accepted = AcceptedVSet(
        request=VSetRequest(uid=5, kind="vsetivli", vsew=0, avl=1), cycle=1
    )
    silent._pending_response = None

    async def tick():
        silent.cycle += 1

    silent.tick = tick
    silent._output_ints = _idle_outputs
    await silent.finish(observe_cycles=2)
    assert silent.accepted is None

    duplicate = object.__new__(RegionEnv)
    duplicate.cycle = 0
    duplicate.accepted = AcceptedVSet(
        request=VSetRequest(uid=6, kind="vsetivli", vsew=0, avl=1), cycle=1
    )
    duplicate._pending_response = None

    async def duplicate_tick():
        duplicate.cycle += 1

    duplicate.tick = duplicate_tick
    outputs = iter(
        [
            _idle_outputs(),
            {
                **_idle_outputs(),
                "exu_valid": 1,
                "to_vl_rf_valid": 1,
                "to_vl_rf_bits": 1,
            },
        ]
    )
    duplicate._output_ints = lambda: next(outputs)
    with pytest.raises(AssertionError, match="unexpected extra VSet response"):
        await duplicate.finish(observe_cycles=2)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_receive_requires_a_bounded_response():
    environment = object.__new__(RegionEnv)
    environment.cycle = 0
    environment.accepted = AcceptedVSet(
        request=VSetRequest(uid=7, kind="vsetivli", vsew=0, avl=1), cycle=1
    )
    environment._pending_response = None

    async def tick():
        environment.cycle += 1

    environment.tick = tick
    environment._output_ints = _idle_outputs
    with pytest.raises(TimeoutError, match="no VSet response within 2 cycles"):
        await environment.receive(timeout_cycles=2)
