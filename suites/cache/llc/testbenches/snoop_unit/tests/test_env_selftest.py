"""Environment self-checks for llc/snoop_unit.

These nodes verify the real driver/monitor/oracle/comparator/coverage wiring,
not DUT functional scenarios.  Every check is marked ``selftest`` (so its hits
do not enter formal DUT coverage) and ``envcheck`` (environment self-check).
Each negative control is derived from one legal positive sample and changes a
single constrained observation, and the test itself must PASS.
"""

import dataclasses

import pytest
from toffee import Scoreboard, ScoreboardMismatch

from suites.cache.llc.testbenches.snoop_unit.coverage import CoverageModel
from suites.cache.llc.testbenches.snoop_unit import env as env_module
from suites.cache.llc.testbenches.snoop_unit.env import (
    INPUT_WIDTHS,
    OUTPUT_WIDTHS,
    CycleFrame,
    CycleSnapshot,
    IncompleteTransactionError,
    OutputSnapshot,
    ReferenceModel,
    Request,
    RespInfo,
    SnoopUnitChecker,
    SnoopUnitEnvironmentError,
    build_coverage_snapshot,
    compare_output_snapshot,
    zero_resp_info,
)


REQUEST_A = Request(
    set=0x1A2B,
    bank=0b10,
    tag=0x4C5D6E7,
    repl_snp=1,
    snp_vec_0=1,
    txn_id=0x321,
    chi_opcode=0x26,
    ret_to_src=1,
)

REQUEST_B = Request(
    set=0x0555,
    bank=0b01,
    tag=0x1234567,
    repl_snp=0,
    snp_vec_0=0,
    txn_id=0x777,
    chi_opcode=0x07,
    ret_to_src=0,
)


class _ControlledWord:
    """A minimal LogicValue-shaped word for controlled width self-checks."""

    def __init__(self, value: int, width: int):
        self._value = value
        self.width = width

    def as_int(self) -> int:
        return self._value


def _exported_request(request: Request) -> tuple[int, ...]:
    return (
        request.set,
        request.bank,
        request.tag,
        request.snp_vec_0,
        request.txn_id,
        request.chi_opcode,
        request.ret_to_src,
    )


def _exported_output(output: OutputSnapshot) -> tuple[int, ...]:
    return (
        output.set,
        output.bank,
        output.tag,
        output.snp_vec_0,
        output.txn_id,
        output.chi_opcode,
        output.ret_to_src,
    )


def _expected_bypass_output(request: Request) -> OutputSnapshot:
    """Independent O-HIST/O-OUT expectation for one no-dependency bypass."""
    return OutputSnapshot(
        valid=1,
        set=request.set,
        bank=request.bank,
        tag=request.tag,
        snp_vec_0=request.snp_vec_0,
        txn_id=request.txn_id,
        fwd_nid=0,
        fwd_txn_id=0,
        chi_opcode=request.chi_opcode,
        ret_to_src=request.ret_to_src,
        do_not_go_to_sd=1,
    )


def _point_counts(report: dict) -> dict[str, int]:
    counts: dict[str, int] = {}
    for point in report.get("points", []):
        counts.update(point.get("counts", {}))
    return counts


