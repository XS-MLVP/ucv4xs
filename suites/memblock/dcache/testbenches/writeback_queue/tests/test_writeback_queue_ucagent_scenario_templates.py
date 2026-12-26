import pytest

from suites.memblock.dcache.testbenches.writeback_queue.env.ucagent import Request

DATA_MASK = (1 << 256) - 1


def expected_response(request):
    data = (
        (0,)
        if not request.hasData
        else (
            request.data & DATA_MASK,
            (request.data >> 256) & DATA_MASK,
        )
    )
    return {
        "channel": request.channel,
        "opcode": request.opcode,
        "param": request.param,
        "size": 6,
        "address": request.addr,
        "corrupt": request.corrupt,
        "beats": request.beats,
        "beat_data": data,
    }


def observed_response(response):
    return {
        "channel": response.channel,
        "opcode": response.opcode,
        "param": response.param,
        "size": response.size,
        "address": response.address,
        "corrupt": response.corrupt,
        "beats": response.beats,
        "beat_data": response.beat_data,
    }


def expected_payload(request, data, source):
    return {
        "valid": 1,
        "opcode": request.opcode,
        "param": request.param,
        "size": 6,
        "source": source,
        "address": request.addr,
        "data": data,
        "corrupt": request.corrupt,
    }


@pytest.mark.scenario("S-CAPACITY")
async def test_capacity_template(uca_writeback_queue_env, ut_check):
    await uca_writeback_queue_env.reset()
    uca_writeback_queue_env.set_c_ready_all(0)
    accepted = []
    for i in range(18):
        request = Request(
            addr=0x4000 + i * 0x40,
            data=((0x100 + i) << 256) | (0x200 + i),
            param=i & 7,
            voluntary=1,
            hasData=1,
            corrupt=i & 1,
        )
        accepted.append(await uca_writeback_queue_env.offer(request, timeout_cycles=10))
        if i == 0:
            duplicate_active, _ = await uca_writeback_queue_env.try_offer(accepted[0], cycles=2)
            ut_check(
                "M-ACC-03",
                expected={"accepted_while_active": False, "outstanding": 1},
                actual={
                    "accepted_while_active": duplicate_active,
                    "outstanding": len(uca_writeback_queue_env.entries),
                },
            )

    full_request = Request(
        addr=0x8000,
        data=(0xAAA << 256) | 0xBBB,
        param=4,
        voluntary=1,
        hasData=1,
        corrupt=0,
    )
    full_accepted, _ = await uca_writeback_queue_env.try_offer(full_request, cycles=2)
    ut_check(
        "M-ACC-02",
        expected={"accepted": False, "outstanding": 18},
        actual={"accepted": full_accepted, "outstanding": len(uca_writeback_queue_env.entries)},
    )

    duplicate_request = accepted[0]
    duplicate_active, _ = await uca_writeback_queue_env.try_offer(duplicate_request, cycles=2)
    ut_check(
        "M-ACC-03",
        expected={"accepted_while_active": False, "outstanding": 18},
        actual={
            "accepted_while_active": duplicate_active,
            "outstanding": len(uca_writeback_queue_env.entries),
        },
    )

    uca_writeback_queue_env.set_c_ready_all(1)
    released_response = await uca_writeback_queue_env.wait_response(timeout_cycles=60)
    assert await uca_writeback_queue_env.ack(released_response.source, released_response.channel)

    released_request = next(
        request
        for request in accepted
        if request.addr == released_response.address
    )
    resubmit_accepted, _ = await uca_writeback_queue_env.try_offer(released_request, cycles=5)
    ut_check(
        "M-ACC-03",
        expected={"accepted_after_release": True, "outstanding": 18},
        actual={
            "accepted_after_release": resubmit_accepted,
            "outstanding": len(uca_writeback_queue_env.entries),
        },
    )

    requests_by_addr = {request.addr: request for request in accepted}
    responses = await uca_writeback_queue_env.wait_responses(len(uca_writeback_queue_env.entries), timeout_cycles=100)
    ut_check(
        "M-ACC-02",
        expected={
            "response_count": 18,
            "addresses": sorted(requests_by_addr),
        },
        actual={
            "response_count": len(responses),
            "addresses": sorted(response.address for response in responses),
        },
    )
    for response in responses:
        request = requests_by_addr[response.address]
        ut_check(
            "M-ACC-02",
            expected=expected_response(request),
            actual=observed_response(response),
        )
    for response in responses:
        assert await uca_writeback_queue_env.ack(response.source, response.channel)
    await uca_writeback_queue_env.finish(timeout_cycles=20, observe_cycles=2)


