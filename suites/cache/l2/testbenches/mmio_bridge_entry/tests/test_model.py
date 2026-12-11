"""Fixed input vectors and distinguishing controls for the candidate oracle."""

from dataclasses import replace

import pytest
from toffee import Scoreboard

from suites.cache.l2.testbenches.mmio_bridge_entry.checker import EdgeChecker, ObligationError
from suites.cache.l2.testbenches.mmio_bridge_entry.env.bundle import PORTS
from suites.cache.l2.testbenches.mmio_bridge_entry.env.driver import encode
from suites.cache.l2.testbenches.mmio_bridge_entry.env.monitor import Sample
from suites.cache.l2.testbenches.mmio_bridge_entry.model import RESET_EDGE, ResponseErrors
from suites.cache.l2.testbenches.mmio_bridge_entry.transactions import (
    Completion, CreditQuery, EdgeExpectation, Handshake, Outputs, Request, Response, RxData,
    RxResponse, Stimulus, TxData, TxRequest,
)


pytestmark = [pytest.mark.selftest, pytest.mark.modelcheck]

WRITE = Request(7, 1, 3, 9, 0x2030, False, False, 0xA5, 0xFE7F3F1F0F070301, False)
DBID = RxResponse(source=0x451, opcode=6, error=0, dbid=0xA62, credit_type=0, trace=True)
SPARSE = TxData(
    target=0x451, txn_id=0xA62, error=0, cc_id=3, data_id=2, trace=True,
    byte_enable=0x00A50000, data=0xFE003F0000070001 << 128, data_check=0xFF7AFFFF, poison=0,
)
READ = Request(91, 4, 3, 0x15, 0x10, False, False, 0xFF, 0, False)
READ_BYTES = bytes.fromhex("1011121314151617 2021222324252627 3031323334353637 4041424344454647")
DAT = RxData(0, 0x4746454443424140373635343332313027262524232221201716151413121110, 0x96699696, 0)
READ_RESPONSE = Response(1, 3, 0x15, False, 0x3736353433323130, False)


@pytest.mark.parametrize(("address", "lane", "cc_id", "data_id"), [
    (0x2000, 0, 0, 0), (0x2008, 1, 0, 0), (0x2010, 2, 1, 0), (0x2018, 3, 1, 0),
    (0x2020, 0, 2, 2), (0x2028, 1, 2, 2), (0x2030, 2, 3, 2), (0x2038, 3, 3, 2),
])
@pytest.mark.parametrize(("mask", "word", "check_byte"), [
    (0xA5, 0xFE003F0000070001, 0x7A), (0xFF, 0xFE7F3F1F0F070301, 0x2A),
], ids=["sparse", "full"])
def test_txdat_lanes(mmio_reference_model, address, lane, cc_id, data_id, mask, word, check_byte):
    request = replace(WRITE, address=address, mask=mask, opcode=0 if mask == 0xFF else 1)
    expected = replace(
        SPARSE, cc_id=cc_id, data_id=data_id, byte_enable=mask << (8 * lane),
        data=word << (64 * lane), data_check=0xFFFFFFFF ^ ((0xFF ^ check_byte) << (8 * lane)),
    )
    assert mmio_reference_model.write_data(request, DBID) == expected


