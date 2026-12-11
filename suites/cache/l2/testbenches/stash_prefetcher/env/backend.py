"""Adapt the Picker package's native hit vector at the SDK boundary."""

from toffee import XCommClockBackend


class _IndexedResult:
    def __init__(self, native):
        self._native = native

    @property
    def hits(self):
        hits = self._native.hits
        return tuple(hits[index] for index in range(len(hits)))

    def __getattr__(self, name):
        return getattr(self._native, name)


class PickerClockBackend(XCommClockBackend):
    """Use indexed SWIG access for this export's trigger-hit conversion.

    The generated UT wrapper also registers SwigPyIterator. On this build
    the XBackendHitVector iterator dispatches to that wrapper and aborts the
    process. Indexing uses XBackendHitVector's own bindings. Toffee still
    owns the clock lease, native trigger execution and event conversion.
    """

    def _convert_native_result(self, result, *args, **kwargs):
        return super()._convert_native_result(_IndexedResult(result), *args, **kwargs)
