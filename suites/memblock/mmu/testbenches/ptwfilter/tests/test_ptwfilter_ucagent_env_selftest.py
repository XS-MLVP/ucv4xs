"""Environment fixture self-checks: binding, sampling, comparison, coverage."""

from __future__ import annotations

from dataclasses import replace

import pytest
from toffee import ScoreboardMismatch

from suites.memblock.mmu.testbenches.ptwfilter.env.ucagent.checker import FILL_OUTPUT_PREFIX, OUTPUT_SPEC_WIDTHS
from suites.memblock.mmu.testbenches.ptwfilter.env.ucagent.coverage import create_coverage
from suites.memblock.mmu.testbenches.ptwfilter.env.ucagent import PTWFilterEnv
from suites.memblock.mmu.testbenches.ptwfilter.env.ucagent.transactions import Ask, Ctx, CycleInput, Payload


def _mode0_case():
    vpn = 0x1_2345_6789
    ctx = Ctx(satp_asid=0x12)
    ask = Ask(vpn=vpn, s2xlate=0, get_gpa=1)
    payload = Payload(
        s2xlate=0,
        s1_entry_tag=(vpn >> 3) & ((1 << 35) - 1),
        s1_entry_asid=0x12,
        s1_entry_level=3,
        s1_entry_n=0,
        s1_entry_v=1,
        s1_entry_ppn=(1 << 40) | 0x1234,
        s1_addr_low=vpn & 7,
        s2_entry_tag=0x2AA,
    )
    return vpn, ctx, ask, payload


def _point_counts(report, name: str) -> dict[str, int]:
    for point in report.get("points", []):
        if point.get("name") == name or point.get("id") == name:
            return point.get("counts", {})
    raise KeyError(name)


@pytest.mark.asyncio
@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_binding_widths_sampling_and_finish(uca_ptwfilter_env):
    """The env binds all real output ports at spec width and reports clean finish."""
    env = uca_ptwfilter_env
    await env.reset()
    result = await env.step(CycleInput())
    env.check_widths()
    assert env.width_issues() == {}
    assert result.snapshot.walk_valid == 0
    assert result.snapshot.fill_valid == 0
    assert result.snapshot.fill_from_hw_prefetch == 0
    assert result.observation.inputs_known == 1
    summary = await env.finish()
    assert summary == {
        "cycles": 1,
        "outstanding_slots": 0,
        "resp_valid": 0,
        "width_issues": 0,
    }


@pytest.mark.asyncio
@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_real_ask_walk_fill_cycle(uca_ptwfilter_env):
    """Known single-slot transaction is sampled and compared at contract phases."""
    env = uca_ptwfilter_env
    vpn, ctx, ask, payload = _mode0_case()
    await env.reset()

    r0 = await env.step(CycleInput(ctx=ctx, ask=ask))
    assert r0.snapshot.walk_valid == 0
    assert r0.snapshot.fill_valid == 0
    assert r0.observation.alloc_outcome == "empty"

    r1 = await env.step(
        CycleInput(ctx=ctx, walk_ready=1, reply_valid=1, reply=payload)
    )
    assert r1.snapshot.walk_valid == 1
    assert r1.snapshot.walk_vpn == vpn
    assert r1.snapshot.walk_s2xlate == 0
    assert r1.snapshot.fill_valid == 0
    assert r1.observation.send_event == "accept"

    r2 = await env.step(CycleInput(ctx=ctx))
    assert r2.snapshot.fill_valid == 1
    assert r2.snapshot.fill_get_gpa == 1
    assert r2.snapshot.fill_from_hw_prefetch == 0
    assert r2.snapshot.fill_payload["s1_entry_ppn"] == (1 << 40) | 0x1234
    assert r2.snapshot.fill_payload["s2_entry_tag"] == 0x2AA
    assert r2.observation.compare_valid == 1
    assert r2.observation.hit_count == 1
    assert r2.observation.mode == 0
    assert r2.observation.effective_level == 3

    r3 = await env.step(CycleInput(ctx=ctx))
    assert r3.snapshot.walk_valid == 0
    assert r3.snapshot.fill_valid == 0
    assert r3.observation.compare_valid == 0

    summary = await env.finish()
    assert summary["outstanding_slots"] == 0
    assert summary["resp_valid"] == 0


