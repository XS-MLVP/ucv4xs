"""Pinned DefaultConfig L2Top refills and TLB responses from the December 14 and 15 replays."""

import hashlib
import json
from pathlib import Path

import pytest

from suites.cache.l2.testbenches.cdp_prefetcher.checker import ParentRetryHistory
from suites.cache.l2.testbenches.cdp_prefetcher.env.parent import replay_parent


_DIGESTS = {
    "positive-dual-miss": "8c36a572c6846cb919aec1da4cd971f3f0ee8f2c7e0569385dc489370accb8aa",
    "positive-miss": "c9b8aaef5f735f94dd82e8c6eb8fee1745e12fe5b23d56c5385514496ea2ef44",
    "cross": "548e748e7dfa5f1810fdcd549e36b688469988e4a4194180306ff7607d11d477",
    "plain-miss": "507c1dcddc2c559a1c4560705c6d411cddeee393ef08c9fa17749f72f29c7015",
    "cross-miss": "25da2ba2c046acb68e91e4caaa787ab30d13cc03d6830573ed232a08a6cb8210",
    "dual-miss": "6f604e68afefcf646824d2bf5af95c54ea1bb2807b07e1335e18dfd39717f9c8",
    "dual-reversed-miss": "4c31ab109350777c037765b33e02778b6d406f06737d13565f165ad761208633",
}
_PLAIN = 0x8000004080
_CROSS = 0x8000004FC0


_POSITIVE_DUAL_POINTERS = (0x7FFFFFFFCFC0, 0x7FFFFFFFC080)


def check_parent_retry(dut, name, pointers, miss, retained):
    raw = Path(__file__).with_name(name + ".json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == _DIGESTS[name]
    capture = json.loads(raw)
    assert tuple(capture["pointers"]) == pointers
    reset = 0
    for edge in range(10):
        reset = capture["changes"].get(str(edge), {}).get("reset", reset)
        assert reset == (edge < 9), ("parent reset", edge, reset)
    refill = capture["changes"]["3314"]
    assert refill["io_l2DetectTriggers_0_valid"] == 1
    assert refill["io_l2DetectTriggers_0_bits_data"] == sum(p << (64 * i) for i, p in enumerate(pointers))
    replay_parent(dut, capture, ParentRetryHistory(pointers, miss, retained))


@pytest.mark.scenario("SC-CDP-TLB-MAP", "SC-CDP-TLB-RETRY")
@pytest.mark.parametrize('cdp_prefetcher_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.parametrize("name,pointers,miss,retained", [
    pytest.param("cross", (_CROSS,), False, 0, id="cross"),
    pytest.param("plain-miss", (_PLAIN,), True, 0, id="plain-miss"),
    pytest.param("cross-miss", (_CROSS,), True, 4, id="cross-miss"),
    pytest.param("dual-miss", (_PLAIN, _CROSS), True, 16, id="dual-miss"),
    pytest.param("dual-reversed-miss", (_CROSS, _PLAIN), True, 0, id="dual-reversed-miss"),
    pytest.param("positive-miss", (0x7f8000004080,), True, 0, id="positive-miss"),
    pytest.param("positive-dual-miss", _POSITIVE_DUAL_POINTERS, True, 0, id="positive-dual-miss"),
])
def test_parent_retry(cdp_prefetcher_native_dut, name, pointers, miss, retained):
    check_parent_retry(cdp_prefetcher_native_dut, name, pointers, miss, retained)


@pytest.mark.scenario("SC-CDP-TLB-MAP", "SC-CDP-TLB-RETRY")
@pytest.mark.parametrize(
    'cdp_prefetcher_native_dut,cdp_prefetcher_registered_cdp',
    [
        pytest.param("parent_reset", 0, id="mode0"),
        pytest.param("parent_pre_eval_low", 0, id="mode0-pre-eval"),
        pytest.param("parent_reset", 1, id="mode1"),
    ],
    indirect=True,
)
def test_parent_startup_retry(cdp_prefetcher_native_dut):
    assert cdp_prefetcher_native_dut.GetXClock().GetHalfTick() == 0
    check_parent_retry(cdp_prefetcher_native_dut, "positive-dual-miss", _POSITIVE_DUAL_POINTERS, True, 0)
