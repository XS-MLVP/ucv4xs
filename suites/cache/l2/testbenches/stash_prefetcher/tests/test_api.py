"""Exercise the public transaction API against the registered native leaf."""

import pytest

from suites.cache.l2.testbenches.stash_prefetcher.transactions import Cycle, Hint, ResponseProbe


# Frozen stage 9/10 representative vector. Keep the literal fields independent
# of the model's expected fields and compare the observed TxReq snapshot.
ADDRESS = 0x0000_1234_5600
SENTINEL_ADDRESS = 0x0000_1234_5640
SECOND_ADDRESS = 0x0000_1234_5680
FIXED_VECTOR = {
    "addr": ADDRESS,
    "txnID": 0x000,
    "opcode": 0x22,
    "size": 6,
    "qos": 0,
    "tgtID": 0,
    "likelyshared": 0,
    "allowRetry": 0,
    "order": 0,
    "pCrdType": 0,
    "memAttr_allocate": 1,
    "memAttr_cacheable": 1,
    "memAttr_device": 0,
    "memAttr_ewa": 1,
    "snpAttr": 1,
    "expCompAck": 0,
}


async def offer_sample(stash_prefetcher_env, uid, address, txn_id):
    expected = {**FIXED_VECTOR, "addr": address, "txnID": txn_id}
    result = await stash_prefetcher_env.offer(Hint(address, uid, expected_id=txn_id))
    sample = result.sampled
    assert sample is not None
    assert (sample.uid, sample.addr, sample.cycle) == (uid, address, result.before.cycle)
    assert result.before.hint and result.before.hint_addr == address
    assert result.before.tx is None and not result.before.rsp_fire
    assert result.accepted is None and result.completed is None
    assert result.after.tx == expected
    return sample, expected


def assert_accepted(result, sample, expected, *, generation):
    assert result.before.cycle == sample.cycle + 1
    assert result.before.tx_fire and result.before.tx == expected
    assert result.after.tx is None
    assert result.sampled is None and result.completed is None
    receipt = result.accepted
    assert receipt is not None
    assert (receipt.uid, receipt.epoch, receipt.generation, receipt.cycle, receipt.txn_id) == (
        sample.uid, sample.epoch, generation, result.before.cycle, expected["txnID"],
    )
    assert receipt.fields == expected
    return receipt


async def complete_sample(stash_prefetcher_env, receipt, *, cycle):
    result = await stash_prefetcher_env.respond(receipt)
    assert (result.before.cycle, result.before.rsp_id) == (cycle, receipt.txn_id)
    assert result.before.rsp_valid and result.before.rsp_ready and result.before.rsp_fire
    assert result.completed is receipt
    assert result.sampled is None and result.accepted is None and result.before.tx is None
    assert result.after.rsp_id == receipt.txn_id and not result.after.rsp_ready
    return result


async def check_sentinel_and_quiet(stash_prefetcher_env, last_response):
    sample, expected = await offer_sample(stash_prefetcher_env, 102, SENTINEL_ADDRESS, 0x000)
    assert sample.cycle == last_response.before.cycle + 1
    sent = await stash_prefetcher_env.cycle(Cycle(accept_uid=sample.uid))
    receipt = assert_accepted(sent, sample, expected, generation=2)
    await complete_sample(stash_prefetcher_env, receipt, cycle=receipt.cycle + 1)
    await stash_prefetcher_env.finish(timeout_cycles=16, observe_cycles=16)


@pytest.mark.api
@pytest.mark.scenario("S-TX-PAYLOAD", "S-RSP-MATCH")
async def test_isolated_hint_request_response(stash_prefetcher_env):
    idle = await stash_prefetcher_env.cycle(Cycle(forbid_tx=True))
    assert idle.before.tx is None and not idle.before.rsp_ready
    assert idle.after.tx is None and not idle.after.rsp_ready

    sample, expected = await offer_sample(stash_prefetcher_env, 101, ADDRESS, 0x000)
    assert sample.cycle == idle.before.cycle + 1
    sent = await stash_prefetcher_env.cycle(Cycle(accept_uid=sample.uid))
    receipt = assert_accepted(sent, sample, expected, generation=1)
    assert not sent.before.rsp_valid and not sent.before.rsp_ready and sent.after.rsp_ready
    assert await stash_prefetcher_env.wait_for_accept(sample.uid, timeout_cycles=0) is receipt

    done = await complete_sample(stash_prefetcher_env, receipt, cycle=receipt.cycle + 1)
    await check_sentinel_and_quiet(stash_prefetcher_env, done)


@pytest.mark.api
@pytest.mark.scenario("S-RSP-EARLY", "S-RSP-REJECT")
async def test_response_rejects_early_and_high_bit_aliases(stash_prefetcher_env):
    first, expected = await offer_sample(stash_prefetcher_env, 101, ADDRESS, 0x000)
    sent = await stash_prefetcher_env.cycle(Cycle(accept_uid=first.uid))
    first_receipt = assert_accepted(sent, first, expected, generation=1)

    second, expected = await offer_sample(stash_prefetcher_env, 103, SECOND_ADDRESS, 0x001)
    early = await stash_prefetcher_env.cycle(Cycle(accept_uid=second.uid, response=ResponseProbe(0x001, valid=True)))
    second_receipt = assert_accepted(early, second, expected, generation=1)
    assert (early.before.rsp_id, early.before.rsp_valid) == (0x001, True)
    assert not early.before.rsp_ready and not early.before.rsp_fire
    assert early.after.rsp_id == 0x001 and early.after.rsp_ready

    withdrawn = await stash_prefetcher_env.cycle(Cycle(response=ResponseProbe(0x001), forbid_tx=True))
    assert withdrawn.before.cycle == early.before.cycle + 1
    assert (withdrawn.before.rsp_id, withdrawn.before.rsp_valid) == (0x001, False)
    assert withdrawn.before.rsp_ready and not withdrawn.before.rsp_fire
    assert withdrawn.after.rsp_ready and withdrawn.completed is None

    aliases = (0x101, 0x801)
    for offset, alias in enumerate(aliases, start=1):
        rejected = await stash_prefetcher_env.cycle(Cycle(response=ResponseProbe(alias, valid=True), forbid_tx=True))
        assert rejected.before.cycle == withdrawn.before.cycle + offset
        assert (rejected.before.rsp_id, rejected.before.rsp_valid) == (alias, True)
        assert rejected.after.rsp_id == alias
        assert not rejected.before.rsp_ready and not rejected.before.rsp_fire
        assert not rejected.after.rsp_ready and rejected.completed is None

    done_second = await complete_sample(
        stash_prefetcher_env, second_receipt, cycle=withdrawn.before.cycle + len(aliases) + 1,
    )
    done_first = await complete_sample(stash_prefetcher_env, first_receipt, cycle=done_second.before.cycle + 1)
    await check_sentinel_and_quiet(stash_prefetcher_env, done_first)
