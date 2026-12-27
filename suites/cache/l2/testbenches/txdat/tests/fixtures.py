"""Own the per-case native and model fixtures for the TXDAT project."""

import os

import pytest


@pytest.fixture
def txdat_native_dut(request, toffee_register_dut):
    """Provide a fresh, reset TXDAT and release it after dependent fixtures."""
    from suites.cache.l2.dut.txdat import DUTTxdatDut
    from suites.cache.l2.testbenches.txdat.env import initialize_native_dut

    seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    seed = 1 if seed is None else int(seed)
    if not 1 <= seed <= 2**31 - 1:
        raise ValueError(f"TXDAT native seed must be in [1, 2147483647], got {seed}")

    # Keep the Verilator option after argv[0], the program name.
    dut = DUTTxdatDut(["txdat", f"+verilator+seed+{seed}"])
    request.addfinalizer(dut.Finish)
    toffee_register_dut(dut)
    initialize_native_dut(dut)
    return dut


@pytest.fixture
def txdat_env(txdat_native_dut, request):
    """Use `async with env` so Execution sees the original call exception."""
    from suites.cache.l2.testbenches.txdat.env.runtime import TxdatEnv

    return TxdatEnv(
        txdat_native_dut,
        capture=request.node.get_closest_marker("selftest") is None,
    )


@pytest.fixture(scope="function")
async def txdat_reference_model():
    """Run the production oracle and ledger without a DUT or coverage capture."""
    from suites.cache.l2.testbenches.txdat.coverage import TxdatCoverage
    from suites.cache.l2.testbenches.txdat.env.checker import TxdatChecker
    from toffee import Scoreboard

    board = Scoreboard("txdat-modelcheck")
    try:
        yield TxdatChecker(board, TxdatCoverage(capture=False))
    finally:
        await board.aclose()


@pytest.fixture
def txdat_api_env(request, monkeypatch):
    """Observe the seed at SWIG entry, then use the unmodified native environment."""
    from suites.cache.l2.dut.txdat import DUTTxdatDut, libUT_TxdatDut

    native = libUT_TxdatDut._UT_TxdatDut
    construct = native.new_DutUnifiedBase
    calls = []

    def observe(argv):
        calls.append(tuple(argv))
        return construct(argv)

    with monkeypatch.context() as patch:
        patch.setattr(native, 'new_DutUnifiedBase', observe)
        txdat_env = request.getfixturevalue('txdat_env')
    seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    seed = 1 if seed is None else int(seed)
    assert calls == [('txdat', f'+verilator+seed+{seed}')]
    assert type(txdat_env.dut) is DUTTxdatDut
    print(f'TXDAT native constructor argv={calls[0]!r}')
    return txdat_env


@pytest.fixture
def txdat_random_env(request, monkeypatch):
    """Verify the seed passed by the registered fixture to the SWIG constructor."""
    from suites.cache.l2.dut.txdat import DUTTxdatDut, libUT_TxdatDut

    native = libUT_TxdatDut._UT_TxdatDut
    construct = native.new_DutUnifiedBase
    calls = []

    def observe(argv):
        calls.append(tuple(argv))
        return construct(argv)

    with monkeypatch.context() as patch:
        patch.setattr(native, 'new_DutUnifiedBase', observe)
        txdat_env = request.getfixturevalue('txdat_env')
    requested = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    seed = 1 if requested is None else int(requested)
    assert type(txdat_env.dut) is DUTTxdatDut
    assert calls == [('txdat', f'+verilator+seed+{seed}')]
    # Pytest carries this declaration to the Toffee UT per-case collector.
    request.node.user_properties.append(('toffee_ut_seed', seed))
    from random import Random
    rng = Random(seed)
    print(f'TXDAT native SWIG argv={calls[0]!r}; Python random.Random seed={seed}', flush=True)
    return txdat_env, rng
