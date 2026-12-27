"""TXDAT native hit-vector interoperability with the registered Picker package."""

from toffee import XCommClockBackend


class _IndexedResult:
    def __init__(self, result):
        self._result = result
        vector = result.hits
        self.hits = tuple(vector[index] for index in range(len(vector)))

    def __getattr__(self, name):
        return getattr(self._result, name)


class TxdatClockBackend(XCommClockBackend):
    """Use index access for the package's SWIG hit vector.

    The registered runtime can load two wrappers for SwigPyIterator. Indexed
    access keeps hit order/content and still lets Toffee interpret every hit and
    own all native clock advancement. No generated package file is patched.
    """

    def _convert_native_result(self, native_result):
        return super()._convert_native_result(_IndexedResult(native_result))
