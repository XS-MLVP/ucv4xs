"""Adapt the accepted Picker package's SWIG hit vector for Toffee Execution."""

from toffee import XCommClockBackend


class _IndexedNativeResult:
    def __init__(self, result):
        self._result = result
        hits = result.hits
        # The native result owns the storage. SWIG's shared iterator type
        # resolves to _UT_grant_buffer here, so use the vector's own index API.
        self.hits = tuple(hits[index] for index in range(len(hits)))

    def __getattr__(self, name):
        return getattr(self._result, name)


class GrantBufferClockBackend(XCommClockBackend):
    """Retain the Toffee scheduler and native XEngine clock ownership."""

    def _convert_native_result(self, native_result):
        return super()._convert_native_result(_IndexedNativeResult(native_result))
