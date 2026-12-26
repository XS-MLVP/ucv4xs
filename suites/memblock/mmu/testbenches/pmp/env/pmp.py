"""PMP standalone environment: distributed CSR writes and pmp/pma outputs."""
from __future__ import annotations

from toffee import RisingEdge

from ..checker import check_entries
from ..model import pma_reset
from ..transactions import CsrWrite


class PmpEnv:
    def __init__(self, dut, coverage=None) -> None:
        self.dut = dut
        self.coverage = coverage
        self.tick = 0
        d = dut
        self.dist = dict(valid=d.io_distributeCsr_w_valid,
                         addr=d.io_distributeCsr_w_bits_addr,
                         data=d.io_distributeCsr_w_bits_data)
        self.pmp = []
        self.pma = []
        for index in range(32):
            self.pmp.append({
                "l": getattr(d, f"io_pmp_{index}_cfg_l"),
                "a": getattr(d, f"io_pmp_{index}_cfg_a"),
                "x": getattr(d, f"io_pmp_{index}_cfg_x"),
                "w": getattr(d, f"io_pmp_{index}_cfg_w"),
                "r": getattr(d, f"io_pmp_{index}_cfg_r"),
                "addr": getattr(d, f"io_pmp_{index}_addr"),
                "mask": getattr(d, f"io_pmp_{index}_mask"),
            })
            self.pma.append({
                "c": getattr(d, f"io_pma_{index}_cfg_c"),
                "atomic": getattr(d, f"io_pma_{index}_cfg_atomic"),
                "a": getattr(d, f"io_pma_{index}_cfg_a"),
                "x": getattr(d, f"io_pma_{index}_cfg_x"),
                "w": getattr(d, f"io_pma_{index}_cfg_w"),
                "r": getattr(d, f"io_pma_{index}_cfg_r"),
                "addr": getattr(d, f"io_pma_{index}_addr"),
                "mask": getattr(d, f"io_pma_{index}_mask"),
            })

    async def edge(self) -> None:
        await RisingEdge(self.dut.clock)
        self.tick += 1

    def read(self, signal) -> int:
        return int(signal.value)

    async def reset(self) -> None:
        self.dist["valid"].Set(0)
        self.dist["addr"].Set(0)
        self.dist["data"].Set(0)
        self.dut.reset.Set(1)
        await self.edge()
        await self.edge()
        self.dut.reset.Set(0)
        await self.edge()
        check_entries("pma", self.snapshot("pma"), pma_reset(), "reset")

    async def write(self, addr: int, data: int) -> None:
        transaction = CsrWrite(addr, data)
        self.dist["valid"].Set(1)
        self.dist["addr"].Set(transaction.address)
        self.dist["data"].Set(transaction.data)
        await self.edge()
        self.dist["valid"].Set(0)
        self.dist["data"].Set(0)
        await self.edge()

    def entry(self, table: str, index: int) -> dict:
        return (self.pmp if table == "pmp" else self.pma)[index]

    def read_entry(self, table: str, index: int) -> dict:
        return {key: self.read(sig) for key, sig in self.entry(table, index).items()}

    def snapshot(self, table: str) -> list[dict]:
        return [self.read_entry(table, index) for index in range(32)]
