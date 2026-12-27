"""Own the non-clock inputs and apply complete, validated drive vectors."""

from toffee import CombStable, SignalDriver

from .bundle import DRIVEN, PORTS, driver_pins


class SliceDriver(SignalDriver):
    def __init__(self, bundle):
        super().__init__(driver_pins(bundle), name="slice3 inputs")
        self._bundle = bundle

    async def send(self, transaction):
        """Drive a complete vector and wait for combinational settling."""
        missing = set(DRIVEN) - transaction.keys()
        unexpected = transaction.keys() - set(DRIVEN)
        if missing or unexpected:
            raise ValueError(
                f"Slice 3 input vector: missing={sorted(missing)}, "
                f"unexpected={sorted(unexpected)}"
            )
        for name in DRIVEN:
            value = transaction[name]
            if type(value) is not int or not 0 <= value < 1 << PORTS[name][1]:
                raise ValueError(
                    f"{name}: value {value!r} does not fit the input width"
                )
        self._claim()
        for name, pin in zip(
            DRIVEN, driver_pins(self._bundle), strict=True
        ):
            pin.ImmSet(transaction[name])
        return await CombStable()
