"""Adapt l2top's native hit vectors without crossing the SWIG iterator ABI."""

from toffee import XCommClockBackend


class _IndexedRunResult:
    def __init__(self, native_result):
        self._native_result = native_result
        hits = native_result.hits
        self.hits = tuple(hits[index] for index in range(len(hits)))

    def __getattr__(self, name):
        return getattr(self._native_result, name)


class L2TopClockBackend(XCommClockBackend):
    def _convert_native_result(self, result, *args, **kwargs):
        # The Picker wrapper and bundled xspcomm both register SwigPyIterator.
        # Iteration dispatched through libUT_l2top aborts on an xspcomm vector
        # (see results/20261207T104031Z-caf70d8c/stderr.log). Index the native
        # vector through its own wrapper, preserving every hit and all metadata.
        return super()._convert_native_result(_IndexedRunResult(result), *args, **kwargs)
