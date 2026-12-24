"""Load Picker-generated DUT packages for the vec_region suite."""
from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import sys

from suites.backend.vec_region import ROOT as _SUITE_ROOT

ROOT = _SUITE_ROOT
_RECIPE = json.loads((ROOT / "ucv.json").read_text(encoding="utf-8"))
DUTS = _RECIPE["duts"]


def dut_dir(dut_key: str) -> Path:
    env_key = f"UCV_{dut_key.upper()}_DUT_DIR"
    override = os.environ.get(env_key)
    if override:
        return Path(override).resolve()
    return (ROOT / "dut" / dut_key).resolve()


def load_dut_package(dut_key: str):
    """Load and cache the generated Picker package for ``dut_key``."""
    directory = dut_dir(dut_key)
    init = directory / "__init__.py"
    if not init.is_file():
        raise FileNotFoundError(
            f"generated DUT package not found at {init}; build it with ucv build vec_region --dut {dut_key}"
        )
    alias = f"_ucv_vec_region_{dut_key}_picker_dut"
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


def load_dut_class(dut_key: str):
    """Return the generated DUT class (DUT<export_name> or DUT<top>) for ``dut_key``."""
    pkg = load_dut_package(dut_key)
    entry = DUTS[dut_key]
    for name in (f"DUT{entry['export_name']}", f"DUT{entry['top']}"):
        cls = getattr(pkg, name, None)
        if cls is not None:
            return cls
    raise AttributeError(
        f"no DUT class found in {pkg} for {dut_key} (tried DUT{entry['export_name']}, DUT{entry['top']})"
    )


def load_xspcomm(dut_key: str):
    """Return the xspcomm module exported alongside ``dut_key``, or installed xspcomm."""
    if (dut_dir(dut_key) / "__init__.py").is_file():
        pkg = load_dut_package(dut_key)
        for name in ("xspcomm", "xsp"):
            mod = getattr(pkg, name, None)
            if mod is not None:
                return mod
    import xspcomm
    return xspcomm


class _LazyDutClass:
    """Defer loading the Picker DUT package until the DUT class is actually used."""

    def __init__(self, dut_key: str):
        self._dut_key = dut_key

    def _resolve(self):
        return load_dut_class(self._dut_key)

    def __call__(self, *args, **kwargs):
        return self._resolve()(*args, **kwargs)

    def __getattr__(self, name: str):
        if name.startswith(("__", "pytest", "_pytest")) or name in ("_fixture_function", "fixture_func"):
            raise AttributeError(name)
        return getattr(self._resolve(), name)


class _LazyXspcomm:
    """Defer loading xspcomm until an attribute (e.g. XSeed) is accessed."""

    def __init__(self, dut_key: str):
        self._dut_key = dut_key

    def __getattr__(self, name: str):
        if name.startswith(("__", "pytest", "_pytest")) or name in ("_fixture_function", "fixture_func"):
            raise AttributeError(name)
        return getattr(load_xspcomm(self._dut_key), name)


class _LazyDutPackage:
    """Defer loading the Picker DUT package until an attribute is accessed."""

    def __init__(self, dut_key: str):
        self._dut_key = dut_key

    def __getattr__(self, name: str):
        if name.startswith(("__", "pytest", "_pytest")) or name in ("_fixture_function", "fixture_func"):
            raise AttributeError(name)
        return getattr(load_dut_package(self._dut_key), name)


def lazy_dut_class(dut_key: str):
    return _LazyDutClass(dut_key)


def lazy_xspcomm(dut_key: str):
    return _LazyXspcomm(dut_key)


def lazy_dut_package(dut_key: str):
    return _LazyDutPackage(dut_key)


class _LazyXspcommAttr:
    """Defer loading an attribute (class or function) from xspcomm."""

    def __init__(self, dut_key: str, attr: str):
        self._dut_key = dut_key
        self._attr = attr

    def _resolve(self):
        return getattr(load_xspcomm(self._dut_key), self._attr)

    def __call__(self, *args, **kwargs):
        return self._resolve()(*args, **kwargs)

    def __getattr__(self, name: str):
        if name.startswith(("__", "pytest", "_pytest")) or name in ("_fixture_function", "fixture_func"):
            raise AttributeError(name)
        return getattr(self._resolve(), name)


def lazy_xspcomm_attr(dut_key: str, attr: str):
    return _LazyXspcommAttr(dut_key, attr)
