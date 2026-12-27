"""Transaction environment for the registered SinkA bench."""

from toffee import MemoryBackend

from .agent import SinkAEnvironment as _CheckedSinkAEnvironment
from .bundle import SinkABundle


class SinkAEnvironment:
    """Bind the checked transaction environment to a native SinkA DUT.

    The current fixture passes the native DUT directly and owns the lifecycle
    through ``async with``. Historical callers may pass an already-bound bundle
    and an externally owned backend; both forms use the same driver, monitor,
    checker, coverage, and Execution path.
    """

    def __init__(self, dut_or_bundle, backend=None, *, capture_coverage=False):
        self._owns_backend = backend is None
        if backend is None:
            backend = MemoryBackend(on_comb=dut_or_bundle.RefreshComb)
            try:
                bundle = SinkABundle.bind(dut_or_bundle)
                checked = _CheckedSinkAEnvironment(
                    bundle, backend, capture_coverage=capture_coverage,
                )
            except BaseException:
                backend.close()
                raise
        else:
            checked = _CheckedSinkAEnvironment(
                dut_or_bundle, backend, capture_coverage=capture_coverage,
            )
        self._backend = backend
        self._environment = checked
        self.execution = checked.execution

    def __getattr__(self, name):
        return getattr(self._environment, name)

    async def __aenter__(self):
        await self.execution.__aenter__()
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        try:
            return await self.execution.__aexit__(exc_type, exc, traceback)
        finally:
            if self._owns_backend:
                self._backend.close()


__all__ = ["SinkABundle", "SinkAEnvironment"]
