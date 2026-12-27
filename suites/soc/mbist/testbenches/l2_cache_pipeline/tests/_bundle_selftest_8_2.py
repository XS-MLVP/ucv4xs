"""Stage 8.2 checks for the current exported L2Cache port contract."""

import pytest
import toffee


pytestmark = pytest.mark.selftest


async def test_native_bundle_contract_and_exact_ownership(l2_cache_pipeline_native_dut):
    from suites.soc.mbist.testbenches.l2_cache_pipeline.env import PORT_FIELDS, bind_ports

    ports = bind_ports(l2_cache_pipeline_native_dut)
    export = l2_cache_pipeline_native_dut.GetXPort()
    expected_names = {
        spec.port
        for fields in PORT_FIELDS.values()
        for spec in fields.values()
    }
    assert len(expected_names) == 68
    assert set(export.GetKeys()) == expected_names
    assert l2_cache_pipeline_native_dut.GetXClock().HasClockPin(l2_cache_pipeline_native_dut.clock)
    assert l2_cache_pipeline_native_dut.clock.W() == 0

    input_count = 0
    output_count = 0
    for group, fields in PORT_FIELDS.items():
        for field, spec in fields.items():
            canonical = getattr(l2_cache_pipeline_native_dut, spec.port)
            assert ports[group][field] is canonical
            pin = export.Get(spec.port)
            assert (pin.W() or 1) == spec.width
            if spec.direction == "in":
                input_count += 1
                assert spec.owner != "dut"
                assert pin.mIOType == pin.In
            else:
                output_count += 1
                assert spec.owner == "dut"
                assert pin.mIOType == pin.Out

    assert (input_count, output_count) == (21, 47)

    view = ports.sample()
    assert set(view) == set(PORT_FIELDS)
    assert all(set(view[group]) == set(fields) for group, fields in PORT_FIELDS.items())


async def test_driver_claim_conflict_and_level_validation(l2_cache_pipeline_native_dut):
    from suites.soc.mbist.testbenches.l2_cache_pipeline.env import DriveGroup, PortBindingError, bind_ports

    ports = bind_ports(l2_cache_pipeline_native_dut)
    valid = {
        "array": 0,
        "all": 0,
        "req": 0,
        "writeen": 0,
        "be": 0,
        "addr": 0,
        "indata": 0,
        "readen": 0,
        "addr_rd": 0,
    }

    backend = toffee.XCommClockBackend(l2_cache_pipeline_native_dut.GetXClock())
    try:
        async with toffee.Execution(backend):
            async with DriveGroup(ports, "upstream", owner="command-driver") as first:
                with pytest.raises(
                    (ValueError, RuntimeError),
                    match="(?i)claim|owner|already|drive|conflict",
                ):
                    async with DriveGroup(
                        bind_ports(l2_cache_pipeline_native_dut),
                        "upstream",
                        owner="command-driver",
                    ):
                        pytest.fail("a second driver claimed the same native leaves")

                with pytest.raises(ValueError, match="missing"):
                    await first.send({"array": 0})
                with pytest.raises(ValueError, match="unexpected"):
                    await first.send({**valid, "unexpected_field": 0})
                with pytest.raises(ValueError, match="outside unsigned 1 bits"):
                    await first.send({**valid, "req": 2})
                assert l2_cache_pipeline_native_dut.mbist_array.value == 0
                assert l2_cache_pipeline_native_dut.mbist_req.value == 0

                for group, owner in (
                    ("lane0", "command-driver"),
                    ("upstream", "feedback-driver[0]"),
                    ("timing", "clock-backend"),
                    ("upstream", "dut"),
                ):
                    with pytest.raises(PortBindingError, match="no writable fields"):
                        DriveGroup(ports, group, owner=owner)

            async with DriveGroup(ports, "upstream", owner="command-driver"):
                pass
    finally:
        backend.close()


def test_missing_wrong_width_direction_duplicate_and_extra_port(l2_cache_pipeline_native_dut):
    from suites.soc.mbist.testbenches.l2_cache_pipeline.env import PortBindingError, bind_ports

    port = l2_cache_pipeline_native_dut.GetXPort()

    port.Del("toNextPipeline_3_outdata")
    with pytest.raises(
        PortBindingError,
        match="missing DUT port toNextPipeline_3_outdata",
    ):
        bind_ports(l2_cache_pipeline_native_dut)
    port.Add("toNextPipeline_3_outdata", l2_cache_pipeline_native_dut.toNextPipeline_0_outdata)
    with pytest.raises(
        PortBindingError,
        match="toNextPipeline_3_outdata: width 256, expected 148",
    ):
        bind_ports(l2_cache_pipeline_native_dut)
    port.Del("toNextPipeline_3_outdata")
    port.Add("toNextPipeline_3_outdata", l2_cache_pipeline_native_dut.toNextPipeline_3_outdata)

    port.Del("toNextPipeline_4_ack")
    port.Add("toNextPipeline_4_ack", l2_cache_pipeline_native_dut.toNextPipeline_4_all)
    with pytest.raises(
        PortBindingError,
        match="toNextPipeline_4_ack: direction",
    ):
        bind_ports(l2_cache_pipeline_native_dut)
    port.Del("toNextPipeline_4_ack")
    port.Add("toNextPipeline_4_ack", l2_cache_pipeline_native_dut.toNextPipeline_4_ack)

    port.Del("toNextPipeline_4_array")
    port.Add("toNextPipeline_4_array", l2_cache_pipeline_native_dut.toNextPipeline_3_array)
    with pytest.raises(
        PortBindingError,
        match="toNextPipeline_4_array: duplicates native leaf",
    ):
        bind_ports(l2_cache_pipeline_native_dut)
    port.Del("toNextPipeline_4_array")
    port.Add("toNextPipeline_4_array", l2_cache_pipeline_native_dut.toNextPipeline_4_array)

    port.Add("unreviewed_extra_port", l2_cache_pipeline_native_dut.mbist_req)
    with pytest.raises(
        PortBindingError,
        match="unreviewed exported ports: \\['unreviewed_extra_port'\\]",
    ):
        bind_ports(l2_cache_pipeline_native_dut)
