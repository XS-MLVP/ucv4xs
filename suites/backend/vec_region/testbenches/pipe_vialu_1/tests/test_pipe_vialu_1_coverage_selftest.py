import pytest

from suites.backend.vec_region.testbenches.pipe_vialu_1.env import IssueUop


@pytest.mark.selftest
def test_coverage_sampler_plumbing(pipe_vialu_1__env):
    """The coverage sampler must observe real output fields on the dispatch edge."""
    env = pipe_vialu_1__env
    uop = IssueUop(
        robIdx_value=0x21,
        chanelIdx=1,
        psrc=(0x81, 0x02, 0x03),
        vpRen=(1, 1, 1),
        psrcV0_valid=1,
        psrcV0_bits=0x7,
        psrcVl_valid=1,
        psrcVl_bits=0x9,
        pdest=0x6,
        latency=0,
        vpWen=1,
    )
    obs = env.dispatch(uop)
    fields = env.coverage.last_fields
    assert env.coverage.samples > 0
    assert obs.vp_rd_ren == (1, 1, 1)
    assert fields["vp_ren_pattern"] == 7
    assert fields["v0vl_gate"] == 3
    assert fields["rd_identity_passthrough"] == 1
    assert fields["psrc7_driven"] == 1
    assert fields["pipeline_stage"] == 1
    assert fields["is0_success"] == 0


@pytest.mark.selftest
def test_coverage_reports_are_traceable(pipe_vialu_1__env):
    """Formal groups expose the declared checkpoints; the self-check is isolated."""
    env = pipe_vialu_1__env
    env.idle(1)
    reports = env.coverage.reports()
    assert set(reports) == {
        "admit",
        "rdaddr",
        "operand",
        "ex0",
        "wakeup",
        "flush",
        "rdfail",
        "response",
        "reset",
    }
    names = {point["name"] for point in reports["rdaddr"]["points"]}
    assert {"vp_ren_pattern", "v0vl_gate", "rd_identity_passthrough", "psrc7_driven"} <= names
    assert any("C-RDADDR" in point["description"] for point in reports["rdaddr"]["schema"]["points"])
    self_check = env.coverage.self_check_report()
    assert self_check["samples"] > 0
    assert self_check["points"][0]["counts"]["seen"] > 0
