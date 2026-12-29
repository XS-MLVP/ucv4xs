"""Focused self-checks for the independent Slice reference model."""

from __future__ import annotations

import pytest
from toffee import ScoreboardMismatch

from suites.cache.l2.testbenches.slice0.env import (
    CHANNEL_SPECS,
    ORACLE_BASIS,
    AcceptedTransaction,
    DResponse,
    SampledResponse,
    TemporalOrderError,
    UnexpectedResponseError,
    expectation_from_accepted,
    minimal_a_request,
)


def _status_is_empty(status) -> bool:
    return all(
        value == 0
        for value in (
            status.offered,
            status.accepted,
            status.completed,
            status.cancelled,
            status.outstanding,
            status.unaccepted,
            status.responses,
            status.probes,
            status.unmatched_ack,
            status.rx_events,
        )
    )


def _fifo_ignore_source_rule(model, response) -> tuple[str, int] | None:
    """Deliberately wrong nearby rule: consume the oldest item, ignoring source."""
    oldest = next(iter(model.outstanding.values()), None)
    return None if oldest is None else (oldest.uid, response.source)


class _FakeLogic:
    def __init__(self, value: int, width: int, *, unknown: bool = False) -> None:
        self._value = value
        self.width = width
        self._unknown = unknown

    def as_int(self) -> int:
        if self._unknown:
            raise ValueError("unknown logic value")
        return self._value


def _d_snapshot(
    *,
    source: int = 0x2A,
    open_values: dict[str, int] | None = None,
    width_override: dict[str, int] | None = None,
    unknown_source: bool = False,
) -> dict[str, _FakeLogic]:
    values = {name: 0 for name in CHANNEL_SPECS["d_output"]}
    values["valid"] = 1
    values["bits_source"] = source
    values.update(open_values or {})
    overrides = width_override or {}
    return {
        name: _FakeLogic(
            value,
            overrides.get(name, CHANNEL_SPECS["d_output"][name].width),
            unknown=unknown_source and name == "bits_source",
        )
        for name, value in values.items()
    }


