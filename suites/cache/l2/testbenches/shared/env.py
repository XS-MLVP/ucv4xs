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


class IndexedClockBackend(XCommClockBackend):
    """Preserve native trigger order without the Picker SWIG iterator abort."""

    def _convert_native_result(self, result, *args, **kwargs):
        return super()._convert_native_result(_IndexedNativeResult(result), *args, **kwargs)


class SinkAKeyword:
    """Drive a standalone slice between edges and read its real SinkA output."""

    def __init__(self, dut, instance):
        self._dut = dut
        self._output = dut.GetInternalSignal(f"{instance}.sinkA.io_task_bits_isKeyword")
        if self._output is None:
            raise ValueError(f"missing SinkA keyword observation for {instance}")
        dut.reset.ImmSet(0)

    def sample(self, valid, keyword):
        self._dut.io_in_a_valid.ImmSet(valid)
        self._dut.io_in_a_bits_echo_isKeyword.ImmSet(keyword)
        self._dut.RefreshComb()
        return int(self._output.value)
