"""Controlled L3 first-request comparison against the E.b no-P-Credit rule."""

import pytest

from suites.cache.l2.testbenches.l2top.checker import check_first_request_retry, check_stash_first_request
from suites.cache.l2.testbenches.l2top.env import replay_public_inputs
from suites.cache.l2.testbenches.l2top.env.chi_coherence import StashFirstRequestMonitor
from .test_chi_coherence_replay import bound_outer_projection
from .test_chi_nested_cmo import FULL_LINK_BALANCES


@pytest.mark.parametrize(("variant", "vector_sha", "fst_sha"), [
    pytest.param("idle", "d260440d471339eebfda814cb5e6e92c3bdb5ed932bf5e19063d55096c630ed4",
                 "8e35d8dad2bc160d169978ccda7adf3aa20af46ab9eef11872f52479c3381659", id="idle"),
    pytest.param("one", "7218db1d72b2acd3d76ea63598484a8442780d000bc2ccbff35a74957d765be7",
                 "318496b568bc029d9ba6537a9e245c1ccafaed18cf252e690aa4bed84b00af41", id="one"),
])
def test_l3_stash_first_request(l2top_reset_asserted_before_first_eval, record_property, variant, vector_sha, fst_sha):
    edges = 1712
    changes = bound_outer_projection(
        "l3-stash-first-request-20261222", variant, vector_sha, fst_sha, edges, record_property,
    )
    dut = l2top_reset_asserted_before_first_eval
    monitor = StashFirstRequestMonitor(dut)
    replay_public_inputs(dut, changes, edges, monitor.sample)
    monitor.finish()
    assert not monitor.tl and not monitor.routes, "unexpected cache traffic"
    assert monitor.credits == FULL_LINK_BALANCES, ("stash six-link settlement", monitor.credits)
    retry = check_stash_first_request(monitor.chi, monitor.history, offered=variant == "one")
    if variant == "idle":
        return

    # Identity is separately checked; corrupt only the received Comp ID.
    malformed = list(monitor.chi)
    edge, channel, word = malformed[-1]
    malformed[-1] = (edge, channel, word ^ (1 << 26))
    with pytest.raises(AssertionError, match="stash matching Comp"):
        check_stash_first_request(malformed, monitor.history, offered=True)
    check_first_request_retry(1)
    with pytest.raises(AssertionError, match="first request AllowRetry"):
        check_first_request_retry(0)

    record_property("observed_allow_retry", retry)
    record_property("protocol_scope", "E.b first non-PrefetchTgt request; controlled HN without preallocated P-Credit")
    print(f"First StashOnceShared, no previous RXRSP, observed AllowRetry={retry}; CHI/TL and all slots settled")
    # A failing conditional protocol comparison remains a real FAIL. The
    # frozen product's potential private guarantee remains OPEN-PROTOCOL.
    check_first_request_retry(retry)
