"""Positive and fault-injected controls for the RXDAT verification environment."""

from dataclasses import asdict, replace

import pytest
from toffee.backend import MemoryBackend

from suites.cache.l2.testbenches.rxdat.checker import RxdatChecker, check_line_completion
from suites.cache.l2.testbenches.rxdat.coverage import CoverageSelection, ProtocolApplicability
from suites.cache.l2.testbenches.rxdat.env import RxdatAgent
from suites.cache.l2.testbenches.rxdat.env.monitor import RxdatMonitor
from suites.cache.l2.testbenches.rxdat.transactions import DatBeat, LineHalf, ResponseError, WindowKey


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


def dat_beat():
    # Even-indexed bytes have odd population; odd-indexed bytes have even population.
    # These literal inputs independently exercise the parity and wide-data path.
    return DatBeat(
        valid=1, txn_id=0xB83, home_nid=0x6C1, opcode=0xD, resp_err=0, resp=6,
        db_id=0xDA6, data_id=LineHalf.LOW, trace_tag=1,
        data=int.from_bytes(bytes([0x80, 0xC0]) * 16, "little"),
        data_check=0xAAAAAAAA, poison=0,
    )


async def test_adjacent_windows_capture_both_lanes(rxdat_env):
    low = dat_beat()
    high = replace(
        low, data_id=LineHalf.HIGH, txn_id=0x183, opcode=0x2, trace_tag=0,
        data=int.from_bytes(bytes([0x11, 0xA1]) * 16, "little"), data_check=0x55555555,
    )
    first = await rxdat_env.exchange(low, source_id="low")
    second = await rxdat_env.exchange(high, source_id="high")
    idle = await rxdat_env.idle()
    rxdat_env.finish()

    assert first.key == WindowKey(1, "low", 0xB83)
    assert second.key == WindowKey(2, "high", 0x183)
    assert first.input == low
    assert second.input == high
    assert (first.response.valid, first.refill.valid, first.response.last, first.refill.beat_mask) == (1, 1, 0, 1)
    assert (second.response.valid, second.refill.valid, second.response.last, second.refill.beat_mask) == (1, 1, 1, 2)
    assert first.response.mshr_id == second.refill.mshr_id == 0x83
    assert first.response.corrupt == second.response.corrupt == 0
    assert (first.refill.low_data, first.refill.high_data) == (low.data, low.data)
    assert (second.refill.low_data, second.refill.high_data) == (high.data, high.data)
    assert (idle.response.valid, idle.refill.valid) == (0, 0)


def change_observation(window, fault):
    if fault == "misaligned":
        return replace(window, key=replace(window.key, ordinal=window.key.ordinal - 1))
    if fault == "stale-input":
        return replace(window, input=replace(window.input, txn_id=window.input.txn_id ^ 0x100))
    if fault == "missing-response":
        return replace(window, response=replace(window.response, valid=0))
    if fault == "extra-response":
        return replace(window, response=replace(window.response, valid=1))
    if fault == "missing-refill":
        return replace(window, refill=replace(window.refill, valid=0))
    if fault == "extra-refill":
        return replace(window, refill=replace(window.refill, valid=1))
    if fault == "changed-parity-result":
        return replace(window, response=replace(window.response, corrupt=0))
    if fault == "wrong-refill-half":
        return replace(window, refill=replace(window.refill, high_data=window.refill.high_data ^ (1 << 255)))
    raise ValueError(f"unknown environment control {fault}")


@pytest.mark.parametrize(("fault", "expected_error"), [
    ("misaligned", "misaligned RXDAT observation"),
    ("stale-input", r"input\.txn_id field mismatch"),
    ("missing-response", r"response\.valid missing"),
    ("extra-response", r"response\.valid extra"),
    ("missing-refill", r"refill\.valid missing"),
    ("extra-refill", r"refill\.valid extra"),
    ("changed-parity-result", r"response\.corrupt field mismatch"),
    ("wrong-refill-half", r"refill\.high_data field mismatch"),
], ids=[
    "misaligned", "stale-input", "missing-response", "extra-response",
    "missing-refill", "extra-refill", "changed-parity-result", "wrong-refill-half",
])
async def test_checker_rejects_single_observation_fault(rxdat_native_dut, monkeypatch, fault, expected_error):
    beat = dat_beat()
    if fault == "extra-response":
        beat = replace(beat, data_id=1)  # Structural write-only window.
    elif fault == "extra-refill":
        beat = DatBeat.idle()
    elif fault == "changed-parity-result":
        beat = replace(beat, data_check=beat.data_check ^ 1)

    structural = fault in ("extra-response", "changed-parity-result")
    real_capture = RxdatMonitor.capture
    async with RxdatAgent(rxdat_native_dut, capture_coverage=False) as agent:
        baseline = await agent.exchange(beat, source_id="positive-control", structural=structural)
        if fault == "changed-parity-result":
            assert baseline.response.corrupt == 1
        with monkeypatch.context() as patches:
            def corrupt_capture(monitor, key):
                return change_observation(real_capture(monitor, key), fault)

            patches.setattr(RxdatMonitor, "capture", corrupt_capture)
            with pytest.raises(AssertionError, match=expected_error):
                await agent.exchange(beat, source_id="negative-control", structural=structural)


@pytest.mark.parametrize(
    ("data_id", "resp_err", "diagnostic", "valids", "mask", "corrupt"),
    [
        pytest.param(1, ResponseError.OK, "data_id=01", (0, 1), 0, None, id="data-id-01"),
        pytest.param(3, ResponseError.OK, "data_id=11", (0, 1), 0, None, id="data-id-11"),
        pytest.param(0, ResponseError.EXOK, "resp_err=EXOK", (1, 1), 1, 0, id="exok"),
        pytest.param(0, ResponseError.DERR, "resp_err=DERR", (1, 1), 1, 1, id="derr"),
        pytest.param(0, ResponseError.NDERR, "resp_err=NDERR", (1, 1), 1, 1, id="nderr"),
    ],
)
async def test_outside_normal_subset_requires_structural_mode(
    rxdat_env, data_id, resp_err, diagnostic, valids, mask, corrupt
):
    beat = replace(dat_beat(), data_id=data_id, resp_err=resp_err)
    with pytest.raises(ValueError, match=diagnostic):
        await rxdat_env.exchange(beat)

    observed = await rxdat_env.exchange(beat, source_id="structural-control", structural=True)
    assert observed.key == WindowKey(1, "structural-control", beat.txn_id)
    assert observed.input == beat
    assert (observed.response.valid, observed.refill.valid) == valids
    assert observed.refill.beat_mask == mask
    assert (observed.refill.low_data, observed.refill.high_data) == (beat.data, beat.data)
    if observed.response.valid:
        assert (observed.response.resp_err, observed.response.corrupt) == (resp_err, corrupt)
    await rxdat_env.idle()
    rxdat_env.finish()


