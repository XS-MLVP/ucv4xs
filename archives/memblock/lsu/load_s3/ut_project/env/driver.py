"""Unique input driver for LoadUnitS3.

One driver owns every drivable input pin (all inputs except clock, which is
owned by XClock/backend).  It reuses Toffee SignalDriver claim/lifecycle and
an explicit OwnershipRegistry for single-owner checks.  Complete input
transactions must list every drivable input; missing fields raise instead of
being silently defaulted.  Duplicate drives within one cycle and attempts to
drive outputs/clock are rejected.
"""

from __future__ import annotations

from typing import Any, Mapping

from toffee import CombStable, SignalDriver

from .bundle import (
    DuplicatePortError,
    LoadUnitS3Bundle,
    MissingFieldError,
    OwnershipRegistry,
)


class LoadUnitS3InputDriver(SignalDriver):
    """Single owner and writer for all non-clock input ports."""

    def __init__(
        self,
        bundle: LoadUnitS3Bundle,
        ownership: OwnershipRegistry,
        *,
        owner: str = "input_driver",
    ) -> None:
        self.bundle = bundle
        self.ownership = ownership
        self.owner = owner
        self._pending: set[str] = set()
        signals = [bundle._signals[name] for name in bundle.drivable_input_ports]
        super().__init__(signals, name=owner)

    async def __aenter__(self) -> "LoadUnitS3InputDriver":
        self.ownership.claim(self.owner, self.bundle.drivable_input_ports)
        try:
            await super().__aenter__()
        except BaseException:
            self.ownership.release(self.owner)
            raise
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        await super().__aexit__(exc_type, exc, traceback)

    def close(self) -> None:
        super().close()
        self.ownership.release(self.owner)
        self._pending.clear()

    def drive(
        self,
        values: Mapping[str, Any],
        *,
        complete: bool = True,
        allow_repeat: bool = False,
    ) -> dict[str, int]:
        """Drive inputs after validating ownership, fields and duplicates."""
        if complete:
            normalized = self.bundle.validate_inputs_complete(values)
        else:
            normalized = dict(self.bundle.normalize_drive(values))
        if not allow_repeat:
            duplicates = sorted(self._pending & set(normalized))
            if duplicates:
                raise DuplicatePortError(
                    "ports already driven in this cycle without commit: "
                    + ", ".join(duplicates)
                )
        self.bundle.write_inputs(normalized)
        self._pending.update(normalized)
        return normalized

    def drive_idle(self, *, allow_repeat: bool = False) -> dict[str, int]:
        """Drive an explicit complete idle input mapping (all zeros)."""
        return self.drive(
            self.bundle.idle_inputs(), complete=True, allow_repeat=allow_repeat
        )

    def commit_cycle(self) -> None:
        """Mark the current driven inputs as observed by the comb snapshot."""
        self._pending.clear()

    def pending_ports(self) -> tuple[str, ...]:
        return tuple(sorted(self._pending))

    async def send(self, transaction: Mapping[str, Any]):
        """Drive one complete input transaction and await comb evaluation."""
        self.drive(transaction, complete=True)
        return await CombStable()


__all__ = ["LoadUnitS3InputDriver"];
