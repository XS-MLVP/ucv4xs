"""Compatibility for the Picker package's SWIG native-hit vector."""

from toffee import XCommClockBackend


class _IndexedRunResult:
    def __init__(self, native_result):
        self._native_result = native_result

    @property
    def hits(self):
        # Keep the native result alive while indexing borrowed hit records.
        vector = self._native_result.hits
        return (vector[index] for index in range(len(vector)))

    def __getattr__(self, name):
        return getattr(self._native_result, name)


class SinkCClockBackend(XCommClockBackend):
    """Use the SDK trigger engine with indexed SWIG hit access.

    The packaged XBackendHitVector iterator aborts in libUT_SinkCDut's
    SwigPyIterator.__next__. Indexed access preserves all native hit fields and
    leaves trigger matching, clock ownership and scheduling in Toffee. Remove
    this adapter after the registered Picker/Toffee pair passes the environment
    controls with XCommClockBackend directly.
    """

    def _convert_native_result(self, native_result):
        return super()._convert_native_result(_IndexedRunResult(native_result))
