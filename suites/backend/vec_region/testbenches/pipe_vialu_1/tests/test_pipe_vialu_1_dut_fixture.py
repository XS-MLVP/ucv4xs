import pytest

from suites.backend.vec_region.testbenches.pipe_vialu_1.env import IssueUop


@pytest.mark.selftest
def test_native_dut_fixture_is_real_and_reset(pipe_vialu_1__dut):
    """The fixture must expose the real native DUT in its post-reset state."""
    dut = pipe_vialu_1__dut
    assert type(dut).__name__ == "DUTIssuePipeVialu_1"
    assert dut.GetSimulator() == "verilator"
    assert hasattr(dut, "SetCoverage") and hasattr(dut, "GetXClock")
    # Post-reset response constants from R-RESPONSE (assignment facts only).
    assert int(dut.out_is0Resp_success.value) == 0
    assert int(dut.out_is1Resp_fail.value) == 0
    # Clock advances without error; the native instance is alive.
    dut.Step(4)


@pytest.mark.selftest
def test_env_dispatch_enters_is0(pipe_vialu_1__env):
    """The transaction entry must latch a dispatched uop and publish read addr."""
    env = pipe_vialu_1__env
    assert env.snapshot().is0_fail == 0
    uop = IssueUop(
        robIdx_value=0x11,
        vpWen=1,
        latency=0,
        pdest=0x5,
        psrc=(0x01, 0x02, 0x03),
        vpRen=(1, 1, 1),
    )
    obs = env.dispatch(uop)
    # R-RESPONSE: is0.success is constant 0.
    assert obs.is0_success == 0
    # The accepted uop publishes its vector read request (R-RDADDR):
    # ren follows vpRen and addr is psrc[6:0].
    assert obs.vp_rd_ren == (1, 1, 1)
    assert obs.vp_rd_addr == (0x01, 0x02, 0x03)
    # It drains out of the single-entry stage on subsequent cycles.
    env.idle(2)
    assert env.snapshot().vp_rd_ren == (0, 0, 0)
