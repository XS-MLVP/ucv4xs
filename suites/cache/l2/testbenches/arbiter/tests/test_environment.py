"""Native transaction environment controls; none award functional credit."""

from dataclasses import replace

import pytest
from toffee import Execution, MemoryBackend

from suites.cache.l2.testbenches.arbiter.coverage import FIELD_INDEX, FieldProbe, SampleKind
from suites.cache.l2.dut.arbiter import DUTArbiterDut as DUTarbiter
from suites.cache.l2.testbenches.arbiter.env.driver import ArbiterInputDriver
from suites.cache.l2.testbenches.arbiter.env.monitor import ArbiterMonitor
from suites.cache.l2.testbenches.arbiter.transactions import InputFrame


# Input-authored lane signatures, with distinguishable high bits in the wide DAT fields.
PAYLOADS = tuple((0x400 + lane, 0x800 + lane, lane % 4, (lane + 1) % 4,
                  (lane + 2) % 4, lane % 2, (1 << 31) | lane,
                  (1 << (240 + lane)) | lane, (1 << 31) | (lane << 8), lane)
                 for lane in range(16))
OFFER = {7: "dat-7-first"}
STALL = InputFrame(1 << 7, 0, PAYLOADS)
RELEASE = InputFrame(1 << 7, 1, PAYLOADS)
IDLE = InputFrame(0, 1, PAYLOADS)


@pytest.fixture
def observe_clockless_lifecycle(monkeypatch):
    """Trace the real evaluator and teardown without replacing their behavior."""
    calls = []
    evaluated_dut_id = None
    enter = Execution.__aenter__
    leave = Execution.__aexit__
    refresh = DUTarbiter.RefreshComb
    close = MemoryBackend.close
    finish = DUTarbiter.Finish

    async def observed_enter(execution):
        result = await enter(execution)
        calls.append("Execution entered")
        return result

    async def observed_leave(execution, *exc):
        result = await leave(execution, *exc)
        calls.append("Execution exited")
        return result

    def observed_refresh(dut):
        nonlocal evaluated_dut_id
        refresh(dut)
        evaluated_dut_id = id(dut)
        calls.append("native RefreshComb")

    def observed_close(backend):
        close(backend)
        calls.append("backend closed")

    def observed_finish(dut):
        finish(dut)
        # The generated wrapper also calls Finish from __del__; ignore late
        # collection of a different instance from a preceding case.
        if id(dut) == evaluated_dut_id:
            calls.append("native Finish")

    monkeypatch.setattr(Execution, "__aenter__", observed_enter)
    monkeypatch.setattr(Execution, "__aexit__", observed_leave)
    monkeypatch.setattr(DUTarbiter, "RefreshComb", observed_refresh)
    monkeypatch.setattr(MemoryBackend, "close", observed_close)
    monkeypatch.setattr(DUTarbiter, "Finish", observed_finish)
    yield calls
    # Requested before arbiter_env so this runs after the registered DUT teardown.
    assert calls[:5] == ["Execution entered", "native RefreshComb",
                         "Execution exited", "backend closed", "native Finish"]


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.scenario("S-BIND")
async def test_clockless_fixture_smoke(observe_clockless_lifecycle, arbiter_env):
    payloads = tuple((lane, lane, 0, 0, 0, 0, lane, 1 << (240 + lane), lane, lane)
                     for lane in range(16))
    deferred = arbiter_env(sample_budget=1)
    async with arbiter_env(sample_budget=1) as arbiter:
        assert observe_clockless_lifecycle == ["Execution entered"]
        with pytest.raises(RuntimeError, match="may only be opened once per case"):
            async with deferred:
                pytest.fail("a second context entered the fixture")
        checked = await arbiter.evaluate(InputFrame(1 << 7, 0, payloads))
        assert checked.observation.out_payload == payloads[7]
        assert checked.observation.settled
        assert checked.observation.sequence == 0
        assert checked.accepted_uid is None
        assert observe_clockless_lifecycle == ["Execution entered", "native RefreshComb"]


