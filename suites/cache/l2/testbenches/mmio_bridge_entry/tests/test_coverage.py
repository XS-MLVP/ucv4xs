"""Self-checks for functional coverage sampling without DUT credit."""

import pytest

from suites.cache.l2.testbenches.mmio_bridge_entry.coverage import (
    ACTIVE_CHECKPOINT_SCENARIOS,
    CoverGroupDef,
    CoverageMonitor,
    GROUP_CHECKPOINTS,
    GROUPS,
    OPEN_CHECKPOINTS,
)


def snapshot(**changed):
    pins = dict.fromkeys((
        "reset",
        "io_id",
        "io_req_valid",
        "io_req_ready",
        "io_req_bits_opcode",
        "io_req_bits_address",
        "io_req_bits_mask",
        "io_req_bits_corrupt",
        "io_req_bits_user_memBackType_MM",
        "io_req_bits_user_memPageType_NC",
        "io_resp_valid",
        "io_resp_ready",
        "io_resp_bits_opcode",
        "io_resp_bits_denied",
        "io_resp_bits_corrupt",
        "io_chi_tx_req_valid",
        "io_chi_tx_req_ready",
        "io_chi_tx_req_bits_allowRetry",
        "io_chi_tx_req_bits_pCrdType",
        "io_chi_tx_req_bits_txnID",
        "io_chi_tx_req_bits_opcode",
        "io_chi_tx_req_bits_size",
        "io_chi_tx_req_bits_addr",
        "io_chi_tx_req_bits_order",
        "io_chi_tx_req_bits_memAttr_device",
        "io_chi_tx_req_bits_memAttr_ewa",
        "io_chi_tx_dat_valid",
        "io_chi_tx_dat_ready",
        "io_chi_tx_dat_bits_be",
        "io_chi_tx_dat_bits_dataID",
        "io_chi_tx_dat_bits_respErr",
        "io_chi_tx_dat_bits_poison",
        "io_chi_tx_dat_bits_tgtID",
        "io_chi_tx_dat_bits_txnID",
        "io_chi_tx_dat_bits_traceTag",
        "io_chi_rx_rsp_valid",
        "io_chi_rx_rsp_bits_opcode",
        "io_chi_rx_rsp_bits_respErr",
        "io_chi_rx_rsp_bits_srcID",
        "io_chi_rx_rsp_bits_dbID",
        "io_chi_rx_rsp_bits_traceTag",
        "io_chi_rx_dat_valid",
        "io_chi_rx_dat_ready",
        "io_chi_rx_dat_bits_data",
        "io_chi_rx_dat_bits_dataCheck",
        "io_chi_rx_dat_bits_poison",
        "io_chi_rx_dat_bits_respErr",
        "io_pCrd_grant",
        "io_pCrd_query_valid",
        "io_pCrd_query_bits_pCrdType",
        "io_isRead",
        "io_waitOnReadReceipt",
    ), 0)
    pins.update(changed)
    return pins


def counts(monitor, group, point_name):
    report = monitor.groups[group].report()
    return next(
        item["counts"]
        for item in report["points"]
        if item["name"] == point_name
    )


@pytest.mark.selftest
def test_coverage_contract_and_traceability():
    monitor = CoverageMonitor(capture=False)
    assert tuple(monitor.groups) == (
        "G-INGRESS",
        "G-TXREQ",
        "G-RETURN",
        "G-CREDIT",
        "G-WRITE",
        "G-READ",
        "G-RESULT",
        "G-RESET",
    )
    assert all(isinstance(group, CoverGroupDef) for group in GROUPS)
    assert set(ACTIVE_CHECKPOINT_SCENARIOS) == {
        definition.description
        for group in GROUPS
        for definition in group.points
    }
    assert set(ACTIVE_CHECKPOINT_SCENARIOS).isdisjoint(OPEN_CHECKPOINTS)
    assert len(ACTIVE_CHECKPOINT_SCENARIOS) == 20
    assert len(OPEN_CHECKPOINTS) == 6
    assert set(GROUP_CHECKPOINTS) == set(monitor.groups)
    assert sum(
        len(scenarios)
        for scenarios in ACTIVE_CHECKPOINT_SCENARIOS.values()
    ) == 23

    for group in GROUPS:
        report = monitor.groups[group.name].report()
        assert report["goal"] == 100
        for definition in group.points:
            assert (definition.weight, definition.goal) == (1, 100)
            assert definition.description in ACTIVE_CHECKPOINT_SCENARIOS
        for definition in group.crosses:
            assert (definition.weight, definition.goal) == (1, 100)
    write_cross, = monitor.groups["G-WRITE"].report()["crosses"]
    assert len(write_cross["counts"]) == 8


