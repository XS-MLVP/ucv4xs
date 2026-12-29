"""Use indexed trigger hits for this build's generated XComm bindings."""

from toffee import XCommClockBackend


class _IndexedNativeResult:
    """Keep the native result and vector alive while yielding every hit in order."""

    def __init__(self, result):
        self._result = result

    @property
    def hits(self):
        vector = self._result.hits
        return tuple(vector[index] for index in range(len(vector)))

    def __getattr__(self, name):
        return getattr(self._result, name)


class SpecMissClockBackend(XCommClockBackend):
    """Retain original Toffee conversion and native phase/trigger execution.

    results/20261224T081358Z-baaef1e6/stderr.log records this build aborting
    in the generated SWIG iterator invoked by Toffee's native result converter.
    The vector's indexed access avoids that iterator and preserves all hits.
    """

    def _convert_native_result(self, native_result):
        return super()._convert_native_result(_IndexedNativeResult(native_result))
