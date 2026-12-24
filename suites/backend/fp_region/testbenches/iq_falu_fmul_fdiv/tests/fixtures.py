"""Root pytest fixture registration for the IssueQueueFaluFmulFdiv UT project.

The project-root ``conftest.py`` is the single fixture registration point (see
``guide_doc/ut_project.md``).  Every test case receives its own freshly
constructed and reset *real* native DUT; the instance is registered with the
ToffeeUT native collector before any simulation step so that per-case coverage
and waveform capture bind to the actual generated build instead of a Python
substitute.  The ``env`` fixture owns the single Toffee ``Execution`` and is
started lazily in the test task so clock waits bind to that task's reactor.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from suites.backend.fp_region.testbenches.shared.env.native import lazy_dut_package as _ucv_load_dut_package
from suites.backend.fp_region.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTIssueQueueFaluFmulFdiv = _ucv_load_dut_class('iq_falu_fmul_fdiv')
from suites.backend.fp_region.testbenches.iq_falu_fmul_fdiv.env import Env  # noqa: E402
from suites.backend.fp_region.testbenches.iq_falu_fmul_fdiv.env.mock import UpstreamDispatcherMock  # noqa: E402


def _requested_seed(request) -> int:
    """Return the seed requested through ``RunToffee(seed=...)`` / pytest."""
    try:
        value = request.config.getoption("toffee_ut_seed")
    except (AttributeError, ValueError):
        value = 1
    return int(value)


def _build_native(seed: int) -> DUTIssueQueueFaluFmulFdiv:
    """Construct the real DUT with the requested seed wired into native argv.

    The picker-generated native constructor forwards a ``vector<string>`` to
    Verilator's ``commandArgs``; element 0 is the program name and the
    ``+verilator+seed+<N>`` plusarg seeds register initialization so a replay
    with the same seed reproduces the same power-on state.
    """
    return DUTIssueQueueFaluFmulFdiv(["toffee", "+verilator+seed+%d" % seed])


@pytest.fixture
def iq_falu_fmul_fdiv__task_seed(request) -> int:
    """Expose the requested native seed so a test's stimulus RNG matches it.

    The same ``RunToffee(seed=...)`` value flows into the native constructor
    (``+verilator+seed+<N>``) and into the Python stimulus RNG, so a targeted
    run and the full selection reproduce identical random stimulus.
    """
    return _requested_seed(request)


@pytest.fixture
def iq_falu_fmul_fdiv__native_dut(request, toffee_register_dut):
    """Create and register one real native DUT per case; timing is env-owned."""
    seed = _requested_seed(request)
    request.node.user_properties.append(("toffee_ut_seed", seed))

    dut = _build_native(seed)
    # ``clock`` must be attached to the XClock before any step/timing use.
    dut.InitClock("clock")
    # Register before advancing the simulation (coverage / waveform binding).
    toffee_register_dut(dut)
    try:
        yield dut
    finally:
        # Finish runs on both the normal and the exceptional teardown path.
        dut.Finish()


@pytest.fixture
def iq_falu_fmul_fdiv__env(iq_falu_fmul_fdiv__native_dut):
    """Transaction environment for this case's real native DUT.

    Tests enter it with ``async with env:`` so the single Toffee ``Execution``
    is created and released in the same task/context as the DUT interaction.
    """
    native_dut = iq_falu_fmul_fdiv__native_dut
    return Env(native_dut)


@pytest.fixture
def iq_falu_fmul_fdiv__upstream_mock(iq_falu_fmul_fdiv__env) -> UpstreamDispatcherMock:
    """Registered upstream dispatcher double (used only by mockcheck tests)."""
    env = iq_falu_fmul_fdiv__env
    return env.mock
