"""Single owner/driver for the TLBFA input channels.

Inputs are changed only in the falling-edge drive window and held through the
following rising sampling edge.  The clock pin itself is advanced by the
Framework Execution/backend; this driver never calls Step or sets clock.
"""

from __future__ import annotations

from toffee import FallingEdge, RisingEdge

from suites.memblock.mmu.testbenches.tlbfa.env.ucagent.transactions import Context, CycleRequest, FillRequest, LookupRequest, SfenceRequest

from .bundle import BoundPorts, DRIVE_GROUPS


class TLBFADriver:
    """Drive one TLBFA cycle request into the bound input bundles."""

    def __init__(self, dut, ports: BoundPorts):
        self.dut = dut
        self.ports = ports
        self.clock = dut.clock
        for group in DRIVE_GROUPS:
            for pin in getattr(ports, group).values():
                pin.AsImmWrite()
        self._last_values: dict[str, dict[str, int]] | None = None

    @staticmethod
    def encode(req: CycleRequest, *, reset: int = 0) -> dict[str, dict[str, int]]:
        return {
            "reset": {"reset": int(bool(reset))},
            "context": req.context.as_dict(),
            "lookup": {
                "valid": req.lookup.valid,
                "vpn": req.lookup.vpn,
                "s2xlate": req.lookup.s2xlate,
            },
            "fill": req.fill.flat_port_values(),
            "sfence": req.sfence.flat_port_values(),
            "pfclear": {"pf_clear": req.pf_clear},
        }

    def drive_values(self, values: dict[str, dict[str, int]]) -> None:
        for group in DRIVE_GROUPS:
            getattr(self.ports, group).drive(values[group])
        self._last_values = values

    def preload(self, req: CycleRequest, *, reset: int = 0) -> None:
        """Write the initial idle/reset values without advancing the clock."""
        self.drive_values(self.encode(req, reset=reset))

    async def drive_at_fall(self, req: CycleRequest, *, reset: int = 0):
        await FallingEdge(self.clock)
        self.drive_values(self.encode(req, reset=reset))

    async def await_rising(self):
        return await RisingEdge(self.clock)

    async def send_cycle(self, req: CycleRequest, *, reset: int = 0):
        """Present one cycle request and return the sampling rising-edge event."""
        await self.drive_at_fall(req, reset=reset)
        return await self.await_rising()

    def idle_request(self, context: Context | None = None, pf_clear: int = 0) -> CycleRequest:
        return CycleRequest(
            lookup=LookupRequest(valid=0),
            fill=FillRequest(valid=0),
            sfence=SfenceRequest(valid=0),
            context=context or Context(),
            pf_clear=pf_clear,
        )
