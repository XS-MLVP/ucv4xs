"""The single owner of every input pin of the PipelineConnectPipe DUT."""

from suites.backend.ctrl.testbenches.pipeline_connect_pipe.transactions import PAYLOAD_NAMES, InTransaction, TransactionError, validate_level


class DriverError(RuntimeError):
    """Raised when the driver is asked to drive an illegal request."""


class PipelineDriver:
    """Drive upstream/control inputs; never reads the DUT output as expected."""

    def __init__(self, bundle):
        self.bundle = bundle
        self.dut = bundle.dut
        self.claim_names = bundle.input_pin_names() + ("clock",)
        self.bundle.claim("driver", self.claim_names)
        self.in_valid_pin = self.dut.io_in_valid
        self.out_ready_pin = self.dut.io_out_ready
        self.right_out_fire_pin = self.dut.io_rightOutFire
        self.is_flush_pin = self.dut.io_isFlush
        self.reset_pin = self.dut.reset
        self.clock = self.dut.clock
        self.input_pins = {name: getattr(self.dut, "io_in_bits_" + name) for name in PAYLOAD_NAMES}
        self._offered = None
        self._out_ready = 0
        self._right_out_fire = 0
        self._is_flush = 0
        self._reset = 0

    @property
    def offered(self):
        return self._offered

    def initialize(self):
        # reset is an asynchronous level, so it must be written immediately and
        # not deferred to the next rising edge like the clocked data inputs.
        try:
            self.reset_pin.AsImmWrite()
        except Exception:
            pass
        self.reset_pin.value = 0
        self.in_valid_pin.value = 0
        self.out_ready_pin.value = 0
        self.right_out_fire_pin.value = 0
        self.is_flush_pin.value = 0
        for pin in self.input_pins.values():
            pin.value = 0
        self._offered = None
        self._out_ready = 0
        self._right_out_fire = 0
        self._is_flush = 0
        self._reset = 0

    def set_reset(self, level):
        level = validate_level("reset", level)
        if level is None:
            raise TransactionError("reset must be 0 or 1, got None")
        self._reset = level
        self.reset_pin.value = self._reset

    def drive(
        self,
        transaction=None,
        *,
        out_ready=None,
        right_out_fire=None,
        is_flush=None,
    ):
        """Drive one upstream transaction and optional control levels.

        Legal-domain checks happen before any pin is written, so a rejected
        call leaves the DUT drive state unchanged.  ``transaction`` must be an
        ``InTransaction``; the control levels must be exactly 0 or 1.
        """
        out_ready = validate_level("out_ready", out_ready)
        right_out_fire = validate_level("right_out_fire", right_out_fire)
        is_flush = validate_level("is_flush", is_flush)
        if transaction is not None and not isinstance(transaction, InTransaction):
            raise DriverError("driver expects an InTransaction, got %r" % (transaction,))

        if transaction is not None:
            values = transaction.port_values()
            for name in PAYLOAD_NAMES:
                self.input_pins[name].value = values[name]
            self.in_valid_pin.value = 1
            self._offered = transaction
        else:
            self.in_valid_pin.value = 0
            self._offered = None
        if out_ready is not None:
            self._out_ready = out_ready
        if right_out_fire is not None:
            self._right_out_fire = right_out_fire
        if is_flush is not None:
            self._is_flush = is_flush
        self.out_ready_pin.value = self._out_ready
        self.right_out_fire_pin.value = self._right_out_fire
        self.is_flush_pin.value = self._is_flush

    def hold(self):
        """Re-apply the current request so a blocked offer stays stable."""
        if self._offered is not None:
            values = self._offered.fields
            for name in PAYLOAD_NAMES:
                self.input_pins[name].value = values[name]
            self.in_valid_pin.value = 1
        self.out_ready_pin.value = self._out_ready
        self.right_out_fire_pin.value = self._right_out_fire
        self.is_flush_pin.value = self._is_flush

    def stop_offer(self):
        """Deassert the upstream valid without touching other controls."""
        self.in_valid_pin.value = 0
        self._offered = None

    def state(self):
        return {
            "offered": None if self._offered is None else self._offered.uid,
            "out_ready": self._out_ready,
            "right_out_fire": self._right_out_fire,
            "is_flush": self._is_flush,
            "reset": self._reset,
        }


__all__ = ["DriverError", "PipelineDriver"]
