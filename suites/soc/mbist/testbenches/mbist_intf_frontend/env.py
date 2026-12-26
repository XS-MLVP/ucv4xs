from toffee import Bundle
from toffee.data import drive_data
from toffee.signals import sample_signal, signal_width

from .checker import check_transfer
from .coverage import checked_controls, controls
from .transactions import Transfer, WIDTHS


class Environment:
    def __init__(self, dut):
        self._dut = dut
        self._inputs = Bundle(
            array=dut.mbist_array, broadcast=dut.mbist_all, request=dut.mbist_req,
            write=dut.mbist_writeen, mask=dut.mbist_be, write_address=dut.mbist_addr,
            write_data=dut.mbist_indata, read=dut.mbist_readen, read_address=dut.mbist_addr_rd,
            acknowledge=dut.toPipeline_0_ack, read_data=dut.toPipeline_0_outdata,
        )
        self._outputs = Bundle(
            array=dut.toPipeline_0_array, broadcast=dut.toPipeline_0_all, request=dut.toPipeline_0_req,
            write=dut.toPipeline_0_writeen, mask=dut.toPipeline_0_be, write_address=dut.toPipeline_0_addr,
            write_data=dut.toPipeline_0_indata, read=dut.toPipeline_0_readen,
            read_address=dut.toPipeline_0_addr_rd, acknowledge=dut.mbist_ack, read_data=dut.mbist_outdata,
        )
        for bundle in (self._inputs, self._outputs):
            if {name: signal_width(pin) for name, pin in bundle.items()} != WIDTHS:
                raise ValueError("frontend MBIST field widths changed")
        for pin in self._inputs.values():
            pin.AsImmWrite()
        self._coverage = checked_controls()

    def exchange(self, transfer: Transfer) -> Transfer:
        drive_data(self._inputs, vars(transfer))
        self._dut.RefreshComb()
        outputs = {name: sample_signal(pin).as_int() for name, pin in self._outputs.items()}
        check_transfer(transfer, outputs)
        self._coverage.sample({"controls": controls(transfer)})
        return Transfer(**outputs)

    def require_all_controls(self):
        self._coverage.assert_coverage(100)
