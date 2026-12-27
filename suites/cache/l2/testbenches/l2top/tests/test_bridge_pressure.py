"""Back-to-back MMIO bridge transfer window and bounded backpressure."""

import pytest
from ..env import replay_public_inputs
from ..env.mmio_bridge import OrderedMmioOverlapDriver, OrderedMmioOverlapMonitor
from ..coverage import L2TopCoverage


def _check_bridge_comparisons(ut_check, checks, *, coverage=None, records=None):
    failures = []
    for index, (matrix_id, expected, actual) in enumerate(checks):
        try:
            ut_check(matrix_id, expected=expected, actual=actual)
        except Exception as exc:
            failures.append(exc)
        for checkpoint, case in (records or {}).get(index, ()):
            coverage.record_comparison(
                checkpoint, case, metadata={"matrix_id": matrix_id},
            )
    if failures:
        raise failures[0]


@pytest.mark.scenario("S-MMIO-BRIDGE")
def test_mmio_bridge_consecutive_backpressure(
    l2top_reset_asserted_before_first_eval, record_property, ut_check,
):
    from .test_chi_coherence_replay import bound_outer_projection
    from .test_chi_nested_cmo import FULL_LINK_BALANCES

    formal_coverage = L2TopCoverage(capture=True)
    changes = bound_outer_projection(
        "mmio-bridge-ordered-20261222", "late",
        "dbbc02593d99a51b286f5416fb8e54fbc8a77e5bc4ada7b569a26297c4e7679d",
        "b4d2eb061c7e458cbded83bc257bcf6ab25c9937f29b5f0de82d557f5471276b",
        1222, record_property,
    )
    startup = {edge: pins for edge, pins in changes.items() if edge < 1062}
    dut = l2top_reset_asserted_before_first_eval
    monitor = OrderedMmioOverlapMonitor(dut)
    addresses = tuple(0x80200000 + 0x28 * index for index in range(17))
    driver = OrderedMmioOverlapDriver(
        monitor, addresses,
        back_to_back=True, hold_outer_d=(1074, 1170),
        unique_sources=True, overflow_immio=True,
    )
    keys = (
        "opcode", "param", "size", "source", "address",
        "user_memBackType_MM", "user_memPageType_NC", "mask", "data", "corrupt",
    )
    response_keys = ("opcode", "size", "source", "param", "sink", "denied", "corrupt")
    immio_d = []

    def observe(edge, read):
        monitor.sample(edge, read)
        if (read("auto_inner_i_mmio_buffer_in_d_valid")
                and read("auto_inner_i_mmio_buffer_in_d_ready")):
            immio_d.append((edge, {
                key: read("auto_inner_i_mmio_buffer_in_d_bits_" + key)
                for key in response_keys
            }))

    replay_public_inputs(dut, startup, 1800, observe, drive=driver.prepare)
    monitor.finish()

    local_a = [
        (edge, fields) for edge, ready, fields in monitor.requests["local"] if ready
    ]
    local_d = [
        (edge, fields)
        for edge, ready, fields in monitor.responses["local"][1] if ready
    ]
    outer_d = [
        (edge, fields)
        for edge, ready, fields in monitor.responses["outer"][1] if ready
    ]
    expected_a = (
        tuple(
            (4, 0, 3, source, address, 1, 1, 0xFF, 0, 0)
            for source, address in enumerate(addresses[:16])
        )
        + ((4, 0, 3, 0x10, addresses[16], 1, 1, 0xFF, 0, 0),)
    )
    expected_local_d = tuple(sorted(
        (1, 3, source, 0, 0, 0, 0)
        for source in (*range(16), 0x10)
    ))
    expected_outer_d = tuple(
        (1, 3, source, 0, 0, 0, 0) for source in range(16)
    )
    expected_immio_d = ((1, 3, 0, 0, 0, 0, 0),)
    accepted_edges = tuple(edge for edge, _ in local_a)
    consecutive = any(
        accepted_edges[index + 1] == accepted_edges[index] + 1
        for index in range(len(accepted_edges) - 1)
    )
    bridge_backpressured = (
        any(not ready for _, ready, _ in monitor.requests["local"])
        or any(not ready for _, ready, _ in monitor.responses["local"][1])
    )
    actual_local_d = tuple(sorted(
        tuple(fields[key] for key in response_keys) for _, fields in local_d
    ))
    actual_outer_d = tuple(sorted(
        tuple(fields[key] for key in response_keys) for _, fields in outer_d
    ))
    actual_immio_d = tuple(
        tuple(fields[key] for key in response_keys) for _, fields in immio_d
    )
    coverage_fields = (
        "opcode", "param", "size", "source", "address",
        "mm", "nc", "mask", "data", "corrupt",
    )
    _check_bridge_comparisons(ut_check, (
        ("M-MMIO-BRIDGE-A", (expected_a, True), (
            tuple(tuple(fields[key] for key in keys) for _, fields in local_a),
            consecutive,
        )),
        ("M-MMIO-BRIDGE-RESP", (
            expected_local_d, expected_outer_d, expected_immio_d,
            True, True, FULL_LINK_BALANCES,
        ), (
            actual_local_d, actual_outer_d, actual_immio_d,
            bridge_backpressured,
            len(local_a) == len(local_d) == len(addresses)
            and len(outer_d) == 16 and len(immio_d) == 1,
            monitor.credits,
        )),
    ), coverage=formal_coverage, records={
        0: tuple(
            ("CK-MMIO-BRIDGE", f"payload_{field}") for field in coverage_fields
        ),
        1: (
            ("CK-MMIO-BRIDGE", "response_response_by_source"),
            ("CK-MMIO-BRIDGE", "response_response_once"),
        ),
    })
    for case in (
        "progress_backpressured",
        "progress_consecutive_accepted",
        "progress_response_complete",
    ):
        formal_coverage.record_comparison(
            "CK-MMIO-BRIDGE", case,
            metadata={"matrix_id": "M-MMIO-BRIDGE-RESP"},
        )
