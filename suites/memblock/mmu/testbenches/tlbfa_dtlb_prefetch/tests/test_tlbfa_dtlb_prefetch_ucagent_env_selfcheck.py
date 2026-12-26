"""Environment self-checks for the TLBFA_3 ToffeeUT testbench."""

import pytest
from toffee import LogicValue, ScoreboardMismatch

from suites.memblock.mmu.testbenches.tlbfa_dtlb_prefetch import coverage as coverage_model
from suites.memblock.mmu.testbenches.tlbfa_dtlb_prefetch.env.ucagent import (
    CycleResult,
    EnvironmentIncompleteError,
    RESPONSE_FIELD_PATHS,
    RESPONSE_FIELD_NAMES,
)

pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


def _snapshot_raw(values, widths):
    root = {}
    for name, path in RESPONSE_FIELD_PATHS:
        leaf = LogicValue(int(values[name]), 0, int(widths[name]))
        node = root
        for key in path[:-1]:
            node = node.setdefault(key, {})
        node[path[-1]] = leaf
    return root


def _sector_entry(tag=0x2468, ppn_post=0x34560 >> 3, ppn_low_2=5):
    return {
        "entry": {
            "tag": tag,
            "asid": 3,
            "vmid": 0,
            "n": 0,
            "pbmt": 0,
            "perm": {"d": 0, "a": 1, "g": 0, "u": 0, "x": 0, "w": 0, "r": 1},
            "level": 0,
            "v": 1,
            "ppn": ppn_post,
        },
        "ppn_low": {"ppn_low_2": ppn_low_2},
        "valididx": {"valididx_2": 1},
        "pf": 0,
        "af": 0,
    }


def _expected_ppn(ppn):
    expected = {name: 0 for name in RESPONSE_FIELD_NAMES}
    expected.update(
        {
            "hit": 1,
            "ppn_0": ppn,
            "perm_0_v": 1,
            "perm_0_a": 1,
            "perm_0_r": 1,
        }
    )
    return expected


def _sector_expected():
    return _expected_ppn(0x34565)


def _make_result(result, raw, active_routes=(0,)):
    return CycleResult(
        cycle_index=result.cycle_index,
        request=result.request,
        accepted_event=result.accepted_event,
        observation_event=result.observation_event,
        raw=raw,
        active_routes=active_routes,
    )


@pytest.mark.asyncio
async def test_env_real_write_read_known_answer(uca_tlbfa_dtlb_prefetch_env):
    """Real native DUT write/read returns the independently computed sector value."""
    env = uca_tlbfa_dtlb_prefetch_env
    csr = env.csr_payload(satp_asid=3)
    await env.write(0, s2xlate=0, s1=_sector_entry(), csr=csr)
    result = await env.read(0, 0x12342, s2xlate=0, csr=csr)
    assert result.active_routes == (0,)
    env.check_response(result, 0, _sector_expected())
    status = await env.finish(timeout_cycles=2)
    assert status["outstanding"] == 0
    assert status["accepted"] == status["completed"] >= 1


@pytest.mark.asyncio
async def test_env_comparison_positive_and_single_field_controls(uca_tlbfa_dtlb_prefetch_env):
    """Same input and comparison path accept the compliant sample and reject one-field changes."""
    env = uca_tlbfa_dtlb_prefetch_env
    csr = env.csr_payload(satp_asid=3)
    await env.write(0, s2xlate=0, s1=_sector_entry(), csr=csr)
    result = await env.read(0, 0x12342, s2xlate=0, csr=csr)
    expected = _sector_expected()
    values, widths = result.response_with_widths(0)

    env.check_response(result, 0, expected)
    env.check_response(_make_result(result, {"read_resp_0": _snapshot_raw(values, widths)}), 0, expected)

    wrong = dict(values)
    wrong["ppn_0"] ^= 1
    invalid = _make_result(result, {"read_resp_0": _snapshot_raw(wrong, widths)})
    with pytest.raises(ScoreboardMismatch, match="ppn_0"):
        env.check_response(invalid, 0, expected)

    missing = dict(expected)
    missing.pop("hit")
    with pytest.raises(ValueError, match="missing"):
        env.check_response(result, 0, missing)