def test_txdat_distinguishes_wrong_packing(mmio_reference_model):
    assert mmio_reference_model.write_data(WRITE, DBID) == SPARSE
    # Wrong rules applied to the same input: reverse bytes before masking, keep
    # BE at the low lane, leak masked bytes, complement parity, swap IDs.
    raw_bytes = WRITE.data.to_bytes(8, "big")
    reversed_masked = bytes(byte if WRITE.mask & (1 << i) else 0 for i, byte in enumerate(raw_bytes))
    alternatives = (
        ("data", replace(SPARSE, data=int.from_bytes(reversed_masked, "little") << 128)),
        ("byte_enable", replace(SPARSE, byte_enable=WRITE.mask)),
        ("data", replace(SPARSE, data=WRITE.data << 128)),
        ("data_check", replace(SPARSE, data_check=0x00850000)),
        ("target", replace(SPARSE, target=DBID.dbid, txn_id=DBID.source)),
    )
    scoreboard = Scoreboard("fixed TXDAT vector")
    scoreboard.check(expected=SPARSE, actual=mmio_reference_model.write_data(WRITE, DBID))
    for field, wrong in alternatives:
        with pytest.raises(AssertionError, match=field):
            scoreboard.check(expected=SPARSE, actual=wrong)
    assert mmio_reference_model.write_data(replace(WRITE, corrupt=True), DBID) == replace(
        SPARSE, error=2, poison=0xF,
    )
    assert mmio_reference_model.write_data(replace(WRITE, mask=0), DBID) == replace(
        SPARSE, byte_enable=0, data=0, data_check=0xFFFFFFFF,
    )


@pytest.mark.parametrize(("address", "word"), [
    (0x00, 0x1716151413121110), (0x08, 0x2726252423222120),
    (0x10, 0x3736353433323130), (0x18, 0x4746454443424140),
])
def test_rxdat_selects_accepted_lane(mmio_reference_model, address, word):
    request = replace(READ, address=address)
    expected = replace(READ_RESPONSE, data=word)
    assert mmio_reference_model.clean_rx_data(READ_BYTES) == DAT
    assert mmio_reference_model.clean_read_response(request, READ_BYTES) == expected
    assert mmio_reference_model.upstream_response(request, mmio_reference_model.errors, read_data=DAT) == expected


def test_rxdat_compares_full_lane_from_accepted_request(mmio_reference_model):
    accepted = replace(READ, address=0x13, size=0, mask=8)
    waiting = replace(accepted, uid=92, source=2, address=0x0B)
    expected = replace(READ_RESPONSE, size=0)
    assert mmio_reference_model.upstream_response(accepted, mmio_reference_model.errors, read_data=DAT) == expected

    scoreboard = Scoreboard("fixed RXDAT response")
    for field, wrong in (
        ("data", replace(expected, data=0x3031323334353637)),  # reverse the lane's bytes
        ("data", replace(expected, data=0x33)),  # trim to the requested byte
        ("data", replace(expected, data=0x2726252423222120)),  # select the waiting offer's lane
        ("source", replace(expected, source=waiting.source)),
    ):
        with pytest.raises(AssertionError, match=field):
            scoreboard.check(expected=expected, actual=wrong)


@pytest.mark.parametrize(("err", "denied", "corrupt"), [
    (0, False, False), (1, False, False), (2, False, True), (3, True, True),
])
def test_rxdat_error_truth_table(mmio_reference_model, err, denied, corrupt):
    dat = replace(DAT, error=err)
    expected = replace(READ_RESPONSE, denied=denied, corrupt=corrupt)
    history = mmio_reference_model.errors.after_edge(read_data=dat)
    assert mmio_reference_model.upstream_response(READ, history, read_data=dat) == expected
    if err == 2:
        wrong = replace(expected, denied=err in (2, 3))
        with pytest.raises(AssertionError, match="denied"):
            Scoreboard("DAT Err2").check(expected=expected, actual=wrong)


@pytest.mark.parametrize(("check_flip", "poison"), [
    (1 << 17, 0), (1, 0), (0, 1), (0, 2), (0, 4), (0, 8),
], ids=["selected-check", "unselected-check", "poison-0", "poison-1", "poison-2", "poison-3"])
def test_rxdat_checks_entire_beat(mmio_reference_model, check_flip, poison):
    dat = replace(DAT, data_check=DAT.data_check ^ check_flip, poison=poison)
    expected = replace(READ_RESPONSE, corrupt=True)
    history = mmio_reference_model.errors.after_edge(read_data=dat)
    assert mmio_reference_model.upstream_response(READ, history, read_data=dat) == expected
    if check_flip:
        selected_byte_checks = 0x00FF0000
        wrong = replace(expected, corrupt=bool((dat.data_check ^ DAT.data_check) & selected_byte_checks))
        if check_flip == 1:
            with pytest.raises(AssertionError, match="corrupt"):
                Scoreboard("all-byte parity").check(expected=expected, actual=wrong)
        else:
            assert wrong == expected  # The selected-byte control distinguishes scope.


