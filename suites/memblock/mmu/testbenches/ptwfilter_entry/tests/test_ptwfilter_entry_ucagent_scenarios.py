"""Scenario entry templates for PTWFilterEntry_1.

Each function below is a collectible pytest entry linked to one active scenario
in ``ut_project/docs/spec/verification/PTWFilterEntry_1.md`` that does not yet
have a real-DUT implementation in ``test_basic_api.py``.  Every template keeps
``assert False, "Not implemented"`` so an unimplemented entry can never be
recorded as a pass; these entries are collection placeholders only and are not
DUT functional evidence.

Scenarios already implemented with real-DUT comparisons (SC-ALLOC-BASIC,
SC-SEND-BASIC, SC-RETURN-NOMATCH, SC-FAST-EXACT) are covered by
``test_basic_api.py`` and are intentionally not duplicated here.
"""

import pytest

from suites.memblock.mmu.testbenches.ptwfilter_entry.env.ucagent.transactions import (
    ContextSelection,
    EarlyTransaction,
    IngressRequest,
    ReplyTransaction,
)
from suites.memblock.mmu.testbenches.ptwfilter_entry.tests.reference_model import (
    RefModel,
    compare_outputs,
    project_actual,
)
from suites.memblock.mmu.testbenches.ptwfilter_entry.tests.coverage_sampler import CoverageTracker


def ing(lane, vpn, mode=0, get_gpa=0, prefetch=0, valid=1):
    return IngressRequest(
        lane=lane,
        vpn=vpn,
        s2xlate=mode,
        get_gpa=get_gpa,
        from_hw_prefetch=prefetch,
        valid=valid,
    )


def reply_for(
    vpn,
    mode,
    *,
    level=0,
    level2=None,
    n=0,
    n2=None,
    asid=0,
    vmid=0,
    perm_g=0,
    valididx=0,
    valid=1,
    s1_tag=None,
    addr_low=None,
    s2_tag=None,
    s1_asid=None,
    s1_vmid=None,
    s2_vmid=None,
):
    tag = vpn >> 3 if s1_tag is None else s1_tag
    low = vpn & 7 if addr_low is None else addr_low
    s2tag = vpn if s2_tag is None else s2_tag
    l2 = level if level2 is None else level2
    nn2 = n if n2 is None else n2
    return ReplyTransaction(
        valid=valid,
        s2xlate=mode,
        s1_entry_tag=tag,
        s1_entry_asid=asid if s1_asid is None else s1_asid,
        s1_entry_vmid=vmid if s1_vmid is None else s1_vmid,
        s1_entry_n=n,
        s1_entry_perm_g=perm_g,
        s1_entry_level=level,
        s1_addr_low=low,
        valididx=valididx,
        s2_entry_tag=s2tag,
        s2_entry_vmid=vmid if s2_vmid is None else s2_vmid,
        s2_entry_n=nn2,
        s2_entry_level=l2,
    )


def early_for(vpn, mode, *, valid=1, s1_tag=None, addr_low=None, s2_tag=None):
    tag = vpn >> 3 if s1_tag is None else s1_tag
    low = vpn & 7 if addr_low is None else addr_low
    s2tag = vpn if s2_tag is None else s2_tag
    return EarlyTransaction(
        valid=valid,
        s2xlate=mode,
        s1_entry_tag=tag,
        s1_addr_low=low,
        s2_entry_tag=s2tag,
    )


class Harness:
    def __init__(self, api, ut_check):
        self.api = api
        self.ut_check = ut_check
        self.model = RefModel()
        self.context = ContextSelection(satp_asid=0, vsatp_asid=0, hgatp_vmid=0)
        self.cov = CoverageTracker()
        api.configure_context(self.context)

    async def reset(self):
        await self.api.reset()
        self.model.clear()
        self.context = ContextSelection(satp_asid=0, vsatp_asid=0, hgatp_vmid=0)
        self.api.configure_context(self.context)
        self.cov.on_reset()

    async def cycle(
        self,
        *,
        ingress=(),
        reply=None,
        early=None,
        issue_ready=0,
        flush=0,
        reset=0,
        context=None,
    ):
        if context is not None:
            self.context = context
        expected = self.model.step(
            ingress=ingress,
            reply=reply,
            early=early,
            context=self.context,
            issue_ready=issue_ready,
            flush=flush,
            reset=reset,
        )
        diag = self.model.last_diag
        exchange = await self.api.step_exchange(
            ingress=ingress,
            reply=reply,
            early=early,
            issue_ready=issue_ready,
            flush=flush,
            reset=reset,
            context=self.context,
        )
        self.cov.process_cycle(exchange, diag)
        return expected, exchange

    def check(self, matrix_id, expected, exchange, **kwargs):
        self.cov.sample_cycle(exchange.cycle)
        compare_outputs(
            self.ut_check,
            matrix_id,
            expected,
            project_actual(exchange),
            **kwargs,
        )

    async def close(self):
        report = await self.api.finish(observe_cycles=0)
        assert report.ok is True
        assert report.outstanding_notice_observations == 0


async def setup_single(h, key, mode, *, lane=0, sent=False, get_gpa=0, prefetch=0):
    await h.reset()
    e, x = await h.cycle(ingress=(ing(lane, key, mode, get_gpa, prefetch),))
    if sent:
        e, x = await h.cycle(issue_ready=1)
    return e, x


async def probe_reply(h, matrix_id, reply, *, context=None):
    e, x = await h.cycle(reply=reply, context=context)
    h.check(matrix_id, e, x)
    e, x = await h.cycle(reply=reply, context=context)
    h.check(matrix_id, e, x)


@pytest.mark.scenario("SC-ALLOC-DEDUP")
@pytest.mark.asyncio
async def test_scenario_alloc_dedup(uca_ptwfilter_entry_env, ut_check):
    """Existing duplicates keep the lowest slot and never update attributes."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    await h.reset()
    key = 0x1000
    key_alt_mode = 0x2000
    e, x = await h.cycle(ingress=(ing(0, key, 0, 1, 0),))
    h.check("M-ALLOC-DEDUP-03", e, x)
    e, x = await h.cycle(ingress=(ing(0, key_alt_mode, 1, 0, 1),))
    h.check("M-ALLOC-DEDUP-03", e, x)

    e, x = await h.cycle(
        ingress=(
            ing(0, key, 0, 0, 1),
            ing(1, key, 0, 1, 1),
            ing(2, key_alt_mode, 1, 1, 0),
            ing(3, 0x3000, 0, 0, 1),
        )
    )
    h.check("M-ALLOC-DEDUP-01", e, x)

    e, x = await h.cycle(reply=reply_for(key, 0, level=0, n=1))
    h.check("M-ALLOC-DEDUP-01", e, x)
    e, x = await h.cycle(reply=reply_for(key_alt_mode, 1, level=0, n=1))
    h.check("M-ALLOC-DEDUP-01", e, x)

    await setup_single(h, key, 0, lane=0, sent=False, get_gpa=1, prefetch=0)
    e, x = await h.cycle(ingress=(ing(0, key, 0, 1, 0),))
    h.check("M-ALLOC-DEDUP-01", e, x)
    await h.close()


@pytest.mark.scenario("SC-ALLOC-DEDUP")
@pytest.mark.asyncio
async def test_scenario_alloc_dedup_same_cycle(uca_ptwfilter_entry_env, ut_check):
    """Same-cycle higher-lane duplicates inherit lane 0 id/full and never spill."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    await h.reset()
    for offset in range(4):
        e, x = await h.cycle(ingress=(ing(0, 0x4000 + offset * 0x10, 0),))
        h.check("M-ALLOC-DEDUP-02", e, x)

    new_key = 0x5000
    e, x = await h.cycle(
        ingress=(
            ing(0, new_key, 0, 1, 0),
            ing(1, new_key, 0, 0, 1),
            ing(2, new_key, 0, 1, 1),
        )
    )
    h.check("M-ALLOC-DEDUP-02", e, x)

    e, x = await h.cycle(ingress=(ing(1, new_key, 0, 0, 0, valid=0),))
    h.check("M-ALLOC-DEDUP-02", e, x)
    e, x = await h.cycle(reply=reply_for(new_key, 0, level=0, n=1))
    h.check("M-ALLOC-DEDUP-02", e, x)
    await h.close()


@pytest.mark.scenario("SC-ALLOC-DEDUP")
@pytest.mark.asyncio
async def test_scenario_alloc_dedup_modes(uca_ptwfilter_entry_env, ut_check):
    """Same VPN with four different s2xlate values allocates independently."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    await h.reset()
    for mode in range(4):
        e, x = await h.cycle(ingress=(ing(0, 0, mode, mode & 1, (mode >> 1) & 1),))
        h.check("M-ALLOC-DEDUP-03", e, x)
    e, x = await h.cycle(ingress=(ing(0, 0, 0, 1, 1),))
    h.check("M-ALLOC-DEDUP-03", e, x)

    all_ones = (1 << 38) - 1
    e, x = await h.cycle(ingress=(ing(1, all_ones, 0, 0, 1),))
    h.check("M-ALLOC-DEDUP-03", e, x)
    e, x = await h.cycle(ingress=(ing(1, all_ones, 1, 1, 0),))
    h.check("M-ALLOC-DEDUP-03", e, x)
    await h.close()


@pytest.mark.scenario("SC-ALLOC-FULL")
@pytest.mark.asyncio
async def test_scenario_alloc_full(uca_ptwfilter_entry_env, ut_check):
    """Full group never borrows, reports full regardless of valid, releases next cycle."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    await h.reset()
    keys = [0x6000 + offset * 0x10 for offset in range(4)]
    for key in keys:
        e, x = await h.cycle(ingress=(ing(0, key, 0, 1, 0),))
        h.check("M-ALLOC-FULL-01", e, x)

    new_key = 0x7000
    e, x = await h.cycle(
        ingress=(ing(0, new_key, 0, 1, 0), ing(1, 0x7100, 0, 0, 1))
    )
    h.check("M-ALLOC-FULL-01", e, x)

    e, x = await h.cycle(ingress=(ing(0, keys[0], 0, 0, 1),))
    h.check("M-ALLOC-FULL-02", e, x)

    e, x = await h.cycle(ingress=(ing(0, 0x7200, 0, 1, 1, valid=0),))
    h.check("M-ALLOC-FULL-02", e, x)

    e, x = await h.cycle(
        ingress=(ing(0, new_key, 0, 1, 0),),
        reply=reply_for(keys[0], 0, level=0, n=1),
    )
    h.check("M-ALLOC-FULL-03", e, x)

    e, x = await h.cycle(ingress=(ing(0, new_key, 0, 1, 0),))
    h.check("M-ALLOC-FULL-03", e, x)

    e, x = await h.cycle(reply=reply_for(keys[0], 0, level=0, n=1))
    h.check("M-ALLOC-FULL-03", e, x)
    await h.close()


@pytest.mark.scenario("SC-ALLOC-RESP-SUPPRESS")
@pytest.mark.asyncio
async def test_scenario_alloc_resp_suppress(uca_ptwfilter_entry_env, ut_check):
    """Valid response covering a candidate suppresses allocation while hitting an existing slot."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    await h.reset()
    presets = (
        ing(0, 0x1000, 0, 1, 0),
        ing(1, 0x2000, 1, 0, 1),
        ing(2, 0x3000, 2, 1, 0),
        ing(3, 0x4000, 3, 0, 1),
    )
    for request in presets:
        e, x = await h.cycle(ingress=(request,))
        h.check("M-ALLOC-SUPPRESS-01", e, x)

    candidate = 0x1100
    e, x = await h.cycle(
        ingress=(ing(0, candidate, 0, 1, 1),),
        reply=reply_for(0x1000, 0, level=1),
    )
    h.check("M-ALLOC-SUPPRESS-01", e, x)

    e, x = await h.cycle(ingress=(ing(0, candidate, 0, 0, 0, valid=0),))
    h.check("M-ALLOC-SUPPRESS-01", e, x)
    e, x = await h.cycle(reply=reply_for(candidate, 0, level=0, n=1))
    h.check("M-ALLOC-SUPPRESS-01", e, x)
    await h.close()


@pytest.mark.scenario("SC-ALLOC-RESP-SUPPRESS")
@pytest.mark.asyncio
async def test_scenario_alloc_resp_suppress_candidate_only(uca_ptwfilter_entry_env, ut_check):
    """Candidate-only response suppresses allocation and never produces backfill or Issue."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    await h.reset()
    candidate = 0x2000
    e, x = await h.cycle(
        ingress=(ing(0, candidate, 0, 1, 0),),
        reply=reply_for(candidate, 0, level=0, n=1),
    )
    h.check("M-ALLOC-SUPPRESS-02", e, x)

    e, x = await h.cycle(issue_ready=1)
    h.check("M-ALLOC-SUPPRESS-02", e, x)
    e, x = await h.cycle(ingress=(ing(0, candidate, 0, 0, 0, valid=0),))
    h.check("M-ALLOC-SUPPRESS-02", e, x)
    await h.close()


