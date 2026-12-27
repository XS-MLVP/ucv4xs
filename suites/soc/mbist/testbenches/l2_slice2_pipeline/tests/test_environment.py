"""Native environment self-checks for the registered L2Slice_2 DUT.

These controls validate the binding, timing, sampling, comparison, ownership,
and completion machinery. They do not grant functional coverage or product
correctness credit.
"""

import sys
import sysconfig

import pytest

pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


@pytest.mark.parametrize("first_reset", (0, 1), ids=("reset-low", "reset-high"))
def test_reset_at_first_evaluation(first_reset, toffee_register_dut, l2_slice2_pipeline_toffee_seed, record_property):
    """Compare reset setup before the first native evaluation, with no clock edge."""
    from suites.soc.mbist.dut.l2_slice2_pipeline import DUTL2Slice_2Dut
    from suites.soc.mbist.testbenches.l2_slice2_pipeline.env.bundle import PORTS

    seed_argument = f"+verilator+seed+{l2_slice2_pipeline_toffee_seed}"
    record_property("constructor_seed_argument", seed_argument)
    dut = DUTL2Slice_2Dut(["slice2-initial-reset-probe", seed_argument])
    try:
        toffee_register_dut(dut)
        levels = {
            name: first_reset if name == "reset" else 0
            for name, port in PORTS.items()
            if port.owner is not None
        }
        for name, level in levels.items():
            getattr(dut, name).ImmSet(level)

        clock = dut.GetXClock()
        before = clock.GetHalfTick()
        dut.RefreshComb()
        after = clock.GetHalfTick()
        observed = {name: getattr(dut, name).value for name in levels}
        record_property("first_evaluation", (observed["reset"], observed["clock"], before, after))
        assert (before, after) == (0, 0)
        assert observed == levels

        if first_reset:
            # The simulator setup reference fixes the command outputs and ACK only.
            actual = {
                name: getattr(dut, name).value
                for name, port in PORTS.items()
                if port.owner is None and name != "mbist_outdata"
            }
            assert actual == dict.fromkeys(actual, 0)
    finally:
        dut.Finish()


def test_bundle_rejects_missing_or_unexpected_export(l2_slice2_pipeline_native_dut, monkeypatch):
    """A partial or expanded native export must fail instead of being zero-filled."""
    from suites.soc.mbist.testbenches.l2_slice2_pipeline.env.bundle import PortBindingError, bind_ports

    original_keys = tuple(l2_slice2_pipeline_native_dut.GetXPort().GetKeys(raw_key=True))

    class WrongInventory:
        def __init__(self, count, keys):
            self._count = count
            self._keys = keys

        def PortCount(self):
            return self._count

        def GetKeys(self, raw_key=False):
            assert raw_key is True
            return self._keys

    monkeypatch.setattr(
        l2_slice2_pipeline_native_dut,
        "GetXPort",
        lambda: WrongInventory(35, original_keys[:-1] + ("unexpected_port",)),
    )
    with pytest.raises(PortBindingError, match="Native export inventory mismatch"):
        bind_ports(l2_slice2_pipeline_native_dut)

    monkeypatch.setattr(l2_slice2_pipeline_native_dut, "GetXPort", lambda: WrongInventory(36, original_keys))
    with pytest.raises(PortBindingError, match="exports 36 ports, expected 35"):
        bind_ports(l2_slice2_pipeline_native_dut)


def test_drive_contract_rejects_partial_and_out_of_range_values():
    """Driver groups require exact field coverage and exact native widths."""
    from suites.soc.mbist.testbenches.l2_slice2_pipeline.env.bundle import PortBindingError, drive_pins, validate_claim_map

    class Pin:
        def __init__(self):
            self.values = []

        def ImmSet(self, value):
            self.values.append(value)

    pin = Pin()
    with pytest.raises(PortBindingError, match="exactly the claimed input fields"):
        drive_pins({"reset": pin}, {})
    with pytest.raises(PortBindingError, match="does not fit its 1-bit input"):
        drive_pins({"reset": pin}, {"reset": 2})
    assert pin.values == []

    with pytest.raises(PortBindingError, match="Claim map mismatch"):
        validate_claim_map({"reset": "reset"})


