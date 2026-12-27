"""Fixed input vectors and distinguishing controls for the candidate oracle."""

from dataclasses import replace

import pytest
from toffee import Scoreboard

from suites.cache.l2.testbenches.mmio_bridge_entry.model import (
    RESET_ALLOW_RETRY,
    RESET_EDGE,
    RESET_OUTPUTS,
    ResponseErrors,
)
from suites.cache.l2.testbenches.mmio_bridge_entry.transactions import (
    Outputs,
    Request,
    Response,
    RxData,
    RxResponse,
    TxData,
    TxRequest,
)


pytestmark = [pytest.mark.selftest, pytest.mark.modelcheck]

WRITE = Request(
    uid=7,
    opcode=1,
    size=3,
    source=9,
    address=0x2030,
    mm=False,
    nc=False,
    mask=0xA5,
    data=0xFE7F3F1F0F070301,
    corrupt=False,
)
DBID = RxResponse(
    source=0x451,
    opcode=6,
    error=0,
    dbid=0xA62,
    credit_type=0,
    trace=True,
)
SPARSE = TxData(
    target=0x451,
    txn_id=0xA62,
    error=0,
    cc_id=3,
    data_id=2,
    trace=True,
    byte_enable=0x00A50000,
    data=0xFE003F0000070001 << 128,
    data_check=0xFF7AFFFF,
    poison=0,
)
READ = Request(
    uid=91,
    opcode=4,
    size=3,
    source=0x15,
    address=0x10,
    mm=False,
    nc=False,
    mask=0xFF,
    data=0,
    corrupt=False,
)
READ_BYTES = bytes.fromhex(
    "1011121314151617 "
    "2021222324252627 "
    "3031323334353637 "
    "4041424344454647"
)
DAT = RxData(
    error=0,
    data=0x4746454443424140373635343332313027262524232221201716151413121110,
    data_check=0x96699696,
    poison=0,
)
READ_RESPONSE = Response(
    opcode=1,
    size=3,
    source=0x15,
    denied=False,
    data=0x3736353433323130,
    corrupt=False,
)


@pytest.mark.parametrize(
    ("opcode", "tx_opcode"),
    ((0x4, 0x04), (0x0, 0x1C), (0x1, 0x1C), (0xF, 0x1C)),
    ids=("read", "write-full", "write-partial", "reserved-diagnostic"),
)
def test_tx_request_opcode_candidate(
    mmio_bridge_entry_reference_model,
    opcode,
    tx_opcode,
):
    request = replace(READ, opcode=opcode)
    assert mmio_bridge_entry_reference_model.tx_request(request, live_io_id=1).opcode == tx_opcode


@pytest.mark.parametrize(
    ("mm", "nc", "order", "device", "ewa"),
    (
        (False, False, 3, True, False),
        (False, True, 3, True, True),
        (True, False, 2, False, True),
        (True, True, 2, False, True),
    ),
    ids=("mm0-nc0", "mm0-nc1", "mm1-nc0", "mm1-nc1"),
)
@pytest.mark.parametrize(("size", "live_io_id"), ((0, 0), (0, 1), (3, 0), (3, 1)))
def test_tx_request_fields(
    mmio_bridge_entry_reference_model,
    mm,
    nc,
    order,
    device,
    ewa,
    size,
    live_io_id,
):
    request = replace(READ, size=size, mm=mm, nc=nc)
    expected = TxRequest(
        txn_id=live_io_id,
        opcode=0x04,
        size=size,
        address=request.address,
        allow_retry=True,
        order=order,
        credit_type=0,
        device=device,
        ewa=ewa,
    )
    assert mmio_bridge_entry_reference_model.tx_request(request, live_io_id=live_io_id) == expected


