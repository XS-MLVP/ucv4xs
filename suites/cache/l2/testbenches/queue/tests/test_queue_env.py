"""Self-check the Queue Bundle, driver, monitor, checker and obligation chain."""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.queue.checker import QueueChecker, QueueMismatch
from suites.cache.l2.testbenches.queue.coverage import EXTRA_FIELDS, check_local_sampling
from suites.cache.l2.testbenches.queue.model import ExpectedEdge, QueueModel
from suites.cache.l2.testbenches.queue.transactions import Offer, QueueSnapshot, ZERO_EXTRAS


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]

FIRST = (0x80000001, 0x201, 1, 0x81, 0x80000000001)
SECOND = (0x12345678, 0x12, 0, 0x22, 0xFEDCBA987)
ZERO = (0, 0, 0, 0, 0)


class PortOverride:
    """Present one malformed export while reusing the other real ports."""

    def __init__(self, dut, name, replacement):
        self.dut = dut
        self.name = name
        self.replacement = replacement

    def __getattr__(self, name):
        if name == self.name:
            return self.replacement
        return getattr(self.dut, name)


def _snapshot(head=None, *, offer=None, ready=False, reset=False):
    payload = offer.payload if offer is not None else ZERO
    return QueueSnapshot(
        reset=reset,
        ready=ready,
        enq=offer.payload if offer is not None else None,
        extras=offer.extras if offer is not None else None,
        head=head,
        raw_enq=payload,
    )


def test_native_queue_bundle(queue_native_dut):
    from suites.cache.l2.testbenches.queue.env import QueueBundle

    bundle = QueueBundle(queue_native_dut)
    assert bundle.read("reset") == 0
    assert bundle.read("io_deq_valid") == 0

    for name, replacement, message in (
        (
            "io_deq_bits_vaddr",
            None,
            "missing Queue export port io_deq_bits_vaddr",
        ),
        ("io_deq_bits_vaddr", queue_native_dut.io_deq_bits_tag, "width 44"),
        ("io_deq_bits_tag", queue_native_dut.io_enq_bits_tag, "IsOutIO"),
        ("io_enq_valid", queue_native_dut.reset, "aliases reset"),
    ):
        with pytest.raises(ValueError, match=message):
            QueueBundle(PortOverride(queue_native_dut, name, replacement))

    with pytest.raises(ValueError, match="no export port missing"):
        bundle.read("missing")

    lease = bundle.claim()
    try:
        with pytest.raises(RuntimeError, match="already claimed"):
            QueueBundle(queue_native_dut).claim()
        with pytest.raises(ValueError, match="cannot write clock"):
            lease.drive({"clock": 1})
        with pytest.raises(ValueError, match="cannot write io_deq_valid"):
            lease.drive({"io_deq_valid": 1})
        with pytest.raises(ValueError, match="out of range for io_deq_ready"):
            lease.drive({"io_deq_ready": 2})
        lease.drive({"io_deq_ready": 1})
        assert bundle.read("io_deq_ready") == 1
        lease.drive({"io_deq_ready": 0})
    finally:
        lease.close()

    with pytest.raises(RuntimeError, match="claim is inactive"):
        lease.drive({"io_deq_ready": 1})
    QueueBundle(queue_native_dut).claim().close()


