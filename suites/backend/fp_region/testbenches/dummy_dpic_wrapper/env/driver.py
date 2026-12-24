"""Unique-pin driver for ``DummyDPICWrapper_PhyFpRegState``.

The DUT has no ready/valid handshake: a producer simply holds the payload
stable before a ``clock`` rising edge.  Toffee's ``SignalDriver``/``SyncDriver``
are aimed at handshake or synchronously accepted buses, so this small driver is
justified: it owns ``reset``/``values``/``coreid`` exactly once through
:class:`env.bundle.PortOwnership`, writes all fields from an immutable
:class:`env.transactions.Stimulus` and keeps the offered history as the
independent expected source.  It never reads DUT behaviour back into a request.
"""

from __future__ import annotations

from .bundle import PhyFpRegBundle, PortOwnership
from .transactions import Stimulus


class DriverOwnershipError(RuntimeError):
    """The driver could not get exclusive ownership of its pins."""


class PhyFpRegDriver:
    """Writes a complete stimulus and records exactly what was offered."""

    def __init__(
        self,
        bundle: PhyFpRegBundle,
        ownership: PortOwnership,
        *,
        owner: str = "env.driver",
    ) -> None:
        self._bundle = bundle
        self._ownership = ownership
        self._owner = owner
        self._offered: list[Stimulus] = []
        try:
            ownership.claim(owner, ("reset", "values", "coreid"))
        except Exception as error:  # normalize ownership failures
            raise DriverOwnershipError(str(error)) from error

    @property
    def offered(self) -> tuple[Stimulus, ...]:
        return tuple(self._offered)

    def offer(self, stimulus: Stimulus) -> Stimulus:
        """Drive one complete payload; no field is defaulted."""

        if not isinstance(stimulus, Stimulus):
            raise DriverOwnershipError(
                f"driver only accepts Stimulus, got {type(stimulus).__name__}"
            )
        self._bundle.write_inputs(
            values=stimulus.values,
            coreid=stimulus.coreid,
            reset=stimulus.reset,
        )
        self._offered.append(stimulus)
        return stimulus

    def release(self) -> None:
        self._ownership.release(self._owner)
