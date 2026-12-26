"""Transaction API contract and minimal legal lifecycle self-checks.

These checks verify the stable transaction interface (strict field validation,
request issue vs acceptance vs response vs completion) and run one minimal
legal write/query/rewrite lifecycle against the real DUT using an independent
specification property.  They are selftest/envcheck cases, not DUT functional
coverage credit.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from checker import MaskMismatch
from transactions import (
    FinishResult,
    QueryRequest,
    QueryResponse,
    WriteAcceptance,
    WriteBatch,
    WritePortCommand,
)


def expected_slot_hit(stored_key: int, query_key: int, check_line: int) -> int:
    """Independent specification property for one slot.

    Derived from the candidate design/verification contract (CAM-MATCH and
    CAM-SCOPE), not from RTL expressions or observed DUT output:
    - checkLine=0: exact 24-bit equality;
    - checkLine=1: compare bits [23:2], ignoring the low 2 address bits.
    """
    if check_line == 0:
        return int(stored_key == query_key)
    if check_line == 1:
        return int((stored_key >> 2) == (query_key >> 2))
    raise ValueError("check_line must be 0 or 1")


def expected_slot_mask(stored_key: int, query_key: int, check_line: int, slot: int) -> int:
    return (1 << slot) if expected_slot_hit(stored_key, query_key, check_line) else 0


@pytest.mark.selftest
@pytest.mark.envcheck
def test_transaction_constructors_reject_illegal_and_unknown_fields():
    command = WritePortCommand.from_mapping(
        {"enabled": True, "waddr": 5, "wdata": 0x123456}
    )
    assert command.to_mapping() == {"enabled": True, "waddr": 5, "wdata": 0x123456}
    assert WritePortCommand.from_bundle(command.as_bundle()) == command

    with pytest.raises(ValueError, match="missing fields: wdata"):
        WritePortCommand.from_mapping({"enabled": True, "waddr": 5})
    with pytest.raises(ValueError, match="unknown fields: 'extra'"):
        WritePortCommand.from_mapping(
            {"enabled": True, "waddr": 5, "wdata": 1, "extra": 2}
        )
    with pytest.raises(TypeError):
        WritePortCommand.from_mapping({"enabled": True, "waddr": "5", "wdata": 1})
    with pytest.raises(TypeError):
        WritePortCommand(enabled=True, waddr=True, wdata=1)
    with pytest.raises(ValueError):
        WritePortCommand(True, 56, 1)
    assert WritePortCommand(False, 56, 0xFFFFFF).waddr == 56

    batch = WriteBatch.from_mapping(
        {
            "ports": [
                {"enabled": True, "waddr": 10, "wdata": 0xABC},
                {"enabled": False, "waddr": 56, "wdata": 0xFFFFFF},
                {"enabled": False, "waddr": 0, "wdata": 0},
            ]
        }
    )
    assert batch.enabled_writes == ((0, 10, 0xABC),)
    assert WriteBatch.from_mapping(batch.to_mapping()) == batch

    with pytest.raises(ValueError, match="missing fields: ports"):
        WriteBatch.from_mapping({})
    with pytest.raises(ValueError, match="unknown fields: 'extra'"):
        WriteBatch.from_mapping({"ports": batch.to_mapping()["ports"], "extra": 1})
    with pytest.raises(ValueError):
        WriteBatch.from_ports(
            [WritePortCommand(True, 1, 1), WritePortCommand(True, 2, 2)]
        )
    with pytest.raises(TypeError):
        WriteBatch.from_ports(
            [
                {"enabled": True, "waddr": 1, "wdata": 1},
                WritePortCommand(False, 0, 0),
                WritePortCommand(False, 0, 0),
            ]
        )
    with pytest.raises(ValueError):
        WriteBatch.from_ports(
            [
                WritePortCommand(True, 7, 1),
                WritePortCommand(True, 7, 2),
                WritePortCommand(False, 0, 0),
            ]
        )
    with pytest.raises(TypeError):
        WriteBatch(
            (
                "bad",
                WritePortCommand(False, 0, 0),
                WritePortCommand(False, 0, 0),
            )
        )

    query = QueryRequest.from_mapping(
        {"mdata": [0x123456, 0x654321], "check_line": [0, 1]}
    )
    assert QueryRequest.from_mapping(query.to_mapping()) == query
    with pytest.raises(ValueError, match="missing fields: check_line"):
        QueryRequest.from_mapping({"mdata": [0, 0]})
    with pytest.raises(ValueError, match="unknown fields: 'extra'"):
        QueryRequest.from_mapping(
            {"mdata": [0, 0], "check_line": [0, 0], "extra": 1}
        )
    with pytest.raises(ValueError):
        QueryRequest((1 << 24, 0), (0, 0))
    with pytest.raises(ValueError):
        QueryRequest((0, 0), (2, 0))
    with pytest.raises(TypeError):
        QueryRequest((0, 0), (True, 0))
    with pytest.raises(ValueError):
        QueryRequest((0,), (0, 0))

    with pytest.raises(TypeError):
        WritePortCommand(enabled=True, waddr=1)
    with pytest.raises(TypeError):
        WritePortCommand(enabled=True, waddr=1, wdata=2, bogus=3)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_minimal_legal_transaction_lifecycle_and_independent_property(env):
    slot = 17
    slot_mask = 1 << slot
    old_key = 0x13579B
    new_key = 0x2A5A5C
    same_line_word = new_key ^ 0x3
    different_line = new_key ^ 0x4

    await env.reset()

    # Establish a legal pre-state: write the old key, then wait for N+1.
    old_acceptance = await env.write(WriteBatch.single(0, slot, old_key))
    assert isinstance(old_acceptance, WriteAcceptance)
    assert old_acceptance.request == WriteBatch.single(0, slot, old_key)
    assert old_acceptance.accepted is True
    assert old_acceptance.edge.write == old_acceptance.request
    assert old_acceptance.edges_until_visible == 1
    assert env.outstanding_writes == 1
    await env.wait_edges(1)
    assert env.outstanding_writes == 0

    visible_old = await env.query(QueryRequest.same(old_key, 0))
    assert isinstance(visible_old, QueryResponse)
    assert visible_old.request == QueryRequest.same(old_key, 0)
    expected_old = expected_slot_mask(old_key, old_key, 0, slot)
    assert expected_old == slot_mask
    env.checker.check_slot_mask(
        (expected_old, expected_old), visible_old.masks, port=0,
        slot_mask=slot_mask, context="old_key_visible_port0",
    )
    env.checker.check_slot_mask(
        (expected_old, expected_old), visible_old.masks, port=1,
        slot_mask=slot_mask, context="old_key_visible_port1",
    )

    # Issue a rewrite to the same slot through a different write port.
    new_acceptance = await env.write(WriteBatch.single(2, slot, new_key))
    assert isinstance(new_acceptance, WriteAcceptance)
    assert new_acceptance.request == WriteBatch.single(2, slot, new_key)
    assert new_acceptance.accepted is True
    assert env.outstanding_writes == 1

    # After acceptance N and before N+1: old key remains, new key not visible.
    before_n1_old = await env.query(QueryRequest.same(old_key, 0))
    expected_before_old = expected_slot_mask(old_key, old_key, 0, slot)
    env.checker.check_slot_mask(
        (expected_before_old, expected_before_old), before_n1_old.masks, port=0,
        slot_mask=slot_mask, context="old_key_before_n1_port0",
    )
    env.checker.check_slot_mask(
        (expected_before_old, expected_before_old), before_n1_old.masks, port=1,
        slot_mask=slot_mask, context="old_key_before_n1_port1",
    )

    before_n1_new = await env.query(QueryRequest.same(new_key, 0))
    expected_before_new = expected_slot_mask(old_key, new_key, 0, slot)
    assert expected_before_new == 0
    env.checker.check_slot_mask(
        (expected_before_new, expected_before_new), before_n1_new.masks, port=0,
        slot_mask=slot_mask, context="new_key_not_early_port0",
    )
    with pytest.raises(MaskMismatch) as early_control:
        env.checker.check_slot_mask(
            (slot_mask, slot_mask), before_n1_new.masks, port=0,
            slot_mask=slot_mask, context="early_visibility_control",
        )
    assert early_control.value.differences[0].slot == slot
    assert early_control.value.differences[0].expected == 1
    assert early_control.value.differences[0].actual == 0

    # N+1: the new key is visible and the old key is revoked in slot 17.
    await env.wait_edges(1)
    assert env.outstanding_writes == 0
    after_new = await env.query(QueryRequest.same(new_key, 0))
    expected_new = expected_slot_mask(new_key, new_key, 0, slot)
    assert expected_new == slot_mask
    env.checker.check_slot_mask(
        (expected_new, expected_new), after_new.masks, port=0,
        slot_mask=slot_mask, context="new_key_visible_port0",
    )
    env.checker.check_slot_mask(
        (expected_new, expected_new), after_new.masks, port=1,
        slot_mask=slot_mask, context="new_key_visible_port1",
    )
    after_old = await env.query(QueryRequest.same(old_key, 0))
    expected_old_gone = expected_slot_mask(new_key, old_key, 0, slot)
    assert expected_old_gone == 0
    env.checker.check_slot_mask(
        (expected_old_gone, expected_old_gone), after_old.masks, port=0,
        slot_mask=slot_mask, context="old_key_revoked_port0",
    )

    # checkLine=0 exact vs checkLine=1 same-line [23:2] rule.
    same_line_exact = await env.query(QueryRequest.same(same_line_word, 0))
    expected_exact = expected_slot_mask(new_key, same_line_word, 0, slot)
    assert expected_exact == 0
    env.checker.check_slot_mask(
        (expected_exact, expected_exact), same_line_exact.masks, port=0,
        slot_mask=slot_mask, context="same_line_word_exact_miss",
    )
    same_line_mode = await env.query(QueryRequest.same(same_line_word, 1))
    expected_line = expected_slot_mask(new_key, same_line_word, 1, slot)
    assert expected_line == slot_mask
    env.checker.check_slot_mask(
        (expected_line, expected_line), same_line_mode.masks, port=0,
        slot_mask=slot_mask, context="same_line_word_line_hit",
    )
    cross_line_mode = await env.query(QueryRequest.same(different_line, 1))
    expected_cross = expected_slot_mask(new_key, different_line, 1, slot)
    assert expected_cross == 0
    env.checker.check_slot_mask(
        (expected_cross, expected_cross), cross_line_mode.masks, port=0,
        slot_mask=slot_mask, context="different_line_miss",
    )

    # Two query ports use independent keys and modes in the same sample.
    independent = await env.query(
        QueryRequest((new_key, old_key), (0, 0))
    )
    expected_p0 = expected_slot_mask(new_key, new_key, 0, slot)
    expected_p1 = expected_slot_mask(new_key, old_key, 0, slot)
    env.checker.check_slot_mask(
        (expected_p0, expected_p1), independent.masks, port=0,
        slot_mask=slot_mask, context="independent_port0",
    )
    env.checker.check_slot_mask(
        (expected_p0, expected_p1), independent.masks, port=1,
        slot_mask=slot_mask, context="independent_port1",
    )
    reversed_ports = await env.query(
        QueryRequest((old_key, new_key), (0, 1))
    )
    expected_r0 = expected_slot_mask(new_key, old_key, 0, slot)
    expected_r1 = expected_slot_mask(new_key, new_key, 1, slot)
    env.checker.check_slot_mask(
        (expected_r0, expected_r1), reversed_ports.masks, port=0,
        slot_mask=slot_mask, context="reversed_port0",
    )
    env.checker.check_slot_mask(
        (expected_r0, expected_r1), reversed_ports.masks, port=1,
        slot_mask=slot_mask, context="reversed_port1",
    )

    # Completion with a pending accepted write: finish drains with idle inputs.
    third_key = 0x3C3C3C
    third_acceptance = await env.write(WriteBatch.single(1, slot, third_key))
    assert third_acceptance.accepted is True
    assert env.outstanding_writes == 1
    finish_result = await env.finish(drain_cycles=2)
    assert isinstance(finish_result, FinishResult)
    assert finish_result.complete is True
    assert finish_result.drained is True
    assert finish_result.outstanding_writes == 0
    assert finish_result.idle_inputs_confirmed is True
    assert all(not command.enabled for command in finish_result.write.ports)
    assert env.outstanding_writes == 0

    after_finish = await env.query(QueryRequest.same(third_key, 0))
    expected_third = expected_slot_mask(third_key, third_key, 0, slot)
    assert expected_third == slot_mask
    env.checker.check_slot_mask(
        (expected_third, expected_third), after_finish.masks, port=0,
        slot_mask=slot_mask, context="third_key_after_finish_port0",
    )
    env.checker.check_slot_mask(
        (expected_third, expected_third), after_finish.masks, port=1,
        slot_mask=slot_mask, context="third_key_after_finish_port1",
    )
    after_finish_old = await env.query(QueryRequest.same(new_key, 0))
    expected_new_gone = expected_slot_mask(third_key, new_key, 0, slot)
    assert expected_new_gone == 0
    env.checker.check_slot_mask(
        (expected_new_gone, expected_new_gone), after_finish_old.masks, port=0,
        slot_mask=slot_mask, context="new_key_gone_after_finish",
    )


@pytest.mark.selftest
@pytest.mark.envcheck
def test_test_layer_does_not_touch_raw_pins_or_step():
    tests_dir = Path(__file__).resolve().parent
    forbidden_attrs = {"Step", "AStep", "RunStep", "GetXClock", "xclock"}
    pin_prefixes = ("io_wen_", "io_waddr_", "io_wdata_", "io_violation")
    violations = []
    for path in sorted(tests_dir.glob("test_*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute):
                if node.attr.startswith(pin_prefixes):
                    violations.append(
                        f"{path.name}:{node.lineno}: direct pin attribute {node.attr}"
                    )
                if node.attr in forbidden_attrs:
                    violations.append(
                        f"{path.name}:{node.lineno}: direct clock/step attribute {node.attr}"
                    )
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr in {"Step", "AStep", "RunStep"}
            ):
                violations.append(
                    f"{path.name}:{node.lineno}: direct step call {node.func.attr}"
                )
    assert violations == []
