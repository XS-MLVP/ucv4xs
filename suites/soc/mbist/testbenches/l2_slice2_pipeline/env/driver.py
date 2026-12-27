"""Exclusive Toffee claims for the fixture's clock-independent input groups."""

from collections.abc import Mapping

from toffee import Bundle, CombStable, SignalDriver

from .bundle import Owner, PortBindingError, drive_pins, input_pins


class InputDriver(SignalDriver):
    """Own one input role through Toffee's native signal claim registry."""

    def __init__(self, bundle: Bundle, owner: Owner):
        if owner == "clock":
            raise PortBindingError("The XComm clock backend owns the clock pin")
        self._pins = input_pins(bundle, owner)
        super().__init__(self._pins.values(), name=f"L2Slice_2.{owner}")

    def drive(self, values: Mapping[str, int]) -> None:
        drive_pins(self._pins, values)

    async def send(self, transaction: Mapping[str, int]):
        """Return the explicit settled level event for a standalone drive."""
        self.drive(transaction)
        return await CombStable()