@pytest.mark.scenario("SC-ALLOC-RESP-SUPPRESS")
@pytest.mark.asyncio
async def test_scenario_alloc_resp_suppress_nomatch_and_invalid(uca_ptwfilter_entry_env, ut_check):
    """Zero-hit valid and invalid replies never suppress a new candidate."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    await h.reset()
    existing = 0x3000
    e, x = await h.cycle(ingress=(ing(0, existing, 0, 1, 0),))
    h.check("M-ALLOC-SUPPRESS-03", e, x)

    e, x = await h.cycle(
        ingress=(ing(0, 0x3100, 0, 0, 1),),
        reply=reply_for(0x9000, 0, level=0, n=1),
    )
    h.check("M-ALLOC-SUPPRESS-03", e, x)

    e, x = await h.cycle(
        ingress=(ing(0, 0x3200, 0, 1, 1),),
        reply=reply_for(0x3200, 0, level=0, n=1, valid=0),
    )
    h.check("M-ALLOC-SUPPRESS-03", e, x)

    e, x = await h.cycle(reply=reply_for(existing, 0, level=0, n=1))
    h.check("M-ALLOC-SUPPRESS-03", e, x)
    await h.close()


@pytest.mark.scenario("SC-ALLOC-REUSE")
@pytest.mark.asyncio
async def test_scenario_alloc_reuse(uca_ptwfilter_entry_env, ut_check):
    """Reused slot overwrites payload, clears sent history and revives no old key."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    await h.reset()
    old_key = 0x1000
    new_key = 0x2000
    e, x = await h.cycle(ingress=(ing(0, old_key, 0, 1, 0),))
    h.check("M-ALLOC-REUSE-01", e, x)
    e, x = await h.cycle(issue_ready=1)
    h.check("M-ALLOC-REUSE-02", e, x)
    e, x = await h.cycle(reply=reply_for(old_key, 0, level=0, n=1))
    h.check("M-ALLOC-REUSE-01", e, x)

    e, x = await h.cycle(ingress=(ing(0, new_key, 1, 0, 1),))
    h.check("M-ALLOC-REUSE-01", e, x)
    e, x = await h.cycle(issue_ready=1)
    h.check("M-ALLOC-REUSE-02", e, x)
    e, x = await h.cycle(early=early_for(new_key, 1))
    h.check("M-ALLOC-REUSE-02", e, x)
    e, x = await h.cycle()
    h.check("M-ALLOC-REUSE-01", e, x)
    e, x = await h.cycle(reply=reply_for(new_key, 1, level=0, n=1))
    h.check("M-ALLOC-REUSE-01", e, x)
    e, x = await h.cycle(reply=reply_for(old_key, 0, level=0, n=1))
    h.check("M-ALLOC-REUSE-01", e, x)
    await h.close()


@pytest.mark.scenario("SC-ALLOC-LANE3")
@pytest.mark.asyncio
async def test_scenario_alloc_lane3(uca_ptwfilter_entry_env, ut_check):
    """Lane 3 allocates slot 12 verified indirectly via Issue, Notice and Result."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    await h.reset()
    key = 0x1000
    e, x = await h.cycle(ingress=(ing(3, key, 0, 1, 1),))
    h.check("M-ALLOC-LANE3-01", e, x)
    e, x = await h.cycle(issue_ready=1)
    h.check("M-ALLOC-LANE3-01", e, x)
    e, x = await h.cycle(early=early_for(key, 0))
    h.check("M-ALLOC-LANE3-01", e, x)
    e, x = await h.cycle()
    h.check("M-ALLOC-LANE3-01", e, x)
    e, x = await h.cycle(reply=reply_for(key, 0, level=0, n=1))
    h.check("M-ALLOC-LANE3-01", e, x)
    e, x = await h.cycle(issue_ready=1)
    h.check("M-ALLOC-LANE3-01", e, x)
    await h.close()


@pytest.mark.scenario("SC-ALLOC-LANE3")
@pytest.mark.asyncio
async def test_scenario_alloc_lane3_same_key_as_lane0(uca_ptwfilter_entry_env, ut_check):
    """Lane 3 same-cycle duplicate of lane 0 never allocates into group 3."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    await h.reset()
    key = 0x2000
    e, x = await h.cycle(
        ingress=(ing(0, key, 0, 1, 0), ing(3, key, 0, 0, 1))
    )
    h.check("M-ALLOC-LANE3-01", e, x)
    e, x = await h.cycle(early=early_for(key, 0))
    h.check("M-ALLOC-LANE3-01", e, x)
    e, x = await h.cycle()
    h.check("M-ALLOC-LANE3-01", e, x)
    e, x = await h.cycle(reply=reply_for(key, 0, level=0, n=1))
    h.check("M-ALLOC-LANE3-01", e, x)
    e, x = await h.cycle(issue_ready=1)
    h.check("M-ALLOC-LANE3-01", e, x)
    await h.close()


@pytest.mark.scenario("SC-SEND-WAIT")
@pytest.mark.asyncio
async def test_scenario_send_wait(uca_ptwfilter_entry_env, ut_check):
    """Empty selection and two consecutive wait cycles are reachable without handshake side effects."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    await h.reset()
    key = 0x1000
    e, x = await h.cycle(issue_ready=0)
    h.check("M-SEND-WAIT-01", e, x)
    e, x = await h.cycle(ingress=(ing(0, key, 0, 1, 0),), issue_ready=0)
    h.check("M-SEND-WAIT-01", e, x)
    e, x = await h.cycle(issue_ready=0)
    h.check("M-SEND-WAIT-02", e, x)
    assert x.issue.valid == 1 and x.issue.accepted is False
    e, x = await h.cycle(issue_ready=0)
    h.check("M-SEND-WAIT-02", e, x)
    assert x.issue.valid == 1 and x.issue.accepted is False
    e, x = await h.cycle(issue_ready=1)
    h.check("M-SEND-WAIT-02", e, x)
    assert x.issue.accepted is True and len(x.handshake_acceptances) == 1
    e, x = await h.cycle(issue_ready=1)
    h.check("M-SEND-WAIT-01", e, x)
    h.check("M-SEND-WAIT-02", e, x)
    await h.close()


@pytest.mark.scenario("SC-SEND-RESELECT")
@pytest.mark.asyncio
async def test_scenario_send_reselect(uca_ptwfilter_entry_env, ut_check):
    """Waiting Issue holds payload, reselects on low insert, withdraws on release."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    key_high = 0x2000
    key_low = 0x1000
    ctx_change = ContextSelection(satp_asid=0x55, vsatp_asid=0x66, hgatp_vmid=0x77)
    ctx_zero = ContextSelection(satp_asid=0, vsatp_asid=0, hgatp_vmid=0)
    await h.reset()
    await h.cycle(ingress=(ing(1, key_high, 0, 1, 0),), issue_ready=0)
    e, x = await h.cycle(issue_ready=0, context=ctx_change)
    h.check("M-SEND-RESELECT-01", e, x)
    e, x = await h.cycle(issue_ready=0, context=ctx_zero)
    h.check("M-SEND-RESELECT-01", e, x)
    e, x = await h.cycle(
        ingress=(ing(0, key_low, 0, 0, 1),), issue_ready=0
    )
    h.check("M-SEND-RESELECT-01", e, x)
    e, x = await h.cycle(issue_ready=0)
    h.check("M-SEND-RESELECT-02", e, x)
    e, x = await h.cycle(
        issue_ready=0, reply=reply_for(key_low, 0, level=0, n=1)
    )
    h.check("M-SEND-RESELECT-03", e, x)
    e, x = await h.cycle(issue_ready=0)
    h.check("M-SEND-RESELECT-03", e, x)
    e, x = await h.cycle(
        issue_ready=0, reply=reply_for(key_high, 0, level=0, n=1)
    )
    h.check("M-SEND-RESELECT-03", e, x)
    e, x = await h.cycle(issue_ready=1)
    h.check("M-SEND-RESELECT-03", e, x)

    await h.reset()
    await h.cycle(ingress=(ing(1, key_high, 0, 1, 0),), issue_ready=0)
    await h.cycle(issue_ready=0)
    await h.cycle(ingress=(ing(0, key_low, 0, 0, 1),), issue_ready=0)
    e, x = await h.cycle(issue_ready=1)
    h.check("M-SEND-RESELECT-04", e, x)
    assert x.issue.accepted is True and len(x.handshake_acceptances) == 1
    e, x = await h.cycle(issue_ready=1)
    h.check("M-SEND-RESELECT-04", e, x)
    assert x.issue.accepted is True and len(x.handshake_acceptances) == 1
    e, x = await h.cycle(issue_ready=1)
    h.check("M-SEND-RESELECT-04", e, x)
    assert x.issue.accepted is False
    await h.close()


@pytest.mark.scenario("SC-SEND-SAME-CYCLE")
@pytest.mark.asyncio
async def test_scenario_send_same_cycle_new_alloc(uca_ptwfilter_entry_env, ut_check):
    """A same-edge new allocation is not issued until the next cycle."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    await h.reset()
    key = 0x1000
    e, x = await h.cycle(ingress=(ing(0, key, 0, 1, 0),), issue_ready=0)
    h.check("M-SEND-SAME-01", e, x)
    e, x = await h.cycle(issue_ready=1)
    h.check("M-SEND-SAME-01", e, x)
    e, x = await h.cycle(issue_ready=1)
    h.check("M-SEND-SAME-01", e, x)
    await h.close()


@pytest.mark.scenario("SC-SEND-SAME-CYCLE")
@pytest.mark.asyncio
async def test_scenario_send_same_cycle_accept_and_release(uca_ptwfilter_entry_env, ut_check):
    """Same-edge accept and Reply leaves no occupancy or pending resend."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    await setup_single(h, 0x1000, 0, lane=0, sent=False, get_gpa=1, prefetch=0)
    e, x = await h.cycle(
        issue_ready=1, reply=reply_for(0x1000, 0, level=0, n=1)
    )
    h.check("M-SEND-SAME-02", e, x)
    assert x.issue.accepted is True
    e, x = await h.cycle(issue_ready=1)
    h.check("M-SEND-SAME-02", e, x)
    e, x = await h.cycle(reply=reply_for(0x1000, 0, level=0, n=1))
    h.check("M-SEND-SAME-02", e, x)
    await h.close()


