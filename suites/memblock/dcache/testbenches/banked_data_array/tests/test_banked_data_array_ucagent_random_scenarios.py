"""Replayable constrained-random scenario tests for BankedDataArray."""

from random import Random

import pytest


def addr_for(bank, set_index):
    return ((set_index & 0x3F) << 6) | ((bank & 0x1F) << 1)


def bank_map(values, default=0):
    return {bank: values.get(bank, default) for bank in range(32)}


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
        {bank: addr_for(bank, 0) for bank in range(32)}
        if dup_addr is None
        else dup_addr
    )
    return await uca_banked_data_array_env.write(
        wmask=wmask,
        data=bank_map(data),
        dup_valid=bank_map(dup_valid),
        dup_way_en=bank_map(dup_way_en),
        dup_addr=bank_map(dup_addr),
    )


async def init_locations(uca_banked_data_array_env, *, sets, ways, rng):
    model = {}
    for set_index in sets:
        for way in ways:
            data = {bank: rng.randrange(1 << 16) for bank in range(32)}
            await write_all(
                uca_banked_data_array_env,
                wmask=0xFFFFFFFF,
                data=data,
                dup_valid={bank: 1 for bank in range(32)},
                dup_way_en={bank: 1 << way for bank in range(32)},
                dup_addr={
                    bank: addr_for(bank, set_index) for bank in range(32)
                },
            )
            for bank in range(32):
                model[(bank, way, set_index)] = data[bank]
    return model


@pytest.mark.scenario("SC-RD-MAP")
@pytest.mark.random
@pytest.mark.asyncio
async def test_random_rd_map(uca_banked_data_array_env, ut_check, request):
    await uca_banked_data_array_env.reset()
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    model = await init_locations(uca_banked_data_array_env, sets=(0, 1), ways=(0,), rng=rng)
    port = rng.randrange(3)
    previous = None
    current_base = None
    for _ in range(12):
        base = rng.choice([0, 8, 16, 24])
        if base != current_base:
            current_base = base
            previous = None
        bank = base + rng.randrange(8)
        set_index = rng.randrange(2)
        addr = addr_for(bank, set_index)
        if previous is None:
            mask = 0xFF << base
        else:
            mode = rng.randrange(3)
            if mode == 0:
                mask = 0xFF << base
            elif mode == 1:
                mask = 1 << (base + rng.randrange(8))
            else:
                mask = 0
                for slot in range(8):
                    if rng.randrange(2):
                        mask |= 1 << (base + slot)
                if mask == 0:
                    mask = 1 << (base + rng.randrange(8))
        result = await uca_banked_data_array_env.read(
            port=port,
            addr=addr,
            addr_dup=addr,
            way=0,
            bank_mask=mask,
        )
        expected = []
        for slot in range(8):
            bank_index = base + slot
            if (mask >> bank_index) & 1:
                expected.append(model[(bank_index, 0, set_index)])
            else:
                expected.append(previous[slot])
        actual = tuple(result["actual"])
        if mask == (0xFF << base):
            check_id = (
                "M-RD-MAP-BOUNDARY"
                if base in (0, 24)
                else "M-RD-MAP-FULL"
            )
        elif mask == 0:
            check_id = "M-RD-MAP-PARTIAL"
        else:
            check_id = "M-RD-MAP-HOLD"
        ut_check(check_id, expected=tuple(expected), actual=actual)
        previous = actual


@pytest.mark.scenario("SC-RD-ADDR")
@pytest.mark.random
@pytest.mark.asyncio
async def test_random_rd_addr(uca_banked_data_array_env, ut_check, request):
    await uca_banked_data_array_env.reset()
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    model = await init_locations(uca_banked_data_array_env, sets=(0, 1), ways=(0,), rng=rng)
    for _ in range(12):
        port = rng.randrange(3)
        base = rng.choice([0, 8, 16, 24])
        bank = base + rng.randrange(8)
        addr_set = rng.randrange(2)
        dup_set = 1 - addr_set
        addr = addr_for(bank, addr_set)
        addr_dup = addr_for(bank, dup_set)
        mask = 0xFF << base
        result = await uca_banked_data_array_env.read(
            port=port,
            addr=addr,
            addr_dup=addr_dup,
            way=0,
            bank_mask=mask,
        )
        expected = tuple(
            model[
                (
                    base + slot,
                    0,
                    dup_set if (base + slot) < 16 else addr_set,
                )
            ]
            for slot in range(8)
        )
        if base == 0:
            check_id = "M-RD-ADDR-LOW"
        elif base == 16:
            check_id = "M-RD-ADDR-HIGH"
        else:
            check_id = "M-RD-ADDR-MIXED"
        ut_check(check_id, expected=expected, actual=tuple(result["actual"]))