@pytest.mark.scenario("S-RESPONSE-KIND")
async def test_response_kind_release(uca_writeback_queue_env, ut_check):
    await uca_writeback_queue_env.reset()
    cases = [
        (1, "M-RSP-01", 0x1000, 0x11),
        (0, "M-RSP-03", 0x1040, 0x22),
    ]
    for has_data, matrix_id, addr, data in cases:
        request = Request(
            addr=addr,
            data=((0xABCDEF << 256) | data) if has_data else 0,
            param=3,
            voluntary=1,
            hasData=has_data,
            corrupt=1,
        )
        await uca_writeback_queue_env.offer(request, timeout_cycles=10)
        response = await uca_writeback_queue_env.wait_response(timeout_cycles=30)
        ut_check(
            matrix_id,
            expected=expected_response(request),
            actual=observed_response(response),
        )
        assert await uca_writeback_queue_env.ack(response.source, response.channel)
    await uca_writeback_queue_env.finish(timeout_cycles=20, observe_cycles=2)


@pytest.mark.scenario("S-RESPONSE-KIND")
async def test_response_kind_probe(uca_writeback_queue_env, ut_check):
    await uca_writeback_queue_env.reset()
    data_request = Request(
        addr=0x1040,
        data=(0x13579B << 256) | 0x2468AC,
        param=2,
        voluntary=0,
        hasData=1,
        corrupt=0,
    )
    no_data_request = Request(
        addr=0x1080,
        data=0,
        param=5,
        voluntary=0,
        hasData=0,
        corrupt=1,
    )
    await uca_writeback_queue_env.offer(data_request, timeout_cycles=10)
    await uca_writeback_queue_env.offer(no_data_request, timeout_cycles=10)
    responses = await uca_writeback_queue_env.wait_responses(2, timeout_cycles=40)
    by_addr = {response.address: response for response in responses}
    ut_check(
        "M-RSP-02",
        expected=expected_response(data_request),
        actual=observed_response(by_addr[data_request.addr]),
    )
    ut_check(
        "M-RSP-04",
        expected=expected_response(no_data_request),
        actual=observed_response(by_addr[no_data_request.addr]),
    )
    await uca_writeback_queue_env.finish(timeout_cycles=20, observe_cycles=2)


@pytest.mark.scenario("S-CHANNEL")
async def test_channel_template(uca_writeback_queue_env, ut_check):
    await uca_writeback_queue_env.reset()
    channel0_request = Request(
        addr=0x1000,
        data=0x1234,
        param=1,
        voluntary=1,
        hasData=1,
        corrupt=0,
    )
    uca_writeback_queue_env.set_c_ready_all(0)
    uca_writeback_queue_env.set_c_ready(0, 1)
    await uca_writeback_queue_env.offer(channel0_request, timeout_cycles=10)
    response0 = await uca_writeback_queue_env.wait_response(timeout_cycles=30)
    ut_check(
        "M-CH-01",
        expected={"channel": 0, "address": channel0_request.addr},
        actual={"channel": response0.channel, "address": response0.address},
    )
    assert await uca_writeback_queue_env.ack(response0.source, response0.channel)

    channel1_request = Request(
        addr=0x1040,
        data=0x5678,
        param=2,
        voluntary=1,
        hasData=1,
        corrupt=1,
    )
    uca_writeback_queue_env.set_c_ready_all(0)
    uca_writeback_queue_env.set_c_ready(1, 1)
    await uca_writeback_queue_env.offer(channel1_request, timeout_cycles=10)
    response1 = await uca_writeback_queue_env.wait_response(timeout_cycles=30)
    ut_check(
        "M-CH-02",
        expected={"channel": 1, "address": channel1_request.addr},
        actual={"channel": response1.channel, "address": response1.address},
    )
    assert await uca_writeback_queue_env.ack(response1.source, response1.channel)
    await uca_writeback_queue_env.finish(timeout_cycles=20, observe_cycles=2)


