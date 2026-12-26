"""Native coverage closure stimulus on the real TlbStorageWrapper_1 DUT.

These cases exercise legal port transactions that the scenario/random suites
left unexercised: filling every replacement way, querying each stored way on
all four read ports, toggling every documented write/context input field, and
exercising the remaining declared input-domain combinations.  Assertions only
use confirmed contract properties (CK-COLD empty miss, CK-SECTOR/CK-ID leaf
hit/PPN, CK-REPLACE last legal write queryable, CK-CLEAR post-sfence miss).
Unconfirmed R-01..R-05 behaviour is only driven as regression stimulus and is
never asserted as a pass/fail oracle.
"""

import pytest

from suites.memblock.mmu.testbenches.wrapper_dtlb_load.env.ucagent import READ_PORTS, WRITE_WIDTHS

ALL_ONES_WRITE = {
    name: (1 << width) - 1 for name, width in WRITE_WIDTHS.items()
}
LEAF_PPN_BASE = (1 << 33) - 1
LEAF_PPN_EXPECTED = (LEAF_PPN_BASE << 3) | 0x7


async def _write_spaced(env, entry):
    await env.write(entry)
    await env.step(reads=None)


def _leaf_distinct(index):
    entry = dict(ALL_ONES_WRITE)
    entry.update(
        s2xlate=0,
        s1_entry_tag=index,
        s1_entry_asid=3,
        s1_entry_level=0,
        s1_entry_n=0,
        s1_entry_v=1,
        fromHwPrefetch=0,
    )
    return entry


def _vpn_for(index):
    return (index << 3) | (index & 0x7)


@pytest.mark.api
@pytest.mark.scenario("S-COV-FILL-ALL-WAYS")
@pytest.mark.scenario("S-COV-LEAF-PPN")
@pytest.mark.asyncio
async def test_cov_fill_all_ways_and_query_each_port(uca_wrapper_dtlb_load_env, ut_check):
    """Fill every replacement way, then query all stored keys on all ports."""
    env = uca_wrapper_dtlb_load_env
    env.set_context(satp_asid=3)
    await env.reset()
    for index in range(96):
        await _write_spaced(env, _leaf_distinct(index))

    for port in range(READ_PORTS):
        for index in range(96):
            beat = await env.read(
                {port: {"vpn": _vpn_for(index), "s2xlate": 0, "fromHwPrefetch": 0}}
            )
            if index == 95:
                env.check_read(
                    "M-COV-LAST-WRITE",
                    beat,
                    port,
                    expected_hit=1,
                    expected_ppn0=LEAF_PPN_EXPECTED,
                )
            elif beat.hit(port):
                env.check_read(
                    "M-COV-LEAF-CONDITIONAL",
                    beat,
                    port,
                    expected_hit=1,
                    expected_ppn0=LEAF_PPN_EXPECTED,
                )
    await env.read({0: {"vpn": 0, "s2xlate": 0, "fromHwPrefetch": 0}})


@pytest.mark.api
@pytest.mark.asyncio
async def test_cov_toggle_all_entry_bits_and_context(uca_wrapper_dtlb_load_env, ut_check):
    """Toggle every entry register bit both directions across all ways."""
    env = uca_wrapper_dtlb_load_env
    env.set_context(satp_asid=3)
    await env.reset()
    all_ones = dict(ALL_ONES_WRITE)
    all_ones.update(s2xlate=3, s1_entry_level=3, s1_entry_n=1, s2_entry_level=3)
    for _ in range(96):
        await _write_spaced(env, all_ones)

    env.set_context(
        satp_asid=3,
        vsatp_asid=0,
        hgatp_vmid=0x3FFF,
        mbmc_BME=0,
        mbmc_CMODE=0,
        priv_fenceVirt=0,
        pfRefresh_enable=0,
    )
    all_ones_vpn = (1 << 38) - 1
    for port in range(READ_PORTS):
        await env.reset()
        for _ in range(96):
            await _write_spaced(env, all_ones)
        await env.read(
            {port: {"vpn": all_ones_vpn, "s2xlate": 3, "fromHwPrefetch": 0}}
        )
        await env.read(
            {port: {"vpn": 0, "s2xlate": 3, "fromHwPrefetch": 1}}
        )
        await env.read(
            {port: {"vpn": 0, "s2xlate": 3, "fromHwPrefetch": 1}}
        )

    env.set_context(
        satp_asid=0xFFFF,
        vsatp_asid=0xFFFF,
        hgatp_vmid=0xFFFF,
        mbmc_BME=1,
        mbmc_CMODE=1,
        priv_fenceVirt=1,
        pfRefresh_enable=1,
    )
    await env.step(reads=None, pf_clear=1)
    env.set_context(
        satp_asid=0,
        vsatp_asid=0,
        hgatp_vmid=0,
        mbmc_BME=0,
        mbmc_CMODE=0,
        priv_fenceVirt=0,
        pfRefresh_enable=0,
    )
    await env.step(reads=None, pf_clear=0)

    await env.reset()
    for _ in range(96):
        await _write_spaced(env, {})

    await env.reset()
    for index in range(96):
        entry = dict(ALL_ONES_WRITE)
        entry.update(
            s2xlate=index & 3,
            s2_entry_level=(index >> 2) % 4,
            s1_entry_level=(index >> 4) % 4,
            s1_pf=(index >> 2) & 1,
            s1_af=(index >> 3) & 1,
            s2_gpf=(index >> 4) & 1,
            s2_gaf=(index >> 5) & 1,
            s1_entry_v=(index >> 6) & 1,
        )
        await _write_spaced(env, entry)
    for _ in range(96):
        await _write_spaced(env, {})