@pytest.mark.scenario("SC-SEND-SAME-CYCLE")
@pytest.mark.asyncio
async def test_scenario_send_same_cycle_release_unsent(uca_ptwfilter_entry_env, ut_check):
    """An unsent item released by a valid Reply is never issued."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    await h.reset()
    key0 = 0x1000
    key1 = 0x1010
    await h.cycle(ingress=(ing(0, key0, 0, 1, 0),), issue_ready=0)
    await h.cycle(ingress=(ing(0, key1, 0, 0, 1),), issue_ready=0)
    e, x = await h.cycle(
        issue_ready=0, reply=reply_for(key1, 0, level=0, n=1)
    )
    h.check("M-SEND-SAME-03", e, x)
    e, x = await h.cycle(issue_ready=1)
    h.check("M-SEND-SAME-03", e, x)
    assert x.issue.accepted is True
    e, x = await h.cycle(issue_ready=1)
    h.check("M-SEND-SAME-03", e, x)
    e, x = await h.cycle(reply=reply_for(key1, 0, level=0, n=1))
    h.check("M-SEND-SAME-03", e, x)
    await h.close()


@pytest.mark.scenario("SC-SEND-SAME-CYCLE")
@pytest.mark.asyncio
async def test_scenario_send_same_cycle_context_ready(uca_ptwfilter_entry_env, ut_check):
    """Context changes never rewrite Issue payload and ready=0 never cancels."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    await h.reset()
    ctx_a = ContextSelection(satp_asid=0x1111, vsatp_asid=0x2222, hgatp_vmid=0x3333)
    ctx_b = ContextSelection(satp_asid=0x4444, vsatp_asid=0x5555, hgatp_vmid=0x6666)
    await h.cycle(ingress=(ing(0, 0x1000, 0, 1, 0),), issue_ready=0)
    await h.cycle(ingress=(ing(0, 0x1010, 1, 0, 1),), issue_ready=0)
    e, x = await h.cycle(issue_ready=0, context=ctx_a)
    h.check("M-SEND-SAME-04", e, x)
    e, x = await h.cycle(issue_ready=1, context=ctx_b)
    h.check("M-SEND-SAME-04", e, x)
    assert x.issue.accepted is True
    e, x = await h.cycle(issue_ready=0, context=ctx_a)
    h.check("M-SEND-SAME-04", e, x)
    e, x = await h.cycle(issue_ready=1, context=ctx_b)
    h.check("M-SEND-SAME-04", e, x)
    assert x.issue.accepted is True
    e, x = await h.cycle(issue_ready=0, context=ctx_a)
    h.check("M-SEND-SAME-04", e, x)
    await h.close()


@pytest.mark.scenario("SC-RETURN-MODE0")
@pytest.mark.asyncio
async def test_scenario_return_mode0_basic(uca_ptwfilter_entry_env, ut_check):
    """Mode 0 matches ASID/global, ignores VMID and rejects ASID mismatch."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    key = 0x40001000
    ctx = ContextSelection(satp_asid=0x1234, vsatp_asid=0, hgatp_vmid=0xFFFF)
    await setup_single(h, key, 0, lane=0, sent=True, get_gpa=1, prefetch=0)
    await probe_reply(
        h,
        "M-RET0-01",
        reply_for(key, 0, level=0, n=1, asid=0x1234, perm_g=0, vmid=0x1234),
        context=ctx,
    )
    await setup_single(h, key, 0, lane=1, sent=False, get_gpa=0, prefetch=1)
    await probe_reply(
        h,
        "M-RET0-01",
        reply_for(key, 0, level=0, n=1, asid=0x9999, perm_g=1, vmid=0x2AAA),
        context=ctx,
    )
    await setup_single(h, key, 0, lane=0, sent=True, get_gpa=1, prefetch=1)
    await probe_reply(
        h,
        "M-RET0-05",
        reply_for(key, 0, level=0, n=1, asid=0x1234, vmid=0x0001),
        context=ContextSelection(satp_asid=0x1234, vsatp_asid=0, hgatp_vmid=0x3ABC),
    )
    await setup_single(h, key, 0, lane=0, sent=False, get_gpa=1, prefetch=1)
    e, x = await h.cycle(
        reply=reply_for(key, 0, level=0, n=1, asid=0x9999, perm_g=0),
        context=ctx,
    )
    h.check("M-RET0-06", e, x)
    e, x = await h.cycle(
        reply=reply_for(key, 0, level=0, n=1, asid=0x1234, perm_g=0),
        context=ctx,
    )
    h.check("M-RET0-06", e, x)
    await h.close()


@pytest.mark.scenario("SC-RETURN-MODE0")
@pytest.mark.asyncio
async def test_scenario_return_mode0_level0_n(uca_ptwfilter_entry_env, ut_check):
    """Mode 0 level0 N=0 checks valididx and bit3; N=1 relaxes to bit4."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    key = 0x40001000
    await setup_single(h, key, 0, lane=0, sent=False, get_gpa=1, prefetch=0)
    await probe_reply(
        h,
        "M-RET0-02",
        reply_for(key, 0, level=0, n=0, valididx=1 << 0),
    )
    await setup_single(h, key, 0, lane=0, sent=True, get_gpa=1, prefetch=0)
    e, x = await h.cycle(reply=reply_for(key, 0, level=0, n=0, valididx=0))
    h.check("M-RET0-02", e, x)
    e, x = await h.cycle(reply=reply_for(key, 0, level=0, n=0, valididx=1 << 0))
    h.check("M-RET0-02", e, x)
    await setup_single(h, 0x40001002, 0, lane=1, sent=False, get_gpa=0, prefetch=1)
    e, x = await h.cycle(
        reply=reply_for(0x40001002, 0, level=0, n=0, valididx=1 << 0)
    )
    h.check("M-RET0-02", e, x)
    e, x = await h.cycle(
        reply=reply_for(0x40001002, 0, level=0, n=0, valididx=1 << 2)
    )
    h.check("M-RET0-02", e, x)
    await setup_single(h, key, 0, lane=0, sent=False, get_gpa=1, prefetch=0)
    e, x = await h.cycle(
        reply=reply_for(key ^ 0x5, 0, level=0, n=0, valididx=1 << 0)
    )
    h.check("M-RET0-02", e, x)

    await setup_single(h, key, 0, lane=0, sent=True, get_gpa=1, prefetch=0)
    await probe_reply(
        h,
        "M-RET0-03",
        reply_for(key ^ 0xF, 0, level=0, n=1, valididx=0),
    )
    await setup_single(h, key, 0, lane=1, sent=False, get_gpa=0, prefetch=1)
    e, x = await h.cycle(reply=reply_for(key ^ 0x10, 0, level=0, n=1))
    h.check("M-RET0-03", e, x)
    e, x = await h.cycle(reply=reply_for(key, 0, level=0, n=1))
    h.check("M-RET0-03", e, x)
    await h.close()


@pytest.mark.scenario("SC-RETURN-MODE0")
@pytest.mark.asyncio
async def test_scenario_return_mode0_levels(uca_ptwfilter_entry_env, ut_check):
    """Mode 0 level1/2/3 compare bits 37..9, 37..18 and 37..27."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    key = 0x40001000

    async def level_trial(level, hit_delta, miss_delta, *, lane, sent):
        await setup_single(h, key, 0, lane=lane, sent=sent, get_gpa=1, prefetch=1)
        hit_reply = reply_for(key ^ hit_delta, 0, level=level)
        e, x = await h.cycle(reply=hit_reply)
        h.check("M-RET0-04", e, x)
        e, x = await h.cycle(reply=hit_reply)
        h.check("M-RET0-04", e, x)
        await setup_single(h, key, 0, lane=lane, sent=sent, get_gpa=1, prefetch=1)
        e, x = await h.cycle(reply=reply_for(key ^ miss_delta, 0, level=level))
        h.check("M-RET0-04", e, x)
        e, x = await h.cycle(reply=reply_for(key, 0, level=level))
        h.check("M-RET0-04", e, x)

    await level_trial(1, 0x1FF, 0x200, lane=0, sent=True)
    await level_trial(2, 0x3FFFF, 0x40000, lane=1, sent=False)
    await level_trial(3, 0x7FFFFFF, 0x8000000, lane=0, sent=False)
    await h.close()


@pytest.mark.scenario("SC-RETURN-MODE1")
@pytest.mark.asyncio
async def test_scenario_return_mode1_context(uca_ptwfilter_entry_env, ut_check):
    """Mode 1 requires VMID match and ASID/global; global never exempts VMID."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    key = 0x40001000
    ctx = ContextSelection(satp_asid=0, vsatp_asid=0x5678, hgatp_vmid=0x1234)
    await setup_single(h, key, 1, lane=0, sent=True, get_gpa=1, prefetch=0)
    await probe_reply(
        h,
        "M-RET1-01",
        reply_for(key, 1, level=0, n=1, vmid=0x1234, asid=0x5678, perm_g=0),
        context=ctx,
    )
    await setup_single(h, key, 1, lane=1, sent=False, get_gpa=0, prefetch=1)
    await probe_reply(
        h,
        "M-RET1-01",
        reply_for(key, 1, level=0, n=1, vmid=0x1234, asid=0x9999, perm_g=1),
        context=ctx,
    )
    await setup_single(h, key, 1, lane=0, sent=False, get_gpa=1, prefetch=1)
    e, x = await h.cycle(
        reply=reply_for(key, 1, level=0, n=1, vmid=0x1235, asid=0x5678, perm_g=0),
        context=ctx,
    )
    h.check("M-RET1-01", e, x)
    e, x = await h.cycle(
        reply=reply_for(key, 1, level=0, n=1, vmid=0x1234, asid=0x5678, perm_g=0),
        context=ctx,
    )
    h.check("M-RET1-01", e, x)
    await setup_single(h, key, 1, lane=0, sent=True, get_gpa=1, prefetch=1)
    e, x = await h.cycle(
        reply=reply_for(key, 1, level=0, n=1, vmid=0x1235, asid=0x9999, perm_g=1),
        context=ctx,
    )
    h.check("M-RET1-01", e, x)
    e, x = await h.cycle(
        reply=reply_for(key, 1, level=0, n=1, vmid=0x1234, asid=0x9999, perm_g=1),
        context=ctx,
    )
    h.check("M-RET1-01", e, x)
    await h.close()


@pytest.mark.scenario("SC-RETURN-MODE1")
@pytest.mark.asyncio
async def test_scenario_return_mode1_level0_n(uca_ptwfilter_entry_env, ut_check):
    """Mode 1 level0 N=0 compares full 38 bits; N=1 relaxes to bit4; no valididx check."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    key = 0x40001000
    ctx = ContextSelection(satp_asid=0, vsatp_asid=0, hgatp_vmid=0)
    await setup_single(h, key, 1, lane=0, sent=True, get_gpa=1, prefetch=0)
    await probe_reply(
        h,
        "M-RET1-02",
        reply_for(key, 1, level=0, n=0, vmid=0, asid=0, valididx=0),
        context=ctx,
    )
    await setup_single(h, key, 1, lane=1, sent=False, get_gpa=0, prefetch=1)
    e, x = await h.cycle(
        reply=reply_for(key ^ 1, 1, level=0, n=0, vmid=0, asid=0, valididx=0),
        context=ctx,
    )
    h.check("M-RET1-02", e, x)
    e, x = await h.cycle(
        reply=reply_for(key, 1, level=0, n=0, vmid=0, asid=0, valididx=0),
        context=ctx,
    )
    h.check("M-RET1-02", e, x)

    await setup_single(h, key, 1, lane=0, sent=False, get_gpa=1, prefetch=0)
    await probe_reply(
        h,
        "M-RET1-03",
        reply_for(key ^ 0xF, 1, level=0, n=1, vmid=0, asid=0, valididx=0),
        context=ctx,
    )
    await setup_single(h, key, 1, lane=1, sent=True, get_gpa=0, prefetch=1)
    e, x = await h.cycle(
        reply=reply_for(key ^ 0x10, 1, level=0, n=1, vmid=0, asid=0),
        context=ctx,
    )
    h.check("M-RET1-03", e, x)
    e, x = await h.cycle(
        reply=reply_for(key, 1, level=0, n=1, vmid=0, asid=0),
        context=ctx,
    )
    h.check("M-RET1-03", e, x)
    await h.close()


@pytest.mark.scenario("SC-RETURN-MODE1")
@pytest.mark.asyncio
async def test_scenario_return_mode1_levels(uca_ptwfilter_entry_env, ut_check):
    """Mode 1 level1/2/3 prefix matching and VMID requirement."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    key = 0x40001000
    ctx = ContextSelection(satp_asid=0, vsatp_asid=0x5678, hgatp_vmid=0x1234)

    async def level_trial(level, hit_delta, miss_delta, *, lane, sent):
        await setup_single(h, key, 1, lane=lane, sent=sent, get_gpa=1, prefetch=1)
        hit_reply = reply_for(
            key ^ hit_delta, 1, level=level, vmid=0x1234, asid=0x5678
        )
        e, x = await h.cycle(reply=hit_reply, context=ctx)
        h.check("M-RET1-04", e, x)
        e, x = await h.cycle(reply=hit_reply, context=ctx)
        h.check("M-RET1-04", e, x)
        await setup_single(h, key, 1, lane=lane, sent=sent, get_gpa=1, prefetch=1)
        e, x = await h.cycle(
            reply=reply_for(key ^ miss_delta, 1, level=level, vmid=0x1234, asid=0x5678),
            context=ctx,
        )
        h.check("M-RET1-04", e, x)
        e, x = await h.cycle(
            reply=reply_for(key, 1, level=level, vmid=0x1234, asid=0x5678),
            context=ctx,
        )
        h.check("M-RET1-04", e, x)

    await level_trial(1, 0x1FF, 0x200, lane=0, sent=True)
    await level_trial(2, 0x3FFFF, 0x40000, lane=1, sent=False)
    await level_trial(3, 0x7FFFFFF, 0x8000000, lane=0, sent=False)

    await setup_single(h, key, 1, lane=0, sent=False, get_gpa=1, prefetch=1)
    e, x = await h.cycle(
        reply=reply_for(
            key, 1, level=1, vmid=0x1235, asid=0x9999, perm_g=1
        ),
        context=ctx,
    )
    h.check("M-RET1-04", e, x)
    e, x = await h.cycle(
        reply=reply_for(
            key, 1, level=1, vmid=0x1234, asid=0x9999, perm_g=1
        ),
        context=ctx,
    )
    h.check("M-RET1-04", e, x)
    await h.close()


