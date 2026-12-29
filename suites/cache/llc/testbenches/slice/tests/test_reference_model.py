"""Independent reference-model self-checks for dut:slice.

These controls use fixed samples, inverse address construction, and deliberately
wrong rules.  They consume the root ``oracle`` fixture without reading a DUT
snapshot and therefore provide model evidence rather than hardware credit.
"""

import importlib.util
from pathlib import Path

import pytest

try:
    from suites.cache.llc.testbenches.slice.env import (
        ORACLE_CONFIG,
        ORACLE_OPEN_BOUNDARIES,
        ORACLE_RULES,
        SliceOracleConfig,
        make_request,
    )
except ImportError:
    from suites.cache.llc.testbenches.slice.env import (
        ORACLE_CONFIG,
        ORACLE_OPEN_BOUNDARIES,
        ORACLE_RULES,
        SliceOracleConfig,
        make_request,
    )


class _AbnormalExit(RuntimeError):
    pass


def _load_project_conftest():
    from . import fixtures
    return fixtures


def _raw_fixture_function(fixture):
    inner = getattr(fixture, "_fixture_function", None)
    if inner is not None:
        return inner
    return getattr(fixture, "__wrapped__", fixture)


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_reference_model_declares_fixed_configuration_and_open_boundaries(slice_oracle):
    """The fixture supplies one inferred, still-open model configuration."""
    assert type(slice_oracle).__name__ == "SliceOracle"
    assert slice_oracle.closed is False
    assert ORACLE_CONFIG == SliceOracleConfig(
        self_ways=16,
        self_sets=8192,
        self_tag_bits=27,
        client_ways=10,
        client_sets=2048,
        client_tag_bits=29,
        line_bits=512,
        beat_bits=256,
        line_bytes=64,
        beat_bytes=32,
        request_pool_bits=9,
        request_id_bits=12,
        response_slots=16,
    )
    assert set(ORACLE_RULES) == {
        "OR-2-ADDR-PROJECTION",
        "OR-3-REQ-ID",
        "OR-5-DATA-BEAT-CHECK",
        "OR-6-DOWNSTREAM-REQUEST",
        "OR-10-SNPMASK",
        "OR-11-L3MISS",
    }
    for rule_id, rule in ORACLE_RULES.items():
        assert rule.rule_id == rule_id
        assert rule.configuration
        assert rule.input_identity
        assert rule.units
        assert rule.state_semantics
        assert rule.basis == "inferred"
        assert rule.not_proven.startswith(("O-", "O1", "O2", "O6"))
    boundaries = " ".join(ORACLE_OPEN_BOUNDARIES)
    for marker in ("O-1", "O-2", "O-6", "OBS-08", "OBS-10"):
        assert marker in boundaries


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_address_projection_known_sample_and_single_bit_misprojections(slice_oracle):
    """Inverse construction distinguishes correct slicing from alignment errors."""
    expected_self_tag = 0x1234567
    expected_self_set = 0x1ABC
    expected_bank = 0x3
    expected_off = 0x2D
    addr = (
        (expected_self_tag << 21)
        | (expected_self_set << 8)
        | (expected_bank << 6)
        | expected_off
    )

    fields = slice_oracle.split_addr(addr)
    assert fields == {
        "tag": expected_self_tag,
        "set": expected_self_set,
        "bank": expected_bank,
        "off": expected_off,
        "clients_tag": (expected_self_tag << 2) | (expected_self_set >> 11),
        "clients_set": expected_self_set & 0x7FF,
    }
    assert (
        (fields["tag"] << 21)
        | (fields["set"] << 8)
        | (fields["bank"] << 6)
        | fields["off"]
    ) == addr

    aligned = slice_oracle.align_addr(addr)
    assert aligned == addr - expected_off
    wrong_128b_alignment = addr & ~0x7F
    assert wrong_128b_alignment != aligned

    snoop_addr = slice_oracle.snoop_addr(addr)
    assert snoop_addr == (addr >> 3) & ~0x7
    wrong_snoop_that_keeps_addr_5_to_3 = snoop_addr | ((addr >> 3) & 0x7)
    assert wrong_snoop_that_keeps_addr_5_to_3 == snoop_addr | 0x5
    assert wrong_snoop_that_keeps_addr_5_to_3 != snoop_addr


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_req_id_counter_known_boundaries_and_unwrapped_counter_control(slice_oracle):
    """Bank placement and the 511-to-0 pool wrap are fixed known samples."""
    bank0_addr = 0x0000_1234_5600
    bank1_addr = bank0_addr | (1 << 6)
    bank3_addr = bank0_addr | (3 << 6)

    assert slice_oracle.alloc_req_id(bank0_addr, 0) == 0x000
    assert slice_oracle.alloc_req_id(bank1_addr, 0x101) == 0x301
    assert slice_oracle.alloc_req_id(bank3_addr, 0x1FF) == 0x7FF

    assert slice_oracle.next_pool_index(0x1FE) == 0x1FF
    assert slice_oracle.next_pool_index(0x1FF) == 0x000
    assert slice_oracle.next_pool_index(0x000) == 0x001

    wrong_unwrapped_counter = 0x1FF + 1
    assert wrong_unwrapped_counter != slice_oracle.next_pool_index(0x1FF)


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_data_check_and_two_beat_projection_fixed_samples_and_wrong_rules(slice_oracle):
    """Per-byte placement and XNOR polarity both affect the known checksum."""
    all_byte_ones = sum(1 << (8 * byte_index) for byte_index in range(32))
    high_byte_with_odd_parity = 0x80 << (8 * 31)

    assert slice_oracle.data_check(0) == 0xFFFF_FFFF
    assert slice_oracle.data_check(all_byte_ones) == 0x0000_0000
    assert slice_oracle.data_check(high_byte_with_odd_parity) == 0x7FFF_FFFF

    # A whole-line parity and the complement (XOR instead of XNOR) are both
    # distinguishable from the required 32 independent per-byte result bits.
    wrong_whole_line_xnor = int((all_byte_ones.bit_count() & 1) == 0)
    wrong_xor_per_byte = (~slice_oracle.data_check(high_byte_with_odd_parity)) & 0xFFFF_FFFF
    assert wrong_whole_line_xnor != slice_oracle.data_check(all_byte_ones)
    assert wrong_xor_per_byte != slice_oracle.data_check(high_byte_with_odd_parity)

    beat0 = slice_oracle.expected_data_beat(
        data_id=0,
        data=0,
        chi_opcode=0x17,
        fwd_state=3,
    )
    assert beat0 == {
        "dataID": 0,
        "be": 0xFFFF_FFFF,
        "data": 0,
        "dataCheck": 0xFFFF_FFFF,
        "opcode": 0x7,
        "dataSource": 0x3,
    }

    beat1 = slice_oracle.expected_data_beat(
        data_id=2,
        data=high_byte_with_odd_parity,
        chi_opcode=0x7F,
        fwd_state=5,
    )
    assert beat1 == {
        "dataID": 2,
        "be": 0xFFFF_FFFF,
        "data": high_byte_with_odd_parity,
        "dataCheck": 0x7FFF_FFFF,
        "opcode": 0xF,
        "dataSource": 0x5,
    }

    wrong_swapped_beat = dict(beat0, dataID=2)
    assert slice_oracle.mismatches(beat0, beat0) == {}
    assert slice_oracle.mismatches(beat0, wrong_swapped_beat) == {
        "dataID": (0, 2)
    }
    with pytest.raises(ValueError, match="data_id must be 0 or 2"):
        slice_oracle.expected_data_beat(
            data_id=1,
            data=0,
            chi_opcode=0x4,
            fwd_state=0,
        )
    with pytest.raises(ValueError, match="chi_opcode"):
        slice_oracle.expected_data_beat(
            data_id=0,
            data=0,
            chi_opcode=0x80,
            fwd_state=0,
        )


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_downstream_projection_fixed_paths_and_urgent_read_counterexample(slice_oracle):
    """The urgent-read path must rewrite fields instead of forwarding them."""
    normal_request = make_request(
        tgtID=0x21,
        srcID=0x55,
        txnID=0xABC,
        opcode=0xC,
        size=3,
        addr=0x0000_1234_567D,
        allowRetry=0,
        order=2,
        pCrdType=9,
        memAttr_allocate=1,
        memAttr_cacheable=1,
        memAttr_device=1,
        memAttr_ewa=1,
        snpAttr=1,
        expCompAck=1,
    )
    normal = slice_oracle.expected_downstream_request(
        normal_request,
        req_id=0x345,
    )
    assert slice_oracle.mismatches(normal, normal) == {}
    assert slice_oracle.mismatches(
        normal,
        {"tgtID": 0x21, "srcID": 0x55, "txnID": 0x346},
        fields=("tgtID", "srcID", "txnID"),
    ) == {"txnID": (0x345, 0x346)}
    assert normal == {
        "tgtID": 0x21,
        "srcID": 0x55,
        "txnID": 0x345,
        "opcode": 0x4,
        "size": 6,
        "addr": 0x0000_1234_5640,
        "allowRetry": 1,
        "order": 0,
        "pCrdType": 9,
        "memAttr_allocate": 0,
        "memAttr_cacheable": 0,
        "memAttr_device": 0,
        "memAttr_ewa": 0,
        "snpAttr": 0,
        "expCompAck": 0,
    }

    clean_request = make_request(opcode=0x8)
    assert slice_oracle.expected_downstream_request(
        clean_request,
        req_id=0x111,
    )["opcode"] == 0x1D
    assert slice_oracle.expected_downstream_request(
        normal_request,
        req_id=0x112,
        refill=True,
    )["opcode"] == 0x1D

    urgent_request = make_request(
        tgtID=0x21,
        srcID=0x55,
        txnID=0xABC,
        opcode=0x7,
        size=3,
        addr=0x0000_1234_567D,
        allowRetry=0,
        order=2,
        pCrdType=9,
        memAttr_allocate=1,
        memAttr_cacheable=1,
        memAttr_device=1,
        memAttr_ewa=1,
        snpAttr=1,
        expCompAck=1,
    )
    urgent = slice_oracle.expected_downstream_request(
        urgent_request,
        req_id=0x345,
        data_unready=True,
    )
    assert urgent == {
        "tgtID": 0x55,
        "srcID": 0x55,
        "txnID": 0xABC,
        "opcode": 0x4,
        "size": 6,
        "addr": 0x0000_1234_5640,
        "allowRetry": 1,
        "order": 0,
        "pCrdType": 9,
        "memAttr_allocate": 0,
        "memAttr_cacheable": 0,
        "memAttr_device": 0,
        "memAttr_ewa": 0,
        "snpAttr": 0,
        "expCompAck": 0,
    }

    # The frozen wrong rule forwarded input opcode/size/order/attributes.
    wrong_forwarded_urgent = {
        **urgent,
        "txnID": urgent_request.txnID,
        "opcode": urgent_request.opcode,
        "size": urgent_request.size,
        "allowRetry": urgent_request.allowRetry,
        "order": urgent_request.order,
        "memAttr_allocate": urgent_request.memAttr_allocate,
        "expCompAck": urgent_request.expCompAck,
    }
    assert slice_oracle.mismatches(urgent, wrong_forwarded_urgent) == {
        "opcode": (0x4, 0x7),
        "size": (6, 3),
        "allowRetry": (1, 0),
        "order": (0, 2),
        "memAttr_allocate": (0, 1),
        "expCompAck": (0, 1),
    }

    with pytest.raises(ValueError, match="readUnique/readNotSharedDirty"):
        slice_oracle.expected_downstream_request(
            normal_request,
            req_id=0x345,
            data_unready=True,
        )
    with pytest.raises(ValueError, match="mutually exclusive"):
        slice_oracle.expected_downstream_request(
            urgent_request,
            req_id=0x345,
            refill=True,
            data_unready=True,
        )


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_sideband_properties_are_recomputed_from_abstract_state(slice_oracle):
    """Known hit/miss/release states distinguish an invalid-miss error rule."""
    assert slice_oracle.l3_miss(()) == 0
    assert slice_oracle.l3_miss(((1, 0),)) == 0
    assert slice_oracle.l3_miss(((1, 0), (1, 1))) == 1
    assert slice_oracle.l3_miss(((1, 0), (0, 1))) == 0
    assert slice_oracle.l3_miss(((0, 1),)) == 0

    after_release = ((1, 0), (0, 1))
    wrong_ignore_valid = int(any(is_miss for _, is_miss in after_release))
    assert wrong_ignore_valid == 1
    assert slice_oracle.l3_miss(after_release) == 0

    assert slice_oracle.snp_mask(0) == 0
    assert slice_oracle.snp_mask(1) == 1
    with pytest.raises(ValueError, match="snp_vec_0"):
        slice_oracle.snp_mask(2)


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_oracle_fixture_isolates_instances_and_closes_on_normal_or_abnormal_exit(slice_oracle):
    """Every fixture activation gets a distinct model and runs teardown on both exits."""
    assert slice_oracle.closed is False
    fixture_func = _raw_fixture_function(_load_project_conftest().slice_oracle)

    normal_generator = fixture_func()
    normal_model = next(normal_generator)
    assert normal_model is not slice_oracle
    assert normal_model.closed is False
    normal_generator.close()
    assert normal_model.closed is True

    abnormal_generator = fixture_func()
    abnormal_model = next(abnormal_generator)
    assert abnormal_model is not normal_model
    assert abnormal_model is not slice_oracle
    assert abnormal_model.closed is False
    with pytest.raises(_AbnormalExit, match="simulated model self-check failure"):
        abnormal_generator.throw(
            _AbnormalExit("simulated model self-check failure")
        )
    assert abnormal_model.closed is True
