"""Basic public transaction API validation for dut:slice (top Slice_4).

Covers the minimal legal request handshake (scenario ``S-REQ-HS-ONE`` and its
``M-REQ-HS-ONE`` comparison), request-boundary field validation, the
``ChannelSample`` sampled-width contract and the submit / accept / response /
settle / finish obligation split.

Every real-DUT case calls only the public transaction API exposed by
``SliceEnv``; no test writes physical pins or calls ``Step`` directly.  The
independent expected values come from ``SliceOracle`` formulas and explicit
fixtures, never from reading DUT outputs back into the expectation.
"""

import pytest
from toffee import ClockCycles, ScoreboardMismatch

try:
    from suites.cache.llc.testbenches.slice.env import (
        ChannelSample,
        REQUEST_FIELDS,
        RequestHandle,
        SAMPLE_SCHEMAS,
        SliceOracle,
        SliceRequest,
        make_request,
        validate_channel_mapping,
        validate_request_mapping,
    )
except ImportError:
    from suites.cache.llc.testbenches.slice.env import (
        ChannelSample,
        REQUEST_FIELDS,
        RequestHandle,
        SAMPLE_SCHEMAS,
        SliceOracle,
        SliceRequest,
        make_request,
        validate_channel_mapping,
        validate_request_mapping,
    )


# ---------------------------------------------------------------------------
# Pure request/channel boundary validation (no DUT)
# ---------------------------------------------------------------------------


@pytest.mark.selftest
def test_validate_request_mapping_rejects_unknown_missing_width_type_and_opcode():
    """Every malformed request is rejected at the transaction boundary."""
    request = make_request()
    assert isinstance(request, SliceRequest)
    assert validate_request_mapping(request.as_dict()) == request.as_dict()
    assert set(request.as_dict()) == set(REQUEST_FIELDS)

    base = request.as_dict()

    missing = dict(base)
    missing.pop("addr")
    with pytest.raises(ValueError, match="missing=\\['addr'\\]"):
        validate_request_mapping(missing)

    extra = dict(base, bogus=0)
    with pytest.raises(ValueError, match="extra=\\['bogus'\\]"):
        validate_request_mapping(extra)

    out_of_width = dict(base, addr=1 << 48)
    with pytest.raises(ValueError, match="addr=281474976710656 does not fit 48 bits"):
        validate_request_mapping(out_of_width)

    negative = dict(base, order=-1)
    with pytest.raises(ValueError, match="order=-1 does not fit 2 bits"):
        validate_request_mapping(negative)

    wrong_type = dict(base, tgtID="0x21")
    with pytest.raises(TypeError, match="tgtID must be an int"):
        validate_request_mapping(wrong_type)

    bool_value = dict(base, allowRetry=True)
    with pytest.raises(TypeError, match="allowRetry must be an int"):
        validate_request_mapping(bool_value)

    unclassified = dict(base, opcode=0x3F)
    with pytest.raises(ValueError, match="unclassified"):
        validate_request_mapping(unclassified)

    with pytest.raises(TypeError, match="mapping"):
        validate_request_mapping([("addr", 0)])

    # Explicit defaults still build a legal, classified request.
    assert make_request(opcode=0xC, addr=0x40).opcode == 0xC


@pytest.mark.selftest
def test_channel_sample_keeps_spec_precision_and_reports_sampled_width():
    """A narrowed sample is reported instead of shrinking the expectation."""
    spec = SAMPLE_SCHEMAS["in_rx_rsp"]
    values = {name: 0 for name in spec}
    values.update(tgtID=0x21, srcID=0x01, txnID=0x101)
    widths = dict(spec)
    widths["fwdState"] = 0
    sample = ChannelSample("in_rx_rsp", values, widths, dict(spec))

    assert dict(sample) == values
    assert sample.channel == "in_rx_rsp"
    assert sample.spec_widths["fwdState"] == 3
    assert sample.width_gaps() == {"fwdState": (3, 0)}
    assert sample.unverified_fields() == {"fwdState": (0, 3)}

    with pytest.raises(ValueError, match="does not match"):
        ChannelSample("in_rx_dat", values, widths, dict(spec))


