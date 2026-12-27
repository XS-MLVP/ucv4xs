"""Basic transaction API scenarios against the registered native DUT."""

import pytest

from suites.cache.l2.testbenches.p_best_offset_prefetch.transactions import Control, DftAccess, Train, TrainOffer


pytestmark = pytest.mark.api

RRT_STARTUP_EDGES = 256
TRAIN_ACCEPT_BUDGET = 260


async def _check_quiet_edges(p_best_offset_prefetch_env, count, *, control):
    for _ in range(count):
        cycle = await p_best_offset_prefetch_env.step(control=control, req_ready=True)
        assert cycle.before.train is None
        assert not cycle.before.edge.req_valid
        assert not cycle.after.edge.req_valid


async def _accept_silent_train(p_best_offset_prefetch_env, *, epoch, uid, train):
    accepted = await p_best_offset_prefetch_env.accept(TrainOffer(uid, train, None), within=TRAIN_ACCEPT_BUDGET)
    edge = accepted.before.edge
    identity = (epoch, uid)
    progress = p_best_offset_prefetch_env.train_progress(identity)

    assert accepted.before.train == train
    assert edge.epoch == epoch and edge.train_fire
    assert edge.req_ready and not edge.req_valid
    assert not accepted.after.edge.req_valid
    assert progress.identity == identity
    assert progress.issued is not None and progress.issued.train_valid
    assert progress.issued.epoch == epoch and progress.issued.train_block == train.block
    assert progress.issued.cycle <= edge.cycle
    assert progress.accepted == edge

    await p_best_offset_prefetch_env.finish(timeout_cycles=0, observe_cycles=3)
    assert p_best_offset_prefetch_env.train_progress(identity) == progress
    assert progress.first_req is None and progress.retired is None
    assert not progress.cancelled
    return accepted


@pytest.mark.scenario("S-CTRL-SEND", "S-TRAIN-ACCEPT")
async def test_train_accepts_with_sending_disabled(p_best_offset_prefetch_env):
    """P-INGRESS/P-CFG closed-gate control with a live REQ consumer."""
    released = await p_best_offset_prefetch_env.reset()
    disabled = Control(enable=False, feedback=1)
    await _check_quiet_edges(p_best_offset_prefetch_env, RRT_STARTUP_EDGES + 1, control=disabled)
    accepted = await _accept_silent_train(
        p_best_offset_prefetch_env, epoch=released.edge.epoch, uid="send-disabled",
        train=Train(tag=0x81234567, set=0x21C, need_t=True, source=0x52),
    )
    assert not accepted.before.edge.enable and accepted.before.edge.feedback == 1


@pytest.mark.scenario("S-RESET-EPOCH")
async def test_idle_reset_releases_into_new_train_epoch(p_best_offset_prefetch_env):
    """P-RESET idle control, followed by quiet recovery and a new acceptance."""
    old = await p_best_offset_prefetch_env.reset()
    enabled = Control(enable=True, feedback=1)
    await _check_quiet_edges(p_best_offset_prefetch_env, 1, control=enabled)

    # reset() checks stable low-phase assertion at the same native tick.
    released = await p_best_offset_prefetch_env.reset()
    assert released.edge.epoch == old.edge.epoch + 1
    assert not released.clocks and not released.reset
    assert not released.edge.train_valid and not released.edge.req_valid

    # Count release edges without using TRAIN ready as a reset-complete signal.
    await _check_quiet_edges(p_best_offset_prefetch_env, RRT_STARTUP_EDGES + 3, control=enabled)
    await _check_quiet_edges(p_best_offset_prefetch_env, 1, control=Control(enable=False, feedback=1))
    await _accept_silent_train(
        p_best_offset_prefetch_env, epoch=released.edge.epoch, uid="after-idle-reset",
        train=Train(tag=0x12345678, set=0x055, need_t=False, source=0xA3),
    )


@pytest.mark.scenario("S-DFT-WRITE", "S-DFT-READ")
async def test_student_partial_mask_returns_on_e_plus_one(p_best_offset_prefetch_env):
    """P-DFT isolated known-word history and first contractual read phase."""
    released = await p_best_offset_prefetch_env.reset()
    await _check_quiet_edges(p_best_offset_prefetch_env, RRT_STARTUP_EDGES, control=Control())

    # addr differs from addr_rd, the selected physical row.
    read = DftAccess(1, addr_rd=7, addr=8, read=True)
    old_word = 0x5A
    await p_best_offset_prefetch_env.step(dft=DftAccess(
        1, addr_rd=7, addr=8, write=True, word=old_word,
        mask=(1 << 64) - 1, selected_oh=True,
    ))
    initial = await p_best_offset_prefetch_env.read_dft(read)
    assert initial.after_e1 == initial.after_e2 == old_word

    # Row 8 is a different known word so an address mix-up is observable.
    neighbor_read = DftAccess(1, addr_rd=8, addr=7, read=True)
    neighbor_word = 0xB4
    await p_best_offset_prefetch_env.step(dft=DftAccess(
        1, addr_rd=8, addr=7, write=True, word=neighbor_word,
        mask=(1 << 64) - 1, selected_oh=True,
    ))
    assert (await p_best_offset_prefetch_env.read_dft(neighbor_read)).after_e1 == neighbor_word
    assert (await p_best_offset_prefetch_env.read_dft(read)).after_e1 == old_word

    write = await p_best_offset_prefetch_env.step(dft=DftAccess(
        1, addr_rd=7, addr=8, write=True, word=0xC3, mask=0x0F, selected_oh=True,
    ))
    assert write.before.read_data[1] == write.after.read_data[1] == old_word
    returned = await p_best_offset_prefetch_env.read_dft(read)
    command = returned.command
    assert command.epoch == released.edge.epoch
    assert command.cycle == write.before.edge.cycle + 1
    assert command.selected and command.read and not command.write
    assert (command.bank, command.addr_rd, command.addr) == (1, 7, 8)
    assert returned.before == returned.after_e == old_word
    assert returned.after_e1 == returned.after_e2 == 0x53

    neighbor = await p_best_offset_prefetch_env.read_dft(neighbor_read)
    assert neighbor.before == neighbor.after_e == 0x53
    assert neighbor.after_e1 == neighbor.after_e2 == neighbor_word
    await p_best_offset_prefetch_env.finish(timeout_cycles=0, observe_cycles=2)
