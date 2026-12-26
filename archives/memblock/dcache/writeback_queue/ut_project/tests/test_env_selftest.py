"""Environment positive and single-error self-checks.

These tests verify the observation/compare/completion chain itself: a legal
real-DUT transaction through the environment driver/monitor/checker and a
legal synthetic snapshot sequence, plus single-error controls that must be
detected at their named contract checkpoint.  They are marked selftest and
envcheck and do not count as DUT functional scenario coverage.
"""

import pytest

from env.bundle import (
    ClaimConflictError,
    DirectionMismatchError,
    DuplicateDriveError,
    DuplicatePortError,
    MissingPortError,
    PORT_SPECS,
    UnexpectedPortError,
    WidthMismatchError,
    bind_writeback_queue_bundle,
    validate_dut_ports,
)
from env.checker import (
    ChannelMismatchError,
    DuplicateResponseError,
    FieldMismatchError,
    GrantReadyMismatchError,
    IncompleteObligationError,
    UnexpectedResponseError,
    WritebackQueueChecker,
    ZeroAcceptanceError,
)
from env.monitor import (
    CycleSnapshot,
    GrantSnapshot,
    MissCheckSnapshot,
    ReleaseSnapshot,
)
from transactions import (
    FIRST_SOURCE_ID,
    WritebackRequest,
    TransactionFieldError,
    expected_release_fields,
    expected_release_stream,
    minimal_legal_probe_request,
    minimal_legal_release_data_request,
    requires_grant_ack,
    validate_payload,
)

pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


def _release(**overrides):
    fields = dict(
        valid=0,
        ready=0,
        opcode=0,
        param=0,
        size=0,
        source=0,
        address=0,
        data=0,
        corrupt=0,
    )
    fields.update(overrides)
    return ReleaseSnapshot(**fields)


def _grant(**overrides):
    fields = dict(valid=0, ready=0, source=0)
    fields.update(overrides)
    return GrantSnapshot(**fields)


def _snapshot(
    index,
    *,
    req_ready=0,
    req_valid=0,
    req=None,
    release=None,
    grant=None,
    blocked=(0, 0, 0, 0),
    miss_valid=(0, 0, 0, 0),
    miss_bits=(0, 0, 0, 0),
    perf=(0, 0, 0, 0, 0),
    reset=0,
):
    payload = req.to_payload() if req is not None and req_valid else {
        "param": 0,
        "voluntary": 0,
        "hasData": 0,
        "corrupt": 0,
        "addr": 0,
        "data": 0,
    }
    release_pair = tuple(release) if release is not None else (_release(), _release())
    grant_pair = tuple(grant) if grant is not None else (_grant(), _grant())
    return CycleSnapshot(
        index=index,
        reset=reset,
        clock=0,
        req_ready=req_ready,
        req_valid=req_valid,
        req_param=payload["param"],
        req_voluntary=payload["voluntary"],
        req_hasData=payload["hasData"],
        req_corrupt=payload["corrupt"],
        req_addr=payload["addr"],
        req_data=payload["data"],
        release=release_pair,
        grant=grant_pair,
        miss=MissCheckSnapshot(
            valid=tuple(miss_valid), bits=tuple(miss_bits), blocked=tuple(blocked)
        ),
        perf=tuple(perf),
    )


def _accept_snapshot(index, request):
    return _snapshot(index, req_ready=1, req_valid=1, req=request)


def _expected_release_fields(request, source, beat_index):
    return dict(
        valid=1,
        ready=1,
        **expected_release_fields(request, source, beat_index),
    )


def _release_snapshot(index, request, source, beat_index, *, channel=None, **overrides):
    if channel is None:
        channel = request.channel
    fields = _expected_release_fields(request, source, beat_index)
    fields.update(overrides)
    release_pair = [_release(), _release()]
    release_pair[channel] = _release(**fields)
    return _snapshot(index, release=release_pair)