@pytest.mark.selftest
def test_validate_channel_mapping_rejects_unknown_missing_extra_and_width():
    """No-ready input payloads are validated before any pulse is driven."""
    payload = {
        "srcID": 0x01,
        "txnID": 0x101,
        "opcode": 0x1,
        "dbID": 0x000,
    }
    assert validate_channel_mapping("in_tx_rsp", payload) == payload

    with pytest.raises(KeyError, match="unknown channel"):
        validate_channel_mapping("no_such_channel", payload)

    with pytest.raises(ValueError, match="missing=\\['dbID'\\]"):
        validate_channel_mapping("in_tx_rsp", {"srcID": 1, "txnID": 1, "opcode": 1})

    with pytest.raises(ValueError, match="extra=\\['bogus'\\]"):
        validate_channel_mapping("in_tx_rsp", dict(payload, bogus=0))

    with pytest.raises(ValueError, match="does not fit 5 bits"):
        validate_channel_mapping("in_tx_rsp", dict(payload, opcode=0x20))

    with pytest.raises(TypeError, match="must be an int"):
        validate_channel_mapping("in_tx_rsp", dict(payload, srcID=True))


# ---------------------------------------------------------------------------
# Width-aware comparison control (uses ut_check, no clock advance)
# ---------------------------------------------------------------------------


@pytest.mark.selftest
@pytest.mark.envcheck
def test_check_response_masks_to_sampled_width_and_records_gap(slice_env):
    """A field sampled narrower than spec cannot satisfy a wider expectation."""
    spec = SAMPLE_SCHEMAS["in_rx_rsp"]
    values = {name: 0 for name in spec}
    values.update(tgtID=0x21, srcID=0x01, txnID=0x101)
    widths = dict(spec)
    widths["txnID"] = 8
    sample = ChannelSample("in_rx_rsp", values, widths, dict(spec))

    with pytest.raises(ScoreboardMismatch, match="M-RSP-CHAN-IDENT"):
        slice_env.check_response(
            {"tgtID": 0x21, "srcID": 0x01, "txnID": 0x101},
            sample,
            record_matrix=False,
        )
    assert slice_env.last_width_gaps() == {"txnID": (12, 8)}


# ---------------------------------------------------------------------------
# Real DUT basic transaction API
# ---------------------------------------------------------------------------


