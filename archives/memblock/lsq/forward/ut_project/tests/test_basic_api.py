"""Basic transaction API functional tests on the real ForwardModule DUT.

These tests exercise the public environment transaction API (submit/accept,
receive/offer, finish) against the registered native ForwardModule fixture.
They never drive or poll physical pins directly and do not add extra Execution
steps beyond the environment API.

Each case uses the minimal legal transaction from the verification spec
("基础 API 最小合法事务与独立判据") and the independent fixed-rule oracle in
transactions.py (independent_minimal_expected). Expected values are computed
from the driven store/query/boundary inputs, never from DUT outputs.
"""

from __future__ import annotations

import pytest

from transactions import (
    TRANSACTION_ACCEPTED,
    TRANSACTION_CANCELLED,
    TRANSACTION_COMPLETED,
    TRANSACTION_OFFERED,
    LoadRequest,
    SqPtr,
    minimal_legal_forward_case,
    minimal_legal_kill_query,
)

pytestmark = pytest.mark.api


def _apply_case_inputs(env, case):
    """Drive the legal store/ctrlInfo/UQ inputs of one minimal case."""
    env.set_store(case.store)
    env.set_ctrl_info(case.ctrl_info)
    for entry in case.unalign_entries:
        env.set_unalign(entry)


def _assert_minimal_forward_response(response, expected):
    assert response.valid == 1
    assert response.forward_mask == expected.forward_mask == 0x000F
    assert response.forward_data[:4] == expected.forward_data[:4] == (0x20, 0x21, 0x22, 0x23)
    assert response.forward_invalid == 0
    assert response.match_invalid == 0
    assert response.addr_invalid_valid == 0
    assert response.data_invalid_valid == 0


@pytest.mark.scenario("S-PIPE-ORDER")
@pytest.mark.scenario("S-BYTE-RANGE")
@pytest.mark.scenario("S-VAPA-CONSISTENCY")
async def test_basic_api_minimal_forward(env):
    """Normal forward: S0 accept at edge N, first S2 response at edge N+2."""
    case = minimal_legal_forward_case(lane=0, source="basic-api-minimal-forward")
    _apply_case_inputs(env, case)

    # driver.send waits only for S0 pipeline acceptance, not completion.
    handle = await env.driver.send(LoadRequest(case.query, case.expected))
    assert handle.state == TRANSACTION_ACCEPTED
    assert handle.accepted_cycle is not None
    assert handle.completed_cycle is None and handle.response is None
    assert env.checker.uid_status(handle.uid).state == TRANSACTION_ACCEPTED

    mid = env.checker.status()
    assert mid.offered == 1
    assert mid.accepted == 1
    assert mid.completed == 0
    assert mid.cancelled == 0
    assert mid.outstanding == 1
    assert mid.failures == 0

    # receive() returns the response at the contract S2 edge (S0 + 2).
    response = await env.receive(handle, timeout_cycles=5)
    assert handle.state == TRANSACTION_COMPLETED
    assert handle.response_cycle == handle.accepted_cycle + 2
    _assert_minimal_forward_response(response, case.expected)
    assert env.checker.uid_status(handle.uid).state == TRANSACTION_COMPLETED

    after = env.checker.status()
    assert after.accepted == 1
    assert after.completed == 1
    assert after.cancelled == 0
    assert after.outstanding == 0
    assert after.response_checks == 1
    assert after.field_checks > 0
    assert after.failures == 0

    final = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert final.offered == 1
    assert final.accepted == 1
    assert final.completed == 1
    assert final.cancelled == 0
    assert final.outstanding == 0
    assert final.failures == 0
    assert len(env.checker.records()) == 1


