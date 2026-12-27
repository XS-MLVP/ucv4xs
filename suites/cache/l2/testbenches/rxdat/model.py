"""Reference for the observed leaf contract and independent CHI primitives.

CHI E.b excerpts in inputs/docs/rxdat-chi-eb.md supply the line placement,
odd parity, poison granularity and RespErr meanings. The RXDAT design and
verification contracts separately specify the fixed leaf notification, local
index, corrupt aggregation and refill candidate as structural expectations.
Endpoint legality, parent effects and consumer policy retain their OPEN IDs.
"""

from dataclasses import dataclass

from suites.cache.l2.testbenches.rxdat.transactions import DatBeat, LineHalf, ResponseError


def odd_data_check(data: int) -> int:
    """Generate the CHI E.b §9.6/§13.10.52 codeword for 32 source bytes."""
    return sum(
        (1 - byte.bit_count() % 2) << index
        for index, byte in enumerate(data.to_bytes(32, "little"))
    )


def poisoned_regions(poison: int) -> tuple[range, ...]:
    """Decode CHI E.b §9.5/§13.10.53 marks when the feature applies."""
    return tuple(range(start, start + 8) for start in range(0, 32, 8) if poison & (1 << (start // 8)))


@dataclass(frozen=True, slots=True)
class ResponsePayload:
    mshr_id: int
    last: int
    corrupt: int
    opcode: int
    home_nid: int
    db_id: int
    resp: int
    resp_err: int
    trace_tag: int


@dataclass(frozen=True, slots=True)
class RefillPayload:
    mshr_id: int
    low_data: int
    high_data: int
    beat_mask: int


@dataclass(frozen=True, slots=True)
class ExpectedWindow:
    response: ResponsePayload | None
    refill: RefillPayload | None


def predict(beat: DatBeat) -> ExpectedWindow:
    """Predict local obligations from the offered vector alone."""
    if not beat.valid:
        return ExpectedWindow(None, None)

    # RXDAT-TXN-SLICE is an exported local index, with allocation in OPEN-001.
    index = beat.txn_id % 256
    offsets = {LineHalf.LOW: 0, LineHalf.HIGH: 32}
    offset = offsets.get(beat.data_id)
    if offset is None:
        # RXDAT-DATID-DIAG: valid structural candidate with no selected half.
        return ExpectedWindow(None, RefillPayload(index, beat.data, beat.data, 0))

    # RXDAT-CORRUPT is a leaf structural diagnostic. CHI only specifies the
    # component meanings and excludes DataCheck/Poison for DERR and NDERR.
    error = ResponseError(beat.resp_err)
    if error in (ResponseError.DERR, ResponseError.NDERR):
        corrupt = 1
    else:
        corrupt = int(beat.data_check != odd_data_check(beat.data) or bool(poisoned_regions(beat.poison)))

    return ExpectedWindow(
        ResponsePayload(index, int(offset == 32), corrupt, beat.opcode, beat.home_nid,
                        beat.db_id, beat.resp, error.value, beat.trace_tag),
        RefillPayload(index, beat.data, beat.data, 1 << (offset // 32)),
    )
