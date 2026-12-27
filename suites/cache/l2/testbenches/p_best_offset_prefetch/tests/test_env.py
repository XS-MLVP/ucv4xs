"""Positive and single-fault controls for the real-DUT test environment."""

import pytest
from toffee import ScoreboardMismatch

from suites.cache.l2.testbenches.p_best_offset_prefetch.env import PrefetchEnv
from suites.cache.l2.testbenches.p_best_offset_prefetch.env.bundle import PrefetchBundle
from suites.cache.l2.testbenches.p_best_offset_prefetch.env.driver import PrefetchDriver
from suites.cache.l2.testbenches.p_best_offset_prefetch.transactions import Control, DftAccess, ReqPayload, RequestExpectation, Train, TrainOffer


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


async def test_train_monitor_phase_and_coverage(p_best_offset_prefetch_env):
    await p_best_offset_prefetch_env.reset()
    idle = await p_best_offset_prefetch_env.step(control=Control(delay=12), req_ready=True)
    assert idle.after.tick == idle.before.tick + 1
    assert not idle.before.clocks and idle.after.clocks
    assert not idle.before.edge.train_fire
    assert idle.before.delay == idle.after.delay == 12

    with pytest.raises(TypeError, match="source"):
        Train(tag=0x81234567, set=0x21C, need_t=True)
    with pytest.raises(TypeError, match="source_code"):
        Train(tag=0x81234567, set=0x21C, need_t=True, source=0x52, source_code=0)
    with pytest.raises(ValueError, match="TRAIN source"):
        Train(tag=0x81234567, set=0x21C, need_t=True, source=256)

    train = Train(tag=0x81234567, set=0x21C, need_t=True, source=0x52)
    accepted = await p_best_offset_prefetch_env.accept(TrainOffer("sample", train, None), within=260)
    assert accepted.before.train == train
    assert accepted.before.edge.train_fire
    assert not accepted.before.edge.req_fire
    progress = p_best_offset_prefetch_env.train_progress((accepted.before.edge.epoch, "sample"))
    assert progress.issued.train_valid
    assert progress.issued.cycle <= accepted.before.edge.cycle
    assert progress.accepted == accepted.before.edge
    assert progress.first_req is None and progress.retired is None
    await p_best_offset_prefetch_env.finish(timeout_cycles=0, observe_cycles=2)
    points = p_best_offset_prefetch_env.read_coverage("ingress")["points"]
    train_point = next(point for point in points if point["name"] == "train_fire")
    counts = train_point["counts"]
    assert counts["accepted"] == 1
    assert counts["idle"] >= 3


async def _known_return(p_best_offset_prefetch_env, *, bank=1):
    first = 0x155
    await p_best_offset_prefetch_env.step(dft=DftAccess(bank, addr_rd=7, addr=8, write=True, word=first,
                                 mask=(1 << 64) - 1, selected_oh=True))
    await p_best_offset_prefetch_env.step(dft=DftAccess(bank, addr_rd=7, addr=8, read=True))
    returned = await p_best_offset_prefetch_env.step()
    assert returned.after.read_data[bank] == first


async def test_bore_read_phase(p_best_offset_prefetch_env):
    await _known_return(p_best_offset_prefetch_env)
    old = 0x155
    new = 0x8027
    # Same selected BORE target and mask, but the bank bit is low.
    await p_best_offset_prefetch_env.step(dft=DftAccess(1, addr_rd=7, addr=8, write=True, word=new,
                                 mask=(1 << 64) - 1, selected_oh=False))
    await p_best_offset_prefetch_env.step(dft=DftAccess(1, addr_rd=7, addr=8, read=True))
    masked = await p_best_offset_prefetch_env.step()
    assert masked.after.read_data[1] == old

    await p_best_offset_prefetch_env.step(dft=DftAccess(1, addr_rd=7, addr=8, write=True, word=new,
                                 mask=(1 << 64) - 1, selected_oh=True))
    trigger = await p_best_offset_prefetch_env.step(dft=DftAccess(1, addr_rd=7, addr=8, read=True))
    assert trigger.before.banks[1].read
    assert trigger.before.read_data[1] == trigger.after.read_data[1] == old
    returned = await p_best_offset_prefetch_env.step()
    assert not returned.before.banks[1].read
    assert returned.before.edge.cycle == trigger.before.edge.cycle + 1
    assert returned.before.read_data[1] == old
    assert returned.after.read_data[1] == new
    await p_best_offset_prefetch_env.finish(timeout_cycles=0)


