from itertools import product

from suites.memblock.mmu.testbenches.shared.env.execution import execution
from suites.memblock.mmu.testbenches.tlbfa.model import ALL_STAGE, NO_S2, ONLY_S1, ONLY_S2
from suites.memblock.mmu.testbenches.tlbfa.tests.common import lookup_vpn, make_refill
from suites.memblock.mmu.testbenches.tlbfa.transactions import FaultRefresh


async def test_refresh_gate_and_fault_type(tlbfa_env):
    env = tlbfa_env
    async with execution(env):
        for stage, enabled, redirect in product((NO_S2, ONLY_S1, ONLY_S2, ALL_STAGE), (False, True), (False, True)):
            await env.reset()
            guest = stage in (ONLY_S2, ALL_STAGE)
            fault = make_refill(stage, 0, 0x800, 0x123, s1_pf=int(not guest), s2_gpf=int(guest))
            await env.refill(fault, 0)
            await env.refill(make_refill(NO_S2, 0, 0xA00, 0x234, s1_af=1), 1)
            await env.refill(make_refill(NO_S2, 0, 0xC00, 0x345), 47)
            vpn = lookup_vpn(stage, 0x800)
            assert (await env.lookup(vpn, stage)).hit
            await env.refresh_faults(FaultRefresh(enabled, redirect))
            assert (await env.lookup(vpn, stage)).hit == int(not (enabled and redirect))
            assert (await env.lookup(lookup_vpn(NO_S2, 0xA00), NO_S2)).perm["af"]
            assert (await env.lookup(lookup_vpn(NO_S2, 0xC00), NO_S2)).hit
            env.coverage.sample_refresh(stage, enabled, redirect)
        env.coverage.refresh.assert_coverage(100)


async def test_demand_rejects_and_removes_prefetched_fault(tlbfa_env):
    env = tlbfa_env
    async with execution(env):
        await env.reset()
        vpn = lookup_vpn(NO_S2, 0x200)
        await env.refill(make_refill(NO_S2, 0, 0x200, 0x123, s1_pf=1), 3, prefetched=True)
        assert not (await env.lookup(vpn, NO_S2, "reject prefetch")).hit
        assert not (await env.lookup(vpn, NO_S2)).hit
        await env.refill(make_refill(NO_S2, 0, 0x200, 0x456), 3, prefetched=True)
        assert (await env.lookup(vpn, NO_S2)).hit
