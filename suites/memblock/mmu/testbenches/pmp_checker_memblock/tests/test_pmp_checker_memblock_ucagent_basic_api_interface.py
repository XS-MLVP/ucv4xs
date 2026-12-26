"""Interface-level self-checks for the PMPChecker_9 public transaction API.

These checks cover the API contract only: request validation (legal ranges,
unknown and missing fields), the offered -> accepted -> responded -> finished
lifecycle, sampled response widths versus spec widths, and fixed-answer
independent expectations that do not rely on the optional reference model.
Functional coverage sampling stays disabled so these self-checks do not claim
functional scenario coverage.
"""

import pytest

from suites.memblock.mmu.testbenches.pmp_checker_memblock.env.ucagent import FinishSummary, PMPCheckerRequest, TransactionHandle
from suites.memblock.mmu.testbenches.pmp_checker_memblock.model import (
    PMAEntry,
    PMPEntry,
    make_pma_table,
    make_pmp_table,
)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_request_validation_rejects_unknown_missing_and_out_of_range_fields():
    with pytest.raises(ValueError, match=r"unknown=\['extra'\]"):
        PMPCheckerRequest.from_mapping({"addr": 0, "cmd": 0, "extra": 1})
    with pytest.raises(ValueError, match=r"missing=\['cmd'\]"):
        PMPCheckerRequest.from_mapping({"addr": 0})
    with pytest.raises(ValueError, match=r"missing=\['addr'\]"):
        PMPCheckerRequest.from_mapping({"cmd": 0})

    legal = PMPCheckerRequest.from_mapping(
        {"addr": (1 << 48) - 1, "cmd": 7, "mode": 3, "debug": 1}
    )
    assert (legal.addr, legal.cmd, legal.mode, legal.debug) == (
        (1 << 48) - 1,
        7,
        3,
        1,
    )

    for bad in (
        {"addr": -1, "cmd": 0},
        {"addr": 1 << 48, "cmd": 0},
        {"addr": 0, "cmd": 8},
        {"addr": 0, "cmd": 0, "mode": 4},
        {"addr": 0, "cmd": 0, "debug": 2},
    ):
        with pytest.raises(ValueError):
            PMPCheckerRequest.from_mapping(bad)
    with pytest.raises(TypeError):
        PMPCheckerRequest.from_mapping({"addr": True, "cmd": 0})
    with pytest.raises(TypeError):
        PMPCheckerRequest(addr=0, cmd=0, unknown=1)
    with pytest.raises(TypeError):
        PMPCheckerRequest.from_mapping([("addr", 0), ("cmd", 0)])
    with pytest.raises(ValueError):
        PMPCheckerRequest(addr=0, cmd=0, pmp=(PMPEntry(),))
    with pytest.raises(ValueError):
        PMPCheckerRequest(addr=0, cmd=0, pma=(PMAEntry(),))


