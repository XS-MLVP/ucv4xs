"""Single owner driver for the DuplicatedTagArray input ports.

All functional, MBIST/DFT-tieoff and reset writes go through this driver.
The driver claims the real Bundle input leaves in the active Execution and
records the same ownership in the Bundle ownership registry.  Timing
advancement is performed by the shared Execution via ClockCycles; this class
never calls DUT.Step directly.
"""

from __future__ import annotations

from typing import Iterable, Mapping

from toffee import SyncDriver
from toffee.triggers import ClockCycles

from env.bundle import DuplicatedTagArrayBundle, PORT_SPECS
from transactions import MbistRequest, ReadRequest, WriteRequest


class DuplicatedTagArrayDriver(SyncDriver):
    """Own every non-clock input port and apply cycle-level requests."""

    OWNER_GROUPS = (
        "reset_controller",
        "functional_read_driver",
        "functional_write_driver",
        "mbist_driver",
        "dft_tieoff_driver",
    )

    def __init__(
        self,
        bundle: DuplicatedTagArrayBundle,
        clock,
    ) -> None:
        self.bundle = bundle
        self.clock = clock
        self._input_names = tuple(
            spec.name
            for spec in PORT_SPECS
            if spec.direction == "in" and spec.name != "clock"
        )
        signals = [getattr(bundle, name) for name in self._input_names]
        super().__init__(signals, name="duplicated_tag_array_driver")
        self._idle_values = {name: 0 for name in self._input_names}

    async def __aenter__(self):
        driver = await super().__aenter__()
        for owner in self.OWNER_GROUPS:
            self.bundle.claim_owner(owner)
        return driver

    def _set(self, name: str, value: int) -> None:
        if name not in self._idle_values:
            raise KeyError(f"driver has no mapped input port {name!r}")
        getattr(self.bundle, name).value = int(value)

    def idle(self) -> None:
        """Return every driven input to its functional-idle value."""
        for name, value in self._idle_values.items():
            self._set(name, value)

    def drive_cycle(
        self,
        *,
        read_requests: Iterable[ReadRequest] = (),
        write: WriteRequest | None = None,
        mbist: MbistRequest | None = None,
        reset: bool = False,
    ) -> None:
        """Apply one cycle's input plan and hold it until explicitly idled."""
        reads = tuple(read_requests)
        if not isinstance(reset, bool):
            raise TypeError(
                f"reset must be bool, got {type(reset).__name__}"
            )
        if write is not None and not isinstance(write, WriteRequest):
            raise TypeError(
                f"write must be WriteRequest or None, got {type(write).__name__}"
            )
        if mbist is not None and not isinstance(mbist, MbistRequest):
            raise TypeError(
                f"mbist must be MbistRequest or None, got {type(mbist).__name__}"
            )
        if reset and (reads or write is not None or mbist is not None):
            raise ValueError(
                "reset assertion cannot be combined with functional/MBIST "
                "requests in the legal functional domain"
            )
        if mbist is not None and (reads or write is not None):
            raise ValueError(
                "MBIST and functional transactions are mutually exclusive "
                "in the confirmed legal domain (OBS-MBIST-CONCURRENT)"
            )
        seen_read_ports: set[int] = set()
        for request in reads:
            if not isinstance(request, ReadRequest):
                raise TypeError(
                    f"read_requests must contain ReadRequest, got {type(request).__name__}"
                )
            if request.port in seen_read_ports:
                raise ValueError(
                    f"duplicate read request for port {request.port} in one cycle"
                )
            seen_read_ports.add(request.port)

        self.idle()
        if reset:
            self._set("reset", 1)
            return
        if write is not None:
            self._set("io_write_valid", 1)
            self._set("io_write_bits_idx", write.idx)
            self._set("io_write_bits_way_en", write.way_en)
            self._set("io_write_bits_tag", write.tag)
        for request in reads:
            self._set(f"io_read_{request.port}_valid", 1)
            self._set(f"io_read_{request.port}_bits_idx", request.idx)
        if mbist is not None:
            self._set("boreChildrenBd_bore_req", 1)
            self._set("boreChildrenBd_bore_array", mbist.array)
            self._set("boreChildrenBd_bore_all", int(mbist.all))
            self._set("boreChildrenBd_bore_writeen", int(mbist.writeen))
            self._set("boreChildrenBd_bore_readen", int(mbist.readen))
            self._set("boreChildrenBd_bore_be", mbist.be)
            self._set("boreChildrenBd_bore_addr", mbist.addr)
            self._set("boreChildrenBd_bore_indata", mbist.indata)
            self._set("boreChildrenBd_bore_addr_rd", mbist.addr_rd)

    async def _drive_one(self, request):
        """Drive one mapping-described cycle for the generic SyncDriver API."""
        if not isinstance(request, Mapping):
            raise TypeError(
                "DuplicatedTagArrayDriver request must be a mapping with "
                "optional read_requests/write/mbist/reset keys"
            )
        unknown = set(request) - {"read_requests", "write", "mbist", "reset"}
        if unknown:
            raise KeyError(
                "unknown DuplicatedTagArrayDriver request key(s): "
                + ", ".join(sorted(unknown))
            )
        self.drive_cycle(
            read_requests=request.get("read_requests", ()),
            write=request.get("write"),
            mbist=request.get("mbist"),
            reset=bool(request.get("reset", False)),
        )
        try:
            return await ClockCycles(self.clock, 1)
        finally:
            self.idle()

    async def wait_cycles(self, cycles: int = 1):
        """Wait for the shared Execution to advance the clock."""
        if cycles <= 0:
            raise ValueError("cycles must be positive")
        return await ClockCycles(self.clock, cycles)


__all__ = ["DuplicatedTagArrayDriver"]
