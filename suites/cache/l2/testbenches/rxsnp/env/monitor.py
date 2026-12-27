"""Capture all public RXSNP channels once at the settled low phase."""

from types import MappingProxyType

from toffee import CombStable, SamplingMonitor

from suites.cache.l2.testbenches.rxsnp.transactions import EdgeSnapshot, SlotState


def _values(bundle):
    return {name: int(pin.value) for name, pin in bundle.items()}


def make_monitor(ports):
    def capture(_event):
        target_valid = bool(ports.target.valid.value)
        return EdgeSnapshot(
            reset=bool(ports.control.reset.value),
            source_valid=bool(ports.source.valid.value),
            source_ready=bool(ports.source.ready.value),
            source=MappingProxyType(_values(ports.source.payload)),
            target_valid=target_valid,
            target_ready=bool(ports.target.ready.value),
            task=MappingProxyType(_values(ports.target.payload)) if target_valid else None,
            slots=tuple(
                SlotState(
                    **{**_values(slot), "valid": bool(slot.valid.value)}
                )
                for slot in ports.slots
            ),
        )

    return SamplingMonitor(CombStable(ports.control.clock), capture=capture)