@pytest.mark.scenario("S-KILL")
@pytest.mark.scenario("S-PIPE-ORDER")
async def test_basic_api_minimal_kill_and_successor(env):
    """S1 kill cancels the accepted UID; peer lane and successor UID settle."""
    case_kill = minimal_legal_forward_case(lane=0, source="basic-api-minimal-kill")
    case_peer = minimal_legal_forward_case(lane=1, source="basic-api-minimal-kill-peer")
    _apply_case_inputs(env, case_kill)

    killed_query = minimal_legal_kill_query(case_kill)
    killed_handle = env.submit(killed_query, None)
    peer_handle = env.submit(case_peer.query, case_peer.expected)
    assert killed_handle.state == TRANSACTION_OFFERED
    assert peer_handle.state == TRANSACTION_OFFERED

    # Both lanes are accepted on the same S0 edge.
    await env.accept(killed_handle, timeout_cycles=4)
    assert killed_handle.state == TRANSACTION_ACCEPTED
    assert peer_handle.state == TRANSACTION_ACCEPTED
    assert killed_handle.accepted_cycle == peer_handle.accepted_cycle
    mid = env.checker.status()
    assert mid.offered == 2 and mid.accepted == 2
    assert mid.completed == 0 and mid.cancelled == 0
    assert mid.outstanding == 2 and mid.failures == 0

    # S1 kill cancels the UID; its would-be S2 edge has s2Resp.valid=0.
    killed_response = await env.receive(killed_handle, timeout_cycles=4)
    assert killed_handle.state == TRANSACTION_CANCELLED
    assert killed_response.valid == 0
    assert killed_handle.cancelled_cycle == killed_handle.accepted_cycle + 1
    assert killed_handle.response_cycle == killed_handle.accepted_cycle + 2
    assert env.checker.uid_status(killed_handle.uid).state == TRANSACTION_CANCELLED

    # Peer lane is unaffected and completes at its own S0 + 2 edge.
    peer_response = await env.receive(peer_handle, timeout_cycles=2)
    assert peer_handle.state == TRANSACTION_COMPLETED
    assert peer_handle.response_cycle == peer_handle.accepted_cycle + 2
    _assert_minimal_forward_response(peer_response, case_peer.expected)
    assert peer_handle.response_cycle == killed_handle.response_cycle

    # Successor UID on the killed lane is not polluted by the cancelled UID.
    successor_handle = env.submit(case_kill.query, case_kill.expected)
    assert successor_handle.state == TRANSACTION_OFFERED
    assert successor_handle.uid != killed_handle.uid
    await env.accept(successor_handle, timeout_cycles=3)
    assert successor_handle.state == TRANSACTION_ACCEPTED
    successor_response = await env.receive(successor_handle, timeout_cycles=5)
    assert successor_handle.state == TRANSACTION_COMPLETED
    assert successor_handle.response_cycle == successor_handle.accepted_cycle + 2
    _assert_minimal_forward_response(successor_response, case_kill.expected)

    final = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert final.offered == 3
    assert final.accepted == 3
    assert final.completed == 2
    assert final.cancelled == 1
    assert final.outstanding == 0
    assert final.failures == 0
    records = {record.uid: record for record in env.checker.records()}
    assert len(records) == 3
    assert records[killed_handle.uid].state == TRANSACTION_CANCELLED
    assert records[peer_handle.uid].state == TRANSACTION_COMPLETED
    assert records[successor_handle.uid].state == TRANSACTION_COMPLETED


