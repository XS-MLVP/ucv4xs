"""Native resource support for the combinational arbiter test environment."""

from contextlib import asynccontextmanager, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from toffee import Agent, Execution, MemoryBackend

from suites.cache.l2.dut.arbiter import DUTArbiterDut as DUTarbiter

from .bundle import ArbiterBinding
from .driver import ArbiterInputDriver
from .environment import ArbiterEnvironment
from .monitor import ArbiterMonitor


__all__ = ["ArbiterBinding", "open_environment", "open_native_dut"]


@contextmanager
def open_native_dut(seed: int):
    """Own one native instance without driving or advancing the leaf."""
    # Verilator consumes simulator options after argv[0].
    with TemporaryDirectory(prefix="ucv-arbiter-") as output:
        dut = DUTarbiter(["arbiter", f"+verilator+seed+{seed}"],
            waveform_filename=str(Path(output) / "arbiter.fst"),
            coverage_filename=str(Path(output) / "arbiter.dat"))
        try:
            yield dut
        finally:
            dut.Finish()


@asynccontextmanager
async def open_environment(dut, *, sample_budget, capture):
    """Own one clockless Execution for native settlement and observation."""
    binding = ArbiterBinding(dut)
    driver = ArbiterInputDriver(binding)
    monitor = ArbiterMonitor(binding)
    environment = ArbiterEnvironment(
        driver, monitor, sample_budget=sample_budget, capture=capture,
    )
    # XCommClockBackend aborts in native hit conversion on this export
    # (results/20261205T102029Z-5c91168b/stderr.log). The clockless backend
    # runs RefreshComb as its sole evaluator before it publishes CombStable.
    backend = MemoryBackend(on_comb=dut.RefreshComb)
    primary = None
    try:
        agent = Agent("arbiter", driver=driver, monitors={"settled": monitor})
        async with Execution(backend, agents=[agent]):
            try:
                yield environment
                environment.finish()
            except BaseException as error:
                primary = error
                raise
            finally:
                environment.close()
    except BaseException as run_error:
        # Keep the scenario/finish failure first if Execution unwind adds a
        # distinct error. Native DUT teardown still belongs to the root fixture.
        errors = [run_error] if primary is None or primary is run_error else [primary, run_error]
        try:
            backend.close()
        except BaseException as cleanup_error:
            errors.append(cleanup_error)
        if len(errors) > 1:
            raise BaseExceptionGroup("arbiter run and cleanup failures", errors) from None
        raise
    else:
        backend.close()
