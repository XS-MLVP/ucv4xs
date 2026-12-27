"""Check the clean/invalidate sequence and its separate dirty credit controls."""

from hashlib import sha256

import pytest

from suites.cache.l2.testbenches.l2top.checker import check_clean_snoop_chain, check_clean_snoop_txdat_credits
from suites.cache.l2.testbenches.l2top.env import replay_public_inputs
from suites.cache.l2.testbenches.l2top.env.chi_coherence import CleanSnoopMonitor
from .test_chi_coherence_replay import _flip_once, bound_outer_projection
from .test_chi_nested_cmo import FULL_LINK_BALANCES


CLEAN_CASES = (
    pytest.param("clean0", False, 1229,
                 "9decea07ed7d7113dbddc0156c6fc888219e6163b6b76e634f507e164285d6ca",
                 "27218350504a5f6a67b8783cf6adc8cfdfd9329064a1e72a2c486e3166b4de1f", id="clean0"),
    pytest.param("clean1", False, 1291,
                 "be1b7904dc839915a90fd9d73e3b1f56e7466924cc0e3dff152dfd4ee867d2b2",
                 "adfa919fc9403521ae2450950f519acc3c0ea4c6d45fa2237ee53fa35a5a1ddd", id="clean1"),
    pytest.param("dirty0", False, 1231,
                 "a22b37a94951ffb55174b05964593bc8b7e6a52df43428a0dae759716009d59c",
                 "d635aaf75aca7b0e1a752584ac426ffcf43ef94351bfdab7ba23a2a692f24216", id="dirty0"),
    pytest.param("dirty1", False, 1293,
                 "ff13b87cce813a2668b9e9809bc8aa92222ee4d31d4f6417576d2e09a5b065c3",
                 "4ddba179d03d1d561d1334d357f2f5b48c0730cc24373772a05991bf9f2be119", id="dirty1"),
    pytest.param("dirty0", True, 1231,
                 "365b5906e667b888e96e319aeec1ead44fd4dc47e03a4537d54dddb197aed22b",
                 "c02e76dcc88f055f16979141818020413a5ce121efabf66e854d2d4f7de866cd", id="dirty0-replenish"),
    pytest.param("dirty1", True, 1293,
                 "417f375afd24acbdb5bf66d72d356d27681f9aa6dd84d071bc62716d6bc02439",
                 "d71d4d2b295761ad824a6a98b53e922b9ddebdd86725fddf5c10d7a1d1be766f", id="dirty1-replenish"),
)


@pytest.mark.parametrize(("variant", "replenish", "edges", "vector_sha", "fst_sha"), CLEAN_CASES)
def test_clean_snoop_invalidate(l2top_reset_asserted_before_first_eval, record_property,
                                variant, replenish, edges, vector_sha, fst_sha):
    package = ("chi-clean-credit-return-20261222" if replenish
               else "chi-clean-shared-invalidate-20261222")
    changes = bound_outer_projection(package, variant, vector_sha, fst_sha, edges, record_property)
    dut = l2top_reset_asserted_before_first_eval
    monitor = CleanSnoopMonitor(dut)
    replay_public_inputs(dut, changes, edges, monitor.sample)
    monitor.finish()
    dirty = variant.startswith("dirty")
    chain = variant.endswith("1")

    def check(events):
        check_clean_snoop_chain(
            monitor.tl, events, monitor.b_inner, monitor.b_outer, monitor.c_inner, monitor.c_outer,
            chain=chain, dirty=dirty,
        )

    check(monitor.chi)
    balance = check_clean_snoop_txdat_credits(monitor.dat_credits, dirty=dirty, replenish=replenish)
    expected = {**FULL_LINK_BALANCES, "tx_dat": balance}
    assert monitor.credits == expected, ("clean snoop link credits", monitor.credits, expected)

    # Flip the MSHR response identity without changing the accepted snoop or peer credits.
    if dirty:
        with pytest.raises(AssertionError, match="SnpRespData identity/state/data/check"):
            check(_flip_once(monitor.chi, "tx_dat", 65))
    else:
        rsp = list(monitor.chi)
        index = next(i for i, (_, channel, word) in enumerate(rsp)
                     if channel == "tx_rsp" and ((word >> 38) & 0x1f) == 1)
        edge, channel, word = rsp[index]
        rsp[index] = (edge, channel, word ^ (1 << 54))
        with pytest.raises(AssertionError, match="clean snoop RSP identity/state"):
            check(rsp)
    if replenish:
        with pytest.raises(AssertionError, match="TXDAT replenishment timing"):
            check_clean_snoop_txdat_credits(
                [event for event in monitor.dat_credits if event[0] != 1133],
                dirty=True, replenish=True,
            )
    # Compare the complete accepted-event trace of each original and replenished pair.
    trace = (monitor.tl, monitor.chi, monitor.b_inner, monitor.b_outer, monitor.c_inner, monitor.c_outer)
    digest = sha256(repr(trace).encode()).hexdigest()
    record_property("transaction_trace_sha256", digest)
    record_property("txdat_balance", balance)
    print(f"{variant}, replenish={replenish}: TXDAT balance {balance}, one final same-address cold Get, "
          f"transaction trace SHA-256 {digest}")
