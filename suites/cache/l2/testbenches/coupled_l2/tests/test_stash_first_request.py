"""Minimal controlled L3 stash transport and conditional CHI first-request review."""

import pytest

from suites.cache.l2.testbenches.coupled_l2.checker import check_stash_first_request
from suites.cache.l2.testbenches.coupled_l2.env.cache_replay import CacheReplay


VECTORS = {
    "one": (
        "5d2392fed44fa6a1f7099b153c58a72815bfa1b727d2606021379fd6b24a55ae",
        "7218db1d72b2acd3d76ea63598484a8442780d000bc2ccbff35a74957d765be7",
        "318496b568bc029d9ba6537a9e245c1ccafaed18cf252e690aa4bed84b00af41",
    ),
    "idle": (
        "03068d2dfa4fe9f7a1cadd6045623fc5ed93fdfbf5bf21572590a631ed802bcd",
        "d260440d471339eebfda814cb5e6e92c3bdb5ed932bf5e19063d55096c630ed4",
        "8e35d8dad2bc160d169978ccda7adf3aa20af46ab9eef11872f52479c3381659",
    ),
}
PREFIX = "prefetcher.stashPrefetcher."


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.parametrize("case", [
    "idle",
    pytest.param("one", marks=pytest.mark.uncertain(
        reason="E.b first request without allocated P-Credit requires AllowRetry=1; "
               "product no-retry or preallocation contract is unresolved.",
        reference="ut_project/docs/spec/design/coupled_l2.md#OPEN-009",
    )),
])
def test_stash_first_request(coupled_l2_native_dut, case, record_property):
    inner, outer, fst = VECTORS[case]
    replay = CacheReplay(
        coupled_l2_native_dut, "l3-stash-first-request-20261222", 1712,
        {"SHA256SUMS": "59e1c9444fa913320fc87ee3c2ff4849f84f4db4047c01464a04dd0e5d899151",
         f"{case}/inner.json": inner, f"{case}/outer.json": outer,
         f"{case}/cdp.fst": fst}, check_links=True,
    )
    offer = replay.internal(tuple(PREFIX + signal for signal in (
        "io_recv_addr_valid", "io_recv_addr", "io_recv_pf_en",
    )))
    slots = tuple(replay.internal(tuple(PREFIX + f"stashPrefetchEntries_{i}." + name
                                        for name in ("io_alloc_valid", "io_alloc_ready",
                                                     "io_alloc_bits_addr")))
                  for i in range(16))
    response = replay.internal(tuple(PREFIX + signal for signal in (
        "io_rxrsp_valid", "io_rxrsp_ready", "io_rxrsp_bits_txnID",
    )))
    request_path = tuple(replay.internal(tuple(prefix + "io_" + name for name in (
        "txreq_valid", "txreq_bits_opcode", "txreq_bits_addr", "txreq_bits_allowRetry",
    ))) for prefix in (PREFIX,))
    offers, allocations, responses, local_requests = [], [], [], []

    def observe(edge):
        valid, address, enabled = replay.sample(offer)
        if valid:
            offers.append((edge, address, enabled))
        for index, pins in enumerate(slots):
            valid, ready, address = replay.sample(pins)
            if valid and ready:
                allocations.append((edge, index, address))
        valid, ready, tid = replay.sample(response)
        if valid and ready:
            responses.append((edge, tid))
        for pins in request_path:
            valid, opcode, address, retry = replay.sample(pins)
            if valid:
                local_requests.append((edge, opcode, address, retry))

    replay.run((observe,))
    terminal = tuple(replay.sample(pins)[1] for pins in slots)
    assert not replay.tl, ("Stash isolated TL events", replay.tl)
    assert replay.credits == {
        "tx_req": 4, "rx_dat": 15, "tx_rsp": 4,
        "rx_rsp": 15, "tx_dat": 4, "rx_snp": 4,
    }
    replay.check_link_drain()
    issue = case == "one"
    retry = check_stash_first_request(
        offers, replay.chi, allocations, responses, terminal, issue=issue)
    replay.record(record_property)
    if issue:
        edge = replay.chi[0][0]
        assert local_requests == [(edge - 1, 0x22, 0x80200000, retry)]
        # Maintain the conditional protocol expectation independent of RTL.
        # No earlier RXRSP, no preallocated credit in the controlled peer.
        # Product integration must still confirm the contract.
        record_property("conditional_Eb_initial_AllowRetry_expected", 1)
        record_property("observed_initial_AllowRetry", retry)
        record_property("conditional_Eb_initial_AllowRetry_match", retry == 1)
        assert replay.edge_count - responses[0][0] > 32

        for bit in (26, 62, 72):
            bad = replay.chi.copy()
            tick, channel, word = bad[0]
            bad[0] = (tick, channel, word ^ (1 << bit))
            with pytest.raises(AssertionError, match="Stash first request"):
                check_stash_first_request(offers, bad, allocations, responses, terminal, issue=True)
        with pytest.raises(AssertionError, match="Stash CHI sequence"):
            check_stash_first_request(offers, replay.chi[:-1], allocations, responses,
                                      terminal, issue=True)
        with pytest.raises(AssertionError, match="Stash restored response ID"):
            check_stash_first_request(offers, replay.chi, allocations,
                                      [(responses[0][0], 1)], terminal, issue=True)
    else:
        assert not local_requests
