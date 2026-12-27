"""Native TXREQ reset and transaction environment construction."""


def __getattr__(name):
    if name == "TxreqEnv":
        from .agent import TxreqEnv

        return TxreqEnv
    raise AttributeError(name)


_IDLE_INPUTS = (
    "io_pipeReq_valid",
    "io_pipeReq_bits_tgtID",
    "io_pipeReq_bits_srcID",
    "io_pipeReq_bits_txnID",
    "io_pipeReq_bits_opcode",
    "io_pipeReq_bits_addr",
    "io_pipeReq_bits_likelyshared",
    "io_pipeReq_bits_allowRetry",
    "io_pipeReq_bits_pCrdType",
    "io_pipeReq_bits_memAttr_allocate",
    "io_pipeReq_bits_memAttr_cacheable",
    "io_pipeReq_bits_memAttr_device",
    "io_pipeReq_bits_memAttr_ewa",
    "io_pipeReq_bits_expCompAck",
    "io_mshrReq_valid",
    "io_mshrReq_bits_qos",
    "io_mshrReq_bits_tgtID",
    "io_mshrReq_bits_txnID",
    "io_mshrReq_bits_opcode",
    "io_mshrReq_bits_size",
    "io_mshrReq_bits_addr",
    "io_mshrReq_bits_likelyshared",
    "io_mshrReq_bits_allowRetry",
    "io_mshrReq_bits_order",
    "io_mshrReq_bits_pCrdType",
    "io_mshrReq_bits_memAttr_allocate",
    "io_mshrReq_bits_memAttr_cacheable",
    "io_mshrReq_bits_memAttr_device",
    "io_mshrReq_bits_memAttr_ewa",
    "io_mshrReq_bits_snpAttr",
    "io_mshrReq_bits_expCompAck",
    "io_out_ready",
    "io_pipeStatusVec_1_valid",
    "io_pipeStatusVec_1_bits_txChannel",
    "io_pipeStatusVec_1_bits_mshrTask",
    "io_pipeStatusVec_2_valid",
    "io_pipeStatusVec_2_bits_txChannel",
    "io_pipeStatusVec_2_bits_mshrTask",
    "io_pipeStatusVec_3_valid",
    "io_pipeStatusVec_3_bits_txChannel",
    "io_pipeStatusVec_3_bits_mshrTask",
    "io_pipeStatusVec_4_valid",
    "io_pipeStatusVec_4_bits_txChannel",
    "io_pipeStatusVec_4_bits_mshrTask",
    "io_sliceId",
)


def _check_inputs(dut, phase, level, reset):
    """Check only stimulus pins. No output sampling during preconditioning."""
    actual = (int(dut.clock.value), int(dut.reset.value))
    if actual != (level, reset):
        raise AssertionError(f"{phase}: clock/reset {actual}, expected {(level, reset)}")
    for name in _IDLE_INPUTS:
        if int(getattr(dut, name).value) != 0:
            raise AssertionError(f"{phase}: non-idle TXREQ input {name}")
    return actual


def reset_to_idle(dut, *, precondition=None, simulation_reset=None):
    """Initialize before Execution takes ownership, leaving both producers idle."""
    if dut.GetXClock().IsControlled():
        raise RuntimeError("TXREQ reset cannot advance a clock owned by Execution")
    if precondition is not None:
        if precondition not in ("high", "low") or simulation_reset is None:
            raise ValueError("Invalid TXREQ simulation reset configuration")
        return simulation_reset(dut, int(precondition == "high"))

    for name in _IDLE_INPUTS:
        getattr(dut, name).value = 0

    # The FIFO control resets high. Keeping both request valids low prevents
    # writes to the RAM, whose write enable is independent of reset.
    dut.reset.value = 1
    dut.Step(2)
    dut.reset.value = 0
    dut.Step()