@pytest.mark.scenario("S-SELECT-NODATA")
@pytest.mark.scenario("S-WAIT-IDENTITY-DATA")
async def test_basic_api_minimal_selected_data_invalid(env):
    """Selected store with dataValid=0 reports dataInvalid with full SqPtr."""
    case = minimal_legal_forward_case(
        lane=2, data_valid=0, source="basic-api-minimal-data-invalid"
    )
    _apply_case_inputs(env, case)

    handle = env.submit(case.query, case.expected)
    assert handle.state == TRANSACTION_OFFERED
    await env.accept(handle, timeout_cycles=3)
    assert handle.state == TRANSACTION_ACCEPTED
    mid = env.checker.status()
    assert mid.offered == 1 and mid.accepted == 1
    assert mid.completed == 0 and mid.outstanding == 1

    response = await env.receive(handle, timeout_cycles=5)
    assert handle.state == TRANSACTION_COMPLETED
    assert handle.response_cycle == handle.accepted_cycle + 2
    assert response.valid == 1
    assert response.data_invalid_valid == 1
    assert response.data_invalid == SqPtr(first_flag=0, second_flag=0, value=0)
    assert response.addr_invalid_valid == 0
    assert response.forward_invalid == 0
    assert response.match_invalid == 0
    # mask/data still follow the independent aligned-store rotation rule.
    assert response.forward_mask == case.expected.forward_mask == 0x000F
    assert response.forward_data[:4] == case.expected.forward_data[:4] == (
        0x20,
        0x21,
        0x22,
        0x23,
    )

    final = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert final.offered == 1
    assert final.accepted == 1
    assert final.completed == 1
    assert final.cancelled == 0
    assert final.outstanding == 0
    assert final.response_checks == 1
    assert final.field_checks > 0
    assert final.failures == 0


@pytest.mark.scenario("S-IDLE")
async def test_basic_api_minimal_idle_no_obligation(env):
    """Idle s0Req.valid=0 edges create no obligations or extra responses."""
    # The env fixture already drained the uninitialized two-stage valid
    # pipeline with idle inputs; no query has been offered yet.
    initial = env.checker.status()
    assert initial.offered == 0
    assert initial.accepted == 0
    assert initial.completed == 0
    assert initial.cancelled == 0
    assert initial.outstanding == 0
    assert initial.failures == 0

    snapshots = await env.step(cycles=4)
    assert isinstance(snapshots, list) and len(snapshots) == 4
    for snapshot in snapshots:
        assert snapshot.s0_valid == (0, 0, 0)
        assert all(resp.valid == 0 for resp in snapshot.responses)

    idle = env.checker.status()
    assert idle.offered == 0
    assert idle.accepted == 0
    assert idle.completed == 0
    assert idle.cancelled == 0
    assert idle.outstanding == 0
    assert idle.field_checks == 0
    assert idle.response_checks == 0
    assert idle.failures == 0

    final = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert final.offered == 0
    assert final.accepted == 0
    assert final.completed == 0
    assert final.cancelled == 0
    assert final.outstanding == 0
    assert final.failures == 0
    assert len(env.checker.records()) == 0


@pytest.mark.scenario("S-KILL")
@pytest.mark.scenario("S-PIPE-ORDER")
async def test_basic_api_kill_lane1_and_lane2_successors(env):
    """S1 kill on lane1/lane2 cancels that UID; queued successor completes."""
    for lane in (1, 2):
        case = minimal_legal_forward_case(
            lane=lane, source=f"basic-api-kill-lane{lane}"
        )
        _apply_case_inputs(env, case)
        killed_handle = env.submit(minimal_legal_kill_query(case), None)
        successor_handle = env.submit(case.query, case.expected)

        await env.accept(killed_handle, timeout_cycles=4)
        assert killed_handle.state == TRANSACTION_ACCEPTED
        killed_response = await env.receive(killed_handle, timeout_cycles=5)
        assert killed_handle.state == TRANSACTION_CANCELLED
        assert killed_response.valid == 0
        assert killed_handle.response_cycle == killed_handle.accepted_cycle + 2

        successor_response = await env.receive(successor_handle, timeout_cycles=5)
        assert successor_handle.state == TRANSACTION_COMPLETED
        assert successor_handle.response_cycle == successor_handle.accepted_cycle + 2
        _assert_minimal_forward_response(successor_response, case.expected)

    final = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert final.accepted == 4 and final.completed == 2 and final.cancelled == 2
    assert final.outstanding == 0 and final.failures == 0