def check_history_sample(checked, *, frame, sequence, ready_mask, lane, uid):
    """Use authored port values and event identity, not the observed winner."""
    sample = checked.observation
    assert (sample.settled, sample.sequence, sample.series) == (True, sequence, 9)
    assert (sample.valid_mask, sample.ready, sample.lane_payloads) == (
        frame.valid_mask, frame.ready, PAYLOADS,
    )
    assert (sample.ingress_ready_mask, sample.out_valid, sample.out_payload) == (
        ready_mask, int(lane != 15), PAYLOADS[lane],
    )
    assert (sample.valid_mask & sample.ingress_ready_mask) == ((1 << 7) if uid else 0)
    assert bool(sample.out_valid and sample.ready) is (uid is not None)
    assert checked.accepted_uid == uid
    payload_check = "CK-PAYLOAD" if frame.valid_mask else "CK-EMPTY"
    expected_checks = ("CK-API", "CK-SELECT", "CK-ACCEPT", "CK-READY", payload_check)
    if frame.valid_mask and not frame.ready:
        expected_checks += ("CK-PREEMPT",)
    assert dict(checked.comparisons) == dict.fromkeys(expected_checks, True)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.scenario("S-ENV-HOLD")
async def test_checked_history_completes(arbiter_env):
    authored = (
        (STALL, OFFER, 0, 7, None), (STALL, OFFER, 0, 7, None),
        (RELEASE, OFFER, 0x00ff, 7, OFFER[7]),
        (IDLE, {}, 0xffff, 15, None), (IDLE, {}, 0xffff, 15, None),
    )
    async with arbiter_env(sample_budget=len(authored)) as arbiter:
        for seq, (frame, offers, ready_mask, lane, uid) in enumerate(authored):
            checked = await arbiter.evaluate(frame, kind=SampleKind.HISTORY, offers=offers, series=9)
            check_history_sample(checked, frame=frame, sequence=seq, ready_mask=ready_mask,
                                 lane=lane, uid=uid)
    print("CK-API finish: two stalls, one dat-7-first handoff, two checked ready-high idles")


def intercept_capture(monkeypatch, transform):
    """Edit only the delivered record, after the production capture ran."""
    capture = ArbiterMonitor._capture_settled
    originals = []

    def observed(monitor, event):
        sample = capture(monitor, event)
        originals.append(sample)
        return transform(sample)

    monkeypatch.setattr(ArbiterMonitor, "_capture_settled", observed)
    return originals


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.scenario("S-ENV-NEGATIVE")
@pytest.mark.parametrize("fault, checkpoint", [
    pytest.param("early", "CK-API expected a complete settled observation", id="early"),
    pytest.param("duplicate", "CK-API missing, duplicate or out-of-order sample", id="duplicate"),
])
async def test_sampling_guard(arbiter_env, monkeypatch, fault, checkpoint):
    def transform(sample):
        if fault == "early":
            return replace(sample, settled=False)
        return replace(sample, sequence=0) if sample.sequence == 1 else sample

    samples = intercept_capture(monkeypatch, transform)
    with pytest.raises(AssertionError, match=checkpoint) as caught:
        async with arbiter_env(sample_budget=2) as arbiter:
            if fault == "duplicate":
                first = await arbiter.evaluate(STALL)
                assert first.observation is samples[0]
            await arbiter.evaluate(RELEASE)
    assert [sample.sequence for sample in samples] == ([0] if fault == "early" else [0, 1])
    assert all(sample.known() for sample in samples)
    assert samples[-1].out_payload == PAYLOADS[7]
    print(caught.value)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.scenario("S-ENV-NEGATIVE")
@pytest.mark.parametrize("release, checkpoint", [
    pytest.param(False, "CK-API incomplete UID ledger at finish", id="pending-uid"),
    pytest.param(True, "CK-API two checked ready-high idle tail samples required", id="short-tail"),
])
async def test_completion_guard(arbiter_env, monkeypatch, release, checkpoint):
    samples = intercept_capture(monkeypatch, lambda sample: sample)
    with pytest.raises(AssertionError, match=checkpoint) as caught:
        async with arbiter_env(sample_budget=5) as arbiter:
            for seq in range(2):
                stalled = await arbiter.evaluate(STALL, kind=SampleKind.HISTORY, offers=OFFER, series=9)
                check_history_sample(stalled, frame=STALL, sequence=seq, ready_mask=0, lane=7, uid=None)
            if release:
                accepted = await arbiter.evaluate(RELEASE, kind=SampleKind.HISTORY, offers=OFFER, series=9)
                check_history_sample(accepted, frame=RELEASE, sequence=2, ready_mask=0x00ff,
                                     lane=7, uid=OFFER[7])
                idle = await arbiter.evaluate(IDLE, kind=SampleKind.HISTORY, offers={}, series=9)
                check_history_sample(idle, frame=IDLE, sequence=3, ready_mask=0xffff, lane=15, uid=None)
    # finish must not settle again or cancel/retire unfinished work.
    assert [sample.sequence for sample in samples] == list(range(4 if release else 2))
    print(caught.value)


