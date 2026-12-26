"""Bind imported UCAgent testbenches to the active UCV Picker builds."""

import os
from pathlib import Path
import sys

from suites.memblock.mmu import ROOT
from .native import _load_package


def ucagent_native_class(dut_key: str, export_type: str):
    """Return the real Picker class when a test requests a native DUT."""
    path = Path(os.environ.get(f"MMU_{dut_key.upper()}_DUT_DIR", ROOT / "dut" / dut_key))
    path = path.resolve()
    package = _load_package(path, f"_{dut_key}_picker_dut")
    if Path(package.__file__).resolve().parent != path:
        raise RuntimeError(
            f"cached Picker package for {dut_key} differs from {path}; "
            "run each artifact in an isolated process"
        )
    return getattr(package, f"DUT{export_type}")


def native_binding(dut_class):
    """Use the binding from the same Picker package as the generated class."""
    return sys.modules[dut_class.__module__].xsp


def ucagent_execution(backend, *, drivers=(), monitors=()):
    """Run migrated components using Toffee 2.3's Agent lifecycle."""
    from toffee import Agent, Execution

    agents = []
    if monitors:
        by_name = {f"monitor-{index}": monitor for index, monitor in enumerate(monitors)}
        agents.append(Agent("monitors", monitors=by_name))
    agents.extend(Agent(f"driver-{index}", driver=driver) for index, driver in enumerate(drivers))
    return Execution(backend, agents=agents)
