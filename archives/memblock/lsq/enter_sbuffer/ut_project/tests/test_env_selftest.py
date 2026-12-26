"""Environment-infrastructure positive and single-error self-checks.

These tests are marked selftest+envcheck: they verify the driver, monitor,
checker, bundle ownership and completion obligations themselves and do not
count as DUT functional coverage.  Legal controls must pass; each single-error
control must be rejected at its promised comparison point, with the test itself
still PASS.
"""

from __future__ import annotations

import pytest
from toffee import Execution, ScoreboardMismatch, XCommClockBackend

import env.bundle as bundle_mod
from checker import EnterSbufferChecker
from env import EnterSbufferEnv
from env.bundle import (
    DIRECTION_INPUT,
    DIRECTION_OUTPUT,
    PortBindingError,
    PortOwnershipError,
    PortSpec,
    bind_dut_ports,
    build_schema,
    build_specs,
)
from env.driver import DriverTimeoutError, EnterSbufferDriver
from transactions import (
    CompletedTransfer,
    CycleSnapshot,
    EnvironmentProtocolError,
    InputOffer,
    LegalDomainError,
    Payload,
    Request,
)


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


ZERO = Payload(addr=0, vaddr=0, data=0, mask=0, wline=0)


def payload(addr: int = 0x100) -> Payload:
    return Payload(
        addr=addr,
        vaddr=addr + 0x20,
        data=(0x1000 + addr) & ((1 << 128) - 1),
        mask=addr & 0xFFFF,
        wline=addr & 1,
    )


def request(uid: int, addr: int | None = None, credit: bool = True) -> Request:
    return Request(
        uid=uid,
        payload=payload(addr if addr is not None else 0x100 + uid * 0x10),
        credit=credit,
    )


def snapshot(
    tick: int,
    *,
    reset: int = 0,
    in_valid: tuple[int, int] = (0, 0),
    in_ready: tuple[int, int] = (1, 1),
    in_payload: tuple[Payload, Payload] = (ZERO, ZERO),
    in_credit: tuple[int, int] = (0, 1),
    out_ready: tuple[int, int] = (0, 0),
    out_valid: tuple[int, int] = (0, 0),
    out_payload: tuple[Payload, Payload] = (ZERO, ZERO),
    deq_ptr_move: tuple[int, int] = (0, 0),
    empty: int = 1,
) -> CycleSnapshot:
    return CycleSnapshot(
        tick=tick,
        reset=reset,
        in_valid=in_valid,
        in_ready=in_ready,
        in_payload=in_payload,
        in_credit=in_credit,
        out_ready=out_ready,
        out_valid=out_valid,
        out_payload=out_payload,
        deq_ptr_move=deq_ptr_move,
        empty=empty,
    )


def checker_with_queued(*requests: Request) -> EnterSbufferChecker:
    """Create a checker whose independent model has accepted the requests."""
    checker = EnterSbufferChecker()
    if not requests:
        return checker
    offer = InputOffer(
        lane0=requests[0],
        lane1=requests[1] if len(requests) > 1 else None,
    )
    checker.set_active_offer(offer)
    first = snapshot(
        1,
        in_valid=(1, 1 if len(requests) > 1 else 0),
        in_payload=(requests[0].payload, requests[1].payload if len(requests) > 1 else ZERO),
        in_credit=(int(requests[0].credit), 1),
    )
    checker.observe(first)
    checker.set_active_offer(None)
    return checker


class _FailingCleanupExecution:
    """Wrap a real Execution and fail independently during __aexit__."""

    def __init__(self, inner, error: BaseException) -> None:
        self._inner = inner
        self._error = error
        self.exited = False

    async def __aenter__(self):
        return await self._inner.__aenter__()

    async def __aexit__(self, exc_type, exc, traceback):
        self.exited = True
        await self._inner.__aexit__(exc_type, exc, traceback)
        raise self._error


# ---------------------------------------------------------------------------
# Positive legal controls
# ---------------------------------------------------------------------------