@pytest.mark.scenario("S-BEATS")
async def test_beats_template(uca_writeback_queue_env, ut_check):
    await uca_writeback_queue_env.reset()
    double_request = Request(
        addr=0x1200,
        data=(0xFEDCBA << 256) | 0x123456,
        param=1,
        voluntary=1,
        hasData=1,
        corrupt=0,
    )
    await uca_writeback_queue_env.offer(double_request, timeout_cycles=10)
    double_response = await uca_writeback_queue_env.wait_response(timeout_cycles=30)
    ut_check(
        "M-BEAT-01",
        expected={"beats": 2, "beat_data": expected_response(double_request)["beat_data"]},
        actual={"beats": double_response.beats, "beat_data": double_response.beat_data},
    )
    assert await uca_writeback_queue_env.ack(double_response.source, double_response.channel)

    single_request = Request(
        addr=0x1240,
        data=0,
        param=4,
        voluntary=1,
        hasData=0,
        corrupt=1,
    )
    await uca_writeback_queue_env.offer(single_request, timeout_cycles=10)
    single_response = await uca_writeback_queue_env.wait_response(timeout_cycles=30)
    ut_check(
        "M-BEAT-02",
        expected={"beats": 1, "beat_data": (0,)},
        actual={"beats": single_response.beats, "beat_data": single_response.beat_data},
    )
    assert await uca_writeback_queue_env.ack(single_response.source, single_response.channel)
    await uca_writeback_queue_env.finish(timeout_cycles=20, observe_cycles=2)


@pytest.mark.scenario("S-DATA-ORDER")
async def test_data_order_template(uca_writeback_queue_env, ut_check):
    await uca_writeback_queue_env.reset()
    low = 0x0123456789ABCDEF0123456789ABCDEF0123456789ABCDEF0123456789ABCDEF
    high = 0xFEDCBA9876543210FEDCBA9876543210FEDCBA9876543210FEDCBA9876543210
    request = Request(
        addr=0x1300,
        data=(high << 256) | low,
        param=3,
        voluntary=1,
        hasData=1,
        corrupt=0,
    )
    await uca_writeback_queue_env.offer(request, timeout_cycles=10)
    response = await uca_writeback_queue_env.wait_response(timeout_cycles=30)
    ut_check(
        "M-DATA-01",
        expected={"beat_data": (low, high)},
        actual={"beat_data": response.beat_data},
    )
    assert await uca_writeback_queue_env.ack(response.source, response.channel)
    await uca_writeback_queue_env.finish(timeout_cycles=20, observe_cycles=2)


@pytest.mark.scenario("S-ACK-RELEASE")
async def test_ack_release_template(uca_writeback_queue_env, ut_check):
    await uca_writeback_queue_env.reset()
    for index, has_data in enumerate((0, 1)):
        address = 0x5000 + index * 0x100
        other_block = address + 0x1000
        request = Request(
            addr=address,
            data=((0x77 << 256) | 0x88) if has_data else 0,
            param=2,
            voluntary=1,
            hasData=has_data,
            corrupt=0,
        )
        await uca_writeback_queue_env.offer(request, timeout_cycles=10)
        response = await uca_writeback_queue_env.wait_response(timeout_cycles=30)
        conflicts = [
            (1, address),
            (1, other_block),
            (0, address),
            (0, other_block),
        ]
        hold = (await uca_writeback_queue_env.sample_block_outputs(conflicts, cycles=1))[0]
        ut_check(
            "M-ACK-REL-01",
            expected={"same_block_held": 1, "other_block_held": 0},
            actual={"same_block_held": hold[0], "other_block_held": hold[1]},
        )

        wrong_source = 0x3F if response.source != 0x3F else 0x3E
        wrong_ready = await uca_writeback_queue_env.ack(wrong_source, response.channel)
        after_wrong = (await uca_writeback_queue_env.sample_block_outputs(conflicts, cycles=1))[0]
        ut_check(
            "M-ACK-REL-02",
            expected={"mismatch_ack_ready": False, "same_block_still_held": 1},
            actual={
                "mismatch_ack_ready": wrong_ready,
                "same_block_still_held": after_wrong[0],
            },
        )

        matching_ready = await uca_writeback_queue_env.ack(response.source, response.channel)
        after_ack = (await uca_writeback_queue_env.sample_block_outputs(conflicts, cycles=1))[0]
        ut_check(
            "M-ACK-REL-01",
            expected={"matching_ack_ready": True, "same_block_released": 0},
            actual={
                "matching_ack_ready": matching_ready,
                "same_block_released": after_ack[0],
            },
        )
        uca_writeback_queue_env.set_conflicts([(0, 0)] * 4)
    await uca_writeback_queue_env.finish(timeout_cycles=20, observe_cycles=2)


