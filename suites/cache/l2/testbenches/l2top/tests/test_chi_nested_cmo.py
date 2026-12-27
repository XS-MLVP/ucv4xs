"""Compare bounded CHI CMO nesting and SNP credit timing against independent expectations."""

from hashlib import sha256

import pytest

from suites.cache.l2.testbenches.l2top.checker import (
    check_cmo_nested_chi,
    check_cmo_nested_mshr,
    check_cmo_nested_tl,
    check_cold_snoop_credit,
)
from suites.cache.l2.testbenches.l2top.env import replay_public_inputs
from suites.cache.l2.testbenches.l2top.env.chi_coherence import NestedCmoMonitor, SnoopCreditMonitor
from .test_chi_coherence_replay import bound_outer_projection


FULL_LINK_BALANCES = {
    "rx_snp": 4, "rx_dat": 15, "rx_rsp": 15,
    "tx_req": 4, "tx_dat": 4, "tx_rsp": 4,
}

NESTED_CASES = (
    pytest.param(False, "same",
                 "74d0d061b178d59a4df3f9e6b5bdd06e47006acbc0c812ddc54f27ac7baff6a9",
                 "2c3744a00685d6bb369a46de366ebf6fe8b0257566291e0eb08dde0a1aff1bc7", id="flush-same"),
    pytest.param(False, "diff",
                 "81b8ed52209973f51759822fabf605d9969cf4a04774627b675e6894e3e7d037",
                 "9119e13f7df0f7646cb3842836ab0ad725ae7a4258436257ffbfb8742b5e049c", id="flush-diff"),
    pytest.param(True, "same",
                 "cbad26f699bae1a88683f57b9a7dd3160b96d84ad602d8eb7020d350f3b0417c",
                 "a876069f5edfc563551b093ec5f1ac8dca4215880b84c1b203698abbfb3e1c13", id="clean-same"),
    pytest.param(True, "diff",
                 "5b2de1b904ab7ab0f60bd01db19db179051ac1be819279150ebc9d8774c052f4",
                 "056108c521155d114db2cb35a7505c0334fb0bf620aa85796d4aa815136d8be2", id="clean-diff"),
)
CREDIT_CASES = (
    pytest.param(2,
                 "7666d619091de5e530953bc1266509cce34398db7165e27e206a0b402639e50d",
                 "21da699a296c669b9c778f550f90ce8f2082a305a271ed05a95992c85d073b88", id="gap2"),
    pytest.param(3,
                 "2400aea3ed50ef195b4ba016cb1a9b7b996a3376072cd29c6caff3b48e4d2db6",
                 "b621dc5acb28287d903d22aa379ae07733626e1525527342db84bd27a3886261", id="gap3"),
)


@pytest.mark.parametrize(("clean", "side", "vector_sha", "fst_sha"), NESTED_CASES)
def test_nested_cmo(l2top_reset_asserted_before_first_eval, record_property, clean, side, vector_sha, fst_sha):
    package = "chi-cmo-writeclean-nest-20261222" if clean else "chi-cmo-snp-nest-20261222"
    same = side == "same"
    changes = bound_outer_projection(package, side, vector_sha, fst_sha, 1209, record_property)
    dut = l2top_reset_asserted_before_first_eval
    monitor = NestedCmoMonitor(dut)
    replay_public_inputs(dut, changes, 1209, monitor.sample)
    monitor.finish()
    assert monitor.credits == FULL_LINK_BALANCES, ("CMO link credit completion", monitor.credits)

    # The controlled L1 writes the digest of each beat's address before releasing T.
    pa = 0x80200000
    payload = tuple(int.from_bytes(sha256((pa + 32 * beat).to_bytes(8, "little")).digest(), "little")
                    for beat in range(2))
    assert payload[0] != payload[1]
    tl_edges = check_cmo_nested_tl(monitor.tl, clean=clean, payload=payload)

    def check_chi(events):
        check_cmo_nested_chi(events, tl_edges, clean=clean, same=same, payload=payload)

    check_chi(monitor.chi)
    check_cmo_nested_mshr(monitor.nested, clean=clean, same=same)
    incorrect = list(monitor.chi)
    index = max(i for i, (_, channel, _) in enumerate(incorrect) if channel == "tx_dat")
    edge, channel, word = incorrect[index]
    incorrect[index] = (edge, channel, word ^ (1 << 98))
    with pytest.raises(AssertionError, match="CopyBackWrData identity/data/check"):
        check_chi(incorrect)

    delivery = 1101 if same else 1099
    corrupted = {edge: {**sample, "rx": sample["rx"].copy()} for edge, sample in monitor.nested.items()}
    corrupted[delivery]["rx"]["io_task_bits_snpHitRelease"] ^= 1
    with pytest.raises(AssertionError, match="CMO address match"):
        check_cmo_nested_mshr(corrupted, clean=clean, same=same)
    if same:
        with pytest.raises(AssertionError, match="CMO nested direction"):
            check_cmo_nested_mshr(monitor.nested, clean=not clean, same=True)
    print(f"{package} {side}: 2 GrantData, 2 ReleaseData, 2 CopyBack, one CBOAck, "
          f"snoop {'data twice' if same else 'status once'}, link balances {dict(monitor.credits)}")


@pytest.mark.parametrize(("gap", "vector_sha", "fst_sha"), CREDIT_CASES)
def test_cold_snoop_credit_pair(l2top_reset_asserted_before_first_eval, record_property, gap, vector_sha, fst_sha):
    changes = bound_outer_projection(
        "chi-rxsnp-credit-pair-20261222", f"gap{gap}", vector_sha, fst_sha, 1172, record_property,
    )
    dut = l2top_reset_asserted_before_first_eval
    monitor = SnoopCreditMonitor(dut)
    replay_public_inputs(dut, changes, 1172, monitor.sample)
    monitor.finish()
    assert not monitor.tl, ("unexpected TileLink traffic in cold SNP history", monitor.tl)
    assert monitor.credits == FULL_LINK_BALANCES, ("cold snoop link credit completion", monitor.credits)
    check_cold_snoop_credit(monitor.chi, monitor.snoop_credit, gap=gap)

    corrupted = list(monitor.snoop_credit)
    edge, pins = corrupted[14]
    # Conflate the current internal return with its registered external indication.
    corrupted[14] = (edge, (*pins[:6], pins[5], *pins[7:]))
    with pytest.raises(AssertionError, match="snoop credit ledger"):
        check_cold_snoop_credit(monitor.chi, corrupted, gap=gap)
    print(f"gap{gap}: two accepted cold SNPs, two SnpResp_I, link balances {dict(monitor.credits)}")
