"""Positive and single-error self-checks for the CounterFilter environment.

All tests are marked `selftest` and `envcheck`: they verify the environment
facility chain (driver -> combinational snapshot -> independent model ->
checker -> completion) and must not be counted as DUT functional coverage.
"""

from __future__ import annotations

import pytest
from toffee import ScoreboardMismatch

from env import bind_counterfilter_bundle
from model import CounterFilterReferenceModel, ModelDomainError
from transactions import (
    CacheLine,
    EnqBatch,
    EnqPortOffer,
    QueryBatch,
    QueryPortRequest,
    decode_enq_batch,
    decode_snapshot_values,
)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_positive_same_cycle_and_lifetime(env):
    await env.reset()
    line = (0x12, 1)
    obs = await env.cycle(
        EnqBatch.single(*line, port=0), QueryBatch.single(*line, port=0)
    )
    assert obs.responses == (0, 0, 0), "same-cycle enqueue must be invisible"

    query = QueryBatch.from_ports(
        {
            0: line,
            1: (0x12, 2),
            2: QueryPortRequest(0, 0xFF, 3),
        }
    )
    obs = await env.cycle(query=query)
    assert obs.responses == (1, 0, 0), obs.responses

    hits = []
    for _ in range(4):
        obs = await env.cycle(query=QueryBatch.single(*line, port=0))
        hits.append(obs.responses[0])
    assert hits == [1, 1, 1, 0], hits

    summary = await env.finish(timeout_cycles=20, require_drained=True)
    assert summary.cycles_checked == env.cycle_index
    assert summary.outstanding == 0
    assert summary.accounting_issues == ()


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_positive_multi_port_and_no_query_side_effect(env):
    await env.reset()
    batch = EnqBatch.from_ports({0: (0x20, 0), 2: (0x21, 3)})
    obs = await env.cycle(batch, QueryBatch.idle())
    assert obs.responses == (0, 0, 0)

    query = QueryBatch.from_ports({0: (0x20, 0), 1: (0x21, 3), 2: (0x20, 1)})
    obs1 = await env.evaluate(query)
    assert obs1.responses == (1, 1, 0), obs1.responses
    obs2 = await env.evaluate(query)
    assert obs2.responses == (1, 1, 0), "query must not change committed set"

    await env.idle(4)
    obs3 = await env.evaluate(query)
    assert obs3.responses == (0, 0, 0), obs3.responses
    summary = await env.finish(timeout_cycles=20, require_drained=True)
    assert summary.outstanding == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_positive_async_reset_and_clean_release(env):
    await env.reset()
    line = (0x44, 2)
    await env.cycle(EnqBatch.single(*line, port=1))
    obs = await env.evaluate(QueryBatch.single(*line, port=1))
    assert obs.responses[1] == 1

    record = await env.assert_reset()
    assert record.cleared_entries == 1
    obs = await env.evaluate(QueryBatch.single(*line, port=1))
    assert obs.responses[1] == 0, "async reset must clear without a clock edge"

    await env.hold_reset(5)
    await env.release_reset(advance=True)
    obs = await env.evaluate(QueryBatch.single(*line, port=1))
    assert obs.responses[1] == 0

    await env.cycle(EnqBatch.single(0x55, 3, port=2))
    obs = await env.evaluate(QueryBatch.single(0x55, 3, port=2))
    assert obs.responses[2] == 1

    await env.idle(5)
    summary = await env.finish(timeout_cycles=20, require_drained=True)
    assert summary.accounting["cancelled"] >= 1
    assert summary.outstanding == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_positive_full_bandwidth_legal_limit_and_wrap(env):
    await env.reset()
    lines = [(0x60 + i, i % 4) for i in range(18)]
    cursor = 0
    for _ in range(6):
        batch = EnqBatch.from_ports(
            {port: lines[cursor + port] for port in range(3)}
        )
        cursor += 3
        query = QueryBatch.from_ports(
            {port: batch.payloads[port] for port in range(3)}
        )
        obs = await env.cycle(batch, query)
        assert obs.responses == (0, 0, 0), "same-cycle new lines must be invisible"
    assert env.outstanding == 12

    await env.idle(5)
    last_query = QueryBatch.from_ports(
        {port: lines[cursor - 3 + port] for port in range(3)}
    )
    obs = await env.evaluate(last_query)
    assert obs.responses == (0, 0, 0)
    summary = await env.finish(timeout_cycles=20, require_drained=True)
    assert summary.outstanding == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_negative_wrong_expected_rejected_at_scoreboard(env):
    await env.reset()
    line = (0x71, 1)
    await env.cycle(EnqBatch.single(*line))
    obs = await env.evaluate(QueryBatch.single(*line))
    assert obs.responses[0] == 1

    with pytest.raises(ScoreboardMismatch) as exc_info:
        env.checker.check_query_cycle(obs, (0, 0, 0))
    message = str(exc_info.value)
    assert "resp" in message
    assert "expected 0" in message
    assert "actual 1" in message
    assert env.checker.scoreboard.status.failed == 1


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_negative_driver_binding_mismatch_detected(env):
    await env.reset()
    line = (0x72, 2)
    await env.cycle(EnqBatch.single(*line))
    original_drive = env.query_driver.drive_query

    def corrupting_drive(query):
        original_drive(query)
        corrupted = (query.ports[0].idx ^ 0x01) & 0xFF
        env.bundle.fields["io_query_0_req_bits_idx"].Set(corrupted)

    env.query_driver.drive_query = corrupting_drive
    with pytest.raises(AssertionError) as exc_info:
        await env.evaluate(QueryBatch.single(*line))
    message = str(exc_info.value)
    assert "input drive/binding mismatch" in message
    assert "io_query_0_req_bits_idx" in message


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_negative_finish_requires_drained(env):
    await env.reset()
    await env.cycle(EnqBatch.single(0x90, 1))
    with pytest.raises(AssertionError) as exc_info:
        await env.finish(timeout_cycles=20, require_drained=True)
    assert "outstanding entries remain at finish" in str(exc_info.value)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_negative_transaction_and_decode_errors(native_dut):
    with pytest.raises(ValueError):
        CacheLine(256, 0)
    with pytest.raises(ValueError):
        CacheLine(0, 4)
    with pytest.raises(ValueError):
        EnqBatch.from_ports({3: (1, 0)})
    with pytest.raises(ValueError):
        QueryBatch.from_ports({3: (1, 0)})
    with pytest.raises(ValueError):
        QueryPortRequest(2, 0, 0)

    bundle = bind_counterfilter_bundle(native_dut)
    sample = bundle.sample()
    with pytest.raises(ValueError) as exc_info:
        decode_snapshot_values(sample, ["no_such_port"])
    assert "missing port" in str(exc_info.value)

    model = CounterFilterReferenceModel(max_legal_occupancy=2)
    with pytest.raises(ModelDomainError) as exc_info:
        model.check_legal_enq(
            EnqBatch.from_ports({0: (0, 0), 1: (1, 1), 2: (2, 2)})
        )
    assert "candidate legal occupancy" in str(exc_info.value)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_transaction_api_strict_validation_and_offers(native_dut):
    with pytest.raises(ValueError):
        CacheLine(True, 0)
    with pytest.raises(ValueError):
        CacheLine(1.5, 0)
    with pytest.raises(ValueError):
        EnqBatch.from_ports({0: ("1", 0)})
    with pytest.raises(ValueError):
        EnqBatch.from_ports({0: (1,)})
    with pytest.raises(TypeError):
        EnqBatch.from_ports({0: 5})
    with pytest.raises(ValueError):
        EnqBatch.from_ports({"0": (1, 0)})
    with pytest.raises(ValueError):
        EnqBatch((None, None))
    with pytest.raises(ValueError):
        QueryBatch.from_ports({0: (1.0, 0)})
    with pytest.raises(ValueError):
        QueryBatch.from_ports({0: (1,)})
    with pytest.raises(TypeError):
        QueryBatch.from_ports({0: 5})

    batch = EnqBatch.from_ports(
        {1: (0x20, 0), 2: EnqPortOffer(0, 0xFF, 3)}
    )
    assert batch.valid_ports == (1,)
    assert batch.payloads == {1: (0x20, 0)}
    assert batch.identities == ((0x20, 0),)
    assert batch.count == 1
    assert batch.offers[2] == EnqPortOffer(0, 0xFF, 3)
    driven = batch.drive_values()
    assert driven["io_ld_in_2_valid"] == 0
    assert driven["io_ld_in_2_bits_idx"] == 0xFF
    assert driven["io_ld_in_2_bits_way"] == 3

    decoded = decode_enq_batch(driven)
    assert decoded.offers == batch.offers
    assert decoded.valid_ports == batch.valid_ports
    assert decoded.payloads == batch.payloads
    with pytest.raises(ValueError):
        EnqPortOffer(2, 0, 0)
    with pytest.raises(ValueError):
        EnqPortOffer(0, 256, 0)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_transaction_api_phases_and_invalid_port_payload(env):
    await env.reset()
    accepted = await env.enqueue(EnqBatch.single(0x20, 0, port=1))
    assert accepted.accepted_lines == ((0x20, 0),)
    assert accepted.occupancy_before == 0
    assert accepted.occupancy_after == 1

    responses = await env.query(
        QueryBatch.from_ports(
            {0: (0x20, 0), 1: QueryPortRequest(0, 0xFF, 3), 2: (0x20, 1)}
        )
    )
    assert responses == (1, 0, 0)

    batch = EnqBatch.from_ports({0: (0x30, 1), 1: EnqPortOffer(0, 0xAA, 2)})
    result = await env.cycle_result(batch, QueryBatch.idle())
    assert result.accepted.accepted_lines == ((0x30, 1),)
    assert result.observation.enq.offers[1] == EnqPortOffer(0, 0xAA, 2)
    assert result.observation.responses == (0, 0, 0)

    responses = await env.query(
        QueryBatch.from_ports({0: (0x30, 1), 1: (0xAA, 2)})
    )
    assert responses == (1, 0, 0)

    advanced = await env.drain(timeout_cycles=8)
    assert advanced == 4
    summary = await env.finish(require_drained=True)
    assert summary.outstanding == 0
    assert summary.accounting_issues == ()

    with pytest.raises(TypeError):
        await env.cycle(enq={"bad": 1})
    with pytest.raises(TypeError):
        await env.query("bad")
    with pytest.raises(TypeError):
        await env.enqueue("bad")
    with pytest.raises(ValueError):
        await env.drain(timeout_cycles=0)
    with pytest.raises(ValueError):
        await env.idle(-1)
    with pytest.raises(TypeError):
        await env.finish(require_drained="yes")
