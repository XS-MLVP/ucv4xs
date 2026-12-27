"""Picker result adapter for the generated CDP SWIG modules."""

from toffee import XCommClockBackend


class _IndexedResult:
    """Keep native event order, while bypassing cross-module SWIG iteration."""

    def __init__(self, result):
        self._result = result
        vector = result.hits
        self.hits = tuple(vector[index] for index in range(len(vector)))

    def __getattr__(self, name):
        return getattr(self._result, name)


class CDPClockBackend(XCommClockBackend):
    """Use the native trigger engine with an index-based hit view.

    With this generated package, SWIG registers the iterator proxy from the DUT
    library for the XComm hit vector. Iterating it in the SDK converter aborts
    the process. Direct indexing dispatches through the correct vector module.
    """

    def _convert_native_result(self, result, *args, **kwargs):
        return super()._convert_native_result(_IndexedResult(result), *args, **kwargs)