async def test_rejects_invalid_transaction_arguments_without_opening_window(rxdat_env):
    beat = dat_beat()
    malformed = asdict(beat)
    del malformed["txn_id"]
    with pytest.raises(TypeError, match="txn_id"):
        DatBeat(**malformed)
    with pytest.raises(TypeError, match="txnID"):
        DatBeat(**asdict(beat), txnID=beat.txn_id)
    for name, value in (("valid", "X"), ("data", 1 << 256), ("txn_id", -1), ("poison", None)):
        with pytest.raises(ValueError, match=rf"{name} must be an unsigned"):
            replace(beat, **{name: value})

    with pytest.raises(TypeError, match="beat"):
        await rxdat_env.exchange()
    with pytest.raises(TypeError, match="source"):
        await rxdat_env.exchange(beat, source="unknown-key")
    with pytest.raises(TypeError, match="complete DatBeat"):
        await rxdat_env.exchange(malformed)
    with pytest.raises(TypeError, match="source_id"):
        await rxdat_env.exchange(beat, source_id=27)
    with pytest.raises(ValueError, match="source_id"):
        await rxdat_env.exchange(beat, source_id=" ")
    with pytest.raises(TypeError, match="structural"):
        await rxdat_env.exchange(beat, structural="yes")
    with pytest.raises(TypeError, match="CoverageSelection"):
        await rxdat_env.exchange(beat, coverage={"checkpoint_id": "CP-BEAT"})
    with pytest.raises(ValueError, match="unmapped checkpoint"):
        CoverageSelection("S-BEAT", "CP-UNKNOWN")
    with pytest.raises(ValueError, match="is not bound"):
        CoverageSelection("S-UNKNOWN", "CP-BEAT")
    with pytest.raises(ValueError, match="endpoint_history"):
        ProtocolApplicability(endpoint_history=" ")
    with pytest.raises(TypeError, match="ProtocolApplicability"):
        CoverageSelection("S-BEAT", "CP-BEAT", applicability={})
    selection = CoverageSelection(
        "S-BEAT", "CP-BEAT", ProtocolApplicability(endpoint_history="selftest-placeholder")
    )
    with pytest.raises(ValueError, match="cannot claim protocol applicability"):
        await rxdat_env.exchange(beat, structural=True, coverage=selection)

    observed = await rxdat_env.exchange(beat)
    assert observed.key == WindowKey(1, "window-1", beat.txn_id)
    assert (observed.response.valid, observed.refill.valid) == (1, 1)

    inactive = replace(beat, valid=0, data_id=3, resp_err=ResponseError.NDERR)
    withdrawn = await rxdat_env.exchange(inactive)
    assert withdrawn.input == inactive
    assert (withdrawn.response.valid, withdrawn.refill.valid) == (0, 0)
    await rxdat_env.idle()
    rxdat_env.finish()


async def test_finish_requires_explicit_withdrawal(rxdat_env):
    await rxdat_env.exchange(dat_beat())
    with pytest.raises(AssertionError, match="explicitly observed inactive terminal window"):
        rxdat_env.finish()
    idle = await rxdat_env.idle()
    assert (idle.response.valid, idle.refill.valid) == (0, 0)
    rxdat_env.finish()
    rxdat_env.finish()  # Also invoked by fixture teardown after a passing body.
    with pytest.raises(RuntimeError, match="does not have an active"):
        await rxdat_env.exchange(dat_beat())


async def test_checker_rejects_missing_window_and_duplicate_observation(rxdat_env):
    beat = dat_beat()
    observed = await rxdat_env.exchange(beat)
    await rxdat_env.idle()
    checker = RxdatChecker()
    key = replace(observed.key, ordinal=0)
    checker.expect(key, beat)
    with pytest.raises(AssertionError, match="unfinished RXDAT observation"):
        checker.finish()

    observed = replace(observed, key=key)
    assert checker.observe(observed) == ()
    with pytest.raises(AssertionError, match="duplicate RXDAT observation"):
        checker.observe(observed)


async def test_coverage_uses_real_comparison_without_formal_credit(rxdat_env):
    selection = CoverageSelection("S-BEAT", "CP-BEAT")
    beat = dat_beat()
    observed = await rxdat_env.exchange(beat, source_id="covered-control", coverage=selection)
    evidence = rxdat_env.last_coverage
    assert evidence.stimulus_id == "covered-control:1"
    assert evidence.comparison_performed and evidence.comparison_passed is True
    assert (evidence.sampled_point, evidence.submitted_value) == ("CP-BEAT", 0)
    response, refill = evidence.observed_value
    assert response.fields["mshrId"] == observed.response.mshr_id
    assert refill.fields["beatMask"] == observed.refill.beat_mask
    local_group = rxdat_env._coverage.groups["G-BEAT"]
    assert local_group.point_coverage("CP-BEAT") == 50
    assert local_group.point_coverage("X-BEAT-POSITION-VALID") == 50
    assert local_group.point_coverage("CP-PARENT-ACCEPT") == 0
    await rxdat_env.idle()


async def test_cleanup_releases_execution_and_preserves_body_error(rxdat_native_dut, monkeypatch):
    closed = []
    real_close = MemoryBackend.close

    def track_close(backend):
        closed.append(backend)
        real_close(backend)

    monkeypatch.setattr(MemoryBackend, "close", track_close)
    failed_agent = RxdatAgent(rxdat_native_dut, capture_coverage=False)
    with pytest.raises(ValueError, match="controlled body error"):
        async with failed_agent:
            await failed_agent.exchange(dat_beat())
            raise ValueError("controlled body error")
    assert len(closed) == 1
    with pytest.raises(RuntimeError, match="does not have an active"):
        await failed_agent.idle()

    # Rebinding the same simulator proves the failed session released its claim.
    async with RxdatAgent(rxdat_native_dut, capture_coverage=False) as recovered:
        await recovered.exchange(dat_beat())
        await recovered.idle()
        recovered.finish()
    assert len(closed) == 2 and closed[0] is not closed[1]


