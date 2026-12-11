"""Native first-evaluation/reset setup, separate from functional scenarios."""

from contextlib import contextmanager

from ..checker import check_quiet_startup
from ..transactions import Frame, Slot
from . import Environment
from .bundle import BusErrorBundle
from .driver import FrameDriver


@contextmanager
def startup_environment(dut, defaults):
    bundle = BusErrorBundle(dut)
    driver = FrameDriver(bundle)
    try:
        # Commit all inactive inputs before the first explicit evaluation. The
        # actual initial block is identified by native coverage, not by a
        # wrapper-specific initial clock level or by defaults that the runtime
        # reset path can also produce. RefreshComb must preserve the phase and
        # one complete Step below must return to it.
        driver.drive(Frame(reset=True, select=Slot.ENABLE))
        dut.RefreshComb()
        initial_clock = check_quiet_startup(bundle.sample(), Slot.ENABLE, defaults[Slot.ENABLE], reset=True)
        for slot, expected in defaults.items():
            driver.drive(Frame(reset=True, select=slot))
            dut.RefreshComb()
            assert check_quiet_startup(bundle.sample(), slot, expected, reset=True) == initial_clock
        dut.Step()
        reset_clock = check_quiet_startup(bundle.sample(), Slot.LOCAL_MASK, 0, reset=True)
        driver.drive(Frame(select=Slot.VALUE))
        dut.RefreshComb()
        assert check_quiet_startup(bundle.sample(), Slot.VALUE, 0, reset=False) == reset_clock
    finally:
        driver.close()

    with Environment(dut, capture=True) as bench:
        yield bench