@pytest.mark.scenario("SC-RETURN-MODE2")
@pytest.mark.asyncio
async def test_scenario_return_mode2_ignores_level1(uca_ptwfilter_entry_env, ut_check):
    """Mode 2 matches only the s2 tag and VMID, ignoring all level-1 fields and ASID/global."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    key = 0x40001000
    ctx = ContextSelection(satp_asid=0x1111, vsatp_asid=0x3333, hgatp_vmid=0x2222)
    await h.reset()
    e, x = await h.cycle(ingress=(ing(0, key, 2, 1, 0),))
    h.check("M-RET2-01", e, x)
    e, x = await h.cycle(issue_ready=1)
    h.check("M-RET2-01", e, x)
    e, x = await h.cycle(ingress=(ing(1, key, 0, 0, 1),))
    h.check("M-RET2-01", e, x)

    reply = reply_for(
        key,
        2,
        level=0,
        n=1,
        s2_vmid=0x2222,
        s1_tag=0x1234567,
        addr_low=7,
        s1_asid=0xDEAD,
        perm_g=0,
        s1_vmid=0x1111,
        valididx=0,
    )
    reply = ReplyTransaction(
        **{
            **reply.as_dict(),
            "s1_entry_level": 3,
            "s1_entry_n": 0,
        }
    )
    e, x = await h.cycle(reply=reply, context=ctx)
    h.check("M-RET2-01", e, x)
    e, x = await h.cycle(reply=reply, context=ctx)
    h.check("M-RET2-01", e, x)
    await h.close()


@pytest.mark.scenario("SC-RETURN-MODE2")
@pytest.mark.asyncio
async def test_scenario_return_mode2_level0_n(uca_ptwfilter_entry_env, ut_check):
    """Mode 2 level0 N=0 compares full 38 s2 bits; N=1 relaxes to bit4; no valididx."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    key = 0x40001000
    ctx = ContextSelection(satp_asid=0, vsatp_asid=0, hgatp_vmid=0)
    await setup_single(h, key, 2, lane=0, sent=True, get_gpa=1, prefetch=0)
    await probe_reply(
        h,
        "M-RET2-02",
        reply_for(
            key,
            2,
            level=0,
            n=0,
            s2_vmid=0,
            s1_tag=0x1234567,
            addr_low=7,
            valididx=0,
        ),
        context=ctx,
    )
    await setup_single(h, key, 2, lane=1, sent=False, get_gpa=0, prefetch=1)
    e, x = await h.cycle(
        reply=reply_for(key ^ 1, 2, level=0, n=0, s2_vmid=0, valididx=0),
        context=ctx,
    )
    h.check("M-RET2-02", e, x)
    e, x = await h.cycle(
        reply=reply_for(key, 2, level=0, n=0, s2_vmid=0, valididx=0),
        context=ctx,
    )
    h.check("M-RET2-02", e, x)

    await setup_single(h, key, 2, lane=0, sent=False, get_gpa=1, prefetch=0)
    await probe_reply(
        h,
        "M-RET2-03",
        reply_for(key ^ 0xF, 2, level=0, n=1, s2_vmid=0, valididx=0),
        context=ctx,
    )
    await setup_single(h, key, 2, lane=1, sent=True, get_gpa=0, prefetch=1)
    e, x = await h.cycle(
        reply=reply_for(key ^ 0x10, 2, level=0, n=1, s2_vmid=0),
        context=ctx,
    )
    h.check("M-RET2-03", e, x)
    e, x = await h.cycle(
        reply=reply_for(key, 2, level=0, n=1, s2_vmid=0),
        context=ctx,
    )
    h.check("M-RET2-03", e, x)
    await h.close()


@pytest.mark.scenario("SC-RETURN-MODE2")
@pytest.mark.asyncio
async def test_scenario_return_mode2_levels(uca_ptwfilter_entry_env, ut_check):
    """Mode 2 level1/2/3 s2 prefix matching and VMID rejection."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    key = 0x40001000
    ctx = ContextSelection(satp_asid=0, vsatp_asid=0, hgatp_vmid=0x2222)

    async def level_trial(level, hit_delta, miss_delta, *, lane, sent):
        await setup_single(h, key, 2, lane=lane, sent=sent, get_gpa=1, prefetch=1)
        hit_reply = reply_for(key ^ hit_delta, 2, level=level, s2_vmid=0x2222)
        e, x = await h.cycle(reply=hit_reply, context=ctx)
        h.check("M-RET2-04", e, x)
        e, x = await h.cycle(reply=hit_reply, context=ctx)
        h.check("M-RET2-04", e, x)
        await setup_single(h, key, 2, lane=lane, sent=sent, get_gpa=1, prefetch=1)
        e, x = await h.cycle(
            reply=reply_for(key ^ miss_delta, 2, level=level, s2_vmid=0x2222),
            context=ctx,
        )
        h.check("M-RET2-04", e, x)
        e, x = await h.cycle(
            reply=reply_for(key, 2, level=level, s2_vmid=0x2222),
            context=ctx,
        )
        h.check("M-RET2-04", e, x)

    await level_trial(1, 0x1FF, 0x200, lane=0, sent=True)
    await level_trial(2, 0x3FFFF, 0x40000, lane=1, sent=False)
    await level_trial(3, 0x7FFFFFF, 0x8000000, lane=0, sent=False)

    await setup_single(h, key, 2, lane=0, sent=False, get_gpa=1, prefetch=1)
    e, x = await h.cycle(
        reply=reply_for(key, 2, level=1, s2_vmid=0x2223), context=ctx
    )
    h.check("M-RET2-04", e, x)
    e, x = await h.cycle(
        reply=reply_for(key, 2, level=1, s2_vmid=0x2222), context=ctx
    )
    h.check("M-RET2-04", e, x)
    await h.close()


@pytest.mark.scenario("SC-RETURN-MODE3")
@pytest.mark.asyncio
async def test_scenario_return_mode3_min_level(uca_ptwfilter_entry_env, ut_check):
    """Mode 3 effective level is min(L1,L2)."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    key = 0x40001000

    async def pair_trial(l1, l2, hit_delta, miss_delta):
        await setup_single(h, key, 3, lane=0, sent=False, get_gpa=1, prefetch=1)
        hit_reply = reply_for(key ^ hit_delta, 3, level=l1, level2=l2)
        e, x = await h.cycle(reply=hit_reply)
        h.check("M-RET3-01", e, x)
        e, x = await h.cycle(reply=hit_reply)
        h.check("M-RET3-01", e, x)
        await setup_single(h, key, 3, lane=0, sent=True, get_gpa=1, prefetch=1)
        e, x = await h.cycle(
            reply=reply_for(key ^ miss_delta, 3, level=l1, level2=l2)
        )
        h.check("M-RET3-01", e, x)
        e, x = await h.cycle(reply=reply_for(key, 3, level=l1, level2=l2))
        h.check("M-RET3-01", e, x)

    await pair_trial(1, 2, 0x1FF, 0x200)
    await pair_trial(3, 1, 0x1FF, 0x200)
    await pair_trial(2, 3, 0x3FFFF, 0x40000)
    await pair_trial(3, 2, 0x3FFFF, 0x40000)
    await h.close()


@pytest.mark.scenario("SC-RETURN-MODE3")
@pytest.mark.asyncio
async def test_scenario_return_mode3_n_formula(uca_ptwfilter_entry_env, ut_check):
    """Mode 3 effective N uses both levels and cross terms."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    key = 0x40001000

    async def n_trial(l1, l2, n1, n2, relaxed, expected_hit_control):
        await setup_single(h, key, 3, lane=0, sent=False, get_gpa=1, prefetch=1)
        delta = 0xF if relaxed else 0x10
        e, x = await h.cycle(
            reply=reply_for(key ^ delta, 3, level=l1, level2=l2, n=n1, n2=n2)
        )
        h.check("M-RET3-02", e, x)
        if not expected_hit_control:
            assert e["io_hint_resp_valid"] == 0
        await setup_single(h, key, 3, lane=1, sent=True, get_gpa=1, prefetch=1)
        e, x = await h.cycle(
            reply=reply_for(key, 3, level=l1, level2=l2, n=n1, n2=n2)
        )
        h.check("M-RET3-02", e, x)

    await n_trial(0, 0, 1, 0, relaxed=False, expected_hit_control=False)
    await n_trial(0, 1, 0, 1, relaxed=False, expected_hit_control=False)
    await n_trial(0, 1, 1, 0, relaxed=True, expected_hit_control=True)
    await n_trial(1, 0, 0, 1, relaxed=True, expected_hit_control=True)
    await n_trial(0, 0, 1, 1, relaxed=True, expected_hit_control=True)
    await n_trial(1, 2, 0, 0, relaxed=False, expected_hit_control=True)
    await h.close()


@pytest.mark.scenario("SC-RETURN-MODE3")
@pytest.mark.asyncio
async def test_scenario_return_mode3_vmid(uca_ptwfilter_entry_env, ut_check):
    """Mode 3 requires VMID match; global bit does not exempt VMID."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    key = 0x40001000
    ctx = ContextSelection(satp_asid=0, vsatp_asid=0x5678, hgatp_vmid=0x1234)
    await setup_single(h, key, 3, lane=0, sent=True, get_gpa=1, prefetch=0)
    await probe_reply(
        h,
        "M-RET3-03",
        reply_for(
            key, 3, level=1, level2=1, vmid=0x1234, asid=0x5678, perm_g=0
        ),
        context=ctx,
    )
    await setup_single(h, key, 3, lane=1, sent=False, get_gpa=0, prefetch=1)
    e, x = await h.cycle(
        reply=reply_for(
            key, 3, level=1, level2=1, vmid=0x1235, asid=0x9999, perm_g=1
        ),
        context=ctx,
    )
    h.check("M-RET3-03", e, x)
    e, x = await h.cycle(
        reply=reply_for(
            key, 3, level=1, level2=1, vmid=0x1234, asid=0x9999, perm_g=1
        ),
        context=ctx,
    )
    h.check("M-RET3-03", e, x)
    await h.close()


