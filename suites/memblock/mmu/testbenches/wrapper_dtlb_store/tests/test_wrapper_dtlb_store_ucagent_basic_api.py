"""Basic real-DUT transaction API test for TlbStorageWrapper_2.

The test walks one accepted write and the following read request through the
clocked environment API, compares the fixed next-cycle response against the
independent specification oracle, runs the signed negative controls from
CK-SECTOR, and confirms that no read obligation is left outstanding.
"""

import pytest

SECTOR_S1 = {
    "tag": 0x2468,
    "asid": 3,
    "vmid": 0,
    "v": 1,
    "level": 0,
    "perm_r": 1,
    "perm_a": 1,
    "ppn": 0x34560 >> 3,
    "valididx": 1 << 2,
    "ppn_low": {2: 5},
}


def _perm_vra(snapshot):
    return {
        "v": snapshot.perm_0["v"],
        "r": snapshot.perm_0["r"],
        "a": snapshot.perm_0["a"],
    }


@pytest.mark.api
@pytest.mark.scenario("S-SECTOR-BASIC")
async def test_basic_sector_transaction(uca_wrapper_dtlb_store_env):
    """Write one 4KiB sector entry, query hit and misses, and finish cleanly."""
    env = uca_wrapper_dtlb_store_env
    env.configure_csr(satp_asid=3, hgatp_vmid=0)
    await env.write(s1=SECTOR_S1)
    await env.idle(1)

    expected = env.predict(vpn=0x12342)
    response = await env.read(0, vpn=0x12342)
    env.check("M-SECTOR-HIT-R0", expected=expected["hit"], actual=response.hit)
    env.check(
        "M-SECTOR-PPN-R0",
        expected=expected["ppn_0"],
        actual=response.ppn_0,
    )
    env.check(
        "M-SECTOR-PERM-R0",
        expected={
            "v": expected["perm_0"]["v"],
            "r": expected["perm_0"]["r"],
            "a": expected["perm_0"]["a"],
        },
        actual=_perm_vra(response),
    )
    env.coverage.sample_sector(
        read_port="r0",
        subpage_index=2,
        request_class="valid_subpage",
        hit=response.hit,
        concurrency="single_port",
        ppn_low=response.ppn_0 & 0x7,
        perm_vra=(
            "vra_all_set"
            if _perm_vra(response) == {"v": 1, "r": 1, "a": 1}
            else "other"
        ),
    )

    miss_subpage = await env.read(0, vpn=0x12343)
    env.check(
        "M-SECTOR-SUBPAGE3-MISS",
        expected=0,
        actual=miss_subpage.hit,
    )
    env.coverage.sample_sector(
        read_port="r0",
        subpage_index=3,
        request_class="invalid_subpage",
        hit=miss_subpage.hit,
        concurrency="single_port",
    )

    miss_tag = await env.read(0, vpn=0x1234A)
    env.check("M-SECTOR-TAG-MISS", expected=0, actual=miss_tag.hit)
    env.coverage.sample_sector(
        read_port="r0",
        subpage_index=2,
        request_class="tag_mismatch",
        hit=miss_tag.hit,
        concurrency="single_port",
    )

    assert env.outstanding == 0
    await env.finish()
