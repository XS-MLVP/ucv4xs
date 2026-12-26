"""Self-checks for the TLB transaction environment and its comparison chain."""

from dataclasses import replace

import pytest
from toffee import ScoreboardMismatch

from suites.memblock.mmu.testbenches.tlb.env.ucagent.coverage import TlbCoverage
from suites.memblock.mmu.testbenches.tlb.env.ucagent import (
    ALL_PORT_WIDTHS,
    CLOCK_PORT,
    MINIMAL_LEGAL_CONFIG,
    OUTPUT_WIDTHS,
    TlbEnvError,
    TlbExpectation,
    TlbQuery,
    minimal_legal_expectation,
    minimal_legal_query,
)


def _point_counts(report, point_name):
    for point in report["points"]:
        if point["name"] == point_name:
            return point["counts"]
    raise KeyError(point_name)

BARE_VADDR = 0x0000_1234_5678
SV39_VADDR = 0x0000_0000_2000

BARE_EXPECTED = {
    "io_requestor_0_resp_bits_paddr_0": BARE_VADDR & ((1 << 48) - 1),
    "io_requestor_0_resp_bits_pbmt_0": 0,
    "io_requestor_0_resp_bits_excp_0_pf_instr": 0,
    "io_requestor_0_resp_bits_excp_0_gpf_instr": 0,
    "io_requestor_0_resp_bits_excp_0_af_instr": 0,
    "io_requestor_0_resp_bits_miss": 0,
    "io_ptw_req_0_valid": 0,
}


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_bundle_metadata_and_widths(uca_tlb_env):
    """All 113 ports are bound with actual direction and specification width."""
    env = uca_tlb_env
    env.assert_widths()
    inputs = env.inputs.values()
    outputs = env.outputs.values()
    assert len(inputs) == 98
    assert len(outputs) == 14
    assert 1 + len(inputs) + len(outputs) == len(ALL_PORT_WIDTHS) == 113
    assert {id(pin) for pin in inputs}.isdisjoint({id(pin) for pin in outputs})
    assert id(env.clock) not in {id(pin) for pin in inputs}
    assert id(env.clock) not in {id(pin) for pin in outputs}
    assert set(env.check_widths_snapshot) == set(ALL_PORT_WIDTHS)
    assert env.check_widths_snapshot[CLOCK_PORT] == 1
    for name, spec_width in ALL_PORT_WIDTHS.items():
        assert env.metadata_widths[name] == spec_width
        assert env.check_widths_snapshot[name] == spec_width


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_binding_rejects_unknown_and_invalid_fields(uca_tlb_env):
    """Unknown fields, out-of-range values and missing outputs are reported."""
    env = uca_tlb_env
    with pytest.raises(TlbEnvError, match="unknown input fields"):
        env._validate_updates({"io_not_a_port": 1})
    with pytest.raises(TlbEnvError, match="out of range"):
        env._validate_updates({"io_csr_priv_imode": 4})
    with pytest.raises(TlbEnvError, match="unknown expected fields"):
        env.compare({"io_not_an_output": 0}, None)
    with pytest.raises(TlbEnvError, match="vaddr"):
        await env.send_query(vaddr=1 << 50, fullva=0)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_known_correct_bare_sample(uca_tlb_env):
    """One legal bare query matches hand-computed specification expectations."""
    env = uca_tlb_env
    env.coverage = TlbCoverage(capture=False)
    await env.reset(config={"io_csr_priv_imode": 1})
    record = await env.send_query(vaddr=BARE_VADDR, fullva=BARE_VADDR)
    actual = env.compare(BARE_EXPECTED, record)
    assert actual == BARE_EXPECTED
    assert record.widths["io_requestor_0_resp_bits_paddr_0"] == 48
    assert record.widths["io_requestor_0_resp_bits_gpaddr_0"] == 64
    for name, width in record.widths.items():
        assert width in (OUTPUT_WIDTHS[name], 0 if OUTPUT_WIDTHS[name] == 1 else -1)
    await env.finish()

    query_report = env.coverage.query_interface.report()
    precheck_report = env.coverage.precheck.report()
    perf_report = env.coverage.perf.report()
    assert _point_counts(query_report, "req_phase")["single_valid"] == 1
    assert _point_counts(query_report, "warmup_phase")["warming"] >= 1
    assert _point_counts(query_report, "warmup_phase")["warmed"] == 1
    assert _point_counts(query_report, "config_delay_phase")["stable"] == 1
    assert _point_counts(precheck_report, "translation_mode")["bare"] == 1
    assert _point_counts(precheck_report, "pre_exception")["none"] == 1
    assert _point_counts(precheck_report, "s2xlate")["stage0"] == 1
    assert _point_counts(precheck_report, "addr_ext_boundary")["low"] == 1
    assert _point_counts(precheck_report, "pre_override")["none"] == 1
    assert _point_counts(perf_report, "perf0")["zero"] == 1
    assert _point_counts(perf_report, "perf1")["zero"] == 1
    assert _point_counts(perf_report, "perf_high_bits")["zero"] == 1


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_comparator_rejects_single_field_error(uca_tlb_env):
    """A positive snapshot passes; one flipped constrained field must fail."""
    env = uca_tlb_env
    await env.reset(config={"io_csr_priv_imode": 1})
    record = await env.send_query(vaddr=BARE_VADDR, fullva=BARE_VADDR)
    env.compare(BARE_EXPECTED, record)
    mutations = {
        "io_requestor_0_resp_bits_paddr_0": 1 << 47,
        "io_requestor_0_resp_bits_miss": 1,
        "io_requestor_0_resp_bits_excp_0_pf_instr": 1,
    }
    for field, mask in mutations.items():
        bad_values = dict(record.values)
        bad_values[field] ^= mask
        bad_record = replace(record, values=bad_values)
        with pytest.raises(ScoreboardMismatch) as excinfo:
            env.compare(BARE_EXPECTED, bad_record)
        assert field in str(excinfo.value)
    # The unaffected positive snapshot and a subset expectation still pass.
    env.compare(BARE_EXPECTED, record)
    await env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_sequence_identity_swap_is_detected(uca_tlb_env):
    """Two queries keep identical totals; swapping their attribution must fail."""
    env = uca_tlb_env
    env.coverage = TlbCoverage(capture=False)
    await env.reset(config={"io_csr_priv_imode": 1})
    vaddr_a = 0x0000_0000_1000
    vaddr_b = 0x0000_0000_2000
    record_a = await env.send_query(vaddr=vaddr_a, fullva=vaddr_a)
    record_b = await env.send_query(vaddr=vaddr_b, fullva=vaddr_b)
    field = "io_requestor_0_resp_bits_paddr_0"
    expected_a = {field: vaddr_a}
    expected_b = {field: vaddr_b}
    env.compare(expected_a, record_a)
    env.compare(expected_b, record_b)
    swapped_values = dict(record_a.values)
    swapped_values[field] = record_b.values[field]
    swapped = replace(record_a, values=swapped_values)
    with pytest.raises(ScoreboardMismatch) as excinfo:
        env.compare(expected_a, swapped)
    assert field in str(excinfo.value)
    await env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_finish_does_not_clear_outstanding(uca_tlb_env):
    """An accepted query without a comparison blocks finish until compared."""
    env = uca_tlb_env
    await env.reset(config={"io_csr_priv_imode": 1})
    record = await env.send_query(vaddr=BARE_VADDR, fullva=BARE_VADDR)
    with pytest.raises(TlbEnvError, match="without comparison"):
        await env.finish()
    env.compare(BARE_EXPECTED, record)
    await env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_known_sv39_cold_miss_sample(uca_tlb_env):
    """An Sv39 cold query predicts miss and one walk from the specification."""
    env = uca_tlb_env
    env.coverage = TlbCoverage(capture=False)
    await env.reset(
        config={
            "io_csr_priv_imode": 1,
            "io_csr_satp_mode": 8,
            "io_csr_satp_asid": 0x12,
        }
    )
    record = await env.send_query(vaddr=SV39_VADDR, fullva=SV39_VADDR)
    expected = {
        "io_requestor_0_resp_bits_miss": 1,
        "io_requestor_0_resp_bits_excp_0_pf_instr": 0,
        "io_requestor_0_resp_bits_excp_0_gpf_instr": 0,
        "io_requestor_0_resp_bits_excp_0_af_instr": 0,
        "io_ptw_req_0_valid": 1,
        "io_ptw_req_0_bits_vpn": SV39_VADDR >> 12,
        "io_ptw_req_0_bits_s2xlate": 0,
        "io_ptw_req_0_bits_getGpa": 0,
    }
    env.compare(expected, record)
    await env.finish()
    walk_report = env.coverage.walk.report()
    assert _point_counts(walk_report, "walk_event")["cold_miss"] == 1
    assert _point_counts(walk_report, "walk_valid")["valid"] == 1
    assert _point_counts(walk_report, "get_gpa")["normal"] == 1
    assert _point_counts(walk_report, "refill_match")["not_applicable"] == 1


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_transaction_four_states_and_minimal_criterion(uca_tlb_env):
    """Offered, accepted, responded and finished are distinct on the handle."""
    env = uca_tlb_env
    env.coverage = TlbCoverage(capture=False)
    await env.reset(config=MINIMAL_LEGAL_CONFIG)
    query = minimal_legal_query()
    expectation = minimal_legal_expectation(query)
    assert expectation.spec_widths["io_requestor_0_resp_bits_paddr_0"] == 48
    assert expectation.spec_widths["io_requestor_0_resp_bits_pbmt_0"] == 2
    assert expectation.spec_widths["io_ptw_req_0_valid"] == 1

    tx = env.submit_query({"vaddr": query.vaddr, "fullva": query.fullva})
    assert tx.state == "offered"
    assert tx.offered and not tx.accepted and tx.response is None
    offered_cycle = tx.offered_cycle
    record = await env.wait_response(tx)
    assert tx.accepted and tx.response is record and tx.responded
    assert tx.accepted_cycle == offered_cycle + 1
    assert tx.response_cycle == tx.accepted_cycle
    assert tx.state == "responded"
    assert record.widths["io_requestor_0_resp_bits_paddr_0"] == 48

    actual = env.compare(expectation, record)
    assert actual == expectation.values
    assert tx.compared
    await env.finish()
    assert tx.finished and tx.state == "finished"


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_transaction_api_validation_rejects_bad_requests(uca_tlb_env):
    """Unknown, missing, out-of-range and inconsistent fields are rejected."""
    env = uca_tlb_env
    with pytest.raises(TlbEnvError, match="missing required query fields"):
        TlbQuery.from_mapping({"vaddr": 0x1000})
    with pytest.raises(TlbEnvError, match="unknown query fields"):
        TlbQuery.from_mapping({"vaddr": 0x1000, "fullva": 0x1000, "bogus": 1})
    with pytest.raises(TlbEnvError, match="out of range"):
        TlbQuery(vaddr=1 << 50, fullva=0)
    with pytest.raises(TlbEnvError, match="address view mismatch"):
        TlbQuery(vaddr=0x1000, fullva=0x2000)
    with pytest.raises(TlbEnvError, match="missing required query fields"):
        await env.send_query(fullva=0x1000)
    query = TlbQuery(vaddr=0x1000, fullva=0x1000)
    with pytest.raises(TlbEnvError, match="unknown input fields"):
        env.offer_query(query, updates={"io_bogus": 1})
    with pytest.raises(TlbEnvError, match="out of range"):
        env.offer_query(query, updates={"io_csr_priv_imode": 4})
    with pytest.raises(TlbEnvError, match="cannot override fields"):
        env.offer_query(
            query, updates={"io_requestor_0_req_bits_vaddr": 0}
        )
    with pytest.raises(TlbEnvError, match="unknown expected fields"):
        env.make_expectation({"io_not_an_output": 0})
    with pytest.raises(TlbEnvError, match="out of range for 48 bits"):
        env.make_expectation({"io_requestor_0_resp_bits_paddr_0": 1 << 48})
    with pytest.raises(TlbEnvError, match="expected fields must not be empty"):
        env.make_expectation({})
    with pytest.raises(TlbEnvError, match="missing expected fields"):
        env.make_expectation(
            {"io_requestor_0_resp_bits_paddr_0": 0}, require_complete=True
        )


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_finish_rejects_unaccepted_offer_and_settles(uca_tlb_env):
    """Finish distinguishes unaccepted offers from uncompared responses."""
    env = uca_tlb_env
    env.coverage = TlbCoverage(capture=False)
    await env.reset(config=MINIMAL_LEGAL_CONFIG)
    query = minimal_legal_query(0x2000)
    tx = env.offer_query(query)
    assert tx.state == "offered"
    with pytest.raises(TlbEnvError, match="not yet accepted"):
        await env.finish()
    record = await env.wait_response(tx)
    assert tx.state == "responded"
    with pytest.raises(TlbEnvError, match="without comparison"):
        await env.finish()
    env.compare(minimal_legal_expectation(query), record)
    await env.finish()
    assert tx.finished and tx.state == "finished"


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_expected_precision_is_independent_of_sampled_width(uca_tlb_env):
    """Expectation widths stay at specification precision, not sampled width."""
    env = uca_tlb_env
    env.coverage = TlbCoverage(capture=False)
    await env.reset(config=MINIMAL_LEGAL_CONFIG)
    query = minimal_legal_query()
    expectation = minimal_legal_expectation(query)
    record = await env.send_query(query=query)
    assert record.widths["io_requestor_0_resp_bits_paddr_0"] == 48
    assert expectation.spec_widths["io_requestor_0_resp_bits_paddr_0"] == 48
    high_bit = env.make_expectation(
        {"io_requestor_0_resp_bits_paddr_0": 1 << 47}
    )
    assert high_bit.spec_widths["io_requestor_0_resp_bits_paddr_0"] == 48
    trimmed = replace(
        record, widths={**record.widths, "io_requestor_0_resp_bits_paddr_0": 40}
    )
    assert trimmed.widths["io_requestor_0_resp_bits_paddr_0"] == 40
    assert expectation.spec_widths["io_requestor_0_resp_bits_paddr_0"] == 48
    env.compare(expectation, record)
    await env.finish()
