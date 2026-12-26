"""Known-answer evaluation of the PMPChecker_9 environment fixture.

These self-checks verify the environment's sampling, independent comparison
and completion/ownership boundaries with both positive samples and controlled
single-error negative controls derived from the positive snapshot.
"""

import pytest
from toffee import ScoreboardMismatch

from suites.memblock.mmu.testbenches.pmp_checker_memblock.env.ucagent import PMPCheckerEnv
from suites.memblock.mmu.testbenches.pmp_checker_memblock.model import MASK48, PMAEntry, PMPEntry, make_pma_table, make_pmp_table


class RecordingCoverage:
    """Capture the exact classification arguments passed by the environment."""

    def __init__(self):
        self.cycles = []
        self.accepted = []
        self.edges = []
        self.resets = []

    def sample_cycle(self, **kwargs):
        self.cycles.append(kwargs)

    def sample_accepted(self, **kwargs):
        self.accepted.append(kwargs)

    def sample_edge(self, **kwargs):
        self.edges.append(kwargs)

    def sample_reset(self, **kwargs):
        self.resets.append(kwargs)


def _allow_tables(*, pma_c=1, pma_atomic=1):
    pmp = make_pmp_table(
        {0: PMPEntry(cfg_a=2, cfg_x=1, cfg_w=1, cfg_r=1, mask=MASK48)}
    )
    pma = make_pma_table(
        {
            0: PMAEntry(
                cfg_a=2,
                cfg_c=pma_c,
                cfg_atomic=pma_atomic,
                cfg_x=1,
                cfg_w=1,
                cfg_r=1,
                mask=MASK48,
            )
        }
    )
    return pmp, pma


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_positive_sample_and_single_field_negative_control(uca_pmp_checker_memblock_env):
    """One legal snapshot passes; flipping only one observed bit is rejected."""
    env = uca_pmp_checker_memblock_env
    await env.reset()
    pmp, pma = _allow_tables()
    positive = await env.query(
        addr=0x1000,
        cmd=0,
        pmp=pmp,
        pma=pma,
        matrix_id="M-SAMPLE-ACCEPT",
    )
    expected = positive.expected
    assert expected == positive.actual == {
        "io_resp_ld": 0,
        "io_resp_st": 0,
        "io_resp_instr": 0,
        "io_resp_mmio": 0,
    }

    flipped = dict(positive.actual)
    flipped["io_resp_mmio"] ^= 1
    with pytest.raises(ScoreboardMismatch) as exc:
        env.checker.compare(
            "M-SAMPLE-ACCEPT",
            expected=expected,
            actual=flipped,
        )
    message = str(exc.value)
    assert "M-SAMPLE-ACCEPT" in message
    assert "io_resp_mmio: expected 0, actual 1" in message
    for field in ("io_resp_ld", "io_resp_st", "io_resp_instr"):
        assert f"{field}: expected" not in message

    incomplete = dict(positive.actual)
    del incomplete["io_resp_instr"]
    with pytest.raises(AssertionError, match="incomplete response fields"):
        env.checker.compare(
            "M-SAMPLE-ACCEPT",
            expected=expected,
            actual=incomplete,
        )


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_coverage_classification_matches_sampled_result(uca_pmp_checker_memblock_env):
    """The coverage classifier records categories from the same sampled path."""
    env = uca_pmp_checker_memblock_env
    spy = RecordingCoverage()
    env.coverage = spy
    await env.reset()
    pmp, pma = _allow_tables(pma_c=0, pma_atomic=1)
    result = await env.query(
        addr=0x1000,
        cmd=0,
        mode=3,
        pmp=pmp,
        pma=pma,
        matrix_id="M-SAMPLE-ACCEPT",
    )
    assert result.actual == {
        "io_resp_ld": 0,
        "io_resp_st": 0,
        "io_resp_instr": 0,
        "io_resp_mmio": 1,
    }
    assert spy.accepted == [
        {
            "cmd": 0,
            "table_hits": "both",
            "resp_mmio": 1,
            "pma_atomic": 1,
            "pmp_hit": 1,
            "pmp_lock": 0,
            "mode_high": 1,
            "mode_low": 1,
        }
    ]
    assert spy.edges[-1]["window_point"] == 0x1000
    assert spy.edges[-1]["match_mode"] == 2
    assert spy.edges[-1]["mask_case"] == "mask_all_ones"
    assert spy.edges[-1]["cfg_align"] == "low10_zero"
    assert spy.cycles[-1] == {
        "valid": 1,
        "history": "after_idle",
        "policy_changed": 0,
    }

    await env.idle(
        addr=0x2000,
        cmd=1,
        pmp=make_pmp_table(),
        pma=make_pma_table(),
        matrix_id="M-SAMPLE-HOLD-IDLE",
    )
    assert spy.cycles[-1] == {
        "valid": 0,
        "history": "idle_hold",
        "policy_changed": 1,
    }


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_rejects_driving_before_execution_is_entered(uca_pmp_checker_memblock_native_dut):
    native_dut = uca_pmp_checker_memblock_native_dut
    environment = PMPCheckerEnv(native_dut)
    with pytest.raises(RuntimeError, match="must be entered"):
        await environment.idle()


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_releases_execution_on_body_failure(uca_pmp_checker_memblock_native_dut):
    native_dut = uca_pmp_checker_memblock_native_dut
    environment = PMPCheckerEnv(native_dut)
    with pytest.raises(ValueError, match="boom"):
        async with environment:
            await environment.reset()
            raise ValueError("boom")
    assert not environment._active
    assert environment._execution is None
    assert environment._backend is None
