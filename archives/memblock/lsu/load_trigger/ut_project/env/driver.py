"""Single-owner input driver for the MemTrigger combinational DUT.

MemTrigger has no clock or handshake port.  The driver owns all 38 input
leaves exposed by the validated Bundle and writes one complete combinational
input vector per transaction, then waits for the combinational stable
observation phase.  It never claims or drives the DUT output.
"""

from __future__ import annotations

from typing import Any, Mapping

from toffee import CombStable, SignalDriver

from .bundle import (
    BundleBindingError,
    INPUT_PORT_NAMES,
    MemTriggerPorts,
)

__all__ = ["MemTriggerInputDriver"]


class MemTriggerInputDriver(SignalDriver[Any]):
    """The single owner and driver of all MemTrigger input leaves.

    All 38 input leaves are claimed together in the active Execution.  A
    second driver claiming any of the same physical ports is rejected by the
    reactor's claim_driver conflict check.  DUT outputs are never claimed or
    driven.  Immediate write mode ensures each combinational vector reaches
    the DUT before the observer samples the stable output.
    """

    def __init__(self, ports: MemTriggerPorts):
        signals = ports.input_signals()
        if len(signals) != len(INPUT_PORT_NAMES):
            raise BundleBindingError(
                "input driver must own all "
                f"{len(INPUT_PORT_NAMES)} input ports, got {len(signals)}"
            )
        for path, leaf in ports.inputs.leaves():
            if callable(getattr(leaf, "IsOutIO", None)) and leaf.IsOutIO():
                raise BundleBindingError(
                    f"input driver refuses DUT output leaf {path!r}"
                )
        super().__init__(signals, name="memtrigger.input_driver")
        self.ports = ports
        for signal in signals:
            signal.AsImmWrite()

    def _encode(self, transaction: Any) -> Mapping[str, Any]:
        encoder = getattr(transaction, "to_bundle_values", None)
        if callable(encoder):
            transaction = encoder()
        if not isinstance(transaction, Mapping):
            raise TypeError(
                "MemTrigger input transaction must be a mapping matching the "
                "input Bundle shape or provide to_bundle_values()"
            )
        return transaction

    async def send(self, transaction: Any) -> Any:
        values = self._encode(transaction)
        self.ports.inputs.drive(values)
        return await CombStable()