@pytest.mark.parametrize(("err", "denied"), [(0, False), (1, False), (2, True), (3, True)])
def test_rsp_error_truth_table(mmio_reference_model, err, denied):
    history = mmio_reference_model.errors.after_edge(completion_error=err)
    assert mmio_reference_model.upstream_response(WRITE, history) == Response(0, 3, 9, denied, None, False)


def test_same_edge_priority_and_sticky_error_history(mmio_reference_model):
    clean = mmio_reference_model.errors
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
        # Merge both denied contributions, or give the DAT contribution priority.
        scoreboard.check(expected=ResponseErrors(False, True), actual=ResponseErrors(
            denied=bool(0 in (2, 3) or dat_err3.error == 3), corrupt=True,
        ))
    with pytest.raises(AssertionError, match="denied"):
        # Replace the previous denied flag with the last edge's contribution.
        scoreboard.check(expected=ResponseErrors(True, False), actual=ResponseErrors(
            denied=DAT.error == 3, corrupt=False,
        ))


@pytest.mark.parametrize("path", ["normal", "exception"])
def test_fixture_error_state_is_case_local(mmio_reference_model, path):
    assert mmio_reference_model.errors == ResponseErrors(False, False)
    dirty = mmio_reference_model.errors.after_edge(read_data=replace(DAT, error=3))
    assert dirty == ResponseErrors(True, True)
    next_request = replace(READ, uid=92, source=2)
    expected = replace(READ_RESPONSE, source=2)
    if path == "exception":
        with pytest.raises(ValueError, match="requires its planned accepted data"):
            mmio_reference_model.upstream_response(READ, dirty)
    else:
        assert mmio_reference_model.upstream_response(READ, dirty, read_data=DAT) == replace(
            READ_RESPONSE, denied=True, corrupt=True,
        )
    assert mmio_reference_model.upstream_response(next_request, mmio_reference_model.errors, read_data=DAT) == expected
    # Leave case-local state dirty so a wider fixture scope would fail the next case.
    mmio_reference_model.errors = dirty


IDLE = Outputs(request_ready=True)
READ_RELEASED = Outputs(request_ready=True, is_read=True)
READ_WAIT = Outputs(request_ready=False, rx_data_ready=True, waiting_for_receipt=True, is_read=True)
RECEIPT = RxResponse(source=0x132, opcode=8, error=0, dbid=0, credit_type=0, trace=False)
READ_CONSUMED = Outputs(request_ready=False, waiting_for_receipt=True, is_read=True)
WAIT_PINS = {"io_isRead": 1, "io_waitOnReadReceipt": 1, "io_chi_rx_dat_ready": 1}
RELEASED_PINS = {"io_isRead": 1, "io_req_ready": 1}
CONSUMED_PINS = {"io_isRead": 1, "io_waitOnReadReceipt": 1}


def observe(checker, edge, stimulus, before, after, expected, completion=None):
    """Feed hand-written output pins into the project monitor/checker cut."""
    driven = encode(stimulus)
    pins = dict.fromkeys(PORTS, 0) | driven
    checker.validate_stimulus(edge, stimulus, completion, diagnostic=False)
    checker.observe(
        edge, stimulus, driven, Sample(pins | before), Sample(pins | after),
        expected, completion, diagnostic=False,
    )


