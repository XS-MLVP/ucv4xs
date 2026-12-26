"""Directed real-DUT coverage tests for address/set high bits and 3-port conflict."""

import pytest


def addr_for(bank, set_index):
    return ((set_index & 0x3F) << 6) | ((bank & 0x1F) << 1)


def bank_map(values, default=0):
    return {bank: values.get(bank, default) for bank in range(32)}


def model_set(addr):
    hi = 0
    for bit in range(12, 48, 2):
        hi ^= (addr >> bit) & 0x3
    low = (addr >> 6) & 0x3F
    return ((hi & 0x3) << 6) | low


async def write_all(
    uca_banked_data_array_env,
    *,
    wmask,
    data,
    dup_valid=None,
    dup_way_en=None,
    dup_addr=None,
):
    dup_valid = (
        {bank: 1 for bank in range(32)} if dup_valid is None else dup_valid
    )
    dup_way_en = (
        {bank: 0x1 for bank in range(32)}
        if dup_way_en is None
        else dup_way_en
    )
    dup_addr = (
        {bank: 0 for bank in range(32)} if dup_addr is None else dup_addr
    )
    return await uca_banked_data_array_env.write(
        wmask=wmask,
        data=bank_map(data),
        dup_valid=bank_map(dup_valid),
        dup_way_en=bank_map(dup_way_en),
        dup_addr=bank_map(dup_addr),
    )


@pytest.mark.scenario("SC-LINE-RD")
@pytest.mark.asyncio
async def test_address_high_bits_line(uca_banked_data_array_env, ut_check):
    await uca_banked_data_array_env.reset()
    patterns = [
        0x000000000000,
        0xFFFFFFFFFFFF,
        (0x3F << 6) | (3 << 12),
        0x000000000000,
    ]
    model = {}

    for index, pattern in enumerate(patterns):
        data = {
            bank: (0x5100 + (index << 8) + bank) & 0xFFFF
            for bank in range(32)
        }
        await write_all(
            uca_banked_data_array_env,
            wmask=0xFFFFFFFF,
            data=data,
            dup_valid={bank: 1 for bank in range(32)},
            dup_way_en={bank: 0x1 for bank in range(32)},
            dup_addr={bank: pattern for bank in range(32)},
        )
        set_index = model_set(pattern)
        for bank in range(32):
            model[(bank, 0, set_index)] = data[bank]

        line = await uca_banked_data_array_env.readline(
            addr=pattern,
            way=0,
            rmask=0xFFFFFFFF,
            can_go=1,
            stall=0,
            can_resp=1,
        )
        ut_check(
            "M-LINE-RD-RMASK-FULL",
            expected=tuple(model[(bank, 0, set_index)] for bank in range(32)),
            actual=line["resp"],
        )


@pytest.mark.scenario("SC-RD-MAP")
@pytest.mark.asyncio
async def test_address_high_bits_read(uca_banked_data_array_env, ut_check):
    await uca_banked_data_array_env.reset()
    patterns = [
        0x000000000000,
        0xFFFFFFFFFFFF,
        (0x3F << 6) | (3 << 12),
        0x000000000000,
    ]
    model = {}

    for index, pattern in enumerate(patterns):
        data = {
            bank: (0x5100 + (index << 8) + bank) & 0xFFFF
            for bank in range(32)
        }
        await write_all(
            uca_banked_data_array_env,
            wmask=0xFFFFFFFF,
            data=data,
            dup_valid={bank: 1 for bank in range(32)},
            dup_way_en={bank: 0x1 for bank in range(32)},
            dup_addr={bank: pattern for bank in range(32)},
        )
        set_index = model_set(pattern)
        for bank in range(32):
            model[(bank, 0, set_index)] = data[bank]

        for port in range(3):
            bank = (pattern >> 1) & 0x1F
            base = bank & ~7
            result = await uca_banked_data_array_env.read(
                port=port,
                addr=pattern,
                addr_dup=pattern,
                way=0,
                bank_mask=0xFF << base,
            )
            ut_check(
                "M-RD-MAP-BOUNDARY",
                expected=tuple(
                    model[(base + slot, 0, set_index)] for slot in range(8)
                ),
                actual=tuple(result["actual"]),
            )