def test_tx_request_distinguishes_wrong_identity_and_attributes(mmio_bridge_entry_reference_model):
    request = replace(READ, mm=False, nc=True)
    expected = TxRequest(
        txn_id=1,
        opcode=0x04,
        size=3,
        address=request.address,
        allow_retry=True,
        order=3,
        credit_type=0,
        device=True,
        ewa=True,
    )
    assert mmio_bridge_entry_reference_model.tx_request(request, live_io_id=1) == expected
    assert mmio_bridge_entry_reference_model.tx_request(
        request,
        live_io_id=1,
        allow_retry=False,
        credit_type=7,
    ) == replace(expected, allow_retry=False, credit_type=7)

    scoreboard = Scoreboard("fixed TXREQ vector")
    scoreboard.check(
        expected=expected,
        actual=mmio_bridge_entry_reference_model.tx_request(request, live_io_id=1),
    )
    for field, wrong in (
        ("txn_id", replace(expected, txn_id=0)),
        ("opcode", replace(expected, opcode=0x1C)),
        ("order", replace(expected, order=2)),
        ("device", replace(expected, device=False)),
        ("ewa", replace(expected, ewa=False)),
        ("allow_retry", replace(expected, allow_retry=False)),
        ("credit_type", replace(expected, credit_type=7)),
    ):
        with pytest.raises(AssertionError, match=field):
            scoreboard.check(expected=expected, actual=wrong)


@pytest.mark.parametrize(
    ("address", "lane", "cc_id", "data_id"),
    (
        (0x2000, 0, 0, 0),
        (0x2008, 1, 0, 0),
        (0x2010, 2, 1, 0),
        (0x2018, 3, 1, 0),
        (0x2020, 0, 2, 2),
        (0x2028, 1, 2, 2),
        (0x2030, 2, 3, 2),
        (0x2038, 3, 3, 2),
    ),
)
@pytest.mark.parametrize(
    ("mask", "word", "check_byte"),
    (
        (0xA5, 0xFE003F0000070001, 0x7A),
        (0xFF, 0xFE7F3F1F0F070301, 0x2A),
    ),
    ids=("sparse", "full"),
)
def test_txdat_lanes(
    mmio_bridge_entry_reference_model,
    address,
    lane,
    cc_id,
    data_id,
    mask,
    word,
    check_byte,
):
    request = replace(
        WRITE,
        address=address,
        mask=mask,
        opcode=0 if mask == 0xFF else 1,
    )
    expected = replace(
        SPARSE,
        cc_id=cc_id,
        data_id=data_id,
        byte_enable=mask << (8 * lane),
        data=word << (64 * lane),
        data_check=0xFFFFFFFF ^ ((0xFF ^ check_byte) << (8 * lane)),
    )
    assert mmio_bridge_entry_reference_model.write_data(request, DBID) == expected


def test_txdat_distinguishes_wrong_packing(mmio_bridge_entry_reference_model):
    assert mmio_bridge_entry_reference_model.write_data(WRITE, DBID) == SPARSE

    raw_bytes = WRITE.data.to_bytes(8, "big")
    reversed_masked = bytes(
        byte if WRITE.mask & (1 << index) else 0
        for index, byte in enumerate(raw_bytes)
    )
    alternatives = (
        ("data", replace(SPARSE, data=int.from_bytes(reversed_masked, "little") << 128)),
        ("byte_enable", replace(SPARSE, byte_enable=WRITE.mask)),
        ("data", replace(SPARSE, data=WRITE.data << 128)),
        ("data_check", replace(SPARSE, data_check=0x00850000)),
        ("target", replace(SPARSE, target=DBID.dbid, txn_id=DBID.source)),
    )
    scoreboard = Scoreboard("fixed TXDAT vector")
    scoreboard.check(expected=SPARSE, actual=mmio_bridge_entry_reference_model.write_data(WRITE, DBID))
    for field, wrong in alternatives:
        with pytest.raises(AssertionError, match=field):
            scoreboard.check(expected=SPARSE, actual=wrong)

    assert mmio_bridge_entry_reference_model.write_data(
        replace(WRITE, corrupt=True),
        DBID,
    ) == replace(SPARSE, error=2, poison=0xF)
    assert mmio_bridge_entry_reference_model.write_data(
        replace(WRITE, mask=0),
        DBID,
    ) == replace(
        SPARSE,
        byte_enable=0,
        data=0,
        data_check=0xFFFFFFFF,
    )