async def test_queue_native_handoff_and_reset(queue_env):
    async with queue_env:
        first = await queue_env.step(Offer(1, FIRST, ZERO_EXTRAS), ready=True)
        assert first.enq == FIRST
        assert first.transfer is None
        assert first.after == FIRST
        assert first.offered_uid == first.expected_accepted_uid == 1
        assert first.expected_rejected_uid is None
        assert first.delivered_uid is None

        swap = await queue_env.step(Offer(2, SECOND, ZERO_EXTRAS), ready=True)
        assert swap.before == FIRST
        assert swap.transfer == FIRST
        assert swap.after == SECOND
        assert swap.expected_accepted_uid == 2
        assert swap.delivered_uid == 1
        assert queue_env.checker.completed == (1,)

        reset = await queue_env.set_reset(True)
        assert reset.before_cycle == reset.after_cycle == swap.cycle
        assert reset.before == SECOND
        assert reset.after is None
        assert reset.cancelled_uids == (2,)
        assert queue_env.checker.cancelled == {2}
        assert queue_env.checker.outstanding == frozenset()

        held = await queue_env.step()
        assert held.reset
        assert held.before is None
        assert held.after is None

        pressure = await queue_env.step(Offer(4, SECOND, ZERO_EXTRAS))
        assert pressure.reset
        assert pressure.enq == SECOND
        assert pressure.offered_uid == 4
        assert pressure.expected_rejected_uid == 4
        assert pressure.expected_accepted_uid is None
        assert pressure.transfer is None
        assert pressure.delivered_uid is None

        assert (await queue_env.set_reset(False)).cancelled_uids == ()
        idle = await queue_env.step(ready=True)
        assert idle.transfer is None
        assert idle.after is None
        await queue_env.step(Offer(3, FIRST, ZERO_EXTRAS))
        received, = await queue_env.drain(limit=1)
        assert received.transfer == FIRST
        assert queue_env.checker.completed == (1, 3)
        assert (await queue_env.step(ready=True)).transfer is None
        queue_env.finish()


async def test_queue_monitor_detects_wrong_first_payload(queue_env, monkeypatch):
    async with queue_env:
        capture = queue_env._monitor.capture

        def corrupt_first_valid_head():
            snapshot = capture()
            if snapshot.head is None:
                return snapshot
            tag, index, need_t, source, vaddr = snapshot.head
            return replace(
                snapshot,
                head=(tag, index, need_t, source, vaddr ^ (1 << 43)),
            )

        # Inject one bad observation at the real monitor handoff. The actual
        # command, native driver, simulator and expected model remain in use.
        with monkeypatch.context() as patch:
            patch.setattr(queue_env._monitor, "capture", corrupt_first_valid_head)
            with pytest.raises(QueueMismatch, match="cycle 1 post-edge head"):
                await queue_env.step(Offer(10, FIRST, ZERO_EXTRAS))

        with pytest.raises(RuntimeError, match="failed native operation"):
            await queue_env.step(ready=True)


async def test_queue_finish_detects_undelivered_uid(queue_env):
    async with queue_env:
        await queue_env.step(Offer(20, FIRST, ZERO_EXTRAS))
        with pytest.raises(
            QueueMismatch, match=r"unsettled Queue UIDs: \[20\]"
        ):
            queue_env.finish()
        assert await queue_env.drain(limit=0) == ()
        with pytest.raises(
            QueueMismatch, match=r"unsettled Queue UIDs: \[20\]"
        ):
            queue_env.finish()
        drained, = await queue_env.drain(limit=1)
        assert drained.transfer == FIRST
        assert drained.delivered_uid == 20
        queue_env.finish()
        with pytest.raises(RuntimeError, match="already finished"):
            await queue_env.step(ready=True)
        with pytest.raises(RuntimeError, match="already finished"):
            await queue_env.set_reset(True)
        with pytest.raises(RuntimeError, match="already finished"):
            await queue_env.drain(limit=0)
        with pytest.raises(RuntimeError, match="already finished"):
            queue_env.finish()