async def test_registered_native_fixture(l2_slice2_pipeline_native_dut, record_property):
    """Load, reset and bind the actual native DUT with the requested seed."""
    from suites.soc.mbist.testbenches.l2_slice2_pipeline.env import open_environment
    from suites.soc.mbist.testbenches.l2_slice2_pipeline.env.bundle import PORTS, bind_ports
    from suites.soc.mbist.testbenches.l2_slice2_pipeline.env.driver import InputDriver

    record_property("python_version", sys.version.split()[0])
    record_property("python_soabi", sysconfig.get_config_var("SOABI"))
    assert l2_slice2_pipeline_native_dut.GetSimulator() == "verilator"
    assert l2_slice2_pipeline_native_dut.GetXClock().GetHalfTick() == 3
    assert (l2_slice2_pipeline_native_dut.clock.String(), l2_slice2_pipeline_native_dut.reset.String()) == ("0", "0")
    bound = bind_ports(l2_slice2_pipeline_native_dut)
    assert set(bound) == set(PORTS)
    async with open_environment(l2_slice2_pipeline_native_dut):
        with pytest.raises(RuntimeError, match="execution is already active"):
            async with open_environment(l2_slice2_pipeline_native_dut):
                pytest.fail("a second execution acquired the same DUT")
        assert l2_slice2_pipeline_native_dut.GetXClock().GetHalfTick() == 3
        async with InputDriver(bound, "parent"):
            with pytest.raises(RuntimeError, match="signals already have a driver"):
                async with InputDriver(bound, "parent"):
                    pytest.fail("duplicate parent driver entered")
        async with InputDriver(bound, "parent"):
            pass


async def test_idle_windows(l2_slice2_pipeline_env, request):
    """Check the first native PRE/POST pair and a following low window."""
    from suites.soc.mbist.testbenches.l2_slice2_pipeline.transactions import IDLE_COMMAND, IDLE_INPUTS, Outputs

    idle = Outputs(IDLE_COMMAND, IDLE_COMMAND, 0, None)
    async with l2_slice2_pipeline_env as agent:
        pre, post = await agent.cycle(IDLE_INPUTS, before=idle, after=idle)
        mid = await agent.inter_edge(IDLE_INPUTS, expected=idle)
        windows = tuple(
            (frame.phase, frame.edge, frame.timestamp >> 32)
            for frame in (pre, post, mid)
        )
        request.node.user_properties.append(("checked_windows", windows))
        assert windows == (("PRE", 2, 3), ("POST", 2, 4), ("MID", 2, 5))
        assert pre.timestamp < post.timestamp < mid.timestamp
        assert pre.inputs == post.inputs == mid.inputs == IDLE_INPUTS


async def test_native_comb_stable_runtime(l2_slice2_pipeline_native_dut, request):
    """Check native stable-stop phase, clock pin and half-tick together."""
    from asyncio import timeout

    from toffee import CombStable, FallingEdge, RisingEdge
    from suites.soc.mbist.testbenches.l2_slice2_pipeline.env import open_environment

    clock = l2_slice2_pipeline_native_dut.GetXClock()
    pin = l2_slice2_pipeline_native_dut.clock

    async def sample(trigger):
        event = await trigger
        return (event.phase.name, event.tick, clock.GetHalfTick(), pin.String())

    async with open_environment(l2_slice2_pipeline_native_dut), timeout(3):
        stops = (
            await sample(CombStable()),
            await sample(RisingEdge(pin)),
            await sample(CombStable()),
            await sample(FallingEdge(pin)),
            await sample(CombStable()),
        )
        request.node.user_properties.append(("native_stops", stops))
        assert stops == (
            ("COMB_STABLE", 3, 3, "0"),
            ("RISING_STABLE", 4, 4, "1"),
            ("COMB_STABLE", 4, 4, "1"),
            ("FALLING_STABLE", 5, 5, "0"),
            ("COMB_STABLE", 5, 5, "0"),
        )


