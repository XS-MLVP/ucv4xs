"""Native RXDAT transaction checks at the clockless leaf boundary.

The fixed inputs follow the minimum API vector in the verification spec.
CHI E.b fixes whole-line placement and, when applicable, input check codes.
Response and refill formats below use the separate fixed RXDAT structure.
Endpoint authorization and parent-side effects remain OPEN-001 and OPEN-002.
"""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.rxdat.coverage import CoverageSelection
from suites.cache.l2.testbenches.rxdat.transactions import DatBeat, LineHalf, RefillWrite, Response, ResponseError, WindowKey


# inputs/docs/rxdat-chi-eb.md:10-14. The low bytes alternate one and two
# set bits, giving check bits 0 and 1. Each high byte has one set bit.
LOW_BYTES = bytes([0x01, 0x03]) * 16
HIGH_BYTES = bytes([0x80]) * 32
LOW_DATA = int.from_bytes(LOW_BYTES, "little")
HIGH_DATA = int.from_bytes(HIGH_BYTES, "little")
LOW = DatBeat(
    valid=1, txn_id=0x05A, home_nid=0x012, opcode=0x4, resp_err=ResponseError.OK,
    resp=0, db_id=0x127, data_id=LineHalf.LOW, trace_tag=1,
    data=LOW_DATA, data_check=0xAAAAAAAA, poison=0,
)
HIGH = replace(LOW, data_id=LineHalf.HIGH, data=HIGH_DATA, data_check=0)

# Fixed leaf structure, verification spec lines 56-57. Keep the complete
# expectations independent of the agent's model and the observed outputs.
LOW_RESPONSE = Response(
    valid=1, mshr_id=0x5A, last=0, corrupt=0, opcode=0x04,
    home_nid=0x012, db_id=0x127, resp=0, resp_err=0, trace_tag=1,
)
HIGH_RESPONSE = replace(LOW_RESPONSE, last=1)
LOW_REFILL = RefillWrite(valid=1, mshr_id=0x5A, low_data=LOW_DATA, high_data=LOW_DATA, beat_mask=0b01)
HIGH_REFILL = RefillWrite(valid=1, mshr_id=0x5A, low_data=HIGH_DATA, high_data=HIGH_DATA, beat_mask=0b10)

BEAT = CoverageSelection("S-BEAT", "CP-BEAT")
VALID_SNAPSHOT = CoverageSelection("S-VALID-SNAPSHOT", "CP-VALID-SNAPSHOT")
DATID_DIAG = CoverageSelection("S-DATID-DIAG", "CP-DATID-DIAG")


def _compare_input(window, key, submitted):
    assert window.key == key
    assert window.input == submitted


def _compare_active(window, key, submitted, response, refill):
    _compare_input(window, key, submitted)
    assert window.response == response
    assert window.refill == refill


def _compare_withdrawal(window, key, submitted):
    _compare_input(window, key, submitted)
    assert window.response.valid == 0
    assert window.refill.valid == 0


def _finish(rxdat_env, *windows, response_count, refill_count):
    assert sum(window.response.valid for window in windows) == response_count
    assert sum(window.refill.valid for window in windows) == refill_count
    rxdat_env.finish()

    for window in windows:
        response = window.response if window.response.valid else "valid=0"
        refill = window.refill if window.refill.valid else "valid=0"
        print(f"RXDAT first stable {window.key!r} input={window.input!r} "
              f"response={response!r} refill={refill!r}")
    print(f"RXDAT fixed comparisons matched and finish reconciled "
          f"{len(windows) + 1} windows including initial idle, "
          f"{response_count} response and {refill_count} refill payloads")


@pytest.mark.api
@pytest.mark.scenario("S-BEAT", "S-META", "S-REFILL", "S-VALID-SNAPSHOT")
async def test_minimum_low_half(rxdat_env):
    low = await rxdat_env.exchange(LOW, source_id="api-min", coverage=BEAT)
    _compare_active(low, WindowKey(1, "api-min", 0x05A), LOW, LOW_RESPONSE, LOW_REFILL)

    idle = await rxdat_env.idle()
    _compare_withdrawal(idle, WindowKey(2, "idle", 0), DatBeat.idle())
    _finish(rxdat_env, low, idle, response_count=1, refill_count=1)


