"""Root pytest fixtures for the PipeGroupConnect Toffee unit-test project.

This module is the single fixture-registration point for the project.  It
builds the real native Verilator DUT package in `dut/PipeGroupConnect`, one
instance per test, registers that instance with Toffee before the first clock
advance, resets it, and always finishes it on both the normal and the
exceptional teardown path.

The same file is the single registration point for the transaction
environment: `pipe_bundle` binds the real exported interface and `env` owns
the legal-domain driver, producer mock, same-edge monitor, scoreboard checker
and coverage recorder.  Tests consume `env` and never drive physical pins.
"""

import os

import pytest

import toffee

from suites.backend.ctrl.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTPipeGroupConnect = _ucv_load_dut_class('pipe_group_connect')

from suites.backend.ctrl.testbenches.pipe_group_connect.env.agent import PipeGroupConnectEnv
from suites.backend.ctrl.testbenches.pipe_group_connect.env.bundle import build_bundle


DEFAULT_SEED = 1


def requested_seed(config):
    """Return the seed requested by the run, or the documented default.

    The Toffee UT plugin registers `--toffee-ut-seed` (destination
    `toffee_ut_seed`) and `RunToffee(seed=...)` forwards the requested run seed
    through that option.  The generic `--seed`/`seed` names and the seed
    environment variables remain as secondary sources so a direct `pytest`
    invocation is wired the same way.
    """
    for option in ("--toffee-ut-seed", "toffee_ut_seed", "--seed", "seed"):
        value = config.getoption(option, default=None)
        if value is not None:
            return int(value)
    for variable in ("TOFFEE_SEED", "UT_SEED", "PYTEST_SEED"):
        value = os.environ.get(variable)
        if value:
            return int(value)
    return DEFAULT_SEED


def native_argv(seed):
    """Native argv that carries the requested seed into the Verilator model."""
    return ["+verilator+seed+{}".format(seed)]


def pytest_generate_tests(metafunc):
    """Bind the resolved run seed into parametrised node ids.

    Only tests that declare the ``resolved_seed`` fixture are parameterised, so
    existing node ids are untouched.  The value comes from the same
    ``requested_seed`` resolver the native fixture uses, which keeps the random
    source and the native constructor on one seed.  Putting it in the node id
    makes a run receipt's requested seed verifiable against the executed case.
    """
    if "resolved_seed" in metafunc.fixturenames:
        seed = requested_seed(metafunc.config)
        metafunc.parametrize("resolved_seed", [seed], ids=[str(seed)])


@pytest.fixture()
def pipe_group_connect__native_dut(request, toffee_register_dut):
    """Create, register, reset and reliably finish one real native DUT."""
    seed = requested_seed(request.config)
    # Declare the same seed that the native constructor receives as per-case
    # evidence.  The checker reconciles this declared value with the run seed;
    # the declaration alone does not prove the native argv took effect.
    declared = ("toffee_ut_seed", seed)
    if declared not in request.node.user_properties:
        request.node.user_properties.append(declared)
    dut = DUTPipeGroupConnect(native_argv(seed))
    # The Toffee plugin fixture registers factory-owned DUTs before any clock
    # advance so native coverage can bind this exact instance.
    toffee_register_dut(dut)
    dut.InitClock("clock")
    try:
        # Active-high asynchronous reset, held for two rising edges.
        dut.reset.value = 1
        dut.Step(2)
        dut.reset.value = 0
        dut.Step(1)
        yield dut
    finally:
        # Normal and exceptional paths both release the native model.
        dut.Finish()


@pytest.fixture()
def pipe_group_connect__dut(pipe_group_connect__native_dut):
    """Convenience alias for components that bind against a `dut` fixture."""
    native_dut = pipe_group_connect__native_dut
    return native_dut


@pytest.fixture()
def pipe_group_connect__pipe_bundle(pipe_group_connect__dut):
    """Bind and uniquely claim the real exported interface once per test."""
    dut = pipe_group_connect__dut
    return build_bundle(dut)


@pytest.fixture()
def pipe_group_connect__env(pipe_group_connect__native_dut, pipe_group_connect__pipe_bundle):
    """Single legal-domain environment for one test.

    The native fixture already performed the mandatory pre-traffic reset.  The
    environment takes one initial same-edge snapshot, is the only promoter for
    the rest of the test, and on teardown only marks itself closed.  It never
    resets the DUT or injects responses to clear obligations.
    """
    native_dut = pipe_group_connect__native_dut
    pipe_bundle = pipe_group_connect__pipe_bundle
    with PipeGroupConnectEnv(native_dut, pipe_bundle) as environment:
        yield environment
