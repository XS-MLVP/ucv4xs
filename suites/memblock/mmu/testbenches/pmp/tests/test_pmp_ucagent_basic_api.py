"""Basic PMP transaction API tests on the real DUT.

Each case offers one legal CSR write, waits for its rising-edge acceptance and
its commit-edge response, compares the complete observable table against an
independent expectation derived from PMP/component_spec.md, and settles the
transaction ledger with a bounded finish.
"""

import pytest

from suites.memblock.mmu.testbenches.pmp.env.ucagent import PMPResponse, PMPWrite

PMP_FIELDS = ("cfg_l", "cfg_a", "cfg_x", "cfg_w", "cfg_r", "addr", "mask")
PMA_FIELDS = (
    "cfg_c",
    "cfg_atomic",
    "cfg_a",
    "cfg_x",
    "cfg_w",
    "cfg_r",
    "addr",
    "mask",
)
ADDR_MASK = (1 << 46) - 1
ADDR_LOW45_MASK = (1 << 45) - 1
MASK48_ALL_ONES = (1 << 48) - 1

BASIC_CONFIG_DATA = 0x191F12150B0E0104
BASIC_ADDRESS_DATA = (0x2A5A5 << 46) | 0x2123456789AB


def _pma_config_fields(byte):
    return {
        "cfg_c": (byte >> 6) & 1,
        "cfg_atomic": (byte >> 5) & 1,
        "cfg_a": (byte >> 3) & 3,
        "cfg_x": (byte >> 2) & 1,
        "cfg_w": (byte >> 1) & 1,
        "cfg_r": byte & 1,
    }


def spec_default_table():
    """Fixed reset default table from PMP/component_spec.md P-RESET/Appendix B."""
    table = {}
    for index in range(32):
        for field in PMP_FIELDS:
            table[f"pmp_{index}_{field}"] = 0
        for field in PMA_FIELDS:
            table[f"pma_{index}_{field}"] = 0

    pma_cfg_words = (0, 0, 0x0B0B0F0B00000000, 0x186F0B080B0B0F0B)
    pma_addr = [0] * 20 + [
        0x4000000,
        0x8000000,
        0xC004000,
        0xC014000,
        0xE008000,
        0xE008400,
        0xE400000,
        0xE400800,
        0xE800000,
        0x20000000,
        0x20000000000,
        0x1FFFFFFFFFFF,
    ]
    for index in range(32):
        group, byte_pos = divmod(index, 8)
        byte = (pma_cfg_words[group] >> (8 * byte_pos)) & 0xFF
        for field, value in _pma_config_fields(byte).items():
            table[f"pma_{index}_{field}"] = value
        table[f"pma_{index}_addr"] = pma_addr[index]
        table[f"pma_{index}_mask"] = (
            0xFFF if index < 31 else MASK48_ALL_ONES
        )
    return table


def calc_mask(addr, mode):
    """Spec mask formula: t={addr[44:0],A[0]} OR 46'h3FF."""
    t = (((addr & ADDR_LOW45_MASK) << 1) | (mode & 1) | 0x3FF) & ADDR_MASK
    upper = t & (~((t + 1) & ADDR_MASK) & ADDR_MASK)
    return (upper << 2) | 0b11


def apply_pmp_config_write(table, group, data):
    updated = dict(table)
    for byte_pos in range(8):
        index = 8 * group + byte_pos
        data_byte = (data >> (8 * byte_pos)) & 0xFF
        if updated[f"pmp_{index}_cfg_l"] == 1:
            continue
        mode_in = (data_byte >> 3) & 3
        mode = 3 if mode_in in (2, 3) else mode_in
        r = data_byte & 1
        w = ((data_byte >> 1) & 1) & r
        updated[f"pmp_{index}_cfg_l"] = (data_byte >> 7) & 1
        updated[f"pmp_{index}_cfg_a"] = mode
        updated[f"pmp_{index}_cfg_x"] = (data_byte >> 2) & 1
        updated[f"pmp_{index}_cfg_w"] = w
        updated[f"pmp_{index}_cfg_r"] = r
        if mode & 2:
            updated[f"pmp_{index}_mask"] = calc_mask(
                updated[f"pmp_{index}_addr"], mode
            )
    return updated


def apply_pmp_address_write(table, index, data):
    updated = dict(table)
    if updated[f"pmp_{index}_cfg_l"] == 1:
        return updated
    if index < 31:
        nxt = index + 1
        if (
            updated[f"pmp_{nxt}_cfg_l"] == 1
            and updated[f"pmp_{nxt}_cfg_a"] == 1
        ):
            return updated
    addr = data & ADDR_MASK
    mode = updated[f"pmp_{index}_cfg_a"]
    updated[f"pmp_{index}_addr"] = addr
    updated[f"pmp_{index}_mask"] = calc_mask(addr, mode)
    return updated


@pytest.mark.api
@pytest.mark.scenario("S-CFG-BYTES")
async def test_basic_api_pmp_config_group_write(uca_pmp_env):
    env = uca_pmp_env
    await env.reset_values(cycles=2)
    expected = apply_pmp_config_write(
        spec_default_table(), group=0, data=BASIC_CONFIG_DATA
    )
    request = PMPWrite(addr=0x3A0, data=BASIC_CONFIG_DATA)
    handle = env.offer_request(request)
    assert not handle.is_accepted()

    accepted = await handle.wait_accepted()
    assert accepted.request == request
    assert (accepted.addr, accepted.data) == (0x3A0, BASIC_CONFIG_DATA)
    assert env.accepted_count == 1

    response = await handle.wait_response()
    assert isinstance(response, PMPResponse)
    assert response.request == request
    assert response.width_differences() == {}
    for marker in (
        "M-CFG-MAP-J",
        "M-CFG-MODE",
        "M-CFG-WR",
        "M-CFG-ISOLATION",
    ):
        env.check_response(response, expected, marker=marker)

    status = await env.finish(timeout_cycles=16, observe_cycles=2)
    assert status.checked == 1


@pytest.mark.api
@pytest.mark.scenario("S-ADDR-LOCK")
async def test_basic_api_pmp_address_write(uca_pmp_env):
    env = uca_pmp_env
    await env.reset_values(cycles=2)
    expected = apply_pmp_address_write(
        spec_default_table(), index=0, data=BASIC_ADDRESS_DATA
    )
    handle = env.offer_fields({"addr": 0x3B0, "data": BASIC_ADDRESS_DATA})
    accepted = await handle.wait_accepted()
    assert accepted.request == PMPWrite(
        addr=0x3B0, data=BASIC_ADDRESS_DATA
    )
    assert (accepted.addr, accepted.data) == (0x3B0, BASIC_ADDRESS_DATA)
    assert env.accepted_count == 1

    response = await handle.wait_response()
    assert isinstance(response, PMPResponse)
    assert response.width_differences() == {}
    env.check_response(response, expected, marker="M-ADDR-HIGHBITS")
    env.check_response(response, expected, marker="M-ADDR-A00")

    status = await env.finish(timeout_cycles=16, observe_cycles=2)
    assert status.checked == 1
