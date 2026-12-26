"""Scenario tests for LoadUnitS2 prefetchTrain valid gating and bits fields."""

import pytest

from transactions import LoadUnitS2Request


def _apply(request, channel_updates):
    for channel, values in channel_updates.items():
        request = request.update_fields(channel, **values)
    return request


async def _settle(env, request, *, expect_valid=1):
    outcome = await env.offer(request)
    assert outcome.accepted is True
    assert outcome.uid == 0
    response = await env.receive(timeout_cycles=1)
    assert response.uid == 0
    assert response.cycle_index == 1
    assert response.valid == expect_valid
    assert response.completed is (expect_valid == 1)
    assert response.cancelled is (expect_valid == 0)
    assert response.input_identity == request.pipe_identity()
    result = await env.finish(timeout_cycles=4)
    assert result["ledger"] == {
        "offered": 1,
        "accepted": 1,
        "completed": expect_valid,
        "cancelled": 1 - expect_valid,
        "outstanding": 0,
    }
    assert result["cycles"] == 2
    assert result["scoreboard"].failed == 0
    return outcome, response


def _classification_and_exception(request):
    pipe = request.pipe_in
    pmp = request.channel("pmp")
    tlb_hit = (pipe["bits_tlbAccessResult"] >> 1) & 1
    fault = (
        pipe["bits_uop_exceptionVec_5"]
        | pipe["bits_uop_exceptionVec_13"]
        | pipe["bits_uop_exceptionVec_21"]
    )
    base = bool(tlb_hit and not fault)
    pbmt = pipe["bits_pbmt"]
    is_nc = bool(base and pbmt == 1)
    is_mmio = bool(base and (pbmt == 2 or (pbmt == 0 and pmp["mmio"])))
    is_uncache = is_nc or is_mmio
    exception = bool(
        any(
            pipe[f"bits_uop_exceptionVec_{bit}"]
            for bit in (3, 5, 6, 7, 13, 15, 19, 21, 23)
        )
    )
    return is_uncache, exception, int(tlb_hit)


@pytest.mark.scenario("S-TRAIN-VALID-GATE")
@pytest.mark.parametrize(
    "case_id,pipe_updates,channel_updates,expected_train_valid",
    [
        ("baseline-entrance5", {"bits_entrance": 0x20}, {}, 1),
        ("entrance6", {"bits_entrance": 0x40}, {}, 1),
        ("entrance5-or-6", {"bits_entrance": 0x60}, {}, 1),
        ("valid-low", {"bits_entrance": 0x20, "valid": 0}, {}, 0),
        ("tlb-miss", {"bits_entrance": 0x20, "bits_tlbAccessResult": 0}, {}, 0),
        (
            "exception-blocks",
            {"bits_entrance": 0x20, "bits_uop_exceptionVec_3": 1},
            {},
            0,
        ),
        ("is-uncache-blocks", {"bits_entrance": 0x20, "bits_pbmt": 1}, {}, 0),
        (
            "uncache-replay-blocks",
            {"bits_entrance": 0x20, "bits_uncacheReplay": 1, "bits_ncReplay": 1},
            {},
            0,
        ),
        ("entrance-no-first-issue", {"bits_entrance": 0x00}, {}, 0),
        (
            "instrtype1-blocks",
            {"bits_entrance": 0x20, "bits_accessType_instrType": 2},
            {},
            0,
        ),
        ("trigger0-baseline", {"bits_entrance": 0x20, "bits_uop_trigger": 0}, {}, 1),
    ],
    ids=lambda value: value if isinstance(value, str) else "",
)
async def test_train_valid_gating_factors(
    env, case_id, pipe_updates, channel_updates, expected_train_valid
):
    """Same-cycle prefetchTrain.valid gating factors with single-variable controls."""
    request = _apply(LoadUnitS2Request.minimal_load(**pipe_updates), channel_updates)
    assert request.pipe_in["valid"] == pipe_updates.get("valid", 1)
    pipe = request.pipe_in
    is_uncache, exception, tlb_hit = _classification_and_exception(request)
    entrance = pipe["bits_entrance"]
    instr = pipe["bits_accessType_instrType"]
    first_issue = bool(entrance & 0x60)
    formula = int(
        bool(pipe["valid"])
        and bool(tlb_hit)
        and not exception
        and not is_uncache
        and not bool(pipe["bits_uncacheReplay"])
        and first_issue
        and not bool((instr >> 1) & 1)
    )
    assert formula == expected_train_valid
    expected_hw = int(
        bool((instr >> 2) & 1)
        and not bool((pipe["bits_accessType_pftType"] >> 1) & 1)
    )
    if pipe["valid"] == 0:
        outcome = await env.drive(request)
        assert outcome.accepted is False
        assert outcome.uid is None
        assert outcome.sample.field("prefetch_train", "valid") == 0
        assert outcome.sample.field("prefetch_train", "bits_isFirstIssue") == int(first_issue)
        assert outcome.sample.field("prefetch_train", "bits_isHwPrefetch") == expected_hw
        assert outcome.sample.field("rar_nuke_query", "valid") == 0
        assert outcome.sample.field("raw_nuke_query", "valid") == 0
        result = await env.finish(timeout_cycles=4)
        assert result["ledger"] == {
            "offered": 0,
            "accepted": 0,
            "completed": 0,
            "cancelled": 0,
            "outstanding": 0,
        }
        assert result["cycles"] == 1
        assert result["scoreboard"].failed == 0
        return
    outcome, response = await _settle(env, request, expect_valid=1)
    train = outcome.sample.channel("prefetch_train")
    assert train["valid"] == expected_train_valid
    assert train["bits_isFirstIssue"] == int(first_issue)
    assert train["bits_isHwPrefetch"] == expected_hw
    assert outcome.sample.field("rar_nuke_query", "valid") == 1
    assert outcome.sample.field("raw_nuke_query", "valid") == 1


