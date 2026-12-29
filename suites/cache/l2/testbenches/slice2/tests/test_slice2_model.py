"""Known-answer and error-discriminating self-checks for the slice2 model."""

import pytest

import suites.cache.l2.testbenches.slice2.tests.fixtures as project_conftest
from suites.cache.l2.testbenches.slice2.model import (
    MODEL_NAME,
    MODEL_VERSION,
    ORACLE_BASIS,
    ORACLE_SOURCES,
    CONFIG,
    BoreDomain,
    ContractBasis,
    IdentityObligationError,
    ModelDomainError,
    Slice2RequestModel,
    Verdict,
    assemble_c_line,
    assess_bore_ack,
    bore_outdata_for_route,
    c_beat_plan,
    c_error_flags,
    classify_bore_route,
    combine_bore_ack,
    decode_rx_dat,
    decode_rx_rsp,
    derive_a_task,
    derive_prefetch_task,
    expected_rx_data_check,
    hint_identity,
    split_address,
)
from suites.cache.l2.testbenches.slice2.transactions import ARequest, expect_d_response


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_metadata_and_fixed_configuration():
    """The model records its source basis and fixed build configuration."""
    assert MODEL_NAME == "slice2-contract-model"
    assert MODEL_VERSION == "1.0"
    assert ORACLE_BASIS == "inferred"
    assert ORACLE_SOURCES == (
        "ut_project/docs/spec/design/slice2.md",
        "ut_project/docs/spec/verification/slice2.md",
    )
    assert CONFIG.sets == 1024
    assert CONFIG.ways == 8
    assert CONFIG.line_bytes == 64
    assert CONFIG.beat_bytes == 32
    assert CONFIG.mshrs == 16
    assert CONFIG.c_buffers == 4
    assert CONFIG.c_beat_slots_per_buffer == 2
    assert (CONFIG.directory_banks, CONFIG.data_storage_banks) == (10, 8)
    assert (CONFIG.first_bank, CONFIG.last_bank) == (0x35, 0x46)


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_address_and_a_task_mapping_preserve_identity_and_expose_omitted_bits():
    """Known address bits map to task fields; bits [7:6] stay explicit."""
    tag = 0x12345
    set_index = 0x2A5
    offset = 0x1B
    omitted = 0x2
    address = (tag << 18) | (set_index << 8) | (omitted << 6) | offset

    fields = split_address(address)
    assert fields.tag == tag
    assert fields.set_index == set_index
    assert fields.offset == offset
    assert fields.omitted_bits == omitted
    assert fields.reconstructed_task_address == (
        (tag << 18) | (set_index << 8) | offset
    )

    task = derive_a_task(
        opcode=0x4,
        param=0x2,
        size=0x6,
        source=0x7F,
        address=address,
        user_reqSource=0x13,
        user_alias=0x2,
        user_vaddr=0xABC_DEF0_1234,
        user_needHint=1,
        corrupt=1,
    )
    assert task.task_tag == tag
    assert task.task_set == set_index
    assert task.task_offset == offset
    assert task.omitted_address_bits == omitted
    assert task.source_id == 0x7F
    assert task.req_source == 0x13
    assert task.alias == 0x2
    assert task.vaddr == 0xABC_DEF0_1234
    assert task.corrupt == 1
    assert task.need_hint == 1
    assert task.cdp_pf_depth == 0
    assert task.from_l2_pft == 0
    assert task.basis is ContractBasis.INFERRED

    with pytest.raises(ModelDomainError, match="address must be"):
        split_address(1 << 48)


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_prefetch_fold_known_answer_and_open_scope():
    """Known prefetch folding sample is independent of live DUT state."""
    task = derive_prefetch_task(
        tag=0x1234_567B,
        set_index=0x2A6,
        vaddr=0x123_4567_89AB,
        need_t=1,
        source=0x5A,
        pf_source=0x8,
        cdp_pf_depth=0x2,
    )
    assert task.task_tag == 0x048D_159E
    assert task.task_set == 0x3A9
    assert task.task_offset == 0
    assert task.opcode == 0x5
    assert task.param == 1
    assert task.size == 0x6
    assert task.source_id == 0x5A
    assert task.alias == 0
    assert task.vaddr == 0x123_4567_89AB
    assert task.corrupt == 0
    assert task.need_hint == 0
    assert task.req_source == 0x8
    assert task.cdp_pf_depth == 0x2
    assert task.from_l2_pft == 1
    assert task.basis is ContractBasis.INFERRED
    assert "OP-02" in task.open_scope

    not_l2pft = derive_prefetch_task(
        tag=0,
        set_index=0,
        vaddr=0,
        need_t=0,
        source=0,
        pf_source=0x7,
        cdp_pf_depth=0,
    )
    assert not_l2pft.from_l2_pft == 0


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_c_beat_plan_and_assembly_distinguish_wrong_rules():
    """Known C samples distinguish opcode/size and high/low beat order errors."""
    plan_5_6 = c_beat_plan(0x5, 0x6)
    plan_7_6 = c_beat_plan(0x7, 0x6)
    plan_4_6 = c_beat_plan(0x4, 0x6)
    plan_6_6 = c_beat_plan(0x6, 0x6)
    plan_5_5 = c_beat_plan(0x5, 0x5)
    assert plan_5_6.beats == 2
    assert plan_7_6.beats == 2
    assert plan_4_6.beats == 1
    assert plan_6_6.beats == 1
    assert plan_5_5.beats == 1
    assert plan_5_6.opcode_bit0 is True
    assert plan_5_6.opcode_bit1 is False
    assert plan_5_6.basis is ContractBasis.INFERRED
    assert "CHI" in plan_5_6.open_scope

    wrong_size_only = lambda opcode, size: 2 if size >= 6 else 1
    assert wrong_size_only(0x4, 0x6) != plan_4_6.beats
    assert wrong_size_only(0x6, 0x6) != plan_6_6.beats
    wrong_opcode_bit1_gate = (
        lambda opcode, size: 2 if (opcode & 0x2 and opcode & 0x1 and size >= 6) else 1
    )
    assert wrong_opcode_bit1_gate(0x5, 0x6) != plan_5_6.beats

    first = (0xAA << 248) | 0x11
    second = (0x55 << 248) | 0x22
    line = assemble_c_line(first, second, plan=plan_5_6)
    assert line == (second << 256) | first
    assert line != (first << 256) | second

    with pytest.raises(ModelDomainError, match="second_beat is required"):
        assemble_c_line(first, None, plan=plan_5_6)
    with pytest.raises(ModelDomainError, match="second_beat must be absent"):
        assemble_c_line(first, second, plan=plan_4_6)


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_c_corrupt_mapping_known_controls_and_unknown_opcode_open():
    """Clean and candidate corrupt controls are explicit; unknown opcodes stay OPEN."""
    clean = c_error_flags(0x5, 0)
    corrupt = c_error_flags(0x5, 1)
    denied = c_error_flags(0x4, 1)
    unknown = c_error_flags(0x1, 1)

    assert (clean.corrupt, clean.denied) == (False, False)
    assert (corrupt.corrupt, corrupt.denied) == (True, False)
    assert (denied.corrupt, denied.denied) == (False, True)
    assert clean.basis is ContractBasis.INFERRED
    assert corrupt.basis is ContractBasis.INFERRED
    assert denied.basis is ContractBasis.INFERRED
    assert unknown.basis is ContractBasis.OPEN
    assert unknown.corrupt is None
    assert unknown.denied is None


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_hint_identity_boundary_and_wrong_dcache_rule():
    """Source arithmetic and full high-bit dcache predicate are distinguished."""
    source_40 = hint_identity(0x40)
    source_63 = hint_identity(0x63)
    source_64 = hint_identity(0x64)
    source_7f = hint_identity(0x7F)
    source_a3 = hint_identity(0xA3)
    illegal = hint_identity(0x3F)

    assert (source_40.source_id, source_40.is_dcache) == (0x00, True)
    assert (source_63.source_id, source_63.is_dcache) == (0x23, True)
    assert (source_64.source_id, source_64.is_dcache) == (0x24, False)
    assert (source_7f.source_id, source_7f.is_dcache) == (0x3F, False)
    assert (source_a3.source_id, source_a3.is_dcache) == (0x63, False)
    assert source_40.basis is ContractBasis.INFERRED
    assert illegal.basis is ContractBasis.OPEN
    assert illegal.source_id is None
    assert illegal.is_dcache is None

    wrong_low6_only = lambda source: (source & 0x3F) < 0x24
    assert wrong_low6_only(0xA3) != source_a3.is_dcache


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_rx_rsp_and_rx_dat_known_answers_and_integrity_discrimination():
    """RX identity, beat placement, replication, and inverted parity are pinned."""
    rsp = decode_rx_rsp(
        txn_id=0xABC,
        opcode=0x15,
        src_id=0x345,
        db_id=0x678,
        resp=0x5,
        p_crd_type=0x9,
        resp_err=0x1,
        trace_tag=1,
    )
    assert rsp.mshr_id == 0xBC
    assert rsp.high_txn_bits == 0xA
    assert rsp.chi_opcode == 0x15
    assert (rsp.src_id, rsp.db_id, rsp.resp, rsp.p_crd_type) == (
        0x345,
        0x678,
        0x5,
        0x9,
    )
    assert rsp.open_scope.startswith("OP-03")

    assert expected_rx_data_check(0) == 0xFFFF_FFFF
    assert expected_rx_data_check(1) == 0xFFFF_FFFE
    wrong_plain_parity = lambda data: sum(
        (((data >> (index * 8)) & 0xFF).bit_count() & 1) << index
        for index in range(32)
    )
    assert wrong_plain_parity(0) != expected_rx_data_check(0)

    first = decode_rx_dat(
        txn_id=0xABC,
        data_id=0,
        data=0,
        data_check=0xFFFF_FFFF,
        poison=0,
        resp_err=0,
    )
    assert first.mshr_id == 0xBC
    assert first.first is True
    assert first.middle is False
    assert first.last is False
    assert first.beat_mask == 0b01
    assert first.replicated_data == 0
    assert first.corrupt is False
    assert first.emits_in_valid is True

    pattern = int("A5" * 32, 16)
    last = decode_rx_dat(
        txn_id=0xABC,
        data_id=2,
        data=pattern,
        data_check=expected_rx_data_check(pattern),
        poison=0,
        resp_err=0,
    )
    assert last.last is True
    assert last.beat_mask == 0b10
    assert last.replicated_data == (pattern << 256) | pattern
    assert last.corrupt is False
    assert last.emits_in_valid is True

    middle = decode_rx_dat(
        txn_id=0xABC,
        data_id=1,
        data=pattern,
        data_check=expected_rx_data_check(pattern),
        poison=0,
        resp_err=0,
    )
    assert middle.middle is True
    assert middle.beat_mask == 0
    assert middle.emits_in_valid is False
    assert middle.corrupt is False

    id3 = decode_rx_dat(
        txn_id=0xABC,
        data_id=3,
        data=pattern,
        data_check=expected_rx_data_check(pattern),
        poison=0,
        resp_err=0,
    )
    assert id3.id3_ignored is True
    assert id3.emits_in_valid is False

    assert decode_rx_dat(
        txn_id=0xABC,
        data_id=0,
        data=0,
        data_check=0,
        poison=0,
        resp_err=0,
    ).corrupt is True
    assert decode_rx_dat(
        txn_id=0xABC,
        data_id=0,
        data=0,
        data_check=0xFFFF_FFFF,
        poison=0,
        resp_err=2,
    ).corrupt is True
    assert decode_rx_dat(
        txn_id=0xABC,
        data_id=0,
        data=0,
        data_check=0xFFFF_FFFF,
        poison=1,
        resp_err=0,
    ).corrupt is True


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_bore_routing_truth_table_and_open_pressure_never_pass():
    """In-range routes are computed; out-of-range ack remains OPEN."""
    directory_lo = classify_bore_route(0x35)
    directory_hi = classify_bore_route(0x3E)
    data_lo = classify_bore_route(0x3F)
    data_hi = classify_bore_route(0x46)
    below = classify_bore_route(0x34)
    above = classify_bore_route(0x47)
    broadcast = classify_bore_route(0x35, all_broadcast=1)

    assert directory_lo.domain is BoreDomain.DIRECTORY
    assert directory_hi.domain is BoreDomain.DIRECTORY
    assert data_lo.domain is BoreDomain.DATA_STORAGE
    assert data_hi.domain is BoreDomain.DATA_STORAGE
    assert below.domain is BoreDomain.OPEN
    assert above.domain is BoreDomain.OPEN
    assert broadcast.domain is BoreDomain.OPEN
    assert directory_lo.basis is ContractBasis.INFERRED
    assert below.basis is ContractBasis.OPEN

    wrong_contiguous = lambda array: 0x34 <= array <= 0x47
    assert wrong_contiguous(0x34) != (below.domain is not BoreDomain.OPEN)
    assert wrong_contiguous(0x47) != (above.domain is not BoreDomain.OPEN)

    assert combine_bore_ack(0, 0, 0) == 0
    assert combine_bore_ack(0, 1, 1) == 0
    assert combine_bore_ack(1, 0, 0) == 0
    assert combine_bore_ack(1, 1, 0) == 1
    assert combine_bore_ack(1, 0, 1) == 1
    assert combine_bore_ack(1, 1, 1) == 1

    dir_value = (1 << 147) | 0x123
    data_value = (1 << 136) | 0x456
    assert bore_outdata_for_route(
        directory_lo,
        directory_outdata=dir_value,
        data_outdata=data_value,
    ) == dir_value
    assert bore_outdata_for_route(
        data_lo,
        directory_outdata=dir_value,
        data_outdata=data_value,
    ) == data_value
    assert bore_outdata_for_route(
        below,
        directory_outdata=dir_value,
        data_outdata=data_value,
    ) is None

    open_verdict = assess_bore_ack(below, declared_ack=1, observed_ack=1)
    assert open_verdict.verdict is Verdict.OPEN
    assert "pressure-only" in open_verdict.reason
    assert assess_bore_ack(
        directory_lo,
        declared_ack=1,
        observed_ack=1,
    ).verdict is Verdict.PASS
    assert assess_bore_ack(
        directory_lo,
        declared_ack=1,
        observed_ack=0,
    ).verdict is Verdict.FAIL


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_request_model_conserves_identity_and_matches_basic_expectation():
    """Accepted A history settles exactly once by source, without actual-derived expected."""
    model = Slice2RequestModel()
    first_address = (0x111 << 18) | (0x22 << 8) | 0x33
    second_address = (0x444 << 18) | (0x55 << 8) | 0x66
    first = model.accept_a(
        opcode=4,
        param=0,
        size=6,
        source=0x2A,
        address=first_address,
    )
    second = model.accept_a(
        opcode=4,
        param=0,
        size=6,
        source=0x7F,
        address=second_address,
    )
    assert first.source_id == 0x2A
    assert second.source_id == 0x7F
    assert model.pending_sources == (0x2A, 0x7F)
    assert model.pending_count() == 2

    request = ARequest(
        opcode=4,
        param=0,
        size=6,
        source=0x2A,
        address=first_address,
    )
    assert expect_d_response(request, None).source == first.source_id

    with pytest.raises(IdentityObligationError, match="already has an outstanding"):
        model.accept_a(
            opcode=4,
            param=0,
            size=6,
            source=0x2A,
            address=second_address,
        )
    with pytest.raises(IdentityObligationError, match="source mismatch"):
        model.confirm_d_source(0x2A, 0x7F)
    assert model.pending_sources == (0x2A, 0x7F)

    completed_first = model.confirm_d_source(0x2A, 0x2A)
    assert completed_first is first
    assert model.pending_sources == (0x7F,)
    with pytest.raises(IdentityObligationError, match="duplicate response"):
        model.expect_d_source(0x2A)

    completed_second = model.match_d_source(0x7F)
    assert completed_second is second
    assert model.pending_count() == 0
    with pytest.raises(IdentityObligationError, match="unexpected D response"):
        model.match_d_source(0x55)