@pytest.mark.scenario("S-ACK-PROBE")
async def test_ack_probe_template(uca_writeback_queue_env, ut_check):
    await uca_writeback_queue_env.reset()
    probe_data = Request(
        addr=0x6000,
        data=(0x1234 << 256) | 0x5678,
        param=1,
        voluntary=0,
        hasData=1,
        corrupt=0,
    )
    probe_no_data = Request(
        addr=0x6040,
        data=0,
        param=2,
        voluntary=0,
        hasData=0,
        corrupt=1,
    )
    uca_writeback_queue_env.set_c_ready_all(0)
    await uca_writeback_queue_env.offer(probe_data, timeout_cycles=10)
    await uca_writeback_queue_env.offer(probe_no_data, timeout_cycles=10)
    other_block = probe_data.addr + 0x1000
    conflicts = [
        (1, probe_data.addr),
        (1, probe_no_data.addr),
        (1, other_block),
        (0, probe_data.addr),
    ]
    held = (await uca_writeback_queue_env.sample_block_outputs(conflicts, cycles=1))[0]
    ut_check(
        "M-ACK-PROBE-01",
        expected={"held": [1, 1, 0, 0]},
        actual={"held": held},
    )
    uca_writeback_queue_env.set_c_ready_all(1)
    responses = await uca_writeback_queue_env.wait_responses(2, timeout_cycles=40)
    assert len(responses) == 2
    released = (await uca_writeback_queue_env.sample_block_outputs(conflicts, cycles=1))[0]
    ut_check(
        "M-ACK-PROBE-01",
        expected={"released": [0, 0, 0, 0]},
        actual={"released": released},
    )
    uca_writeback_queue_env.set_conflicts([(0, 0)] * 4)
    await uca_writeback_queue_env.finish(timeout_cycles=20, observe_cycles=2)


@pytest.mark.scenario("S-BLOCK")
async def test_block_template(uca_writeback_queue_env, ut_check):
    await uca_writeback_queue_env.reset()
    request = Request(
        addr=0x7000,
        data=0x55AA,
        param=1,
        voluntary=1,
        hasData=0,
        corrupt=0,
    )
    uca_writeback_queue_env.set_c_ready_all(0)
    await uca_writeback_queue_env.offer(request, timeout_cycles=10)
    other_block = request.addr + 0x1000
    conflicts = [
        (1, request.addr),
        (1, other_block),
        (0, request.addr),
        (0, other_block),
    ]
    held = (await uca_writeback_queue_env.sample_block_outputs(conflicts, cycles=1))[0]
    ut_check(
        "M-BLK-01",
        expected={"blocked": [1, 0, 0, 0]},
        actual={"blocked": held},
    )

    uca_writeback_queue_env.set_c_ready_all(1)
    response = await uca_writeback_queue_env.wait_response(timeout_cycles=30)
    assert await uca_writeback_queue_env.ack(response.source, response.channel)
    released = (await uca_writeback_queue_env.sample_block_outputs(conflicts, cycles=1))[0]
    ut_check(
        "M-BLK-02",
        expected={"blocked": [0, 0, 0, 0]},
        actual={"blocked": released},
    )
    uca_writeback_queue_env.set_conflicts([(0, 0)] * 4)
    await uca_writeback_queue_env.finish(timeout_cycles=20, observe_cycles=2)


