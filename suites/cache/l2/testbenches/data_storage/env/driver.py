"""The single owner of DataStorage input transactions."""

from dataclasses import replace

from toffee import SignalDriver
from toffee.triggers import RisingEdge

from .bundle import PORT_SPECS
from suites.cache.l2.testbenches.data_storage.transactions import (
    MainRequest, MbistCommand, SliceControls, require_bool, require_uid, require_uint,
)


_FUNCTIONAL_FIELDS = {
    "io_en": "enable",
    "io_req_valid": "valid",
    "io_req_bits_way": "way",
    "io_req_bits_set": "set_index",
    "io_req_bits_wen": "write",
    "io_wdata_data": "payload",
}
_MBIST_FIELDS = {
    "boreChildrenBd_bore_array": "array",
    "boreChildrenBd_bore_all": "all_slices",
    "boreChildrenBd_bore_req": "request",
    "boreChildrenBd_bore_writeen": "write",
    "boreChildrenBd_bore_be": "byte_enable",
    "boreChildrenBd_bore_addr": "address",
    "boreChildrenBd_bore_indata": "data",
    "boreChildrenBd_bore_readen": "read",
    "boreChildrenBd_bore_addr_rd": "read_address",
}
_SLICE_FIELDS = {
    "ram_hold": "hold",
    "ram_bypass": "bypass",
    "ram_bp_clken": "bypass_clock_enable",
    "ram_aux_clk": "auxiliary_clock",
    "ram_aux_ckbp": "auxiliary_clock_bypass",
    "ram_mcp_hold": "memory_clock_hold",
    "cgen": "clock_generate_enable",
}


def slice_fields(index):
    require_uint("slice_index", index, 3)
    prefix = "sigFromSrams_bore_" if index == 0 else f"sigFromSrams_bore_{index}_"
    return {prefix + port: field for port, field in _SLICE_FIELDS.items()}


_DRIVEN_INPUTS = ("reset", *_FUNCTIONAL_FIELDS, *_MBIST_FIELDS, *(
    port for index in range(8) for port in slice_fields(index)
))


def _encode(transaction, fields):
    values = {}
    for port, field in fields.items():
        value = getattr(transaction, field)
        width = PORT_SPECS[port].width
        if width == 1:
            require_bool(field, value)
            value = int(value)
        else:
            require_uint(field, value, width)
        values[port] = value
    return values


class DataStorageDriver(SignalDriver):
    """Owns reset and all non-clock inputs through typed transaction methods."""

    def __init__(self, bundle, prepare_edge=None):
        self.bundle = bundle
        self.prepare_edge = prepare_edge
        signals = bundle.claim_inputs("data_storage_driver", _DRIVEN_INPUTS)
        super().__init__(signals, name="data_storage_driver")
        self._clock = bundle["clock"]

    @property
    def clock(self):
        return self._clock

    def _write_inputs(self, values):
        for name, value in values.items():
            # Stage before the native edge. Queued writes can be visible in
            # the pin cache before the RTL has sampled them.
            self.bundle[name].ImmSet(value)

    def idle_functional(self):
        """Withdraw ordinary input qualification after its falling sample."""
        self._write_inputs(dict.fromkeys(_FUNCTIONAL_FIELDS, 0))

    def set_reset(self, asserted):
        require_bool("asserted", asserted)
        if asserted:
            self._write_inputs(dict.fromkeys(_DRIVEN_INPUTS[1:], 0))
        self._write_inputs({"reset": int(asserted)})

    @staticmethod
    def request_values(transaction):
        if type(transaction) is not MainRequest:
            raise TypeError("request requires MainRequest")
        require_uid(transaction.uid)
        return _encode(transaction, _FUNCTIONAL_FIELDS)

    @staticmethod
    def command_values(transaction):
        if type(transaction) is not MbistCommand:
            raise TypeError("command requires MbistCommand")
        require_uid(transaction.uid)
        return _encode(transaction, _MBIST_FIELDS)

    @staticmethod
    def control_values(transaction):
        if type(transaction) is not SliceControls:
            raise TypeError("controls requires SliceControls")
        return _encode(transaction, slice_fields(transaction.slice_index))

    def stage_request(self, transaction):
        self._write_inputs(self.request_values(transaction))

    async def send(self, transaction):
        self.stage_request(transaction)
        return await self._wait_for_edge()

    async def command(self, transaction: MbistCommand):
        self._write_inputs(self.command_values(transaction))
        return await self._wait_for_edge()

    async def _wait_for_edge(self):
        if self.prepare_edge is not None:
            self.prepare_edge()
        return await RisingEdge(self._clock)

    def controls(self, transaction: SliceControls):
        self._write_inputs(self.control_values(transaction))

    def pulse_level(self, transaction: SliceControls, high: bool):
        self.controls(replace(transaction, auxiliary_clock=high))