@pytest.mark.selftest
def test_coverage_group_capture():
    monitor = CoverageMonitor(capture=False)
    before = snapshot(
        io_req_ready=1,
        io_req_valid=1,
        io_req_bits_opcode=4,
    )
    after = snapshot(io_isRead=1)
    monitor.sample_cycle(1, before, after, checked={"C-ENTRY"})
    expected = {"read": 1, "write_full": 0, "write_partial": 0}
    assert counts(monitor, "G-INGRESS", "request") == expected
    assert counts(monitor, "G-INGRESS", "entry_edge")["accepted"] == 1
    assert sum(
        counts(monitor, "G-INGRESS", "reserved_order").values()
    ) == 0

    controls = (
        (before | {"io_req_bits_opcode": 15}, after, {"C-ENTRY"}),
        (before | {"io_req_ready": 0}, after, {"C-ENTRY"}),
        (before, after, set()),
    )
    for sample_before, sample_after, checked in controls:
        control = CoverageMonitor(capture=False)
        control.sample_cycle(
            1,
            sample_before,
            sample_after,
            checked=checked,
        )
        assert sum(
            counts(control, "G-INGRESS", "request").values()
        ) == 0


@pytest.mark.selftest
@pytest.mark.parametrize("correct_be", [True, False])
def test_write_lane_mask_cross(correct_be):
    monitor = CoverageMonitor(capture=False)
    monitor.sample_cycle(
        1,
        snapshot(
            io_req_ready=1,
            io_req_valid=1,
            io_req_bits_opcode=1,
            io_req_bits_address=16,
            io_req_bits_mask=165,
        ),
        snapshot(),
        checked=set(),
    )
    monitor.sample_cycle(
        2,
        snapshot(
            io_chi_tx_req_valid=1,
            io_chi_tx_req_ready=1,
        ),
        snapshot(),
        checked=set(),
    )
    monitor.sample_cycle(
        3,
        snapshot(
            io_chi_rx_rsp_valid=1,
            io_chi_rx_rsp_bits_opcode=5,
        ),
        snapshot(io_chi_tx_dat_valid=1),
        checked=set(),
    )
    be = 165 << (16 if correct_be else 8)
    monitor.sample_cycle(
        4,
        snapshot(
            io_chi_tx_dat_valid=1,
            io_chi_tx_dat_ready=1,
            io_chi_tx_dat_bits_be=be,
        ),
        snapshot(io_resp_valid=1),
        checked={"C-TXDAT-BYTES"},
    )
    lane = counts(monitor, "G-WRITE", "write_lane")
    mask = counts(monitor, "G-WRITE", "write_mask")
    assert lane == {
        "lane_0": 0,
        "lane_1": 0,
        "lane_2": int(correct_be),
        "lane_3": 0,
    }
    assert mask == {"all": 0, "sparse": int(correct_be)}
    cross, = monitor.groups["G-WRITE"].report()["crosses"]
    assert len(cross["counts"]) == 8
    assert sum(cross["counts"].values()) == int(correct_be)


