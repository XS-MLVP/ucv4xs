"""Environment self-checks with paired positive and negative controls.

These tests verify the sampling, comparison, width, coverage and cleanup paths of
the PTWFilterEntry_1 test environment. They are marked selftest/envcheck and do
not count as DUT functional verification.
"""

import pytest
from toffee import Scoreboard, ScoreboardMismatch

from suites.memblock.mmu.testbenches.ptwfilter_entry.coverage import build_coverage
from suites.memblock.mmu.testbenches.ptwfilter_entry.env.ucagent import (
    SPEC_WIDTHS,
    PTWFilterEntryEnv,
    ingress_fields,
)


def _projection(obs):
    issue_valid = obs.output_int("io_ptw_req_0_valid")
    return {
        "ticket0_id": obs.output_int("io_hint_req_0_id"),
        "ticket0_full": obs.output_int("io_hint_req_0_full"),
        "issue_valid": issue_valid,
        "issue_vpn": obs.output_int("io_ptw_req_0_bits_vpn") if issue_valid else None,
        "issue_s2xlate": obs.output_int("io_ptw_req_0_bits_s2xlate") if issue_valid else None,
        "refill": obs.output_int("io_refill"),
        "hint_resp_valid": obs.output_int("io_hint_resp_valid"),
        "fast_hint_valid": obs.output_int("io_fastHint_valid"),
    }


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_sampling_controls(uca_ptwfilter_entry_env):
    env = uca_ptwfilter_entry_env
    reset_obs = await env.step({"reset": 1})
    assert reset_obs.input_int("reset") == 1
    assert reset_obs.output_int("io_ptw_req_0_valid") == 0
    assert reset_obs.output_int("io_fastHint_valid") == 0
    assert reset_obs.output_int("io_refill") == 0
    assert reset_obs.output_int("io_hint_resp_valid") == 0

    release_obs = await env.step({})
    assert release_obs.input_int("reset") == 0
    assert release_obs.output_int("io_ptw_req_0_valid") == 0

    first = await env.step(ingress_fields(0, vpn=0xA0, s2xlate=1, get_gpa=1))
    assert first.input_int("io_tlb_req_0_valid") == 1
    assert first.input_int("io_tlb_req_0_bits_vpn") == 0xA0
    assert first.input_int("io_tlb_req_0_bits_s2xlate") == 1
    assert first.input_int("io_tlb_req_0_bits_getGpa") == 1
    assert first.input_int("io_tlb_req_0_bits_fromHwPrefetch") == 0

    expected_first = {
        "ticket0_id": 0,
        "ticket0_full": 0,
        "issue_valid": 0,
        "issue_vpn": None,
        "issue_s2xlate": None,
        "refill": 0,
        "hint_resp_valid": 0,
        "fast_hint_valid": 0,
    }
    actual_first = _projection(first)
    env.check("M-ALLOC-BASIC-01", expected=expected_first, actual=actual_first)

    wrong_id = dict(actual_first)
    wrong_id["ticket0_id"] = 1
    with pytest.raises(ScoreboardMismatch, match="M-ALLOC-BASIC-01"):
        env.check("M-ALLOC-BASIC-01", expected=expected_first, actual=wrong_id)

    second = await env.step(ingress_fields(0, vpn=0xA1))
    assert first.output_int("io_ptw_req_0_valid") == 0
    assert first.output_int("io_hint_req_0_id") == 0
    assert first.input_int("io_tlb_req_0_bits_vpn") == 0xA0

    expected_second = {
        "ticket0_id": 1,
        "ticket0_full": 0,
        "issue_valid": 1,
        "issue_vpn": 0xA0,
        "issue_s2xlate": 1,
        "refill": 0,
        "hint_resp_valid": 0,
        "fast_hint_valid": 0,
    }
    actual_second = _projection(second)
    env.check("M-SEND-BASIC-02", expected=expected_second, actual=actual_second)

    wrong_payload = dict(actual_second)
    wrong_payload["issue_vpn"] = 0xA1
    with pytest.raises(ScoreboardMismatch, match="M-SEND-BASIC-02"):
        env.check("M-SEND-BASIC-02", expected=expected_second, actual=wrong_payload)

    wrong_timing = dict(actual_second)
    wrong_timing["issue_valid"] = 0
    wrong_timing["issue_vpn"] = None
    wrong_timing["issue_s2xlate"] = None
    with pytest.raises(ScoreboardMismatch, match="M-SEND-BASIC-02"):
        env.check("M-SEND-BASIC-02", expected=expected_second, actual=wrong_timing)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_comparison_records_controls(ut_check):
    expected = [("slot0", 0xA0, 2), ("slot1", 0xA1, 4)]
    actual = [("slot0", 0xA0, 2), ("slot1", 0xA1, 4)]
    ut_check("M-SEND-BASIC-04", expected=expected, actual=actual)

    swapped = [("slot0", 0xA1, 2), ("slot1", 0xA0, 4)]
    with pytest.raises(ScoreboardMismatch, match="M-SEND-BASIC-04"):
        ut_check("M-SEND-BASIC-04", expected=expected, actual=swapped)

    shifted = [("slot0", 0xA0, 3), ("slot1", 0xA1, 5)]
    with pytest.raises(ScoreboardMismatch, match="M-SEND-BASIC-04"):
        ut_check("M-SEND-BASIC-04", expected=expected, actual=shifted)

    duplicated = [("slot0", 0xA0, 2), ("slot0", 0xA0, 2)]
    with pytest.raises(ScoreboardMismatch, match="M-SEND-BASIC-04"):
        ut_check("M-SEND-BASIC-04", expected=expected, actual=duplicated)

    missing = [("slot0", 0xA0, 2)]
    with pytest.raises(ScoreboardMismatch, match="M-SEND-BASIC-04"):
        ut_check("M-SEND-BASIC-04", expected=expected, actual=missing)

    def normalized(records):
        return sorted(records, key=lambda record: record[0])

    ut_check(
        "M-SEND-BASIC-04",
        expected=normalized(expected),
        actual=normalized(list(reversed(actual))),
    )


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_width_controls(uca_ptwfilter_entry_env):
    env = uca_ptwfilter_entry_env
    actual_widths = {**env.ports.input_widths, **env.ports.output_widths}
    assert actual_widths == SPEC_WIDTHS
    assert env.width_differences() == {}
    Scoreboard("ENV-WIDTH").check(expected=SPEC_WIDTHS, actual=actual_widths)

    wrong = dict(actual_widths)
    wrong["io_ptw_req_0_bits_vpn"] = 37
    with pytest.raises(ScoreboardMismatch, match="ENV-WIDTH"):
        Scoreboard("ENV-WIDTH").check(expected=SPEC_WIDTHS, actual=wrong)

    obs = await env.reset(cycles=1)
    assert obs.output_width("io_ptw_req_0_bits_vpn") == 38
    assert obs.output_width("io_hint_req_0_id") == 4
    assert obs.output_width("io_ptw_req_0_valid") == 1


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_coverage_controls():
    coverage = build_coverage()
    report = coverage.run_selftest()
    assert report
    coverage.reset()
    coverage.sample_selftest({"mapping": 1})
    ok_only_report = coverage.selftest.report()
    assert ok_only_report != report
    assert coverage.selftest.uncovered() == ("mapping.bad",)
    coverage.reset()
    coverage.sample_selftest({"mapping": 0})
    bad_only_report = coverage.selftest.report()
    assert bad_only_report != report
    assert coverage.selftest.uncovered() == ("mapping.ok",)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_lifecycle_cleanup(uca_ptwfilter_entry_native_dut, ut_check):
    native_dut = uca_ptwfilter_entry_native_dut
    environment = PTWFilterEntryEnv(native_dut, ut_check)
    await environment.start()
    try:
        obs = await environment.reset(cycles=1)
        assert obs.output_int("io_ptw_req_0_valid") == 0
    finally:
        await environment.close()
    assert environment._exec_cm is None
    assert environment._execution is None


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_lifecycle_cleanup_on_error(uca_ptwfilter_entry_native_dut, ut_check):
    native_dut = uca_ptwfilter_entry_native_dut
    environment = PTWFilterEntryEnv(native_dut, ut_check)
    await environment.start()
    with pytest.raises(RuntimeError, match="intentional selftest error"):
        try:
            await environment.step({"reset": 1})
            raise RuntimeError("intentional selftest error")
        finally:
            await environment.close()
    assert environment._exec_cm is None
    assert environment._execution is None