async def test_envcheck_real_dut_legal_flow(env):
    """Real driver/monitor/checker control: accept, hold, compact, drain."""
    await env.reset(cycles=1)
    req0, req1 = request(0), request(1)
    offer = InputOffer(lane0=req0, lane1=req1)
    result = await env.cycle(offer, ready=(0, 0))
    assert result.accepted_lanes == (0, 1)
    assert env.queue_uids == (0, 1)

    # The monitor and checker share the exact immutable snapshot instance and
    # the pre-edge snapshot captured every channel of this real cycle.
    captured = env.checker.snapshots[-1]
    transfer = await env.monitor.recv()
    assert transfer.value is captured
    assert captured.reset == 0
    assert captured.in_valid == (1, 1)
    assert captured.in_ready == (1, 1)
    assert captured.in_payload == (req0.payload, req1.payload)
    assert captured.in_credit == (1, 1)
    assert captured.out_ready == (0, 0)
    assert captured.out_valid == (0, 0)
    assert captured.deq_ptr_move == (0, 0)
    assert captured.empty == 1
    print(f"sampling path captured snapshot: {captured}")

    # finish must reject outstanding obligations without clearing them, even
    # when called repeatedly.
    with pytest.raises(AssertionError) as excinfo:
        await env.finish()
    assert "outstanding" in str(excinfo.value)
    assert "UID 0" in str(excinfo.value) and "UID 1" in str(excinfo.value)
    assert env.queue_uids == (0, 1)
    assert env.ledger()["outstanding"] == 2
    print(f"finish outstanding rejection: {excinfo.value}")
    with pytest.raises(AssertionError) as repeat_excinfo:
        await env.finish(observe_cycles=1)
    assert "outstanding" in str(repeat_excinfo.value)
    assert "UID 0" in str(repeat_excinfo.value)
    assert env.queue_uids == (0, 1)
    assert env.ledger()["outstanding"] == 2
    assert env.ledger()["completed"] == 0

    # Backpressure hold for two cycles, then lane0-only compaction and drain.
    for _ in range(2):
        await env.cycle(None, ready=(0, 0))
    await env.cycle(None, ready=(1, 0))
    drain_snapshot = env.checker.snapshots[-1]
    assert drain_snapshot.out_valid == (1, 1)
    assert drain_snapshot.out_ready == (1, 0)
    assert drain_snapshot.in_ready == (1, 0)
    assert drain_snapshot.deq_ptr_move == (1, 0)
    assert drain_snapshot.empty == 0
    assert env.queue_uids == (1,)
    await env.cycle(None, ready=(1, 0))
    assert env.queue_uids == ()
    assert [item.request.uid for item in env.completed] == [0, 1]
    assert [item.lane for item in env.completed] == [0, 0]
    await env.finish(observe_cycles=2)
    ledger = env.ledger()
    assert ledger["accepted"] == 2
    assert ledger["completed"] == 2
    assert ledger["outstanding"] == 0
    assert ledger["checks"] == ledger["passed"]
    assert ledger["checks"] > 0


async def test_envcheck_real_dut_partial_accept_and_retry(env):
    """Partial prefix acceptance returns rejected lane1 for lane0 retry."""
    await env.cycle(InputOffer(lane0=request(0)), ready=(0, 0))
    assert env.queue_uids == (0,)
    pair = InputOffer(lane0=request(1), lane1=request(2))
    result = await env.cycle(pair, ready=(0, 0))
    assert result.accepted_lanes == (0,)
    assert result.rejected_lanes == (1,)
    assert env.queue_uids == (0, 1)
    # Drain old head so the rejected request can be re-presented on lane 0.
    await env.cycle(None, ready=(1, 0))
    assert env.queue_uids == (1,)
    retry = await env.cycle(InputOffer(lane0=request(2)), ready=(0, 0))
    assert retry.accepted_lanes == (0,)
    assert env.queue_uids == (1, 2)
    await env.cycle(None, ready=(1, 1))
    both_fire_snapshot = env.checker.snapshots[-1]
    assert both_fire_snapshot.out_valid == (1, 1)
    assert both_fire_snapshot.out_ready == (1, 1)
    assert both_fire_snapshot.deq_ptr_move == (1, 1)
    assert [item.request.uid for item in env.completed] == [0, 1, 2]
    print(f"two-lane drain snapshot: {both_fire_snapshot}")
    await env.finish()
    assert env.ledger()["completed"] == 3


async def test_envcheck_real_dut_blocked_send_times_out(env):
    """Held offer must not be accepted while full and no output fires."""
    await env.cycle(InputOffer(lane0=request(0), lane1=request(1)), ready=(0, 0))
    assert env.queue_uids == (0, 1)
    checked_before = env.ledger()["cycles_checked"]
    with pytest.raises(DriverTimeoutError) as excinfo:
        await env.send(InputOffer(lane0=request(2)), ready=(0, 0), timeout_cycles=2)
    assert "not accepted within 2 cycles" in str(excinfo.value)
    assert env.ledger()["cycles_checked"] == checked_before + 2
    assert env.checker._active_offer is None
    assert env.queue_uids == (0, 1)
    assert env.ledger()["accepted"] == 2
    print(f"zero-accept timeout at promised point: {excinfo.value}")
    # finish still sees the two real outstanding requests; drain them normally.
    with pytest.raises(AssertionError):
        await env.finish()
    await env.cycle(None, ready=(1, 1))
    assert env.queue_uids == ()
    await env.finish()