@pytest.mark.scenario("SC-RETURN-MODE3")
@pytest.mark.asyncio
async def test_scenario_return_mode3_level0_n(uca_ptwfilter_entry_env, ut_check):
    """Mode 3 level0 relaxes to bit4 only when effective N is set; valididx ignored."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    key = 0x40001000
    await setup_single(h, key, 3, lane=0, sent=False, get_gpa=1, prefetch=0)
    await probe_reply(
        h,
        "M-RET3-04",
        reply_for(key ^ 0xF, 3, level=0, level2=0, n=1, n2=0, valididx=0),
    )
    await setup_single(h, key, 3, lane=1, sent=True, get_gpa=0, prefetch=1)
    e, x = await h.cycle(
        reply=reply_for(key ^ 0x10, 3, level=0, level2=0, n=1, n2=0)
    )
    h.check("M-RET3-04", e, x)
    e, x = await h.cycle(
        reply=reply_for(key, 3, level=0, level2=0, n=1, n2=0)
    )
    h.check("M-RET3-04", e, x)

    await setup_single(h, key, 3, lane=0, sent=False, get_gpa=1, prefetch=0)
    await probe_reply(
        h,
        "M-RET3-04",
        reply_for(key, 3, level=0, level2=0, n=0, n2=0, valididx=0),
    )
    await setup_single(h, key, 3, lane=1, sent=False, get_gpa=0, prefetch=1)
    e, x = await h.cycle(
        reply=reply_for(key ^ 1, 3, level=0, level2=0, n=0, n2=0)
    )
    h.check("M-RET3-04", e, x)
    e, x = await h.cycle(
        reply=reply_for(key, 3, level=0, level2=0, n=0, n2=0)
    )
    h.check("M-RET3-04", e, x)
    await h.close()


@pytest.mark.scenario("SC-RETURN-MODE3")
@pytest.mark.asyncio
async def test_scenario_return_mode3_levels(uca_ptwfilter_entry_env, ut_check):
    """Mode 3 level1/2/3 prefix and ASID/global matching."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    key = 0x40001000
    ctx = ContextSelection(satp_asid=0, vsatp_asid=0x5678, hgatp_vmid=0x1234)

    async def level_trial(level, hit_delta, miss_delta):
        await setup_single(h, key, 3, lane=0, sent=True, get_gpa=1, prefetch=1)
        hit_reply = reply_for(
            key ^ hit_delta, 3, level=level, level2=level, vmid=0x1234, asid=0x5678
        )
        e, x = await h.cycle(reply=hit_reply, context=ctx)
        h.check("M-RET3-05", e, x)
        e, x = await h.cycle(reply=hit_reply, context=ctx)
        h.check("M-RET3-05", e, x)
        await setup_single(h, key, 3, lane=1, sent=False, get_gpa=1, prefetch=1)
        e, x = await h.cycle(
            reply=reply_for(
                key ^ miss_delta,
                3,
                level=level,
                level2=level,
                vmid=0x1234,
                asid=0x5678,
            ),
            context=ctx,
        )
        h.check("M-RET3-05", e, x)
        e, x = await h.cycle(
            reply=reply_for(
                key, 3, level=level, level2=level, vmid=0x1234, asid=0x5678
            ),
            context=ctx,
        )
        h.check("M-RET3-05", e, x)

    await level_trial(1, 0x1FF, 0x200)
    await level_trial(2, 0x3FFFF, 0x40000)
    await level_trial(3, 0x7FFFFFF, 0x8000000)

    await setup_single(h, key, 3, lane=0, sent=False, get_gpa=1, prefetch=1)
    e, x = await h.cycle(
        reply=reply_for(
            key, 3, level=1, level2=1, vmid=0x1234, asid=0x9999, perm_g=0
        ),
        context=ctx,
    )
    h.check("M-RET3-05", e, x)
    e, x = await h.cycle(
        reply=reply_for(
            key, 3, level=1, level2=1, vmid=0x1234, asid=0x9999, perm_g=1
        ),
        context=ctx,
    )
    h.check("M-RET3-05", e, x)
    await h.close()


@pytest.mark.scenario("SC-RETURN-MULTIHIT-RELEASE")
@pytest.mark.asyncio
async def test_scenario_return_multihit_release_single(uca_ptwfilter_entry_env, ut_check):
    """Single hits return the matching slot id and attributes, including unsent slots."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    await h.reset()
    records = [
        ing(0, 0x1000, 0, 1, 0),
        ing(0, 0x1010, 0, 0, 1),
        ing(0, 0x1020, 0, 1, 0),
        ing(1, 0x2000, 0, 0, 0),
        ing(1, 0x2010, 0, 1, 0),
        ing(2, 0x3000, 0, 0, 1),
        ing(2, 0x3010, 0, 0, 1),
    ]
    for request in records:
        e, x = await h.cycle(ingress=(request,))
        h.check("M-RET-REL-01", e, x)

    reply_high = reply_for(0x3010, 0, level=0, n=1)
    e, x = await h.cycle(reply=reply_high)
    h.check("M-RET-REL-01", e, x)
    h.check("M-RET-REL-04", e, x)
    e, x = await h.cycle(reply=reply_high)
    h.check("M-RET-REL-01", e, x)
    h.check("M-RET-REL-04", e, x)

    reply_low = reply_for(0x1020, 0, level=0, n=1)
    e, x = await h.cycle(reply=reply_low)
    h.check("M-RET-REL-01", e, x)
    e, x = await h.cycle(reply=reply_low)
    h.check("M-RET-REL-01", e, x)
    await h.close()


@pytest.mark.scenario("SC-RETURN-MULTIHIT-RELEASE")
@pytest.mark.asyncio
async def test_scenario_return_multihit_release_multi(uca_ptwfilter_entry_env, ut_check):
    """Page-granular multi-hit releases all matches, keeps non-hits and reports replay_all."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    await h.reset()
    e, x = await h.cycle(ingress=(ing(0, 0x2000, 0, 0, 1),))
    h.check("M-RET-REL-03", e, x)
    e, x = await h.cycle(issue_ready=1)
    h.check("M-RET-REL-04", e, x)
    e, x = await h.cycle(ingress=(ing(1, 0x2010, 0, 1, 1),))
    h.check("M-RET-REL-03", e, x)
    e, x = await h.cycle(ingress=(ing(2, 0x8000, 0, 0, 0),))
    h.check("M-RET-REL-03", e, x)
    e, x = await h.cycle(ingress=(ing(3, 0x21F0, 0, 1, 0),))
    h.check("M-RET-REL-03", e, x)

    multi_reply = reply_for(0x2000, 0, level=1)
    e, x = await h.cycle(reply=multi_reply)
    h.check("M-RET-REL-02", e, x)
    h.check("M-RET-REL-03", e, x)
    h.check("M-RET-REL-04", e, x)
    e, x = await h.cycle(reply=multi_reply)
    h.check("M-RET-REL-02", e, x)

    e, x = await h.cycle(reply=reply_for(0x8000, 0, level=1))
    h.check("M-RET-REL-02", e, x)
    h.check("M-RET-REL-03", e, x)

    await h.reset()
    e, x = await h.cycle(ingress=(ing(1, 0x2010, 0, 1, 0),))
    h.check("M-RET-REL-03", e, x)
    e, x = await h.cycle(ingress=(ing(3, 0x21F0, 0, 0, 1),))
    h.check("M-RET-REL-03", e, x)
    e, x = await h.cycle(reply=reply_for(0x2000, 0, level=1))
    h.check("M-RET-REL-03", e, x)
    await h.close()


@pytest.mark.scenario("SC-RETURN-CONTEXT")
@pytest.mark.asyncio
async def test_scenario_return_context_switch(uca_ptwfilter_entry_env, ut_check):
    """Current-cycle CSR context switches the same Reply between hit and miss."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    ctx0_match = ContextSelection(satp_asid=0x1234, vsatp_asid=0, hgatp_vmid=0)
    ctx0_miss = ContextSelection(satp_asid=0x9999, vsatp_asid=0, hgatp_vmid=0)
    await setup_single(h, 0x1000, 0, lane=0, sent=True, get_gpa=1, prefetch=0)
    await probe_reply(
        h,
        "M-RET-CTX-01",
        reply_for(0x1000, 0, level=0, n=1, asid=0x1234),
        context=ctx0_match,
    )
    await setup_single(h, 0x1000, 0, lane=0, sent=False, get_gpa=1, prefetch=1)
    e, x = await h.cycle(
        reply=reply_for(0x1000, 0, level=0, n=1, asid=0x1234), context=ctx0_miss
    )
    h.check("M-RET-CTX-01", e, x)
    e, x = await h.cycle(
        reply=reply_for(0x1000, 0, level=0, n=1, asid=0x1234), context=ctx0_match
    )
    h.check("M-RET-CTX-01", e, x)

    ctx1_match = ContextSelection(satp_asid=0, vsatp_asid=0x5678, hgatp_vmid=0x1234)
    ctx1_miss = ContextSelection(satp_asid=0, vsatp_asid=0x9999, hgatp_vmid=0x1234)
    await setup_single(h, 0x2000, 1, lane=1, sent=False, get_gpa=0, prefetch=1)
    await probe_reply(
        h,
        "M-RET-CTX-01",
        reply_for(0x2000, 1, level=1, vmid=0x1234, asid=0x5678),
        context=ctx1_match,
    )
    await setup_single(h, 0x2000, 1, lane=1, sent=True, get_gpa=0, prefetch=0)
    e, x = await h.cycle(
        reply=reply_for(0x2000, 1, level=1, vmid=0x1234, asid=0x5678),
        context=ctx1_miss,
    )
    h.check("M-RET-CTX-01", e, x)
    e, x = await h.cycle(
        reply=reply_for(0x2000, 1, level=1, vmid=0x1234, asid=0x5678),
        context=ctx1_match,
    )
    h.check("M-RET-CTX-01", e, x)

    ctx2_match = ContextSelection(satp_asid=0, vsatp_asid=0, hgatp_vmid=0x2222)
    ctx2_miss = ContextSelection(satp_asid=0, vsatp_asid=0, hgatp_vmid=0x2223)
    await setup_single(h, 0x3000, 2, lane=0, sent=True, get_gpa=1, prefetch=0)
    await probe_reply(
        h,
        "M-RET-CTX-01",
        reply_for(0x3000, 2, level=1, s2_vmid=0x2222),
        context=ctx2_match,
    )
    await setup_single(h, 0x3000, 2, lane=0, sent=False, get_gpa=1, prefetch=0)
    e, x = await h.cycle(
        reply=reply_for(0x3000, 2, level=1, s2_vmid=0x2222), context=ctx2_miss
    )
    h.check("M-RET-CTX-01", e, x)
    e, x = await h.cycle(
        reply=reply_for(0x3000, 2, level=1, s2_vmid=0x2222), context=ctx2_match
    )
    h.check("M-RET-CTX-01", e, x)

    await setup_single(h, 0x4000, 3, lane=1, sent=False, get_gpa=0, prefetch=1)
    await probe_reply(
        h,
        "M-RET-CTX-01",
        reply_for(0x4000, 3, level=1, level2=1, vmid=0x1234, asid=0x5678),
        context=ctx1_match,
    )
    await setup_single(h, 0x4000, 3, lane=1, sent=True, get_gpa=0, prefetch=0)
    e, x = await h.cycle(
        reply=reply_for(0x4000, 3, level=1, level2=1, vmid=0x1235, asid=0x5678),
        context=ctx1_match,
    )
    h.check("M-RET-CTX-01", e, x)
    e, x = await h.cycle(
        reply=reply_for(0x4000, 3, level=1, level2=1, vmid=0x1234, asid=0x5678),
        context=ctx1_match,
    )
    h.check("M-RET-CTX-01", e, x)
    await h.close()


@pytest.mark.scenario("SC-RETURN-CONTEXT")
@pytest.mark.asyncio
async def test_scenario_return_context_vmid_zero_ext(uca_ptwfilter_entry_env, ut_check):
    """14-bit response VMID is zero-extended against 16-bit hgatp_vmid."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    ctx_3fff = ContextSelection(satp_asid=0, vsatp_asid=0, hgatp_vmid=0x3FFF)
    ctx_ffff = ContextSelection(satp_asid=0, vsatp_asid=0, hgatp_vmid=0xFFFF)
    ctx_7fff = ContextSelection(satp_asid=0, vsatp_asid=0, hgatp_vmid=0x7FFF)
    await setup_single(h, 0x2000, 1, lane=0, sent=True, get_gpa=1, prefetch=0)
    await probe_reply(
        h,
        "M-RET-CTX-02",
        reply_for(0x2000, 1, level=1, vmid=0x3FFF, asid=0),
        context=ctx_3fff,
    )
    await setup_single(h, 0x2000, 1, lane=1, sent=False, get_gpa=0, prefetch=1)
    e, x = await h.cycle(
        reply=reply_for(0x2000, 1, level=1, vmid=0x3FFF, asid=0), context=ctx_ffff
    )
    h.check("M-RET-CTX-02", e, x)
    e, x = await h.cycle(
        reply=reply_for(0x2000, 1, level=1, vmid=0x3FFF, asid=0), context=ctx_3fff
    )
    h.check("M-RET-CTX-02", e, x)

    await setup_single(h, 0x3000, 2, lane=0, sent=False, get_gpa=1, prefetch=1)
    await probe_reply(
        h,
        "M-RET-CTX-02",
        reply_for(0x3000, 2, level=1, s2_vmid=0x3FFF),
        context=ctx_3fff,
    )
    await setup_single(h, 0x3000, 2, lane=1, sent=True, get_gpa=0, prefetch=0)
    e, x = await h.cycle(
        reply=reply_for(0x3000, 2, level=1, s2_vmid=0x3FFF), context=ctx_7fff
    )
    h.check("M-RET-CTX-02", e, x)
    e, x = await h.cycle(
        reply=reply_for(0x3000, 2, level=1, s2_vmid=0x3FFF), context=ctx_3fff
    )
    h.check("M-RET-CTX-02", e, x)

    await setup_single(h, 0x4000, 3, lane=0, sent=True, get_gpa=1, prefetch=0)
    await probe_reply(
        h,
        "M-RET-CTX-02",
        reply_for(0x4000, 3, level=1, level2=1, vmid=0x3FFF, asid=0),
        context=ctx_3fff,
    )
    await setup_single(h, 0x4000, 3, lane=1, sent=False, get_gpa=0, prefetch=1)
    e, x = await h.cycle(
        reply=reply_for(0x4000, 3, level=1, level2=1, vmid=0x3FFF, asid=0),
        context=ctx_ffff,
    )
    h.check("M-RET-CTX-02", e, x)
    e, x = await h.cycle(
        reply=reply_for(0x4000, 3, level=1, level2=1, vmid=0x3FFF, asid=0),
        context=ctx_3fff,
    )
    h.check("M-RET-CTX-02", e, x)
    await h.close()