@pytest.mark.scenario("SC-RD-WAY")
@pytest.mark.random
@pytest.mark.asyncio
async def test_random_rd_way(uca_banked_data_array_env, ut_check, request):
    await uca_banked_data_array_env.reset()
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    model = await init_locations(
        uca_banked_data_array_env, sets=(0, 1), ways=(0, 1, 2, 3), rng=rng
    )
    for _ in range(8):
        port = rng.randrange(3)
        base = rng.choice([0, 8, 16, 24])
        bank = base + rng.randrange(8)
        set_index = rng.randrange(2)
        way = rng.randrange(4)
        addr = addr_for(bank, set_index)
        result = await uca_banked_data_array_env.read(
            port=port,
            addr=addr,
            addr_dup=addr,
            way=way,
            bank_mask=0xFF << base,
        )
        expected = tuple(
            model[(base + slot, way, set_index)] for slot in range(8)
        )
        ut_check(
            "M-RD-WAY-ALL",
            expected=expected,
            actual=tuple(result["actual"]),
        )

    base = rng.choice([0, 8, 16, 24])
    set_index = rng.randrange(2)
    addr = addr_for(base, set_index)
    ways = [rng.randrange(4) for _ in range(3)]
    batch = await uca_banked_data_array_env.read_ports(
        [
            {
                "port": port,
                "addr": addr,
                "addr_dup": addr,
                "way": ways[port],
                "bank_mask": 0xFF << base,
            }
            for port in range(3)
        ]
    )
    expected_batch = tuple(
        tuple(model[(base + slot, ways[port], set_index)] for slot in range(8))
        for port in range(3)
    )
    ut_check(
        "M-RD-WAY-PORT-INDEP",
        expected=expected_batch,
        actual=tuple(batch[port]["actual"] for port in range(3)),
    )


@pytest.mark.scenario("SC-WR-STORE")
@pytest.mark.random
@pytest.mark.asyncio
async def test_random_wr_store(uca_banked_data_array_env, ut_check, request):
    await uca_banked_data_array_env.reset()
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    model = await init_locations(
        uca_banked_data_array_env, sets=(0, 1, 2), ways=(0, 1, 2, 3), rng=rng
    )
    for _ in range(6):
        set_index = rng.randrange(3)
        way = rng.randrange(4)
        data = {bank: rng.randrange(1 << 16) for bank in range(32)}
        await write_all(
            uca_banked_data_array_env,
            wmask=0xFFFFFFFF,
            data=data,
            dup_valid={bank: 1 for bank in range(32)},
            dup_way_en={bank: 1 << way for bank in range(32)},
            dup_addr={
                bank: addr_for(bank, set_index) for bank in range(32)
            },
        )
        for bank in range(32):
            model[(bank, way, set_index)] = data[bank]
        banks = [rng.randrange(32) for _ in range(4)]
        actual_target = []
        expected_target = []
        actual_neighbor = []
        expected_neighbor = []
        for bank in banks:
            result = await uca_banked_data_array_env.read(
                port=0,
                addr=addr_for(bank, set_index),
                way=way,
                bank_mask=1 << bank,
            )
            actual_target.append(result["actual"][bank & 7])
            expected_target.append(model[(bank, way, set_index)])
            neighbor_set = (set_index + 1) % 3
            neighbor_way = (way + 1) % 4
            neighbor = await uca_banked_data_array_env.read(
                port=0,
                addr=addr_for(bank, neighbor_set),
                way=neighbor_way,
                bank_mask=1 << bank,
            )
            actual_neighbor.append(neighbor["actual"][bank & 7])
            expected_neighbor.append(
                model[(bank, neighbor_way, neighbor_set)]
            )
        ut_check(
            "M-WR-STORE-DATA",
            expected=tuple(expected_target),
            actual=tuple(actual_target),
        )
        ut_check(
            "M-WR-STORE-ISOLATION",
            expected=tuple(expected_neighbor),
            actual=tuple(actual_neighbor),
        )


