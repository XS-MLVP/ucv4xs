"""Single-owner input driver for the IssueQueueFaluFmulFdiv_1 environment.

The DUT has no input ready: a request is accepted on a rising edge while its
``valid`` is high.  Toffee's ``ReadyValid``/``SyncSingleCycleDriver`` protocol
drivers assume a ready handshake the DUT does not export, so this module owns the
input bundles directly:

* it configures every drivable pin as immediate-write, which is required for the
  value to be sampled by the next ``ClockCycles`` edge (direct ``.value`` writes
  can otherwise be observed one edge late);
* it asserts whole payload bundles (never partial field writes that could leave
  stale override bits), and drives idle zeros on release;
* it is the only component that writes input pins; the environment is the only
  component that advances the clock.
"""

from __future__ import annotations

from typing import Any, Mapping

from suites.backend.fp_region.testbenches.iq_falu_fmul_fdiv_1.env import bundle as bundle_mod


class InputDriver:
    """Write input channels through their Toffee Bundles."""

    def __init__(self, dut: Any, bundles: Mapping[str, Any]) -> None:
        self.dut = dut
        self.bundles = bundles
        self._configured: set[str] = set()
        for name in bundle_mod.DRIVABLE_CHANNELS:
            if name == "control":
                continue
            if name not in bundles:
                raise bundle_mod.MissingPortError(
                    f"driver channel '{name}' has no bound Bundle"
                )
            self._configure(name)

    def _configure(self, channel: str) -> None:
        if channel in self._configured:
            return
        for _, spec in bundle_mod.leaves_of(channel):
            getattr(self.dut, spec.port).AsImmWrite()
        self._configured.add(channel)

    def _require_drivable(self, channel: str) -> None:
        if channel not in self.bundles:
            raise bundle_mod.BundleContractError(f"unknown channel '{channel}'")
        if bundle_mod.owner_of(channel) != bundle_mod.DRIVER:
            raise bundle_mod.BundleContractError(
                f"channel '{channel}' is not a driver-owned input channel"
            )

    def drive(self, channel: str, fields: Mapping[str, int]) -> None:
        """Assert a channel for the next edge; omitted fields are driven idle."""
        self._require_drivable(channel)
        self._configure(channel)
        self.bundles[channel].drive(bundle_mod.encode(channel, fields))

    def drive_value(self, channel: str, value: Mapping[str, Any]) -> None:
        self._require_drivable(channel)
        self.bundles[channel].drive(value)

    def idle(self, channel: str) -> None:
        self._require_drivable(channel)
        self.bundles[channel].drive(bundle_mod.zero_value(channel))

    def idle_all(self) -> None:
        for name in bundle_mod.DRIVABLE_CHANNELS:
            if name != "control" and name in self.bundles:
                self.idle(name)

    def reset(self) -> None:
        """Drive the harness-owned async reset (the env pulses it)."""
        self.dut.reset.AsImmWrite()
        self.dut.reset.value = 0
