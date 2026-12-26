"""API-level selftests for the LoadPipe transaction API.

These checks exercise the stable transaction entry points and the independent
minimal legal exchange fixed in docs/spec/verification/LoadPipe.md. They do not
claim functional scenario credit or run the full scenario templates.
"""

import pytest

from env import TransactionOutcome
from env.bundle import BundleMappingError
from env.driver import DriverError
from transactions import (
    LoadRequest,
    MissingTransactionFieldError,
    S1Response,
    S2Response,
    S3Delayed,
    TagMetaResponse,
    TransactionError,
    UnknownTransactionFieldError,
    encode_tag_ecc,
)


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]

VADDR = 0x000123456740
VADDR_DUP = 0x000123416740
TAG36 = 0x12345
PADDR = 0x00012345740
BANK_DATA = tuple(0xA000 + i * 0x111 for i in range(8))
BANK_PACKED = 0xA777A666A555A444A333A222A111A000
EXPECTED_DCACHE_IDX = 0x9D
EXPECTED_BANK_MASK = 0x0C


def _request_mapping(uid=0x101):
    return {
        "uid": uid,
        "cmd": 0,
        "vaddr": VADDR,
        "vaddr_dup": VADDR_DUP,
        "mask": 0x00F0,
        "instrtype": 0,
        "lqIdx_flag": 1,
        "lqIdx_value": 0x2A,
        "load128Req": 0,
        "paddr_dup_lsu": PADDR,
        "paddr_dup_dcache": PADDR,
    }