@pytest.mark.selftest
@pytest.mark.envcheck
def test_table_entry_mapping_rejects_unknown_missing_and_range_errors():
    with pytest.raises(ValueError, match=r"unknown=\['bogus'\]"):
        make_pmp_table({0: {"cfg_a": 2, "bogus": 1}})
    with pytest.raises(ValueError, match=r"missing="):
        make_pma_table({0: {"cfg_a": 2}})
    with pytest.raises(ValueError):
        PMPEntry(cfg_a=4)
    with pytest.raises(ValueError):
        PMAEntry(addr=1 << 46)
    with pytest.raises(TypeError):
        make_pmp_table({0: 3})
    with pytest.raises(ValueError):
        make_pmp_table({32: PMPEntry()})
    with pytest.raises(TypeError):
        make_pmp_table([PMPEntry()])


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_public_transaction_lifecycle_fixed_answer_and_finish(uca_pmp_checker_memblock_env):
    env = uca_pmp_checker_memblock_env
    await env.reset(sample_coverage=False)
    request = PMPCheckerRequest.from_mapping(
        {
            "addr": 0x0,
            "cmd": 0,
            "mode": 0,
            "debug": 0,
            "pmp": make_pmp_table(),
            "pma": make_pma_table(),
        }
    )
    expected = {
        "io_resp_ld": 1,
        "io_resp_st": 0,
        "io_resp_instr": 0,
        "io_resp_mmio": 1,
    }
    handle = env.offer(
        request,
        matrix_id="M-SAMPLE-ACCEPT",
        expected=expected,
        sample_coverage=False,
    )
    assert isinstance(handle, TransactionHandle)
    assert handle.state == "offered"
    assert handle.accepted is False and handle.responded is False
    assert handle.response is None
    assert (env.offered_count, env.accepted_count, env.responded_count) == (1, 0, 0)

    with pytest.raises(RuntimeError, match="accepted request"):
        await env.wait_response(handle)
    with pytest.raises(AssertionError, match="unsettled transaction obligations"):
        await env.finish()

    accepted = await env.accept(handle)
    assert accepted is handle
    assert handle.state == "accepted" and handle.responded is False
    assert handle.accepted is True
    assert handle.accepted_cycle == env.cycles
    assert (env.offered_count, env.accepted_count, env.responded_count) == (1, 1, 0)

    response = await env.wait_response(handle)
    assert handle.state == "responded" and handle.responded is True
    assert response.offered is True and response.accepted is True
    assert response.responded is True
    assert response.actual == expected
    assert response.expected == expected
    assert response.widths == {
        "io_resp_ld": 1,
        "io_resp_st": 1,
        "io_resp_instr": 1,
        "io_resp_mmio": 1,
    }
    assert response.spec_widths == response.widths
    assert (env.offered_count, env.accepted_count, env.responded_count) == (1, 1, 1)

    summary = await env.finish(timeout_cycles=1, observe_cycles=2)
    assert isinstance(summary, FinishSummary)
    assert (
        summary.offered,
        summary.accepted,
        summary.responded,
        summary.outstanding,
    ) == (1, 1, 1, 0)
    assert summary.observed_hold_cycles == 2


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_send_exposes_explicit_fixed_expectation_and_validates_fields(uca_pmp_checker_memblock_env):
    env = uca_pmp_checker_memblock_env
    await env.reset(sample_coverage=False)
    with pytest.raises(ValueError, match="missing="):
        await env.send(
            {"addr": 0, "cmd": 0},
            expected={"io_resp_ld": 1},
            sample_coverage=False,
        )
    with pytest.raises(ValueError, match=r"unknown=\['extra'\]"):
        await env.send(
            {"addr": 0, "cmd": 0},
            expected={
                "io_resp_ld": 1,
                "io_resp_st": 0,
                "io_resp_instr": 0,
                "io_resp_mmio": 1,
                "extra": 0,
            },
            sample_coverage=False,
        )
    with pytest.raises(ValueError, match=r"unknown=\['bogus'\]"):
        await env.send({"addr": 0, "cmd": 0, "bogus": 1}, sample_coverage=False)
    assert (env.offered_count, env.accepted_count, env.responded_count) == (0, 0, 0)

    expected = {
        "io_resp_ld": 0,
        "io_resp_st": 0,
        "io_resp_instr": 0,
        "io_resp_mmio": 1,
    }
    response = await env.send(
        {
            "addr": 0x3801FFFF,
            "cmd": 3,
            "mode": 0,
            "debug": 0,
            "pmp": make_pmp_table(),
            "pma": make_pma_table(),
        },
        matrix_id="M-SAMPLE-ACCEPT",
        expected=expected,
        sample_coverage=False,
    )
    assert response.actual == expected
    assert response.expected == expected
    assert response.widths == response.spec_widths == {
        "io_resp_ld": 1,
        "io_resp_st": 1,
        "io_resp_instr": 1,
        "io_resp_mmio": 1,
    }
    summary = await env.finish()
    assert summary.outstanding == 0
    assert (summary.offered, summary.accepted, summary.responded) == (1, 1, 1)