@pytest.mark.scenario("SC-RETURN-CONTEXT")
@pytest.mark.asyncio
async def test_scenario_return_context_candidate_only(uca_ptwfilter_entry_env, ut_check):
    """Valid response covering only a candidate suppresses allocation without backfill."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    await h.reset()
    key = 0x2000
    ctx_match = ContextSelection(satp_asid=0x1234, vsatp_asid=0, hgatp_vmid=0)
    ctx_miss = ContextSelection(satp_asid=0x9999, vsatp_asid=0, hgatp_vmid=0)
    reply = reply_for(key, 0, level=0, n=1, asid=0x1234)
    e, x = await h.cycle(
        ingress=(ing(0, key, 0, 1, 1),), reply=reply, context=ctx_match
    )
    h.check("M-RET-CTX-03", e, x)
    e, x = await h.cycle(ingress=(ing(0, key, 0, 0, 0, valid=0),), context=ctx_match)
    h.check("M-RET-CTX-03", e, x)
    e, x = await h.cycle(
        ingress=(ing(0, key, 0, 1, 1),), reply=reply, context=ctx_miss
    )
    h.check("M-RET-CTX-03", e, x)
    await h.close()


@pytest.mark.scenario("SC-RETURN-FLUSH-EDGE")
@pytest.mark.asyncio
async def test_scenario_return_flush_edge(uca_ptwfilter_entry_env, ut_check):
    """Flush edge still shows the pre-edge old Reply hit and Issue candidate, then clears all."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    await h.reset()
    key0 = 0x1000
    key1 = 0x1100
    new_key = 0x3000
    e, x = await h.cycle(ingress=(ing(0, key0, 0, 1, 0),))
    h.check("M-RET-FLUSH-01", e, x)
    e, x = await h.cycle(issue_ready=1)
    h.check("M-RET-FLUSH-01", e, x)
    e, x = await h.cycle(ingress=(ing(0, key1, 0, 0, 1),))
    h.check("M-RET-FLUSH-01", e, x)

    e, x = await h.cycle(
        flush=1,
        issue_ready=1,
        reply=reply_for(key0, 0, level=1),
    )
    h.check("M-RET-FLUSH-01", e, x, skip_tickets=True)

    e, x = await h.cycle(issue_ready=0)
    h.check("M-RET-FLUSH-01", e, x)
    e, x = await h.cycle(reply=reply_for(key0, 0, level=1))
    h.check("M-RET-FLUSH-01", e, x)
    e, x = await h.cycle(ingress=(ing(0, new_key, 1, 1, 1),))
    h.check("M-RET-FLUSH-01", e, x)
    e, x = await h.cycle(issue_ready=1)
    h.check("M-RET-FLUSH-01", e, x)
    await h.close()


@pytest.mark.scenario("SC-FAST-TIMING-SHIELD")
@pytest.mark.asyncio
async def test_scenario_fast_timing_shield_latency(uca_ptwfilter_entry_env, ut_check):
    """Continuous Early sampling gives each Notice from the immediately previous sample."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    await h.reset()
    key0 = 0x1000
    key1 = 0x2000
    e, x = await h.cycle(ingress=(ing(0, key0, 0, 0, 0),))
    h.check("M-FAST-TIME-01", e, x)
    e, x = await h.cycle(ingress=(ing(1, key1, 1, 0, 0),))
    h.check("M-FAST-TIME-01", e, x)

    e, x = await h.cycle(early=early_for(key0, 0))
    h.check("M-FAST-TIME-01", e, x)
    e, x = await h.cycle(early=early_for(key1, 1))
    h.check("M-FAST-TIME-01", e, x)
    e, x = await h.cycle(early=early_for(key0, 0, valid=0))
    h.check("M-FAST-TIME-01", e, x)
    e, x = await h.cycle(early=early_for(key0, 0))
    h.check("M-FAST-TIME-01", e, x)
    e, x = await h.cycle()
    h.check("M-FAST-TIME-01", e, x)
    e, x = await h.cycle()
    h.check("M-FAST-TIME-01", e, x)
    await h.close()


@pytest.mark.scenario("SC-FAST-TIMING-SHIELD")
@pytest.mark.asyncio
async def test_scenario_fast_timing_shield_flush_sample(uca_ptwfilter_entry_env, ut_check):
    """Flush on the sampling cycle prevents the next-cycle Notice."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    key = 0x1000
    await setup_single(h, key, 0, lane=0, sent=False, get_gpa=1, prefetch=0)
    e, x = await h.cycle(early=early_for(key, 0), flush=1)
    h.check("M-FAST-TIME-02", e, x, skip_tickets=True)
    e, x = await h.cycle()
    h.check("M-FAST-TIME-02", e, x)
    await setup_single(h, key, 0, lane=0, sent=False, get_gpa=1, prefetch=0)
    e, x = await h.cycle(early=early_for(key, 0))
    h.check("M-FAST-TIME-02", e, x)
    e, x = await h.cycle()
    h.check("M-FAST-TIME-02", e, x)
    await h.close()


@pytest.mark.scenario("SC-FAST-TIMING-SHIELD")
@pytest.mark.asyncio
async def test_scenario_fast_timing_shield_flush_output(uca_ptwfilter_entry_env, ut_check):
    """Flush on the output cycle combinationally masks Notice but not Issue/Reply."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    key = 0x1000
    await setup_single(h, key, 0, lane=0, sent=False, get_gpa=1, prefetch=0)
    e, x = await h.cycle(early=early_for(key, 0))
    h.check("M-FAST-TIME-03", e, x)
    e, x = await h.cycle(
        flush=1, reply=reply_for(key, 0, level=0, n=1), issue_ready=1
    )
    h.check("M-FAST-TIME-03", e, x, skip_tickets=True)
    e, x = await h.cycle()
    h.check("M-FAST-TIME-03", e, x)

    await setup_single(h, key, 0, lane=0, sent=False, get_gpa=1, prefetch=0)
    e, x = await h.cycle(early=early_for(key, 0))
    h.check("M-FAST-TIME-03", e, x)
    e, x = await h.cycle()
    h.check("M-FAST-TIME-03", e, x)
    await h.close()


@pytest.mark.scenario("SC-FAST-TIMING-SHIELD")
@pytest.mark.asyncio
async def test_scenario_fast_timing_shield_reset_between(uca_ptwfilter_entry_env, ut_check):
    """Asynchronous reset between sample and output clears fast history so Notice is invalid."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    key = 0x1000
    await setup_single(h, key, 0, lane=0, sent=False, get_gpa=1, prefetch=0)
    e, x = await h.cycle(early=early_for(key, 0))
    h.check("M-FAST-TIME-04", e, x)
    e, x = await h.cycle(reset=1)
    h.check("M-FAST-TIME-04", e, x, skip_tickets=True)
    e, x = await h.cycle()
    h.check("M-FAST-TIME-04", e, x)

    await setup_single(h, key, 0, lane=0, sent=False, get_gpa=1, prefetch=0)
    e, x = await h.cycle(early=early_for(key, 0))
    h.check("M-FAST-TIME-04", e, x)
    e, x = await h.cycle()
    h.check("M-FAST-TIME-04", e, x)
    await h.close()


@pytest.mark.scenario("SC-FAST-SAMPLING-EDGE")
@pytest.mark.asyncio
async def test_scenario_fast_sampling_edge_alloc(uca_ptwfilter_entry_env, ut_check):
    """Same-edge new allocation does not participate in the first fast comparison."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    await h.reset()
    key = 0x1000
    e, x = await h.cycle(ingress=(ing(0, key, 0, 1, 0),), early=early_for(key, 0))
    h.check("M-FAST-EDGE-01", e, x)
    e, x = await h.cycle()
    h.check("M-FAST-EDGE-01", e, x)
    e, x = await h.cycle(early=early_for(key, 0))
    h.check("M-FAST-EDGE-01", e, x)
    e, x = await h.cycle()
    h.check("M-FAST-EDGE-01", e, x)
    await h.close()


@pytest.mark.scenario("SC-FAST-SAMPLING-EDGE")
@pytest.mark.asyncio
async def test_scenario_fast_sampling_edge_release(uca_ptwfilter_entry_env, ut_check):
    """Same-edge normal release does not block the next-cycle Notice from the pre-edge record."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    key = 0x1000
    await setup_single(h, key, 0, lane=0, sent=False, get_gpa=1, prefetch=0)
    e, x = await h.cycle(
        early=early_for(key, 0), reply=reply_for(key, 0, level=0, n=1)
    )
    h.check("M-FAST-EDGE-02", e, x)
    e, x = await h.cycle()
    h.check("M-FAST-EDGE-02", e, x)
    e, x = await h.cycle(reply=reply_for(key, 0, level=0, n=1))
    h.check("M-FAST-EDGE-02", e, x)

    await setup_single(h, key, 0, lane=0, sent=True, get_gpa=1, prefetch=0)
    e, x = await h.cycle(
        early=early_for(key ^ 0x10, 0), reply=reply_for(key, 0, level=0, n=1)
    )
    h.check("M-FAST-EDGE-02", e, x)
    e, x = await h.cycle()
    h.check("M-FAST-EDGE-02", e, x)
    await h.close()