async def test_queue_command_admission(queue_env):
    fields = {
        "vaddr": FIRST[4],
        "source": FIRST[3],
        "needT": FIRST[2],
        "set": FIRST[1],
        "tag": FIRST[0],
    }
    extras = {name: 0 for name in EXTRA_FIELDS}

    with pytest.raises(TypeError, match="extras"):
        Offer(30, FIRST)
    with pytest.raises(TypeError, match="extras"):
        Offer.from_fields(30, payload=fields)
    with pytest.raises(
        ValueError, match=r"missing=.*tag.*unknown=.*unknown_tag"
    ):
        Offer.from_fields(
            30,
            payload={
                **{
                    name: value
                    for name, value in fields.items()
                    if name != "tag"
                },
                "unknown_tag": 0,
            },
            extras=extras,
        )
    with pytest.raises(ValueError, match="extras field mismatch"):
        Offer.from_fields(30, payload=fields, extras={"hit": 0})
    with pytest.raises(ValueError, match="unknown=.*unknown_extra"):
        Offer.from_fields(
            30,
            payload=fields,
            extras={**extras, "unknown_extra": 0},
        )
    with pytest.raises(
        ValueError, match=r"payload\.vaddr requires an unsigned 44-bit integer"
    ):
        Offer.from_fields(30, payload={**fields, "vaddr": 1 << 44}, extras=extras)
    with pytest.raises(
        ValueError, match=r"payload\.tag requires an unsigned 32-bit integer"
    ):
        Offer.from_fields(30, payload={**fields, "tag": "x"}, extras=extras)
    with pytest.raises(
        ValueError, match=r"payload\.needT requires an unsigned 1-bit integer"
    ):
        Offer.from_fields(30, payload={**fields, "needT": True}, extras=extras)
    with pytest.raises(
        ValueError, match=r"extras\.hit requires an unsigned 1-bit integer"
    ):
        Offer.from_fields(
            30,
            payload=fields,
            extras={**extras, "hit": True},
        )
    with pytest.raises(
        ValueError,
        match=r"extras\.pfsource requires an unsigned 4-bit integer",
    ):
        Offer.from_fields(
            30,
            payload=fields,
            extras={**extras, "pfsource": 1 << 4},
        )
    offer = Offer.from_fields(30, payload=fields, extras=extras)
    assert offer.extras == ZERO_EXTRAS

    async with queue_env:
        with pytest.raises(TypeError, match="requires an Offer"):
            await queue_env.step({"uid": 30})
        with pytest.raises(ValueError, match="ready must be a bool"):
            await queue_env.step(offer, ready=1)
        with pytest.raises(ValueError, match="idle payload requires no offer"):
            await queue_env.step(offer, idle_payload=SECOND)
        idle = await queue_env.step(ready=True, idle_payload=SECOND)
        assert idle.cycle == 1
        assert idle.idle_payload == SECOND
        assert idle.enq is None
        assert idle.offered_uid is None
        assert idle.transfer is None
        assert idle.before is None
        assert idle.after is None

        launch = await queue_env.step(offer, ready=True)
        assert launch.cycle == 2
        assert launch.enq == FIRST
        assert launch.after == FIRST
        assert launch.transfer is None
        assert launch.delivered_uid is None

        with pytest.raises(ValueError, match="UID already used: 30"):
            await queue_env.step(offer, ready=True)

        received, = await queue_env.drain(limit=1)
        assert received.cycle == 3
        assert received.transfer == FIRST
        assert received.delivered_uid == 30
        tail = await queue_env.step(ready=True)
        assert tail.cycle == 4
        assert tail.transfer is None
        assert tail.after is None
        queue_env.finish()


async def test_queue_api_state_transitions(queue_env, queue_native_dut):
    from suites.cache.l2.testbenches.queue.env import QueueEnv

    with pytest.raises(RuntimeError, match="must be entered"):
        queue_env.finish()
    with pytest.raises(RuntimeError, match="must be entered"):
        await queue_env.step()
    with pytest.raises(RuntimeError, match="must be entered"):
        await queue_env.drain()
    with pytest.raises(RuntimeError, match="must be entered"):
        await queue_env.set_reset(True)

    async with queue_env:
        other = QueueEnv(queue_native_dut, capture=False)
        with pytest.raises(RuntimeError, match="already claimed"):
            await other.__aenter__()

        with pytest.raises(ValueError, match="new boolean level"):
            await queue_env.set_reset(False)
        asserted = await queue_env.set_reset(True)
        assert asserted.cancelled_uids == ()
        with pytest.raises(ValueError, match="new boolean level"):
            await queue_env.set_reset(True)
        with pytest.raises(ValueError, match="reset released"):
            await queue_env.drain(limit=0)
        await queue_env.set_reset(False)
        with pytest.raises(ValueError, match="new boolean level"):
            await queue_env.set_reset(False)
        with pytest.raises(ValueError, match="nonnegative budget"):
            await queue_env.drain(limit=True)

    with pytest.raises(RuntimeError, match="must be entered"):
        queue_env.finish()


