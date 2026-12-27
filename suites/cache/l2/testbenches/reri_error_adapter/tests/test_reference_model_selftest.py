"""Positive and single-fault controls for the independent reference model."""

from __future__ import annotations

import pytest
from toffee.scoreboard import ScoreboardMismatch

from suites.cache.l2.testbenches.reri_error_adapter.checker import (
    ModelPropertyError,
    ReriErrorAdapterModelChecker,
    ReriErrorAdapterModelOracle,
)
from suites.cache.l2.testbenches.reri_error_adapter.model import (
    AddressKind,
    BASELINE_COMMIT,
    BASELINE_LABEL,
    CONFIG_NAME,
    CONTROL_CECE,
    CONTROL_CES_SHIFT,
    CONTROL_ELSE,
    CONTROL_SINV,
    CONTROL_SRDP,
    CONTROL_UEDS_SHIFT,
    CONTROL_UECS_SHIFT,
    DUT_NAME,
    MODEL_CLAIMS,
    MODEL_CONTRACT,
    ModelSemanticsOpen,
    ModelState,
    OracleBasis,
    RECORD_BASES,
    RECORD_COUNT,
    ReriErrorAdapterReferenceModel,
    RecordState,
    STATUS_CECO,
    STATUS_CE,
    STATUS_MO,
    STATUS_RDIP,
    STATUS_UEC,
    STATUS_UED,
    STATUS_V,
    TOP_NAME,
    decode_address,
    merge_bytes,
    routed_slot,
    saturating_ce_count,
)
from suites.cache.l2.testbenches.reri_error_adapter.transactions import (
    CycleSnapshot,
    ErrorEvent,
    ErrorInputSnapshot,
    TlRequest,
    TlSnapshot,
)


def _idle_errors() -> tuple[ErrorInputSnapshot, ...]:
    return (
        ErrorInputSnapshot(
            source=0,
            valid=0,
            paddr=0,
            severity=0,
            error_source=0,
        ),
        ErrorInputSnapshot(
            source=1,
            valid=0,
            paddr=0,
            severity=0,
            error_source=0,
        ),
        ErrorInputSnapshot(
            source=2,
            valid=0,
            paddr=0,
            severity=0,
            error_source=None,
        ),
        ErrorInputSnapshot(
            source=3,
            valid=0,
            paddr=0,
            severity=0,
            error_source=0,
        ),
    )


def _snapshot_for(
    prediction,
    events: tuple[ErrorEvent, ...] = (),
    *,
    tl_overrides: dict[str, int] | None = None,
    nmi: int | None = None,
    extern_interrupt: int | None = None,
) -> CycleSnapshot:
    request = prediction.request
    tl_values = {
        "a_ready": prediction.a_ready,
        "a_valid": 0,
        "a_opcode": 0,
        "a_size": 0,
        "a_source": 0,
        "a_address": 0,
        "a_mask": 0,
        "a_data": 0,
        "d_ready": 0,
        "d_valid": prediction.d_valid,
        "d_opcode": prediction.response_opcode or 0,
        "d_size": prediction.response_size or 0,
        "d_source": prediction.response_source or 0,
        "d_data": prediction.response_data or 0,
    }
    if request is not None:
        tl_values.update(
            {
                "a_valid": 1,
                "a_opcode": request.opcode,
                "a_size": request.size,
                "a_source": request.source,
                "a_address": request.address,
                "a_mask": request.mask,
                "a_data": request.data,
                "d_ready": request.d_ready,
            }
        )
    if tl_overrides:
        tl_values.update(tl_overrides)

    errors = list(_idle_errors())
    for event in events:
        errors[event.source] = ErrorInputSnapshot(
            source=event.source,
            valid=1,
            paddr=event.paddr,
            severity=event.severity,
            error_source=event.error_source,
        )
    return CycleSnapshot(
        sequence=0,
        tick=0,
        tl=TlSnapshot(**tl_values),
        errors=tuple(errors),
        nmi=prediction.nmi if nmi is None else nmi,
        extern_interrupt=(
            prediction.extern_interrupt
            if extern_interrupt is None
            else extern_interrupt
        ),
    )