@pytest.mark.scenario("SC-FAST-SAMPLING-EDGE")
@pytest.mark.asyncio
async def test_scenario_fast_sampling_edge_notice_gating(uca_ptwfilter_entry_env, ut_check):
    """Notice id is consumed only when Notice valid; invalid Notice id is not compared."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    await h.reset()
    key0 = 0x1000
    key1 = 0x2000
    e, x = await h.cycle(ingress=(ing(0, key0, 0, 0, 0),))
    h.check("M-FAST-EDGE-03", e, x)
    e, x = await h.cycle(ingress=(ing(1, key1, 1, 0, 0),))
    h.check("M-FAST-EDGE-03", e, x)

    e, x = await h.cycle(early=early_for(key0, 0))
    h.check("M-FAST-EDGE-03", e, x)
    e, x = await h.cycle(early=early_for(key1, 1))
    h.check("M-FAST-EDGE-03", e, x)
    e, x = await h.cycle(early=early_for(key0, 0, valid=0))
    h.check("M-FAST-EDGE-03", e, x)
    e, x = await h.cycle(early=early_for(key1, 1))
    h.check("M-FAST-EDGE-03", e, x)
    e, x = await h.cycle()
    h.check("M-FAST-EDGE-03", e, x)
    await h.close()


@pytest.mark.scenario("SC-CLEAR-RESET")
@pytest.mark.asyncio
async def test_scenario_clear_reset(uca_ptwfilter_entry_env, ut_check):
    """Async reset clears occupancy, sent history, Result and Notice immediately."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    await h.reset()
    key0 = 0x1000
    key1 = 0x2000
    new_key = 0x3000
    e, x = await h.cycle(ingress=(ing(0, key0, 0, 1, 0),))
    h.check("M-CLEAR-RESET-01", e, x)
    e, x = await h.cycle(issue_ready=1)
    h.check("M-CLEAR-RESET-01", e, x)
    e, x = await h.cycle(ingress=(ing(0, key1, 0, 0, 1),))
    h.check("M-CLEAR-RESET-01", e, x)
    e, x = await h.cycle(early=early_for(key0, 0))
    h.check("M-CLEAR-RESET-02", e, x)

    e, x = await h.cycle(
        reset=1,
        issue_ready=1,
        reply=reply_for(key0, 0, level=0, n=1),
        early=early_for(key0, 0),
    )
    h.check("M-CLEAR-RESET-01", e, x, skip_tickets=True)
    h.check("M-CLEAR-RESET-02", e, x, skip_tickets=True)

    e, x = await h.cycle(ingress=(ing(0, new_key, 1, 1, 1),))
    h.check("M-CLEAR-RESET-01", e, x)
    h.check("M-CLEAR-RESET-02", e, x)
    e, x = await h.cycle(issue_ready=1)
    h.check("M-CLEAR-RESET-01", e, x)
    e, x = await h.cycle(issue_ready=0)
    h.check("M-CLEAR-RESET-01", e, x)
    e, x = await h.cycle(reply=reply_for(key0, 0, level=0, n=1))
    h.check("M-CLEAR-RESET-01", e, x)
    e, x = await h.cycle(reply=reply_for(key1, 0, level=0, n=1))
    h.check("M-CLEAR-RESET-01", e, x)
    await h.close()


@pytest.mark.scenario("SC-CLEAR-FLUSH")
@pytest.mark.asyncio
async def test_scenario_clear_flush(uca_ptwfilter_entry_env, ut_check):
    """Flush shows old Issue/Reply pre-edge, masks Notice, clears all occupancy after edge."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    await h.reset()
    key0 = 0x1000
    key1 = 0x1100
    e, x = await h.cycle(ingress=(ing(0, key0, 0, 1, 0),))
    h.check("M-CLEAR-FLUSH-01", e, x)
    e, x = await h.cycle(issue_ready=1)
    h.check("M-CLEAR-FLUSH-01", e, x)
    e, x = await h.cycle(ingress=(ing(0, key1, 0, 0, 1),))
    h.check("M-CLEAR-FLUSH-01", e, x)
    e, x = await h.cycle(early=early_for(key0, 0))
    h.check("M-CLEAR-FLUSH-03", e, x)

    e, x = await h.cycle(
        flush=1,
        issue_ready=1,
        reply=reply_for(key0, 0, level=1),
        ingress=(
            ing(0, 0x3000, 0, 1, 0),
            ing(1, 0x3100, 1, 0, 1),
            ing(2, 0x3200, 2, 1, 0),
            ing(3, 0x3300, 3, 0, 1),
        ),
    )
    h.check("M-CLEAR-FLUSH-02", e, x, skip_tickets=True)
    h.check("M-CLEAR-FLUSH-03", e, x, skip_tickets=True)

    e, x = await h.cycle(issue_ready=0)
    h.check("M-CLEAR-FLUSH-01", e, x)
    h.check("M-CLEAR-FLUSH-04", e, x)
    e, x = await h.cycle(reply=reply_for(key0, 0, level=1))
    h.check("M-CLEAR-FLUSH-04", e, x)
    e, x = await h.cycle(reply=reply_for(key1, 0, level=1))
    h.check("M-CLEAR-FLUSH-04", e, x)
    await h.close()


@pytest.mark.scenario("SC-CLEAR-FLUSH")
@pytest.mark.asyncio
async def test_scenario_clear_flush_sent_only(uca_ptwfilter_entry_env, ut_check):
    """Flush of fully sent occupancy clears all and never revives the old record."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    await setup_single(h, 0x1000, 0, lane=0, sent=True, get_gpa=1, prefetch=0)
    e, x = await h.cycle(flush=1, issue_ready=0)
    h.check("M-CLEAR-FLUSH-01", e, x, skip_tickets=True)
    assert x.issue.valid == 0
    e, x = await h.cycle(issue_ready=1)
    h.check("M-CLEAR-FLUSH-04", e, x)
    e, x = await h.cycle(reply=reply_for(0x1000, 0, level=0, n=1))
    h.check("M-CLEAR-FLUSH-04", e, x)
    await h.close()


@pytest.mark.scenario("SC-CLEAR-REUSE")
@pytest.mark.asyncio
async def test_scenario_clear_reuse_delayed_after_cancel(uca_ptwfilter_entry_env, ut_check):
    """A request after an idle post-clear cycle still reuses cleared slots."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    await h.reset()
    old_key = 0x1000
    new_key = 0x2000
    e, x = await h.cycle(ingress=(ing(0, old_key, 0, 1, 0),), issue_ready=0)
    h.check("M-CLEAR-REUSE-04", e, x)
    e, x = await h.cycle(flush=1, issue_ready=0, reply=reply_for(old_key, 0, level=1))
    h.check("M-CLEAR-REUSE-04", e, x, skip_tickets=True)
    e, x = await h.cycle(issue_ready=0)
    h.check("M-CLEAR-REUSE-01", e, x)
    e, x = await h.cycle(ingress=(ing(0, new_key, 1, 0, 1),), issue_ready=0)
    h.check("M-CLEAR-REUSE-01", e, x)
    e, x = await h.cycle(issue_ready=1)
    h.check("M-CLEAR-REUSE-02", e, x)
    e, x = await h.cycle(issue_ready=0)
    h.check("M-CLEAR-REUSE-02", e, x)
    e, x = await h.cycle(reply=reply_for(new_key, 1, level=0, n=1))
    h.check("M-CLEAR-REUSE-02", e, x)
    await h.close()


@pytest.mark.scenario("SC-CLEAR-REUSE")
@pytest.mark.asyncio
async def test_scenario_clear_reuse_after_flush(uca_ptwfilter_entry_env, ut_check):
    """First non-flush edge reuses cleared slots without old-record pollution."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    await h.reset()
    old_key0 = 0x1000
    old_key1 = 0x1100
    new_key = 0x2000
    e, x = await h.cycle(ingress=(ing(0, old_key0, 0, 1, 0),))
    h.check("M-CLEAR-REUSE-04", e, x)
    e, x = await h.cycle(issue_ready=1)
    h.check("M-CLEAR-REUSE-04", e, x)
    e, x = await h.cycle(ingress=(ing(0, old_key1, 0, 0, 1),))
    h.check("M-CLEAR-REUSE-04", e, x)

    e, x = await h.cycle(
        flush=1,
        issue_ready=1,
        reply=reply_for(old_key0, 0, level=1),
        ingress=(ing(0, new_key, 1, 1, 1),),
    )
    h.check("M-CLEAR-REUSE-04", e, x, skip_tickets=True)

    e, x = await h.cycle(ingress=(ing(0, new_key, 1, 1, 1),))
    h.check("M-CLEAR-REUSE-01", e, x)
    e, x = await h.cycle(issue_ready=1)
    h.check("M-CLEAR-REUSE-02", e, x)
    e, x = await h.cycle(issue_ready=0)
    h.check("M-CLEAR-REUSE-02", e, x)
    e, x = await h.cycle(early=early_for(new_key, 1))
    h.check("M-CLEAR-REUSE-02", e, x)
    e, x = await h.cycle()
    h.check("M-CLEAR-REUSE-02", e, x)
    e, x = await h.cycle(reply=reply_for(new_key, 1, level=0, n=1))
    h.check("M-CLEAR-REUSE-02", e, x)
    h.check("M-CLEAR-REUSE-04", e, x)
    e, x = await h.cycle(reply=reply_for(old_key0, 0, level=1))
    h.check("M-CLEAR-REUSE-04", e, x)
    e, x = await h.cycle(reply=reply_for(old_key1, 0, level=1))
    h.check("M-CLEAR-REUSE-04", e, x)
    await h.close()


@pytest.mark.scenario("SC-CLEAR-REUSE")
@pytest.mark.asyncio
async def test_scenario_clear_reuse_reset_priority_modes(uca_ptwfilter_entry_env, ut_check):
    """Reset takes priority over flush and both cancellations are mode independent."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    await h.reset()
    old_keys = [0x1000, 0x1100, 0x1200, 0x1300]
    for mode, key in enumerate(old_keys):
        e, x = await h.cycle(ingress=(ing(0, key, mode, mode & 1, (mode >> 1) & 1),))
        h.check("M-CLEAR-REUSE-03", e, x)
    e, x = await h.cycle(issue_ready=1)
    h.check("M-CLEAR-REUSE-03", e, x)
    e, x = await h.cycle(early=early_for(old_keys[0], 0))
    h.check("M-CLEAR-REUSE-03", e, x)

    e, x = await h.cycle(
        reset=1,
        flush=1,
        issue_ready=1,
        reply=reply_for(old_keys[0], 0, level=0, n=1),
        ingress=(ing(0, 0x4000, 3, 1, 0),),
    )
    h.check("M-CLEAR-REUSE-03", e, x, skip_tickets=True)

    new_key = 0x5000
    e, x = await h.cycle(ingress=(ing(0, new_key, 3, 0, 1),))
    h.check("M-CLEAR-REUSE-01", e, x)
    e, x = await h.cycle(issue_ready=1)
    h.check("M-CLEAR-REUSE-02", e, x)
    e, x = await h.cycle(issue_ready=0)
    h.check("M-CLEAR-REUSE-02", e, x)
    e, x = await h.cycle(reply=reply_for(new_key, 3, level=0, n=1))
    h.check("M-CLEAR-REUSE-02", e, x)
    e, x = await h.cycle(reply=reply_for(old_keys[1], 1, level=0, n=1))
    h.check("M-CLEAR-REUSE-03", e, x)
    await h.close()


@pytest.mark.scenario("SC-ALLOC-BASIC")
@pytest.mark.asyncio
async def test_scenario_alloc_basic_invalid_default(uca_ptwfilter_entry_env, ut_check):
    """Invalid ingress never allocates and default Ticket id is zero without match."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    await h.reset()
    bad_key = 0x1000
    good_key = 0x2000
    e, x = await h.cycle(ingress=(ing(0, bad_key, 0, 1, 1, valid=0),))
    h.check("M-ALLOC-BASIC-02", e, x)
    e, x = await h.cycle(ingress=(ing(0, good_key, 0, 0, 1),))
    h.check("M-ALLOC-BASIC-02", e, x)
    e, x = await h.cycle(issue_ready=1)
    h.check("M-ALLOC-BASIC-02", e, x)
    e, x = await h.cycle(reply=reply_for(bad_key, 0, level=0, n=1))
    h.check("M-ALLOC-BASIC-02", e, x)
    await h.close()