def accepted_read(checker, start, *, source=0x15, sends=1):
    request = replace(READ, source=source)
    tx = TxRequest(1, 4, 3, 0x10, True, 3, 0, True, False)
    presented = Outputs(request_ready=False, is_read=True, tx_request=tx)
    tx_pins = {
        "io_isRead": 1, "io_chi_tx_req_valid": 1, "io_chi_tx_req_bits_txnID": 1,
        "io_chi_tx_req_bits_opcode": 4, "io_chi_tx_req_bits_size": 3,
        "io_chi_tx_req_bits_addr": 0x10, "io_chi_tx_req_bits_allowRetry": 1,
        "io_chi_tx_req_bits_order": 3, "io_chi_tx_req_bits_memAttr_device": 1,
    }
    observe(
        checker, start, Stimulus(request=request, entry_id=1),
        {"io_req_ready": 1}, tx_pins,
        EdgeExpectation(IDLE, presented, 91, frozenset({Handshake.REQUEST})),
        Completion(sends, 1, 0, True),
    )
    observe(
        checker, start + 1, Stimulus(entry_id=1, tx_request_ready=True), tx_pins, WAIT_PINS,
        EdgeExpectation(presented, READ_WAIT, 91, frozenset({Handshake.TX_REQUEST})),
    )
    return request


def read_pins(source):
    return {
        "io_isRead": 1, "io_waitOnReadReceipt": 1, "io_resp_valid": 1,
        "io_resp_bits_opcode": 1, "io_resp_bits_size": 3, "io_resp_bits_source": source,
        "io_resp_bits_data": 0x3736353433323130,
    }


@pytest.mark.parametrize("wrong_rule", ["positive", "physical-slot", "post-edge-consume", "early-release"])
def test_checker_late_receipt_and_next_offer(mmio_reference_model, wrong_rule):
    checker = EdgeChecker()
    request = accepted_read(checker, 1)
    waiting = replace(READ, uid=92, source=2, address=0x08)
    payload = mmio_reference_model.upstream_response(request, mmio_reference_model.errors, read_data=DAT)
    presented = replace(READ_CONSUMED, response=payload)
    pins = read_pins(0x15)
    input_edge = Stimulus(request=waiting, entry_id=1, rx_data=DAT, response_ready=True)
    expected = EdgeExpectation(READ_WAIT, presented, 91, frozenset({Handshake.RX_DATA}))
    completion = Completion(1, 1, 0, True)
    if wrong_rule in ("physical-slot", "post-edge-consume"):
        if wrong_rule == "physical-slot":
            wrong = replace(expected, owner_uid=1)
            label = "edge owner UID"
        else:
            wrong = replace(expected, fires=expected.fires | {Handshake.RESPONSE})
            label = "N^- handshakes"
        with pytest.raises(AssertionError) as caught:
            observe(checker, 3, input_edge, WAIT_PINS, pins, wrong, completion)
        assert any(f"edge 3, {label}" in note for note in caught.value.__notes__)
        return

    observe(checker, 3, input_edge, WAIT_PINS, pins, expected, completion)
    assert checker.progress(91).response_observed_at == 3
    assert checker.progress(91).response_consumed_at is None
    consume = EdgeExpectation(presented, READ_CONSUMED, 91, frozenset({Handshake.RESPONSE}))
    ready = Stimulus(request=waiting, entry_id=1, response_ready=True)
    if wrong_rule == "early-release":
        with pytest.raises(ObligationError, match="released with outstanding.*receipt_effect"):
            observe(
                checker, 4, ready, pins, RELEASED_PINS, replace(consume, after=READ_RELEASED),
            )
        return

    observe(checker, 4, ready, pins, CONSUMED_PINS, consume)
    assert checker.progress(91).response_consumed_at == 4
    assert checker.progress(91).released_at is None
    assert checker.progress(92).accepted_at is None
    observe(
        checker, 5, Stimulus(request=waiting, entry_id=1, rx_response=RECEIPT),
        CONSUMED_PINS, RELEASED_PINS, EdgeExpectation(READ_CONSUMED, READ_RELEASED, 91),
    )
    assert (checker.progress(91).receipt_effects, checker.progress(91).released_at) == (1, 5)
    next_tx = TxRequest(1, 4, 3, 0x08, True, 3, 0, True, False)
    next_pins = {
        "io_isRead": 1, "io_chi_tx_req_valid": 1, "io_chi_tx_req_bits_txnID": 1,
        "io_chi_tx_req_bits_opcode": 4, "io_chi_tx_req_bits_size": 3,
        "io_chi_tx_req_bits_addr": 0x08, "io_chi_tx_req_bits_allowRetry": 1,
        "io_chi_tx_req_bits_order": 3, "io_chi_tx_req_bits_memAttr_device": 1,
    }
    observe(
        checker, 6, Stimulus(request=waiting, entry_id=1), RELEASED_PINS, next_pins,
        EdgeExpectation(READ_RELEASED, Outputs(False, is_read=True, tx_request=next_tx), 92,
                        frozenset({Handshake.REQUEST})),
    )
    assert checker.progress(92).accepted_at == 6
    with pytest.raises(ObligationError, match="uid=92.*rx_data.*receipt_effect.*release"):
        checker.assert_drained()
    observe(checker, 7, Stimulus(reset=True), {"io_req_ready": 1}, {"io_req_ready": 1}, RESET_EDGE)
    checker.assert_drained()