async def test_unverified_protocol_credit_is_atomic(rxdat_env):
    """Selftest only. Both the agent and direct sampler must reject before counting."""
    beat = dat_beat()
    placeholder = "selftest-placeholder"
    history = ProtocolApplicability(endpoint_history=placeholder)
    both = ProtocolApplicability(placeholder, placeholder, placeholder)
    attempts = (
        CoverageSelection("S-LINE-POS", "CP-CHI-LINE", history),
        CoverageSelection("S-RESPERR-OK", "CP-CHI-RESPERR", history),
        CoverageSelection("S-CHI-DATACHECK", "CP-CHI-DATACHECK", replace(history, data_check_binding=placeholder)),
        CoverageSelection("S-CHI-POISON", "CP-CHI-POISON", both),
        # A suppressed primary previously still allowed the corrupt cross.
        CoverageSelection("S-PARENT-RESP", "CP-PARENT-RESP", both),
    )
    groups = rxdat_env._coverage.groups
    for selection in attempts:
        with pytest.raises(ValueError, match="unreviewed endpoint history"):
            await rxdat_env.exchange(beat, coverage=selection)
    for feature in ("data_check_binding", "poison_binding"):
        orphan = ProtocolApplicability(**{feature: placeholder})
        with pytest.raises(ValueError, match="requires endpoint history"):
            await rxdat_env.exchange(beat, coverage=replace(attempts[0], applicability=orphan))

    # A real compared window without any claim still earns local coverage.
    local = CoverageSelection("S-BEAT", "CP-BEAT")
    observed = await rxdat_env.exchange(beat, coverage=local)
    assert observed.key == WindowKey(1, "window-1", beat.txn_id)
    assert observed.input == beat
    assert (observed.response.valid, observed.refill.valid, observed.response.corrupt) == (1, 1, 0)
    assert rxdat_env.last_coverage.comparison_passed
    assert rxdat_env.last_coverage.sampled_point == "CP-BEAT"
    assert groups["G-BEAT"].point_coverage("CP-BEAT") == 50
    assert groups["G-BEAT"].point_coverage("X-BEAT-POSITION-VALID") == 50
    for selection in attempts:
        with pytest.raises(ValueError, match="unreviewed endpoint history"):
            rxdat_env._coverage.observe(beat, observed, selection, matched=True)
    stale = replace(observed, input=replace(beat, txn_id=beat.txn_id ^ 0x100))
    with pytest.raises(ValueError, match="changed input window"):
        rxdat_env._coverage.observe(beat, stale, attempts[0], matched=False)

    # Retain the same clean leaf input in structural mode, without H/D/P.
    checked = await rxdat_env.exchange(
        beat, structural=True, coverage=CoverageSelection("S-CHECK-PINS", "CP-CHECK-PINS")
    )
    assert checked.key.ordinal == 2
    assert (checked.input, checked.response, checked.refill) == (beat, observed.response, observed.refill)
    assert rxdat_env.last_coverage.sampled_point == "CP-CHECK-PINS"
    assert groups["G-CHECK"].point_coverage("CP-CHECK-PINS") == 50
    assert groups["G-BEAT"].point_coverage("CP-CHI-LINE") == 0
    for point in ("CP-CHI-RESPERR", "CP-CHI-DATACHECK", "CP-CHI-POISON", "X-CORRUPT-APPLICABLE-SOURCES"):
        assert groups["G-CHECK"].point_coverage(point) == 0
    idle = await rxdat_env.idle()
    assert (idle.response.valid, idle.refill.valid) == (0, 0)
    rxdat_env.finish()


def _reject_incomplete_lines(history):
    """Mutate only the observed transactions, leaving both witnesses intact."""
    def check(requests, returns):
        check_line_completion(requests, returns, history.source, history.req_edge, history.last_edge)

    requests, replies = history.requests, history.returns
    with pytest.raises(AssertionError, match="Get count"):
        check((), replies)
    with pytest.raises(AssertionError, match="Get acceptance"):
        check((replace(requests[0], ready=0),), replies)
    for wrong in (replies[:1], replies[1:], replies + replies[:1]):
        with pytest.raises(AssertionError, match="D count"):
            check(requests, wrong)
    first, second = replies
    with pytest.raises(AssertionError, match="D acceptance 1"):
        check(requests, (first, replace(second, edge=first.edge)))
    with pytest.raises(AssertionError, match="D data at beat 0"):
        check(requests, (replace(first, data=second.data), replace(second, data=first.data)))
    for index, reply in enumerate(replies):
        for field, reason in (("lane", "lane"), ("source", "source"), ("size", "size"),
                              ("valid", "acceptance"), ("ready", "acceptance"),
                              ("opcode", "status"), ("denied", "status"), ("corrupt", "status"),
                              ("data", "data")):
            changed = list(replies)
            changed[index] = replace(reply, **{field: getattr(reply, field) ^ 1})
            with pytest.raises(AssertionError, match=f"D {reason}"):
                check(requests, changed)


def test_ordinary_history_observations():
    from suites.cache.l2.testbenches.rxdat.coverage import RxdatCoverage, require_protocol_evidence
    from suites.cache.l2.testbenches.rxdat.env.replay import histories

    original, control = histories()
    for history in (original, control):
        print(history.name, "MSHR", history.lifetime, "ack", history.acks,
              "other writes", history.other_writes)
        print(history.name, history.requests, history.returns, "last edge", history.last_edge)
        completion = check_line_completion(history.requests, history.returns, history.source,
                                           history.req_edge, history.last_edge)
        assert completion == history.returns[-1].edge
        _reject_incomplete_lines(history)
        claim = ProtocolApplicability(endpoint_history=f"operator_inputs/llc-ordinary-dat-20261211/{history.name}.json")
        assert history.request >> 15 & 0x7FF == history.request >> 26 & 0xFFF == 0
        assert history.lifetime == ((0, 0), (2131, 1), (2163, 0))
        assert not history.other_writes
        assert len(history.writes) == len(history.returns) == 2
        assert len(history.acks) == 1
        rows = zip(history.emitted, history.replayed, history.source,
                   history.writes, history.returns, strict=True)
        for index, (raw, (edge, word), expected, write, returned) in enumerate(rows):
            assert raw >> 4 & 0x7FF == 0x080
            assert raw ^ word == (0 if history is original else 0x800)
            assert word >> 15 & 0x7FF == 2
            assert word >> 26 & 0xFFF == 0
            assert word >> 79 & 3 == 2 * index
            assert word >> 130 & ((1 << 256) - 1) == expected
            assert write.edge == edge + 2
            assert (write.slot, write.mask) == (0, 1 << index)
            assert write.response == (1, 1, 2 * index, index)
            assert write.halves == (expected, expected)
            assert write.before[index] != expected
            print(history.name, "write", write.edge, write.slot, write.mask, write.response,
                  "before", tuple(hex(x) for x in write.before), "after", tuple(hex(x) for x in write.after))
            reason = (r"TgtID differs from ReadReq identity at DataIDs \[0, 2\]" if history is original
                      else f"diagnostic target control at DataID {2 * index} ")
            with pytest.raises(ValueError, match=reason):
                require_protocol_evidence(
                    claim, f"{history.name}:{edge}", "S-LINE-POS", "CP-CHI-LINE",
                    RxdatCoverage.input_fields(history.beats[index]),
                )
            updated = list(write.before)
            updated[index] = expected
            assert write.after == tuple(updated)
            assert write.edge < history.acks[0][0] < returned.edge
        assert history.writes[0].after == history.writes[1].before
        assert history.writes[1].after[:2] == history.source
    assert original.writes == control.writes
    assert original.requests == control.requests
    assert original.returns == control.returns
    assert original.acks == control.acks