@pytest.mark.scenario("SC-ALLOC-BASIC")
@pytest.mark.asyncio
async def test_scenario_alloc_basic_consecutive(uca_ptwfilter_entry_env, ut_check):
    """Four lanes allocate concurrently on consecutive cycles and preserve attributes."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    await h.reset()
    first_keys = (0x1000, 0x2000, 0x3000, 0x4000)
    first_modes = (0, 1, 2, 3)
    e, x = await h.cycle(
        ingress=tuple(
            ing(lane, first_keys[lane], first_modes[lane], lane & 1, (lane >> 1) & 1)
            for lane in range(4)
        )
    )
    h.check("M-ALLOC-BASIC-01", e, x)

    second_keys = (0x1100, 0x2100, 0x3100, 0x4100)
    e, x = await h.cycle(
        ingress=tuple(
            ing(lane, second_keys[lane], first_modes[lane], 1 - (lane & 1), (lane >> 1) & 1)
            for lane in range(4)
        )
    )
    h.check("M-ALLOC-BASIC-03", e, x)

    e, x = await h.cycle(issue_ready=1)
    h.check("M-ALLOC-BASIC-03", e, x)
    e, x = await h.cycle(issue_ready=1)
    h.check("M-ALLOC-BASIC-03", e, x)
    e, x = await h.cycle(reply=reply_for(first_keys[0], 0, level=0, n=1))
    h.check("M-ALLOC-BASIC-01", e, x)
    await h.close()


@pytest.mark.scenario("SC-FAST-EXACT")
@pytest.mark.asyncio
async def test_scenario_fast_exact_hit_sent_unsent(uca_ptwfilter_entry_env, ut_check):
    """Exact Early matches sent and unsent occupied slots with one-cycle Notice id."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    await h.reset()
    key0 = 0x1000
    key1 = 0x2000
    e, x = await h.cycle(ingress=(ing(0, key0, 0, 1, 0),))
    h.check("M-FAST-EXACT-01", e, x)
    e, x = await h.cycle(issue_ready=1)
    h.check("M-FAST-EXACT-01", e, x)
    e, x = await h.cycle(ingress=(ing(1, key1, 1, 0, 1),))
    h.check("M-FAST-EXACT-01", e, x)

    e, x = await h.cycle(early=early_for(key0, 0))
    h.check("M-FAST-EXACT-01", e, x)
    e, x = await h.cycle()
    h.check("M-FAST-EXACT-01", e, x)
    e, x = await h.cycle(early=early_for(key1, 1))
    h.check("M-FAST-EXACT-01", e, x)
    e, x = await h.cycle()
    h.check("M-FAST-EXACT-01", e, x)

    e, x = await h.cycle(issue_ready=1)
    h.check("M-FAST-EXACT-01", e, x)
    e, x = await h.cycle(issue_ready=0)
    h.check("M-FAST-EXACT-01", e, x)
    e, x = await h.cycle(reply=reply_for(key0, 0, level=0, n=1))
    h.check("M-FAST-EXACT-01", e, x)
    await h.close()


@pytest.mark.scenario("SC-FAST-EXACT")
@pytest.mark.asyncio
async def test_scenario_fast_exact_addressing(uca_ptwfilter_entry_env, ut_check):
    """Mode 2 uses s2 tag; modes 0/1/3 use s1 tag plus addr_low; mismatches miss."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    await h.reset()
    keys = [0x1000, 0x2000, 0x3000, 0x4000]
    for mode, key in enumerate(keys):
        e, x = await h.cycle(ingress=(ing(0, key, mode, 0, 0),))
        h.check("M-FAST-EXACT-03", e, x)

    wrong_tag = 0x9000 >> 3
    trials = [
        (early_for(keys[0], 0, s2_tag=0x9000), 0),
        (early_for(keys[0], 0, s1_tag=wrong_tag, addr_low=0, s2_tag=keys[0]), None),
        (early_for(keys[1], 1, s2_tag=0x9000), 1),
        (early_for(keys[1], 1, s1_tag=wrong_tag, addr_low=0, s2_tag=keys[1]), None),
        (early_for(keys[2], 2, s1_tag=wrong_tag, addr_low=0), 2),
        (early_for(keys[2], 2, s2_tag=0x9000, s1_tag=keys[2] >> 3, addr_low=keys[2] & 7), None),
        (early_for(keys[3], 3, s2_tag=0x9000), 3),
        (early_for(keys[3], 3, s1_tag=wrong_tag, addr_low=0, s2_tag=keys[3]), None),
        (early_for(keys[0], 1), None),
        (early_for(keys[0] ^ 0x10, 0), None),
    ]
    for early, expected_id in trials:
        e, x = await h.cycle(early=early)
        h.check("M-FAST-EXACT-03", e, x)
        e, x = await h.cycle()
        h.check("M-FAST-EXACT-03", e, x)
        if expected_id is None:
            h.check("M-FAST-EXACT-02", e, x)
            assert e["io_fastHint_valid"] == 0
        else:
            assert e["io_fastHint_valid"] == 1 and e["io_fastHint_bits_id"] == expected_id
    await h.close()


@pytest.mark.scenario("SC-FAST-EXACT")
@pytest.mark.asyncio
async def test_scenario_fast_exact_no_side_effects(uca_ptwfilter_entry_env, ut_check):
    """Fast path never releases, marks sent or suppresses same-edge ingress."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    await h.reset()
    key0 = 0x1000
    new_key = 0x1100
    e, x = await h.cycle(ingress=(ing(0, key0, 0, 1, 0),))
    h.check("M-FAST-EXACT-04", e, x)
    e, x = await h.cycle(
        ingress=(ing(0, new_key, 0, 0, 1),), early=early_for(key0, 0)
    )
    h.check("M-FAST-EXACT-04", e, x)
    e, x = await h.cycle()
    h.check("M-FAST-EXACT-04", e, x)
    e, x = await h.cycle(issue_ready=1)
    h.check("M-FAST-EXACT-04", e, x)
    e, x = await h.cycle(issue_ready=0)
    h.check("M-FAST-EXACT-04", e, x)
    e, x = await h.cycle(reply=reply_for(key0, 0, level=0, n=1))
    h.check("M-FAST-EXACT-04", e, x)
    e, x = await h.cycle(reply=reply_for(new_key, 0, level=0, n=1))
    h.check("M-FAST-EXACT-04", e, x)
    await h.close()


@pytest.mark.scenario("SC-FAST-EXACT")
@pytest.mark.asyncio
async def test_scenario_fast_exact_invalid_early(uca_ptwfilter_entry_env, ut_check):
    """Invalid Early clears Notice qualification and never pushes an old hit."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    await h.reset()
    key0 = 0x1000
    key1 = 0x2000
    e, x = await h.cycle(ingress=(ing(0, key0, 0, 0, 0),))
    h.check("M-FAST-EXACT-05", e, x)
    e, x = await h.cycle(ingress=(ing(1, key1, 1, 0, 0),))
    h.check("M-FAST-EXACT-05", e, x)

    e, x = await h.cycle(early=early_for(key0, 0))
    h.check("M-FAST-EXACT-05", e, x)
    e, x = await h.cycle(early=early_for(key1, 1, valid=0))
    h.check("M-FAST-EXACT-05", e, x)
    e, x = await h.cycle()
    h.check("M-FAST-EXACT-05", e, x)
    e, x = await h.cycle(early=early_for(key1, 1, valid=0))
    h.check("M-FAST-EXACT-05", e, x)
    e, x = await h.cycle()
    h.check("M-FAST-EXACT-05", e, x)
    await h.close()


@pytest.mark.scenario("SC-RETURN-NOMATCH")
@pytest.mark.asyncio
async def test_scenario_return_nomatch_zero(uca_ptwfilter_entry_env, ut_check):
    """Zero-hit valid Reply reports invalid hint and does not release; leaked fields are gated."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    key = 0x1000
    await setup_single(h, key, 0, lane=0, sent=True, get_gpa=1, prefetch=1)
    e, x = await h.cycle(reply=reply_for(0x9000, 0, level=0, n=1))
    h.check("M-RET-NOM-01", e, x)
    h.check("M-RET-NOM-03", e, x)
    e, x = await h.cycle(reply=reply_for(key, 0, level=0, n=1))
    h.check("M-RET-NOM-01", e, x)
    h.check("M-RET-NOM-03", e, x)
    await h.close()


@pytest.mark.scenario("SC-RETURN-NOMATCH")
@pytest.mark.asyncio
async def test_scenario_return_nomatch_mode_mismatch(uca_ptwfilter_entry_env, ut_check):
    """Mode mismatch is zero-hit and never releases the stored record."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    key = 0x1000
    await setup_single(h, key, 0, lane=0, sent=False, get_gpa=1, prefetch=0)
    e, x = await h.cycle(reply=reply_for(key, 1, level=0, n=1))
    h.check("M-RET-NOM-02", e, x)
    e, x = await h.cycle(reply=reply_for(key, 0, level=0, n=1))
    h.check("M-RET-NOM-02", e, x)

    await setup_single(h, key, 1, lane=1, sent=True, get_gpa=0, prefetch=1)
    e, x = await h.cycle(reply=reply_for(key, 0, level=0, n=1))
    h.check("M-RET-NOM-02", e, x)
    e, x = await h.cycle(reply=reply_for(key, 1, level=0, n=1))
    h.check("M-RET-NOM-02", e, x)
    await h.close()


@pytest.mark.scenario("SC-RETURN-NOMATCH")
@pytest.mark.asyncio
async def test_scenario_return_nomatch_invalid_reply(uca_ptwfilter_entry_env, ut_check):
    """Invalid Reply neither releases nor produces a hint even with matching payload."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    key = 0x1000
    await setup_single(h, key, 0, lane=0, sent=True, get_gpa=1, prefetch=0)
    e, x = await h.cycle(reply=reply_for(key, 0, level=0, n=1, valid=0))
    h.check("M-RET-NOM-04", e, x)
    e, x = await h.cycle(reply=reply_for(key, 0, level=0, n=1, valid=1))
    h.check("M-RET-NOM-04", e, x)
    await h.close()


@pytest.mark.scenario("SC-SEND-BASIC")
@pytest.mark.asyncio
async def test_scenario_send_basic_issue(uca_ptwfilter_entry_env, ut_check):
    """Issue selects lowest pending slot, accepts one per edge and never re-issues sent items."""
    env = uca_ptwfilter_entry_env
    h = Harness(env.transactions, ut_check)
    await h.reset()
    key0 = 0x1000
    key1 = 0x1010
    key4 = 0x2000
    e, x = await h.cycle(issue_ready=1)
    h.check("M-SEND-BASIC-01", e, x)
    e, x = await h.cycle(ingress=(ing(0, key0, 0, 1, 0),), issue_ready=0)
    h.check("M-SEND-BASIC-01", e, x)
    e, x = await h.cycle(
        ingress=(ing(0, key1, 0, 0, 1), ing(1, key4, 1, 1, 0)), issue_ready=0
    )
    h.check("M-SEND-BASIC-02", e, x)
    e, x = await h.cycle(issue_ready=1)
    h.check("M-SEND-BASIC-02", e, x)
    h.check("M-SEND-BASIC-04", e, x)
    assert x.issue.accepted is True and len(x.handshake_acceptances) == 1
    e, x = await h.cycle(issue_ready=1)
    h.check("M-SEND-BASIC-02", e, x)
    h.check("M-SEND-BASIC-04", e, x)
    assert x.issue.accepted is True and len(x.handshake_acceptances) == 1
    e, x = await h.cycle(issue_ready=1)
    h.check("M-SEND-BASIC-02", e, x)
    h.check("M-SEND-BASIC-04", e, x)
    assert x.issue.accepted is True and len(x.handshake_acceptances) == 1
    e, x = await h.cycle(issue_ready=1)
    h.check("M-SEND-BASIC-01", e, x)
    h.check("M-SEND-BASIC-03", e, x)
    assert x.issue.accepted is False
    e, x = await h.cycle(reply=reply_for(key0, 0, level=0, n=1))
    h.check("M-SEND-BASIC-03", e, x)
    e, x = await h.cycle(reply=reply_for(key1, 0, level=0, n=1))
    h.check("M-SEND-BASIC-03", e, x)
    e, x = await h.cycle(reply=reply_for(key4, 1, level=0, n=1))
    h.check("M-SEND-BASIC-03", e, x)
    await h.close()
