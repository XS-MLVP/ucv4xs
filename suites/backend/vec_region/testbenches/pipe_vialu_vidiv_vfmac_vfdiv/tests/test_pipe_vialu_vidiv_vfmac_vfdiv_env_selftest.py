"""Environment positive and single-error self-checks.

Positive controls exercise the legal idle/uop chain through the real DUT and
the independent checker. Negative controls inject exactly one error into a
fresh checker/transaction boundary and require it to be recognised at the
expected comparison point; each test still passes because the expected failure
is asserted. These are environment self-checks, not DUT functional credit.
"""

import pytest

from toffee import Scoreboard, ScoreboardMismatch

from suites.backend.vec_region.testbenches.pipe_vialu_vidiv_vfmac_vfdiv.checker import CheckerError, PipelineChecker
from suites.backend.vec_region.testbenches.pipe_vialu_vidiv_vfmac_vfdiv.env import Env
from suites.backend.vec_region.testbenches.pipe_vialu_vidiv_vfmac_vfdiv.transactions import OutputSnapshot, Uop, make_uop


def _outputs(env, **overrides):
    values = {name: 0 for name in env.output_names}
    values["out_outFuLat_1_bits"] = 0x1F
    values.update(overrides)
    return OutputSnapshot(values=values)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_legal_uop_chain(pipe_vialu_vidiv_vfmac_vfdiv__env):
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    uop = make_uop(
        in_is0Next_bits_robIdx_value=1,
        in_is0Next_bits_fpRen_0=1,
        in_is0Next_bits_vpRen_0=1,
        in_is0Next_bits_vpRen_1=1,
        in_is0Next_bits_psrc_0=5,
        in_is0Next_bits_psrc_1=6,
        in_is0Next_bits_bypassDelay_0=2,
        in_is0Next_bits_latency=0,
        in_is0Next_bits_vpWen=1,
        in_is0Next_bits_pdest=3,
        in_is0Next_bits_vtype_vsew=2,
        in_is0Next_bits_immType=8,
    )
    await env.issue(uop)
    read_snapshot = await env.idle_cycle()
    assert read_snapshot.get("out_is1FpRdAddrNext_0_ren") == 1
    assert read_snapshot.get("out_is1FpRdAddrNext_0_addr") == 5
    assert read_snapshot.get("out_is1VpRdAddrNext_0_ren") == 1
    assert read_snapshot.get("out_is1VpRdAddrNext_0_addr") == 5
    assert read_snapshot.get("out_is1VpRdAddrNext_1_ren") == 1
    assert read_snapshot.get("out_is1VpRdAddrNext_1_addr") == 6
    assert read_snapshot.get("out_is1VpRdAddrNext_2_ren") == 0

    saw_success = False
    saw_ex0 = False
    for _ in range(5):
        snapshot = await env.idle_cycle()
        saw_success = saw_success or snapshot.get("out_is1Resp_success") == 1
        if snapshot.get("out_ex0_valid"):
            saw_ex0 = True
            assert snapshot.get("out_ex0_bits_ctrl_robIdx_value") == 1
    summary = env.finish()
    assert summary["errors"] == 0, summary["errors"]
    assert saw_success, "is1 response success was never observed"
    assert saw_ex0, "ex0 register valid was never observed"
    assert summary["offered"] == 1
    assert summary["accepted"] == 1


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_single_error_response(pipe_vialu_vidiv_vfmac_vfdiv__env):
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    checker = PipelineChecker()
    checker.is1_valid = 1
    inputs = dict(env.idle)
    with pytest.raises(CheckerError, match="out_is1Resp_success"):
        checker.observe(inputs, _outputs(env, out_is1Resp_success=0))

    checker = PipelineChecker()
    checker.is0_valid = 1
    inputs = dict(env.idle)
    inputs["in_is0RdFail"] = 1
    inputs["in_is0LdCancel"] = 1
    with pytest.raises(CheckerError, match="out_is0Resp_fail"):
        checker.observe(inputs, _outputs(env, out_is0Resp_fail=0))


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_missing_and_unknown_fields(pipe_vialu_vidiv_vfmac_vfdiv__env):
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    with pytest.raises(KeyError, match="out_no_such_port"):
        OutputSnapshot(values={}).get("out_no_such_port")
    with pytest.raises(KeyError, match="outside the driver bundle"):
        await env.cycle({"in_no_such_port": 1})
    with pytest.raises(ValueError, match="not an in_is0Next_bits"):
        Uop(fields={"in_flush_valid": 1})
    with pytest.raises(ValueError, match="not an in_flush_bits"):
        from suites.backend.vec_region.testbenches.pipe_vialu_vidiv_vfmac_vfdiv.transactions import FlushRequest
        FlushRequest(fields={"in_is0Next_valid": 1})


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_completion_ledger(pipe_vialu_vidiv_vfmac_vfdiv__env):
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    checker = PipelineChecker()
    inputs = dict(env.idle)
    inputs["in_is0Next_valid"] = 1
    inputs["in_is0Next_bits_robIdx_value"] = 7
    checker.observe(inputs, _outputs(env))
    assert (0, 7, 0) in checker.accepted
    with pytest.raises(CheckerError, match="outstanding"):
        checker.assert_no_outstanding()

    inputs = dict(env.idle)
    checker.is0_valid = 0
    checker.observe(
        inputs,
        _outputs(env, out_robWbNext_valid=1,
                 out_robWbNext_bits_robIdx_value=7),
    )
    assert (0, 7, 0) in checker.completed
    checker.assert_no_outstanding()


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_scoreboard_rejects_wrong_expected(pipe_vialu_vidiv_vfmac_vfdiv__env):
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    scoreboard = Scoreboard("env.selftest")
    with pytest.raises(ScoreboardMismatch):
        scoreboard.check(expected=5, actual=6)
    scoreboard.check(expected=5, actual=5)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_driver_ownership(pipe_vialu_vidiv_vfmac_vfdiv__env):
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    assert hasattr(Env, "__aenter__") and hasattr(Env, "__aexit__")
    assert env._execution is not None
    assert env.driver is not None and env.monitor is not None
    assert "clock" not in env.input_names
    expected_inputs = {
        name for name, spec in env.bundles.specs.items()
        if spec.direction == "input" and name != "clock"
    }
    assert set(env.input_names) == expected_inputs
    assert len(set(env.input_names)) == len(env.input_names)
    assert set(env.output_names) == {
        name for name, spec in env.bundles.specs.items()
        if spec.direction == "output"
    }


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_envcheck_transaction_api_validation(pipe_vialu_vidiv_vfmac_vfdiv__env):
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    from suites.backend.vec_region.testbenches.pipe_vialu_vidiv_vfmac_vfdiv.transactions import (
        IllegalDomainError,
        TransactionError,
        make_minimal_uop,
        make_uop,
    )

    with pytest.raises(TransactionError, match="not a known issue-queue payload"):
        make_uop(in_is0Next_bits_no_such_field=1)
    with pytest.raises(TransactionError, match="does not fit"):
        make_uop(in_is0Next_bits_latency=8)
    with pytest.raises(IllegalDomainError, match="gpRen_1"):
        make_uop(in_is0Next_bits_gpRen_1=1).require_legal_domain()
    with pytest.raises(IllegalDomainError, match="fpRen_2"):
        await env.issue(make_uop(in_is0Next_bits_fpRen_2=1))

    minimal = make_minimal_uop(rob_idx_value=9)
    assert minimal.identity == (0, 9, 0)
    assert minimal.legal_domain_errors() == []

    result = await env.present(minimal)
    assert result.emitted_uop is minimal
    assert result.identity == (0, 9, 0)
    assert result.accepted is True
    assert result.response("is0").fail == 0
    assert result.response("is0").success == 0
    assert env.acceptance((0, 9, 0)) == result.cycle
    with pytest.raises(TransactionError, match="expected 'is0' or 'is1'"):
        result.response("is2")