async def test_replay_identity_cannot_authorize_leaf_coverage(rxdat_env, monkeypatch):
    """Both AXI R positions must match before rejection for the right reason."""
    low = DatBeat(
        valid=1, txn_id=0, home_nid=2, opcode=4, resp_err=0, resp=2, db_id=0,
        data_id=0, trace_tag=0, poison=0, data_check=0x49F7FF50,
        data=0x01030204060708091B1D21282A30FF0011553300050A0AB1CEFFE018BADC0102,
    )
    high = replace(
        low, data_id=2, data_check=0x0EB6187E,
        data=0xFDFE7F803030C3D6E7F8AFC0A7FF11234657E9E70549F7FDBADE8B4424009008,
    )
    prefix = "operator_inputs/llc-ordinary-dat-20261211/"
    line = CoverageSelection("S-LINE-POS", "CP-CHI-LINE")
    groups = rxdat_env._coverage.groups
    drives = []
    drive = rxdat_env._driver.drive

    def record_drive(beat):
        drives.append(beat)
        return drive(beat)

    monkeypatch.setattr(rxdat_env._driver, "drive", record_drive)
    for index, beat in enumerate((low, high)):
        claims = (
            ("observed-target", r"TgtID differs from ReadReq identity at DataIDs \[0, 2\]"),
            ("target-id-control", f"diagnostic target control at DataID {beat.data_id} "),
        )
        attempts = []
        for variant, reason in claims:
            claim = ProtocolApplicability(endpoint_history=prefix + variant + ".json")
            selection = replace(line, applicability=claim)
            attempts.append((selection, reason))
            with pytest.raises(ValueError, match=reason):
                await rxdat_env.exchange(beat, coverage=selection)
            for wrong in (replace(beat, txn_id=0x100), replace(beat, data_id=beat.data_id ^ 2),
                          replace(beat, data=beat.data ^ 1), replace(beat, data_check=beat.data_check ^ 1)):
                with pytest.raises(ValueError, match="does not match the recorded transaction"):
                    await rxdat_env.exchange(wrong, coverage=selection)
            assert drives == [low, high][:index]
            print(f"{variant} DataID={beat.data_id} rejected before drive, four mismatches distinguished")

        # Without the claim, the very same vector is a checkable leaf input.
        observed = await rxdat_env.exchange(beat, coverage=line)
        assert observed.key == WindowKey(index + 1, f"window-{index + 1}", 0)
        assert observed.input == beat
        assert (observed.response.valid, observed.response.last, observed.response.corrupt) == (1, index, 0)
        assert (observed.refill.valid, observed.refill.beat_mask) == (1, 1 << index)
        assert (observed.refill.low_data, observed.refill.high_data)[index] == beat.data
        assert rxdat_env.last_coverage.comparison_passed and rxdat_env.last_coverage.sampled_point is None
        before = {name: group.report() for name, group in groups.items()}
        for selection, reason in attempts:
            with pytest.raises(ValueError, match=reason):
                rxdat_env._coverage.observe(beat, observed, selection, matched=True)
        assert before == {name: group.report() for name, group in groups.items()}

    ordinary = dat_beat()
    observed = await rxdat_env.exchange(ordinary, coverage=line)
    assert drives == [low, high, ordinary]
    assert observed.key == WindowKey(3, "window-3", ordinary.txn_id)
    assert observed.input == ordinary and observed.refill.low_data == ordinary.data
    assert rxdat_env.last_coverage.comparison_passed and rxdat_env.last_coverage.sampled_point is None
    assert groups["G-BEAT"].point_coverage("CP-CHI-LINE") == 0
    assert groups["G-CHECK"].point_coverage("X-CORRUPT-APPLICABLE-SOURCES") == 0
    idle = await rxdat_env.idle()
    assert (idle.response.valid, idle.refill.valid) == (0, 0)
    rxdat_env.finish()


async def test_gap10_protocol_qualification_rejects_mismatches(rxdat_env, monkeypatch):
    from suites.cache.l2.testbenches.rxdat.coverage import (
        GAP10_DATACHECK, GAP10_HISTORY, GAP10_POISON_CLEAR, GAP10_SOURCE,
        RxdatCoverage, require_protocol_evidence,
    )
    from suites.cache.l2.testbenches.rxdat.env.replay import gap10_emission

    low, high = gap10_emission().beats
    claim = ProtocolApplicability(endpoint_history=GAP10_HISTORY)
    line = CoverageSelection("S-LINE-POS", "CP-CHI-LINE", claim)
    groups = rxdat_env._coverage.groups
    drives = []
    drive = rxdat_env._driver.drive

    def record_drive(beat):
        drives.append(beat)
        drive(beat)

    monkeypatch.setattr(rxdat_env._driver, "drive", record_drive)
    before = {name: group.report() for name, group in groups.items()}
    for wrong in (replace(low, txn_id=0x100), replace(low, trace_tag=1),
                  replace(low, data=low.data ^ 1), replace(low, data_check=low.data_check ^ 1)):
        with pytest.raises(ValueError, match="differs from the reviewed position or fields"):
            await rxdat_env.exchange(wrong, source_id=GAP10_SOURCE, coverage=line)

    with pytest.raises(ValueError, match="no reviewed window"):
        await rxdat_env.exchange(low, source_id="other-read", coverage=line)
    with pytest.raises(ValueError, match="requires the preceding compared low window"):
        await rxdat_env.exchange(high, source_id=GAP10_SOURCE, coverage=line)
    other_scenario = CoverageSelection("S-BEAT", "CP-BEAT", claim)
    with pytest.raises(ValueError, match="does not qualify"):
        await rxdat_env.exchange(low, source_id=GAP10_SOURCE, coverage=other_scenario)
    poison = replace(line, applicability=replace(claim, poison_binding=GAP10_HISTORY))
    with pytest.raises(ValueError, match="no such feature binding"):
        await rxdat_env.exchange(low, source_id=GAP10_SOURCE, coverage=poison)
    clear = replace(claim, data_check_binding=GAP10_DATACHECK, poison_binding=GAP10_POISON_CLEAR)
    poison_clear = CoverageSelection("S-CHI-POISON", "CP-CHI-POISON", clear)
    # The all-clear proof cannot be reused for a marked or mixed-source beat.
    for changed in (replace(low, poison=1), replace(low, poison=8, data_check=low.data_check ^ (1 << 31))):
        with pytest.raises(ValueError, match="differs from the reviewed position or fields"):
            await rxdat_env.exchange(changed, source_id=GAP10_SOURCE, coverage=poison_clear)
    with pytest.raises(ValueError, match="requires the preceding compared low window"):
        await rxdat_env.exchange(high, source_id=GAP10_SOURCE, coverage=poison_clear)
    with pytest.raises(ValueError, match="qualifies only the declared high-half"):
        await rxdat_env.exchange(low, source_id=GAP10_SOURCE, coverage=replace(
            poison_clear, applicability=replace(clear, data_check_fault_bit=31),
        ))
    unknown = replace(line, applicability=ProtocolApplicability(endpoint_history=GAP10_HISTORY + ".edited"))
    with pytest.raises(ValueError, match="unreviewed endpoint history"):
        await rxdat_env.exchange(low, source_id=GAP10_SOURCE, coverage=unknown)
    assert not drives
    assert before == {name: group.report() for name, group in groups.items()}

    fault = replace(clear, data_check_fault_bit=31)
    for wrong in (high, replace(high, data_check=high.data_check ^ (1 << 30)),
                  replace(high, data=high.data ^ 1, data_check=high.data_check ^ (1 << 31)),
                  replace(high, poison=8, data_check=high.data_check ^ (1 << 31))):
        with pytest.raises(ValueError, match="differs from the reviewed position or fields"):
            require_protocol_evidence(
                fault, f"{GAP10_SOURCE}:2", "S-CHI-DATACHECK", "CP-CHI-DATACHECK",
                RxdatCoverage.input_fields(wrong),
            )
    with pytest.raises(ValueError, match="qualifies only the declared high-half"):
        require_protocol_evidence(
            replace(fault, data_check_fault_bit=30), f"{GAP10_SOURCE}:2",
            "S-CHI-DATACHECK", "CP-CHI-DATACHECK", RxdatCoverage.input_fields(high),
        )

    # An unqualified but otherwise equal first presentation does not unlock
    # the protocol high window. A mismatched actual input must fail atomically.
    observed = await rxdat_env.exchange(low, source_id=GAP10_SOURCE)
    wrong_actual = replace(observed, input=replace(low, data=low.data ^ 1))
    with pytest.raises(ValueError, match="changed input window"):
        rxdat_env._coverage.observe(low, wrong_actual, line, matched=True)
    with pytest.raises(ValueError, match="requires the preceding compared low window"):
        await rxdat_env.exchange(high, source_id=GAP10_SOURCE, coverage=line)
    assert drives == [low]
    assert before == {name: group.report() for name, group in groups.items()}
    await rxdat_env.idle()
    rxdat_env.finish()


