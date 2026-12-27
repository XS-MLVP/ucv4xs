"""Sample the native release transaction at its original pre/post phases."""

from .coverage_snapshot import Edge, Pins


def sample_release(sink_c_native_dut, low, high):
    dut = sink_c_native_dut

    def read_pin(name):
        return getattr(dut, name).value

    def edge(data, valid=1):
        dut.io_c_bits_data.value = data
        dut.io_c_valid.value = valid
        dut.RefreshComb()
        pre = Pins.capture(read_pin)
        dut.Step(1)
        post = Pins.capture(read_pin)
        return Edge(dut.GetXClock().clk, pre, post)

    # The native adapter normally stages port writes for the active edge.
    # Drive these pins immediately so the pre-edge image is settled.
    for name in ("io_c_valid", "io_c_bits_opcode", "io_c_bits_size", "io_c_bits_data"):
        pin = getattr(dut, name)
        pin.SetWriteMode(pin.Imme)
    dut.io_c_bits_opcode.value = 5
    dut.io_c_bits_size.value = 6
    return edge(low), edge(high), edge(0, valid=0)


def check_release(first, last, tail, low, high):
    for observed, offered in ((first.pre, low), (last.pre, high)):
        assert (observed.c("opcode"), observed.c("size"), observed.c("data")) == (5, 6, offered)
        assert observed.accepts_c
    assert tail.pre["io_c_valid"] == 0
    assert not any(e.pre["io_task_valid"] for e in (first, last, tail))
    assert first.pre["io_resp_valid"] and first.pre["io_resp_respInfo_last"] == 0
    assert last.pre["io_resp_valid"] and last.pre["io_resp_respInfo_last"] == 1
    assert first.pre["io_releaseBufWrite_valid"] == tail.pre["io_releaseBufWrite_valid"] == 0
    assert not tail.pre["io_resp_valid"]
    assert last.pre["io_releaseBufWrite_valid"] == 1
    assert last.pre["io_releaseBufWrite_bits_data_data"] == ((high << 256) | low)