# ----------------------------------------------------------------------
# Legal controls (real DUT path + synthetic same-checker path)
# ----------------------------------------------------------------------
async def test_env_real_legal_controls(env):
    """Legal real-DUT path: multi-beat channel-1 probe and D-ack release."""

    await env.reset()
    low = (1 << 255) | 0x1234
    high = (1 << 254) | 0xABCD
    request1 = WritebackRequest(
        param=7,
        voluntary=0,
        hasData=1,
        corrupt=1,
        addr=(1 << 6) | 0x1234,
        data=(high << 256) | low,
    )
    issued = await env.issue(request1)
    assert issued is request1
    assert env.pending_issued is request1
    assert env.checker.accepted_count == 0
    accepted = await env.accept(timeout_cycles=20)
    assert accepted.req_fire
    assert env.pending_issued is None
    assert env.checker.accepted_count == 1
    await env.set_release_ready(1, 1)
    beat0 = await env.next_release_response(timeout_cycles=20)
    beat1 = await env.next_release_response(timeout_cycles=20)
    assert beat0.channel == 1 and beat1.channel == 1
    assert beat0.source == FIRST_SOURCE_ID and beat1.source == FIRST_SOURCE_ID
    assert beat0.data == low and beat1.data == high
    assert beat0.final_beat is False and beat1.final_beat is True
    await env.finish(timeout_cycles=20, observe_cycles=2)
    assert env.checker.accepted_count == 1
    assert env.checker.completed_count == 1
    assert env.checker.release_beats == 2
    assert env.checker.grant_acks == 0

    request2 = WritebackRequest(
        param=5, voluntary=1, hasData=0, corrupt=0, addr=0x4000, data=0
    )
    await env.issue(request2)
    assert env.checker.accepted_count == 1
    await env.accept(timeout_cycles=20)
    assert env.checker.accepted_count == 2
    await env.set_release_ready(0, 1)
    response = await env.next_release_response(timeout_cycles=20)
    assert response.source == FIRST_SOURCE_ID
    assert response.final_beat is True
    assert response.data == 0
    await env.wait_for_ack_waiter(source=FIRST_SOURCE_ID, timeout_cycles=10)
    await env.send_grant(0, 0x11)
    ack = await env.next_grant_ack(timeout_cycles=2)
    assert ack.channel == 0 and ack.source == FIRST_SOURCE_ID
    await env.finish(timeout_cycles=20, observe_cycles=2)
    assert env.checker.accepted_count == 2
    assert env.checker.completed_count == 2
    assert env.checker.release_beats == 3
    assert env.checker.grant_acks == 1
    assert env.checker.outstanding_sources == ()


def test_checker_legal_synthetic_control():
    request = WritebackRequest(
        param=6,
        voluntary=0,
        hasData=1,
        corrupt=1,
        addr=0x80,
        data=((1 << 255) | 0xBEEF) << 256 | ((1 << 254) | 0xCAFE),
    )
    checker = WritebackQueueChecker()
    checker.record_offered(request)
    checker.observe(_accept_snapshot(1, request))
    assert checker.accepted_count == 1
    assert checker.outstanding_sources == (0x11,)
    checker.observe(_release_snapshot(2, request, 0x11, 0))
    assert checker.release_beats == 1
    assert checker.outstanding_sources == (0x11,)
    checker.observe(_release_snapshot(3, request, 0x11, 1))
    assert checker.completed_count == 1
    assert checker.outstanding_sources == ()
    checker.observe(_snapshot(4))
    checker.finish()
    assert checker.release_scoreboard.status.passed == 2


# ----------------------------------------------------------------------
# Single-error controls: one injected fault must fail at its checkpoint.
# ----------------------------------------------------------------------
def test_checker_rejects_wrong_field_at_release_fire():
    request = WritebackRequest(
        param=3, voluntary=0, hasData=0, corrupt=0, addr=0x80, data=0
    )
    checker = WritebackQueueChecker()
    checker.record_offered(request)
    checker.observe(_accept_snapshot(1, request))
    bad = _release_snapshot(2, request, 0x11, 0, param=request.param + 1)
    with pytest.raises(FieldMismatchError) as excinfo:
        checker.observe(bad)
    assert "release.fire" in str(excinfo.value)
    assert "param" in str(excinfo.value)


def test_checker_rejects_wrong_identity_at_release_fire():
    request = WritebackRequest(
        param=1, voluntary=0, hasData=0, corrupt=0, addr=0x80, data=0
    )
    checker = WritebackQueueChecker()
    checker.record_offered(request)
    checker.observe(_accept_snapshot(1, request))
    bad = _release_snapshot(2, request, 0x12, 0)
    with pytest.raises(UnexpectedResponseError) as excinfo:
        checker.observe(bad)
    assert "release.fire" in str(excinfo.value)


