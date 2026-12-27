"""Input-only candidate oracle for MMIOBridgeEntry public-9b0eeb0a5.

The current baseline provides no independent protocol document.  Every rule
here is therefore an ``inferred`` candidate tied to the current design spec,
not a confirmed architecture or CHI contract.  No helper accepts a DUT sample
or an observed response as an input; callers supply only the accepted request,
the planned peer delivery, and the prior response-error state.

Units and identities are explicit:

* ``uid`` belongs to the verification offer and is never mapped to a physical
  slot or transaction ID.
* ``live_io_id`` is the one-bit physical route sampled at the TXREQ cut.  The
  current candidate exposes it as the low bit of the zero-extended 12-bit
  ``txn_id`` and does not treat it as the protocol transaction identity.
* request masks address bytes in an eight-byte window beginning at the
  containing 64-bit lane in a 32-byte CHI beat.
* ``size`` stays in the upstream encoding; it is not converted to bytes.
"""

from dataclasses import dataclass

from suites.cache.l2.testbenches.mmio_bridge_entry.transactions import (
    EdgeExpectation,
    Outputs,
    Request,
    Response,
    RxData,
    RxResponse,
    TxData,
    TxRequest,
)


READ_OPCODE = 0x4
WRITE_OPCODES = (0x0, 0x1)
TX_READ_OPCODE = 0x04
TX_WRITE_OPCODE = 0x1C
WRITE_COMPLETION_OPCODES = (0x4, 0x5)
WRITE_DBID_OPCODES = (0x5, 0x6, 0xE)

BEAT_BYTES = 32
LANE_BYTES = 8
REQUEST_BYTES = 8
ADDRESS_BITS = 48
REQUEST_DATA_BITS = 64

RESET_OUTPUTS = Outputs(request_ready=True)
RESET_EDGE = EdgeExpectation(RESET_OUTPUTS, RESET_OUTPUTS)
RESET_ALLOW_RETRY = True


def _validate_range(name: str, value: int, width: int) -> None:
    if type(value) is not int or not 0 <= value < 1 << width:
        raise ValueError(f"{name} must be an unsigned {width}-bit integer")


def _validate_bool(name: str, value: bool) -> None:
    if type(value) is not bool:
        raise TypeError(f"{name} must be a bool")


def _validate_request(request: Request) -> None:
    if not isinstance(request, Request):
        raise TypeError("request must be a Request")
    if type(request.uid) is not int or request.uid < 0:
        raise ValueError("request.uid must be a nonnegative integer")
    _validate_range("request.opcode", request.opcode, 4)
    _validate_range("request.size", request.size, 2)
    _validate_range("request.source", request.source, 5)
    _validate_range("request.address", request.address, ADDRESS_BITS)
    _validate_bool("request.mm", request.mm)
    _validate_bool("request.nc", request.nc)
    _validate_range("request.mask", request.mask, 8)
    _validate_range("request.data", request.data, REQUEST_DATA_BITS)
    _validate_bool("request.corrupt", request.corrupt)


def _validate_rx_response(response: RxResponse) -> None:
    if not isinstance(response, RxResponse):
        raise TypeError("response must be an RxResponse")
    _validate_range("rx_response.source", response.source, 11)
    _validate_range("rx_response.opcode", response.opcode, 5)
    _validate_range("rx_response.error", response.error, 2)
    _validate_range("rx_response.dbid", response.dbid, 12)
    _validate_range("rx_response.credit_type", response.credit_type, 4)
    _validate_bool("rx_response.trace", response.trace)


def _validate_rx_data(read_data: RxData) -> None:
    if not isinstance(read_data, RxData):
        raise TypeError("read_data must be an RxData")
    _validate_range("read_data.error", read_data.error, 2)
    _validate_range("read_data.data", read_data.data, BEAT_BYTES * 8)
    _validate_range("read_data.data_check", read_data.data_check, BEAT_BYTES)
    _validate_range("read_data.poison", read_data.poison, 4)


