"""Root pytest fixture registration for the IssueQueueVstd UT project.

This is the single fixture registration point for the project. It builds the
real native IssueQueueVstd DUT for each test, registers it with the Toffee
coverage discovery fixture before any simulation advance, and always releases
it on both the normal and the exceptional path. The ``env`` fixture enters the
single transactional Execution; Execution/Backend components are torn down
before the outer native DUT.
"""

import os
import sys
from pathlib import Path

import pytest
import pytest_asyncio

_ROOT = Path(__file__).resolve().parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

try:
    import xspcomm as xsp
except ImportError:  # pragma: no cover - xspcomm is shipped with the DUT
    xsp = None

from suites.backend.vec_region.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTIssueQueueVstd = _ucv_load_dut_class('iq_vstd')

_DEFAULT_SEED = 1


def _requested_seed(request):
    """Return the seed requested by the runner, defaulting to 1."""
    for option in ("toffee_ut_seed", "toffee_seed", "seed"):
        value = getattr(request.config.option, option, None)
        if value not in (None, ""):
            return int(value)
    for variable in ("TOFFEE_SEED", "UT_SEED"):
        value = os.environ.get(variable)
        if value:
            return int(value)
    return _DEFAULT_SEED


def _new_dut(seed):
    """Construct the real native DUT with the requested native seed."""
    try:
        dut = DUTIssueQueueVstd(seed)
        path = "constructor"
    except TypeError:
        # Older Picker wrappers only expose the global native RNG seed.
        if xsp is not None:
            xsp.XSeed(seed)
        dut = DUTIssueQueueVstd()
        path = "xsp.XSeed"
    dut._ut_native_seed = seed
    dut._ut_native_seed_path = path
    return dut


@pytest.fixture
def iq_vstd__native_dut(request, toffee_register_dut):
    """Create, register and release the real IssueQueueVstd native DUT."""
    seed = _requested_seed(request)
    dut = _new_dut(seed)
    toffee_register_dut(dut)
    try:
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def iq_vstd__dut(iq_vstd__native_dut):
    """Public DUT handle; tests use the env transaction API instead of pins."""
    native_dut = iq_vstd__native_dut
    return native_dut


@pytest.fixture
def iq_vstd__native_seed(request, iq_vstd__native_dut, record_property):
    """Expose the requested seed and the actual native construction path."""

    native_dut = iq_vstd__native_dut
    seed = _requested_seed(request)
    record_property("toffee_ut_seed", seed)
    return {
        "requested": seed,
        "applied": getattr(native_dut, "_ut_native_seed", None),
        "path": getattr(native_dut, "_ut_native_seed_path", None),
    }


@pytest_asyncio.fixture
async def iq_vstd__env(iq_vstd__native_dut):
    """Transactional environment owning the single Execution."""
    native_dut = iq_vstd__native_dut
    from suites.backend.vec_region.testbenches.iq_vstd.env import IssueQueueVstdEnv

    async with IssueQueueVstdEnv(native_dut) as environment:
        yield environment