@pytest.mark.parametrize("wrong_owner", [False, True], ids=["same-uid", "new-uid"])
def test_checker_keeps_retry_attempt_under_original_uid(mmio_reference_model, wrong_owner):
    checker = EdgeChecker()
    request = accepted_read(checker, 1, sends=2)
    retry = RxResponse(source=0x132, opcode=3, error=0, dbid=0, credit_type=7, trace=False)
    query = Outputs(False, is_read=True, credit_query=CreditQuery(7, 0x132))
    query_pins = {
        "io_isRead": 1, "io_pCrd_query_valid": 1, "io_pCrd_query_bits_pCrdType": 7,
        "io_pCrd_query_bits_srcID": 0x132,
    }
    reissue = Outputs(False, is_read=True, tx_request=TxRequest(1, 4, 3, 0x10, False, 3, 7, True, False))
    tx_pins = {
        "io_isRead": 1, "io_chi_tx_req_valid": 1, "io_chi_tx_req_bits_txnID": 1,
        "io_chi_tx_req_bits_opcode": 4, "io_chi_tx_req_bits_size": 3, "io_chi_tx_req_bits_addr": 0x10,
        "io_chi_tx_req_bits_order": 3, "io_chi_tx_req_bits_pCrdType": 7,
        "io_chi_tx_req_bits_memAttr_device": 1,
    }
    observe(checker, 3, Stimulus(entry_id=1, rx_response=retry), WAIT_PINS, query_pins,
            EdgeExpectation(READ_WAIT, query, 91))
    observe(checker, 4, Stimulus(entry_id=1, credit_grant=True), query_pins, tx_pins,
            EdgeExpectation(query, reissue, 91))
    observe(checker, 5, Stimulus(entry_id=1), tx_pins, tx_pins, EdgeExpectation(reissue, reissue, 91))

    stimulus = Stimulus(entry_id=1, tx_request_ready=True)
    send = EdgeExpectation(reissue, READ_WAIT, 91, frozenset({Handshake.TX_REQUEST}))
    if wrong_owner:
        with pytest.raises(AssertionError) as caught:
            observe(checker, 6, stimulus, tx_pins, WAIT_PINS, replace(send, owner_uid=92))
        assert any("edge 6, edge owner UID" in note for note in caught.value.__notes__)
        return
    observe(checker, 6, stimulus, tx_pins, WAIT_PINS, send)

    payload = mmio_reference_model.upstream_response(request, mmio_reference_model.errors, read_data=DAT)
    presented = Outputs(False, is_read=True, response=payload)
    pins = read_pins(0x15) | {"io_waitOnReadReceipt": 0}
    observe(checker, 7, Stimulus(entry_id=1, rx_data=DAT, rx_response=RECEIPT),
            WAIT_PINS, pins, EdgeExpectation(READ_WAIT, presented, 91, frozenset({Handshake.RX_DATA})))
    observe(checker, 8, Stimulus(entry_id=1, response_ready=True), pins, RELEASED_PINS,
            EdgeExpectation(presented, READ_RELEASED, 91, frozenset({Handshake.RESPONSE})))
    checker.assert_drained()
    history = checker.progress(91)
    assert (history.accepted_at, history.tx_requests, history.response_consumed_at) == (1, 2, 8)
    with pytest.raises(KeyError):
        checker.progress(92)