@pytest.mark.scenario("S-BACKPRESSURE")
async def test_backpressure_template(uca_writeback_queue_env, ut_check):
    await uca_writeback_queue_env.reset()
    single_request = Request(
        addr=0x8000,
        data=0,
        param=5,
        voluntary=1,
        hasData=0,
        corrupt=1,
    )
    uca_writeback_queue_env.set_c_ready_all(0)
    await uca_writeback_queue_env.offer(single_request, timeout_cycles=10)
    first_payload = None
    for _ in range(10):
        snapshot = (await uca_writeback_queue_env.step(1))[0]
        candidate = uca_writeback_queue_env.c_payload(snapshot, single_request.channel)
        if candidate["valid"]:
            first_payload = candidate
            break
    assert first_payload is not None
    held_snapshots = await uca_writeback_queue_env.step(3)
    held_payloads = [
        uca_writeback_queue_env.c_payload(snapshot, single_request.channel)
        for snapshot in held_snapshots
    ]
    expected_first = expected_payload(
        single_request, 0, first_payload["source"]
    )
    ut_check(
        "M-BP-01",
        expected={"payloads": [expected_first] * 4},
        actual={"payloads": [first_payload] + held_payloads},
    )
    uca_writeback_queue_env.set_c_ready_all(1)
    single_response = await uca_writeback_queue_env.wait_response(timeout_cycles=20)
    ut_check(
        "M-BP-01",
        expected={"beats": 1, "beat_data": (0,)},
        actual={
            "beats": single_response.beats,
            "beat_data": single_response.beat_data,
        },
    )
    assert await uca_writeback_queue_env.ack(single_response.source, single_response.channel)

    low = 0x111122223333444455556666777788889999AAAABBBBCCCCDDDDEEEEFFFF0001
    high = 0xAAAA0000111122223333444455556666777788889999AAAABBBBCCCCDDDDEEEE
    double_request = Request(
        addr=0x8080,
        data=(high << 256) | low,
        param=2,
        voluntary=1,
        hasData=1,
        corrupt=0,
    )
    uca_writeback_queue_env.set_c_ready_all(0)
    await uca_writeback_queue_env.offer(double_request, timeout_cycles=10)
    first_before = None
    for _ in range(10):
        snapshot = (await uca_writeback_queue_env.step(1))[0]
        candidate = uca_writeback_queue_env.c_payload(snapshot, double_request.channel)
        if candidate["valid"]:
            first_before = candidate
            break
    assert first_before is not None
    before_payloads = [
        first_before,
        uca_writeback_queue_env.c_payload((await uca_writeback_queue_env.step(1))[0], double_request.channel),
    ]
    source = before_payloads[0]["source"]
    uca_writeback_queue_env.set_c_ready(double_request.channel, 1)
    await uca_writeback_queue_env.step(1)
    uca_writeback_queue_env.set_c_ready(double_request.channel, 0)
    first_between = None
    for _ in range(10):
        snapshot = (await uca_writeback_queue_env.step(1))[0]
        candidate = uca_writeback_queue_env.c_payload(snapshot, double_request.channel)
        if candidate["valid"]:
            first_between = candidate
            break
    assert first_between is not None
    between_payloads = [
        first_between,
        uca_writeback_queue_env.c_payload((await uca_writeback_queue_env.step(1))[0], double_request.channel),
    ]
    uca_writeback_queue_env.set_c_ready(double_request.channel, 1)
    second_fire_snapshot = (await uca_writeback_queue_env.step(1))[0]
    second_fire_payload = uca_writeback_queue_env.c_payload(
        second_fire_snapshot, double_request.channel
    )
    double_response = await uca_writeback_queue_env.wait_response(timeout_cycles=10)
    expected_first_beat = expected_payload(double_request, low, source)
    expected_second_beat = expected_payload(double_request, high, source)
    ut_check(
        "M-BP-02",
        expected={
            "before_first": [expected_first_beat, expected_first_beat],
            "between_beats": [expected_second_beat, expected_second_beat],
            "second_fire_data": high,
            "beats": 2,
            "beat_data": (low, high),
        },
        actual={
            "before_first": before_payloads,
            "between_beats": between_payloads,
            "second_fire_data": second_fire_payload["data"],
            "beats": double_response.beats,
            "beat_data": double_response.beat_data,
        },
    )
    assert await uca_writeback_queue_env.ack(double_response.source, double_response.channel)
    await uca_writeback_queue_env.finish(timeout_cycles=20, observe_cycles=2)