async def test_envcheck_real_dut_reset_cancels_outstanding(env):
    """Reset clears queued state and cancels old UIDs; new UID can complete."""
    await env.cycle(
        InputOffer(
            lane0=Request(0, request(0).payload, credit=False),
            lane1=request(1),
        ),
        ready=(0, 0),
    )
    assert env.queue_uids == (0, 1)
    await env.reset(cycles=2)
    assert env.queue_uids == ()
    assert env.ledger()["cancelled"] == 2
    reset_snapshot = env.checker.snapshots[-1]
    assert reset_snapshot.reset == 1
    assert reset_snapshot.empty == 1
    print(f"reset cancel snapshot: {reset_snapshot}")
    result = await env.cycle(InputOffer(lane0=request(5)), ready=(0, 0))
    assert result.accepted_lanes == (0,)
    await env.cycle(None, ready=(1, 0))
    assert [item.request.uid for item in env.completed] == [5]
    await env.finish()
    ledger = env.ledger()
    assert ledger["cancelled"] == 2
    assert ledger["completed"] == 1


async def test_envcheck_real_dut_monitor_path_reports_single_error(env):
    """A single wrong expected payload is raised at the real monitor checkpoint."""
    await env.reset(cycles=1)
    req0 = request(0)
    await env.cycle(InputOffer(lane0=req0), ready=(0, 0))
    assert env.queue_uids == (0,)
    snapshots_before = len(env.checker.snapshots)
    wrong = Request(
        uid=0,
        payload=Payload(
            addr=req0.payload.addr,
            vaddr=req0.payload.vaddr,
            data=req0.payload.data ^ 1,
            mask=req0.payload.mask,
            wline=req0.payload.wline,
        ),
        credit=req0.credit,
    )
    env.checker.model.queue[0] = wrong
    with pytest.raises(ScoreboardMismatch) as excinfo:
        await env.cycle(None, ready=(1, 0))
    assert "out_payload[0]" in str(excinfo.value)
    assert env.checker.first_error is excinfo.value
    assert env.checker._active_offer is None
    assert env.queue_uids == (0,)
    assert len(env.checker.snapshots) == snapshots_before
    print(f"REAL-DUT monitor-path single error: {excinfo.value}")
    with pytest.raises(AssertionError) as finish_exc:
        await env.finish()
    assert "earlier failure" in str(finish_exc.value)
    assert env.queue_uids == (0,)
    assert env.ledger()["outstanding"] == 1


async def test_envcheck_real_dut_illegal_ready_prefix_rejected(env):
    """Static ready prefix domain check rejects 01 and drives 00/10/11."""
    await env.reset(cycles=1)
    with pytest.raises(LegalDomainError) as excinfo:
        env.set_ready(0, 1)
    assert "io_toSbuffer_req_1_ready requires io_toSbuffer_req_0_ready" in str(
        excinfo.value
    )
    assert env.driver._ready_state == (0, 0)
    print(f"static ready prefix rejection: {excinfo.value}")
    for pair in ((0, 0), (1, 0), (1, 1), (0, 0)):
        result = await env.cycle(None, ready=pair)
        assert result.accepted_lanes == ()
        assert env.checker.snapshots[-1].out_ready == pair
    await env.finish()


# ---------------------------------------------------------------------------
# Synthetic checker positive / single-error controls
# ---------------------------------------------------------------------------


