"""Legal hit/miss observation for the aggregated io_l2Miss status output."""

from __future__ import annotations

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.coupled_l2.env.scenario_support import (
    accept_l1_many,
    capture_l1_batch,
    compare_all,
    expected_line_words,
    l1_get,
    prepare_wire,
)


def _l2_miss_request(*, lane: int, source: int, address: int):
    return replace(
        l1_get(lane=lane, source=source, address=address),
        user_reqSource=2,
    )


def _sample_miss_pulses(wire, *, cycles: int = 32):
    values = []
    for _ in range(cycles):
        sample = wire.tick({}, "io_l2Miss")
        values.append(sample.before["io_l2Miss"])
    return tuple(values)


@pytest.mark.parametrize("coupled_l2_native_dut", ["parent_reset"], indirect=True)
@pytest.mark.scenario("S-STAT-MISS-CAUSE")
def test_l2_miss_hit_and_aggregation(coupled_l2_native_dut, ut_check):
    wire = prepare_wire(coupled_l2_native_dut, node_id=0x80)

    hit_address = 0x80070000
    hit_source = 0xC0
    hit_words = expected_line_words(hit_address)
    capture_l1_batch(
        wire,
        [_l2_miss_request(lane=0, source=hit_source, address=hit_address)],
        {hit_address: hit_words},
        miss_addresses=(hit_address,),
    )
    for _ in range(8):
        wire.tick({})
    accepted_hit, _ = accept_l1_many(
        wire,
        [_l2_miss_request(
            lane=0,
            source=hit_source + 1,
            address=hit_address,
        )],
    )
    assert 0 in accepted_hit
    hit_pulses = _sample_miss_pulses(wire)
    wire.write({"auto_in_0_d_ready": 1})
    for _ in range(8):
        wire.tick({})
    wire.write({"auto_in_0_d_ready": 0})

    miss_address = 0x80071000
    accepted_miss, _ = accept_l1_many(
        wire,
        [_l2_miss_request(lane=0, source=0xC2, address=miss_address)],
    )
    assert 0 in accepted_miss
    miss_pulses = _sample_miss_pulses(wire)

    multi_addresses = (0x80072000, 0x80072040)
    accepted_multi, _ = accept_l1_many(
        wire,
        [
            _l2_miss_request(
                lane=lane,
                source=0xC3 + lane,
                address=address,
            )
            for lane, address in enumerate(multi_addresses)
        ],
    )
    assert set(accepted_multi) == {0, 1}
    multi_pulses = _sample_miss_pulses(wire)

    compare_all(ut_check, (
        ("M-STAT-MISS-HIT", 0, sum(hit_pulses)),
        ("M-STAT-MISS-MISS", True, bool(sum(miss_pulses))),
        ("M-STAT-MISS-OR", (1, True), (
            max(multi_pulses, default=0),
            bool(sum(multi_pulses)),
        )),
    ))
