"""Negative self-check: the contract checker must reject a wrong same-edge value.

The checker is fed two synthetic snapshots built from a real idle sample.  The
first records the accepted CSR image (no_spec_load=1); the second keeps that
image but forces every shouldWait low, which violates NOSPEC_FORCES_WAIT.
"""

from types import MappingProxyType

import pytest

from suites.backend.ctrl.testbenches.mem_ctrl.env.checker import MemCtrlChecker, MemCtrlCheckerError
from suites.backend.ctrl.testbenches.mem_ctrl.env.transactions import CsrConfig, MemCtrlSnapshot


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_checker_flags_forced_wait_violation(env):
    await env.reset(cycles=2)
    await env.send_csr(CsrConfig(no_spec_load=0))
    real = env.last_snapshot
    assert real.pin("reset") == 0

    base = dict(real.values)
    base["io_csrCtrl_noSpecLoad"] = 1

    accepted = MemCtrlSnapshot(
        index=real.index + 1,
        tick=real.tick + 2,
        values=MappingProxyType(dict(base)),
    )
    wrong_values = dict(base)
    for lane in range(8):
        wrong_values["io_dispatchLFSTio_resp_%d_bits_shouldWait" % lane] = 0
    wrong = MemCtrlSnapshot(
        index=real.index + 2,
        tick=real.tick + 4,
        values=MappingProxyType(wrong_values),
    )

    checker = MemCtrlChecker()
    checker.observe(accepted)  # records the accepted CSR image
    checker.observe(wrong)     # must flag the forced-wait violation

    rules = {violation.rule for violation in checker.violations}
    assert "NOSPEC_FORCES_WAIT" in rules
    assert checker.status.failed >= 1

    # The stored first error is preserved verbatim when the run is sealed.
    first = checker.violations[0]
    with pytest.raises(MemCtrlCheckerError) as info:
        checker.finish(timeout_cycles=8)
    assert first.rule in str(info.value)
    assert str(first.expected) in str(info.value)
    assert str(first.actual) in str(info.value)
