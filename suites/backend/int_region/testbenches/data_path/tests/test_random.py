"""Seeded constrained-random DataPath scenarios.

The random generator is seeded from the same RunToffee seed passed to the
native DUT. Each iteration derives its expected result independently from the
generated request history and compares it through ut_check.
"""

from __future__ import annotations
import os

import random

import pytest

from suites.backend.int_region.testbenches.data_path.coverage import COVERAGE
from suites.backend.int_region.testbenches.data_path.env import (
    FLUSH_LEVEL,
    FLUSH_ROB_FLAG,
    FLUSH_ROB_FORMER,
    FLUSH_ROB_VALUE,
    FLUSH_VALID,
    LD_CANCEL_0,
    IssueRequest,
    exu_ready,
)
from suites.backend.int_region.testbenches.data_path.model import RegisterFileModel, shift_load_dependency


def _seed(request) -> int:
    return int(int(os.environ.get("UCV_SEED", "1")))


def _bank_mask(pdest: int) -> tuple[int, ...]:
    return tuple(1 if bank == (pdest & 3) else 0 for bank in range(4))


@pytest.mark.random
@pytest.mark.scenario("SC-S1-TRANSFER")
async def test_random_issue_payloads(data_path_env, data_path_check, request):
    """Random legal payloads preserve identity and stage-1 control fields."""
    env = data_path_env
    ut_check = data_path_check
    rng = random.Random(_seed(request))
    for iteration in range(8):
        await env.reset()
        iq, slot = rng.choice([(9, 0), (10, 0)])
        channel = env.channel(iq, slot)
        deps = tuple(rng.randrange(4) for _ in range(3))
        payload = {
            "fuOpType": rng.randrange(1 << 12),
            "imm": rng.randrange(1 << 12),
            "isRVC": rng.randrange(2),
            "storeSetHit": rng.randrange(2),
            "ssid": rng.randrange(1 << 6),
            "sqIdx_first_flag": rng.randrange(2),
            "sqIdx_second_flag": rng.randrange(2),
            "sqIdx_value": rng.randrange(1 << 6),
        }
        fu_type = rng.randrange(1 << 32)
        rob_flag = rng.randrange(2)
        rob_value = rng.randrange(0, 255)
        rob_former = rng.randrange(2)
        result = await env.issue(
            IssueRequest(
                channel=channel,
                fu_type=fu_type,
                rob_idx_value=rob_value,
                rob_idx_flag=rob_flag,
                rob_idx_is_former=rob_former,
                data_sources=(0,),
                load_dependencies=deps,
                payload=payload,
            )
        )
        shifted = shift_load_dependency(deps)
        actual = {
            "fuType": result.exu["fuType"],
            "robIdx_flag": result.exu["robIdx_flag"],
            "robIdx_value": result.exu["robIdx_value"],
            "robIdx_isFormer": result.exu["robIdx_isFormer"],
            "loadDependency_0": result.exu["loadDependency_0"],
            "loadDependency_1": result.exu["loadDependency_1"],
            "loadDependency_2": result.exu["loadDependency_2"],
            **{key: result.exu[key] for key in payload},
            "exu_valid": result.exu_valid,
        }
        expected = {
            "fuType": fu_type,
            "robIdx_flag": rob_flag,
            "robIdx_value": rob_value,
            "robIdx_isFormer": rob_former,
            "loadDependency_0": shifted[0],
            "loadDependency_1": shifted[1],
            "loadDependency_2": shifted[2],
            **payload,
            "exu_valid": 1,
        }
        COVERAGE.sample_s1_transfer("transferred", matrix="M-S1-PAYLOAD", iteration=iteration)
        ut_check("M-S1-PAYLOAD", expected=expected, actual=actual)
        tail = await env.finish(observe_cycles=1)
        assert tail.channel(iq, slot).exu_valid == 0


