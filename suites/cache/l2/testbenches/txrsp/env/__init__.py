"""Native TXRSP initialization for the managed testbench."""

_PIPE_RESPONSE_FIELDS = (
    "denied",
    "tgtID",
    "srcID",
    "txnID",
    "dbID",
    "chiOpcode",
    "resp",
    "fwdState",
    "pCrdType",
    "traceTag",
)
_MSHR_RESPONSE_FIELDS = ("tgtID", "txnID", "opcode", "traceTag")
_PIPE_STATUS_FIELDS = ("channel", "txChannel", "mshrTask")


def reset_to_idle(dut):
    """Return the queue to idle with the native clock configured and unowned."""
    dut.clock.ImmSet(0)
    dut.reset.ImmSet(0)
    dut.io_pipeRsp_valid.ImmSet(0)
    dut.io_mshrRsp_valid.ImmSet(0)
    dut.io_out_ready.ImmSet(0)
    for field in _PIPE_RESPONSE_FIELDS:
        getattr(dut, f"io_pipeRsp_bits_{field}").ImmSet(0)
    for field in _MSHR_RESPONSE_FIELDS:
        getattr(dut, f"io_mshrRsp_bits_{field}").ImmSet(0)
    for slot in range(1, 5):
        getattr(dut, f"io_pipeStatusVec_{slot}_valid").ImmSet(0)
        for field in _PIPE_STATUS_FIELDS:
            getattr(dut, f"io_pipeStatusVec_{slot}_bits_{field}").ImmSet(0)
    dut.RefreshComb()

    # Reset clears the queue's logical state. Idle valids prevent RAM writes.
    dut.reset.ImmSet(1)
    dut.RefreshComb()
    dut.Step(2)

    # Release reset between rising edges with the producer and consumer idle.
    dut.clock.ImmSet(0)
    dut.reset.ImmSet(0)
    dut.RefreshComb()
    dut.Step(1)