@pytest.mark.api
@pytest.mark.scenario("S-REQ-HS-ONE")
@pytest.mark.scenario("S-REQ-PASS-FIELDS")
async def test_real_basic_request_accept_response_settle_and_finish(
    slice_env, ut_check
):
    """Minimal legal request: submit, accept, observe, settle and finish."""
    request = make_request()
    expected_req_id = SliceOracle.alloc_req_id(request.addr, 0)
    line = 0x0123_4567_89AB_CDEF_1021_3243_5465_7687_98A9_BACB_DCED_FE0F_55AA_AA55_0FF0_F00F

    async with slice_env:
        await slice_env.reset(wait_sweep=True)
        await slice_env.set_ready("out_tx_req", 0)
        await slice_env.set_ready("in_rx_dat", 1)
        await slice_env.set_ready("in_rx_rsp", 1)

        # Submission alone does not accept or create a response obligation.
        handle = slice_env.submit_request(request)
        assert isinstance(handle, RequestHandle)
        assert handle.request == request
        assert handle.pool_index == 0
        assert handle.predicted_req_id == expected_req_id
        assert slice_env.pending_requests() == (handle,)
        assert slice_env.outstanding_requests() == {}

        acceptance = await slice_env.wait_accept(handle, timeout_seconds=5.0)
        assert acceptance.accepted is True
        assert acceptance.sequence == handle.sequence
        assert acceptance.request == request
        assert acceptance.req_id == expected_req_id
        assert slice_env.pending_requests() == ()
        assert slice_env.outstanding_requests() == {expected_req_id: request}

        # Acceptance is not repeatable for the same handle.
        with pytest.raises(RuntimeError, match="already accepted"):
            await slice_env.wait_accept(handle)

        # An accepted request still owes a response: finish must reject it.
        with pytest.raises(AssertionError, match="unfinished accepted transactions"):
            await slice_env.finish()

        # The request must hold valid and payload while downstream ready is low.
        await ClockCycles(slice_env.clock, 16)
        hold_valid = int(slice_env.output_valid("out_tx_req"))
        hold_first = dict(slice_env.sample_output("out_tx_req"))
        await ClockCycles(slice_env.clock, 4)
        hold_second = dict(slice_env.sample_output("out_tx_req"))
        await slice_env.set_ready("out_tx_req", 1)

        # Observe the real downstream request through the public response API.
        sample = await slice_env.wait_response("down_req", timeout_seconds=5.0)
        assert isinstance(sample, ChannelSample)
        assert sample.channel == "out_tx_req"
        assert set(sample) == set(REQUEST_FIELDS)
        assert sample.spec_widths == SAMPLE_SCHEMAS["out_tx_req"]

        projection = SliceOracle.expected_downstream_request(
            request, req_id=acceptance.req_id
        )
        expected = {
            "addr_low6": projection["addr"] & 0x3F,
            "size": projection["size"],
            "order": projection["order"],
            "txnID": projection["txnID"],
            "mem_attr_zero": 1,
            "opcode": projection["opcode"],
        }
        slice_env.check_downstream_request(expected, sample)
        # The current native package exposes the full request field widths.  A
        # restored bit must be compared, not reported as a width gap.
        assert slice_env.last_width_gaps() == {}
        assert sample.unverified_fields() == {}
        for field in (
            "allowRetry",
            "memAttr_allocate",
            "snpAttr",
            "expCompAck",
        ):
            assert sample.widths[field] == sample.spec_widths[field] == 1

        await slice_env.drive_downstream_dat(
            srcID=request.tgtID,
            txnID=acceptance.req_id,
            opcode=0x4,
            resp=0,
            dataID=0,
            data=line & ((1 << 256) - 1),
        )
        await slice_env.drive_downstream_dat(
            srcID=request.tgtID,
            txnID=acceptance.req_id,
            opcode=0x4,
            resp=0,
            dataID=2,
            data=(line >> 256) & ((1 << 256) - 1),
        )
        await slice_env.drive_downstream_rsp(
            srcID=request.tgtID,
            txnID=acceptance.req_id,
            opcode=0x5,
            dbID=acceptance.req_id,
        )
        await ClockCycles(slice_env.clock, 32)
        upstream_beats = []
        upstream_samples = []
        for expected_id in (0, 2):
            beat = await slice_env.receive_dat(timeout_seconds=5.0)
            upstream_samples.append(beat)
            upstream_beats.append((beat["dataID"], beat["data"]))
            assert beat["dataID"] == expected_id
        await slice_env.drive_upstream_rsp(
            srcID=request.srcID,
            txnID=acceptance.req_id,
            opcode=0x2,
            dbID=acceptance.req_id,
        )

        # Settlement is explicit and one-shot.
        settled = slice_env.settle_request(acceptance.req_id)
        assert settled == request
        assert slice_env.outstanding_requests() == {}
        with pytest.raises(KeyError, match="no outstanding response obligation"):
            slice_env.settle_request(acceptance.req_id)

        outstanding_after_settle = len(slice_env.outstanding_requests())
        await slice_env.finish()
        residual_valids = slice_env.sample_output_valids()

    expected_upstream_identity = (
        request.srcID,
        request.tgtID,
        request.txnID,
    )
    comparisons = [
        (
            "M-REQ-HS-ONE",
            {
                "accepted": 1,
                "accepted_req_id": expected_req_id,
                "downstream_txn_id": expected_req_id,
                "upstream_data": [
                    (0, line & ((1 << 256) - 1)),
                    (2, (line >> 256) & ((1 << 256) - 1)),
                ],
                "outstanding": 0,
                "orphan_valids_zero": 1,
            },
            {
                "accepted": int(acceptance.accepted),
                "accepted_req_id": acceptance.req_id,
                "downstream_txn_id": sample["txnID"],
                "upstream_data": upstream_beats,
                "outstanding": outstanding_after_settle,
                "orphan_valids_zero": int(
                    all(value == 0 for value in residual_valids.values())
                ),
            },
        ),
        (
            "M-REQ-PASS-HOLD",
            {
                "valid_started": 1,
                "payload_stable": 1,
                "txnID": expected_req_id,
                "opcode": expected["opcode"],
                "addr": projection["addr"],
                "size": 6,
                "order": 0,
            },
            {
                "valid_started": hold_valid,
                "payload_stable": int(hold_first == hold_second),
                "txnID": hold_first["txnID"],
                "opcode": hold_first["opcode"],
                "addr": hold_first["addr"],
                "size": hold_first["size"],
                "order": hold_first["order"],
            },
        ),
        (
            "M-REQ-PASS-UP-IDENTITY",
            {
                "upstream_data_identities": [
                    expected_upstream_identity,
                    expected_upstream_identity,
                ],
            },
            {
                "upstream_data_identities": [
                    (
                        beat_sample["tgtID"],
                        beat_sample["srcID"],
                        beat_sample["txnID"],
                    )
                    for beat_sample in upstream_samples
                ],
            },
        ),
    ]
    first_failure = None
    for matrix_id, comparison_expected, comparison_actual in comparisons:
        try:
            ut_check(
                matrix_id,
                expected=comparison_expected,
                actual=comparison_actual,
            )
        except ScoreboardMismatch as error:
            if first_failure is None:
                first_failure = error
    if first_failure is not None:
        raise first_failure