@pytest.mark.api
@pytest.mark.scenario("S-COV-EMPTY-DOMAIN")
@pytest.mark.asyncio
async def test_cov_empty_table_input_domain_toggle(uca_wrapper_dtlb_load_env, ut_check):
    """Toggle read-port VPN/s2xlate/prefetch and context inputs on empty table."""
    env = uca_wrapper_dtlb_load_env
    env.set_context(satp_asid=3)
    await env.reset()
    vpn_ones = (1 << 38) - 1
    for port in range(READ_PORTS):
        for vpn, s2xlate, prefetch in (
            (0, 0, 0),
            (vpn_ones, 3, 1),
            (0, 1, 0),
            (vpn_ones, 2, 0),
            (0, 0, 0),
        ):
            beat = await env.read(
                {
                    port: {
                        "vpn": vpn,
                        "s2xlate": s2xlate,
                        "fromHwPrefetch": prefetch,
                    }
                }
            )
            env.check_read(
                "M-COV-EMPTY-DOMAIN", beat, port, expected_hit=0
            )

    env.set_context(
        satp_asid=0xFFFF,
        vsatp_asid=0xFFFF,
        hgatp_vmid=0xFFFF,
        mbmc_BME=1,
        mbmc_CMODE=1,
        priv_fenceVirt=1,
        pfRefresh_enable=1,
    )
    await env.step(reads=None, pf_clear=1)
    env.set_context(
        satp_asid=0,
        vsatp_asid=0,
        hgatp_vmid=0,
        mbmc_BME=0,
        mbmc_CMODE=0,
        priv_fenceVirt=0,
        pfRefresh_enable=0,
    )
    await env.step(reads=None, pf_clear=0)

    await env.sfence(addr=(1 << 50) - 1, id=0xFFFF)
    await env.sfence(addr=0, id=0)
    await env.step(
        sfence={
            "valid": 0,
            "rs1": 0,
            "rs2": 0,
            "addr": 0,
            "id": 0,
            "hv": 1,
            "hg": 1,
        }
    )
    await env.step(
        sfence={
            "valid": 0,
            "rs1": 0,
            "rs2": 0,
            "addr": 0,
            "id": 0,
            "hv": 0,
            "hg": 0,
        }
    )


@pytest.mark.api
@pytest.mark.scenario("S-COV-RESET-EMPTY")
@pytest.mark.asyncio
async def test_cov_variant_regression_stimulus(uca_wrapper_dtlb_load_env, ut_check):
    """Drive declared sfence/prefetch/multihit variants as regression stimulus.

    R-01..R-05 semantics are unconfirmed, so this case never treats variant
    outputs as a correctness oracle; it only settles the transaction
    obligations and verifies reset restores the confirmed empty-table miss.
    """
    env = uca_wrapper_dtlb_load_env
    env.set_context(satp_asid=3)
    await env.reset()
    for index in range(4):
        await _write_spaced(env, _leaf_distinct(index))
    await env.read({0: {"vpn": _vpn_for(0), "s2xlate": 0, "fromHwPrefetch": 1}})

    await env.sfence(rs1=0, rs2=1, addr=0x123456, id=0x1234)
    await env.sfence(rs1=1, rs2=0, addr=0x123456, id=0x1234)
    await env.sfence(rs1=1, rs2=1, hv=1, hg=0, addr=0x123456, id=0x1234)
    await env.sfence(rs1=1, rs2=1, hv=0, hg=1, addr=0x123456, id=0x1234)
    env.set_context(priv_fenceVirt=1, mbmc_BME=1, mbmc_CMODE=0)
    await env.sfence(rs1=0, rs2=1, addr=0x123456, id=0x1234)
    await env.sfence(rs1=1, rs2=0, addr=0x123456, id=0x1234)
    await env.sfence(rs1=1, rs2=1, hv=1, hg=0, addr=0x123456, id=0x1234)
    await env.sfence(rs1=1, rs2=1, hv=0, hg=1, addr=0x123456, id=0x1234)
    env.set_context(priv_fenceVirt=0, mbmc_BME=1, mbmc_CMODE=1)
    await env.sfence(rs1=0, rs2=1, addr=0x123456, id=0x1234)
    env.set_context(mbmc_BME=0, mbmc_CMODE=0, pfRefresh_enable=1)
    await env.step(reads=None, pf_clear=1)
    await env.step(reads=None, pf_clear=0)
    env.set_context(pfRefresh_enable=0)

    await env.reset()
    await env.write(_leaf_distinct(0))
    await env.write(_leaf_distinct(0))
    await env.step(reads=None)
    await env.read({0: {"vpn": _vpn_for(0), "s2xlate": 0, "fromHwPrefetch": 0}})
    await env.read({0: {"vpn": _vpn_for(0), "s2xlate": 0, "fromHwPrefetch": 1}})

    await env.reset()
    beat = await env.read({0: {"vpn": 0x12342, "s2xlate": 0, "fromHwPrefetch": 0}})
    env.check_read("M-COV-RESET-EMPTY", beat, 0, expected_hit=0)
