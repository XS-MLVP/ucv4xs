"""Check ordinary reset at the first explicit clock step and after release."""


def test_reset_asserted_before_first_eval(l2top_reset_asserted_before_first_eval):
    dut = l2top_reset_asserted_before_first_eval

    reset_names = dut.GetInternalSignalList(prefix="L2TopDut_top.L2Top.reset_core")
    assert len(reset_names) == 1, reset_names
    reset_core = dut.GetInternalSignal(reset_names[0])
    assert reset_core is not None

    dut.Step(1)
    assert int(reset_core.value) == 1
    assert int(dut.auto_inner_buffers_in_d_valid.value) == 0

    dut.reset.value = 0
    dut.Step(4)
    assert int(reset_core.value) == 0
