"""Check slice-to-global performance mapping and two-cycle registration."""

from __future__ import annotations

import pytest

from suites.cache.l2.testbenches.coupled_l2.coverage import CoupledL2Coverage

from suites.cache.l2.testbenches.coupled_l2.env.chi_wire import DAT_PREFIX, bits, rx_dat_flit
from suites.cache.l2.testbenches.coupled_l2.env.scenario_support import (
    accept_l1_many,
    compare_all,
    expected_line_words,
    grant_tx_req,
    grant_tx_rsp,
    l1_get,
    prepare_wire,
)


_BASE_BY_SLICE = {0: 1, 1: 18, 2: 35, 3: 52}
_INTERNAL_PERF = {
    f"s{slice_id}_perf{local}":
        f"CoupledL2Dut_top.CoupledL2.slices_{slice_id}.io_perf_{local}_value"
    for slice_id in range(4)
    for local in (0, 1)
}


def _perf_indices():
    return (
        1, 2,
        *range(4, 20),
        *range(21, 37),
        *range(38, 54),
        *range(55, 69),
    )


def _record_sample(samples, sample):
    samples.append(dict(sample.before))


def _complete_miss_sampled(wire, request, words, perf_names, internal_names):
    accepted, _ = accept_l1_many(wire, [request])
    assert 0 in accepted
    tx_flit = grant_tx_req(wire, timeout_cycles=80)
    if tx_flit is None:
        raise TimeoutError("performance probe miss did not emit CHI request")

    txn_id = bits(tx_flit, 26, 12)
    requester = bits(tx_flit, 15, 11)
    samples = []
    for beat, payload in enumerate(words):
        flit = rx_dat_flit(
            txn_id=txn_id,
            opcode=4,
            src_id=2,
            tgt_id=requester,
            home_nid=2,
            resp=2,
            db_id=0,
            data_id=2 * beat,
            be=0xFFFFFFFF,
            data=payload,
        )
        sample = wire.tick(
            {
                f"{DAT_PREFIX}flitpend": 1,
                f"{DAT_PREFIX}flitv": 1,
                f"{DAT_PREFIX}flit": flit,
            },
            *perf_names,
            internal_names=internal_names,
        )
        _record_sample(samples, sample)
        wire.write({
            f"{DAT_PREFIX}flitpend": 0,
            f"{DAT_PREFIX}flitv": 0,
            f"{DAT_PREFIX}flit": 0,
        })
        sample = wire.tick(
            {},
            *perf_names,
            internal_names=internal_names,
        )
        _record_sample(samples, sample)

    lane = request.lane
    d_valid = f"auto_in_{lane}_d_valid"
    d_ready = f"auto_in_{lane}_d_ready"
    d_source = f"auto_in_{lane}_d_bits_source"
    wire.write({d_ready: 1})
    beats = 0
    for _ in range(120):
        sample = wire.tick(
            {},
            d_valid,
            d_ready,
            d_source,
            *perf_names,
            internal_names=internal_names,
        )
        _record_sample(samples, sample)
        if sample.before[d_valid] and sample.before[d_ready]:
            assert sample.before[d_source] == request.source
            beats += 1
            if beats == 2:
                break
    if beats != 2:
        raise TimeoutError("performance probe miss did not complete D data")

    assert grant_tx_rsp(wire, timeout_cycles=80) is not None
    for _ in range(12):
        sample = wire.tick(
            {},
            *perf_names,
            internal_names=internal_names,
        )
        _record_sample(samples, sample)
    return samples


@pytest.mark.parametrize("coupled_l2_native_dut", ["parent_reset"], indirect=True)
@pytest.mark.scenario("S-STAT-PERF-MAP")
def test_perf_slice_mapping_and_no_event_hold(coupled_l2_native_dut, ut_check):
    wire = prepare_wire(coupled_l2_native_dut, node_id=0x81)
    wire.bind_internal(_INTERNAL_PERF)
    internal_names = tuple(_INTERNAL_PERF)
    perf_indices = _perf_indices()
    perf_names = tuple(f"io_perf_{index}_value" for index in perf_indices)
    mapped_pairs = {
        slice_id: (
            f"io_perf_{base}_value",
            f"io_perf_{base + 1}_value",
        )
        for slice_id, base in _BASE_BY_SLICE.items()
    }
    all_pair_names = tuple(name for pair in mapped_pairs.values() for name in pair)

    rows = []
    for slice_id in range(4):
        address = 0x80080000 + 0x40 * slice_id
        request = l1_get(
            lane=slice_id,
            source=0xD0 + slice_id,
            address=address,
        )
        words = expected_line_words(address)
        samples = _complete_miss_sampled(
            wire,
            request,
            words,
            perf_names,
            internal_names,
        )
        event_index = next(
            (
                index for index, sample in enumerate(samples)
                if sample[f"internal:s{slice_id}_perf0"]
                or sample[f"internal:s{slice_id}_perf1"]
            ),
            None,
        )
        target0, target1 = mapped_pairs[slice_id]
        other_pairs = tuple(
            name for name in all_pair_names if name not in (target0, target1)
        )
        event_found = event_index is not None
        if event_found and event_index + 2 < len(samples):
            at_plus1 = (
                samples[event_index + 1][target0],
                samples[event_index + 1][target1],
            )
            at_plus2 = (
                samples[event_index + 2][target0],
                samples[event_index + 2][target1],
            )
            others_at_plus2 = tuple(
                samples[event_index + 2][name] for name in other_pairs
            )
        else:
            at_plus1 = ()
            at_plus2 = ()
            others_at_plus2 = ()
        rows.append((
            "M-STAT-PERF-MAP",
            (True, (0, 0), (1, 1), (0,) * len(other_pairs)),
            (event_found, at_plus1, at_plus2, others_at_plus2),
        ))

    baseline = tuple(wire.value(name) for name in perf_names)
    no_event_ok = True
    for _ in range(16):
        sample = wire.tick({}, *perf_names)
        no_event_ok &= all(
            sample.before[name] == expected
            for name, expected in zip(perf_names, baseline, strict=True)
        )
    rows.append(("M-STAT-PERF-NOEVT", True, no_event_ok))
    compare_all(ut_check, tuple(rows))
    if no_event_ok and len(baseline) == 64:
        coverage = CoupledL2Coverage()
        coverage.sample_matrix(
            "M-STAT-PERF-QUIET", cycle=wire.cycle - 1,
            tap="io_perf_*_value across all 64 mapped ports for 16 idle edges",
        )