def flip_egress_data(sample):
    payload = list(sample.out_payload)
    payload[FIELD_INDEX["data"]] ^= 1 << 255
    return replace(sample, out_payload=tuple(payload))


def check_data_mismatch(error):
    assert type(error).__name__ == "ScoreboardMismatch"
    assert "CK-PAYLOAD sample 0 raw egress DAT" in str(error)
    assert "data" in str(error)
    expected = PAYLOADS[7][FIELD_INDEX["data"]]
    assert error.expected["data"] == expected
    assert error.actual == {**error.expected, "data": expected ^ (1 << 255)}
    print(error)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.scenario("S-ENV-NEGATIVE")
async def test_payload_mismatch_is_first_error(observe_clockless_lifecycle, arbiter_env, monkeypatch):
    samples = intercept_capture(monkeypatch, flip_egress_data)
    # Catch outside the actual context: no repeated finish error may replace this one.
    with pytest.raises((Exception, pytest.fail.Exception)) as caught:
        async with arbiter_env(sample_budget=1) as arbiter:
            await arbiter.evaluate(STALL)
    check_data_mismatch(caught.value)
    assert len(samples) == 1 and samples[0].out_payload == PAYLOADS[7]


class InjectedBackendCloseError(RuntimeError):
    pass


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.scenario("S-ENV-NEGATIVE")
@pytest.mark.parametrize("body_fault", [False, True], ids=["cleanup-only", "body-and-cleanup"])
async def test_independent_cleanup_error(observe_clockless_lifecycle, arbiter_env, monkeypatch, body_fault):
    samples = intercept_capture(monkeypatch, flip_egress_data if body_fault else lambda sample: sample)
    original_close = MemoryBackend.close
    injected = InjectedBackendCloseError("controlled backend close error after real release")

    def error_after_close(backend):
        original_close(backend)
        raise injected

    monkeypatch.setattr(MemoryBackend, "close", error_after_close)
    with pytest.raises(BaseExceptionGroup if body_fault else InjectedBackendCloseError) as caught:
        async with arbiter_env(sample_budget=1) as arbiter:
            checked = await arbiter.evaluate(STALL)
            assert checked.observation is samples[0]
    if body_fault:
        first, cleanup = caught.value.exceptions
        check_data_mismatch(first)
        assert cleanup is injected
    else:
        assert caught.value is injected
    assert len(samples) == 1 and samples[0].out_payload == PAYLOADS[7]
    print(injected)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.scenario("S-ENV-NEGATIVE")
async def test_sample_budget_stops_before_next_drive(observe_clockless_lifecycle, arbiter_env, monkeypatch):
    sends = []
    send = ArbiterInputDriver.send

    async def record_send(driver, frame):
        sends.append(frame)
        return await send(driver, frame)

    monkeypatch.setattr(ArbiterInputDriver, "send", record_send)
    with pytest.raises(AssertionError, match="CK-API sample budget exhausted") as caught:
        async with arbiter_env(sample_budget=1) as arbiter:
            first = await arbiter.evaluate(STALL)
            assert first.observation.sequence == 0
            await arbiter.evaluate(RELEASE)
    assert sends == [STALL]
    assert observe_clockless_lifecycle == ["Execution entered", "native RefreshComb",
                                          "Execution exited", "backend closed"]
    print(caught.value)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.scenario("S-ENV-NEGATIVE")