@pytest.mark.scenario("S-CONCURRENT")
async def test_concurrent_template(uca_writeback_queue_env, ut_check):
    await uca_writeback_queue_env.reset()
    requests = []
    for i in range(6):
        requests.append(
            Request(
                addr=0x9000 + i * 0x40,
                data=(((0x500 + i) << 256) | (0x600 + i)) if (i % 2 == 0) else 0,
                param=i & 7,
                voluntary=1,
                hasData=i % 2 == 0,
                corrupt=i & 1,
            )
        )
    uca_writeback_queue_env.set_c_ready_all(0)
    for request in requests:
        await uca_writeback_queue_env.offer(request, timeout_cycles=10)
    requests_by_addr = {request.addr: request for request in requests}

    uca_writeback_queue_env.set_c_ready_all(0)
    uca_writeback_queue_env.set_c_ready(1, 1)
    channel1_responses = await uca_writeback_queue_env.wait_responses(3, timeout_cycles=80)
    channel1_channels = sorted({response.channel for response in channel1_responses})
    ut_check(
        "M-ARB-01",
        expected={"enabled_channel_responses": 3, "enabled_channels": [1]},
        actual={
            "enabled_channel_responses": len(channel1_responses),
            "enabled_channels": channel1_channels,
        },
    )
    for response in channel1_responses:
        request = requests_by_addr[response.address]
        ut_check(
            "M-ARB-02",
            expected=expected_response(request),
            actual=observed_response(response),
        )
    for response in channel1_responses:
        assert await uca_writeback_queue_env.ack(response.source, response.channel)

    uca_writeback_queue_env.set_c_ready_all(1)
    channel0_responses = await uca_writeback_queue_env.wait_responses(3, timeout_cycles=80)
    channel0_channels = sorted({response.channel for response in channel0_responses})
    ut_check(
        "M-ARB-01",
        expected={"remaining_channel_responses": 3, "remaining_channels": [0]},
        actual={
            "remaining_channel_responses": len(channel0_responses),
            "remaining_channels": channel0_channels,
        },
    )
    for response in channel0_responses:
        request = requests_by_addr[response.address]
        ut_check(
            "M-ARB-02",
            expected=expected_response(request),
            actual=observed_response(response),
        )

    all_responses = channel1_responses + channel0_responses
    ut_check(
        "M-ARB-01",
        expected={
            "completed_addresses": sorted(requests_by_addr),
            "each_once": True,
        },
        actual={
            "completed_addresses": sorted(
                response.address for response in all_responses
            ),
            "each_once": len(all_responses)
            == len({response.address for response in all_responses})
            == len(requests),
        },
    )
    for response in channel0_responses:
        assert await uca_writeback_queue_env.ack(response.source, response.channel)
    await uca_writeback_queue_env.finish(timeout_cycles=20, observe_cycles=2)


@pytest.mark.scenario("S-SOURCE")
async def test_source_template(uca_writeback_queue_env, ut_check):
    await uca_writeback_queue_env.reset()
    requests = [
        Request(
            addr=0xB000 + index * 0x80,
            data=(((0x700 + index) << 256) | (0x800 + index)),
            param=index + 1,
            voluntary=1,
            hasData=1,
            corrupt=0,
        )
        for index in range(3)
    ]
    uca_writeback_queue_env.set_c_ready_all(0)
    for request in requests:
        await uca_writeback_queue_env.offer(request, timeout_cycles=10)
    uca_writeback_queue_env.set_c_ready(0, 1)
    snapshots = await uca_writeback_queue_env.step(8)
    address_sources = {request.addr: [] for request in requests}
    for snapshot in snapshots:
        payload = uca_writeback_queue_env.c_payload(snapshot, 0)
        if payload["valid"]:
            address_sources[payload["address"]].append(payload["source"])
    all_sources = {
        source
        for sources in address_sources.values()
        for source in sources
    }
    ut_check(
        "M-SRC-01",
        expected={
            "beat_counts": {request.addr: 2 for request in requests},
            "source_stable": {request.addr: True for request in requests},
            "unique_source_count": 3,
        },
        actual={
            "beat_counts": {
                addr: len(sources) for addr, sources in address_sources.items()
            },
            "source_stable": {
                addr: len(set(sources)) == 1 and len(sources) == 2
                for addr, sources in address_sources.items()
            },
            "unique_source_count": len(all_sources),
        },
    )

    responses = await uca_writeback_queue_env.wait_responses(3, timeout_cycles=10)
    requests_by_addr = {request.addr: request for request in requests}
    for response in responses:
        ut_check(
            "M-SRC-01",
            expected=expected_response(requests_by_addr[response.address]),
            actual=observed_response(response),
        )
    target = responses[0]
    others = responses[1:]
    conflicts = [
        (1, target.address),
        (1, others[0].address),
        (1, others[1].address),
        (1, target.address + 0x1000),
    ]
    before_ack = (await uca_writeback_queue_env.sample_block_outputs(conflicts, cycles=1))[0]
    assert await uca_writeback_queue_env.ack(target.source, target.channel)
    after_ack = (await uca_writeback_queue_env.sample_block_outputs(conflicts, cycles=1))[0]
    ut_check(
        "M-SRC-02",
        expected={"before": [1, 1, 1, 0], "after": [0, 1, 1, 0]},
        actual={"before": before_ack, "after": after_ack},
    )
    for response in others:
        assert await uca_writeback_queue_env.ack(response.source, response.channel)
    uca_writeback_queue_env.set_conflicts([(0, 0)] * 4)
    await uca_writeback_queue_env.finish(timeout_cycles=20, observe_cycles=2)