def test_checker_rejects_wrong_channel_at_release_fire():
    request = WritebackRequest(
        param=1, voluntary=0, hasData=0, corrupt=0, addr=0x80, data=0
    )
    checker = WritebackQueueChecker()
    checker.record_offered(request)
    checker.observe(_accept_snapshot(1, request))
    bad = _release_snapshot(2, request, 0x11, 0, channel=1)
    with pytest.raises(ChannelMismatchError) as excinfo:
        checker.observe(bad)
    assert "release.fire" in str(excinfo.value)


def test_checker_rejects_duplicate_response_at_release_fire():
    request = WritebackRequest(
        param=2, voluntary=1, hasData=0, corrupt=0, addr=0x80, data=0
    )
    checker = WritebackQueueChecker()
    checker.record_offered(request)
    checker.observe(_accept_snapshot(1, request))
    good = _release_snapshot(2, request, 0x11, 0)
    checker.observe(good)
    assert checker.outstanding_sources == (0x11,)
    duplicate = _release_snapshot(3, request, 0x11, 0)
    with pytest.raises(DuplicateResponseError) as excinfo:
        checker.observe(duplicate)
    assert "release.fire" in str(excinfo.value)


def test_checker_rejects_dropped_response_at_finish():
    request = WritebackRequest(
        param=4, voluntary=0, hasData=0, corrupt=0, addr=0x80, data=0
    )
    checker = WritebackQueueChecker()
    checker.record_offered(request)
    checker.observe(_accept_snapshot(1, request))
    with pytest.raises(IncompleteObligationError) as excinfo:
        checker.finish()
    assert "finish" in str(excinfo.value)
    assert "0x11" in str(excinfo.value)


def test_checker_rejects_zero_acceptance_at_finish():
    request = WritebackRequest(
        param=4, voluntary=0, hasData=0, corrupt=0, addr=0x80, data=0
    )
    checker = WritebackQueueChecker()
    checker.record_offered(request)
    with pytest.raises(ZeroAcceptanceError) as excinfo:
        checker.finish()
    assert "finish" in str(excinfo.value)
    assert "never accepted" in str(excinfo.value)


def test_checker_rejects_accepted_not_completed_at_finish():
    request = WritebackRequest(
        param=4,
        voluntary=0,
        hasData=1,
        corrupt=0,
        addr=0x80,
        data=(1 << 300) | 0x55,
    )
    checker = WritebackQueueChecker()
    checker.record_offered(request)
    checker.observe(_accept_snapshot(1, request))
    checker.observe(_release_snapshot(2, request, 0x11, 0))
    with pytest.raises(IncompleteObligationError) as excinfo:
        checker.finish()
    assert "finish" in str(excinfo.value)
    assert "c_beats_1_of_2" in str(excinfo.value)


def test_checker_rejects_early_or_wrong_grant_ready():
    request = WritebackRequest(
        param=2, voluntary=1, hasData=0, corrupt=0, addr=0x80, data=0
    )
    checker = WritebackQueueChecker()
    checker.record_offered(request)
    checker.observe(_accept_snapshot(1, request))
    # Early ack before C completion: DUT grant_ready must be 0.
    early = _snapshot(
        2,
        grant=(_grant(valid=1, ready=1, source=0x11), _grant()),
    )
    with pytest.raises(GrantReadyMismatchError) as excinfo:
        checker.observe(early)
    assert "grant.ready" in str(excinfo.value)

    checker = WritebackQueueChecker()
    checker.record_offered(request)
    checker.observe(_accept_snapshot(1, request))
    checker.observe(_release_snapshot(2, request, 0x11, 0))
    assert any(entry.waiting_ack for entry in checker.outstanding)
    wrong_source = _snapshot(
        3,
        grant=(_grant(valid=1, ready=1, source=0x12), _grant()),
    )
    with pytest.raises(GrantReadyMismatchError) as excinfo:
        checker.observe(wrong_source)
    assert "grant.ready" in str(excinfo.value)


