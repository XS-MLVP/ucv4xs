"""Local native result adapter for the installed SWIG trigger vector iterator."""

from toffee import XCommClockBackend


class _IndexedNativeResult:
    def __init__(self, result):
        self._result = result

    @property
    def hits(self):
        vector = self._result.hits
        return tuple(vector[index] for index in range(len(vector)))

    def __getattr__(self, name):
        return getattr(self._result, name)


class ResponseUnitClockBackend(XCommClockBackend):
    """Use the standard native engine with indexed hit access."""

    def _convert_native_result(self, native_result):
        return super()._convert_native_result(_IndexedNativeResult(native_result))
