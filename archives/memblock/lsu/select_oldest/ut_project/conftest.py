"""Root pytest fixtures for the SelectOldest Toffee UT project.

This file is the single fixture registration point for the project. Every test
gets its own native DUT instance built from `dut/SelectOldest`, registers it
with the Toffee UT runtime before any simulation advance, resets the
combinational inputs to a known idle state, and always calls `Finish()` during
teardown (including on assertion or setup failures).
"""

import os
import sys

import pytest

_PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
_SOURCE_ROOT = os.path.join(_PROJECT_ROOT, "testbenches", "selectoldest")
for _path in (_PROJECT_ROOT, _SOURCE_ROOT):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from dut.SelectOldest import DUTSelectOldest
from env import SelectOldestEnv
from toffee._pytest_plugin import toffee_register_dut  # noqa: F401  (pytest fixture)




def _requested_seed(request):
    """Resolve the seed requested by RunToffee (falling back to the default)."""
    config = request.config
    for key, value in vars(config.option).items():
        if "seed" in key.lower() and value is not None:
            return int(value)
    for name in ("toffee_seed", "ut_seed", "seed"):
        try:
            value = config.getoption(name)
        except Exception:
            continue
        if value is not None:
            return int(value)
    for arg in getattr(config.invocation_params, "args", ()) or ():
        text = str(arg)
        for prefix in ("--seed=", "--toffee-seed=", "--ut-seed="):
            if text.startswith(prefix):
                return int(text[len(prefix):])
    for name in ("toffee_seed", "ut_seed", "seed"):
        try:
            value = request.getfixturevalue(name)
        except Exception:
            continue
        if value is not None:
            return int(value)
    for key in ("TOFFEE_SEED", "TOFFEE_UT_SEED", "UT_SEED", "UCAGENT_SEED"):
        raw = os.environ.get(key)
        if raw not in (None, ""):
            return int(raw)
    for key, raw in sorted(os.environ.items()):
        if "SEED" in key.upper() and raw.strip():
            try:
                return int(raw.strip())
            except ValueError:
                continue
    return 1


def _reset_dut(dut):
    """Drive all combinational inputs to zero and settle the combinational DUT."""
    for name in dut.xport.GetKeys():
        if name.startswith("io_in_"):
            pin = dut.xport[name]
            pin.AsImmWrite()
            pin.value = 0
    dut.RefreshComb()


@pytest.fixture
def ut_seed(request):
    """Requested RunToffee seed shared with constrained-random stimulus RNG."""
    return _requested_seed(request)


@pytest.fixture
def native_dut(request, toffee_register_dut, ut_seed):
    """Create, register, reset and finally finish one native SelectOldest DUT."""
    dut = DUTSelectOldest()
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", ut_seed))
        _reset_dut(dut)
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def env(native_dut):
    """Transaction-level SelectOldest environment bound to one real DUT.

    Teardown releases driver/monitor ownership and bound pin references before
    the native_dut fixture calls Finish().  Tests explicitly call env.finish()
    when they want the completion obligation check to be part of the verdict.
    """
    env = SelectOldestEnv(native_dut)
    try:
        env.reset()
        yield env
    finally:
        if not env.closed:
            env.finish(require_all_checked=False)
        env.close()


@pytest.fixture
def driver(env):
    """Expose the unique input driver owned by the environment."""
    return env.driver


@pytest.fixture
def monitor(env):
    """Expose the unique output monitor owned by the environment."""
    return env.monitor
