"""Environment facility positive/negative self-checks (not DUT functional credit)."""

from dataclasses import replace

import pytest

from suites.backend.vec_region.testbenches.pipe_vialu_1.env import IssuePipeChecker, IssueUop

pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


def _legal_uop():
    return IssueUop(
        robIdx_flag=1,
        robIdx_value=0x2A,
        robIdx_isFormer=1,
        chanelIdx=3,
        psrc=(0x11, 0x22, 0x33),
        vpRen=(1, 0, 1),
        psrcV0_valid=1,
        psrcV0_bits=0x0A,
        psrcVl_valid=1,
        psrcVl_bits=0x0B,
        pdest=0x5,
        latency=1,
        vpWen=1,
    )


def _fresh_snapshot(env, uop):
    env.dispatch(uop)
    return env.snapshot()


def test_legal_dispatch_passes_facility_checker(pipe_vialu_1__env, pipe_vialu_1__checker):
    env = pipe_vialu_1__env
    checker = pipe_vialu_1__checker
    uop = _legal_uop()
    obs = env.dispatch(uop)
    assert obs.is0_success == 0
    assert obs.is1_fail == 0
    assert obs.vp_rd_ren == (1, 0, 1)
    assert obs.vp_rd_addr == (0x11, obs.vp_rd_addr[1], 0x33)
    assert obs.v0_rd_ren == 1 and obs.v0_rd_addr == 0x0A
    assert obs.vl_rd_ren == 1 and obs.vl_rd_addr == 0x0B
    assert obs.vp_rd_identity[0] == (1, 0x2A, 1)
    assert obs.vp_rd_chanel[0] == 3
    summary = checker.summary()
    assert summary["accepted"] == 1
    assert summary["violations"] == []
    assert env.coverage.samples > 0


def test_idle_clears_read_request(pipe_vialu_1__env):
    env = pipe_vialu_1__env
    env.dispatch(_legal_uop())
    env.idle(2)
    assert env.snapshot().vp_rd_ren == (0, 0, 0)


def test_checker_rejects_wrong_read_address(pipe_vialu_1__env):
    env = pipe_vialu_1__env
    uop = _legal_uop()
    base = _fresh_snapshot(env, uop)
    bad = replace(base, vp_rd_addr=(base.vp_rd_addr[0] ^ 0x01, base.vp_rd_addr[1], base.vp_rd_addr[2]))
    with pytest.raises(AssertionError, match="vp0 addr"):
        IssuePipeChecker().check_dispatch(uop, bad)


def test_checker_rejects_wrong_identity(pipe_vialu_1__env):
    env = pipe_vialu_1__env
    uop = _legal_uop()
    base = _fresh_snapshot(env, uop)
    identity = list(base.vp_rd_identity)
    identity[0] = (0, 0x7F, 0)
    bad = replace(base, vp_rd_identity=tuple(identity))
    with pytest.raises(AssertionError, match="vp0 robIdx"):
        IssuePipeChecker().check_dispatch(uop, bad)


def test_checker_rejects_response_constant_breach(pipe_vialu_1__env):
    env = pipe_vialu_1__env
    uop = _legal_uop()
    base = _fresh_snapshot(env, uop)
    with pytest.raises(AssertionError, match="is0.success"):
        IssuePipeChecker().check_dispatch(uop, replace(base, is0_success=1))


def test_checker_rejects_unblocked_rdfail(pipe_vialu_1__env):
    env = pipe_vialu_1__env
    uop = _legal_uop()
    base = _fresh_snapshot(env, uop)
    with pytest.raises(AssertionError, match="vp ren"):
        IssuePipeChecker().check_dispatch(uop, base, rd_fail=1, ld_cancel=1)


def test_checker_detects_missing_completion(pipe_vialu_1__env):
    env = pipe_vialu_1__env
    uop = _legal_uop()
    base = _fresh_snapshot(env, uop)
    checker = IssuePipeChecker()
    checker.check_dispatch(uop, base)
    assert checker.summary()["outstanding"] == 1
    with pytest.raises(AssertionError, match="outstanding accepted uops"):
        checker.finish()


def test_checker_detects_duplicate_completion():
    checker = IssuePipeChecker()
    checker.record_completion((1, 0x2A))
    with pytest.raises(AssertionError, match="duplicate completion"):
        checker.record_completion((1, 0x2A))


def test_face_coverage_capture_off_local_report(pipe_vialu_1__env):
    env = pipe_vialu_1__env
    env.dispatch(_legal_uop())
    report = env.coverage.self_check_report()
    assert report["samples"] > 0
    assert report["points"][0]["counts"]["seen"] > 0
