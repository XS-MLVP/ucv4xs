"""Self-tests for the SbufferData port bundle wrapper.

These checks verify binding metadata, directions, ownership, independent port
widths, and the sampling path.  They are environment self-checks and do not
count as DUT functional credit.
"""

import json

import pytest
from toffee import ClockCycles, Execution, FallingEdge, RisingEdge, XCommClockBackend
from ut_project.dut.SbufferData.xspcomm import XData

from ut_project.env import (
    INPUT_PORTS,
    OUTPUT_PORTS,
    SPEC_WIDTHS,
    SbufferDataPorts,
    bind_input_pin,
    bind_output_pin,
    flatten_port_metadata,
)


class _Proxy:
    """Delegate to a real DUT with targeted overrides for negative controls."""

    def __init__(self, dut, *, overrides=None, missing=()):
        self._dut = dut
        self._overrides = overrides or {}
        self._missing = set(missing)

    def __getattr__(self, name):
        if name in self._missing:
            raise AttributeError(name)
        if name in self._overrides:
            return self._overrides[name]
        return getattr(self._dut, name)


@pytest.mark.selftest
def test_bundle_wrapper_metadata_and_widths(native_dut):
    ports = SbufferDataPorts(native_dut)
    meta = flatten_port_metadata(ports.port_metadata())

    assert set(meta) == set(SPEC_WIDTHS)
    assert set(meta) == set(INPUT_PORTS) | set(OUTPUT_PORTS)
    for name, entry in meta.items():
        expected_direction = "input" if name in INPUT_PORTS else "output"
        assert entry["direction"] == expected_direction, name
        assert entry["width"] == SPEC_WIDTHS[name], name

    # Independent width check through the same Bundle sampling path.
    assert ports.width_differences() == {}
    assert ports.metadata_width_differences() == {}
    assert ports.actual_widths["io_maskOut_0_0_0"] == 1
    assert ports.actual_widths["io_dataOut_0_0_0"] == 8
    assert ports.actual_widths["io_writeReq_0_bits_wline"] == 1
    assert ports.actual_widths["io_writeReq_0_bits_vwordOffset"] == 44
    print("BUNDLE_METADATA_PORTS", len(meta), "width_differences=0")


@pytest.mark.selftest
def test_bundle_wrapper_negative_controls(native_dut):
    # Missing port must fail with the exact port name.
    with pytest.raises(AttributeError, match="io_maskOut_15_3_15"):
        SbufferDataPorts(_Proxy(native_dut, missing=("io_maskOut_15_3_15",)))

    # Wrong direction must fail rather than silently bind.
    with pytest.raises(ValueError, match="must be input"):
        bind_input_pin(native_dut, "io_dataOut_0_0_0")
    with pytest.raises(ValueError, match="must be output"):
        bind_output_pin(native_dut, "clock")

    # Two logical ports sharing one physical pin must fail.
    shared_input = _Proxy(
        native_dut,
        overrides={"clock": native_dut.clock, "reset": native_dut.clock},
    )
    with pytest.raises(ValueError, match="share one physical pin object"):
        SbufferDataPorts(shared_input)

    # A truncated/restored output width must bind and be reported, not raise.
    narrow = XData(4, XData.Out)
    truncated = SbufferDataPorts(
        _Proxy(native_dut, overrides={"io_dataOut_0_0_0": narrow})
    )
    assert truncated.width_differences() == {"io_dataOut_0_0_0": (8, 4)}
    print("BUNDLE_NEGATIVE_CONTROLS_OK")


@pytest.mark.selftest
@pytest.mark.asyncio
async def test_bundle_sample_and_one_write(native_dut):
    ports = SbufferDataPorts(native_dut)
    input_pins = [ports.pins[name] for name in INPUT_PORTS]
    for pin in input_pins:
        pin.AsImmWrite()

    backend = XCommClockBackend(native_dut.GetXClock())
    try:
        async with Execution(backend):
            ports.reset.Set(1)
            ports.write0.valid.Set(0)
            ports.write0.wvec.Set(0)
            ports.write0.mask.Set(0)
            ports.write0.data.Set(0)
            ports.write0.vword_offset.Set(0)
            ports.write0.wline.Set(0)
            ports.write1.valid.Set(0)
            ports.write1.wvec.Set(0)
            ports.write1.mask.Set(0)
            ports.write1.data.Set(0)
            ports.write1.vword_offset.Set(0)
            ports.write1.wline.Set(0)
            ports.flush0.valid.Set(0)
            ports.flush0.wvec.Set(0)
            await ClockCycles(native_dut.clock, 2)
            snap_reset = ports.outputs.sample()
            assert snap_reset["mask"]["m_0_0_0"].width == 1
            assert snap_reset["mask"]["m_0_0_0"].as_int() == 0
            assert snap_reset["data"]["d_0_0_0"].width == 8

            ports.reset.Set(0)
            await RisingEdge(native_dut.clock)
            await FallingEdge(native_dut.clock)
            pre = ports.outputs.sample()
            ports.write0.valid.Set(1)
            ports.write0.wvec.Set(1)
            ports.write0.mask.Set(1)
            ports.write0.data.Set(0xAB)
            ports.write0.vword_offset.Set(0)
            ports.write0.wline.Set(0)
            await RisingEdge(native_dut.clock)
            capture = ports.outputs.sample()
            assert capture["data"]["d_0_0_0"].as_int() == pre["data"]["d_0_0_0"].as_int()
            assert capture["mask"]["m_0_0_0"].as_int() == 0
            await FallingEdge(native_dut.clock)
            ports.write0.valid.Set(0)
            ports.write0.wvec.Set(0)
            ports.write0.mask.Set(0)
            ports.write0.data.Set(0)
            await RisingEdge(native_dut.clock)
            commit = ports.outputs.sample()
            assert commit["data"]["d_0_0_0"].as_int() == 0xAB
            assert commit["mask"]["m_0_0_0"].as_int() == 1
            print("BUNDLE_SAMPLE_SMOKE_OK")
    finally:
        backend.close()
