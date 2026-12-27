"""Single cold Get at the public L2Top fabric port, with a fixed independent peer."""

import pytest

from suites.cache.l2.testbenches.l2top.checker import ColdLedger
from suites.cache.l2.testbenches.l2top.coverage import COLD_COVERAGE, COLD_GROUP
from suites.cache.l2.testbenches.l2top.transactions import ICacheGet


@pytest.mark.scenario("TL-ICACHE-COLD")
async def test_cold_get(l2top_env):
    events, sinks = await l2top_env.cold_get(ICacheGet())
    assert [name for name, _ in events] == [
        "accepted", "request", "dat0", "dat2", "d0", "d1", "settled"
    ]
    assert all(a[1] < b[1] for a, b in zip(events, events[1:]))
    assert len(sinks) == 2  # Diagnostic only for AccessAckData.


@pytest.mark.scenario("TL-ICACHE-COLD")
async def test_cold_get_bank1(l2top_env):
    events, _ = await l2top_env.cold_get(ICacheGet(address=0x80000040, source=2))
    assert [name for name, _ in events] == [
        "accepted", "request", "dat0", "dat2", "d0", "d1", "settled"
    ]
    assert all(a[1] < b[1] for a, b in zip(events, events[1:]))


@pytest.mark.scenario("TL-ICACHE-COLD")
async def test_cold_get_y(l2top_env):
    # Y from the lane-2 ICache producer witness, in a fresh cold epoch.
    events, _ = await l2top_env.cold_get(ICacheGet(address=0x80000100, source=1))
    assert [name for name, _ in events] == [
        "accepted", "request", "dat0", "dat2", "d0", "d1", "settled"
    ]
    assert all(a[1] < b[1] for a, b in zip(events, events[1:]))


@pytest.mark.scenario("TL-ICACHE-COLD")
@pytest.mark.parametrize(
    "address",
    [
        pytest.param(0x80000140, id="address_80000140"),
        pytest.param(0x80000180, id="address_80000180"),
        pytest.param(0x80000740, id="address_80000740"),
        pytest.param(0x80000580, id="address_80000580"),
        pytest.param(0x800001c0, id="address_800001c0"),
        pytest.param(0x80000fc0, id="address_80000fc0"),
        pytest.param(0x80000e80, id="address_80000e80"),
        pytest.param(0x80000d40, id="address_80000d40"),
        pytest.param(0x80000b00, id="address_80000b00"),
    ],
)
async def test_cold_get_extended_address(l2top_env, address):
    events, sinks = await l2top_env.cold_get(ICacheGet(address=address, source=0))
    assert [name for name, _ in events] == [
        "accepted", "request", "dat0", "dat2", "d0", "d1", "settled"
    ]
    assert all(a[1] < b[1] for a, b in zip(events, events[1:]))
    assert len(sinks) == 2


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_cold_get_rejects_duplicate_peer_data_on_second_beat():
    coverage = COLD_COVERAGE.instantiate(COLD_GROUP, capture=False)
    ledger = ColdLedger(ICacheGet(address=0x80000140, source=0), coverage)
    ledger.accepted = 1
    ledger.dat_count = 2
    ledger.record("dat2", 4)

    # Payload words from the independent peer capture in archived-d-return.json.
    first = 0x01030204060708091B1D21282A30FF0011553300050A0AB1CEFFE018BADC0102
    second = 0xFDFE7F803030C3D6E7F8AFC0A7FF11234657E9E70549F7FDBADE8B4424009008
    beat = dict(d_valid=1, d_ready=1, d_opcode=1, d_param=0, d_size=6,
                d_source=0, d_denied=0, d_corrupt=0, d_sink=0)
    ledger.observe_d(5, dict(beat, d_data=first))
    with pytest.raises(AssertionError, match="lane 2 beat 1 D data"):
        ledger.observe_d(6, dict(beat, d_data=first))
    assert ledger.completed is None
    ledger.observe_d(6, dict(beat, d_data=second))
    assert ledger.completed == 6
    assert [name for name, _ in ledger.events] == ["dat2", "d0", "d1"]


@pytest.mark.scenario("TL-ICACHE-COLD")
async def test_cold_get_d_backpressure(l2top_env):
    events, sinks = await l2top_env.cold_get(ICacheGet(), d_stalls_per_beat=2)
    _check_two_beat_backpressure(events, sinks)


@pytest.mark.scenario("TL-ICACHE-COLD")
async def test_cold_get_bank1_d_backpressure(l2top_env):
    events, sinks = await l2top_env.cold_get(
        ICacheGet(address=0x80000040, source=2), d_stalls_per_beat=2
    )
    _check_two_beat_backpressure(events, sinks)


def _check_two_beat_backpressure(events, sinks):
    assert [name for name, _ in events] == [
        "accepted", "request", "dat0", "dat2",
        "d0_stall", "d0_stall", "d0",
        "d1_stall", "d1_stall", "d1", "settled",
    ]
    assert all(a[1] < b[1] for a, b in zip(events, events[1:]))
    assert len(sinks) == 2  # Diagnostic only for AccessAckData.
