"""Native initialization and component lifecycle for the RequestArb environment."""

from __future__ import annotations

from typing import TYPE_CHECKING

from toffee import RisingEdge, SamplingMonitor

if TYPE_CHECKING:
    from suites.cache.l2.dut.request_arb import DUTRequestArbDut


def reset_to_idle(dut: DUTRequestArbDut) -> None:
    """Reset a clock-bound DUT before handing cycle control to the environment."""
    # Zero upstream offers, downstream readiness, and parent feedback, including
    # sideband fields that can affect combinational outputs while a source is idle.
    for name in dut.xport.GetKeys():
        if name in ("clock", "reset"):
            continue
        pin = dut.xport.Get(name)
        if pin.IsInIO():
            pin.ImmSet(0)

    dut.reset.ImmSet(1)
    dut.Step(2)
    # Complete the falling half of reset before the agent takes ownership.
    if dut.clock.U():
        dut.GetXClock().StepHalf()
    if dut.clock.U():
        raise RuntimeError("native reset did not leave the RequestArb clock low")
    dut.reset.ImmSet(0)
    dut.RefreshComb()


def create_environment(dut: DUTRequestArbDut, *, capture=True):
    """Bind the native DUT once and assemble the agent's transaction components."""
    from .agent import RequestArbAgent
    from .bundle import RequestArbBundle
    from .driver import RequestArbDriver
    from .monitor import RequestArbMonitor

    bundle = RequestArbBundle(dut)
    driver = RequestArbDriver(bundle)
    monitor = RequestArbMonitor(bundle)
    post_edge = SamplingMonitor(
        RisingEdge(dut.clock), capture=lambda _event: monitor.capture()
    )
    return RequestArbAgent(dut, bundle, driver, monitor, post_edge, capture=capture)