async def test_post_ack_mismatch(l2_slice2_pipeline_env, l2_slice2_pipeline_native_dut, monkeypatch, request):
    """Alter one field after real rising-edge capture and preserve the first error."""
    from dataclasses import replace

    from suites.soc.mbist.testbenches.l2_slice2_pipeline.env import open_environment
    from suites.soc.mbist.testbenches.l2_slice2_pipeline.env.bundle import bind_ports
    from suites.soc.mbist.testbenches.l2_slice2_pipeline.env.driver import InputDriver
    from suites.soc.mbist.testbenches.l2_slice2_pipeline.env.monitor import WindowMonitor
    from suites.soc.mbist.testbenches.l2_slice2_pipeline.transactions import IDLE_COMMAND, IDLE_INPUTS, Outputs

    capture_post = WindowMonitor.capture_post
    clock = l2_slice2_pipeline_native_dut.GetXClock()

    def corrupt_ack(monitor, event):
        frame = capture_post(monitor, event)
        assert (frame.phase, frame.timestamp >> 32, frame.pins["mbist_ack"]) == ("POST", 4, 0)
        request.node.user_properties.append(("injection", ("POST", 4, "mbist_ack", 0, 1)))
        return replace(frame, pins={**frame.pins, "mbist_ack": 1}, native=False)

    monkeypatch.setattr(WindowMonitor, "capture_post", corrupt_ack)
    idle = Outputs(IDLE_COMMAND, IDLE_COMMAND, 0, None)
    with pytest.raises(AssertionError, match="mbist_ack: expected 0, actual 1") as failure:
        async with l2_slice2_pipeline_env as agent:
            await agent.cycle(IDLE_INPUTS, before=idle, after=idle)
    request.node.user_properties.append(("first_error", str(failure.value)))

    # Shutdown must leave the original POST failure visible and keep the clock
    # at the failing edge. A new execution can reclaim the same DUT and pins.
    parent = InputDriver(bind_ports(l2_slice2_pipeline_native_dut), "parent")
    async with open_environment(l2_slice2_pipeline_native_dut, drivers=[parent]):
        assert (clock.GetHalfTick(), l2_slice2_pipeline_native_dut.reset.String()) == (4, "0")
    after_close = (clock.GetHalfTick(), l2_slice2_pipeline_native_dut.clock.String(), l2_slice2_pipeline_native_dut.reset.String())
    assert after_close == (4, "1", "0")
    request.node.user_properties.append(("after_reclaim", after_close))


async def test_missing_post_fails_finish(l2_slice2_pipeline_env, l2_slice2_pipeline_native_dut, monkeypatch, request):
    """Omit one real POST from checking and require context exit to report the debt."""
    from suites.soc.mbist.testbenches.l2_slice2_pipeline.checker import WindowChecker
    from suites.soc.mbist.testbenches.l2_slice2_pipeline.env import open_environment
    from suites.soc.mbist.testbenches.l2_slice2_pipeline.transactions import IDLE_COMMAND, IDLE_INPUTS, Outputs

    consume = WindowChecker.consume
    omitted = []

    def omit_post(checker, frame):
        if frame.phase == "POST":
            omitted.append((frame.phase, frame.edge, frame.timestamp >> 32))
            return
        consume(checker, frame)

    monkeypatch.setattr(WindowChecker, "consume", omit_post)
    idle = Outputs(IDLE_COMMAND, IDLE_COMMAND, 0, None)
    with pytest.raises(AssertionError, match="^Unobserved planned windows: POST$") as failure:
        async with l2_slice2_pipeline_env as agent:
            pre, post = await agent.cycle(IDLE_INPUTS, before=idle, after=idle)
            assert pre.phase == "PRE"
            assert (post.phase, post.edge, post.timestamp >> 32) == ("POST", 2, 4)
            assert not agent.failed
    assert omitted == [("POST", 2, 4)]
    request.node.user_properties.append(("omitted_window", omitted[0]))
    request.node.user_properties.append(("finish_error", str(failure.value)))

    clock = l2_slice2_pipeline_native_dut.GetXClock()
    async with open_environment(l2_slice2_pipeline_native_dut):
        assert (clock.GetHalfTick(), l2_slice2_pipeline_native_dut.reset.String()) == (5, "0")
    after_close = (clock.GetHalfTick(), l2_slice2_pipeline_native_dut.clock.String(), l2_slice2_pipeline_native_dut.reset.String())
    assert after_close == (5, "0", "0")
    request.node.user_properties.append(("after_reclaim", after_close))


async def test_failed_setup_releases_execution_claim(l2_slice2_pipeline_native_dut, request):
    """Reject two owners at Execution setup and release claims for a fresh entry."""
    from suites.soc.mbist.testbenches.l2_slice2_pipeline.env import open_environment
    from suites.soc.mbist.testbenches.l2_slice2_pipeline.env.bundle import bind_ports
    from suites.soc.mbist.testbenches.l2_slice2_pipeline.env.driver import InputDriver

    bound = bind_ports(l2_slice2_pipeline_native_dut)
    clock = l2_slice2_pipeline_native_dut.GetXClock()
    with pytest.raises(RuntimeError, match="signals already have a driver") as failure:
        async with open_environment(
            l2_slice2_pipeline_native_dut,
            drivers=[InputDriver(bound, "parent"), InputDriver(bound, "parent")],
        ):
            pytest.fail("the conflicting drivers completed setup")
    request.node.user_properties.append(("setup_error", str(failure.value)))

    async with open_environment(l2_slice2_pipeline_native_dut, drivers=[InputDriver(bound, "parent")]):
        assert (clock.GetHalfTick(), l2_slice2_pipeline_native_dut.clock.String(), l2_slice2_pipeline_native_dut.reset.String()) == (3, "0", "0")