@pytest.mark.api
@pytest.mark.scenario("S-COMB", "S-BEAT", "S-REFILL", "S-VALID-SNAPSHOT")
async def test_consecutive_halves(rxdat_env):
    # This is a same-identity leaf sequence. The endpoint's actual launch and
    # the parent's receipt of a whole line require integration evidence.
    low = await rxdat_env.exchange(LOW, source_id="api-min", coverage=BEAT)
    _compare_active(low, WindowKey(1, "api-min", 0x05A), LOW, LOW_RESPONSE, LOW_REFILL)

    high = await rxdat_env.exchange(HIGH, source_id="api-min", coverage=BEAT)
    _compare_active(high, WindowKey(2, "api-min", 0x05A), HIGH, HIGH_RESPONSE, HIGH_REFILL)

    inactive_high = replace(HIGH, valid=0)
    idle = await rxdat_env.exchange(inactive_high, source_id="api-min", coverage=VALID_SNAPSHOT)
    _compare_withdrawal(idle, WindowKey(3, "api-min", 0x05A), inactive_high)
    _finish(rxdat_env, low, high, idle, response_count=2, refill_count=2)


@pytest.mark.api
@pytest.mark.scenario("S-DATID-DIAG", "S-VALID-SNAPSHOT")
@pytest.mark.parametrize(
    ("beat", "refill"),
    [
        pytest.param(
            replace(LOW, data_id=0b01),
            RefillWrite(valid=1, mshr_id=0x5A, low_data=LOW_DATA, high_data=LOW_DATA, beat_mask=0),
            id="datid-01",
        ),
        pytest.param(
            replace(HIGH, data_id=0b11, txn_id=0xF83),
            RefillWrite(valid=1, mshr_id=0x83, low_data=HIGH_DATA, high_data=HIGH_DATA, beat_mask=0),
            id="datid-11",
        ),
    ],
)
async def test_zero_mask_leaf_diagnostic(rxdat_env, beat, refill):
    # Neither code is a 32-byte whole-line position on this 256-bit interface.
    # The default API must reject before leaving any presented-window obligation.
    with pytest.raises(ValueError, match=rf"data_id={beat.data_id:02b} is outside"):
        await rxdat_env.exchange(beat, source_id="api-diagnostic")

    observed = await rxdat_env.exchange(beat, source_id="api-diagnostic", structural=True, coverage=DATID_DIAG)
    _compare_input(observed, WindowKey(1, "api-diagnostic", beat.txn_id), beat)
    assert observed.response.valid == 0
    assert observed.refill == refill

    inactive = replace(beat, valid=0)
    withdrawn = await rxdat_env.exchange(inactive, source_id="api-diagnostic", coverage=VALID_SNAPSHOT)
    _compare_withdrawal(withdrawn, WindowKey(2, "api-diagnostic", beat.txn_id), inactive)
    _finish(rxdat_env, observed, withdrawn, response_count=0, refill_count=1)


@pytest.mark.api
@pytest.mark.scenario("S-BEAT", "S-META", "S-REFILL", "S-VALID-SNAPSHOT")
@pytest.mark.parametrize('rxdat_native_dut', [0, 1, 2], indirect=True)
async def test_startup_padding(rxdat_env):
    """Clockless structural control, only the simulator's initial fill varies."""
    low = await rxdat_env.exchange(LOW, source_id="api-min", coverage=BEAT)
    _compare_active(low, WindowKey(1, "api-min", 0x05A), LOW, LOW_RESPONSE, LOW_REFILL)
    idle = await rxdat_env.idle()
    _compare_withdrawal(idle, WindowKey(2, "idle", 0), DatBeat.idle())
    _finish(rxdat_env, low, idle, response_count=1, refill_count=1)