# ----------------------------------------------------------------------
# Boundary controls for payload and Bundle ownership contracts
# ----------------------------------------------------------------------
def test_minimal_legal_transactions_have_independent_expected():
    probe = minimal_legal_probe_request()
    probe_stream = expected_release_stream(probe, FIRST_SOURCE_ID)
    assert len(probe_stream) == 1
    assert probe_stream[0] == {
        "opcode": 4,
        "param": 0,
        "size": 6,
        "source": FIRST_SOURCE_ID,
        "address": 0x1000,
        "data": 0,
        "corrupt": 0,
    }
    assert probe.channel == 0
    assert requires_grant_ack(probe) is False

    release = minimal_legal_release_data_request()
    release_stream = expected_release_stream(release, FIRST_SOURCE_ID)
    assert len(release_stream) == 2
    assert [beat["opcode"] for beat in release_stream] == [7, 7]
    assert [beat["size"] for beat in release_stream] == [6, 6]
    assert [beat["param"] for beat in release_stream] == [7, 7]
    assert [beat["address"] for beat in release_stream] == [0x0040, 0x0040]
    assert [beat["corrupt"] for beat in release_stream] == [1, 1]
    assert release_stream[0]["data"] == release.data & ((1 << 256) - 1)
    assert release_stream[1]["data"] == release.data >> 256
    assert release.channel == 1
    assert requires_grant_ack(release) is True


def test_payload_validation_rejects_missing_and_extra_fields():
    with pytest.raises(TransactionFieldError) as missing:
        validate_payload({"param": 0, "voluntary": 0, "hasData": 0})
    assert "missing field" in str(missing.value)
    with pytest.raises(TransactionFieldError) as extra:
        validate_payload(
            {
                "param": 0,
                "voluntary": 0,
                "hasData": 0,
                "corrupt": 0,
                "addr": 0,
                "data": 0,
                "unexpected": 1,
            }
        )
    assert "unknown field" in str(extra.value)
    with pytest.raises(TransactionFieldError):
        WritebackRequest(
            param=9, voluntary=0, hasData=0, corrupt=0, addr=0, data=0
        )


class _FakeLeaf:
    def __init__(self, width, direction):
        self._width = width
        self._out = direction == "out"

    def W(self):
        return 0 if self._width == 1 else self._width

    def IsOutIO(self):
        return self._out

    def IsInIO(self):
        return not self._out


class _FakeDut:
    pass


def _make_fake_dut():
    dut = _FakeDut()
    for spec in PORT_SPECS.values():
        setattr(dut, spec.name, _FakeLeaf(spec.width, spec.direction))
    return dut


def test_bundle_contract_rejects_missing_extra_width_direction_duplicate():
    dut = _make_fake_dut()
    bundle = bind_writeback_queue_bundle(dut)
    assert len(bundle.raw_ports()) == len(PORT_SPECS)

    missing = _make_fake_dut()
    delattr(missing, "clock")
    with pytest.raises(MissingPortError) as excinfo:
        validate_dut_ports(missing)
    assert "clock" in str(excinfo.value)

    extra = _make_fake_dut()
    extra.unexpected_export = _FakeLeaf(1, "in")
    with pytest.raises(UnexpectedPortError) as excinfo:
        validate_dut_ports(extra)
    assert "unexpected_export" in str(excinfo.value)

    wrong_width = _make_fake_dut()
    wrong_width.io_req_bits_addr = _FakeLeaf(47, "in")
    with pytest.raises(WidthMismatchError) as excinfo:
        validate_dut_ports(wrong_width)
    assert "io_req_bits_addr" in str(excinfo.value)

    wrong_direction = _make_fake_dut()
    wrong_direction.io_req_ready = _FakeLeaf(1, "in")
    with pytest.raises(DirectionMismatchError) as excinfo:
        validate_dut_ports(wrong_direction)
    assert "io_req_ready" in str(excinfo.value)

    duplicate = _make_fake_dut()
    duplicate.reset = duplicate.clock
    with pytest.raises(DuplicatePortError) as excinfo:
        validate_dut_ports(duplicate)
    assert "reset" in str(excinfo.value)


def test_bundle_ownership_rejects_claim_conflict_and_duplicate_drive():
    dut = _make_fake_dut()
    bundle = bind_writeback_queue_bundle(dut, claim=False)
    ownership = bundle.ownership
    token1 = object()
    token2 = object()
    ownership.claim_drive("req_upstream", ["io_req_valid"], token=token1)
    with pytest.raises(DuplicateDriveError):
        ownership.claim_drive("req_upstream", ["io_req_valid"], token=token2)
    with pytest.raises(ClaimConflictError):
        ownership.claim_drive("channel_1", ["io_req_valid"], token=token1)
    with pytest.raises(DirectionMismatchError):
        ownership.claim_drive("req_upstream", ["io_req_ready"], token=token1)
    with pytest.raises(DirectionMismatchError):
        ownership.claim_observe("req_upstream", ["io_req_valid"], token=token1)
