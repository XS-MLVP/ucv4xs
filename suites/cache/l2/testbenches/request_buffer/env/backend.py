"""Use the indexed Picker SWIG ABI for native XComm hits."""

from toffee import XCommClockBackend


class _IndexedNativeResult:
    def __init__(self, result):
        self._result = result
        self._vector = result.hits
        self.hits = tuple(self._vector[index] for index in range(len(self._vector)))

    def __getattr__(self, name):
        return getattr(self._result, name)


class RequestBufferClockBackend(XCommClockBackend):
    def _convert_native_result(self, native_result):
        # The generated SWIG iterator aborts in both sample_comb_stable and
        # run_until (attempts 17 and 19). Keep result, vector and hits alive
        # while Toffee's original converter reads them in native order.
        return super()._convert_native_result(_IndexedNativeResult(native_result))