def _state_with_record0(record: RecordState, *, timestamp: int = 0) -> ModelState:
    records = (record,) + tuple(RecordState() for _ in range(RECORD_COUNT - 1))
    return ModelState(timestamp_counter=timestamp, records=records)


def _read_request(*, source: int = 7, address: int = 0, d_ready: int = 1):
    return TlRequest.read(
        address=address,
        source=source,
        size=2,
        d_ready=d_ready,
    )


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_contract_records_configuration_identity_and_basis():
    assert MODEL_CONTRACT.dut == DUT_NAME == "reri_error_adapter"
    assert MODEL_CONTRACT.top == TOP_NAME == "TLRERIErrorAdapter"
    assert MODEL_CONTRACT.configuration == CONFIG_NAME == "DefaultConfig"
    assert MODEL_CONTRACT.baseline == BASELINE_COMMIT
    assert MODEL_CONTRACT.baseline_label == BASELINE_LABEL == "public-9b0eeb0a5"
    assert "byte-mask" in MODEL_CONTRACT.transaction_unit
    assert "eight record slots" in MODEL_CONTRACT.state_granularity
    assert "never read" in MODEL_CONTRACT.observable_scope
    assert MODEL_CONTRACT.claims == MODEL_CLAIMS

    claims = {claim.claim_id: claim for claim in MODEL_CLAIMS}
    assert claims["M-TL-WRITE"].basis is OracleBasis.INDEPENDENT_ARITHMETIC
    assert claims["M-CSR-FIELDS"].basis is OracleBasis.OPEN_CANDIDATE
    assert claims["M-ERR-COUNT"].basis is OracleBasis.INFERRED_REQUIREMENT
    assert claims["M-ERR-ROUTE"].basis is OracleBasis.OPEN_CANDIDATE
    assert claims["M-CSR-MAP"].basis is OracleBasis.OPEN_CANDIDATE
    assert claims["M-NOTIFY"].basis is OracleBasis.OPEN_CANDIDATE
    assert not any(
        claim.basis is OracleBasis.CONFIRMED_SOURCE for claim in claims.values()
    )
    assert "ut_project/docs/spec/design/reri_error_adapter.md" in (
        MODEL_CONTRACT.source_scope
    )
    assert "operator_inputs/reri-9b0/" not in MODEL_CONTRACT.source_scope


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_reference_model_fixture_binds_fresh_checker_without_dut(
    reri_error_adapter_reference_model,
    reri_error_adapter_model_checker,
):
    assert isinstance(reri_error_adapter_reference_model, ReriErrorAdapterReferenceModel)
    assert reri_error_adapter_model_checker.model is reri_error_adapter_reference_model
    assert reri_error_adapter_reference_model.state == reri_error_adapter_reference_model.reset_state()
    assert reri_error_adapter_model_checker.observations == 0

    request = _read_request()
    probe = ReriErrorAdapterReferenceModel()
    prediction = probe.step(request)
    observed = reri_error_adapter_model_checker.observe(_snapshot_for(prediction), request=request)
    assert observed == prediction
    assert reri_error_adapter_model_checker.observations == 1
    assert reri_error_adapter_reference_model.state != reri_error_adapter_reference_model.reset_state()


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_reference_model_fixture_does_not_leak_mutated_state(reri_error_adapter_reference_model):
    assert reri_error_adapter_reference_model.state == reri_error_adapter_reference_model.reset_state()
    reri_error_adapter_reference_model.step(_read_request(source=3, d_ready=1))
    assert reri_error_adapter_reference_model.state != reri_error_adapter_reference_model.reset_state()


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_reference_model_fixture_starts_clean_in_next_case(reri_error_adapter_reference_model):
    assert reri_error_adapter_reference_model.state == reri_error_adapter_reference_model.reset_state()
    assert reri_error_adapter_reference_model.state.timestamp_counter == 0


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_reset_state_and_candidate_address_map(reri_error_adapter_reference_model):
    model = reri_error_adapter_reference_model

    assert model.state == model.reset_state()
    assert model.state.timestamp_counter == 0
    assert len(model.state.records) == RECORD_COUNT == 8
    assert model.read(0x00) == 0x86F
    assert model.read(0x08) == 0x100000000080000
    assert model.read(0x10) == 1

    for base in RECORD_BASES:
        assert model.read(base) == CONTROL_ELSE
        assert model.read(base + 0x08) == 0
        assert model.read(base + 0x10) == 0
        assert model.read(base + 0x18) == 0
        assert model.read(base + 0x20) == 0
        assert model.read(base + 0x28) == 0

    for address in (0x18, 0x20, 0x28, 0x30, 0x38, 0x70, 0x400):
        assert model.read(address) == 0


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_address_decode_marks_open_alias_candidate_without_confirming_it():
    assert decode_address(0x00).kind is AddressKind.HEAD
    assert decode_address(0x08).offset == 8
    assert decode_address(0x10).offset == 16
    assert decode_address(0x18).kind is AddressKind.RESERVED

    for slot, base in enumerate(RECORD_BASES):
        decoded = decode_address(base + 0x28)
        assert decoded.kind is AddressKind.RECORD
        assert decoded.slot == slot
        assert decoded.offset == 0x28
        assert decoded.basis is OracleBasis.OPEN_CANDIDATE

    assert decode_address(0x58).offset == 0x18
    assert decode_address(0x60).offset == 0x20
    assert decode_address(0x70).kind is AddressKind.UNMAPPED
    assert decode_address(0x400).kind is AddressKind.OUTSIDE_WINDOW

    # Candidate high-bit truncation aliases 0x1040 to slot 0 Control.  This is
    # an open observation, not a confirmed legal address rule.
    alias = decode_address(0x1040)
    assert alias.kind is AddressKind.RECORD
    assert alias.slot == 0
    assert alias.offset == 0
    assert alias.basis is OracleBasis.OPEN_CANDIDATE


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_byte_mask_merge_matches_fixed_answers_and_model_write_history():
    old = 0x1122334455667788
    write_data = 0xAABBCCDDEEFF0011
    assert merge_bytes(old, 0x00, write_data) == old
    assert merge_bytes(old, 0xFF, write_data) == write_data
    assert merge_bytes(old, 0x05, write_data) == 0x1122334455FF7711

    model = ReriErrorAdapterReferenceModel()
    full = TlRequest.write(
        address=0x50,
        data=old,
        source=5,
        size=2,
        mask=0xFF,
    )
    first = model.step(full)
    assert first.accepted and first.completed
    assert first.response_data == old
    assert first.state_after.records[0].address_info == old
    assert model.read(0x50) == old

    partial = TlRequest.write(
        address=0x50,
        data=write_data,
        source=6,
        size=1,
        mask=0x05,
    )
    second = model.step(partial)
    assert second.response_data == 0x1122334455FF7711
    assert second.state_after.records[0].address_info == 0x1122334455FF7711
    assert model.read(0x50) == 0x1122334455FF7711
    assert model.read(0x90) == 0


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_control_candidate_mask_retains_srdp_sinv_and_applies_side_effect():
    model = ReriErrorAdapterReferenceModel()
    model.load_state(
        _state_with_record0(
            RecordState(
                control=CONTROL_ELSE,
                status=STATUS_V | STATUS_CE,
            )
        )
    )

    srdp = model.step(
        TlRequest.write(
            address=0x40,
            data=CONTROL_ELSE | CONTROL_SRDP,
            source=1,
            size=2,
            mask=0xFF,
        )
    )
    assert srdp.state_after.records[0].control & CONTROL_SRDP
    assert srdp.state_after.records[0].status & STATUS_RDIP
    assert srdp.state_after.records[0].status & STATUS_V
    assert model.read(0x40) == CONTROL_ELSE | CONTROL_SRDP

    sinv = model.step(
        TlRequest.write(
            address=0x40,
            data=CONTROL_ELSE | CONTROL_SINV,
            source=2,
            size=2,
            mask=0xFF,
        )
    )
    assert sinv.state_after.records[0].control & CONTROL_SINV
    assert not sinv.state_after.records[0].control & CONTROL_SRDP
    assert sinv.state_after.records[0].status & STATUS_RDIP
    assert not sinv.state_after.records[0].status & STATUS_V
    assert model.read(0x40) == CONTROL_ELSE | CONTROL_SINV

    model.load_state(
        _state_with_record0(
            RecordState(
                control=CONTROL_ELSE,
                status=STATUS_V | STATUS_CE,
            )
        )
    )
    both = model.step(
        TlRequest.write(
            address=0x40,
            data=(1 << 64) - 1,
            source=3,
            size=2,
            mask=0xFF,
        )
    )
    assert both.state_after.records[0].control & (
        CONTROL_SINV | CONTROL_SRDP
    ) == (CONTROL_SINV | CONTROL_SRDP)
    assert both.state_after.records[0].status & STATUS_RDIP
    assert not both.state_after.records[0].status & STATUS_V
    assert model.read(0x40) == 0xF003_FFFF_0000_00FF


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_tl_handshake_backpressure_and_response_identity_are_request_derived():
    model = ReriErrorAdapterReferenceModel()
    backpressured = _read_request(source=9, d_ready=0)
    observation = model.step(backpressured)

    assert not observation.accepted
    assert not observation.completed
    assert observation.a_ready == 0
    assert observation.d_valid == 1
    assert observation.response_opcode == 1
    assert observation.response_size == 2
    assert observation.response_source == 9
    assert observation.response_data == 0x86F
    assert observation.expected_response() is not None
    assert observation.state_after.timestamp_counter == 1
    assert observation.state_after.records[0].status == 0

    accepted = TlRequest.read(address=0x00, source=17, size=3, d_ready=1)
    completed = model.step(accepted)
    assert completed.accepted and completed.completed
    assert completed.a_ready == 1
    assert completed.d_valid == 1
    assert completed.response_opcode == 1
    assert completed.response_size == 3
    assert completed.response_source == 17
    assert completed.response_data == 0x86F

    idle = model.step()
    assert not idle.accepted
    assert not idle.completed
    assert idle.d_valid == 0
    assert idle.expected_response() is None


