"""Constrained-random functional tests for the real DuplicatedTagArray DUT.

Each test draws legal stimulus from a standard-library PRNG seeded with the
RunToffee requested native seed exposed by the `run_seed` fixture, drives the
real DUT only through the DuplicatedTagArrayEnv transaction API, derives every
expected value independently (model.encode_tag linear formula or an explicit
input-history shadow table), and closes obligations through env.finish().

Randomisation is added only where it expands a large input, history or
combination space beyond the directed scenarios; finite or deferred domains
remain the responsibility of the directed scenarios and are recorded as
not-applicable in the stage evidence review.
"""

from __future__ import annotations

import random

import pytest

from model import encode_tag
from transactions import MbistRequest, ReadRequest

CODEWORD_MASK = (1 << 43) - 1
ROW_MASK = (1 << 86) - 1
TAG_MASK = (1 << 36) - 1


def _row(low: int, high: int) -> int:
    return (((high & CODEWORD_MASK) << 43) | (low & CODEWORD_MASK)) & ROW_MASK


def _row_parts(row: int) -> tuple[int, int]:
    return (row & CODEWORD_MASK, (row >> 43) & CODEWORD_MASK)


async def _mbist_write(env, array: int, idx: int, row: int, *, be: int = 3) -> None:
    request = MbistRequest(
        array=array,
        all=False,
        writeen=True,
        readen=False,
        be=be,
        addr=idx,
        addr_rd=idx,
        indata=row,
    )
    receipt = await env.mbist(request)
    assert receipt.captured is True
    ack = await env.step()
    assert ack.expectation.ack == 1
    assert ack.snapshot.mbist_ack == 1


async def _mbist_read(env, array: int, idx: int, *, all_: bool = False):
    request = MbistRequest(
        array=array,
        all=all_,
        writeen=False,
        readen=True,
        be=0,
        addr=idx,
        addr_rd=idx,
        indata=0,
    )
    receipt = await env.mbist(request)
    assert receipt.captured is True
    ack = await env.step()
    assert ack.expectation.ack == 1
    assert ack.snapshot.mbist_ack == 1
    wait = await env.step()
    assert wait.expectation.ack == 0
    assert wait.expectation.outdata_valid is False
    result = await env.step()
    assert result.expectation.outdata_valid is True
    return result


@pytest.mark.random
@pytest.mark.scenario("S-ECC-MULTI-BIT")
async def test_random_ecc_multi_bit_tags(env, run_seed):
    """Random multi-bit 36-bit tags match the independent encoding formula."""
    rng = random.Random(run_seed)
    used = set()
    for _ in range(24):
        idx = rng.randrange(256)
        # Guarantee at least two set bits so every draw is genuinely multi-bit.
        tag = (rng.getrandbits(36) | (1 << rng.randrange(36)) | (1 << rng.randrange(36)))
        tag &= TAG_MASK
        port = rng.randrange(4)
        receipt = await env.write(idx, 0xF, tag)
        assert receipt.committed is True
        response = await env.read(port=port, idx=idx)
        assert response.port == port
        assert response.idx == idx
        expected = encode_tag(tag)
        assert response.codewords == (expected, expected, expected, expected)
        assert (expected & TAG_MASK) == tag
        assert (expected >> 36) != 0
        used.add(expected)
    assert len(used) > 16
    await env.finish(observe_cycles=1)


@pytest.mark.random
@pytest.mark.scenario("S-ECC-LINEARITY")
async def test_random_ecc_linearity_pairs(env, run_seed):
    """Random (a, b) pairs preserve codeword(a^b) == codeword(a) ^ codeword(b)."""
    rng = random.Random(run_seed)
    for _ in range(8):
        a, b = rng.getrandbits(36), rng.getrandbits(36)
        idxs = rng.sample(range(256), 3)
        for idx, tag in zip(idxs, (a, b, a ^ b)):
            receipt = await env.write(idx, 0xF, tag)
            assert receipt.committed is True
        port = rng.randrange(4)
        ca = (await env.read(port=port, idx=idxs[0])).codewords[0]
        cb = (await env.read(port=rng.randrange(4), idx=idxs[1])).codewords[0]
        cab = (await env.read(port=rng.randrange(4), idx=idxs[2])).codewords[0]
        assert ca == encode_tag(a)
        assert cb == encode_tag(b)
        assert cab == encode_tag(a ^ b)
        assert cab == (ca ^ cb)
    await env.finish(observe_cycles=1)