@pytest.mark.scenario("S-TRAIN-BITS")
@pytest.mark.parametrize(
    "case_id,pipe_updates,channel_updates,expected_bits",
    [
        (
            "rob-vaddr-paddr-miss-meta",
            {
                "bits_entrance": 0x20,
                "bits_uop_robIdx_flag": 1,
                "bits_uop_robIdx_value": 0xA5,
                "bits_uop_robIdx_isFormer": 1,
                "bits_vaddr": 0x123456,
                "bits_paddr": 0xABCDEF,
            },
            {"dcache_resp": {"bits_miss": 1, "bits_meta_prefetch": 5}},
            {"isFirstIssue": 1, "isHwPrefetch": 0, "miss": 1, "metaSource": 5},
        ),
        (
            "entrance6-first-issue",
            {"bits_entrance": 0x40},
            {},
            {"isFirstIssue": 1, "isHwPrefetch": 0, "miss": 0, "metaSource": 0},
        ),
        (
            "hw-prefetch-candidate",
            {"bits_entrance": 0x20, "bits_accessType_instrType": 4, "bits_accessType_pftType": 0},
            {},
            {"isFirstIssue": 1, "isHwPrefetch": 1, "miss": 0, "metaSource": 0},
        ),
        (
            "full-prefetch-not-hw",
            {"bits_entrance": 0x20, "bits_accessType_instrType": 4, "bits_accessType_pftType": 2},
            {},
            {"isFirstIssue": 1, "isHwPrefetch": 0, "miss": 0, "metaSource": 0},
        ),
        (
            "miss0-meta3",
            {"bits_entrance": 0x20},
            {"dcache_resp": {"bits_miss": 0, "bits_meta_prefetch": 3}},
            {"isFirstIssue": 1, "isHwPrefetch": 0, "miss": 0, "metaSource": 3},
        ),
    ],
    ids=lambda value: value if isinstance(value, str) else "",
)
async def test_train_exported_bits_fields(
    env, case_id, pipe_updates, channel_updates, expected_bits
):
    """Same-cycle prefetchTrain exported bits compared field by field."""
    request = _apply(LoadUnitS2Request.minimal_load(**pipe_updates), channel_updates)
    assert request.pipe_in["valid"] == 1
    pipe = request.pipe_in
    dcache = request.channel("dcache_resp")
    instr = pipe["bits_accessType_instrType"]
    pft = pipe["bits_accessType_pftType"]
    expected_first_issue = int(bool(pipe["bits_entrance"] & 0x60))
    expected_hw = int(bool((instr >> 2) & 1) and not bool((pft >> 1) & 1))
    assert expected_bits["isFirstIssue"] == expected_first_issue
    assert expected_bits["isHwPrefetch"] == expected_hw
    assert expected_bits["miss"] == dcache["bits_miss"]
    assert expected_bits["metaSource"] == dcache["bits_meta_prefetch"]
    instr2 = (instr >> 2) & 1
    expect_valid = 0 if instr2 else 1
    outcome, response = await _settle(env, request, expect_valid=expect_valid)
    train = outcome.sample.channel("prefetch_train")
    assert train["valid"] == 1
    assert train["bits_robIdx_flag"] == pipe["bits_uop_robIdx_flag"]
    assert train["bits_robIdx_value"] == pipe["bits_uop_robIdx_value"]
    assert train["bits_robIdx_isFormer"] == pipe["bits_uop_robIdx_isFormer"]
    assert train["bits_vaddr"] == pipe["bits_vaddr"]
    assert train["bits_paddr"] == pipe["bits_paddr"]
    assert train["bits_miss"] == expected_bits["miss"]
    assert train["bits_metaSource"] == expected_bits["metaSource"]
    assert train["bits_isFirstIssue"] == expected_bits["isFirstIssue"]
    assert train["bits_isHwPrefetch"] == expected_bits["isHwPrefetch"]
    # Unexported pc/refillLatency are absent from current ports and unobserved.
    assert "pc" not in train
    assert "refillLatency" not in train