@pytest.mark.selftest
@pytest.mark.modelcheck
@pytest.mark.parametrize(
    ("source", "error_source", "slot"),
    (
        (0, 1, 0),
        (0, 0, 1),
        (1, 1, 2),
        (1, 0, 3),
        (2, None, 4),
        (3, 0, 6),
        (3, 1, 7),
    ),
)
def test_candidate_routing_formula_maps_seven_supported_source_slots(
    source,
    error_source,
    slot,
):
    event = ErrorEvent(
        source=source,
        paddr=0x1234,
        severity=1,
        error_source=error_source,
    )
    assert routed_slot(event) == slot


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_event_filter_requires_nonzero_severity_and_control_enable():
    model = ReriErrorAdapterReferenceModel()
    zero = ErrorEvent(
        source=0,
        paddr=0x1111,
        severity=0,
        error_source=1,
    )
    filtered = model.step(error_events=(zero,))
    assert filtered.routed_slots == ()
    assert model.state.records[0].status == 0
    assert model.read(0x10) == 1

    disable = TlRequest.write(
        address=0x40,
        data=0,
        source=2,
        size=2,
        mask=0xFF,
    )
    model.step(disable)
    ce = ErrorEvent(
        source=0,
        paddr=0x123456789ABC,
        severity=1,
        error_source=1,
    )
    disabled = model.step(error_events=(ce,))
    assert disabled.routed_slots == ((0, 0),)
    assert model.state.records[0].status == 0
    assert model.read(0x10) == 1

    enable = TlRequest.write(
        address=0x40,
        data=CONTROL_ELSE,
        source=3,
        size=2,
        mask=0xFF,
    )
    model.step(enable)
    timestamp_before_event = model.state.timestamp_counter
    recorded = model.step(error_events=(ce,))
    record = recorded.state_after.records[0]
    assert record.valid
    assert record.status & STATUS_CE
    assert record.address_info == ce.paddr
    assert record.timestamp == timestamp_before_event
    assert model.read(0x10) == 0b11


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_severity_history_upgrades_overwrite_and_downgrades_preserve_address():
    model = ReriErrorAdapterReferenceModel()
    ce_a = ErrorEvent(
        source=0,
        paddr=0x111111111111,
        severity=1,
        error_source=1,
    )
    first = model.step(error_events=(ce_a,))
    assert first.state_after.records[0].status & STATUS_CE
    assert first.state_after.records[0].address_info == ce_a.paddr
    assert first.state_after.records[0].timestamp == 0

    model.step()
    ce_b = ErrorEvent(
        source=0,
        paddr=0x222222222222,
        severity=1,
        error_source=1,
    )
    same = model.step(error_events=(ce_b,))
    same_record = same.state_after.records[0]
    assert same_record.status & STATUS_CE
    assert same_record.status & STATUS_MO
    assert same_record.address_info == ce_a.paddr
    assert same_record.timestamp == 0

    ued = ErrorEvent(
        source=0,
        paddr=0x333333333333,
        severity=2,
        error_source=1,
    )
    upgraded = model.step(error_events=(ued,))
    up_record = upgraded.state_after.records[0]
    assert up_record.status & STATUS_UED
    assert up_record.status & STATUS_CE
    assert not (up_record.status & STATUS_MO)
    assert up_record.address_info == ued.paddr
    assert up_record.timestamp == upgraded.state_before.timestamp_counter

    downgrade = ErrorEvent(
        source=0,
        paddr=0x444444444444,
        severity=1,
        error_source=1,
    )
    lowered = model.step(error_events=(downgrade,))
    low_record = lowered.state_after.records[0]
    assert low_record.status & STATUS_UED
    assert low_record.status & STATUS_CE
    assert not (low_record.status & STATUS_MO)
    assert low_record.address_info == ued.paddr
    assert low_record.timestamp == up_record.timestamp

    uec = ErrorEvent(
        source=0,
        paddr=0x555555555555,
        severity=3,
        error_source=1,
    )
    top = model.step(error_events=(uec,))
    top_record = top.state_after.records[0]
    assert top_record.status & STATUS_UEC
    assert top_record.status & STATUS_UED
    assert top_record.status & STATUS_CE
    assert top_record.address_info == uec.paddr

    ignored_status = TlRequest.write(
        address=0x48,
        data=0,
        source=1,
        size=2,
        mask=0xFF,
    )
    ignored_address = TlRequest.write(
        address=0x50,
        data=0xAAAAAAAAAAAAAAAA,
        source=2,
        size=2,
        mask=0xFF,
    )
    model.step(ignored_status)
    model.step(ignored_address)
    assert model.state.records[0].valid
    assert model.state.records[0].address_info == uec.paddr


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_ce_count_saturates_and_rejects_wrong_wrapping_algorithm():
    assert saturating_ce_count(0, True) == (1, False)
    assert saturating_ce_count(0xFFFE, True) == (0xFFFF, False)
    assert saturating_ce_count(0xFFFF, True) == (0xFFFF, True)
    assert saturating_ce_count(0x1234, False) == (0x1234, False)

    record = RecordState(
        control=CONTROL_ELSE | CONTROL_CECE,
        status=STATUS_V | STATUS_CE | (0xFFFE << 48),
    )
    model = ReriErrorAdapterReferenceModel()
    model.load_state(_state_with_record0(record, timestamp=7))
    ce = ErrorEvent(
        source=0,
        paddr=0x123456789ABC,
        severity=1,
        error_source=1,
    )

    first = model.step(error_events=(ce,))
    first_status = first.state_after.records[0].status
    assert (first_status >> 48) & 0xFFFF == 0xFFFF
    assert not (first_status & STATUS_CECO)

    second = model.step(error_events=(ce,))
    second_status = second.state_after.records[0].status
    assert (second_status >> 48) & 0xFFFF == 0xFFFF
    assert second_status & STATUS_CECO

    third = model.step(error_events=(ce,))
    third_status = third.state_after.records[0].status
    assert (third_status >> 48) & 0xFFFF == 0xFFFF
    assert third_status & STATUS_CECO

    assert ReriErrorAdapterModelOracle.check_ce_count_update(
        current_count=0xFFFE,
        current_overflow=0,
        enabled=True,
        observed_count=0xFFFF,
        observed_overflow=0,
    ) == (0xFFFF, 0)
    assert ReriErrorAdapterModelOracle.check_ce_count_update(
        current_count=0xFFFF,
        current_overflow=0,
        enabled=True,
        observed_count=0xFFFF,
        observed_overflow=1,
    ) == (0xFFFF, 1)

    # Deliberately wrong wrapping algorithm: 0xFFFF becomes zero.
    with pytest.raises(ModelPropertyError, match="CE saturation property mismatch"):
        ReriErrorAdapterModelOracle.check_ce_count_update(
            current_count=0xFFFF,
            current_overflow=0,
            enabled=True,
            observed_count=0,
            observed_overflow=1,
        )


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_disabled_ce_count_holds_while_other_status_bits_can_update():
    record = RecordState(
        control=CONTROL_ELSE,
        status=STATUS_V | STATUS_CE | (0x1234 << 48),
    )
    model = ReriErrorAdapterReferenceModel()
    model.load_state(_state_with_record0(record))
    ce = ErrorEvent(
        source=0,
        paddr=0x123456789ABC,
        severity=1,
        error_source=1,
    )

    prediction = model.step(error_events=(ce,))
    status = prediction.state_after.records[0].status
    assert (status >> 48) & 0xFFFF == 0x1234
    assert status & STATUS_CE


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_interrupt_aggregation_is_computed_from_status_and_control_state():
    uec_record = RecordState(
        control=CONTROL_ELSE | (1 << CONTROL_UECS_SHIFT),
        status=STATUS_V | STATUS_UEC,
    )
    model = ReriErrorAdapterReferenceModel()
    model.load_state(_state_with_record0(uec_record))
    uec = model.step()
    assert (uec.nmi, uec.extern_interrupt) == (1, 0)

    ce_record = RecordState(
        control=CONTROL_ELSE | (1 << CONTROL_CES_SHIFT),
        status=STATUS_V | STATUS_CE,
    )
    model.load_state(_state_with_record0(ce_record))
    ce = model.step()
    assert (ce.nmi, ce.extern_interrupt) == (0, 1)

    counted_ce = RecordState(
        control=CONTROL_ELSE | CONTROL_CECE | (1 << CONTROL_CES_SHIFT),
        status=STATUS_V | STATUS_CE,
    )
    model.load_state(_state_with_record0(counted_ce))
    not_yet_overflowed = model.step()
    assert (not_yet_overflowed.nmi, not_yet_overflowed.extern_interrupt) == (0, 0)

    overflowed_ce = RecordState(
        control=CONTROL_ELSE | CONTROL_CECE | (1 << CONTROL_CES_SHIFT),
        status=STATUS_V | STATUS_CE | STATUS_CECO,
    )
    model.load_state(_state_with_record0(overflowed_ce))
    overflowed = model.step()
    assert (overflowed.nmi, overflowed.extern_interrupt) == (0, 1)

    ued_record = RecordState(
        control=CONTROL_ELSE | (1 << CONTROL_UEDS_SHIFT),
        status=STATUS_V | STATUS_UED,
    )
    model.load_state(_state_with_record0(ued_record))
    ued = model.step()
    assert (ued.nmi, ued.extern_interrupt) == (0, 1)

    records = (
        uec_record,
        ce_record,
        *(RecordState() for _ in range(RECORD_COUNT - 2)),
    )
    model.load_state(ModelState(records=records))
    combined = model.step()
    assert (combined.nmi, combined.extern_interrupt) == (1, 1)


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_eid_decrement_and_completion_remain_explicitly_open():
    model = ReriErrorAdapterReferenceModel()
    load = TlRequest.write(
        address=0x40,
        data=(2 << 32) | CONTROL_ELSE,
        source=4,
        size=2,
        mask=0xFF,
    )
    loaded = model.step(load)
    assert loaded.state_after.records[0].eid == 2

    decrement = model.step()
    assert decrement.state_after.records[0].eid == 1
    assert not decrement.state_after.records[0].valid

    completes = model.step()
    final_record = completes.state_after.records[0]
    assert final_record.eid == 0
    assert final_record.valid
    assert final_record.status & STATUS_RDIP
    assert "OPEN-03" in completes.open_topics


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_checker_accepts_request_derived_prediction_and_checks_state_read(
    reri_error_adapter_model_checker,
):
    write = TlRequest.write(
        address=0x50,
        data=0x1122334455667788,
        source=3,
        size=2,
        mask=0xFF,
    )
    probe = ReriErrorAdapterReferenceModel()
    prediction = probe.step(write)
    snapshot = _snapshot_for(prediction)

    observed = reri_error_adapter_model_checker.observe(snapshot, request=write)
    assert observed == prediction
    assert reri_error_adapter_model_checker.observations == 1
    assert reri_error_adapter_model_checker.check_read(0x50, 0x1122334455667788) == 0x1122334455667788
    with pytest.raises(ScoreboardMismatch, match="data"):
        reri_error_adapter_model_checker.check_read(0x50, 0x1122334455667787)