HIGH_BLOCK_BASE = ((1 << 48) - 1) & ~((1 << 13) - 1)
HIGH_CONFLICT_BITS = ((1 << 48) - 1) & ~0x3F
DATA512_ALL_ONES = (1 << 512) - 1


@pytest.mark.scenario("S-CAPACITY", "S-BLOCK")
async def test_native_coverage_all_entries(uca_writeback_queue_env, ut_check):
    for phase in range(4):
        channel = phase >> 1
        high = phase & 1
        await uca_writeback_queue_env.reset()
        requests = []
        for index in range(18):
            pattern = index if not high else (0x3F ^ index)
            addr = (
                ((HIGH_BLOCK_BASE if high else 0) | (channel << 6))
                | ((pattern & 0x3F) << 7)
            )
            has_data = (index + phase) & 1
            data = (
                DATA512_ALL_ONES
                if has_data and channel == (index & 1)
                else 0
            )
            requests.append(
                Request(
                    addr=addr,
                    data=data,
                    param=7 if (phase & 1) else 0,
                    voluntary=(channel + high) & 1,
                    hasData=has_data,
                    corrupt=phase & 1,
                )
            )
        by_addr = {request.addr: request for request in requests}
        uca_writeback_queue_env.set_c_ready_all(0)
        for request in requests:
            await uca_writeback_queue_env.offer(request, timeout_cycles=10)

        zero_conflicts = [(0, 0)] * 4
        await uca_writeback_queue_env.sample_block_outputs(zero_conflicts, cycles=1)
        await uca_writeback_queue_env.sample_block_outputs(
            [(0, HIGH_CONFLICT_BITS)] * 4, cycles=1
        )
        await uca_writeback_queue_env.sample_block_outputs(zero_conflicts, cycles=1)
        active_addr = requests[0].addr
        matching_conflicts = [(1, active_addr)] * 4
        blocked = (
            await uca_writeback_queue_env.sample_block_outputs(matching_conflicts, cycles=1)
        )[0]
        ut_check(
            "M-BLK-01",
            expected={"blocked": [1, 1, 1, 1]},
            actual={"blocked": blocked},
        )
        released = (
            await uca_writeback_queue_env.sample_block_outputs(zero_conflicts, cycles=1)
        )[0]
        ut_check(
            "M-BLK-01",
            expected={"blocked": [0, 0, 0, 0]},
            actual={"blocked": released},
        )

        uca_writeback_queue_env.set_c_ready(channel, 1)
        for _ in range(18):
            response = await uca_writeback_queue_env.wait_response(timeout_cycles=80)
            request = by_addr[response.address]
            ut_check(
                "M-ACC-02",
                expected=expected_response(request),
                actual=observed_response(response),
            )
            if request.voluntary:
                assert await uca_writeback_queue_env.ack(response.source, response.channel)
        assert len(uca_writeback_queue_env.entries) == 0
    await uca_writeback_queue_env.reset()
    await uca_writeback_queue_env.finish(timeout_cycles=20, observe_cycles=2)
