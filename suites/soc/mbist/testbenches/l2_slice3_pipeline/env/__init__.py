"""Native reset support for the Slice 3 MBIST verification environment."""


def reset_native_dut(dut):
    """Drive the command and child feedback interfaces idle during reset."""
    for signal in (
        dut.mbist_array,
        dut.mbist_all,
        dut.mbist_req,
        dut.mbist_writeen,
        dut.mbist_be,
        dut.mbist_addr,
        dut.mbist_indata,
        dut.mbist_readen,
        dut.mbist_addr_rd,
        dut.toNextPipeline_0_ack,
        dut.toNextPipeline_0_outdata,
        dut.toNextPipeline_1_ack,
        dut.toNextPipeline_1_outdata,
    ):
        signal.value = 0

    dut.reset.value = 1
    dut.Step(1)
    dut.reset.value = 0
    dut.RefreshComb()