@pytest.mark.selftest
@pytest.mark.modelcheck
@pytest.mark.parametrize(
    ("tl_overrides", "message"),
    (
        ({"d_opcode": 0}, "d_opcode"),
        ({"d_size": 1}, "d_size"),
        ({"d_source": 8}, "d_source"),
        ({"d_data": 0x86E}, "d_data"),
        ({"a_ready": 0}, "a_ready"),
        ({"d_valid": 0}, "d_valid"),
    ),
)
def test_model_checker_rejects_single_output_fault(
    tl_overrides,
    message,
    reri_error_adapter_model_checker,
):
    request = _read_request(source=7, address=0, d_ready=1)
    probe = ReriErrorAdapterReferenceModel()
    prediction = probe.step(request)
    snapshot = _snapshot_for(prediction, tl_overrides=tl_overrides)

    with pytest.raises(ScoreboardMismatch, match=message):
        reri_error_adapter_model_checker.observe(snapshot, request=request)
    assert reri_error_adapter_model_checker.observations == 0


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_checker_rejects_wrong_interrupt_and_wrong_driven_input(
    reri_error_adapter_model_checker,
):
    request = _read_request(source=7, address=0, d_ready=1)
    probe = ReriErrorAdapterReferenceModel()
    prediction = probe.step(request)

    wrong_nmi = _snapshot_for(prediction, nmi=1)
    with pytest.raises(ScoreboardMismatch, match="nmi"):
        reri_error_adapter_model_checker.observe(wrong_nmi, request=request)
    assert reri_error_adapter_model_checker.observations == 0

    wrong_input = _snapshot_for(prediction, tl_overrides={"a_source": 8})
    checker = ReriErrorAdapterModelChecker(ReriErrorAdapterReferenceModel())
    with pytest.raises(ScoreboardMismatch, match="source"):
        checker.observe(wrong_input, request=request)
    assert checker.observations == 0


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_checker_accepts_and_checks_same_edge_event_snapshot(
    reri_error_adapter_model_checker,
):
    event = ErrorEvent(
        source=2,
        paddr=0x123456789ABC,
        severity=2,
    )
    probe = ReriErrorAdapterReferenceModel()
    prediction = probe.step(error_events=(event,))
    snapshot = _snapshot_for(prediction, events=(event,))

    observed = reri_error_adapter_model_checker.observe(snapshot, error_events=(event,))
    assert observed == prediction
    assert reri_error_adapter_model_checker.model.state.records[4].valid
    assert reri_error_adapter_model_checker.model.state.records[4].status & STATUS_UED
    assert reri_error_adapter_model_checker.model.state.records[4].address_info == event.paddr


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_open_priority_and_reset_cancel_domains_are_not_guessed(reri_error_adapter_reference_model):
    model = reri_error_adapter_reference_model
    reset_state = model.state
    write = TlRequest.write(
        address=0x40,
        data=CONTROL_ELSE,
        source=1,
        size=2,
        mask=0xFF,
    )
    event = ErrorEvent(
        source=0,
        paddr=0x1234,
        severity=1,
        error_source=1,
    )
    with pytest.raises(ModelSemanticsOpen, match="OPEN-02/03/12"):
        model.step(write, error_events=(event,))
    assert model.state == reset_state

    read = _read_request()
    with pytest.raises(ModelSemanticsOpen, match="OPEN-07"):
        model.step(request=read, reset=True)
    assert model.state == reset_state

    with pytest.raises(ModelSemanticsOpen, match="OPEN-07"):
        model.step(error_events=(event,), reset=True)
    assert model.state == reset_state