def test_input_frame_requires_complete_two_state_payloads():
    mutable = [list(payload) for payload in PAYLOADS]
    frame = InputFrame(valid_mask=0xFFFF, ready=1, lane_payloads=mutable)
    mutable[15][FIELD_INDEX["data"]] = 0
    assert frame.lane_payloads == PAYLOADS

    with pytest.raises(TypeError, match="lane_payloads"):
        InputFrame(valid_mask=0, ready=0)
    with pytest.raises(TypeError, match="unknown"):
        InputFrame(valid_mask=0, ready=0, lane_payloads=PAYLOADS, unknown=1)
    for mask, ready, match in [(-1, 0, "valid_mask"), (0x10000, 0, "valid_mask"),
                               (True, 0, "valid_mask"), (0, 2, "ready"), (0, False, "ready")]:
        with pytest.raises(ValueError, match=match):
            InputFrame(mask, ready, PAYLOADS)
    with pytest.raises(TypeError, match="ordered tuple or list"):
        InputFrame(0, 0, dict(enumerate(PAYLOADS)))
    with pytest.raises(ValueError, match="all 16"):
        InputFrame(0, 0, PAYLOADS[:-1])
    for incomplete in (PAYLOADS[15][:-1], (*PAYLOADS[15], 0)):
        with pytest.raises(ValueError, match="exactly ten"):
            InputFrame(0, 0, (*PAYLOADS[:15], incomplete))
    for invalid_data in (-1, 1 << 256, "1", True):
        mutable[15][FIELD_INDEX["data"]] = invalid_data
        with pytest.raises(ValueError, match="lane 15 data must be a 256-bit unsigned integer"):
            InputFrame(0, 0, mutable)  # Even invalid lanes must be fully known and in width.


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.scenario("S-ENV-NEGATIVE")
async def test_intent_rejection_never_drives_or_consumes_a_sample(arbiter_env, monkeypatch):
    sends = []
    send = ArbiterInputDriver.send

    async def record_send(driver, frame):
        sends.append(frame)
        return await send(driver, frame)

    monkeypatch.setattr(ArbiterInputDriver, "send", record_send)
    samples = intercept_capture(monkeypatch, lambda sample: sample)
    history = {"kind": SampleKind.HISTORY, "series": 9}
    async with arbiter_env(sample_budget=4) as arbiter:
        async def reject(error, message, *args, **kwargs):
            before = len(sends), len(samples)
            with pytest.raises(error, match=message):
                await arbiter.evaluate(*args, **kwargs)
            assert (len(sends), len(samples)) == before

        await reject(TypeError, "frame", kind=SampleKind.HISTORY)
        await reject(TypeError, "unknown", STALL, unknown=1)
        await reject(TypeError, "InputFrame", {})
        await reject(TypeError, "SampleKind", STALL, kind="history")
        await reject(ValueError, "nonnegative integer", STALL, series=-1)
        await reject(TypeError, "FieldProbe", STALL, field_probe={"field": "data", "mode": "zero"})
        await reject(ValueError, "unknown DAT field", STALL, field_probe=FieldProbe("bogus", "zero"))
        await reject(ValueError, "unknown data mode", STALL, field_probe=FieldProbe("data", "bogus"))
        await reject(ValueError, "do not carry UIDs", STALL, offers=OFFER)
        await reject(TypeError, "offers mapping", STALL, **history)
        for invalid in ({}, {7: "tag", 8: "extra"}):
            await reject(ValueError, "exactly one UID", STALL, offers=invalid, **history)
        for bad_lane in (7.0, True, 16, -1):
            await reject(ValueError, "offer lane", STALL, offers={bad_lane: "tag"}, **history)
        await reject(ValueError, "UID must be an integer or string", STALL, offers={7: True}, **history)
        two_lanes = replace(STALL, valid_mask=0x180)
        await reject(AssertionError, "duplicate UID", two_lanes, offers={7: 1, 8: 1}, **history)

        stalled = await arbiter.evaluate(STALL, offers=OFFER, **history)
        check_history_sample(stalled, frame=STALL, sequence=0, ready_mask=0, lane=7, uid=None)
        await reject(ValueError, "separate checkers", STALL)
        await reject(AssertionError, "pending offer withdrawn", IDLE, offers={}, **history)
        await reject(AssertionError, "pending offer changed", RELEASE, offers={7: "other"}, **history)
        mutated = replace(RELEASE, lane_payloads=(*PAYLOADS[:7], PAYLOADS[8], *PAYLOADS[8:]))
        await reject(AssertionError, "pending offer changed", mutated, offers=OFFER, **history)

        accepted = await arbiter.evaluate(RELEASE, offers=OFFER, **history)
        check_history_sample(accepted, frame=RELEASE, sequence=1, ready_mask=0x00FF, lane=7, uid=OFFER[7])
        await reject(AssertionError, "previously issued UID", RELEASE, offers=OFFER, **history)
        for seq in (2, 3):
            idle = await arbiter.evaluate(IDLE, offers={}, **history)
            check_history_sample(idle, frame=IDLE, sequence=seq, ready_mask=0xFFFF, lane=15, uid=None)
    assert sends == [STALL, RELEASE, IDLE, IDLE]
    assert [sample.sequence for sample in samples] == [0, 1, 2, 3]
