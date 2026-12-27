"""Strict binding and input ownership for the registered RXRSP wrapper."""

from importlib import import_module
from typing import Mapping
from weakref import WeakKeyDictionary

from toffee import Bundle

import xspcomm as xsp


INPUT_PORTS = (
    ("valid", "io_out_valid", 1),
    ("src_id", "io_out_bits_srcID", 11),
    ("txn_id", "io_out_bits_txnID", 12),
    ("opcode", "io_out_bits_opcode", 5),
    ("resp_err", "io_out_bits_respErr", 2),
    ("resp", "io_out_bits_resp", 3),
    ("db_id", "io_out_bits_dbID", 12),
    ("pcrd_type", "io_out_bits_pCrdType", 4),
    ("trace_tag", "io_out_bits_traceTag", 1),
)
OUTPUT_PORTS = (
    ("valid", "io_in_valid", 1),
    ("mshr_id", "io_in_mshrId", 8),
    ("chi_opcode", "io_in_respInfo_chiOpcode", 7),
    ("src_id", "io_in_respInfo_srcID", 11),
    ("db_id", "io_in_respInfo_dbID", 12),
    ("resp", "io_in_respInfo_resp", 3),
    ("pcrd_type", "io_in_respInfo_pCrdType", 4),
    ("resp_err", "io_in_respInfo_respErr", 2),
    ("trace_tag", "io_in_respInfo_traceTag", 1),
)


class PortBindingError(ValueError):
    """A native signal or whole-vector binding disagrees with the contract."""


class DriveOwnershipError(RuntimeError):
    """A writer tried to claim or use pins belonging to another writer."""


class RxrspBundle(Bundle):
    """Bind the exact physical leaf ports and claim all nine inputs as a group."""

    # Claims follow the native wrapper instance, including across Bundle objects.
    _claims = WeakKeyDictionary()

    def __init__(self, dut):
        self._xdata = import_module(type(dut).__module__).xsp.XData
        expected = {pin for _, pin, _ in INPUT_PORTS + OUTPUT_PORTS}
        exported = {name for name, value in vars(dut).items() if isinstance(value, self._xdata)}
        if expected != exported:
            raise PortBindingError(
                f"RXRSP port set mismatch: missing={sorted(expected - exported)}, "
                f"unexpected={sorted(exported - expected)}"
            )
        # The installed Toffee Bundle accepts an explicit field mapping.
        # Bind the native XData objects directly under their physical names.
        super().__init__({pin: getattr(dut, pin) for pin in sorted(expected)}, path="rxrsp")
        self._dut = dut
        self._claim_token = object()
        pointers = {}
        self._inputs = self._bind(INPUT_PORTS, xsp.XData.In, pointers)
        self._outputs = self._bind(OUTPUT_PORTS, xsp.XData.Out, pointers)

    def _bind(self, layout, direction, pointers):
        bound = {}
        for _, pin, expected_width in layout:
            signal = self.get(pin)
            port_signal = getattr(self._dut, pin)
            if not isinstance(signal, self._xdata) or int(port_signal.this) != int(signal.this):
                raise PortBindingError(f"{pin}: Toffee Bundle did not bind the native wrapper pin")
            pointer = int(signal.this)
            if pointer in pointers:
                raise PortBindingError(f"{pin}: duplicate native XData binding with {pointers[pointer]}")
            pointers[pointer] = pin

            # Picker/XData represent a Verilog scalar with native width zero.
            width = max(1, signal.mWidth)
            if width != expected_width or signal.mIOType != direction:
                raise PortBindingError(
                    f"{pin}: native width/direction {width}/{signal.mIOType}, "
                    f"expected {expected_width}/{direction}"
                )
            bound[pin] = signal
        return bound

    def claim_inputs(self, owner):
        """Give one owner write access to the complete input group."""
        if owner is None or self._dut in self._claims:
            raise DriveOwnershipError("RXRSP input claim conflict")
        for signal in self._inputs.values():
            signal.AsImmWrite()
        self._claims[self._dut] = (self._claim_token, owner)

    def _require_owner(self, owner):
        claim = self._claims.get(self._dut)
        if claim is None or claim[0] is not self._claim_token or claim[1] is not owner:
            raise DriveOwnershipError("RXRSP write or release requires the active input claim")

    def release_inputs(self, owner):
        self._require_owner(owner)
        del self._claims[self._dut]

    def write_inputs(self, owner, values: Mapping[str, int]):
        """Validate the entire vector before writing any pin."""
        self._require_owner(owner)
        if values.keys() != self._inputs.keys():
            raise PortBindingError(
                f"RXRSP input vector mismatch: missing={sorted(self._inputs.keys() - values.keys())}, "
                f"unexpected={sorted(values.keys() - self._inputs.keys())}"
            )
        for _, pin, width in INPUT_PORTS:
            value = values[pin]
            if not isinstance(value, int) or not 0 <= value < (1 << width):
                raise PortBindingError(f"{pin}: expected a {width}-bit input, got {value!r}")
        for pin, signal in self._inputs.items():
            signal.value = values[pin]

    def read_inputs(self):
        return {pin: int(signal.value) for pin, signal in self._inputs.items()}

    def read_outputs(self):
        return {pin: int(signal.value) for pin, signal in self._outputs.items()}
