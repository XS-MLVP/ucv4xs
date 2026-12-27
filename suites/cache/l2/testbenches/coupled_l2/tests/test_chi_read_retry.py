"""Directed CHI read retries with a controlled HN and independent ledgers."""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.coupled_l2.checker import check_read_retry
from suites.cache.l2.testbenches.coupled_l2.coverage import CoupledL2Coverage, Observation, SamplePhase
from suites.cache.l2.testbenches.coupled_l2.env.cache_replay import CacheReplay
from suites.cache.l2.testbenches.coupled_l2.model import CONTROLLED_HN_LINE, GetExpectation


_CASES = (
    pytest.param(
        1, 10, False, "ack",
        "0374894cc017ff9d2375c2609c6eeebff105b92babc2fcc7d2158e2318174d4f",
        "915d56989a4c38f1e39601a951ce8d23eea8764f6db25413fc3eb134fcf49b5d",
        id="ack",
    ),
    pytest.param(
        1, 10, True, "grant",
        "4774053d71d6ea5ff6a480b7a2eccab712d36da20ad0c154aaa246fd48185515",
        "8e2c6e092e48b36a87f2a7803b170ed0a415908ab9ea79b24cc81a36e8d275ed",
        id="grant",
    ),
    pytest.param(
        0, 0, False, "zero",
        "c6110d2d84e1245b5d957cad520038e59f5ed124e2b6c1e5331db64054c587a0",
        "0edfa43f4d2650087b130d51aa4a9928a9c20ab202509b9e13725ca3cbd67cd8",
        id="zero",
    ),
    pytest.param(
        3, 15, True, "last",
        "ffc7e42817e92fe9d9ac53c3f252b856fc8e26660549ace8055eae6cbf2b67c8",
        "9664a79894fe84d1f29666197a91eae0c3876a1fff4b0c69d2fe9745cf7f209c",
        id="last",
    ),
)


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.parametrize("bank,credit_type,grant_first,case,projection,parent", _CASES)
def test_chi_read_retry(coupled_l2_native_dut, record_property, bank, credit_type, grant_first,
                        case, projection, parent):
    line = GetExpectation(0x80000000 + (bank << 6), CONTROLLED_HN_LINE)
    replay = CacheReplay(
        coupled_l2_native_dut, "chi-read-retry-20261222", 1312,
        {"SHA256SUMS": "d6cce5515d45ec9aab79c3211e64f25da44ead108d2349f59c8529c7c83f1b2d",
         f"{case}/inner.json": projection},
        projection_source=parent, check_links=True,
    )
    # CoupledL2.sv connects arbiter out-valid directly to queue deq-ready.
    pins = replay.internal((
        "pCrdQueue_s3.io_deq_ready",
        "pCrdQueue_s3.io_deq_valid",
        "pCrdQueue_s3.io_deq_bits_srcID",
        "pCrdQueue_s3.io_deq_bits_pCrdType",
    ))
    consumed = []

    def observe(edge):
        ready, valid, src, kind = replay.sample(pins)
        if ready:
            consumed.append((edge, valid, src, kind))

    replay.run((observe,))
    check_read_retry(replay.tl, replay.chi, consumed, line, credit_type, grant_first)
    replay.check_link_drain()
    assert replay.edge_count - 1 - max(replay.tl[-1].edge, replay.chi[-1][0]) >= 32

    # Controls mutate copies of accepted events. The DUT receives legal traffic.
    ack_index, grant_index = (2, 1) if grant_first else (1, 2)
    fields = (
        (0, 122, "initial REQ"),
        (0, 125, "initial REQ"),
        (ack_index, 15, "RetryAck"),
        (ack_index, 26, "RetryAck"),
        (ack_index, 66, "RetryAck"),
        (grant_index, 4, "PCrdGrant"),
        (grant_index, 15, "PCrdGrant"),
        (grant_index, 26, "PCrdGrant"),
        (grant_index, 66, "PCrdGrant"),
        (3, 4, "reissue REQ"),
        (3, 122, "reissue REQ"),
        (3, 125, "reissue REQ"),
        (3, 72, "preserved REQ"),
        (4, 130, "response/payload"),
        (5, 79, "identity"),
        (5, 65, "identity"),
        (5, 386, "response/payload"),
        (6, 26, "CompAck"),
    )
    for index, bit, diagnostic in fields:
        changed = replay.chi.copy()
        edge, channel, word = changed[index]
        changed[index] = edge, channel, word ^ (1 << bit)
        with pytest.raises(AssertionError, match=diagnostic):
            check_read_retry(replay.tl, changed, consumed, line, credit_type, grant_first)

    without_grant = replay.chi[:grant_index] + replay.chi[grant_index + 1:]
    with pytest.raises(AssertionError, match="event sequence"):
        check_read_retry(replay.tl, without_grant, consumed, line, credit_type, grant_first)
    early_retry = replay.chi.copy()
    early_retry[3] = (early_retry[2][0], *early_retry[3][1:])
    with pytest.raises(AssertionError, match="retry prerequisites"):
        check_read_retry(replay.tl, early_retry, consumed, line, credit_type, grant_first)
    with pytest.raises(AssertionError, match="dequeue count"):
        check_read_retry(replay.tl, replay.chi, consumed * 2, line, credit_type, grant_first)
    corrupt_d = [*replay.tl[:-1], replace(
        replay.tl[-1], fields={**replay.tl[-1].fields, "data": line.data[0]}
    )]
    with pytest.raises(AssertionError, match="AccessAckData beat 1 data"):
        check_read_retry(corrupt_d, replay.chi, consumed, line, credit_type, grant_first)

    coverage = CoupledL2Coverage()
    for scenario, outcome, edge, tap in (
        ("SC-CHI-RETRY", "matching_waiter", consumed[0][0], "checked matched PCrdGrant dequeue"),
        ("SC-CHI-RETRY", "protocol_credit_consumed", consumed[0][0], "checked pCrdQueue_s3 dequeue"),
        ("SC-CHI-RETRY", "retried", replay.chi[3][0], "checked reissue identity and permission"),
        ("SC-CHI-TXN", "multiple_segments", replay.chi[5][0], "checked two CompData beats and Get delivery"),
        ("SC-CHI-TXN", "terminal_ack", replay.chi[6][0], "checked CompAck DBID and endpoint"),
        ("SC-L1-D-BEATS", "data_first", replay.tl[1].edge, "checked Get first AccessAckData"),
        ("SC-L1-D-BEATS", "data_last", replay.tl[2].edge, "checked Get last AccessAckData"),
        ("SC-L1-D-ERROR", "normal", replay.tl[2].edge, "checked Get denied/corrupt and data"),
    ):
        coverage.sample(Observation(scenario, outcome, edge, SamplePhase.RISE, tap))
    for edge, channel, _ in replay.chi:
        coverage.sample(Observation(
            "SC-CHI-LINK", "tx_with_credit" if channel.startswith("tx_") else "rx_with_credit",
            edge, SamplePhase.RISE, f"checked {channel} flit with prior link credit and pend",
        ))
    replay.record(record_property)
    record_property("checked_credit_dequeue_and_controls", f"{consumed[0]}; 22")


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
def test_retry_receive_credit_overlap(coupled_l2_native_dut, record_property):
    """Adjacent, legal RetryAck and PCrdGrant with simultaneous link credit return."""
    from suites.cache.l2.testbenches.coupled_l2.checker import check_receive_credit
    from suites.cache.l2.testbenches.coupled_l2.env.cache_replay import retime_receive_inputs

    line = GetExpectation(0x80000040, CONTROLLED_HN_LINE)
    replay = CacheReplay(
        coupled_l2_native_dut, "chi-read-retry-20261222", 1312,
        {"SHA256SUMS": "d6cce5515d45ec9aab79c3211e64f25da44ead108d2349f59c8529c7c83f1b2d",
         "ack/inner.json": "0374894cc017ff9d2375c2609c6eeebff105b92babc2fcc7d2158e2318174d4f"},
        projection_source="915d56989a4c38f1e39601a951ce8d23eea8764f6db25413fc3eb134fcf49b5d",
        check_links=True,
    )
    schedule = (1080, 1081)
    original = retime_receive_inputs(replay, "rx_rsp", schedule)
    assert tuple(edge for edge, _ in original) == (1080, 1101)
    prefix = "linkMonitor.LCredit2Decoupled_rxrsp."
    pins = replay.internal(tuple(prefix + name for name in (
        "lcreditPool", "lcreditInflight", "lcreditOut",
    )))
    dequeue = replay.internal((
        "pCrdQueue_s3.io_deq_ready", "pCrdQueue_s3.io_deq_valid",
        "pCrdQueue_s3.io_deq_bits_srcID", "pCrdQueue_s3.io_deq_bits_pCrdType",
    ))
    samples, consumed = [], []

    def observe(edge):
        samples.append((edge, *replay.sample(pins),
                        replay.value("io_lcreditCHI_rx_rsp_flitv"),
                        replay.value("io_lcreditCHI_rx_rsp_lcrdv")))
        ready, valid, source, kind = replay.sample(dequeue)
        if ready:
            consumed.append((edge, valid, source, kind))

    replay.run((observe,))
    replay.check_link_drain()
    check_read_retry(replay.tl, replay.chi, consumed, line, 10, False)
    overlap = check_receive_credit(samples, schedule, require_overlap=True, capacity=15, channel="RSP")
    with pytest.raises(AssertionError, match="RSP credit simultaneous"):
        check_receive_credit(samples, schedule, require_overlap=False, capacity=15, channel="RSP")
    changed = replay.chi.copy()
    edge, channel, word = changed[2]
    changed[2] = (edge, channel, word ^ (1 << 66))
    with pytest.raises(AssertionError, match="PCrdGrant"):
        check_read_retry(replay.tl, changed, consumed, line, 10, False)
    replay.record(record_property)
    record_property("derived_rsp_send_edges", schedule)
    record_property("rsp_credit_overlap_edges", overlap)