@pytest.mark.asyncio
async def test_env_restored_width_control_and_attribution_error(uca_tlbfa_dtlb_prefetch_env):
    """Restored high bits are compared automatically; attribution swaps with equal totals fail."""
    env = uca_tlbfa_dtlb_prefetch_env
    csr = env.csr_payload(satp_asid=3)
    entry_a = _sector_entry()
    entry_b = _sector_entry(tag=0x2469, ppn_post=0x50000 >> 3, ppn_low_2=3)
    await env.write(0, s2xlate=0, s1=entry_a, csr=csr)
    await env.write(1, s2xlate=0, s1=entry_b, csr=csr)
    expected_a = _expected_ppn(0x34565)
    expected_b = _expected_ppn(0x50003)
    result = await env.cycle(
        reads={
            0: env.read_request(0, 0x12342),
            1: env.read_request(1, 0x1234A),
        },
        csr=csr,
    )
    assert result.active_routes == (0, 1)
    env.check_response(result, 0, expected_a)
    env.check_response(result, 1, expected_b)

    values_a, widths_a = result.response_with_widths(0)
    values_b, widths_b = result.response_with_widths(1)

    wide_widths = dict(widths_a)
    wide_widths["ppn_0"] = 41
    high_ppn = (1 << 40) | expected_a["ppn_0"]
    high_values = dict(values_a)
    high_values["ppn_0"] = high_ppn
    high_expected = dict(expected_a)
    high_expected["ppn_0"] = high_ppn
    env.check_response(
        _make_result(result, {"read_resp_0": _snapshot_raw(high_values, wide_widths)}),
        0,
        high_expected,
    )

    wide_wrong = dict(values_a)
    wide_wrong["ppn_0"] |= 1 << 40
    wide_bad = _make_result(result, {"read_resp_0": _snapshot_raw(wide_wrong, wide_widths)})
    with pytest.raises(ScoreboardMismatch, match="ppn_0"):
        env.check_response(wide_bad, 0, expected_a)

    swapped = _make_result(
        result,
        {
            "read_resp_0": _snapshot_raw(values_b, widths_b),
            "read_resp_1": _snapshot_raw(values_a, widths_a),
        },
        active_routes=(0, 1),
    )
    with pytest.raises(ScoreboardMismatch, match="ppn_0"):
        env.check_response(swapped, 0, expected_a)
    with pytest.raises(ScoreboardMismatch, match="ppn_0"):
        env.check_response(swapped, 1, expected_b)


@pytest.mark.asyncio
async def test_env_completion_timeout_and_drain(uca_tlbfa_dtlb_prefetch_env):
    """An accepted read without its response cycle cannot finish; one wait cycle completes it."""
    env = uca_tlbfa_dtlb_prefetch_env
    csr = env.csr_payload(satp_asid=3)
    await env.write(0, s2xlate=0, s1=_sector_entry(), csr=csr)
    step = await env.step(reads={0: env.read_request(0, 0x12342)}, csr=csr)
    assert step.accepted.active_routes == (0,)
    with pytest.raises(EnvironmentIncompleteError):
        await env.finish(timeout_cycles=0)
    status = await env.finish(timeout_cycles=1)
    assert status["outstanding"] == 0
    assert status["accepted"] == status["completed"]
    assert env.last_result is not None
    env.check_response(env.last_result, 0, _sector_expected())


@pytest.mark.asyncio
async def test_env_coverage_hook_and_finish_ledger(uca_tlbfa_dtlb_prefetch_env):
    """Actual coverage bins are recorded; classifier errors do not block value comparison."""
    env = uca_tlbfa_dtlb_prefetch_env
    csr = env.csr_payload(satp_asid=3)
    await env.write(0, s2xlate=0, s1=_sector_entry(), csr=csr)

    sampled = []

    def classifier(result):
        if result.active_routes:
            sampled.append(result.cycle_index)
            return [
                ("CK-COLD-TIMING", {"timing_probe": "bubble_after_reset"}),
            ]
        return []

    env.coverage_classifier = classifier
    result = await env.read(0, 0x12342, s2xlate=0, csr=csr)
    env.check_response(result, 0, _sector_expected())
    assert sampled == [result.cycle_index]
    assert result.coverage_errors == []
    report = coverage_model.cold_timing_coverage.report()
    assert report["points"][0]["counts"]["bubble_after_reset"] >= 1

    def failing_classifier(result):
        raise RuntimeError("coverage classification failed")

    env.coverage_classifier = failing_classifier
    second = await env.read(0, 0x12342, s2xlate=0, csr=csr)
    env.check_response(second, 0, _sector_expected())
    assert len(second.coverage_errors) == 1
    assert isinstance(second.coverage_errors[0], RuntimeError)

    status = await env.finish(timeout_cycles=4, observe_cycles=1)
    assert status["outstanding"] == 0
    assert status["accepted"] == status["completed"]
    assert status["per_route"][0]["offered"] == status["per_route"][0]["completed"]