@pytest.mark.random
@pytest.mark.scenario("SC-ISSUE-ACCEPT")
async def test_random_issue_accept(data_path_env, data_path_check, request):
    """Random uncontended legal requests exercise the clean OG0 acceptance path."""
    env = data_path_env
    ut_check = data_path_check
    rng = random.Random(_seed(request))
    for iteration in range(6):
        await env.reset()
        iq, slot = rng.choice([(9, 0), (10, 0)])
        channel = env.channel(iq, slot)
        result = await env.issue(
            IssueRequest(
                channel=channel,
                fu_type=rng.getrandbits(32),
                rob_idx_value=rng.randrange(1 << 8),
                rob_idx_flag=rng.randrange(2),
                rob_idx_is_former=rng.randrange(2),
                data_sources=(0,),
            )
        )
        actual = {
            "accepted": result.accepted,
            "ready": result.sample.ready,
            "og0_failed": result.sample.og0_failed,
            "exu_valid": result.exu_valid,
        }
        expected = {
            "accepted": True,
            "ready": 1,
            "og0_failed": 0,
            "exu_valid": 1,
        }
        COVERAGE.sample_issue_accept("accepted", matrix="M-ISSUE-CLEAN", iteration=iteration)
        ut_check("M-ISSUE-CLEAN", expected=expected, actual=actual)
        tail = await env.finish(observe_cycles=1)
        assert tail.channel(iq, slot).exu_valid == 0


@pytest.mark.random
@pytest.mark.scenario("SC-RF-READ")
async def test_random_rf_reads(data_path_env, data_path_check, request):
    """Random integer addresses and values exercise all four register banks."""
    env = data_path_env
    ut_check = data_path_check
    rng = random.Random(_seed(request))
    for iteration in range(6):
        await env.reset()
        model = RegisterFileModel()
        pdest_0, pdest_1 = rng.sample(range(1, 224), 2)
        values = (rng.getrandbits(64), rng.getrandbits(64))
        for pdest, value in zip((pdest_0, pdest_1), values):
            await env.write_int(pdest, value)
            model.write(pdest, value)
        result = await env.issue(
            IssueRequest(
                channel=env.channel(4, 0),
                fu_type=rng.getrandbits(32),
                rob_idx_value=rng.randrange(1 << 8),
                data_sources=(8, 8),
                rf_bank_ren=(_bank_mask(pdest_0), _bank_mask(pdest_1)),
                payload={"psrc_0": pdest_0, "psrc_1": pdest_1},
            )
        )
        actual = {"src_0": result.exu["src_0"], "src_1": result.exu["src_1"]}
        expected = {"src_0": model.read(pdest_0), "src_1": model.read(pdest_1)}
        COVERAGE.sample_rf_read("int", matrix="M-RF-READ-INT", iteration=iteration)
        ut_check("M-RF-READ-INT", expected=expected, actual=actual)


@pytest.mark.random
@pytest.mark.scenario("SC-RF-WRITE")
async def test_random_rf_write_overwrite(data_path_env, data_path_check, request):
    """Random overwrite and neighboring writes are observed through a later read."""
    env = data_path_env
    ut_check = data_path_check
    rng = random.Random(_seed(request))
    for iteration in range(6):
        await env.reset()
        model = RegisterFileModel()
        pdest_0, pdest_1 = rng.sample(range(1, 224), 2)
        old_values = (rng.getrandbits(64), rng.getrandbits(64))
        new_values = (rng.getrandbits(64), rng.getrandbits(64))
        for pdest, value in zip((pdest_0, pdest_1), old_values):
            await env.write_int(pdest, value)
            model.write(pdest, value)
        for pdest, value in zip((pdest_0, pdest_1), new_values):
            await env.write_int(pdest, value)
            model.write(pdest, value)
        result = await env.issue(
            IssueRequest(
                channel=env.channel(4, 0),
                fu_type=rng.getrandbits(32),
                rob_idx_value=rng.randrange(1 << 8),
                data_sources=(8, 8),
                rf_bank_ren=(_bank_mask(pdest_0), _bank_mask(pdest_1)),
                payload={"psrc_0": pdest_0, "psrc_1": pdest_1},
            )
        )
        actual = {"src_0": result.exu["src_0"], "src_1": result.exu["src_1"]}
        expected = {"src_0": model.read(pdest_0), "src_1": model.read(pdest_1)}
        COVERAGE.sample_rf_write("int_update", matrix="M-RF-WRITE-UPDATE", iteration=iteration)
        ut_check("M-RF-WRITE-UPDATE", expected=expected, actual=actual)


