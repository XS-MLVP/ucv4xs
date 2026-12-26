"""Directed native-coverage closure tests for FrontendBridge.

The current full run leaves a small set of exported passthrough data/address
bits untoggled because the seeded random payloads did not exercise both
directions on every bit.  This directed case drives complementary all-ones and
all-zero legal payloads (two transactions per pattern so both slots of each
two-deep queue are written) through all three A and D paths, using only the
transaction API, the independent expected_output_fields oracle and the
existing checker/scoreboard/finish obligations.
"""

import pytest

from env import minimal_a_request, minimal_d_response
from transactions import expected_output_fields

A_PATHS = ("icache", "icachectrl", "instr_uncache")
D_PATHS = ("icache", "icachectrl", "instr_uncache")

A_ALL_ONES = {
    "icache": {"source": 0xF, "address": (1 << 48) - 1, "user_alias": 0x3},
    "icachectrl": {
        "opcode": 0xF,
        "param": 0x7,
        "size": 0x3,
        "source": 0x1F,
        "address": (1 << 30) - 1,
        "mask": 0xFF,
        "data": (1 << 64) - 1,
        "corrupt": 1,
    },
    "instr_uncache": {
        "address": (1 << 48) - 1,
        "user_memPageType_NC": 1,
        "user_memBackType_MM": 1,
    },
}

D_ALL_ONES = {
    "icache": {
        "opcode": 0xF,
        "param": 0x3,
        "size": 0x7,
        "source": 0xF,
        "sink": 0x3FF,
        "denied": 1,
        "data": (1 << 256) - 1,
        "corrupt": 1,
    },
    "icachectrl": {
        "opcode": 0xF,
        "size": 0x3,
        "source": 0x1F,
        "data": (1 << 64) - 1,
    },
    "instr_uncache": {
        "opcode": 0xF,
        "param": 0x3,
        "size": 0x3,
        "source": 1,
        "sink": 1,
        "denied": 1,
        "data": (1 << 64) - 1,
        "corrupt": 1,
    },
}


def _a_tx(path, ones):
    base = minimal_a_request(path)
    if ones:
        return base.with_changes(**A_ALL_ONES[path])
    return base


def _d_tx(path, ones):
    base = minimal_d_response(path)
    if ones:
        return base.with_changes(**D_ALL_ONES[path])
    return base


def _assert_record(rec, path, output_channel, tx):
    expected = expected_output_fields(path, output_channel, tx.bits_values())
    assert rec.path == path
    assert rec.channel == output_channel
    assert dict(rec.expected) == expected
    assert dict(rec.fields) == expected


def _assert_scoreboard(env, path, channel, count):
    status = env.scoreboard_status()[f"{path}.{channel}"]["check"]
    assert status.failed == 0
    assert status.checked == count
    assert status.passed == count


@pytest.mark.api
@pytest.mark.scenario("S-A-FIELDS")
@pytest.mark.scenario("S-D-FIELDS")
async def test_api_toggle_complementary_payloads(env):
    """Toggle every exported passthrough data/address bit both directions.

    Two all-ones transactions followed by two all-zero transactions per path
    write both memory slots of each 2-deep queue with both values.  Each
    accepted transaction is compared through expected_output_fields and the
    independent scoreboard, and the bounded finish settles all obligations.
    """
    await env.reset()

    for path in A_PATHS:
        txs = [_a_tx(path, True), _a_tx(path, True), _a_tx(path, False), _a_tx(path, False)]
        for tx in txs:
            event = await env.send_a(path, tx)
            assert event is not None
            rec = await env.receive_a(path, timeout_cycles=16)
            _assert_record(rec, path, "out_a", tx)
        await env.finish(timeout_cycles=16, observe_cycles=2)
        assert env.outstanding()[path]["a"] == 0
        _assert_scoreboard(env, path, "out_a", len(txs))

    for path in D_PATHS:
        txs = [_d_tx(path, True), _d_tx(path, True), _d_tx(path, False), _d_tx(path, False)]
        for tx in txs:
            event = await env.send_d(path, tx)
            assert event is not None
            rec = await env.receive_d(path, timeout_cycles=16)
            _assert_record(rec, path, "in_d", tx)
        await env.finish(timeout_cycles=16, observe_cycles=2)
        assert env.outstanding()[path]["d"] == 0
        _assert_scoreboard(env, path, "in_d", len(txs))

    assert env.checker.is_empty()
