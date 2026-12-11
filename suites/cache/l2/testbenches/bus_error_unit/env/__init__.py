"""Registered transaction environment; root pytest fixture owns native Finish."""

from .native import ReadResponse, initialize, observe_idle, read_reset_enable

__all__ = ("Environment", "ReadResponse", "initialize", "observe_idle", "read_reset_enable")


class Environment:
    """Own one driver's lease and assemble the transaction API on demand."""

    def __init__(self, dut, *, capture):
        self._dut = dut
        self._capture = capture
        self._driver = self._monitor = self._backend = None

    def __enter__(self):
        from toffee import Execution, Scoreboard, XCommClockBackend

        from .agent import BusErrorEnv
        from .bundle import BusErrorBundle
        from .driver import FrameDriver
        from .monitor import PortMonitor

        bundle = BusErrorBundle(self._dut)
        self._driver = FrameDriver(bundle)
        try:
            native_clock = self._dut.GetXClock()
            self._monitor = PortMonitor(bundle, native_clock)
            self._backend = XCommClockBackend(native_clock)
            execution = Execution(self._backend)
            scoreboard = Scoreboard("bus_error_unit.fields")
            return BusErrorEnv(execution, self._dut.clock, self._driver, self._monitor,
                               scoreboard, capture=self._capture)
        except BaseException as setup_error:
            try:
                self.close()
            except Exception as cleanup_error:
                raise setup_error from cleanup_error
            raise

    def __exit__(self, *exc):
        self.close()

    def close(self):
        errors = []
        for attr in ("_monitor", "_driver", "_backend"):
            resource = getattr(self, attr)
            if resource is not None:
                setattr(self, attr, None)
                try:
                    resource.close()
                except Exception as error:
                    errors.append(error)
        if errors:
            raise ExceptionGroup("BusErrorUnit environment cleanup", errors)
