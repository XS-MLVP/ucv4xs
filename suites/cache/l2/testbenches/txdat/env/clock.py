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

    The registered wave/runtime builds load two wrappers for SwigPyIterator.
    The iterator dispatched to libUT_txdat aborts in __next__ (run
    20261205T100720Z-1b08ab37). The xspcomm vector's indexed accessor keeps
    hit order and content intact. Toffee still interprets every hit, manages
    phases and owns all clock advancement. No module or generated asset is
    patched.
    """

    def _convert_native_result(self, native_result):
        return super()._convert_native_result(_IndexedResult(native_result))