@pytest.mark.parametrize(
    ("address", "word"),
    (
        (0x00, 0x1716151413121110),
        (0x08, 0x2726252423222120),
        (0x10, 0x3736353433323130),
        (0x18, 0x4746454443424140),
    ),
)
def test_rxdat_selects_accepted_lane(mmio_bridge_entry_reference_model, address, word):
    request = replace(READ, address=address)
    expected = replace(READ_RESPONSE, data=word)
    assert mmio_bridge_entry_reference_model.clean_rx_data(READ_BYTES) == DAT
    assert mmio_bridge_entry_reference_model.clean_read_response(request, READ_BYTES) == expected
    assert mmio_bridge_entry_reference_model.upstream_response(
        request,
        mmio_bridge_entry_reference_model.errors,
        read_data=DAT,
    ) == expected


def test_rxdat_compares_full_lane_from_accepted_request(mmio_bridge_entry_reference_model):
    accepted = replace(READ, address=0x13, size=0, mask=8)
    waiting = replace(accepted, uid=92, source=2, address=0x0B)
    expected = replace(READ_RESPONSE, size=0)
    assert mmio_bridge_entry_reference_model.upstream_response(
        accepted,
        mmio_bridge_entry_reference_model.errors,
        read_data=DAT,
    ) == expected

    scoreboard = Scoreboard("fixed RXDAT response")
    for field, wrong in (
        ("data", replace(expected, data=0x3031323334353637)),
        ("data", replace(expected, data=0x33)),
        ("data", replace(expected, data=0x2726252423222120)),
        ("source", replace(expected, source=waiting.source)),
    ):
        with pytest.raises(AssertionError, match=field):
            scoreboard.check(expected=expected, actual=wrong)


@pytest.mark.parametrize(
    ("err", "denied", "corrupt"),
    (
        (0, False, False),
        (1, False, False),
        (2, False, True),
        (3, True, True),
    ),
)
def test_rxdat_error_truth_table(mmio_bridge_entry_reference_model, err, denied, corrupt):
    dat = replace(DAT, error=err)
    expected = replace(READ_RESPONSE, denied=denied, corrupt=corrupt)
    history = mmio_bridge_entry_reference_model.errors.after_edge(read_data=dat)
    assert mmio_bridge_entry_reference_model.upstream_response(READ, history, read_data=dat) == expected
    if err == 2:
        wrong = replace(expected, denied=err in (2, 3))
        with pytest.raises(AssertionError, match="denied"):
            Scoreboard("DAT Err2").check(expected=expected, actual=wrong)


@pytest.mark.parametrize(
    ("check_flip", "poison"),
    (
        (1 << 17, 0),
        (1, 0),
        (0, 1),
        (0, 2),
        (0, 4),
        (0, 8),
    ),
    ids=(
        "selected-check",
        "unselected-check",
        "poison-0",
        "poison-1",
        "poison-2",
        "poison-3",
    ),
)
def test_rxdat_checks_entire_beat(mmio_bridge_entry_reference_model, check_flip, poison):
    dat = replace(DAT, data_check=DAT.data_check ^ check_flip, poison=poison)
    expected = replace(READ_RESPONSE, corrupt=True)
    history = mmio_bridge_entry_reference_model.errors.after_edge(read_data=dat)
    assert mmio_bridge_entry_reference_model.upstream_response(READ, history, read_data=dat) == expected
    if check_flip:
        selected_byte_checks = 0x00FF0000
        wrong = replace(
            expected,
            corrupt=bool((dat.data_check ^ DAT.data_check) & selected_byte_checks),
        )
        if check_flip == 1:
            with pytest.raises(AssertionError, match="corrupt"):
                Scoreboard("all-byte parity").check(
                    expected=expected,
                    actual=wrong,
                )
        else:
            assert wrong == expected


@pytest.mark.parametrize(
    ("err", "denied"),
    ((0, False), (1, False), (2, True), (3, True)),
)
def test_rsp_error_truth_table(mmio_bridge_entry_reference_model, err, denied):
    history = mmio_bridge_entry_reference_model.errors.after_edge(completion_error=err)
    assert mmio_bridge_entry_reference_model.upstream_response(WRITE, history) == Response(
        0,
        3,
        9,
        denied,
        None,
        False,
    )