def _fixture_callable(fixture):
    """Return the wrapped function across supported pytest versions."""
    getter = getattr(fixture, "_get_wrapped_function", None)
    if getter is not None:
        return getter()
    return getattr(fixture, "_fixture_function", fixture)


def _start_reference_model_fixture():
    fixture_fn = _fixture_callable(project_conftest.slice2_reference_model)
    generator = fixture_fn()
    return generator, next(generator)


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_reference_model_fixture_public_entry_tracks_known_identity(slice2_reference_model):
    """The root fixture exposes a fresh model and settles an accepted sample."""
    assert isinstance(slice2_reference_model, Slice2RequestModel)
    assert slice2_reference_model.closed is False
    assert slice2_reference_model.pending_count() == 0

    address = (0x12345 << 18) | (0x2A5 << 8) | 0x1B
    accepted = slice2_reference_model.accept_a(
        opcode=4,
        param=0,
        size=6,
        source=0x2A,
        address=address,
    )
    assert slice2_reference_model.pending_sources == (0x2A,)
    assert slice2_reference_model.confirm_d_source(0x2A, 0x2A) is accepted
    assert slice2_reference_model.pending_count() == 0


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_reference_model_fixture_instances_are_isolated():
    """Two fixture lifetimes never share accepted request history."""
    first_generator, first = _start_reference_model_fixture()
    second_generator, second = _start_reference_model_fixture()
    assert first is not second

    first.accept_a(
        opcode=4,
        param=0,
        size=6,
        source=0x2A,
        address=(0x111 << 18) | (0x22 << 8) | 0x33,
    )
    assert first.pending_sources == (0x2A,)
    assert second.pending_sources == ()
    assert second.pending_count() == 0

    for generator in (first_generator, second_generator):
        with pytest.raises(StopIteration):
            next(generator)
    assert first.closed is True
    assert second.closed is True


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_reference_model_fixture_normal_teardown_clears_state():
    """Normal fixture exit closes the model and clears live obligations."""
    generator, model = _start_reference_model_fixture()
    model.accept_a(
        opcode=4,
        param=0,
        size=6,
        source=0x2A,
        address=(0x111 << 18) | (0x22 << 8) | 0x33,
    )
    close_calls = []
    original_close = model.close

    def observed_close():
        close_calls.append(True)
        return original_close()

    model.close = observed_close
    with pytest.raises(StopIteration):
        next(generator)

    assert close_calls == [True]
    assert model.closed is True
    assert model.pending_sources == ()
    assert model.pending_count() == 0
    with pytest.raises(RuntimeError, match="closed"):
        model.match_d_source(0x2A)


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_reference_model_fixture_exception_teardown_clears_state():
    """A fixture-body exception still closes and clears a live obligation."""
    generator, model = _start_reference_model_fixture()
    model.accept_a(
        opcode=4,
        param=0,
        size=6,
        source=0x2A,
        address=(0x111 << 18) | (0x22 << 8) | 0x33,
    )
    close_calls = []
    original_close = model.close

    def observed_close():
        close_calls.append(True)
        return original_close()

    model.close = observed_close
    with pytest.raises(RuntimeError, match="intentional model fixture body failure"):
        generator.throw(RuntimeError("intentional model fixture body failure"))

    assert close_calls == [True]
    assert model.closed is True
    assert model.pending_sources == ()
    assert model.pending_count() == 0
