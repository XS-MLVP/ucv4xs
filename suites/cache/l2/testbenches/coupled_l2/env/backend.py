"""Adapt this Picker export's SWIG hit vector to the Toffee native backend."""

from toffee import XCommClockBackend


class _IndexedRunResult:
    def __init__(self, native):
        self._native = native

    @property
    def hits(self):
        hits = self._native.hits
        return tuple(hits[index] for index in range(len(hits)))

    def __getattr__(self, field):
        return getattr(self._native, field)


class CoupledL2ClockBackend(XCommClockBackend):
    """Use indexed native hits to avoid the two bundled SWIG iterator types.

    The export's xspcomm hit vector resolves its iterator through the generated
    libUT wrapper and aborts in __next__. Keep the native result and dispatch
    intact while using XBackendHitVector.__getitem__ for the same hits.
    """

    def _convert_native_result(self, native_result):
        return super()._convert_native_result(_IndexedRunResult(native_result))