@pytest.mark.scenario("SC-RR-AGE")
@pytest.mark.asyncio
async def test_three_port_conflict_coverage(uca_banked_data_array_env, ut_check):
    await uca_banked_data_array_env.reset()
    for set_index in range(3):
        data = {
            bank: (0x6200 + (set_index << 8) + bank) & 0xFFFF
            for bank in range(32)
        }
        await write_all(
            uca_banked_data_array_env,
            wmask=0xFFFFFFFF,
            data=data,
            dup_valid={bank: 1 for bank in range(32)},
            dup_way_en={bank: 0x1 for bank in range(32)},
            dup_addr={
                bank: addr_for(bank, set_index) for bank in range(32)
            },
        )

    for lq_values in (
        (1, 2, 3),
        (1, 3, 2),
        (0x7F, 0x7F, 0x7F),
        (0x55, 0x55, 0x55),
        (0, 0, 0),
    ):
        results = await uca_banked_data_array_env.read_ports(
            [
                {
                    "port": port,
                    "addr": addr_for(0, port),
                    "addr_dup": addr_for(0, port),
                    "way": 0,
                    "bank_mask": 0x0F,
                    "lq_idx_flag": lq_values[port] & 1,
                    "lq_idx_value": lq_values[port] & 0x7F,
                }
                for port in range(3)
            ]
        )
        ut_check(
            "M-RR-AGE-READY",
            expected=(1, 1, 1),
            actual=tuple(results[port]["ready"] for port in range(3)),
        )


@pytest.mark.scenario("SC-LINE-RD")
@pytest.mark.asyncio
async def test_output_data_patterns_line(uca_banked_data_array_env, ut_check):
    await uca_banked_data_array_env.reset()
    patterns = (0x0000, 0xFFFF, 0xAAAA, 0x5555, 0x0000)

    for pattern in patterns:
        data = {bank: pattern for bank in range(32)}
        await write_all(
            uca_banked_data_array_env,
            wmask=0xFFFFFFFF,
            data=data,
            dup_valid={bank: 1 for bank in range(32)},
            dup_way_en={bank: 0x1 for bank in range(32)},
            dup_addr={
                bank: addr_for(bank, 0) for bank in range(32)
            },
        )
        line = await uca_banked_data_array_env.readline(
            addr=addr_for(0, 0),
            way=0,
            rmask=0xFFFFFFFF,
            can_go=1,
            stall=0,
            can_resp=1,
        )
        ut_check(
            "M-LINE-RD-RMASK-FULL",
            expected=tuple(pattern for _ in range(32)),
            actual=line["resp"],
        )


@pytest.mark.scenario("SC-RD-MAP")
@pytest.mark.asyncio
async def test_output_data_patterns_read(uca_banked_data_array_env, ut_check):
    await uca_banked_data_array_env.reset()
    patterns = (0x0000, 0xFFFF, 0xAAAA, 0x5555, 0x0000)

    for way in range(4):
        for pattern in patterns:
            data = {bank: pattern for bank in range(32)}
            await write_all(
                uca_banked_data_array_env,
                wmask=0xFFFFFFFF,
                data=data,
                dup_valid={bank: 1 for bank in range(32)},
                dup_way_en={bank: 1 << way for bank in range(32)},
                dup_addr={
                    bank: addr_for(bank, 0) for bank in range(32)
                },
            )

            for port in range(3):
                for base in (0, 8, 16, 24):
                    result = await uca_banked_data_array_env.read(
                        port=port,
                        addr=addr_for(base, 0),
                        addr_dup=addr_for(base, 0),
                        way=way,
                        bank_mask=0xFF << base,
                    )
                    ut_check(
                        "M-RD-MAP-FULL",
                        expected=tuple(pattern for _ in range(8)),
                        actual=tuple(result["actual"]),
                    )