def test_model_rejects_illegal_state_transitions():
    model = QueueModel()
    offer = Offer(200, FIRST, ZERO_EXTRAS)

    with pytest.raises(TypeError, match="requires an Offer"):
        model.predict({"uid": 200}, ready=False)
    with pytest.raises(ValueError, match="ready must be a bool"):
        model.predict(None, ready=1)

    edge = model.predict(offer, ready=False)
    with pytest.raises(ValueError, match="stale occupancy"):
        model.commit(replace(edge, occupancy=1))
    with pytest.raises(ValueError, match="both accept and reject"):
        model.commit(replace(edge, accepted=offer, rejected=offer))
    model.commit(edge)
    with pytest.raises(ValueError, match="stale pre-edge head"):
        model.commit(replace(edge, occupancy=1))
    with pytest.raises(ValueError, match="reset level must be a bool"):
        model.set_reset(1)


def test_checker_rejects_wrong_order_duplicate_and_missing_completion():
    first = Offer(100, FIRST, ZERO_EXTRAS)
    second = Offer(101, SECOND, ZERO_EXTRAS)

    checker = QueueChecker()
    accept_first = ExpectedEdge(None, first, first, None, None, 0)
    checker.check_edge(
        1,
        first,
        False,
        False,
        _snapshot(offer=first),
        _snapshot(FIRST, offer=first),
        accept_first,
    )
    with pytest.raises(
        QueueMismatch, match="duplicate Queue proposal UID 100"
    ):
        checker.check_edge(
            1,
            first,
            False,
            False,
            _snapshot(offer=first),
            _snapshot(FIRST, offer=first),
            accept_first,
        )
    accept_second = ExpectedEdge(first, first, second, None, None, 1)
    checker.check_edge(
        2,
        second,
        False,
        False,
        _snapshot(FIRST, offer=second),
        _snapshot(FIRST, offer=second),
        accept_second,
    )

    wrong_order = ExpectedEdge(first, first, None, None, second, 2)
    with pytest.raises(QueueMismatch, match="cycle 3 dequeue"):
        checker.check_edge(
            3,
            None,
            True,
            False,
            _snapshot(FIRST, ready=True),
            _snapshot(FIRST, ready=True),
            wrong_order,
        )

    duplicate_checker = QueueChecker()
    duplicate_checker.check_edge(
        1,
        first,
        False,
        False,
        _snapshot(offer=first),
        _snapshot(FIRST, offer=first),
        accept_first,
    )
    complete_first = ExpectedEdge(first, None, None, None, first, 1)
    duplicate_checker.check_edge(
        2,
        None,
        True,
        False,
        _snapshot(FIRST, ready=True),
        _snapshot(None, ready=True),
        complete_first,
    )
    with pytest.raises(
        QueueMismatch,
        match="unexpected or duplicate Queue completion for UID 100",
    ):
        duplicate_checker.check_edge(
            3,
            None,
            True,
            False,
            _snapshot(FIRST, ready=True),
            _snapshot(None, ready=True),
            complete_first,
        )

    missing_checker = QueueChecker()
    missing_checker.check_edge(
        1,
        first,
        False,
        False,
        _snapshot(offer=first),
        _snapshot(FIRST, offer=first),
        accept_first,
    )
    with pytest.raises(QueueMismatch, match="model/checker outstanding UIDs"):
        missing_checker.finish(())


def test_queue_coverage_phase_controls():
    check_local_sampling()
