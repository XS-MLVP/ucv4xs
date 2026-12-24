"""Real selftest: a CSR input takes effect one sampling edge later."""

import pytest

from suites.backend.ctrl.testbenches.mem_ctrl.env.transactions import CsrConfig


@pytest.mark.selftest
async def test_csr_effect_is_deferred_one_edge(env):
    await env.reset(cycles=2)
    await env.send_csr(CsrConfig(no_spec_load=0))
    await env.send_csr(CsrConfig(no_spec_load=1))

    same_edge = env.last_snapshot
    assert [same_edge.dispatch_resp(i).should_wait for i in range(8)] == [0] * 8

    await env.hold()
    next_edge = env.last_snapshot
    assert [next_edge.dispatch_resp(i).should_wait for i in range(8)] == [1] * 8
