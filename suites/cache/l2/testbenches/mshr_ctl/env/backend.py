"""Bridge the packaged MSHRCtl SWIG iterator ABI at the XComm boundary."""

from toffee import XCommClockBackend


class _IndexedNativeResult:
    """Expose every hit in order through the native vector's indexed API."""

    def __init__(self, result):
        self._result = result

    @property
    def hits(self):
        hits = self._result.hits
        for index in range(len(hits)):
            yield hits[index]

    def __getattr__(self, name):
        return getattr(self._result, name)


class MSHRXCommBackend(XCommClockBackend):
    """Use the real XTriggerEngine and its original event conversion.

    In the pinned Picker package the generated DUT wrapper registers its
    SwigPyIterator for XComm vectors. Calling next() on that proxy aborts
    the process. The vector's own indexed access avoids the foreign proxy
    and keeps the native count, ordering, handle, tick, and phase intact.
    See results/20261222T073633Z-6c7c69cc and results/20261222T073817Z-63894f3f.
    """

    def _convert_native_result(self, native_result):
        return super()._convert_native_result(_IndexedNativeResult(native_result))