def _observed_records(snoop_unit_env) -> list[tuple]:
    return [
        (
            event.uid,
            (
                event.payload.set,
                event.payload.bank,
                event.payload.tag,
                event.payload.snp_vec_0,
                event.payload.txn_id,
                event.payload.chi_opcode,
                event.payload.ret_to_src,
            ),
        )
        for event in snoop_unit_env.handshakes
    ]


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_snapshot_full_vector_positive_and_single_deviation(snoop_unit_env):
    """Accept one independently expected bypass and reject one-bit deviations."""
    reset_results = await snoop_unit_env.reset()
    assert len(reset_results) == 1
    assert reset_results[0].actual_output.valid == 0

    result = await snoop_unit_env.offer(REQUEST_A, out_ready=1)
    expected = _expected_bypass_output(REQUEST_A)

    # Positive sample: driver, pre-edge sampler, oracle and comparator agree.
    assert result.frame.request == REQUEST_A
    assert result.actual_output == expected
    assert result.prediction.output == expected
    assert result.prediction.bypass_handshake
    assert result.handshake is not None
    assert result.handshake.uid == result.prediction.offer_uid
    assert _exported_output(result.actual_output) == _exported_request(REQUEST_A)
    compare_output_snapshot(
        result.cycle_index, expected=expected, actual=result.actual_output
    )

    # Sampling-width metadata matches the specification and this binding.
    assert dict(result.snapshot.input_widths) == {
        name: width for name, width in INPUT_WIDTHS.items() if name != "clock"
    }
    assert dict(result.snapshot.output_widths) == OUTPUT_WIDTHS
    assert result.snapshot.clock_width == 1
    assert result.snapshot.clock in (0, 1)

    # Same input, same expected, same comparison path; flip one field at a time.
    deviations = {
        "valid": 0,
        "set": result.actual_output.set ^ (1 << 12),
        "bank": result.actual_output.bank ^ 0b01,
        "tag": result.actual_output.tag ^ (1 << 26),
        "snp_vec_0": result.actual_output.snp_vec_0 ^ 1,
        "txn_id": result.actual_output.txn_id ^ (1 << 11),
        "fwd_nid": result.actual_output.fwd_nid ^ 1,
        "fwd_txn_id": result.actual_output.fwd_txn_id ^ 1,
        "chi_opcode": result.actual_output.chi_opcode ^ (1 << 6),
        "ret_to_src": result.actual_output.ret_to_src ^ 1,
        "do_not_go_to_sd": 0,
    }
    for field, value in deviations.items():
        wrong = dataclasses.replace(result.actual_output, **{field: value})
        assert wrong != expected
        with pytest.raises(ScoreboardMismatch, match="snoop_unit.cycle"):
            compare_output_snapshot(
                result.cycle_index, expected=expected, actual=wrong
            )

    summary = await snoop_unit_env.finish()
    assert summary.offered == 1
    assert summary.accepted == 1
    assert summary.completed == 1
    assert summary.outstanding == 0


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_width_control_and_restored_bit_comparison():
    """Spec-width controlled snapshot accepts; missing width or MSB flip fails."""
    values = {
        "io_out_valid": 1,
        "io_out_bits_set": 0x1A2B,
        "io_out_bits_bank": 0b10,
        "io_out_bits_tag": (1 << 26) | 0x12345,
        "io_out_bits_snpVec_0": 1,
        "io_out_bits_txnID": 0x321,
        "io_out_bits_fwdNID": 0,
        "io_out_bits_fwdTxnID": 0,
        "io_out_bits_chiOpcode": 0x26,
        "io_out_bits_retToSrc": 1,
        "io_out_bits_doNotGoToSD": 1,
    }
    bundle_value = {
        pin: _ControlledWord(values[pin], width)
        for pin, width in OUTPUT_WIDTHS.items()
    }
    actual = OutputSnapshot.from_bundle_value(
        bundle_value, expected_widths=OUTPUT_WIDTHS
    )
    expected = OutputSnapshot(
        valid=1,
        set=0x1A2B,
        bank=0b10,
        tag=(1 << 26) | 0x12345,
        snp_vec_0=1,
        txn_id=0x321,
        fwd_nid=0,
        fwd_txn_id=0,
        chi_opcode=0x26,
        ret_to_src=1,
        do_not_go_to_sd=1,
    )
    compare_output_snapshot(0, expected=expected, actual=actual)

    # Trimming the readable width must fail independently of value comparison.
    narrowed = dict(bundle_value)
    narrowed["io_out_bits_tag"] = _ControlledWord(
        values["io_out_bits_tag"] & ((1 << 26) - 1), 26
    )
    with pytest.raises(SnoopUnitEnvironmentError, match="io_out_bits_tag"):
        OutputSnapshot.from_bundle_value(
            narrowed, expected_widths=OUTPUT_WIDTHS
        )

    # With the full width restored, flipping only the restored MSB is caught
    # at the same field-comparison path.
    restored_bit_flip = dataclasses.replace(
        actual, tag=actual.tag & ~(1 << 26)
    )
    with pytest.raises(ScoreboardMismatch, match="snoop_unit.cycle"):
        compare_output_snapshot(0, expected=expected, actual=restored_bit_flip)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_finish_negative_outstanding_and_positive_settled(snoop_unit_env):
    """finish rejects unresolved accepted work without adding responses/cycles."""
    await snoop_unit_env.reset()
    accepted = await snoop_unit_env.offer(REQUEST_A, out_ready=0)
    assert accepted.prediction.alloc
    assert not accepted.prediction.bypass_handshake
    assert accepted.handshake is None
    assert accepted.actual_output.valid == 1
    assert _exported_output(accepted.actual_output) == _exported_request(REQUEST_A)

    cycle_count = snoop_unit_env.cycle_index
    result_count = len(snoop_unit_env.results)
    with pytest.raises(IncompleteTransactionError, match="outstanding"):
        await snoop_unit_env.finish()
    assert snoop_unit_env.cycle_index == cycle_count
    assert len(snoop_unit_env.results) == result_count

    pending = snoop_unit_env.ledger_summary()
    assert pending.outstanding == 1
    assert pending.outstanding_uids == (accepted.prediction.offer_uid,)

    issued = await snoop_unit_env.idle(out_ready=1)
    assert issued.handshake is not None
    assert issued.handshake.uid == accepted.prediction.offer_uid
    assert issued.handshake.source == "buffer"
    assert issued.prediction.output_source == "buffer"
    assert _exported_output(issued.actual_output) == _exported_request(REQUEST_A)

    summary = await snoop_unit_env.finish()
    assert summary.offered == 1
    assert summary.accepted == 1
    assert summary.completed == 1
    assert summary.outstanding == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_same_cycle_issue_and_accept_identity_controls(snoop_unit_env):
    """One snapshot carries old-entry completion plus new-entry acceptance."""
    await snoop_unit_env.reset()
    buffered = await snoop_unit_env.offer(REQUEST_A, out_ready=0)
    assert buffered.prediction.alloc
    assert buffered.handshake is None

    concurrent = await snoop_unit_env.offer(REQUEST_B, out_ready=1)
    assert concurrent.prediction.offer_uid == buffered.prediction.offer_uid + 1
    assert concurrent.prediction.alloc
    assert concurrent.prediction.arb_grant
    assert concurrent.handshake is not None
    assert concurrent.handshake.uid == buffered.prediction.offer_uid
    assert concurrent.handshake.source == "buffer"
    assert concurrent.frame.request == REQUEST_B
    assert _exported_output(concurrent.actual_output) == _exported_request(REQUEST_A)

    final_issue = await snoop_unit_env.idle(out_ready=1)
    assert final_issue.handshake is not None
    assert final_issue.handshake.uid == concurrent.prediction.offer_uid
    assert _exported_output(final_issue.actual_output) == _exported_request(REQUEST_B)

    expected_records = [
        (buffered.prediction.offer_uid, _exported_request(REQUEST_A)),
        (concurrent.prediction.offer_uid, _exported_request(REQUEST_B)),
    ]
    observed_records = _observed_records(snoop_unit_env)
    assert observed_records == expected_records
    Scoreboard("selftest.identity").check(
        expected=expected_records, actual=observed_records
    )

    # Same number of records with swapped attribution and with duplication.
    swapped = [observed_records[1], observed_records[0]]
    with pytest.raises(ScoreboardMismatch, match="selftest.identity"):
        Scoreboard("selftest.identity").check(
            expected=expected_records, actual=swapped
        )
    duplicated = [observed_records[0], observed_records[0]]
    with pytest.raises(ScoreboardMismatch, match="selftest.identity"):
        Scoreboard("selftest.identity").check(
            expected=expected_records, actual=duplicated
        )

    summary = await snoop_unit_env.finish()
    assert summary.offered == 2
    assert summary.accepted == 2
    assert summary.completed == 2
    assert summary.unaccepted == 0
    assert summary.outstanding == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_coverage_classification_and_comparator_independence(snoop_unit_env):
    """Coverage classification and full-value comparison are both observed."""
    await snoop_unit_env.reset()
    result = await snoop_unit_env.offer(REQUEST_A, out_ready=1)
    coverage_snapshot = build_coverage_snapshot(result.snapshot, result.prediction)

    assert coverage_snapshot["bypass_route"] == "bypass_handshake"
    assert coverage_snapshot["bypass_replsnp"] == 1
    assert coverage_snapshot["bypass_dep_match"] == "none"
    assert coverage_snapshot["io_out_valid"] == 1
    assert coverage_snapshot["io_out_ready"] == 1
    assert coverage_snapshot["issue_valid_ready"] == "valid_ready1"
    assert coverage_snapshot["issue_source"] == "bypass"
    assert coverage_snapshot["out_valid_ready"] == "valid_ready1"
    assert coverage_snapshot["out_source"] == "bypass"
    assert coverage_snapshot["out_const_fields"] == "zero_fwd_one_dnsd"

    bypass_counts = _point_counts(snoop_unit_env.coverage.bypass.report())
    assert bypass_counts.get("bypass_handshake") == 1
    assert bypass_counts.get("replsnp1") == 1
    issue_counts = _point_counts(snoop_unit_env.coverage.buffer_issue.report())
    assert issue_counts.get("valid_ready1") == 1
    assert issue_counts.get("bypass") == 1
    out_counts = _point_counts(snoop_unit_env.coverage.out_handshake.report())
    assert out_counts.get("valid_ready1") == 1
    assert out_counts.get("bypass") == 1
    assert out_counts.get("zero_fwd_one_dnsd") == 1

    # Flip only the output tag MSB: classification still runs without source
    # credit, and the full-vector comparator rejects the deviation itself.
    wrong_output = dataclasses.replace(
        result.actual_output, tag=result.actual_output.tag ^ (1 << 26)
    )
    wrong_snapshot = dataclasses.replace(result.snapshot, outputs=wrong_output)
    wrong_coverage = build_coverage_snapshot(wrong_snapshot, result.prediction)
    assert wrong_coverage["io_out_valid"] == 1
    assert wrong_coverage["issue_source"] == "unclassified"
    assert wrong_coverage["out_source"] == "unclassified"

    auxiliary = CoverageModel(capture=False)
    auxiliary.sample_cycle(wrong_coverage)
    assert _point_counts(auxiliary.buffer_issue.report()).get("bypass", 0) == 0

    with pytest.raises(ScoreboardMismatch, match="snoop_unit.cycle"):
        compare_output_snapshot(
            result.cycle_index,
            expected=result.prediction.output,
            actual=wrong_output,
        )

    # The wired observer path updates the ledger first, then rejects the wrong
    # sample at the comparator, so coverage classification cannot mask it.
    bad_checker = SnoopUnitChecker()
    with pytest.raises(ScoreboardMismatch, match="snoop_unit.cycle"):
        bad_checker.observe(
            result.cycle_index,
            wrong_snapshot,
            result.prediction,
            wrong_coverage,
        )

    positive_checker = SnoopUnitChecker()
    handshake = positive_checker.observe(
        result.cycle_index,
        result.snapshot,
        result.prediction,
        coverage_snapshot,
    )
    assert handshake is not None
    positive_summary = positive_checker.ledger_summary()
    assert positive_summary.offered == 1
    assert positive_summary.accepted == 1
    assert positive_summary.completed == 1
    assert positive_summary.outstanding == 0

    summary = await snoop_unit_env.finish()
    assert summary.completed == 1
    assert summary.outstanding == 0


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_dependency_opcode_classification_matches_formal_bins():
    """Every legal match opcode and one negative control hit exact formal bins."""
    request = REQUEST_A
    cases = (
        (0x26, "match_0x26"),
        (0x07, "match_0x07"),
        (0x0C, "match_0x0c"),
        (0x01, "nomatch_opcode"),
    )
    auxiliary = CoverageModel(capture=False)

    for index, (opcode, expected_bin) in enumerate(cases):
        table = list(zero_resp_info())
        table[0] = RespInfo(
            valid=1,
            set=request.set,
            tag=request.tag,
            opcode=opcode,
            req_id=0x700 + index,
            w_compack=0,
        )
        frame = CycleFrame(
            valid=1,
            request=request,
            out_ready=1,
            resp_info=tuple(table),
        )
        model = ReferenceModel()
        prediction = model.process_cycle(frame, 0)
        snapshot = CycleSnapshot(
            inputs=frame.to_input_values(),
            outputs=prediction.output,
            input_widths=INPUT_WIDTHS,
            output_widths=OUTPUT_WIDTHS,
        )
        coverage_snapshot = build_coverage_snapshot(snapshot, prediction)

        assert coverage_snapshot["dep_match_outcome"] == expected_bin
        auxiliary.sample_cycle(coverage_snapshot)

    counts = _point_counts(auxiliary.dep_match.report())
    for _, expected_bin in cases:
        assert counts.get(expected_bin, 0) == 1
    assert counts.get("single_match", 0) == 3


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.parametrize("mode", ["normal", "exception"])
async def test_env_releases_execution_and_backend(snoop_unit_native_dut, monkeypatch, mode):
    """Normal and exceptional exits both close Execution then backend."""
    real_backend_cls = env_module.XCommClockBackend
    created = []

    class TrackingBackend(real_backend_cls):
        instances = created

        def __init__(self, clock):
            super().__init__(clock)
            self.close_calls = 0
            TrackingBackend.instances.append(self)

        def close(self):
            self.close_calls += 1
            return super().close()

    monkeypatch.setattr(env_module, "XCommClockBackend", TrackingBackend)

    if mode == "normal":
        environment = env_module.SnoopUnitEnv(snoop_unit_native_dut)
        await environment.open()
        assert environment.is_open
        await environment.reset()
        assert environment.cycle_index == 1
        await environment.close()
        assert not environment.is_open
        assert environment.execution is None
        assert environment.backend is None
    else:
        with pytest.raises(RuntimeError, match="selftest-cleanup"):
            async with env_module.SnoopUnitEnv(snoop_unit_native_dut) as environment:
                await environment.reset()
                assert environment.is_open
                raise RuntimeError("selftest-cleanup")
        assert not environment.is_open
        assert environment.execution is None
        assert environment.backend is None

    assert len(created) == 1
    assert created[0].close_calls == 1