@pytest.mark.selftest
@pytest.mark.parametrize("receipt_effect", [True, False])
def test_receipt_and_data_share_one_edge(receipt_effect):
    monitor = CoverageMonitor(capture=False)
    monitor.sample_cycle(
        1,
        snapshot(
            io_req_valid=1,
            io_req_ready=1,
            io_req_bits_opcode=4,
            io_req_bits_address=24,
        ),
        snapshot(io_isRead=1),
        checked=set(),
    )
    monitor.sample_cycle(
        2,
        snapshot(
            io_chi_tx_req_valid=1,
            io_chi_tx_req_ready=1,
        ),
        snapshot(
            io_chi_rx_dat_ready=1,
            io_waitOnReadReceipt=1,
        ),
        checked=set(),
    )
    monitor.sample_cycle(
        3,
        snapshot(
            io_chi_rx_rsp_valid=1,
            io_chi_rx_rsp_bits_opcode=8,
            io_chi_rx_dat_valid=1,
            io_chi_rx_dat_ready=1,
            io_waitOnReadReceipt=1,
        ),
        snapshot(
            io_resp_valid=1,
            io_waitOnReadReceipt=int(not receipt_effect),
        ),
        checked={"C-RSP-RECEIPT"},
    )
    monitor.sample_cycle(
        4,
        snapshot(
            io_resp_valid=1,
            io_resp_ready=1,
            io_resp_bits_opcode=1,
        ),
        snapshot(io_req_ready=1),
        checked={"C-RSP-RECEIPT", "C-RXDAT-LANE"},
    )
    assert counts(monitor, "G-RETURN", "receipt_data_order") == {
        "before": 0,
        "same": int(receipt_effect),
        "after": 0,
    }
    assert counts(monitor, "G-RETURN", "receipt_consume_order") == {
        "before": int(receipt_effect),
        "same": 0,
        "after": 0,
    }
    assert counts(monitor, "G-READ", "read_lane")["lane_3"] == 1


@pytest.mark.selftest
@pytest.mark.parametrize("checked", [True, False])
def test_live_id_requires_checked_comparable_fields(checked):
    monitor = CoverageMonitor(capture=False)
    monitor.sample_cycle(
        1,
        snapshot(
            io_req_valid=1,
            io_req_ready=1,
            io_req_bits_opcode=4,
            io_req_bits_address=8,
        ),
        snapshot(io_isRead=1),
        checked=set(),
    )
    before = snapshot(
        io_id=0,
        io_chi_tx_req_valid=1,
        io_chi_tx_req_ready=0,
        io_chi_tx_req_bits_txnID=0,
        io_chi_tx_req_bits_opcode=4,
        io_chi_tx_req_bits_size=3,
        io_chi_tx_req_bits_addr=8,
        io_chi_tx_req_bits_allowRetry=1,
        io_chi_tx_req_bits_order=3,
        io_chi_tx_req_bits_memAttr_device=1,
    )
    after = before | {"io_id": 1, "io_chi_tx_req_bits_txnID": 1}
    monitor.sample_live_id(
        before,
        after,
        checked={"C-TXREQ-FIELDS"} if checked else set(),
    )
    assert counts(monitor, "G-TXREQ", "live_id") == {
        "rise": int(checked),
        "fall": 0,
    }


@pytest.mark.selftest
@pytest.mark.parametrize("qualified", [True, False])
def test_async_reset_sampling_is_gated_by_checked_qualification(qualified):
    monitor = CoverageMonitor(capture=False)
    before = snapshot(
        io_req_ready=0,
        io_chi_tx_req_valid=1,
        io_chi_tx_req_ready=0,
    )
    after = snapshot(reset=1, io_req_ready=1)
    if not qualified:
        after["io_isRead"] = 1
    monitor.sample_reset(
        before,
        after,
        checked={"C-RESET-LOCAL"} if qualified else set(),
    )
    assert counts(monitor, "G-RESET", "reset_history") == {
        "idle": 0,
        "txreq": int(qualified),
        "txdat": 0,
        "credit": 0,
        "receipt": 0,
        "response": 0,
    }