def _sampled_d(
    *,
    uid: str = "model-known-a",
    source: int = 0x2A,
    open_values: dict[str, int] | None = None,
    width_override: dict[str, int] | None = None,
) -> SampledResponse:
    return SampledResponse.from_snapshot(
        uid=uid,
        channel="a",
        response_channel="d_output",
        completion_tick=8,
        snapshot=_d_snapshot(
            source=source,
            open_values=open_values,
            width_override=width_override,
        ),
    )


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_reference_model_fixture_starts_clean_and_clears_test_state(slice0_reference_model):
    """The root fixture exposes an empty oracle and deterministic reset primitive."""
    assert _status_is_empty(slice0_reference_model.status())
    uid = slice0_reference_model.offer(
        "a",
        minimal_a_request(uid="fixture-state", source=0x11),
        tick=1,
    )
    slice0_reference_model.accept_next("a", 2)
    assert slice0_reference_model.status().outstanding == 1
    slice0_reference_model.clear()
    assert _status_is_empty(slice0_reference_model.status())
    assert uid not in slice0_reference_model.offered
    slice0_reference_model.clear()  # teardown-safe and idempotent


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_reference_model_d_identity_oracle_accepts_known_sample_and_rejects_wrong_rule(
    slice0_reference_model,
):
    """A known accepted source passes while an ignore-source rule is distinguishable."""
    assert ORACLE_BASIS.basis == "inferred"
    assert "accepted-input history" in ORACLE_BASIS.source
    assert "no external protocol" in ORACLE_BASIS.source
    assert "clock-edge index" in ORACLE_BASIS.units
    assert "opcode" in ORACLE_BASIS.open_semantics[0]

    model = slice0_reference_model
    assert _status_is_empty(model.status())
    request = minimal_a_request(uid="model-known-a", source=0x2A, address=0x40)
    uid = model.offer("a", request, tick=2)
    accepted_record = model.accept_next("a", 3)
    accepted = AcceptedTransaction(
        uid=uid,
        channel="a",
        record=accepted_record,
        drive_tick=3,
    )
    expectation = expectation_from_accepted(accepted)
    assert expectation.check_id == "M-API-D-IDENTITY"
    assert dict(expectation.expected_values) == {"valid": 1, "bits_source": 0x2A}
    assert dict(expectation.spec_widths) == {
        name: spec.width for name, spec in CHANNEL_SPECS["d_output"].items()
    }

    open_values = {
        "bits_opcode": 0xA,
        "bits_param": 3,
        "bits_sink": 0xF,
        "bits_denied": 1,
        "bits_corrupt": 1,
        "bits_data": (1 << 256) - 1,
    }
    expectation.verify(_sampled_d(open_values=open_values))

    wrong_source_response = DResponse(
        tick=8,
        source=0x2B,
        sink=0xF,
        opcode=0xA,
        param=3,
        denied=1,
        corrupt=1,
    )
    wrong_source = _sampled_d(source=0x2B, open_values=open_values)
    with pytest.raises(ScoreboardMismatch, match="M-API-D-IDENTITY"):
        expectation.verify(wrong_source)

    # A nearby FIFO implementation that ignores source would wrongly select uid.
    assert _fifo_ignore_source_rule(model, wrong_source_response) == (uid, 0x2B)
    with pytest.raises(UnexpectedResponseError, match="M-ENV-D source 43"):
        model.observe_d(wrong_source_response)
    assert model.status().outstanding == 1

    completed = model.observe_d(
        DResponse(
            tick=8,
            source=0x2A,
            sink=0xF,
            opcode=0xA,
            param=3,
            denied=1,
            corrupt=1,
        )
    )
    assert completed.completed_tick == 8
    model.observe_rx("rxdat", 9)
    model.observe_rx("rxdat", 10)
    status = model.require_closed()
    assert status.offered == 1
    assert status.accepted == 1
    assert status.completed == 1
    assert status.outstanding == 0
    assert status.responses == 1
    assert status.rx_events == 2


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_reference_model_enforces_causal_time_and_exactly_once_completion(
    slice0_reference_model,
):
    """Backward-time and duplicate completions fail without consuming the obligation."""
    model = slice0_reference_model
    assert _status_is_empty(model.status())
    uid = model.offer(
        "a",
        minimal_a_request(uid="model-time", source=0x31),
        tick=5,
    )
    with pytest.raises(TemporalOrderError, match="M-ENV-TEMPORAL"):
        model.accept_next("a", 4)
    assert model.status().unaccepted == 1
    assert model.status().accepted == 0

    model.accept_next("a", 5)
    with pytest.raises(TemporalOrderError, match="M-ENV-TEMPORAL"):
        model.observe_d(DResponse(4, 0x31, 0, 0, 0, 0, 0))
    assert model.status().outstanding == 1

    model.observe_d(DResponse(5, 0x31, 0, 0, 0, 0, 0))
    with pytest.raises(UnexpectedResponseError, match="M-ENV-D"):
        model.observe_d(DResponse(6, 0x31, 0, 0, 0, 0, 0))
    status = model.require_closed()
    assert model.completion_order == (uid,)
    assert status.completed == 1
    assert status.outstanding == 0


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_reference_model_keeps_open_values_free_but_rejects_width_and_unknown(
    slice0_reference_model,
):
    """OPEN payload semantics are not over-constrained; observable widths still are."""
    model = slice0_reference_model
    assert _status_is_empty(model.status())
    uid = model.offer("a", minimal_a_request(uid="model-width", source=0x2A), tick=0)
    accepted_record = model.accept_next("a", 1)
    accepted = AcceptedTransaction(uid, "a", accepted_record, 1)
    expectation = expectation_from_accepted(accepted)

    open_variant = _sampled_d(
        uid=uid,
        open_values={
            "bits_opcode": 0,
            "bits_param": 0,
            "bits_sink": 0xFE,
            "bits_denied": 1,
            "bits_corrupt": 1,
            "bits_data": 0x0123456789ABCDEF,
        },
    )
    expectation.verify(open_variant)
    assert not open_variant.width_violations

    truncated = _sampled_d(uid=uid, width_override={"bits_data": 128})
    assert truncated.width_violations == {"bits_data": (128, 256)}
    with pytest.raises(ScoreboardMismatch, match="M-API-D-IDENTITY"):
        expectation.verify(truncated)

    unknown = SampledResponse.from_snapshot(
        uid=uid,
        channel="a",
        response_channel="d_output",
        completion_tick=2,
        snapshot=_d_snapshot(unknown_source=True),
    )
    assert "bits_source" in unknown.unknown_fields
    with pytest.raises(ScoreboardMismatch, match="M-API-D-IDENTITY"):
        expectation.verify(unknown)


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_reference_model_cancels_unaccepted_offer_without_fabricating_completion(
    slice0_reference_model,
):
    """Cancellation closes an unaccepted emission but never invents a D response."""
    model = slice0_reference_model
    assert _status_is_empty(model.status())
    uid = model.offer("a", minimal_a_request(uid="model-cancel", source=0x42), tick=1)
    assert not model.status().closed
    model.cancel_offer(uid)
    status = model.require_closed()
    assert status.offered == 1
    assert status.cancelled == 1
    assert status.accepted == 0
    assert status.completed == 0
    with pytest.raises(UnexpectedResponseError, match="M-ENV-D"):
        model.observe_d(DResponse(2, 0x42, 0, 0, 0, 0, 0))