def test_envcheck_checker_positive_and_reset_cancel():
    """Legal cycle controls pass; invalid-lane payload is ignored; reset cancels."""
    req0 = request(0, credit=False)
    checker = checker_with_queued(req0)
    assert checker.queue_uids == (0,)
    # n=1 credit=false, lane0 fires => ready capacity 2, no pulse, payload compared.
    checker.observe(
        snapshot(
            2,
            in_ready=(1, 1),
            out_ready=(1, 0),
            out_valid=(1, 0),
            out_payload=(req0.payload, payload(0xDEAD)),
            deq_ptr_move=(0, 0),
            empty=0,
        )
    )
    assert checker.completed[0].request.uid == 0
    checker.assert_drained()
    status = checker.scoreboard.status
    assert status.checked == 2
    assert status.passed == 2
    assert status.failed == 0

    # Same-cycle output fire and new input accept: consume the old head and
    # append the accepted request from the same all-channel snapshot.
    req2 = request(2)
    checker3 = checker_with_queued(req0)
    checker3.set_active_offer(InputOffer(lane0=req2))
    checker3.observe(
        snapshot(
            4,
            in_valid=(1, 0),
            in_ready=(1, 1),
            in_payload=(req2.payload, ZERO),
            in_credit=(1, 1),
            out_ready=(1, 0),
            out_valid=(1, 0),
            out_payload=(req0.payload, payload(0xDEAD)),
            deq_ptr_move=(0, 0),
            empty=0,
        )
    )
    assert checker3.queue_uids == (2,)
    assert [item.request.uid for item in checker3.completed] == [0]
    checker3.set_active_offer(None)
    checker3.observe(
        snapshot(
            5,
            in_ready=(1, 1),
            out_ready=(1, 0),
            out_valid=(1, 0),
            out_payload=(req2.payload, ZERO),
            deq_ptr_move=(1, 0),
            empty=0,
        )
    )
    assert checker3.queue_uids == ()
    assert [item.request.uid for item in checker3.completed] == [0, 2]
    checker3.assert_drained()
    status3 = checker3.scoreboard.status
    assert status3.checked == 3
    assert status3.passed == 3
    assert status3.failed == 0
    print(f"same-cycle consume+accept ledger: {checker3.ledger()}")

    # Reset snapshot with garbage invalid-lane payload still passes: invalid
    # lane payload is not compared (R-RESET-DATA-OPEN), old UID is cancelled.
    req1 = request(1)
    checker2 = checker_with_queued(req1)
    checker2.observe(
        snapshot(
            3,
            reset=1,
            in_ready=(1, 1),
            out_valid=(0, 0),
            out_payload=(payload(0xBEEF), payload(0xCAFE)),
            empty=1,
        )
    )
    assert checker2.queue_uids == ()
    assert checker2.model.cancelled == {1: req1}
    checker2.assert_drained()


def test_envcheck_checker_single_error_controls():
    """Each representative single-error snapshot is rejected at its check point."""
    # Wrong payload field on valid output lane (C-PAYLOAD / C-ORDER).
    req0 = request(0)
    checker = checker_with_queued(req0)
    wrong_payload = Payload(
        addr=req0.payload.addr,
        vaddr=req0.payload.vaddr,
        data=req0.payload.data ^ 1,
        mask=req0.payload.mask,
        wline=req0.payload.wline,
    )
    with pytest.raises(ScoreboardMismatch) as excinfo:
        checker.observe(
            snapshot(
                2,
                in_ready=(1, 0),
                out_valid=(1, 0),
                out_payload=(wrong_payload, ZERO),
                empty=0,
            )
        )
    assert "out_payload[0]" in str(excinfo.value)
    assert checker.first_error is excinfo.value
    print(f"C-PAYLOAD wrong field: {excinfo.value}")

    # Wrong identity/order: two entries swapped on lanes (C-ORDER).
    req0, req1 = request(0), request(1)
    checker = checker_with_queued(req0, req1)
    with pytest.raises(ScoreboardMismatch) as excinfo:
        checker.observe(
            snapshot(
                2,
                in_ready=(0, 0),
                out_valid=(1, 1),
                out_payload=(req1.payload, req0.payload),
                empty=0,
            )
        )
    assert "out_payload[0]" in str(excinfo.value)
    assert "out_payload[1]" in str(excinfo.value)
    print(f"C-ORDER swapped identity: {excinfo.value}")

    # Wrong ready capacity 2-n+d and lane1 gating (C-ADMIT / C-REUSE).
    req_ready = request(0)
    checker = checker_with_queued(req_ready)
    with pytest.raises(ScoreboardMismatch) as excinfo:
        checker.observe(
            snapshot(
                2,
                in_ready=(1, 1),
                out_valid=(1, 0),
                out_payload=(req_ready.payload, ZERO),
                empty=0,
            )
        )
    assert "in_ready[1]" in str(excinfo.value)
    print(f"C-ADMIT wrong ready capacity: {excinfo.value}")

    # Wrong empty flag (C-EMPTY).
    checker = EnterSbufferChecker()
    with pytest.raises(ScoreboardMismatch) as excinfo:
        checker.observe(snapshot(1, empty=0))
    assert "empty" in str(excinfo.value)
    print(f"C-EMPTY wrong empty flag: {excinfo.value}")

    # Wrong credit pulse: credit=false must not pulse (C-CREDIT).
    req_credit = request(0, credit=False)
    checker = checker_with_queued(req_credit)
    with pytest.raises(ScoreboardMismatch) as excinfo:
        checker.observe(
            snapshot(
                2,
                in_ready=(1, 1),
                out_ready=(1, 0),
                out_valid=(1, 0),
                out_payload=(req_credit.payload, ZERO),
                deq_ptr_move=(1, 0),
                empty=0,
            )
        )
    assert "deq_ptr_move[0]" in str(excinfo.value)
    print(f"C-CREDIT wrong pulse: {excinfo.value}")

    # Unexpected output valid when the model queue is empty (C-ORDER).
    checker = EnterSbufferChecker()
    with pytest.raises(ScoreboardMismatch) as excinfo:
        checker.observe(
            snapshot(
                1,
                out_valid=(1, 0),
                out_payload=(payload(), ZERO),
                empty=1,
            )
        )
    assert "out_valid[0]" in str(excinfo.value)
    print(f"C-ORDER unexpected output: {excinfo.value}")

    # Reset must abort old UID; residual output is rejected (C-RESET).
    req_reset = request(0)
    checker = checker_with_queued(req_reset)
    with pytest.raises(ScoreboardMismatch) as excinfo:
        checker.observe(
            snapshot(
                2,
                reset=1,
                out_valid=(1, 0),
                out_payload=(req_reset.payload, ZERO),
                empty=0,
            )
        )
    assert "out_valid[0]" in str(excinfo.value)
    assert "empty" in str(excinfo.value)
    print(f"C-RESET residual output: {excinfo.value}")

    # Duplicate response after completion is rejected (C-ORDER exactly-once).
    req = request(0)
    checker = checker_with_queued(req)
    checker.observe(
        snapshot(
            2,
            in_ready=(1, 1),
            out_ready=(1, 0),
            out_valid=(1, 0),
            out_payload=(req.payload, ZERO),
            deq_ptr_move=(1, 0) if req.credit else (0, 0),
            empty=0,
        )
    )
    with pytest.raises(ScoreboardMismatch) as excinfo:
        checker.observe(
            snapshot(
                3,
                out_ready=(1, 0),
                out_valid=(1, 0),
                out_payload=(req.payload, ZERO),
                empty=1,
            )
        )
    assert "out_valid[0]" in str(excinfo.value)
    print(f"C-ORDER duplicate response: {excinfo.value}")


