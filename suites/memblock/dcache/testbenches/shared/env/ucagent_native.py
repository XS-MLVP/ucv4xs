"""Bind imported UCAgent fixtures to the UCV native DUT build."""
import json
import os
from pathlib import Path
import sys

from suites.memblock.dcache import ROOT
from .dut import _load_package


def ucagent_native_class(key):
    recipe = json.loads((ROOT / "ucv.json").read_text(encoding="utf-8"))
    exported = recipe["duts"][key]["export_name"]
    path = Path(os.environ.get(f"DCACHE_DUT_DIR_{key.upper()}", ROOT / "dut" / key)).resolve()
    package = _load_package(path, f"_dcache_{key}_picker_dut")
    return getattr(package, f"DUT{exported}")


def native_binding(dut_class):
    return sys.modules[dut_class.__module__].xsp