@pytest.mark.scenario("SC-WR-MASK")
@pytest.mark.random
@pytest.mark.asyncio
async def test_random_wr_mask(uca_banked_data_array_env, ut_check, request):
    await uca_banked_data_array_env.reset()
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    model = {bank: rng.randrange(1 << 16) for bank in range(32)}
    await write_all(
        uca_banked_data_array_env,
        wmask=0xFFFFFFFF,
        data=model,
        dup_valid={bank: 1 for bank in range(32)},
        dup_way_en={bank: 0x1 for bank in range(32)},
        dup_addr={bank: addr_for(bank, 0) for bank in range(32)},
    )
    for _ in range(8):
        mode = rng.randrange(4)
        if mode == 0:
            wmask = 0
        elif mode == 1:
            wmask = 1 << rng.randrange(32)
        elif mode == 2:
            wmask = 0xFFFFFFFF
        else:
            wmask = rng.getrandbits(32)
        new_data = {bank: rng.randrange(1 << 16) for bank in range(32)}
        await write_all(
            uca_banked_data_array_env,
            wmask=wmask,
            data=new_data,
            dup_valid={bank: 1 for bank in range(32)},
            dup_way_en={bank: 0x1 for bank in range(32)},
            dup_addr={bank: addr_for(bank, 0) for bank in range(32)},
        )
        for bank in range(32):
            if (wmask >> bank) & 1:
                model[bank] = new_data[bank]
        readback = await uca_banked_data_array_env.readline(
            addr=addr_for(0, 0),
            way=0,
            rmask=0xFFFFFFFF,
            can_go=1,
            stall=0,
            can_resp=1,
        )
        if wmask == 0:
            check_id = "M-WR-MASK-ZERO"
        elif wmask == 0xFFFFFFFF:
            check_id = "M-WR-MASK-ALL1"
        elif wmask & (wmask - 1) == 0:
            check_id = "M-WR-MASK-SINGLE"
        else:
            check_id = "M-WR-MASK-MULTI"
        ut_check(
            check_id,
            expected=tuple(model[bank] for bank in range(32)),
            actual=tuple(readback["resp"]),
        )


@pytest.mark.scenario("SC-WR-DUP")
@pytest.mark.random
@pytest.mark.asyncio
async def test_random_wr_dup(uca_banked_data_array_env, ut_check, request):
    await uca_banked_data_array_env.reset()
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    model = {bank: rng.randrange(1 << 16) for bank in range(32)}
    await write_all(
        uca_banked_data_array_env,
        wmask=0xFFFFFFFF,
        data=model,
        dup_valid={bank: 1 for bank in range(32)},
        dup_way_en={bank: 0x1 for bank in range(32)},
        dup_addr={bank: addr_for(bank, 0) for bank in range(32)},
    )
    for _ in range(8):
        wmask = rng.getrandbits(32)
        dup_mask = rng.getrandbits(32)
        new_data = {bank: rng.randrange(1 << 16) for bank in range(32)}
        await write_all(
            uca_banked_data_array_env,
            wmask=wmask,
            data=new_data,
            dup_valid={
                bank: (dup_mask >> bank) & 1 for bank in range(32)
            },
            dup_way_en={bank: 0x1 for bank in range(32)},
            dup_addr={bank: addr_for(bank, 0) for bank in range(32)},
        )
        for bank in range(32):
            if ((wmask >> bank) & 1) and ((dup_mask >> bank) & 1):
                model[bank] = new_data[bank]
        readback = await uca_banked_data_array_env.readline(
            addr=addr_for(0, 0),
            way=0,
            rmask=0xFFFFFFFF,
            can_go=1,
            stall=0,
            can_resp=1,
        )
        if wmask == 0:
            check_id = "M-WR-DUP-WMASK0"
        elif wmask & ~dup_mask:
            check_id = "M-WR-DUP-REJECT"
        else:
            check_id = "M-WR-DUP-ACCEPT"
        ut_check(
            check_id,
            expected=tuple(model[bank] for bank in range(32)),
            actual=tuple(readback["resp"]),
        )