def test_envcheck_first_error_is_sticky_and_cleanup_never_rewrites():
    """First observed comparison failure wins over later mismatches."""
    req = request(0)
    checker = checker_with_queued(req)
    with pytest.raises(ScoreboardMismatch) as first:
        checker.observe(
            snapshot(
                2,
                in_ready=(1, 0),
                out_valid=(1, 0),
                out_payload=(payload(0x10), ZERO),
                empty=0,
            )
        )
    first_error = checker.first_error
    assert first_error is first.value
    assert "out_payload[0]" in str(first_error)
    failed_before = checker.scoreboard.status.failed
    # Later mismatches must not raise again, replace first_error, or advance
    # the ledger past the failed cycle.
    checker.observe(
        snapshot(
            3,
            reset=1,
            out_valid=(1, 1),
            out_payload=(payload(0x20), payload(0x30)),
            empty=0,
        )
    )
    assert checker.first_error is first_error
    assert checker.queue_uids == (0,)
    assert checker.model.cycles_checked == 1
    assert checker.scoreboard.status.failed == failed_before
    print(f"sticky first error: {first_error}")


def test_envcheck_completion_and_facility_errors():
    """Dropped responses and driver/domain violations fail at explicit points."""
    # Dropped response: accepted request never completed at finish.
    req = request(0)
    checker = checker_with_queued(req)
    with pytest.raises(AssertionError) as excinfo:
        checker.assert_drained()
    assert "UID 0" in str(excinfo.value)
    assert checker.queue_uids == (0,)
    print(f"completion dropped response: {excinfo.value}")

    # Active offer not withdrawn: finish rejects it rather than clearing it.
    active = EnterSbufferChecker()
    active.set_active_offer(InputOffer(lane0=request(0)))
    with pytest.raises(AssertionError) as excinfo:
        active.assert_drained()
    assert "input offer is still active at finish" in str(excinfo.value)
    print(f"completion active-offer rejection: {excinfo.value}")

    # Driver offer metadata disagrees with observed input valid/payload.
    checker = EnterSbufferChecker()
    offer = InputOffer(lane0=request(0))
    checker.set_active_offer(offer)
    with pytest.raises(EnvironmentProtocolError) as excinfo:
        checker.observe(snapshot(1, in_valid=(0, 0)))
    assert "does not match driver offer" in str(excinfo.value)
    print(f"input metadata mismatch: {excinfo.value}")

    # Illegal input valid prefix is rejected statically (lane1 without lane0).
    checker = EnterSbufferChecker()
    with pytest.raises(LegalDomainError) as excinfo:
        checker.observe(snapshot(1, in_valid=(0, 1)))
    assert "illegal input valid prefix" in str(excinfo.value)
    print(f"static valid prefix rejection: {excinfo.value}")

    # Illegal legal-domain encodings are rejected before driving the DUT.
    with pytest.raises(LegalDomainError):
        InputOffer(lane1=request(0))
    with pytest.raises(LegalDomainError):
        InputOffer(lane0=request(0), lane1=Request(1, request(1).payload, credit=False))
    with pytest.raises(LegalDomainError):
        InputOffer(lane0=request(0), lane1=request(0))
    with pytest.raises(LegalDomainError):
        Payload(addr=1 << 48, vaddr=0, data=0, mask=0, wline=0)
    with pytest.raises(LegalDomainError):
        Payload(addr=0, vaddr=1 << 50, data=0, mask=0, wline=0)
    with pytest.raises(LegalDomainError):
        Payload(addr=0, vaddr=0, data=1 << 128, mask=0, wline=0)
    with pytest.raises(LegalDomainError):
        Payload(addr=0, vaddr=0, data=0, mask=1 << 16, wline=0)
    with pytest.raises(LegalDomainError):
        Payload(addr=0, vaddr=0, data=0, mask=0, wline=2)
    with pytest.raises(LegalDomainError):
        Payload(addr=-1, vaddr=0, data=0, mask=0, wline=0)
    with pytest.raises(LegalDomainError):
        Payload(addr=True, vaddr=0, data=0, mask=0, wline=0)

    # UID identity: accepted UID cannot re-enter; offered UID cannot change data.
    accepted = checker_with_queued(request(0))
    with pytest.raises(EnvironmentProtocolError) as excinfo:
        accepted.set_active_offer(InputOffer(lane0=request(0)))
    assert "already entered the accepted ledger" in str(excinfo.value)
    print(f"identity accepted-UID reuse rejection: {excinfo.value}")

    changed = EnterSbufferChecker()
    changed.set_active_offer(InputOffer(lane0=request(0)))
    with pytest.raises(EnvironmentProtocolError) as excinfo:
        changed.set_active_offer(InputOffer(lane0=Request(0, payload(0xABC), True)))
    assert "reused with different request data" in str(excinfo.value)
    changed.set_active_offer(None)
    print(f"identity offered-UID mutation rejection: {excinfo.value}")


