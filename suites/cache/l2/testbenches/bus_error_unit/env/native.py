"""Load, initialize, and probe the repository-managed BusErrorUnit DUT."""

from dataclasses import dataclass
import importlib.util
import os
from pathlib import Path
import sys

import xspcomm as xsp

from suites.cache.l2 import ROOT


def _load_package(directory: Path, alias: str):
    directory = directory.resolve()
    init = directory / "__init__.py"
    if not init.is_file():
        raise FileNotFoundError(
            f"generated DUT package not found at {init}; "
            "run ./scripts/ucv build l2 --dut bus_error_unit"
        )
    module = sys.modules.get(alias)
    if module is None:
        spec = importlib.util.spec_from_file_location(
            alias, init, submodule_search_locations=[str(directory)]
        )
        if spec is None or spec.loader is None:
            raise ImportError(f"cannot load generated DUT package {directory}")
        module = importlib.util.module_from_spec(spec)
        sys.modules[alias] = module
        spec.loader.exec_module(module)
    return module


def native_seed(seed: int | None = None) -> int:
    if seed is None:
        seed = int(os.environ.get("UCV_SEED", "1"))
    if type(seed) is not int or not 1 <= seed <= 2_147_483_647:
        raise ValueError("native seed must be an integer in 1..2147483647")
    return seed


def load_native_dut(seed: int | None = None):
    """Return the generated export class and deterministic Verilator argv."""
    directory = Path(os.environ.get("L2_BUS_ERROR_UNIT_DUT_DIR", ROOT / "dut/bus_error_unit"))
    module = _load_package(directory, "_l2_bus_error_unit_picker_dut")
    argv = xsp.StringVector(["l2-bus-error-unit-ut", f"+verilator+seed+{native_seed(seed)}"])
    return module.DUTBusErrorUnitDut, argv


# Named physical inputs; XClock alone owns the clock pin.
_BUS_INPUTS = (
    "auto_in_a_valid",
    "auto_in_a_bits_opcode",
    "auto_in_a_bits_size",
    "auto_in_a_bits_source",
    "auto_in_a_bits_address",
    "auto_in_a_bits_mask",
    "auto_in_a_bits_data",
    "auto_in_d_ready",
)
_EVENT_SOURCES = ("icache", "dcache", "uncache", "l2")


def initialize(dut):
    """Reset a fresh DUT with no bus traffic or ECC reports."""
    dut.InitClock("clock")
    for name in _BUS_INPUTS:
        getattr(dut, name).ImmSet(0)
    for source in _EVENT_SOURCES:
        for suffix in ("valid", "bits"):
            getattr(dut, f"io_errors_{source}_ecc_error_{suffix}").ImmSet(0)

    dut.reset.ImmSet(0)
    dut.RefreshComb()
    dut.reset.ImmSet(1)
    dut.Step(2)
    dut.reset.ImmSet(0)
    dut.RefreshComb()


@dataclass(frozen=True)
class ReadResponse:
    a_ready: int
    d_valid: int
    opcode: int
    size: int
    source: int
    data: int


def read_reset_enable(dut):
    """Sample the first response and consume one aligned enable-register read."""
    dut.auto_in_a_bits_opcode.ImmSet(4)  # Get
    dut.auto_in_a_bits_address.ImmSet(0x10)
    dut.auto_in_a_bits_size.ImmSet(3)  # eight bytes
    dut.auto_in_a_bits_source.ImmSet(7)
    dut.auto_in_a_bits_mask.ImmSet(0xFF)
    dut.auto_in_d_ready.ImmSet(1)
    dut.auto_in_a_valid.ImmSet(1)
    dut.RefreshComb()
    response = ReadResponse(
        dut.auto_in_a_ready.U(),
        dut.auto_in_d_valid.U(),
        dut.auto_in_d_bits_opcode.U(),
        dut.auto_in_d_bits_size.U(),
        dut.auto_in_d_bits_source.U(),
        dut.auto_in_d_bits_data.U(),
    )
    dut.Step(1)
    dut.auto_in_a_valid.ImmSet(0)
    dut.auto_in_d_ready.ImmSet(0)
    dut.RefreshComb()
    return response


def observe_idle(dut):
    """Observe A.ready, D.valid and the two IRQs with no traffic."""
    return (
        dut.auto_in_a_ready.U(),
        dut.auto_in_d_valid.U(),
        dut.auto_int_out_0.U(),
        dut.io_interrupt.U(),
    )