@pytest.mark.random
@pytest.mark.scenario("S-WAR-CONSECUTIVE-PARTIAL")
async def test_random_partial_write_history(env, run_seed):
    """Random partial-write masks and order keep an independent per-way shadow."""
    rng = random.Random(run_seed)
    pool = rng.sample(range(256), 6)
    shadow = {idx: [0, 0, 0, 0] for idx in pool}
    for step in range(32):
        idx = rng.choice(pool)
        mask = rng.randrange(16)
        tag = rng.getrandbits(36)
        receipt = await env.write(idx, mask, tag)
        assert receipt.committed is True
        codeword = encode_tag(tag)
        for way in range(4):
            if mask & (1 << way):
                shadow[idx][way] = codeword
        if step % 3 == 0 or step == 31:
            read_idx = rng.choice(pool)
            port = rng.randrange(4)
            response = await env.read(port=port, idx=read_idx)
            assert response.idx == read_idx
            assert response.codewords == tuple(shadow[read_idx])
    for idx in pool:
        response = await env.read(port=rng.randrange(4), idx=idx)
        assert response.idx == idx
        assert response.codewords == tuple(shadow[idx])
    await env.finish(observe_cycles=1)


@pytest.mark.random
@pytest.mark.scenario("S-READ-4PORT-DIFFSET")
async def test_random_4port_different_sets(env, run_seed):
    """Random four-port set permutations each return their own shadowed set."""
    rng = random.Random(run_seed)
    pool = rng.sample(range(256), 16)
    shadow = {}
    for idx in pool:
        tag = rng.getrandbits(36)
        receipt = await env.write(idx, 0xF, tag)
        assert receipt.committed is True
        codeword = encode_tag(tag)
        shadow[idx] = (codeword, codeword, codeword, codeword)
    for _ in range(12):
        selected = rng.sample(pool, 4)
        responses = await env.read_many(
            [ReadRequest(port=port, idx=selected[port]) for port in range(4)]
        )
        for port in range(4):
            assert responses[port].port == port
            assert responses[port].idx == selected[port]
            assert responses[port].codewords == shadow[selected[port]]
    await env.finish(observe_cycles=1)


@pytest.mark.random
@pytest.mark.scenario("S-MBIST-BE-MASK")
async def test_random_mbist_be_mask_sequences(env, run_seed):
    """Random 86-bit rows and be sequences preserve unselected halves."""
    rng = random.Random(run_seed)
    for _ in range(6):
        array = rng.randrange(0x20, 0x28)
        idx = rng.randrange(256)
        base_row = rng.getrandbits(86)
        await _mbist_write(env, array, idx, base_row, be=3)
        shadow = base_row
        for _ in range(3):
            be = rng.randrange(4)
            new_row = rng.getrandbits(86)
            await _mbist_write(env, array, idx, new_row, be=be)
            low, high = _row_parts(shadow)
            new_low, new_high = _row_parts(new_row)
            shadow = _row(new_low if (be & 1) else low, new_high if (be & 2) else high)
            result = await _mbist_read(env, array, idx)
            assert result.snapshot.mbist_outdata == shadow
            assert result.expectation.outdata == shadow
    await env.finish(observe_cycles=1)


@pytest.mark.random
@pytest.mark.scenario("S-MBIST-WRITE-READ-RAW")
async def test_random_mbist_raw_row_write_read(env, run_seed):
    """Random raw 86-bit rows survive DFT write/read and functional visibility."""
    rng = random.Random(run_seed)
    idxs = rng.sample(range(256), 8)
    for offset in range(8):
        array = 0x20 + offset
        idx = idxs[offset]
        row = rng.getrandbits(86)
        await _mbist_write(env, array, idx, row, be=3)
        result = await _mbist_read(env, array, idx)
        assert result.snapshot.mbist_outdata == row
        assert result.expectation.outdata == row
        low, high = _row_parts(row)
        expected = (low, high, 0, 0) if offset % 2 == 0 else (0, 0, low, high)
        response = await env.read(port=offset // 2, idx=idx)
        assert response.codewords == expected
    await env.finish(observe_cycles=1)


@pytest.mark.random
@pytest.mark.scenario("S-MBIST-OUTDATA-SELECT")
async def test_random_mbist_outdata_selection(env, run_seed):
    """Random per-bank rows are returned only from the arrayReg-selected bank."""
    rng = random.Random(run_seed)
    idx = rng.randrange(256)
    rows = [rng.getrandbits(86) for _ in range(8)]
    for bank in range(8):
        await _mbist_write(env, 0x20 + bank, idx, rows[bank], be=3)
    for array in rng.sample(range(0x20, 0x28), 8):
        bank = array - 0x20
        result = await _mbist_read(env, array, idx)
        assert result.snapshot.mbist_outdata == rows[bank]
    selected_bank = rng.randrange(8)
    selected = await _mbist_read(env, 0x20 + selected_bank, idx, all_=True)
    assert selected.snapshot.mbist_outdata == rows[selected_bank]
    await env.finish(observe_cycles=1)