# ---------------------------------------------------------------------------
# Bundle ownership and duplicate claim controls
# ---------------------------------------------------------------------------


def test_envcheck_bundle_ownership_and_missing_field_controls(native_dut):
    """Real bundle binding is complete; missing/duplicate/width/direction fail."""
    ports = bind_dut_ports(native_dut)
    assert len(ports.specs) == 34
    assert len(ports.sources_for_owner("input_driver")) == 13
    assert len(ports.sources_for_owner("sink_ready_driver")) == 2
    assert len(ports.sources_for_owner("monitor")) == 17
    assert ports.sources_for_owner("execution") == ("clock",)
    assert ports.sources_for_owner("reset") == ("reset",)
    sources = [spec.source for spec in ports.specs.values()]
    assert len(sources) == len(set(sources))

    schema = build_schema()
    specs = build_specs()
    del schema["empty"]
    del specs["empty"]
    with pytest.raises(PortBindingError) as excinfo:
        bundle_mod._check_declared_ports(schema, specs, native_dut)
    assert "io_empty" in str(excinfo.value)

    duplicate = build_specs()
    duplicate["empty"] = PortSpec(
        "io_deqPtrMove_0", 1, DIRECTION_OUTPUT, "monitor"
    )
    with pytest.raises(PortOwnershipError) as excinfo:
        bundle_mod._check_declared_ports(build_schema(), duplicate, native_dut)
    assert "duplicate physical port bindings" in str(excinfo.value)

    conflict = build_specs()
    conflict["empty"] = PortSpec("io_empty", 1, DIRECTION_OUTPUT, "input_driver")
    with pytest.raises(PortOwnershipError) as excinfo:
        bundle_mod._check_declared_ports(build_schema(), conflict, native_dut)
    assert "cannot be owned by driving role" in str(excinfo.value)

    original = bundle_mod.build_specs
    wrong_width = original()
    wrong_width["empty"] = PortSpec("io_empty", 2, DIRECTION_OUTPUT, "monitor")
    bundle_mod.build_specs = lambda: wrong_width
    try:
        with pytest.raises(PortBindingError) as excinfo:
            bundle_mod.bind_dut_ports(native_dut)
        assert "width mismatch" in str(excinfo.value)
    finally:
        bundle_mod.build_specs = original

    wrong_direction = original()
    wrong_direction["empty"] = PortSpec("io_empty", 1, DIRECTION_INPUT, "input_driver")
    bundle_mod.build_specs = lambda: wrong_direction
    try:
        with pytest.raises(PortBindingError) as excinfo:
            bundle_mod.bind_dut_ports(native_dut)
        assert "direction mismatch" in str(excinfo.value)
    finally:
        bundle_mod.build_specs = original


