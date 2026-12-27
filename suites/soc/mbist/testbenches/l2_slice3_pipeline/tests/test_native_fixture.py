"""Exercise native fixture ownership independently of MBIST scenarios."""

import os

import pytest


@pytest.mark.selftest
@pytest.mark.parametrize(
    "reset_fails", [False, True], ids=["normal", "reset-error"]
)
def test_native_fixture_lifecycle(request, monkeypatch, reset_fails):
    from suites.soc.mbist.testbenches.l2_slice3_pipeline import env as env
    from suites.soc.mbist.dut import l2_slice3_pipeline

    native_constructor = l2_slice3_pipeline.DutUnifiedBase
    native_finish = l2_slice3_pipeline.DUTL2Slice_3Dut.Finish
    constructor_args = []
    finished_duts = []

    def record_constructor(*args):
        constructor_args.append(args)
        return native_constructor(*args)

    def record_finish(dut):
        native_finish(dut)
        finished_duts.append(id(dut))

    monkeypatch.setattr(
        l2_slice3_pipeline, "DutUnifiedBase", record_constructor
    )
    monkeypatch.setattr(
        l2_slice3_pipeline.DUTL2Slice_3Dut, "Finish", record_finish
    )

    if reset_fails:
        def fail_reset(dut):
            raise RuntimeError("injected fixture reset error")

        monkeypatch.setattr(env, "reset_native_dut", fail_reset)
        with pytest.raises(RuntimeError, match="injected fixture reset error"):
            request.getfixturevalue('l2_slice3_pipeline_native_dut')
        assert len(finished_duts) == 1
    else:
        dut = None

        def check_finish():
            if dut is not None:
                assert finished_duts == [id(dut)]

        request.node.addfinalizer(check_finish)
        dut = request.getfixturevalue('l2_slice3_pipeline_native_dut')
        assert dut.reset.value == 0
        assert dut.mbist_ack.value == 0

    requested_seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    seed = 1 if requested_seed is None else int(requested_seed)
    assert constructor_args == [
        (["l2_slice3_pipeline", f"+verilator+seed+{seed}"],)
    ]
    print(f"Native constructor argv: {constructor_args[0][0]!r}")
