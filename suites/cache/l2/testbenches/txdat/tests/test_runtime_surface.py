"""TXDAT native runtime API compatibility check."""

import inspect

import pytest
import toffee


@pytest.mark.selftest
def test_runtime_surface(txdat_native_dut, record_property):
    for name in ('Execution', 'XCommClockBackend', 'SamplingMonitor', 'Scoreboard',
                 'Trigger', 'CombStable', 'RisingEdge', 'FallingEdge', 'Cycles',
                 'Event', 'Agent', 'SyncMultiCycleDriver', 'SignalDriver'):
        api = getattr(toffee, name, None)
        if api is None:
            record_property(name, 'absent')
            continue
        public = {method: str(inspect.signature(getattr(api, method))) for method in dir(api)
                  if not method.startswith('_') and inspect.isfunction(getattr(api, method))}
        record_property(name, repr((str(inspect.signature(api)), api.__doc__, public)))
    assert txdat_native_dut.GetXClock() is not None


@pytest.mark.selftest
async def test_native_phases(txdat_native_dut, record_property):
    import asyncio
    from toffee import CombStable, Execution, RisingEdge, SamplingMonitor
    from suites.cache.l2.testbenches.txdat.coverage import TxdatCoverage
    from suites.cache.l2.testbenches.txdat.env.clock import TxdatClockBackend

    clock = txdat_native_dut.GetXClock()
    backend = TxdatClockBackend(clock)
    initial_tick = clock.GetHalfTick()
    events = []

    def capture(event):
        snapshot = (clock.GetHalfTick(), txdat_native_dut.clock.value,
                    txdat_native_dut.io_out_valid.value, type(event).__name__)
        events.append(snapshot)
        return snapshot

    monitor = SamplingMonitor(RisingEdge(clock), capture=capture, capacity=2)
    try:
        async with Execution(backend, monitors=[monitor]):
            async with asyncio.timeout(2):
                await CombStable()
                assert clock.GetHalfTick() == initial_tick
                txdat_native_dut.io_in_valid.ImmSet(1)
                await CombStable()
                assert clock.GetHalfTick() == initial_tick
                assert txdat_native_dut.io_out_valid.value == 0
                await RisingEdge(clock)
                transfer = await monitor.recv()
                assert [sample[:3] for sample in events] == [(clock.GetHalfTick(), 1, 1)]
                record_property('transfer', repr(transfer))
                record_property('transfer_fields', repr([name for name in dir(transfer)
                                                         if not name.startswith('_')]))
                txdat_native_dut.io_in_valid.ImmSet(0)
                txdat_native_dut.reset.ImmSet(1)
                tick = clock.GetHalfTick()
                await CombStable()
                assert clock.GetHalfTick() == tick
                assert txdat_native_dut.io_out_valid.value == 0
        assert not clock.IsControlled()
    finally:
        backend.close()
    coverage = TxdatCoverage(capture=False)
    group = next(iter(coverage.groups.values()))
    record_property('cover_report', repr(group.report())[:800])


@pytest.mark.selftest
def test_native_backend_abi(txdat_native_dut, record_property):
    """Identify the hit container API without invoking the aborting iterator."""
    from toffee import XCommClockBackend

    clock = txdat_native_dut.GetXClock()
    backend = XCommClockBackend(clock)
    try:
        record_property('backend_conversion', inspect.getsource(backend._convert_native_result))
        record_property('backend_init', inspect.getsource(type(backend).__init__))
        from suites.cache.l2.dut.txdat import xsp as xspcomm
        record_property('swig_modules', repr((xspcomm.__name__, type(clock).__module__)))
        hits = xspcomm.XRunResult().hits
        record_property('hit_vector', repr((type(hits), len(hits), type(iter(hits)))))
    finally:
        backend.close()


@pytest.mark.selftest
def test_coverage_api(record_property):
    """Record the installed manual sampling API without running a DUT."""
    import inspect

    from suites.cache.l2.testbenches.txdat.coverage import GROUP_DEFS

    group = GROUP_DEFS[0].instantiate('txdat-api-probe', capture=False)
    from toffee import CoverGroupDef, CoverPointDef
    from toffee.coverage import Iff

    for api in (CoverGroupDef, CoverPointDef, Iff):
        record_property(api.__name__, str(inspect.signature(api)))
    record_property('Iff_methods', [name for name in dir(Iff) if not name.startswith('_')])
    record_property('cover_group_sample', str(inspect.signature(group.sample)))