async def test_dft_api_checks_history_before_drive(p_best_offset_prefetch_env):
    await p_best_offset_prefetch_env.reset()
    idle = await p_best_offset_prefetch_env.step()
    read = DftAccess(1, addr_rd=7, addr=8, read=True)
    with pytest.raises(ValueError, match="independently known initial word"):
        await p_best_offset_prefetch_env.read_dft(read)
    with pytest.raises(ValueError, match="independently known initial word"):
        await p_best_offset_prefetch_env.step(dft=DftAccess(1, addr_rd=7, addr=8, write=True, word=0x5A,
                                     mask=0xF, selected_oh=True))

    write = await p_best_offset_prefetch_env.step(dft=DftAccess(1, addr_rd=7, addr=8, write=True, word=0x5A,
                                         mask=(1 << 64) - 1, selected_oh=True))
    assert write.before.edge.cycle == idle.before.edge.cycle + 1
    assert (await p_best_offset_prefetch_env.read_dft(read)).after_e1 == 0x5A
    await p_best_offset_prefetch_env.step(dft=DftAccess(1, addr_rd=7, addr=8, write=True, word=0xC3,
                                 mask=0xF, selected_oh=True))
    returned = await p_best_offset_prefetch_env.read_dft(read)
    assert returned.command.selected and returned.command.read
    assert (returned.command.addr_rd, returned.command.addr) == (7, 8)
    assert returned.before == returned.after_e == 0x5A
    assert returned.after_e1 == returned.after_e2 == 0x53
    await p_best_offset_prefetch_env.finish(timeout_cycles=0)


async def test_duplicate_claim_rejected(p_best_offset_prefetch_env, p_best_offset_prefetch_native_dut):
    duplicate = PrefetchDriver(PrefetchBundle(p_best_offset_prefetch_native_dut))
    with pytest.raises((RuntimeError, ValueError), match="(?i)claim|owner|driver"):
        async with duplicate:
            pytest.fail("duplicate driver acquired a native input")
    await p_best_offset_prefetch_env.step()
    await p_best_offset_prefetch_env.finish(timeout_cycles=0)


async def test_bore_wrong_expected_word_rejected(p_best_offset_prefetch_native_dut, monkeypatch):
    async with PrefetchEnv(p_best_offset_prefetch_native_dut, capture=False).running() as environment:
        await _known_return(environment)
        model = environment._checker._dft_words
        correct = model.apply

        def wrong_word(access):
            expected = correct(access)
            return None if expected is None else expected ^ 1

        monkeypatch.setattr(model, "apply", wrong_word)
        await environment.step(dft=DftAccess(1, addr_rd=7, addr=8, read=True))
        with pytest.raises(ScoreboardMismatch, match=r"BORE bank 1 E\+1"):
            await environment.step()


async def test_missing_retirement_rejected(p_best_offset_prefetch_native_dut):
    train = Train(1, 2, True, 9)
    required = RequestExpectation(ReqPayload(1, 3, 0, True, 9, 9, 0), within=2)
    async with PrefetchEnv(p_best_offset_prefetch_native_dut, capture=False).running() as environment:
        await environment.step(control=Control(enable=False, feedback=1), req_ready=True)
        await environment.accept(TrainOffer("missing", train, required), within=260)
        with pytest.raises(AssertionError, match="unsettled REQ.*missing"):
            await environment.finish(timeout_cycles=0)
        with pytest.raises(AssertionError, match="missing REQ retirement.*missing"):
            await environment.finish(timeout_cycles=2)


async def test_unaccepted_offer_not_issued_by_finish(p_best_offset_prefetch_native_dut):
    async with PrefetchEnv(p_best_offset_prefetch_native_dut, capture=False).running() as environment:
        identity = environment.offer(TrainOffer("unsent", Train(1, 3, False, 7), None))
        with pytest.raises(AssertionError, match="unaccepted TRAIN unsent"):
            await environment.finish(timeout_cycles=2)
        progress = environment.train_progress(identity)
        assert progress.issued is None and progress.accepted is None
