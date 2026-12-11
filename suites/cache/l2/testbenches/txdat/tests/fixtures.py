import os
"""Own the per-case native and model fixtures for the TXDAT project."""

import pytest


@pytest.fixture
def txdat_native_dut(request, toffee_register_dut, tmp_path):
    """Provide a fresh, reset TXDAT and release it after dependent fixtures."""
    from suites.cache.l2.dut.txdat import DUTTxdatDut as DUTtxdat
    from suites.cache.l2.testbenches.txdat.env import initialize_native_dut

    seed = int(os.environ.get("UCV_SEED", "1"))
    seed = 1 if seed is None else int(seed)
    if not 1 <= seed <= 2**31 - 1:
        raise ValueError(f"TXDAT native seed must be in [1, 2147483647], got {seed}")

    # Keep the Verilator option after argv[0], the program name.
    dut = DUTtxdat(["txdat", f"+verilator+seed+{seed}"],
        waveform_filename=str(tmp_path / "txdat.fst"),
        coverage_filename=str(tmp_path / "txdat.dat"))
    request.addfinalizer(dut.Finish)
    toffee_register_dut(dut)
    initialize_native_dut(dut)
    return dut


@pytest.fixture
def txdat_env(txdat_native_dut, request):
    """Use `async with txdat_env` so Execution sees the original call exception."""
    from suites.cache.l2.testbenches.txdat.env.runtime import TxdatEnv

    return TxdatEnv(txdat_native_dut, capture=request.node.get_closest_marker('selftest') is None)


@pytest.fixture
def txdat_quiet_start_env(request, toffee_register_dut, tmp_path):
    """Evaluate known quiet inputs once before applying the ordinary reset."""
    from suites.cache.l2.dut.txdat import DUTTxdatDut
    from ..env import initialize_native_dut
    from ..env.bundle import BY_NAME
    from ..env.runtime import TxdatEnv

    seed = int(os.environ.get("UCV_SEED", "1"))
    dut = DUTTxdatDut(["txdat", f"+verilator+seed+{seed}"],
        waveform_filename=str(tmp_path / "quiet-start.fst"),
        coverage_filename=str(tmp_path / "quiet-start.dat"))
    try:
        toffee_register_dut(dut)
        for name, pin in BY_NAME.items():
            if pin.direction == "input":
                getattr(dut, name).ImmSet(0)
        dut.RefreshComb()
        initialize_native_dut(dut)
        request.node.user_properties.append(("ucv_seed", seed))
        yield TxdatEnv(dut, capture=True)
    finally:
        dut.Finish()


@pytest.fixture(scope='function')
async def txdat_reference_model():
    """Run the same oracle and ledger, with no DUT, backend or coverage capture."""
    from suites.cache.l2.testbenches.txdat.coverage import TxdatCoverage
    from suites.cache.l2.testbenches.txdat.checker import TxdatChecker
    from toffee import Scoreboard

    board = Scoreboard('txdat-modelcheck')
    try:
        yield TxdatChecker(board, TxdatCoverage(capture=False))
    finally:
        # The direct scoreboard is unbound; no Execution or native clock is owned.
        await board.aclose()


from random import Random


@pytest.fixture
def txdat_api_env(request, monkeypatch):
    """Observe the seed at SWIG entry, then use the unmodified native environment."""
    from suites.cache.l2.dut.txdat import DUTTxdatDut as DUTtxdat, libUT_TxdatDut as libUT_txdat

    native = libUT_txdat._UT_TxdatDut
    construct = native.new_DutUnifiedBase
    calls = []

    def observe(argv):
        calls.append(tuple(argv))
        return construct(argv)

    with monkeypatch.context() as patch:
        patch.setattr(native, 'new_DutUnifiedBase', observe)
        txdat_env = request.getfixturevalue('txdat_env')
    seed = int(os.environ.get("UCV_SEED", "1"))
    seed = 1 if seed is None else int(seed)
    assert calls == [('txdat', f'+verilator+seed+{seed}')]
    assert type(txdat_env.dut) is DUTtxdat
    print(f'TXDAT native constructor argv={calls[0]!r}')
    return txdat_env



@pytest.fixture
def txdat_seeded_env(request, monkeypatch):
    """Observe the registered fixture's actual native constructor arguments."""
    from suites.cache.l2.dut.txdat import DUTTxdatDut as DUTtxdat, libUT_TxdatDut as libUT_txdat

    native = libUT_txdat._UT_TxdatDut
    construct = native.new_DutUnifiedBase
    calls = []

    def observe(argv):
        calls.append(tuple(argv))
        return construct(argv)

    with monkeypatch.context() as patch:
        patch.setattr(native, 'new_DutUnifiedBase', observe)
        txdat_env = request.getfixturevalue('txdat_env')
    requested = int(os.environ.get("UCV_SEED", "1"))
    seed = 1 if requested is None else int(requested)
    assert type(txdat_env.dut) is DUTtxdat
    assert calls == [('txdat', f'+verilator+seed+{seed}')]
    request.node.user_properties.append(('toffee_ut_seed', seed))
    print(f'TXDAT local opcode native SWIG argv={calls[0]!r}', flush=True)
    return txdat_env



@pytest.fixture
def txdat_random_env(request, monkeypatch):
    """Verify the seed passed by the registered fixture to the SWIG constructor."""
    from suites.cache.l2.dut.txdat import DUTTxdatDut as DUTtxdat, libUT_TxdatDut as libUT_txdat

    native = libUT_txdat._UT_TxdatDut
    construct = native.new_DutUnifiedBase
    calls = []

    def observe(argv):
        calls.append(tuple(argv))
        return construct(argv)

    with monkeypatch.context() as patch:
        patch.setattr(native, 'new_DutUnifiedBase', observe)
        txdat_env = request.getfixturevalue('txdat_env')
    requested = int(os.environ.get("UCV_SEED", "1"))
    seed = 1 if requested is None else int(requested)
    assert type(txdat_env.dut) is DUTtxdat
    assert calls == [('txdat', f'+verilator+seed+{seed}')]
    # Pytest carries this declaration to the Toffee UT per-case collector.
    request.node.user_properties.append(('toffee_ut_seed', seed))
    rng = Random(seed)
    print(f'TXDAT native SWIG argv={calls[0]!r}; Python random.Random seed={seed}', flush=True)
    return txdat_env, rng
