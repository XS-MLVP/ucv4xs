"""Interface self-checks for the FpRegFile transaction API.

These checks prove the emit/produce -> accept -> response -> finish/end split,
the legal-domain checks and a minimal fixed-answer write/read round trip.  They
are ``selftest``/``envcheck`` evidence, not DUT functional-verification credit.
"""

import pytest

from suites.backend.fp_region.testbenches.fp_reg_file.env.transactions import (
    ReadRequest,
    TransactionContractError,
    WriteRequest,
    coerce_read_request,
    coerce_write_request,
    normalize_read_addresses,
)

pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]

FIXED = 0x0123456789ABCDEF


async def test_emit_accept_response_finish_round_trip(fp_reg_file__env):
    env = fp_reg_file__env
    write = env.emit_write(port=0, addr=5, data=FIXED)
    assert env.outstanding_writes == (write,)
    assert env.outstanding_reads == ()

    accepted = await env.accept(read_addrs=5)
    assert env.outstanding_writes == ()
    assert accepted.writes == (write,)
    assert accepted.active_writes == (write,)
    assert all(value == FIXED for value in accepted.post_read_data)
    assert accepted.response(0).data == FIXED
    assert env.response(accepted, 0).data == FIXED

    read = env.emit_read(port=0, addr=5)
    assert env.outstanding_reads == (read,)
    observation = await env.accept()
    assert env.outstanding_reads == ()
    assert observation.response(0).addr == 5
    assert observation.response(0).data == FIXED

    stats = await env.end()
    assert stats["outstanding_writes"] == 0
    assert stats["outstanding_reads"] == 0
    assert stats["completed_writes"] == 1
    assert stats["completed_reads"] == 1


async def test_accept_separates_pre_edge_old_and_post_edge_new(fp_reg_file__env):
    env = fp_reg_file__env
    old, new = 0x1111, 0x2222
    await env.write(0, 9, old)
    env.emit_write(port=1, addr=9, data=new)
    env.emit_read(port=3, addr=9)
    observation = await env.accept()
    assert observation.pre_response(3).addr == 9
    assert observation.pre_response(3).data == old
    assert observation.response(3).data == new
    assert env.pre_response(observation, 3).data == old


async def test_finish_rejects_outstanding_emitted_request(fp_reg_file__env):
    env = fp_reg_file__env
    env.emit_write(port=0, addr=1, data=1)
    with pytest.raises(TransactionContractError):
        await env.finish()
    await env.accept(read_addrs=1)
    stats = await env.finish()
    assert stats["outstanding_writes"] == 0


def test_mapping_coercion_rejects_unknown_and_missing_fields():
    with pytest.raises(TransactionContractError):
        coerce_write_request({"port": 0, "addr": 1, "data": 1})
    with pytest.raises(TransactionContractError):
        coerce_write_request(
            {"port": 0, "addr": 1, "data": 1, "wen": True, "extra": 1}
        )
    with pytest.raises(TransactionContractError):
        coerce_read_request({"port": 0})
    with pytest.raises(TransactionContractError):
        coerce_read_request({"port": 0, "addr": 1, "extra": 2})
    assert coerce_write_request(
        {"port": 0, "addr": 1, "data": 1, "wen": True}
    ) == WriteRequest(0, 1, 1, True)
    assert coerce_read_request({"port": 0, "addr": 1}) == ReadRequest(0, 1)


def test_missing_read_vector_is_not_zero_filled():
    with pytest.raises(TransactionContractError):
        normalize_read_addresses(None)


def test_transaction_domain_is_checked():
    with pytest.raises((TypeError, ValueError)):
        ReadRequest(14, 0)
    with pytest.raises((TypeError, ValueError)):
        ReadRequest(0, 256)
    with pytest.raises((TypeError, ValueError)):
        WriteRequest(7, 0, 0)
    with pytest.raises((TypeError, ValueError)):
        WriteRequest(0, 0, 1 << 64)
