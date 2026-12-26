"""Unique channel driver for the PhysicalStoreQueue Toffee environment.

The driver owns every drivable input channel through the bundle ownership
registry and, while running inside an Execution, also claims the same physical
signals through Toffee SignalDriver instances so the reactor rejects a second
driver.  Payloads are complete per channel; a missing field is an error rather
than a silent zero, and withdrawal drives the whole channel payload to idle.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from toffee.components import Driver, SignalDriver
from toffee.triggers import RisingEdge

from .bundle import BundleOwnershipError, PhysicalStoreQueueBundle


@dataclass(frozen=True)
class ChannelRequest:
    """A complete channel payload to be launched by the driver."""

    channel: str
    payload: Mapping[str, Any]


@dataclass(frozen=True)
class DriveReceipt:
    """Synchronous drive receipt used when no active Execution clock is awaited."""

    channel: str
    payload: Mapping[str, int]


class _ChannelSignalOwner(SignalDriver[Any]):
    """SignalDriver used only to claim a channel's physical input leaves."""

    def __init__(self, signals: Any, *, name: str, channel: str):
        super().__init__(signals, name=name)
        self.channel = channel

    def send(self, transaction: Any) -> Any:
        raise RuntimeError(
            "internal SignalDriver claim only; use PhysicalStoreQueueDriver.send"
        )


class PhysicalStoreQueueDriver(Driver[ChannelRequest]):
    """Single owner of all PhysicalStoreQueue input pins except the clock pin."""

    def __init__(
        self,
        bundle: PhysicalStoreQueueBundle,
        *,
        clock: Any | None = None,
        name: str = "psq_driver",
    ):
        self.bundle = bundle
        self.clock = clock
        self.name = name
        self._signal_drivers: dict[str, SignalDriver[Any]] = {}
        for channel in bundle.driver_channels():
            spec = bundle.channel_spec(channel)
            signals = [getattr(bundle.dut, port.pin) for port in spec.input_ports]
            self._signal_drivers[channel] = _ChannelSignalOwner(
                signals, name=f"{name}.{channel}", channel=channel
            )
        self._claimed_bundle = False
        self._claimed_signal = False
        self._closed = False

    @property
    def channels(self) -> tuple[str, ...]:
        return tuple(self._signal_drivers)

    @property
    def claimed(self) -> bool:
        return self._claimed_bundle

    def claim_sync(self) -> "PhysicalStoreQueueDriver":
        """Claim input ownership without an active Execution reactor."""
        if self._closed:
            raise BundleOwnershipError(f"driver {self.name!r} is closed")
        self.bundle.claim_drive(self, self.bundle.driver_channels())
        self._claimed_bundle = True
        return self

    async def __aenter__(self) -> "PhysicalStoreQueueDriver":
        if self._closed:
            raise BundleOwnershipError(f"driver {self.name!r} is closed")
        self.bundle.claim_drive(self, self.bundle.driver_channels())
        claimed: list[SignalDriver[Any]] = []
        try:
            for channel in self.bundle.driver_channels():
                driver = self._signal_drivers[channel]
                await driver.__aenter__()
                claimed.append(driver)
        except BaseException:
            for driver in claimed:
                driver.close()
            self.bundle.release_drive(self)
            raise
        self._claimed_bundle = True
        self._claimed_signal = True
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        self.close()

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        for driver in self._signal_drivers.values():
            driver.close()
        if self._claimed_bundle:
            self.bundle.release_drive(self)
        self._claimed_bundle = False
        self._claimed_signal = False

    def _require_claim(self) -> None:
        if self._closed:
            raise BundleOwnershipError(f"driver {self.name!r} is closed")
        if not self._claimed_bundle:
            raise BundleOwnershipError(
                f"driver {self.name!r} has not claimed its input channels"
            )

    def drive(self, channel: str, payload: Mapping[str, Any]) -> None:
        """Drive one complete channel payload in the current phase."""
        self._require_claim()
        self.bundle.drive_channel(self, channel, payload)

    def withdraw(self, channel: str) -> None:
        """Drive the complete channel payload to its idle zero value."""
        self._require_claim()
        self.bundle.withdraw_channel(self, channel)

    def withdraw_all(self) -> None:
        """Withdraw every driver-owned channel payload."""
        self._require_claim()
        for channel in self.bundle.driver_channels():
            self.bundle.withdraw_channel(self, channel)

    async def send(self, transaction: ChannelRequest) -> Any:
        """Drive a request and await the next rising edge inside an Execution.

        Outside a managed Execution (for example a synchronous self-check of
        the bundle contract), the payload is driven and a DriveReceipt is
        returned; no clock is advanced implicitly.
        """
        if not isinstance(transaction, ChannelRequest):
            raise TypeError("transaction must be a ChannelRequest")
        if not self._claimed_bundle:
            await self.__aenter__()
        self.drive(transaction.channel, transaction.payload)
        if self._claimed_signal and self.clock is not None:
            return await RisingEdge(self.clock)
        return DriveReceipt(
            channel=transaction.channel,
            payload=dict(transaction.payload),
        )

    async def send_channel(self, channel: str, payload: Mapping[str, Any]) -> Any:
        return await self.send(ChannelRequest(channel=channel, payload=payload))