@pytest.mark.envcheck
async def test_basic_api_rejects_invalid_inputs_and_state_before_driving(slice_env):
    """Invalid payloads, ready levels and calls fail at the transaction boundary."""
    async with slice_env:
        # A valid request before reset is rejected on state, not accepted.
        with pytest.raises(RuntimeError, match="reset\\(\\) must be called before"):
            slice_env.submit_request(make_request())

        await slice_env.reset()
        await slice_env.set_ready("out_tx_req", 1)

        bad = make_request().as_dict()
        bad["addr"] = 1 << 48
        with pytest.raises(ValueError, match="does not fit 48 bits"):
            slice_env.submit_request(bad)

        bad = make_request().as_dict()
        bad.pop("addr")
        with pytest.raises(ValueError, match="missing=\\['addr'\\]"):
            slice_env.submit_request(bad)

        bad = make_request().as_dict()
        bad["bogus"] = 1
        with pytest.raises(ValueError, match="extra=\\['bogus'\\]"):
            slice_env.submit_request(bad)

        bad = make_request().as_dict()
        bad["tgtID"] = True
        with pytest.raises(TypeError, match="tgtID must be an int"):
            slice_env.submit_request(bad)

        bad = make_request().as_dict()
        bad["opcode"] = 0x3F
        with pytest.raises(ValueError, match="unclassified"):
            slice_env.submit_request(bad)

        # No invalid submission reached the driver.
        assert slice_env.pending_requests() == ()
        assert slice_env.outstanding_requests() == {}

        with pytest.raises(ValueError, match="ready value must be 0 or 1"):
            await slice_env.set_ready("out_tx_req", 2)
        with pytest.raises(ValueError, match="ready value must be 0 or 1"):
            await slice_env.set_ready("out_tx_req", True)
        with pytest.raises(KeyError, match="has no ready input"):
            await slice_env.set_ready("in_tx_req", 1)

        with pytest.raises(TypeError, match="RequestHandle"):
            await slice_env.wait_accept("not-a-handle")
        with pytest.raises(KeyError, match="no outstanding response obligation"):
            slice_env.settle_request(0x999)
        with pytest.raises(KeyError, match="unknown response channel"):
            await slice_env.wait_response("nope")
        with pytest.raises(ValueError, match="timeout_seconds"):
            await slice_env.wait_response("rsp", timeout_seconds=0)

        with pytest.raises(KeyError, match="not a no-ready input channel"):
            await slice_env.pulse("in_tx_req", make_request().as_dict())
        with pytest.raises(ValueError, match="fields mismatch"):
            await slice_env.pulse("in_tx_rsp", {"srcID": 1})

        await slice_env.finish()


@pytest.mark.envcheck
async def test_pending_request_rejected_by_finish_and_bounded_wait(slice_env):
    """Unaccepted submissions block finish; reset cancels; waits stay bounded."""
    async with slice_env:
        await slice_env.reset()
        await slice_env.set_ready("out_tx_req", 1)

        handle = slice_env.submit_request(make_request())
        assert slice_env.pending_requests() == (handle,)
        assert slice_env.outstanding_requests() == {}
        with pytest.raises(AssertionError, match="unaccepted pending requests"):
            await slice_env.finish()

        # reset() is the explicit cancellation path for pending drives.
        await slice_env.reset()
        assert slice_env.pending_requests() == ()
        assert slice_env.outstanding_requests() == {}

        # A bounded wait on an idle DUT times out instead of extending forever
        # and leaves the monitor usable.
        with pytest.raises(TimeoutError):
            await slice_env.wait_response("snp", timeout_seconds=0.1)

        await slice_env.finish()

        # The live sideband sample records the actual trimmed port widths while
        # the expectation keeps the 1-bit spec width (OBS-06/OBS-07).
        sideband = slice_env.sample_sideband()
        assert isinstance(sideband, ChannelSample)
        assert sideband.channel == "sideband"
        assert sideband.spec_widths == {"l3Miss": 1, "snpMask_0": 1}
        assert sideband.widths == {"l3Miss": 1, "snpMask_0": 1}
        assert sideband.width_gaps() == {}
        slice_env.check_sideband(
            {"l3Miss": 0, "snpMask_0": 0},
            record_matrix=False,
        )
        assert slice_env.last_width_gaps() == {}
