import pytest
from toffee import Scoreboard, ScoreboardMismatch

from suites.memblock.dcache.testbenches.writeback_queue.env.ucagent import (
    Request,
    check_ack_ready,
    check_block_outputs,
    check_expected_ready,
    check_hold_snapshot,
    check_no_outstanding,
    check_response_beat,
)


def _payload_for(request, beat_index=0, source=0x11):
    if not request.hasData:
        data = 0
    elif beat_index == 0:
        data = request.data & ((1 << 256) - 1)
    else:
        data = (request.data >> 256) & ((1 << 256) - 1)
    return {
        "valid": 1,
        "opcode": request.opcode,
        "param": request.param,
        "size": 6,
        "source": source,
        "address": request.addr,
        "data": data,
        "corrupt": request.corrupt,
    }


@pytest.mark.selftest
@pytest.mark.envcheck
def test_response_comparison_paired_control():
    request = Request(
        addr=0x2000,
        data=(0x123456789ABCDEF << 256) | 0xFEDCBA987654321,
        param=5,
        voluntary=1,
        hasData=1,
        corrupt=0,
    )
    checker = Scoreboard("response_selftest")
    payload = _payload_for(request, beat_index=0)
    check_response_beat(checker, request, request.channel, payload, 0)

    wrong_opcode = dict(payload, opcode=payload["opcode"] ^ 1)
    with pytest.raises(ScoreboardMismatch):
        check_response_beat(checker, request, request.channel, wrong_opcode, 0)

    wrong_channel = dict(payload, address=request.addr)
    with pytest.raises(ScoreboardMismatch):
        check_response_beat(checker, request, request.channel ^ 1, wrong_channel, 0)

    wrong_data = dict(payload, data=payload["data"] ^ 1)
    with pytest.raises(ScoreboardMismatch):
        check_response_beat(checker, request, request.channel, wrong_data, 0)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_backpressure_hold_paired_control():
    request = Request(addr=0x2400, param=2, voluntary=1, hasData=0)
    checker = Scoreboard("hold_selftest")
    held = _payload_for(request)
    check_hold_snapshot(checker, held, dict(held), 0)

    changed = dict(held, data=held["data"] ^ 1)
    with pytest.raises(ScoreboardMismatch):
        check_hold_snapshot(checker, held, changed, 0)

    dropped = dict(held, valid=0)
    with pytest.raises(ScoreboardMismatch):
        check_hold_snapshot(checker, held, dropped, 0)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_block_and_ready_comparison_paired_control():
    checker = Scoreboard("block_selftest")
    active = [0x1000, 0x1040]
    conflicts = [
        (1, 0x1000),
        (1, 0x2040),
        (0, 0x1000),
        (1, 0x1040),
    ]
    check_block_outputs(checker, active, conflicts, [1, 0, 0, 1])

    with pytest.raises(ScoreboardMismatch):
        check_block_outputs(checker, active, conflicts, [0, 0, 0, 1])

    check_block_outputs(checker, [], conflicts, [0, 0, 0, 0])

    full = [0x1000 + i * 0x40 for i in range(18)]
    check_expected_ready(checker, full, 0x2000, 0)
    check_expected_ready(checker, [], 0x2000, 1)
    with pytest.raises(ScoreboardMismatch):
        check_expected_ready(checker, full, 0x2000, 1)
    with pytest.raises(ScoreboardMismatch):
        check_expected_ready(checker, [0x2000], 0x2000, 1)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_ack_and_completion_obligation_paired_control():
    checker = Scoreboard("completion_selftest")
    check_ack_ready(checker, {0x11}, 0x11, 0, 1)
    check_ack_ready(checker, {0x11}, 0x12, 0, 0)
    with pytest.raises(ScoreboardMismatch):
        check_ack_ready(checker, {0x11}, 0x12, 0, 1)
    with pytest.raises(ScoreboardMismatch):
        check_ack_ready(checker, {0x11}, 0x11, 0, 0)

    check_no_outstanding(checker, 0)
    with pytest.raises(ScoreboardMismatch):
        check_no_outstanding(checker, 1)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_real_dut_single_transaction(uca_writeback_queue_env):
    await uca_writeback_queue_env.reset()
    request = Request(
        addr=0x2000,
        data=(0xA5A5 << 256) | 0x5A5A,
        param=3,
        voluntary=1,
        hasData=1,
        corrupt=1,
    )
    await uca_writeback_queue_env.offer(request)
    response = await uca_writeback_queue_env.wait_response(timeout_cycles=20)
    assert response.request == request
    assert response.channel == request.channel
    assert response.beats == 2
    accepted = await uca_writeback_queue_env.ack(response.source, channel=response.channel)
    assert accepted
    await uca_writeback_queue_env.finish(timeout_cycles=20, observe_cycles=2)