def _minimal_legal_exchange(uid=0x101):
    req = LoadRequest.from_mapping(_request_mapping(uid))
    tags = [encode_tag_ecc(0x20000 + way) for way in range(4)]
    tags[1] = encode_tag_ecc(TAG36)
    tag_meta = TagMetaResponse.from_mapping(
        {
            "tag_resp": tuple(tags),
            "coh_state": (0, 1, 0, 0),
            "tl_denied": (0, 0, 0, 0),
            "tl_corrupt": (0, 0, 0, 0),
            "prefetch": (0, 0, 0, 0),
        }
    )
    s1 = S1Response.from_mapping(
        {
            "tag_meta": tag_meta,
            "s1_kill": 0,
            "banked_data_read_ready": 1,
            "specmiss": 0,
            "mshr_full": 0,
        }
    )
    s2 = S2Response.from_mapping(
        {
            "bank_data": {"raw_data": BANK_DATA},
            "miss": {
                "miss_req_ready": 1,
                "miss_resp_id": 0x5,
                "miss_resp_handled": 1,
                "wbq_block_miss_req": 0,
                "occupy_fail": 0,
            },
            "grant_valid": 0,
            "grant_bits": 0,
            "bank_conflict_slow": 0,
            "rr_bank_conflict_slow": 0,
            "s2_kill": 0,
        }
    )
    s3 = S3Delayed.from_mapping(
        {
            "read_correctable_delayed": 0,
            "read_uncorrectable_delayed": 0,
        }
    )
    return req, s1, s2, s3


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_transaction_schema_rejects_unknown_and_missing_fields(env):
    mapping = _request_mapping()
    req = LoadRequest.from_mapping(mapping)
    assert req.vaddr == VADDR
    assert req.paddr_dup_lsu == PADDR

    unknown = dict(mapping)
    unknown["unexpected_field"] = 1
    with pytest.raises(UnknownTransactionFieldError):
        LoadRequest.from_mapping(unknown)

    missing = dict(mapping)
    del missing["mask"]
    with pytest.raises(MissingTransactionFieldError):
        LoadRequest.from_mapping(missing)

    with pytest.raises(MissingTransactionFieldError):
        TagMetaResponse.from_mapping(
            {
                "tag_resp": (0, 0, 0, 0),
                "coh_state": (0, 0, 0, 0),
            }
        )
    with pytest.raises(UnknownTransactionFieldError):
        S2Response.from_mapping(
            {
                "bank_data": {"raw_data": BANK_DATA, "unexpected": 0},
                "miss": {
                    "miss_req_ready": 1,
                    "miss_resp_id": 0,
                    "miss_resp_handled": 1,
                    "wbq_block_miss_req": 0,
                    "occupy_fail": 0,
                },
                "grant_valid": 0,
                "grant_bits": 0,
                "bank_conflict_slow": 0,
                "rr_bank_conflict_slow": 0,
                "s2_kill": 0,
            }
        )
    with pytest.raises(TransactionError):
        LoadRequest.from_mapping([("cmd", 0)])

    bad_page_offset = dict(mapping)
    bad_page_offset["paddr_dup_lsu"] = (TAG36 << 12) | 0x741
    with pytest.raises(TransactionError):
        LoadRequest.from_mapping(bad_page_offset)

    unaligned_load128 = dict(mapping)
    unaligned_load128.update(
        {
            "vaddr": VADDR + 4,
            "vaddr_dup": VADDR_DUP + 4,
            "paddr_dup_lsu": (TAG36 << 12) | 0x744,
            "paddr_dup_dcache": (TAG36 << 12) | 0x744,
            "load128Req": 1,
        }
    )
    with pytest.raises(TransactionError):
        LoadRequest.from_mapping(unaligned_load128)

    out_of_range = dict(mapping)
    out_of_range["cmd"] = 32
    with pytest.raises(TransactionError):
        LoadRequest.from_mapping(out_of_range)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_minimal_legal_api_lifecycle_and_independent_expected(env):
    await env.reset()
    req, s1, s2, s3 = _minimal_legal_exchange()
    outcome = await env.submit(req, s1, s2, s3)
    assert isinstance(outcome, TransactionOutcome)
    assert outcome.launched
    assert outcome.accepted
    assert outcome.accept_cycle is not None
    assert outcome.response_snapshot is not None
    assert outcome.completion_snapshot is not None
    assert (
        outcome.accept_cycle
        < outcome.response_snapshot.cycle
        < outcome.completion_snapshot.cycle
    )
    assert outcome.completed
    assert not outcome.cancelled
    assert outcome.terminated
    assert len(outcome.launch_cycles) == 1
    assert len(outcome.snapshots) == 3

    accept = outcome.launch_cycles[-1]
    response = outcome.response_snapshot
    completion = outcome.completion_snapshot

    # Independent fixed S0 expectations for the documented minimal exchange.
    assert accept.out("s0_read", "req_ready") == 1
    assert accept.out("s0_read", "meta_read_valid") == 1
    assert accept.out("s0_read", "tag_read_valid") == 1
    assert accept.out("s0_read", "meta_read_idx") == EXPECTED_DCACHE_IDX
    assert accept.out("s0_read", "tag_read_idx") == EXPECTED_DCACHE_IDX
    assert accept.out("mtrack", "s0_valid") == 1
    assert accept.out("mtrack", "s0_vaddr") == VADDR

    # Independent fixed S1 expectations: way1 hit, normal mask 0x00F0.
    assert accept.out("bank_read", "bank_read_valid") == 1
    assert accept.out("bank_read", "way_en") == 0x2
    assert accept.out("bank_read", "addr") == VADDR
    assert accept.out("bank_read", "addr_dup") == VADDR_DUP
    assert accept.out("bank_read", "bankMask") == EXPECTED_BANK_MASK
    assert accept.out("bank_read", "lqIdx_flag") == 1
    assert accept.out("bank_read", "lqIdx_value") == 0x2A

    # Independent fixed S2 expectations: hit, data concatenation, no miss.
    assert response.out("response", "miss") == 0
    assert response.out("response", "data") == BANK_PACKED
    assert response.out("response", "handled") == 0
    assert response.out("response", "mshr_id") == 0x5
    assert response.out("response", "meta_prefetch") == 0
    assert response.out("miss_channel", "miss_req_valid") == 0
    assert response.out("miss_channel", "miss_isSpecMiss") == 0
    assert response.out("miss_channel", "wbq_conflict_check_valid") == 0
    assert response.out("conflict", "s2_mq_nack") == 0
    assert response.out("conflict", "s2_bank_conflict") == 0
    assert response.out("conflict", "s2_rr_bank_conflict") == 0
    assert response.out("mtrack", "s2_valid") == 1
    assert response.out("mtrack", "s2_vaddr") == VADDR
    assert response.out("mtrack", "s2_way") == 0x2
    assert response.out("evict", "tag_evict_valid") == 0

    # Independent fixed S3 expectations: no delayed error/evict side effect.
    assert completion.out("response", "error_delayed") == 0
    assert completion.out("response", "ecc_replay_delayed") == 0
    assert completion.out("response", "tl_denied_delayed") == 0
    assert completion.out("response", "tl_corrupt_delayed") == 0
    assert completion.out("evict", "data_evict_valid") == 0

    ledger = await env.finish(observe_cycles=1)
    assert ledger["offered"] == 1
    assert ledger["accepted"] == 1
    assert ledger["completed"] == 1
    assert ledger["cancelled"] == 0
    assert ledger["outstanding"] == 0
    assert ledger["unaccepted_offers"] == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_launch_acceptance_and_completion_are_distinct(env):
    await env.reset()
    req, s1, s2, s3 = _minimal_legal_exchange(uid=0x102)

    not_accepted = await env.submit(req, s1, s2, s3, ready_pattern=(0,))
    assert not_accepted.launched
    assert not not_accepted.accepted
    assert not_accepted.accept_cycle is None
    assert not_accepted.response_snapshot is None
    assert not_accepted.completion_snapshot is None
    assert not not_accepted.completed
    assert not not_accepted.terminated
    ledger = env.ledger()
    assert ledger["offered"] == 1
    assert ledger["accepted"] == 0
    assert ledger["unaccepted_offers"] == 1

    accepted = await env.submit(req, s1, s2, s3, ready_pattern=(1,))
    assert accepted.launched
    assert accepted.accepted
    assert accepted.accept_cycle is not None
    assert accepted.response_snapshot is not None
    assert accepted.completion_snapshot is not None
    assert accepted.completed
    assert not accepted.cancelled
    ledger = await env.finish()
    assert ledger["accepted"] == 1
    assert ledger["completed"] == 1
    assert ledger["outstanding"] == 0
    assert ledger["unaccepted_offers"] == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_ready_pattern_holds_request_until_acceptance(env):
    await env.reset()
    req, s1, s2, s3 = _minimal_legal_exchange(uid=0x103)
    outcome = await env.submit(req, s1, s2, s3, ready_pattern=(0, 1))
    assert len(outcome.launch_cycles) == 2
    first, second = outcome.launch_cycles
    assert first.out("s0_read", "req_ready") == 0
    assert first.out("s0_read", "meta_read_valid") == 0
    assert second.out("s0_read", "req_ready") == 1
    assert second.out("s0_read", "meta_read_valid") == 1
    assert outcome.accept_cycle == second.cycle
    assert outcome.response_snapshot.cycle == second.cycle + 1
    assert outcome.completion_snapshot.cycle == second.cycle + 2
    assert outcome.completed
    ledger = await env.finish()
    assert ledger["accepted"] == 1
    assert ledger["completed"] == 1
    assert ledger["outstanding"] == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_transaction_api_blocks_raw_dut_and_multi_step(env):
    await env.reset()
    req, s1, s2, _ = _minimal_legal_exchange(uid=0x104)
    with pytest.raises(BundleMappingError):
        _ = env.dut
    with pytest.raises(DriverError):
        await env.step(2)
    with pytest.raises(DriverError):
        await env.offer(req, s1, s2, tag_read_ready=0)
    with pytest.raises(DriverError):
        await env.submit(object(), s1, s2)
    assert env.ledger()["snapshots"] == 0