async def test_envcheck_duplicate_driver_claim_rejected(native_dut):
    """Two drivers claiming the same real pins fail at Execution start."""
    ports = bind_dut_ports(native_dut)
    native_dut.InitClock("clock")
    backend = XCommClockBackend(native_dut.GetXClock())
    checker = EnterSbufferChecker()
    first = EnterSbufferDriver(ports, backend.clock, backend, checker, name="driver_a")
    second = EnterSbufferDriver(ports, backend.clock, backend, checker, name="driver_b")
    execution = Execution(backend, drivers=[first, second])
    try:
        with pytest.raises(Exception) as excinfo:
            async with execution:
                pass
        message = str(excinfo.value)
        assert "already have a driver" in message
    finally:
        close = getattr(backend, "close", None)
        if callable(close):
            close()


# ---------------------------------------------------------------------------
# Async fixture lifecycle: body first error vs independent cleanup error
# ---------------------------------------------------------------------------


async def test_envcheck_async_cleanup_preserves_body_first_error(native_dut):
    """Body first error is not masked by finish and cleanup never clears debt."""
    environment = EnterSbufferEnv(native_dut)
    body_error = AssertionError("body-first-error")
    with pytest.raises(AssertionError) as excinfo:
        async with environment:
            await environment.cycle(InputOffer(lane0=request(0)), ready=(0, 0))
            assert environment.queue_uids == (0,)
            raise body_error
    assert excinfo.value is body_error
    assert environment._closed
    assert environment.cleanup_errors == ()
    assert environment.queue_uids == (0,)
    assert environment.ledger()["outstanding"] == 1
    # No duplicate finish error was injected; finish still reports real debt
    # and does not clear it.
    with pytest.raises(AssertionError) as finish_exc:
        await environment.finish()
    assert "UID 0" in str(finish_exc.value)
    assert environment.queue_uids == (0,)
    assert environment.ledger()["outstanding"] == 1
    print(f"body-first error kept through cleanup: {body_error}")


async def test_envcheck_async_cleanup_error_preserved_without_body_error(native_dut):
    """An independent cleanup error is forwarded when the body passes."""
    environment = EnterSbufferEnv(native_dut)
    cleanup_error = RuntimeError("injected-execution-cleanup-failure")
    wrapper = _FailingCleanupExecution(environment.execution, cleanup_error)
    environment.execution = wrapper
    with pytest.raises(RuntimeError) as excinfo:
        async with environment:
            pass
    assert excinfo.value is cleanup_error
    assert wrapper.exited
    assert environment._closed
    assert environment.cleanup_errors == (cleanup_error,)
    print(f"cleanup error preserved: {cleanup_error}")


async def test_envcheck_async_cleanup_error_does_not_mask_body_error(native_dut):
    """Independent cleanup error stays recorded without rewriting body first error."""
    environment = EnterSbufferEnv(native_dut)
    cleanup_error = RuntimeError("injected-execution-cleanup-failure")
    wrapper = _FailingCleanupExecution(environment.execution, cleanup_error)
    environment.execution = wrapper
    body_error = AssertionError("body-first-error")
    with pytest.raises(AssertionError) as excinfo:
        async with environment:
            await environment.cycle(InputOffer(lane0=request(0)), ready=(0, 0))
            raise body_error
    assert excinfo.value is body_error
    assert wrapper.exited
    assert environment._closed
    assert environment.cleanup_errors == (cleanup_error,)
    notes = getattr(body_error, "__notes__", [])
    assert any(
        "injected-execution-cleanup-failure" in note for note in notes
    ), notes
    assert environment.queue_uids == (0,)
    assert environment.ledger()["outstanding"] == 1
    with pytest.raises(AssertionError) as finish_exc:
        await environment.finish()
    assert "UID 0" in str(finish_exc.value)
    assert environment.queue_uids == (0,)
    print(f"body first error notes with cleanup: {notes}")


