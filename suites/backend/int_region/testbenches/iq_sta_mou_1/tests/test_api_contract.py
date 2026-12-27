"""Public transaction API boundary checks for IssueQueueStaMou_1."""

from __future__ import annotations

import pytest

from suites.backend.int_region.testbenches.iq_sta_mou_1.env import OutstandingTransactionsError
from suites.backend.int_region.testbenches.iq_sta_mou_1.transactions import (
    EnqueueTransaction,
    FlushTransaction,
    ResponseTransaction,
    WakeupTransaction,
)


@pytest.mark.selftest
def test_transaction_constructors_validate_fields():
    with pytest.raises(TypeError):
        EnqueueTransaction()  # channel is required
    with pytest.raises(TypeError):
        EnqueueTransaction(channel=0, unknown_field=1)
    with pytest.raises(ValueError):
        EnqueueTransaction(channel=2)
    with pytest.raises(ValueError):
        EnqueueTransaction(channel=0, fu_type=1 << 16)
    with pytest.raises(ValueError):
        EnqueueTransaction(channel=0, imm=1 << 32)
    with pytest.raises(ValueError):
        WakeupTransaction(kind="iq", index=9)
    with pytest.raises(ValueError):
        FlushTransaction(level=2)
    with pytest.raises(ValueError):
        ResponseTransaction(og0_failed=2)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_api_rejects_unknown_fields_and_checks_finish(iq_sta_mou_1_env):
    env = iq_sta_mou_1_env
    await env.reset()
    await env.finish()
    with pytest.raises(KeyError, match="unknown input field"):
        await env.step({"not_a_real_pin": 1})
    txn = EnqueueTransaction(channel=0, rob_value=7, pdest=9, sq_idx_value=3)
    await env.enqueue(txn)
    with pytest.raises(OutstandingTransactionsError):
        await env.finish()
