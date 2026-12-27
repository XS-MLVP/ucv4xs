"""Environment and checker self-checks for VecExcpDataMergeModule."""

from copy import deepcopy
from dataclasses import replace

import pytest
from toffee import ScoreboardMismatch

from suites.backend.vec_region.testbenches.exception_merge.checker import check_transaction
from suites.backend.vec_region.testbenches.exception_merge.model import build_expected
from suites.backend.vec_region.testbenches.exception_merge.transactions import (
    ExceptionTxn,
    ObservedTransaction,
    TransactionResult,
    make_regmaps,
    make_vprf,
)


def _observed_from_expected(expected):
    return ObservedTransaction(
        read_batches=deepcopy(expected.read_batches),
        write_batches=deepcopy(expected.write_batches),
        busy_trace=[1, 0, 0, 0],
        idle_before_quiet=True,
        idle_after_quiet=True,
        saw_busy=True,
        completed=True,
        cycles=8,
    )


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_checker_accepts_oracle_and_rejects_single_write_error(exception_merge_check):
    """A one-byte write perturbation must fail at the selected matrix check."""
    ut_check = exception_merge_check
    txn = ExceptionTxn(vstart=3, vsew=1, veew=1, vlmul=2, nf=0)
    expected = build_expected(txn, make_regmaps(), make_vprf())
    good = TransactionResult(expected=expected, observed=_observed_from_expected(expected))

    check_transaction(ut_check, good, "M-ARCH-ELEMENT")

    bad_observed = _observed_from_expected(expected)
    first_batch = list(bad_observed.write_batches[0])
    first_batch[0] = replace(first_batch[0], data=first_batch[0].data ^ 0xFF)
    bad_observed.write_batches[0] = tuple(first_batch)
    bad = TransactionResult(expected=expected, observed=bad_observed)

    with pytest.raises(ScoreboardMismatch, match="M-ARCH-ELEMENT"):
        check_transaction(ut_check, bad, "M-ARCH-ELEMENT")


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_real_dut_basic_transaction_and_negative_control(exception_merge_env, exception_merge_check):
    """Drive one real partial-load transaction and exercise the same checker."""
    env = exception_merge_env
    ut_check = exception_merge_check
    txn = ExceptionTxn(vstart=3, vsew=1, veew=1, vlmul=2, nf=0)
    regmaps = make_regmaps()
    vprf = make_vprf()

    async with env:
        reset_result = await env.reset()
        env.check_reset(reset_result)
        result = await env.run_transaction(txn, regmaps, vprf)

    env.check_transaction(result, "M-ARCH-ELEMENT")

    bad = deepcopy(result)
    first_batch = list(bad.observed.write_batches[0])
    first_batch[0] = replace(first_batch[0], data=first_batch[0].data ^ 0x80)
    bad.observed.write_batches[0] = tuple(first_batch)
    with pytest.raises(ScoreboardMismatch, match="M-ARCH-ELEMENT"):
        env.check_transaction(bad, "M-ARCH-ELEMENT")