def _lane_start(address: int) -> int:
    """Return the byte offset of the containing 64-bit lane in a 32-byte beat."""
    _validate_range("address", address, ADDRESS_BITS)
    return (address % BEAT_BYTES // LANE_BYTES) * LANE_BYTES


def _odd_check_bits(block: bytes) -> int:
    """Return one odd-total-parity check bit per byte in a 32-byte block."""
    if len(block) != BEAT_BYTES:
        raise ValueError("a data beat contains exactly 32 bytes")
    bits = 0
    for index, byte in enumerate(block):
        if byte.bit_count() % 2 == 0:
            bits |= 1 << index
    return bits


def clean_rx_data(block: bytes) -> RxData:
    """Build a zero-error 32-byte peer beat with odd parity in every byte."""
    if not isinstance(block, (bytes, bytearray)):
        raise TypeError("block must be bytes or bytearray")
    if len(block) != BEAT_BYTES:
        raise ValueError("an RXDAT beat contains exactly 32 bytes")
    raw = bytes(block)
    return RxData(
        error=0,
        data=int.from_bytes(raw, "little"),
        data_check=_odd_check_bits(raw),
        poison=0,
    )


def tx_request(
    request: Request,
    *,
    live_io_id: int,
    allow_retry: bool = RESET_ALLOW_RETRY,
    credit_type: int = 0,
) -> TxRequest:
    """Predict candidate public TXREQ fields from one accepted input request.

    ``live_io_id`` is the current physical route value, not a caller UID.  The
    non-read diagnostic encoding shares the write TXREQ opcode in this
    candidate and remains ``inferred`` until the upstream protocol contract is
    supplied.
    """
    _validate_request(request)
    _validate_range("live_io_id", live_io_id, 1)
    _validate_bool("allow_retry", allow_retry)
    _validate_range("credit_type", credit_type, 4)

    # Independent truth tables make the MM/NC attribute relation reviewable
    # without reproducing the DUT's packed concatenations.
    order = {False: 0b11, True: 0b10}[request.mm]
    device = not request.mm
    ewa = request.nc or request.mm
    return TxRequest(
        txn_id=live_io_id,
        opcode=TX_READ_OPCODE if request.opcode == READ_OPCODE else TX_WRITE_OPCODE,
        size=request.size,
        address=request.address,
        allow_retry=allow_retry,
        order=order,
        credit_type=0 if allow_retry else credit_type,
        device=device,
        ewa=ewa,
    )


def write_data(request: Request, dbid_return: RxResponse) -> TxData:
    """Predict candidate TXDAT for a write with a planned DBID return.

    The scenario selects the qualifying return and keeps its metadata stable.
    Unqualified or duplicate deliveries are outside this helper and require
    explicit edge expectations.  Byte arithmetic and parity are computed
    independently from the packed DUT expressions.
    """
    _validate_request(request)
    _validate_rx_response(dbid_return)
    if request.opcode not in WRITE_OPCODES:
        raise ValueError("TXDAT prediction requires a write request")
    if dbid_return.opcode not in WRITE_DBID_OPCODES:
        raise ValueError("TXDAT prediction requires a DBID-bearing return")

    lane_start = _lane_start(request.address)
    block = bytearray(BEAT_BYTES)
    byte_enable = 0
    request_bytes = request.data.to_bytes(REQUEST_BYTES, "little")
    for index, byte in enumerate(request_bytes):
        if request.mask & (1 << index):
            destination = lane_start + index
            block[destination] = byte
            byte_enable |= 1 << destination

    beat_offset = request.address % (2 * BEAT_BYTES)
    return TxData(
        target=dbid_return.source,
        txn_id=dbid_return.dbid,
        error=2 if request.corrupt else 0,
        cc_id=beat_offset // (2 * LANE_BYTES),
        data_id=2 * (beat_offset // BEAT_BYTES),
        trace=dbid_return.trace,
        byte_enable=byte_enable,
        data=int.from_bytes(block, "little"),
        data_check=_odd_check_bits(block),
        poison=0xF if request.corrupt else 0,
    )


@dataclass(frozen=True)
class ResponseErrors:
    """Candidate sticky public error flags for one accepted request UID.

    A fresh instance is the state at a newly accepted request.  It is scoped
    to one UID and must not be shared across reset epochs or successor offers.
    """

    denied: bool = False
    corrupt: bool = False

    def after_edge(
        self,
        *,
        completion_error: int | None = None,
        read_data: RxData | None = None,
    ) -> "ResponseErrors":
        """Apply the planned completion and/or accepted RXDAT on one edge.

        ``completion_error`` is supplied only for an eligible write-completion
        response.  A valid-only presentation, ReadReceipt, DBID-only return, or
        unqualified delivery is not a completion error.  If completion and
        data occur on the same edge, the completion response decides the
        ``denied`` contribution while RXDAT independently contributes
        ``corrupt``.  This priority is an inferred candidate rule.
        """
        if completion_error is not None:
            _validate_range("completion_error", completion_error, 2)

        data_denied = False
        data_corrupt = False
        if read_data is not None:
            _validate_rx_data(read_data)
            block = read_data.data.to_bytes(BEAT_BYTES, "little")
            bad_check = any(
                (byte.bit_count() + ((read_data.data_check >> index) & 1)) % 2 == 0
                for index, byte in enumerate(block)
            )
            data_denied = read_data.error == 3
            data_corrupt = (
                read_data.error in (2, 3)
                or bad_check
                or bool(read_data.poison)
            )

        denied_on_edge = (
            data_denied
            if completion_error is None
            else completion_error in (2, 3)
        )
        return ResponseErrors(
            denied=self.denied or denied_on_edge,
            corrupt=self.corrupt or data_corrupt,
        )


def upstream_response(
    request: Request,
    errors: ResponseErrors,
    *,
    read_data: RxData | None = None,
) -> Response:
    """Predict the public upstream result after its qualifying obligations.

    For a read, callers provide the accepted 32-byte RXDAT beat and an
    ``errors`` value already advanced for that delivery.  For a write or the
    non-read diagnostic path, ``read_data`` must be absent and the upstream
    data field is outside the comparison domain.
    """
    _validate_request(request)
    if not isinstance(errors, ResponseErrors):
        raise TypeError("errors must be ResponseErrors")

    if request.opcode == READ_OPCODE:
        if read_data is None:
            raise ValueError("a read response requires its planned accepted data")
        _validate_rx_data(read_data)
        start = _lane_start(request.address)
        block = read_data.data.to_bytes(BEAT_BYTES, "little")
        lane = int.from_bytes(block[start:start + LANE_BYTES], "little")
        return Response(
            opcode=1,
            size=request.size,
            source=request.source,
            denied=errors.denied,
            data=lane,
            corrupt=errors.corrupt,
        )

    if read_data is not None:
        raise ValueError("a write response has no read-data input")
    return Response(
        opcode=0,
        size=request.size,
        source=request.source,
        denied=errors.denied,
        data=None,
        corrupt=False,
    )


def clean_read_response(request: Request, block: bytes) -> Response:
    """Transparent source/size and full-lane oracle for an aligned clean read."""
    _validate_request(request)
    if (
        len(block) != BEAT_BYTES
        or request.opcode != READ_OPCODE
        or request.size != 3
        or request.address % LANE_BYTES
    ):
        raise ValueError("this reference vector requires an aligned eight-byte read")
    return upstream_response(
        request,
        ResponseErrors(),
        read_data=clean_rx_data(block),
    )
