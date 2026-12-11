"""Input-only candidate observations for the fixed public-292ba8ef6 leaf.

Transport meanings come from the provided RTL2Spec (inferred). Scenarios supply
the accepted request and planned qualifying events. No helper takes a DUT sample.
"""

from dataclasses import dataclass

from suites.cache.l2.testbenches.mmio_bridge_entry.transactions import EdgeExpectation, Outputs, Request, Response, RxData, RxResponse, TxData


BEAT_BYTES = 32
LANE_BYTES = 8

RESET_OUTPUTS = Outputs(request_ready=True)
RESET_EDGE = EdgeExpectation(RESET_OUTPUTS, RESET_OUTPUTS)


def _lane_start(address: int) -> int:
    """Byte index of the containing 64-bit lane within the 32-byte beat."""
    return (address % BEAT_BYTES // LANE_BYTES) * LANE_BYTES


def _odd_check_bits(block: bytes) -> int:
    return sum((1 - byte.bit_count() % 2) << index for index, byte in enumerate(block))


def clean_rx_data(block: bytes) -> RxData:
    """Build one 32-byte zero-error peer vector with odd total parity per byte."""
    if len(block) != BEAT_BYTES:
        raise ValueError("an RXDAT beat contains exactly 32 bytes")
    return RxData(
        error=0, data=int.from_bytes(block, "little"), data_check=_odd_check_bits(block), poison=0,
    )


def write_data(request: Request, dbid_return: RxResponse) -> TxData:
    """Predict P-TXDAT payload for a write with a planned DBID return.

    The scenario selects the qualifying return and keeps its metadata stable.
    Unqualified deliveries and diagnostic metadata rewrites need explicit edge expectations.
    """
    if request.opcode not in (0x0, 0x1):
        raise ValueError("TXDAT prediction requires a write request")
    if dbid_return.opcode not in (0x5, 0x6, 0xE):
        raise ValueError("TXDAT prediction requires a DBID-bearing return")

    block = bytearray(BEAT_BYTES)
    byte_enable = 0
    lane_start = _lane_start(request.address)
    for index, byte in enumerate(request.data.to_bytes(LANE_BYTES, "little")):
        if request.mask & (1 << index):
            destination = lane_start + index
            block[destination] = byte
            byte_enable |= 1 << destination

    offset = request.address % (2 * BEAT_BYTES)
    return TxData(
        target=dbid_return.source,
        txn_id=dbid_return.dbid,
        error=2 if request.corrupt else 0,
        cc_id=offset // (2 * LANE_BYTES),
        data_id=2 * (offset // BEAT_BYTES),
        trace=dbid_return.trace,
        byte_enable=byte_enable,
        data=int.from_bytes(block, "little"),
        data_check=_odd_check_bits(block),
        poison=0xF if request.corrupt else 0,
    )


@dataclass(frozen=True)
class ResponseErrors:
    """P-RXRSP/P-RXDAT candidate sticky flags for one planned accepted UID."""

    denied: bool = False
    corrupt: bool = False

    def after_edge(
        self, *, completion_error: int | None = None, read_data: RxData | None = None,
    ) -> "ResponseErrors":
        """Apply the qualified RSP completion and/or RXDAT acceptance for one edge.

        Supply only events on the scenario's planned timeline. A valid-only
        presentation, ReadReceipt, or DBID-only return is outside completion_error.
        Start a new instance for each newly accepted request.
        """
        dat_denied = False
        dat_corrupt = False
        if read_data is not None:
            block = read_data.data.to_bytes(BEAT_BYTES, "little")
            bad_check = any(
                (byte.bit_count() + ((read_data.data_check >> index) & 1)) % 2 == 0
                for index, byte in enumerate(block)
            )
            dat_denied = read_data.error == 3
            dat_corrupt = read_data.error in (2, 3) or bad_check or bool(read_data.poison)

        # Only one denied contribution per edge. Err0 on a completion still has priority.
        denied_on_edge = dat_denied if completion_error is None else completion_error in (2, 3)
        return ResponseErrors(denied=self.denied or denied_on_edge,
                              corrupt=self.corrupt or dat_corrupt)


def upstream_response(
    request: Request, errors: ResponseErrors, *, read_data: RxData | None = None,
) -> Response:
    """Predict the P-UPSTREAM comparable payload once the plan presents a result."""
    if request.opcode == 0x4:
        if read_data is None:
            raise ValueError("a read response requires its planned accepted data")
        start = _lane_start(request.address)
        block = read_data.data.to_bytes(BEAT_BYTES, "little")
        lane = int.from_bytes(block[start:start + LANE_BYTES], "little")
        return Response(1, request.size, request.source, errors.denied, lane, errors.corrupt)
    if request.opcode not in (0x0, 0x1) or read_data is not None:
        raise ValueError("a write response requires a write request and no read data")
    return Response(0, request.size, request.source, errors.denied, None, False)


def clean_read_response(request: Request, block: bytes) -> Response:
    """Transparent source/size and byte-slice oracle for an aligned clean read."""
    if (len(block) != BEAT_BYTES or request.opcode != 0x4 or request.size != 3
            or request.address % LANE_BYTES):
        raise ValueError("this reference vector requires an aligned eight-byte read")
    return upstream_response(request, ResponseErrors(), read_data=clean_rx_data(block))