def test_same_edge_priority_and_sticky_error_history(mmio_bridge_entry_reference_model):
    clean = mmio_bridge_entry_reference_model.errors
    dat_err3 = replace(DAT, error=3)
    same_edge = clean.after_edge(completion_error=0, read_data=dat_err3)
    split_edges = clean.after_edge(completion_error=0).after_edge(read_data=dat_err3)
    sticky = clean.after_edge(completion_error=2).after_edge(read_data=DAT)
    assert same_edge == ResponseErrors(False, True)
    assert split_edges == ResponseErrors(True, True)
    assert sticky == ResponseErrors(True, False)
    assert same_edge.after_edge(completion_error=0) == ResponseErrors(False, True)

    scoreboard = Scoreboard("edge error history")
    with pytest.raises(AssertionError, match="denied"):
        scoreboard.check(
            expected=ResponseErrors(False, True),
            actual=ResponseErrors(
                denied=bool(0 in (2, 3) or dat_err3.error == 3),
                corrupt=True,
            ),
        )
    with pytest.raises(AssertionError, match="denied"):
        scoreboard.check(
            expected=ResponseErrors(True, False),
            actual=ResponseErrors(
                denied=DAT.error == 3,
                corrupt=False,
            ),
        )


@pytest.mark.parametrize("path", ("normal", "exception"))
def test_fixture_error_state_is_case_local(mmio_bridge_entry_reference_model, path):
    assert mmio_bridge_entry_reference_model.errors == ResponseErrors(False, False)
    dirty = mmio_bridge_entry_reference_model.errors.after_edge(read_data=replace(DAT, error=3))
    assert dirty == ResponseErrors(True, True)
    next_request = replace(READ, uid=92, source=2)
    expected = replace(READ_RESPONSE, source=2)
    if path == "exception":
        with pytest.raises(ValueError, match="requires its planned accepted data"):
            mmio_bridge_entry_reference_model.upstream_response(READ, dirty)
    else:
        assert mmio_bridge_entry_reference_model.upstream_response(
            READ,
            dirty,
            read_data=DAT,
        ) == replace(READ_RESPONSE, denied=True, corrupt=True)
    assert mmio_bridge_entry_reference_model.upstream_response(
        next_request,
        mmio_bridge_entry_reference_model.errors,
        read_data=DAT,
    ) == expected
    # Leave the fixture state dirty; a wider scope would leak it to the next case.
    mmio_bridge_entry_reference_model.errors = dirty


def test_reset_image_and_first_retry_visibility(mmio_bridge_entry_reference_model):
    assert RESET_EDGE.before == RESET_EDGE.after == RESET_OUTPUTS
    assert RESET_OUTPUTS == Outputs(request_ready=True)
    assert RESET_ALLOW_RETRY is True

    first = mmio_bridge_entry_reference_model.tx_request(READ, live_io_id=1)
    assert (first.allow_retry, first.credit_type) == (True, 0)
    wrong_retry = replace(first, allow_retry=False, credit_type=7)
    with pytest.raises(AssertionError, match="allow_retry"):
        Scoreboard("reset allowRetry").check(expected=first, actual=wrong_retry)

    wrong_reset = Outputs(request_ready=True, is_read=True)
    with pytest.raises(AssertionError, match="is_read"):
        Scoreboard("reset control image").check(
            expected=RESET_OUTPUTS,
            actual=wrong_reset,
        )


def test_model_rejects_out_of_domain_or_malformed_inputs(mmio_bridge_entry_reference_model):
    with pytest.raises(ValueError, match="write request"):
        mmio_bridge_entry_reference_model.write_data(READ, DBID)
    with pytest.raises(ValueError, match="DBID-bearing"):
        mmio_bridge_entry_reference_model.write_data(WRITE, replace(DBID, opcode=4))
    with pytest.raises(ValueError, match="live_io_id"):
        mmio_bridge_entry_reference_model.tx_request(READ, live_io_id=2)
    with pytest.raises(ValueError, match="32 bytes"):
        mmio_bridge_entry_reference_model.clean_rx_data(bytes(31))
    with pytest.raises(ValueError, match="planned accepted data"):
        mmio_bridge_entry_reference_model.upstream_response(READ, mmio_bridge_entry_reference_model.errors)
    with pytest.raises(ValueError, match="request.address"):
        mmio_bridge_entry_reference_model.tx_request(replace(READ, address=1 << 48), live_io_id=0)
    with pytest.raises(TypeError, match="request.mm"):
        mmio_bridge_entry_reference_model.tx_request(replace(READ, mm=1), live_io_id=0)