def test_checker_distinguishes_same_uid_across_reset(mmio_reference_model):
    checker = EdgeChecker()
    old_request = accepted_read(checker, 1)
    old = checker.progress(91)
    observe(checker, 3, Stimulus(reset=True), {"io_req_ready": 1}, {"io_req_ready": 1}, RESET_EDGE)
    checker.assert_drained()
    request = accepted_read(checker, 4, source=2)
    assert request.uid == old_request.uid and request.source != old_request.source
    payload = mmio_reference_model.upstream_response(request, mmio_reference_model.errors, read_data=DAT)
    presented = Outputs(False, is_read=True, response=payload)
    pins = read_pins(2) | {"io_waitOnReadReceipt": 0}
    observe(
        checker, 6, Stimulus(entry_id=1, rx_data=DAT, rx_response=RECEIPT),
        WAIT_PINS, pins, EdgeExpectation(READ_WAIT, presented, 91, frozenset({Handshake.RX_DATA})),
    )
    observe(
        checker, 7, Stimulus(entry_id=1, response_ready=True),
        pins, RELEASED_PINS,
        EdgeExpectation(presented, READ_RELEASED, 91, frozenset({Handshake.RESPONSE})),
    )
    checker.assert_drained()
    cancelled = checker.progress(91, epoch=old.epoch)
    new = checker.progress(91)
    assert (cancelled.epoch, cancelled.cancelled_at, cancelled.response_consumed_at) == (0, 3, None)
    assert (new.epoch, new.cancelled_at, new.response_consumed_at, new.released_at) == (1, None, 7, 7)
    with pytest.raises(AssertionError):
        Scoreboard("UID-only lookup ambiguity").check(expected=cancelled, actual=new)


def test_write_and_invalid_payload_comparison_boundary(mmio_reference_model):
    checker = EdgeChecker()
    payload = mmio_reference_model.upstream_response(WRITE, mmio_reference_model.errors)
    assert payload == Response(0, 3, 9, False, None, False)
    # Probe decoding with two synthetic raw write payloads and an invalid payload.
    valid = {"io_resp_valid": 1, "io_resp_bits_size": 3, "io_resp_bits_source": 9}
    outputs = Outputs(False, response=payload)
    for data in (0, 0xFEDCBA9876543210):
        pins = valid | {"io_resp_bits_data": data}
        sample = Sample(dict.fromkeys(PORTS, 0) | pins)
        assert sample.outputs() == outputs
        with pytest.raises(AssertionError, match="data"):
            Scoreboard("write data is outside the comparison domain").check(
                expected=outputs, actual=replace(outputs, response=replace(payload, data=data)),
            )

    stale = {"io_req_ready": 1, "io_resp_bits_source": 9, "io_resp_bits_data": 0xFEDCBA9876543210}
    observe(checker, 1, Stimulus(), stale, stale, EdgeExpectation(IDLE, IDLE))
    wrong = replace(IDLE, response=payload)
    with pytest.raises(AssertionError) as caught:
        observe(checker, 2, Stimulus(), stale, stale, EdgeExpectation(wrong, IDLE))
    assert any("edge 2, N^- outputs" in note for note in caught.value.__notes__)
    checker.assert_drained()