@pytest.mark.asyncio
@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_comparison_positive_and_negative(uca_ptwfilter_env):
    """Same comparison path accepts the positive sample and rejects field faults."""
    env = uca_ptwfilter_env
    vpn, ctx, ask, payload = _mode0_case()
    await env.reset()
    await env.step(CycleInput(ctx=ctx, ask=ask))
    r1 = await env.step(
        CycleInput(ctx=ctx, walk_ready=1, reply_valid=1, reply=payload)
    )
    r2 = await env.step(CycleInput(ctx=ctx))

    env.checker.compare_cycle(r2.expectation, r2.snapshot)

    wrong_gpa = replace(r2.snapshot, fill_get_gpa=0)
    with pytest.raises(ScoreboardMismatch) as gpa_error:
        env.checker.compare_cycle(r2.expectation, wrong_gpa)
    assert "fill.getGpa" in str(gpa_error.value)

    wrong_payload = dict(r2.snapshot.fill_payload)
    wrong_payload["s1_entry_ppn"] ^= 1
    wrong_payload_snapshot = replace(r2.snapshot, fill_payload=wrong_payload)
    with pytest.raises(ScoreboardMismatch) as payload_error:
        env.checker.compare_cycle(r2.expectation, wrong_payload_snapshot)
    assert "fill.data.s1_entry_ppn" in str(payload_error.value)

    wrong_walk_vpn = replace(r1.snapshot, walk_vpn=(vpn ^ 1))
    with pytest.raises(ScoreboardMismatch) as walk_error:
        env.checker.compare_cycle(r1.expectation, wrong_walk_vpn)
    assert "walk.vpn" in str(walk_error.value)


@pytest.mark.asyncio
@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_width_review_controlled_snapshot(uca_ptwfilter_env):
    """Missing high bits are reported separately; restored bits are compared."""
    env = uca_ptwfilter_env
    vpn, ctx, ask, payload = _mode0_case()
    await env.reset()
    await env.step(CycleInput(ctx=ctx, ask=ask))
    await env.step(CycleInput(ctx=ctx, walk_ready=1, reply_valid=1, reply=payload))
    r2 = await env.step(CycleInput(ctx=ctx))
    ppn_port = FILL_OUTPUT_PREFIX + "s1_entry_ppn"
    assert r2.snapshot.widths[ppn_port] == 41

    env.checker.compare_cycle(r2.expectation, r2.snapshot)

    truncated_widths = dict(r2.snapshot.widths)
    truncated_widths[ppn_port] = 40
    truncated_payload = dict(r2.snapshot.fill_payload)
    truncated_payload["s1_entry_ppn"] &= (1 << 40) - 1
    truncated = replace(
        r2.snapshot,
        fill_payload=truncated_payload,
        widths=truncated_widths,
    )
    env.checker.compare_cycle(r2.expectation, truncated)
    with pytest.raises(ScoreboardMismatch) as width_error:
        env.checker.check_widths(truncated)
    assert "widths" in str(width_error.value)

    restored_payload = dict(r2.snapshot.fill_payload)
    assert restored_payload["s1_entry_ppn"] == ((1 << 40) | 0x1234)
    env.checker.compare_cycle(r2.expectation, r2.snapshot)

    wrong_restored = replace(r2.snapshot, fill_payload=dict(truncated.fill_payload))
    assert wrong_restored.widths[ppn_port] == OUTPUT_SPEC_WIDTHS[ppn_port]
    with pytest.raises(ScoreboardMismatch) as restored_error:
        env.checker.compare_cycle(r2.expectation, wrong_restored)
    assert "fill.data.s1_entry_ppn" in str(restored_error.value)


@pytest.mark.asyncio
@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_coverage_classification_and_reset_clear(uca_ptwfilter_env):
    """Auxiliary capture=False groups record the observed classes and reset clear."""
    env = uca_ptwfilter_env
    vpn, ctx, ask, payload = _mode0_case()
    await env.reset()
    await env.step(CycleInput(ctx=ctx, ask=ask))
    await env.step(CycleInput(ctx=ctx, walk_ready=1, reply_valid=1, reply=payload))
    await env.step(CycleInput(ctx=ctx))
    await env.step(CycleInput(ctx=ctx, reset=1))
    reset_result = await env.step(CycleInput(ctx=ctx, reset=0))
    assert reset_result.observation.clear_source == "none"

    reports = env.coverage.reports()
    assert _point_counts(reports["COV-IN"], "alloc_outcome").get("empty", 0) >= 1
    assert _point_counts(reports["COV-IN"], "legal_submission").get(
        "known_legal_ask", 0
    ) >= 1
    send_counts = _point_counts(reports["COV-SEND"], "send_event")
    assert send_counts.get("empty", 0) >= 1
    assert send_counts.get("accept", 0) >= 1
    hit_counts = _point_counts(reports["COV-HIT"], "hit_count")
    assert hit_counts.get("single", 0) >= 1
    clear_counts = _point_counts(reports["COV-CLEAR"], "clear_cause")
    assert clear_counts.get("reset", 0) >= 1


@pytest.mark.asyncio
@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_cleanup_keeps_body_error(uca_ptwfilter_native_dut):
    """A body failure propagates while the owned Execution/Backend still close."""
    native_dut = uca_ptwfilter_native_dut
    environment = PTWFilterEnv(
        native_dut,
        coverage=create_coverage("PTWFilter.selftest.cleanup", capture=False),
    )

    async def failing_body():
        async with environment:
            await environment.reset()
            raise RuntimeError("intentional body failure")

    with pytest.raises(RuntimeError, match="intentional body failure"):
        await failing_body()
    assert environment._execution is None
    assert environment._backend is None