def test_writeback_overlap_history():
    from suites.cache.l2.testbenches.rxdat.checker import check_compdata_identity, check_refill_commits
    from suites.cache.l2.testbenches.rxdat.env.replay import overlap_emissions, overlap_histories

    matched, first_wrong, both_wrong, single_read = overlap_emissions()
    prefix, consumed = overlap_histories()
    read_req, writeback = matched.original
    address_mask = (1 << 48) - 1
    read_address = (read_req >> 72) & address_mask
    assert (read_address, (read_req >> 62) & 127, (read_req >> 69) & 7) == (0x80000000, 0x26, 6)
    assert ((writeback >> 72) & address_mask, (writeback >> 62) & 127) == (0x80200000, 0x1B)
    assert ((writeback >> 26) & 0xFFF) != ((read_req >> 26) & 0xFFF)
    for history in (prefix, consumed):
        assert tuple(word for _, word in history.requests[:2]) == matched.original
        assert tuple(edge // 2 for edge, _ in history.requests[:2]) == (1099, 1109)
    assert prefix.gets == consumed.gets
    assert len(prefix.requests) == 2 and not prefix.replayed and not prefix.returns

    check_compdata_identity(read_req, matched.words)
    assert tuple(word for _, word in consumed.replayed) == matched.words
    assert consumed.rx_rsp[0][1] == matched.dbid_response
    assert tuple(edge // 2 for edge, _ in consumed.replayed) == (1119, 1120)
    for emission, wrong, difference in (
        (first_wrong, r"\[0\]", (0x800, 0)),
        (both_wrong, r"\[0, 1\]", (0x800, 0x800)),
        (single_read, r"\[0, 1\]", (0x800, 0x800)),
    ):
        assert emission.original == matched.original[:len(emission.original)]
        assert emission.routed == matched.routed[:len(emission.routed)]
        assert emission.source == matched.source
        assert tuple(a ^ b for a, b in zip(emission.words, matched.words, strict=True)) == difference
        with pytest.raises(AssertionError, match=rf"ReadReq at beats {wrong}"):
            check_compdata_identity(read_req, emission.words)
    assert tuple(raw ^ routed for raw, routed in zip(matched.original, matched.routed, strict=True)) == (32, 32)
    with pytest.raises(AssertionError, match=r"ReadReq at beats \[1\]"):
        check_compdata_identity(read_req, (matched.words[0], matched.words[1] ^ (1 << 37)))

    assert consumed.leaf == matched.beats
    for position, (data, beat) in enumerate(zip(matched.source, consumed.leaf, strict=True)):
        assert (beat.data_id, beat.data, beat.opcode, beat.resp_err, beat.poison) == (2 * position, data, 4, 0, 0)
        assert all(
            (byte.bit_count() + ((beat.data_check >> i) & 1)) % 2 == 1
            for i, byte in enumerate(data.to_bytes(32, "little"))
        )

    assert tuple(edge // 2 for edge in consumed.allocations) == (1096,)
    assert tuple(edge // 2 for edge in consumed.lifetime) == tuple(range(1097, 1127))
    assert consumed.write_owner == ((8192, 0), (8192, 0))
    assert tuple(edge // 2 for edge in consumed.consumption_edges) == (1120, 1121)
    assert consumed.writes[0].before[0] == (0, 0)

    completed = check_line_completion(
        consumed.gets, consumed.returns, matched.source, consumed.requests[0][0], consumed.last_edge
    )

    def check(writes=consumed.writes, reads=consumed.reads, other=consumed.other_writes,
              storage=consumed.storage_samples):
        # The preceding Get allocates slot 0 before the DATs arrive.
        check_refill_commits(
            writes, reads, other, storage, slot=0, axi_data=matched.source,
            consumption_edges=consumed.consumption_edges, completion_edge=completed,
        )

    check()
    assert tuple((read.edge // 2, read.data_edge // 2) for read in consumed.reads) == ((1124, 1125),)
    for index, write in enumerate(consumed.writes):
        for field, reason in (("mask", "mask"), ("slot", "slot"), ("low_data", "payload")):
            changed = list(consumed.writes)
            changed[index] = replace(write, **{field: getattr(write, field) ^ 1})
            with pytest.raises(AssertionError, match=f"refill {reason} at beat {index}"):
                check(tuple(changed))
        for slot, half, reason in ((0, index, "selected half"), (0, 1 - index, "unselected half"),
                                   (1, index, "other slots"), (15, index, "other slots")):
            storage = list(write.after)
            row = list(storage[slot])
            row[half] ^= 1
            storage[slot] = tuple(row)
            changed = list(consumed.writes)
            changed[index] = replace(write, after=tuple(storage))
            with pytest.raises(AssertionError, match=f"refill {reason} at beat {index}"):
                check(tuple(changed))
    for dropped in (consumed.writes[:1], consumed.writes[1:]):
        with pytest.raises(AssertionError, match="refill count"):
            check(dropped)
    with pytest.raises(AssertionError, match="second refill port"):
        check(other=consumed.consumption_edges[:1])
    with pytest.raises(AssertionError, match="refill readback"):
        check(reads=(replace(consumed.reads[0], data=consumed.reads[0].data ^ 1),))

    assert tuple(reply.edge // 2 for reply in consumed.returns) == (1127, 1128)
    assert consumed.reads[0].data_edge < consumed.returns[0].edge
    assert consumed.lifetime[-1] < consumed.returns[0].edge
    assert completed == consumed.returns[-1].edge
    samples = consumed.storage_samples
    pulse_index = next(i for i, sample in enumerate(samples)
                       if consumed.reads[0].data_edge < sample.edge < consumed.returns[0].edge)
    sample = samples[pulse_index]
    for slot, half, phase in ((1, 1, "after"), (0, 0, "before")):
        storage = list(getattr(sample, phase))
        row = list(storage[slot])
        row[half] ^= 1
        storage[slot] = tuple(row)
        pulse = replace(sample, **{phase: tuple(storage)})
        with pytest.raises(AssertionError, match=rf"without a write at {sample.edge} \({phase}\)"):
            check(storage=samples[:pulse_index] + (pulse,) + samples[pulse_index + 1:])
    with pytest.raises(AssertionError, match="incomplete refill storage window"):
        check(storage=samples[:pulse_index] + samples[pulse_index + 1:])
    neighbors = [half for row in consumed.writes[0].before[1:] for half in row]
    print(f"refill storage stable at edges {[sample.edge for sample in samples]} through D completion. "
          f"Initial neighbor halves: {sum(half != 0 for half in neighbors)} nonzero, "
          f"{len(set(neighbors))} distinct values, "
          f"{len(set(neighbors) & set(matched.source))} shared with AXI R. "
          f"Rejected transient neighbor and slot 0 changes and missing sample at {sample.edge}.")
    ack_edge, ack = consumed.acks[0]
    assert len(consumed.acks) == 1 and consumed.writes[-1].edge < ack_edge < consumed.returns[0].edge
    # IHI 0050E.b, p. 2-100 step 4 and Table 9-2. Use the reviewed raw
    # return's HomeNID/DBID and the original requester, ahead of leaf projection.
    read_response = matched.words[0]
    assert ((ack >> 4) & 0x7FF, (ack >> 15) & 0x7FF, (ack >> 26) & 0xFFF,
            (ack >> 38) & 31, (ack >> 43) & 3) == (2, 0, 0, 2, 0)
    assert ((ack >> 4) & 0x7FF, (ack >> 26) & 0xFFF) == (
        (read_response >> 38) & 0x7FF, (read_response >> 65) & 0xFFF,
    )
    assert (ack >> 15) & 0x7FF == (read_req >> 15) & 0x7FF
    print(f"matched request edges {consumed.requests[:2]}, RXDAT and refill {consumed.consumption_edges}")
    print(f"read {consumed.reads}, Get {consumed.gets}, D {consumed.returns}, CompAck {consumed.acks}")


@pytest.mark.parametrize(("part", "initial"), [
    pytest.param("ordered", ((0xAAAA, 0xBBBB), (0x1357, 0x2468)), id="ordered"),
    pytest.param("swapped", ((0xBBBB, 0xAAAA), (0x2468, 0x1357)), id="swapped"),
])
def test_asymmetric_refill_history(part, initial):
    """Compare the two submitted segments and reject faults in copies of the observations."""
    from suites.cache.l2.testbenches.rxdat.checker import check_compdata_identity, check_refill_commits
    from suites.cache.l2.testbenches.rxdat.env.replay import asymmetric_history

    emission, history = asymmetric_history(part)
    assert tuple(edge // 2 for edge, _ in history.requests[:2]) == (1099, 1109)
    assert tuple(word for _, word in history.requests[:2]) == emission.original
    words = tuple(word for _, word in history.replayed)
    assert words == emission.words
    assert tuple(edge // 2 for edge, _ in history.replayed) == (1119, 1120)
    check_compdata_identity(emission.original[0], words)
    assert history.leaf == emission.beats
    assert tuple(beat.data_id for beat in history.leaf) == (LineHalf.LOW, LineHalf.HIGH)
    assert tuple(beat.data for beat in history.leaf) == emission.source

    assert tuple(edge // 2 for edge in history.allocations) == (1096,)
    assert tuple(edge // 2 for edge in history.lifetime) == tuple(range(1097, 1127))
    assert history.write_owner == ((8192, 0), (8192, 0))
    assert history.consumption_edges == (2241, 2243)
    completed = check_line_completion(
        history.gets, history.returns, emission.source, history.requests[0][0], history.last_edge
    )
    assert tuple(reply.edge // 2 for reply in history.returns) == (1127, 1128)

    warmup = history.warmup
    assert warmup is not None
    preload_address = 0x80000100
    # The controlled peer uses pad from the matching ordered.py.txt or swapped.py.txt.
    preload_data = initial[1]
    (preload_req_edge, preload_req), = (
        (edge, word) for edge, word in warmup.chi_requests
        if (word >> 72) & ((1 << 48) - 1) == preload_address
    )
    assert (preload_req >> 62) & 0x7F == 0x26
    preload_tid = (preload_req >> 26) & 0xFFF
    assert preload_tid == 1
    later_get, = history.gets

    def check_warmup(returns=warmup.returns, reuse=later_get):
        assert (reuse.lane, reuse.source) == (2, 0)
        return check_line_completion(
            warmup.gets, returns, preload_data, preload_req_edge, reuse.edge - 1,
            address=preload_address,
        )

    warm_done = check_warmup()
    warm_get, = warmup.gets
    assert (warm_get.edge, preload_req_edge, later_get.edge) == (2133, 2145, 2187)
    assert tuple(reply.edge for reply in warmup.returns) == (2173, 2175)
    assert warm_done == warmup.returns[-1].edge < later_get.edge

    with pytest.raises(AssertionError, match="D count expected 2, reference 2, D 1"):
        check_warmup(returns=warmup.returns[:1])
    with pytest.raises(AssertionError, match="D acceptance 1 at 2175"):
        check_warmup(reuse=replace(later_get, edge=warm_done))

    low_write, high_write = (write for write in warmup.writes if write.slot == 1)
    assert (low_write.edge, high_write.edge) == (2159, 2161)
    assert preload_req_edge < low_write.edge < high_write.edge < warmup.returns[0].edge
    assert (low_write.mshr, high_write.mshr) == (preload_tid, preload_tid)
    assert (low_write.position, high_write.position) == (LineHalf.LOW, LineHalf.HIGH)
    assert low_write.after[1][0] == preload_data[0]
    assert high_write.before[1] == low_write.after[1]
    assert high_write.after[1] == preload_data
    print(
        f"{part}: lane 2 Get {preload_address:#x} source 0 size 6 at FST t={warm_get.edge}; "
        f"ReadReq TxnID {preload_tid} at t={preload_req_edge}, slot 1 writes at "
        f"t={low_write.edge}/{high_write.edge}; D low/high {tuple(map(hex, preload_data))} "
        f"at t={warmup.returns[0].edge}/{warm_done} before source 0 Get at t={later_get.edge}. "
        "Rejected dropped D beat and source reuse on the completion edge."
    )

    def check(writes=history.writes, samples=history.storage_samples):
        # The mask and slot are checks for this captured segment and allocation.
        check_refill_commits(
            writes, history.reads, history.other_writes, samples, slot=0,
            axi_data=emission.source, consumption_edges=history.consumption_edges,
            completion_edge=completed,
        )

    check()
    first, last = history.writes
    assert first.before[:2] == initial
    assert len({*initial[0], *initial[1], *emission.source}) == 6
    read, = history.reads
    assert (read.edge // 2, read.data_edge // 2) == (1124, 1125)
    assert read.data_edge < history.returns[0].edge

    # Move the high-half update to the next rising edge in the copied observations.
    next_edge, *tail = history.storage_samples
    with pytest.raises(AssertionError, match="refill selected half at beat 1"):
        check((first, replace(last, after=last.before)),
              (replace(next_edge, before=last.before), *tail))

    low, high = last.after[0]
    dropped_low = ((first.before[0][0], high), *last.after[1:])
    with pytest.raises(AssertionError, match="refill unselected half at beat 1"):
        check((first, replace(last, after=dropped_low)))

    neighbor = last.after[1]
    changed_neighbor = ((low, high), (neighbor[0], neighbor[1] ^ 1), *last.after[2:])
    with pytest.raises(AssertionError, match="refill other slots at beat 1"):
        check((first, replace(last, after=changed_neighbor)))

    for write in history.writes:
        print(f"{part}: cycle {write.edge // 2}, FST t={write.edge - 1}/{write.edge}, "
              f"slot {write.slot}, mask {write.mask}, slot0 "
              f"{tuple(map(hex, write.before[0]))} -> {tuple(map(hex, write.after[0]))}, "
              f"slot1 {tuple(map(hex, write.after[1]))}")
    print(f"{part}: checked all 16 slots through FST t={completed}; "
          "rejected delayed high half, dropped low half, and changed neighbor at beat 1")


def test_gap10_link_probe_histories():
    """Check external waveform observations with no live parent coverage sampling."""
    from suites.cache.l2.testbenches.rxdat.checker import check_compdata_identity
    from suites.cache.l2.testbenches.rxdat.env.replay import gap10_emission, gap10_link_histories

    emission = gap10_emission()
    low, high = emission.beats
    masks = (0, 1 << 418, 1 << 419, 1 << 420, 1 << 421, 1 << 417, (1 << 421) | (1 << 417))
    poison = (0, 1, 2, 4, 8, 0, 8)
    for (index, history, events), mask, mark in zip(gap10_link_histories(), masks, poison, strict=True):
        check_fault = 31 if index in (5, 6) else None
        assert tuple((edge, word) for edge, word in history.requests[:2]) == tuple(
            zip((2199, 2219), emission.original, strict=True),
        )
        incoming = (emission.words[0], emission.words[1] ^ mask)
        assert history.replayed == tuple(zip((2239, 2241), incoming, strict=True))
        assert [(edge, int(word, 16)) for edge, _, word in (row for row in events if row[1] == "rx_dat")][-2:] == [
            (1119, incoming[0]), (1120, incoming[1]),
        ]
        check_compdata_identity(emission.original[0], incoming)
        assert history.consumption_edges == (2241, 2243)
        assert history.write_owner == ((0x2000, 0), (0x2000, 0))
        altered_check = high.data_check if check_fault is None else high.data_check ^ (1 << check_fault)
        assert history.leaf == (low, replace(high, poison=mark, data_check=altered_check))
        assert not history.other_writes
        for position, (beat, commit, data) in enumerate(zip(
            history.leaf, history.writes, emission.source, strict=True,
        )):
            assert (beat.resp_err, beat.data, beat.data_id) == (0, data, 2 * position)
            bad_bytes = tuple(
                i for i, byte in enumerate(data.to_bytes(32, "little"))
                if (byte.bit_count() + (beat.data_check >> i & 1)) % 2 != 1
            )
            assert bad_bytes == ((31,) if position == 1 and check_fault is not None else ())
            assert (commit.edge, commit.slot, commit.mshr, commit.mask, commit.last) == (
                history.consumption_edges[position], 0, 0, 1 << position, position,
            )
            assert commit.after[0][position] == data
            assert commit.after[0][1 - position] == commit.before[0][1 - position]
            assert commit.after[1:] == commit.before[1:]
        assert tuple(commit.corrupt for commit in history.writes) == (0, int(index != 0))
        observed_d = [(d.edge // 2, d.source, d.opcode, d.data, d.denied, d.corrupt)
                      for d in history.returns]
        expected_d = [(1127 + i, 0, 1, data, 0, int(index != 0))
                      for i, data in enumerate(emission.source)]
        assert observed_d == expected_d
        assert [tuple(row[:1] + row[2:]) for row in events if row[1] == "icD"][-2:] == expected_d
        print(f"probe-{index}: outer 1119/1120, RXDAT and slot 0 1120/1121, D 1127/1128, "
              f"high Poison={mark:#x}, bad check byte={check_fault}, "
              f"leaf corrupt={history.writes[-1].corrupt}, D corrupt={observed_d[-1][-1]}")


def _check_early_ack_parent(history):
    from suites.cache.l2.testbenches.rxdat.checker import check_compdata_identity
    from suites.cache.l2.testbenches.rxdat.env.replay import _project

    (request_cycle, request), = history.request
    assert request == history.source_request, "original request"
    assert ((request >> 72) & ((1 << 48) - 1), (request >> 62) & 0x3FF,
            (request >> 26) & 0xFFF, (request >> 142) & 3) == (0x81023000, 0x326, 3, 2)
    assert request_cycle == 67320
    data = tuple((n, word) for n, word in history.incoming if (word >> 26) & 0xFF == 3)
    check_compdata_identity(request, tuple(word for _, word in data))
    assert tuple(n for n, _ in data) == (67326, 68765), "late tail position"
    assert history.incoming == history.source_dat, "independent source DAT"
    beats = tuple(_project(word) for _, word in data)
    source_halves = tuple(_project(word).data for _, word in history.source_dat
                          if (word >> 26) & 0xFFF == 3)
    assert tuple(beat.data_id for beat in beats) == (0, 2), "DataID position"
    home = next(_project(word).home_nid for n, word in history.source_dat if n == 67326)
    for (_, word), beat, source_half in zip(data, beats, source_halves, strict=True):
        check = sum(int(byte.bit_count() % 2 == 0) << i
                    for i, byte in enumerate(source_half.to_bytes(32, "little")))
        assert ((word >> 15) & 0x7FF, beat.home_nid, beat.db_id, beat.opcode,
                beat.resp, beat.resp_err, (word >> 77) & 3, (word >> 98) & 0xFFFFFFFF,
                beat.data_check, beat.poison) == (home, home, 170, 4, 2, 0, 0, 0xFFFFFFFF, check, 0)
    ((ack_cycle, ack),) = history.acknowledgments
    assert ((ack >> 4) & 0x7FF, (ack >> 15) & 0x7FF, (ack >> 26) & 0xFFF,
            (ack >> 38) & 0x1F) == (home, (request >> 15) & 0x7FF, 170, 2), "CompAck identity"
    assert data[0][0] < ack_cycle < data[1][0] and ack_cycle == 67330, "CompAck order"

    edges = {edge.cycle: edge for edge in history.edges}
    assert tuple(edges) == tuple(range(67327, 68773)), "incomplete parent observation window"
    assert [(e.cycle, e.leaf) for e in history.edges if e.accept] == [
        (67327, beats[0]), (68766, beats[1]),
    ], "MSHR DAT acceptance"
    assert [(e.cycle, e.compack) for e in history.edges
            if e.compack and e.compack[1] == 170] == [(67329, (home, 170, 2))], "Slice TXRSP"
    target_writes = [e for e in history.edges if e.write and e.write[0] == 3]
    assert [e.cycle for e in target_writes] == [67327, 68766], "target write slots"
    for index, e in enumerate(target_writes):
        data_half = source_halves[index]
        assert e.write[1] == 1 << index, "target write mask"
        assert e.write[2] == data_half | (data_half << 256), "target write data"
        assert e.accept == (index, 4, home, 170, 2, 0, beats[index].trace_tag, 0), "response consumed"
        assert e.storage.before[3][index] != data_half, "indistinguishable initial target half"
        assert e.storage.after[3][index] == data_half
        assert e.storage.before[3][1-index] == e.storage.after[3][1-index], "unselected target half"

    first, tail = target_writes
    assert first.state_before == (1, 0, 0, 0, 1), "live prefetch before first accept"
    assert all(e.state_before == e.state_after == (1, 1, 0, 0, 1)
               and e.storage.before[3] == e.storage.after[3] == first.storage.after[3]
               for e in history.edges if first.cycle < e.cycle < tail.cycle), "tail still owed"
    assert tail.state_before == (1, 1, 0, 0, 1) and tail.state_after == (1, 1, 1, 0, 1)
    assert [(e.cycle, e.read[1]) for e in history.edges if e.read and e.read[0] == 3] == [
        (68769, source_halves[0] | (source_halves[1] << 256)),
    ], "target readback"
    assert [e.cycle for e in history.edges if e.state_before[0] and e.state_before[3]] == [68771], "target release timing"
    assert edges[68771].state_before[0] == 1 and edges[68771].state_after[0] == edges[68772].state_before[0] == 0

    neighbor_words = tuple(word for n, word in history.source_dat if n in (67562, 68768))
    check_compdata_identity(history.neighbor_request, neighbor_words)
    neighbor = _project(neighbor_words[-1])
    other = edges[68769]
    assert (neighbor.txn_id, neighbor.data_id) == (5, 2)
    assert other.leaf == neighbor and other.write == (5, 2, neighbor.data | (neighbor.data << 256))
    assert other.storage.before[5][1] != neighbor.data
    assert other.storage.after[5] == (other.storage.before[5][0], neighbor.data)

    for e in history.edges:
        assert not e.second_write, "unaccounted second write port"
        expected = list(e.storage.before)
        if e.write:
            slot, mask, payload = e.write
            expected[slot] = tuple((payload >> (256 * pos)) & ((1 << 256) - 1)
                                   if mask & (1 << pos) else expected[slot][pos] for pos in range(2))
        assert e.storage.after == tuple(expected), f"extra storage effect at {e.cycle}"
        if tail.cycle <= e.cycle <= 68771:
            assert e.storage.after[3] == source_halves, "target line changed before release"

    # The prefetch and the four ICache Gets use separate request identities.
    first_get, first_id = (68798, 0) if history.task == 76 else (68799, 144)
    assert history.gets == tuple(
        (first_get + index, 4, first_id + index, 6, addr, 0)
        for index, (addr, _) in enumerate(history.hot_source)
    ), "ICache Get request ownership"
    assert len(history.returns) == 8, "ICache Get D beat count"
    for index, (_, halves) in enumerate(history.hot_source):
        source = first_id + index
        returns = [row for row in history.returns if row[2] == source]
        assert [tuple(row[1:]) for row in returns] == [
            (1, source, half, 0, 0) + ((6,) if history.task == 76 else ()) for half in halves
        ], "ICache Get D ownership or data"
        assert first_get + index < returns[0][0] < returns[1][0], "ICache Get D handshake order"


@pytest.mark.parametrize("task", [76, 83])
def test_early_ack_parent_history(task):
    """Compare fixed accepted transactions and reject modified observation records."""
    from suites.cache.l2.testbenches.rxdat.env.replay import early_ack_history

    history = early_ack_history(task)
    print(history.task, "REQ", [(n, hex(w)) for n, w in history.request],
          "DAT", [(n, hex(w)) for n, w in history.incoming],
          "CompAck", [(n, hex(w)) for n, w in history.acknowledgments])
    print("Hot Get", history.gets, "D", history.returns)
    for edge in history.edges:
        if edge.cycle in (67327, 67329, 68766, 68769, 68771):
            print(edge.cycle, edge.tick, edge.accept, edge.write, edge.read,
                  edge.state_before, edge.state_after,
                  tuple((slot, tuple(hex(data) for data in edge.storage.before[slot]),
                         tuple(hex(data) for data in edge.storage.after[slot])) for slot in (3, 5)))
    _check_early_ack_parent(history)
    tail = 68766 - 67327
    e = history.edges[tail]
    for fault, expected in (
        (replace(e, write=(3, 1, e.write[2])), "target write mask"),
        (replace(e, write=(4, 2, e.write[2])), "target write slots"),
        (replace(history.edges[3], state_after=(0, 1, 0, 0, 1)), "tail still owed"),
    ):
        index = fault.cycle - 67327
        with pytest.raises(AssertionError, match=expected):
            _check_early_ack_parent(replace(history, edges=history.edges[:index] + (fault,) + history.edges[index+1:]))
    for mutation, expected in (
        (tuple(item for item in history.incoming if item[0] != 68765), "CompData count"),
        (history.incoming + (next(item for item in history.incoming if item[0] == 68765),), "CompData count"),
        (tuple((n, word ^ (1 << 14) if n == 68765 else word) for n, word in history.incoming),
         "CompData identity"),
        (tuple((n, word ^ (1 << 34) if n == 68765 else word) for n, word in history.incoming),
         "CompData identity"),
    ):
        with pytest.raises(AssertionError, match=expected):
            _check_early_ack_parent(replace(history, incoming=mutation))