# ---------------------------------------------------------------------------
# Transaction API contract: field validation and distinct lifecycle stages
# ---------------------------------------------------------------------------


def test_envcheck_transaction_field_and_credit_contract():
    """Unknown/missing fields and illegal domain encodings fail explicitly."""
    with pytest.raises(TypeError) as excinfo:
        Payload(addr=0, vaddr=0, data=0, mask=0, wline=0, extra=1)
    assert "extra" in str(excinfo.value)
    with pytest.raises(TypeError) as excinfo:
        Payload(addr=0, vaddr=0, data=0, mask=0)
    assert "wline" in str(excinfo.value)
    with pytest.raises(TypeError) as excinfo:
        Request(uid=0, payload=ZERO)
    assert "credit" in str(excinfo.value)
    with pytest.raises(TypeError) as excinfo:
        Request(uid=0, payload=ZERO, credit=True, extra=1)
    assert "extra" in str(excinfo.value)
    with pytest.raises(TypeError) as excinfo:
        InputOffer(lane0=request(0), extra=1)
    assert "extra" in str(excinfo.value)
    with pytest.raises(TypeError) as excinfo:
        InputOffer(lane0={"uid": 0})
    assert "lane0 must be a Request or None" in str(excinfo.value)
    with pytest.raises(LegalDomainError) as excinfo:
        InputOffer()
    assert "must offer lane0" in str(excinfo.value)
    with pytest.raises(LegalDomainError):
        Request(uid=0, payload=ZERO, credit=1)
    with pytest.raises(LegalDomainError):
        Request(uid=True, payload=ZERO, credit=True)
    # CompletedTransfer binds identity to the observed valid-lane payload.
    req = request(3)
    with pytest.raises(EnvironmentProtocolError):
        CompletedTransfer(tick=1, lane=0, request=req, payload=payload(0x999))
    with pytest.raises(LegalDomainError):
        CompletedTransfer(tick=1, lane=2, request=req, payload=req.payload)
    print("transaction field/credit contract errors verified")


async def test_envcheck_real_dut_offer_accept_complete_receive_api(env):
    """Offer/accept, completion/receive and finish are distinct stable stages."""
    await env.reset(cycles=1)
    req0, req1 = request(10), request(11)
    with pytest.raises(TypeError):
        await env.cycle({"lane0": req0})
    with pytest.raises(TypeError):
        await env.send({"lane0": req0})

    result = await env.cycle(InputOffer(lane0=req0, lane1=req1), ready=(0, 0))
    assert result.accepted_lanes == (0, 1)
    assert result.accepted == (req0, req1)
    assert result.rejected == ()
    # Acceptance is not completion: nothing has fired on the output yet.
    assert env.completed == ()
    assert env.queue_uids == (10, 11)
    assert env.accepted_uids == (10, 11)
    assert env.completed_uids == ()

    first = await env.receive(ready=(1, 0), timeout_cycles=2)
    assert isinstance(first, CompletedTransfer)
    assert first.request == req0 and first.payload == req0.payload
    assert first.lane == 0
    second = await env.receive(ready=(1, 0), timeout_cycles=2)
    assert second.request == req1 and second.payload == req1.payload
    assert second.lane == 0
    assert env.completed_uids == (10, 11)
    assert env.queue_uids == ()
    await env.finish()

    # A ready=(1,1) cycle can complete both lanes; receive returns them in
    # completion order without driving another cycle.
    await env.reset(cycles=1)
    req2, req3 = request(12), request(13)
    await env.cycle(InputOffer(lane0=req2, lane1=req3), ready=(0, 0))
    lane0_done = await env.receive(ready=(1, 1), timeout_cycles=1)
    assert lane0_done.request == req2 and lane0_done.lane == 0
    lane1_done = await env.receive(ready=(1, 0), timeout_cycles=1)
    assert lane1_done.request == req3 and lane1_done.lane == 1
    await env.finish()

    # No outstanding output: receive times out at its promised point.
    with pytest.raises(DriverTimeoutError) as excinfo:
        await env.receive(ready=(1, 0), timeout_cycles=1)
    assert "no completion within 1 cycles" in str(excinfo.value)
    await env.finish()
