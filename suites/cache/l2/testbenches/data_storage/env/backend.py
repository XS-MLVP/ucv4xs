"""Toffee native-clock compatibility for the generated DataStorage SWIG bindings."""

from toffee import XCommClockBackend


class _IndexedRunResult:
    """Expose the native result with an ordinary Python sequence for its hits."""

    def __init__(self, native_result):
        self._native_result = native_result
        vector = native_result.hits
        self.hits = tuple(vector[index] for index in range(vector.size()))

    def __getattr__(self, name):
        return getattr(self._native_result, name)


class DataStorageClockBackend(XCommClockBackend):
    """Keep native trigger dispatch while avoiding the cross-extension SWIG iterator."""

    def settle(self):
        """Refresh combinational state under the owning execution engine."""
        return self._engine.RefreshComb()

    def _convert_native_result(self, native_result, *args, **kwargs):
        return super()._convert_native_result(_IndexedRunResult(native_result), *args, **kwargs)