@pytest.mark.scenario("SC-WR-ADDR")
@pytest.mark.random
@pytest.mark.asyncio
async def test_random_wr_addr(uca_banked_data_array_env, ut_check, request):
    await uca_banked_data_array_env.reset()
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    model = await init_locations(
        uca_banked_data_array_env, sets=(0, 1, 2, 3), ways=(0, 1, 2, 3), rng=rng
    )
    for _ in range(4):
        data = {bank: rng.randrange(1 << 16) for bank in range(32)}
        dup_set = {bank: rng.randrange(4) for bank in range(32)}
        dup_way_index = {bank: rng.randrange(4) for bank in range(32)}
        await write_all(
            uca_banked_data_array_env,
            wmask=0xFFFFFFFF,
            data=data,
            dup_valid={bank: 1 for bank in range(32)},
            dup_way_en={
                bank: 1 << dup_way_index[bank] for bank in range(32)
            },
            dup_addr={
                bank: addr_for(bank, dup_set[bank]) for bank in range(32)
            },
        )
        for bank in range(32):
            model[
                (bank, dup_way_index[bank], dup_set[bank])
            ] = data[bank]
        banks = [rng.randrange(32) for _ in range(8)]
        target_actual = []
        target_expected = []
        neighbor_actual = []
        neighbor_expected = []
        for bank in banks:
            way = dup_way_index[bank]
            set_index = dup_set[bank]
            result = await uca_banked_data_array_env.read(
                port=0,
                addr=addr_for(bank, set_index),
                way=way,
                bank_mask=1 << bank,
            )
            target_actual.append(result["actual"][bank & 7])
            target_expected.append(model[(bank, way, set_index)])
            neighbor_set = (set_index + 1) % 4
            neighbor_way = (way + 1) % 4
            neighbor = await uca_banked_data_array_env.read(
                port=0,
                addr=addr_for(bank, neighbor_set),
                way=neighbor_way,
                bank_mask=1 << bank,
            )
            neighbor_actual.append(neighbor["actual"][bank & 7])
            neighbor_expected.append(
                model[(bank, neighbor_way, neighbor_set)]
            )
        ut_check(
            "M-WR-ADDR-PERBANK",
            expected=tuple(target_expected),
            actual=tuple(target_actual),
        )
        ut_check(
            "M-WR-ADDR-ISOLATE",
            expected=tuple(neighbor_expected),
            actual=tuple(neighbor_actual),
        )


@pytest.mark.scenario("SC-ECC-ROUNDTRIP")
@pytest.mark.random
@pytest.mark.asyncio
async def test_random_ecc_roundtrip(uca_banked_data_array_env, ut_check, request):
    await uca_banked_data_array_env.reset()
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    model = {}
    for _ in range(10):
        bank = rng.randrange(32)
        way = rng.randrange(4)
        set_index = rng.randrange(4)
        value = rng.randrange(1 << 16)
        await write_all(
            uca_banked_data_array_env,
            wmask=1 << bank,
            data={bank: value},
            dup_valid={bank: 1},
            dup_way_en={bank: 1 << way},
            dup_addr={bank: addr_for(bank, set_index)},
        )
        model[(bank, way, set_index)] = value
        result = await uca_banked_data_array_env.read(
            port=rng.randrange(3),
            addr=addr_for(bank, set_index),
            way=way,
            bank_mask=1 << bank,
        )
        ut_check(
            "M-ECC-RT-PATTERNS",
            expected=value,
            actual=result["actual"][bank & 7],
        )

    line_set = rng.randrange(4)
    line_way = rng.randrange(4)
    line_data = {bank: rng.randrange(1 << 16) for bank in range(32)}
    await write_all(
        uca_banked_data_array_env,
        wmask=0xFFFFFFFF,
        data=line_data,
        dup_valid={bank: 1 for bank in range(32)},
        dup_way_en={bank: 1 << line_way for bank in range(32)},
        dup_addr={bank: addr_for(bank, line_set) for bank in range(32)},
    )
    for bank in range(32):
        model[(bank, line_way, line_set)] = line_data[bank]
    line = await uca_banked_data_array_env.readline(
        addr=addr_for(0, line_set),
        way=line_way,
        rmask=0xFFFFFFFF,
        can_go=1,
        stall=0,
        can_resp=1,
    )
    ut_check(
        "M-ECC-RT-LINE",
        expected=tuple(line_data[bank] for bank in range(32)),
        actual=line["resp"],
    )


