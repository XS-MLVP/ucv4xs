"""Self-check the actual Queue driver, monitor, checker and obligation chain."""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.queue.checker import QueueMismatch
from suites.cache.l2.testbenches.queue.coverage import check_local_sampling
from suites.cache.l2.testbenches.queue.transactions import Offer


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]

FIRST = (0x80000001, 0x201, 1, 0x81, 0x80000000001)
SECOND = (0x12345678, 0x12, 0, 0x22, 0xFEDCBA987)


async def test_queue_native_handoff_and_reset(queue_env):
    async with queue_env:
        first = await queue_env.step(Offer(1, FIRST), ready=True)
        assert first.enq == FIRST and first.transfer is None and first.after == FIRST
        assert first.offered_uid == first.expected_accepted_uid == 1
        assert first.expected_rejected_uid is None and first.delivered_uid is None

        swap = await queue_env.step(Offer(2, SECOND), ready=True)
        assert swap.before == FIRST and swap.transfer == FIRST and swap.after == SECOND
        assert swap.expected_accepted_uid == 2 and swap.delivered_uid == 1
        assert queue_env.checker.delivered == [1]

        reset = await queue_env.set_reset(True)
        assert reset.before_cycle == reset.after_cycle == swap.cycle
        assert reset.before == SECOND and reset.after is None
        assert reset.cancelled_uids == (2,)
        assert queue_env.checker.cancelled == {2}
        held = await queue_env.step()
        assert held.reset and held.before is None and held.after is None
        pressure = await queue_env.step(Offer(4, SECOND))
        assert pressure.reset and pressure.enq == SECOND and pressure.offered_uid == 4
        assert pressure.expected_rejected_uid == 4 and pressure.expected_accepted_uid is None
        assert pressure.transfer is None and pressure.delivered_uid is None

        assert (await queue_env.set_reset(False)).cancelled_uids == ()
        idle = await queue_env.step(ready=True)
        assert idle.transfer is None and idle.after is None
        await queue_env.step(Offer(3, FIRST))
        received, = await queue_env.drain()
        assert received.transfer == FIRST
        assert queue_env.checker.delivered == [1, 3]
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
            return replace(snapshot, head=(tag, index, need_t, source, vaddr ^ (1 << 43)))

        # Inject one bad observation at the real monitor handoff. The actual
        # command, native driver, simulator and expected model remain in use.
        with monkeypatch.context() as patch:
            patch.setattr(queue_env._monitor, "capture", corrupt_first_valid_head)
            with pytest.raises(QueueMismatch, match="cycle 1 post-edge head"):
                await queue_env.step(Offer(10, FIRST))

        with pytest.raises(RuntimeError, match="failed native operation"):
            await queue_env.step(ready=True)


async def test_queue_finish_detects_undelivered_uid(queue_env):
    async with queue_env:
        await queue_env.step(Offer(20, FIRST))
        with pytest.raises(QueueMismatch, match=r"unsettled Queue UIDs: \[20\]"):
            queue_env.finish()
        with pytest.raises(QueueMismatch, match=r"unsettled Queue UIDs: \[20\]"):
            await queue_env.drain(limit=0)
        drained, = await queue_env.drain(limit=1)
        assert drained.transfer == FIRST and drained.delivered_uid == 20
        queue_env.finish()


async def test_queue_command_admission(queue_env):
    fields = dict(vaddr=FIRST[4], source=FIRST[3], needT=FIRST[2], set=FIRST[1], tag=FIRST[0])
    with pytest.raises(ValueError, match=r"missing=.*tag.*unknown=.*unknown_tag"):
        Offer.from_fields(30, payload={
            **{name: value for name, value in fields.items() if name != "tag"}, "unknown_tag": 0,
        })
    with pytest.raises(ValueError, match="extras field mismatch"):
        Offer.from_fields(30, payload=fields, extras={"hit": 0})
    with pytest.raises(ValueError, match=r"payload\.vaddr requires an unsigned 44-bit value"):
        Offer.from_fields(30, payload={**fields, "vaddr": 1 << 44})
    with pytest.raises(ValueError, match=r"payload\.tag requires an unsigned 32-bit value"):
        Offer.from_fields(30, payload={**fields, "tag": "x"})
    offer = Offer.from_fields(30, payload=fields)

    async with queue_env:
        with pytest.raises(TypeError, match="requires an Offer"):
            await queue_env.step({"uid": 30})
        with pytest.raises(ValueError, match="ready must be a bool"):
            await queue_env.step(offer, ready=1)
        with pytest.raises(ValueError, match="idle payload requires no offer"):
            await queue_env.step(offer, idle_payload=SECOND)
        idle = await queue_env.step(ready=True, idle_payload=SECOND)
        assert idle.cycle == 1 and idle.idle_payload == SECOND
        assert idle.enq is None and idle.offered_uid is None and idle.transfer is None
        assert idle.before is None and idle.after is None

        launch = await queue_env.step(offer, ready=True)
        assert launch.cycle == 2 and launch.enq == FIRST and launch.after == FIRST
        assert launch.transfer is None and launch.delivered_uid is None
        with pytest.raises(ValueError, match="UID already used: 30"):
            await queue_env.step(offer, ready=True)
        received, = await queue_env.drain(limit=1)
        assert received.cycle == 3 and received.transfer == FIRST and received.delivered_uid == 30
        tail = await queue_env.step(ready=True)
        assert tail.cycle == 4 and tail.transfer is None and tail.after is None
        queue_env.finish()


def test_queue_coverage_phase_controls():
    check_local_sampling()
