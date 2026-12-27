"""Drive command, reset and target-return levels as a single input owner."""

from toffee import SignalDriver

from suites.soc.mbist.testbenches.mbist_pipe_l2_prefetcher.coverage import COMMAND
from .bundle import RETURN_INPUTS


# Bind each transaction field by name, independently of the monitor's decode order.
COMMAND_PINS = {
    "request": "mbist_req",
    "broadcast": "mbist_all",
    "array_code": "mbist_array",
    "read_enable": "mbist_readen",
    "write_enable": "mbist_writeen",
    "write_address": "mbist_addr",
    "read_address": "mbist_addr_rd",
    "write_mask": "mbist_be",
    "write_data": "mbist_indata",
}


class MbistDriver(SignalDriver):
    """Drive levels together before an evaluation point.

    No ready signal or acceptance event is exported. The driver cannot map
    a level write or the DUT's echo onto a ready/valid handshake.
    """

    def __init__(self, bundle):
        self._pins = bundle.claim("transaction driver", ("reset", *COMMAND, *RETURN_INPUTS))
        super().__init__(self._pins.values(), name="mbist.command_reset_returns")
        for pin in self._pins.values():
            pin.AsImmWrite()

    async def send(self, *, command=None, reset=None, returns=()):
        if command is not None:
            for field, pin in COMMAND_PINS.items():
                self._pins[pin].ImmSet(getattr(command, field))
        if reset is not None:
            self._pins["reset"].ImmSet(reset)
        for update in returns:
            self._pins[f"toSRAM_{update.lane}_rdata"].ImmSet(update.data)