@pytest.mark.scenario("SC-RL-WR")
@pytest.mark.random
@pytest.mark.asyncio
async def test_random_rl_wr(uca_banked_data_array_env, ut_check, request):
    await uca_banked_data_array_env.reset()
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    model = {bank: rng.randrange(1 << 16) for bank in range(32)}
    await write_all(
        uca_banked_data_array_env,
        wmask=0xFFFFFFFF,
        data=model,
        dup_valid={bank: 1 for bank in range(32)},
        dup_way_en={bank: 0x1 for bank in range(32)},
        dup_addr={bank: addr_for(bank, 0) for bank in range(32)},
    )
    line_addr = addr_for(0, 0)
    for _ in range(10):
        wmask = rng.getrandbits(32)
        rmask = rng.getrandbits(32) or 1
        new_data = {bank: rng.randrange(1 << 16) for bank in range(32)}
        overlap = (wmask & rmask) != 0
        result = await uca_banked_data_array_env.write_then_readline(
            wmask=wmask,
            data=new_data,
            dup_valid={bank: 1 for bank in range(32)},
            dup_way_en={bank: 0x1 for bank in range(32)},
            dup_addr={bank: addr_for(bank, 0) for bank in range(32)},
            line_addr=line_addr,
            line_way=0,
            line_rmask=rmask,
            line_can_go=0 if overlap else 1,
            line_stall=0,
            line_can_resp=0 if overlap else 1,
        )
        if overlap:
            ut_check(
                "M-RL-WR-READY0",
                expected=(0, False, tuple(result["line_resp_before"])),
                actual=(
                    result["line_ready"],
                    result["line_accepted"],
                    tuple(result["line_resp"]),
                ),
            )
        else:
            selected = [
                bank for bank in range(32) if (rmask >> bank) & 1
            ]
            ut_check(
                "M-RL-WR-READY1-NO-INTERSECT",
                expected=(
                    1,
                    True,
                    tuple(model[bank] for bank in selected),
                ),
                actual=(
                    result["line_ready"],
                    result["line_accepted"],
                    tuple(
                        result["line_resp"][bank] for bank in selected
                    ),
                ),
            )
        for bank in range(32):
            if (wmask >> bank) & 1:
                model[bank] = new_data[bank]


@pytest.mark.scenario("SC-WR-RD")
@pytest.mark.random
@pytest.mark.asyncio
async def test_random_wr_rd(uca_banked_data_array_env, ut_check, request):
    await uca_banked_data_array_env.reset()
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    model = {bank: rng.randrange(1 << 16) for bank in range(32)}
    await write_all(
        uca_banked_data_array_env,
        wmask=0xFFFFFFFF,
        data=model,
        dup_valid={bank: 1 for bank in range(32)},
        dup_way_en={bank: 0x1 for bank in range(32)},
        dup_addr={bank: addr_for(bank, 0) for bank in range(32)},
    )
    port = rng.randrange(3)
    previous = None
    current_base = None
    for _ in range(12):
        base = rng.choice([0, 8, 16, 24])
        if base != current_base:
            current_base = base
            previous = None
        bank = base + rng.randrange(8)
        read_addr = addr_for(bank, 0)
        read_mask = 0xFF << base
        if previous is None:
            baseline = await uca_banked_data_array_env.read(
                port=port,
                addr=read_addr,
                way=0,
                bank_mask=read_mask,
            )
            previous = tuple(baseline["actual"])
        if rng.randrange(2):
            overlap_bit = base + rng.randrange(8)
            wmask = (1 << overlap_bit) | (
                rng.getrandbits(32) & ~read_mask
            )
        else:
            wmask = rng.getrandbits(32) & ~read_mask
            if wmask == 0:
                wmask = 1 << ((base + 8) % 32)
        new_data = {bank: rng.randrange(1 << 16) for bank in range(32)}
        result = await uca_banked_data_array_env.write_then_read(
            wmask=wmask,
            data=new_data,
            dup_valid={bank: 1 for bank in range(32)},
            dup_way_en={bank: 0x1 for bank in range(32)},
            dup_addr={bank: addr_for(bank, 0) for bank in range(32)},
            read_port=port,
            read_addr=read_addr,
            read_way=0,
            read_bank_mask=read_mask,
        )
        overlap = (wmask & read_mask) != 0
        for bank in range(32):
            if (wmask >> bank) & 1:
                model[bank] = new_data[bank]
        if overlap:
            ut_check(
                "M-WR-RD-READY0",
                expected=(0, False),
                actual=(
                    result["read_ready"],
                    result["read_accepted"],
                ),
            )
            ut_check(
                "M-WR-RD-HOLD",
                expected=previous,
                actual=tuple(result["actual_at_ready"]),
            )
            recover = await uca_banked_data_array_env.read(
                port=port,
                addr=read_addr,
                way=0,
                bank_mask=read_mask,
            )
            ut_check(
                "M-WR-RD-RECOVER",
                expected=(1, tuple(model[bank] for bank in range(base, base + 8))),
                actual=(
                    recover["accept_ready"],
                    tuple(recover["actual"]),
                ),
            )
            previous = tuple(recover["actual"])
        else:
            ut_check(
                "M-WR-RD-READY1-NO-INTERSECT",
                expected=(
                    1,
                    True,
                    tuple(model[bank] for bank in range(base, base + 8)),
                ),
                actual=(
                    result["read_ready"],
                    result["read_accepted"],
                    tuple(result["actual"]),
                ),
            )
            previous = tuple(result["actual"])