@pytest.mark.random
@pytest.mark.scenario("SC-FLUSH-CANCEL")
async def test_random_flush_and_loadcancel(data_path_env, data_path_check, request):
    """Random ROB identities exercise matching/non-matching flush and load-cancel branches."""
    env = data_path_env
    ut_check = data_path_check
    rng = random.Random(_seed(request))
    for iteration in range(4):
        await env.reset()
        match = bool(rng.randrange(2))
        rob_flag = rng.randrange(2)
        rob_value = rng.randrange(1 << 8)
        rob_former = rng.randrange(2)
        flush = {
            FLUSH_VALID: 1,
            FLUSH_LEVEL: 1 if match else 0,
            FLUSH_ROB_FLAG: rob_flag,
            # At level=0 the RTL still compares ROB ordering; choose a newer
            # request that is outside the flush window for the non-match case.
            FLUSH_ROB_VALUE: rob_value if match else rob_value + 1,
            FLUSH_ROB_FORMER: rob_former,
        }
        result = await env.offer(
            env.channel(9, 0),
            {
                "fuType": rng.getrandbits(32),
                "robIdx_flag": rob_flag,
                "robIdx_value": rob_value,
                "robIdx_isFormer": rob_former,
                "dataSources_0_value": 0,
            },
            globals=flush,
            sample_channels=[env.channel(9, 0)],
        )
        expected_valid = 0 if match else 1
        actual = {"exu_valid": result.channel(9, 0).exu_valid}
        expected = {"exu_valid": expected_valid}
        COVERAGE.sample_flush_cancel(
            "flush_match" if match else "flush_nomatch",
            matrix="M-FLUSH-MATCH-DROP" if match else "M-FLUSH-NOMATCH-KEEP",
            iteration=iteration,
        )
        ut_check(
            "M-FLUSH-MATCH-DROP" if match else "M-FLUSH-NOMATCH-KEEP",
            expected=expected,
            actual=actual,
        )

        await env.reset()
        ld_cancel = rng.randrange(2)
        dep = rng.randrange(4)
        result = await env.offer(
            env.channel(9, 0),
            {
                "fuType": rng.getrandbits(32),
                "robIdx_value": rng.randrange(1 << 8),
                "dataSources_0_value": 0,
                "loadDependency_0": dep,
            },
            globals={LD_CANCEL_0: ld_cancel},
            sample_channels=[env.channel(9, 0)],
        )
        cancelled = bool(ld_cancel and (dep & 2))
        actual = {
            "exu_valid": result.channel(9, 0).exu_valid,
            "loadDependency_0": result.channel(9, 0).exu["loadDependency_0"],
        }
        expected = {
            "exu_valid": 0 if cancelled else 1,
            "loadDependency_0": (dep << 1) & 0x3,
        }
        COVERAGE.sample_flush_cancel(
            "loadcancel_match" if cancelled else "loadcancel_nomatch",
            matrix="M-LOADCANCEL-MATCH-DROP" if cancelled else "M-LOADCANCEL-NOMATCH-KEEP",
            iteration=iteration,
        )
        ut_check(
            "M-LOADCANCEL-MATCH-DROP" if cancelled else "M-LOADCANCEL-NOMATCH-KEEP",
            expected=expected,
            actual=actual,
        )


@pytest.mark.random
@pytest.mark.scenario("SC-IQ-RESP")
async def test_random_og1_backpressure(data_path_env, data_path_check, request):
    """Random downstream ready checks the OG1 failed/finalSuccess boundary."""
    env = data_path_env
    ut_check = data_path_check
    rng = random.Random(_seed(request))
    for iteration in range(6):
        await env.reset()
        iq = rng.choice([7, 8])
        ready = rng.randrange(2)
        channel = env.channel(iq, 0)
        result = await env.issue(
            IssueRequest(
                channel=channel,
                fu_type=rng.getrandbits(32),
                rob_idx_value=rng.randrange(1 << 8),
                data_sources=(0,),
                downstream_ready={exu_ready(iq): ready},
            )
        )
        assert result.sample.og0_failed == 0
        assert result.sample.iq["og1_failed"] == 1 - ready
        assert result.exu_valid == ready
        if ready:
            COVERAGE.sample_iq_response("og1_success", matrix="M-RESP-OG1-SUCCESS", iteration=iteration)
            ut_check(
                "M-RESP-OG1-SUCCESS",
                expected={"og1_failed": 0, "exu_valid": 1},
                actual={"og1_failed": result.sample.iq["og1_failed"], "exu_valid": result.exu_valid},
            )
        else:
            COVERAGE.sample_iq_response("og1_blocked", matrix="M-RESP-OG1-SUCCESS", iteration=iteration)
