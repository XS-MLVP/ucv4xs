"""Cycle-level unique input driver for LoadQueueRAR.

The DUT has three query lanes plus single-cycle redirect/release/revoke
events and a level ldWbPtr input.  A single Toffee `SyncDriver` owns every
drivable input port (through `PortOwnership` claims) so one clock edge samples
one complete, consistent input vector.  The driver writes only its owned
Bundle view and advances time only through Toffee triggers; it never calls
`Step` directly.
"""

from __future__ import annotations

from typing import Any

from toffee import FallingEdge, RisingEdge, SyncDriver, XPhase

from transactions import CycleInputs, LANE_COUNT
from .bundle import (
    DRIVER_OWNERS,
    INPUT_PORTS,
    LoadQueueRARBundle,
    PortOwnership,
)


DRIVER_INPUT_PORTS: tuple[str, ...] = tuple(
    name for name in INPUT_PORTS if name != "clock"
)


def encode_cycle_inputs(cycle: CycleInputs) -> dict[str, int]:
    """Encode one transaction-level cycle into every owned DUT input pin."""
    if not isinstance(cycle, CycleInputs):
        raise TypeError("CycleInputDriver expects a CycleInputs transaction")
    values = {name: 0 for name in DRIVER_INPUT_PORTS}
    values["reset"] = cycle.reset

    redirect = cycle.redirect
    if redirect is not None:
        values["io_redirect_valid"] = 1
        values["io_redirect_bits_level"] = redirect.level
        values["io_redirect_bits_robIdx_flag"] = redirect.rob.flag
        values["io_redirect_bits_robIdx_value"] = redirect.rob.value
        values["io_redirect_bits_robIdx_isFormer"] = redirect.rob.is_former

    for lane in range(LANE_COUNT):
        prefix = f"io_query_{lane}_"
        values[prefix + "revokeLastCycle"] = cycle.revoke_last[lane]
        values[prefix + "revokeLastLastCycle"] = cycle.revoke_last_last[lane]
        request = cycle.queries[lane]
        if request is None:
            continue
        values[prefix + "req_valid"] = 1
        values[prefix + "req_bits_robIdx_flag"] = request.rob.flag
        values[prefix + "req_bits_robIdx_value"] = request.rob.value
        values[prefix + "req_bits_robIdx_isFormer"] = request.rob.is_former
        values[prefix + "req_bits_paddr"] = request.paddr
        values[prefix + "req_bits_lqIdx_flag"] = request.lq.flag
        values[prefix + "req_bits_lqIdx_value"] = request.lq.value
        values[prefix + "req_bits_dataValid"] = request.data_valid
        values[prefix + "req_bits_nc"] = request.nc

    release = cycle.release
    if release is not None:
        values["io_release_valid"] = 1
        values["io_release_bits_paddr"] = release.paddr

    values["io_ldWbPtr_flag"] = cycle.ld_wb_ptr.flag
    values["io_ldWbPtr_value"] = cycle.ld_wb_ptr.value
    return values


class CycleInputDriver(SyncDriver[CycleInputs]):
    """Drive one complete CycleInputs vector and await its sampling edge."""

    def __init__(
        self,
        clock: Any,
        backend: Any,
        bundle: LoadQueueRARBundle,
        ownership: PortOwnership,
        *,
        name: str = "loadqueerar.cycle_driver",
    ) -> None:
        self.clock = clock
        self.backend = backend
        self._ownership = ownership
        self._claims: dict[str, LoadQueueRARBundle] = {}
        for owner in DRIVER_OWNERS:
            self._claims[owner] = ownership.claim_owned(owner)
        claimed_names = {
            name for owner in DRIVER_OWNERS for name in self._claims[owner]
        }
        if claimed_names != set(DRIVER_INPUT_PORTS):
            raise ValueError(
                "driver claim does not cover exactly the declared input ports"
            )
        names = DRIVER_INPUT_PORTS
        self._input_bundle = LoadQueueRARBundle(
            {port: bundle[port] for port in names},
            path="loadqueerar.inputs",
        )
        super().__init__(
            tuple(self._input_bundle[port] for port in names), name=name
        )

    @property
    def input_bundle(self) -> LoadQueueRARBundle:
        return self._input_bundle

    async def _drive_one(self, request: CycleInputs):
        if self.backend.phase is not XPhase.FALLING_STABLE:
            await FallingEdge(self.clock)
        self._input_bundle.drive(encode_cycle_inputs(request))
        for _, signal in self._input_bundle.leaves():
            is_rise = getattr(signal, "IsRiseWrite", None)
            if callable(is_rise) and is_rise():
                signal.WriteOnRise()
        self.backend.refresh_comb()
        return await RisingEdge(self.clock)

    def close(self) -> None:
        super().close()
        for owner in DRIVER_OWNERS:
            self._ownership.release(owner)
