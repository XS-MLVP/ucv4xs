"""Index native trigger hits without the incompatible SWIG iterator."""

from toffee import XCommClockBackend


class _IndexedResult:
    def __init__(self, result):
        self._result = result
        vector = result.hits
        self.hits = tuple(vector[index] for index in range(len(vector)))

    def __getattr__(self, name):
        return getattr(self._result, name)


class PrefetchClockBackend(XCommClockBackend):
    def _convert_native_result(self, result, *args, **kwargs):
        return super()._convert_native_result(_IndexedResult(result), *args, **kwargs)
