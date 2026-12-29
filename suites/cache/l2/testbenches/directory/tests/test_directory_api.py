"""Exercise the ordinary Directory transaction API on the native DUT."""

from dataclasses import asdict, replace

import pytest

from suites.cache.l2.testbenches.directory.transactions import Metadata, MetaWrite, Read


async def _checked_hit(directory_env, read, *, way, metadata):
    start = directory_env.position
    offer = await directory_env.offer(read)
    e0 = offer.edge
    uid = (e0.epoch, e0.cycle)
    assert e0.read_valid and e0.read_ready and not e0.reset
    assert e0.ordinary_request and e0.read_payload == read.identity
    assert offer.accepted_uid == uid

    window = await directory_env.finish(start=start)
    assert tuple(window.reads()) == (e0.cycle,)
    assert window.edges[-1].cycle == e0.cycle + 3
    response = directory_env.response(uid)
    assert (response.edge.epoch, response.edge.cycle) == (e0.epoch, e0.cycle + 1)
    assert (response.comparison.epoch, response.comparison.accepted_cycle) == uid

    expected = {
        "set": read.set_index,
        "replacer_info": read.replacer_info,
        "hit": True,
        "tag": read.tag,
        "way": way,
        "way_oh": 1 << way,
        "meta": asdict(metadata),
    }
    assert response.comparison.fields == expected.keys()
    assert {field: response.payload[field] for field in expected} == expected
    return uid, response


@pytest.mark.api
@pytest.mark.scenario("S-RESP-FRAMING", "S-LOOKUP-HISTORY", "S-WRITE-ISOLATION")
async def test_meta_only_update_readback(directory_env):
    """Distinguish a meta-only readback from the baseline hit at the same identity."""
    read = Read(set_index=12, tag=0x2155)
    way = 0
    original = Metadata(state=1, accessed=1, alias=1)
    updated = replace(original, alias=2)

    await directory_env.initialize_set(read.set_index, {way: (read.tag, original)})
    before_uid, before = await _checked_hit(directory_env, read, way=way, metadata=original)

    intent = await directory_env.write_intent(MetaWrite(read.set_index, way, updated))
    assert (intent.channel, intent.set_index, intent.way_mask) == (
        "meta", read.set_index, 1 << way,
    )
    assert intent.data == asdict(updated)

    after_uid, after = await _checked_hit(directory_env, read, way=way, metadata=updated)
    assert before_uid[0] == intent.epoch == after_uid[0]
    assert before_uid[1] + 3 < intent.cycle < after_uid[1]
    assert directory_env.require_readback(intent, after_uid) == after
    assert (before.payload["meta"]["alias"], after.payload["meta"]["alias"]) == (1, 2)


@pytest.mark.api
@pytest.mark.scenario("S-LOOKUP-HISTORY")
@pytest.mark.parametrize("tag", [0, 1 << 29, (1 << 30) - 1, 0x15555555, 0x2AAAAAAA])
async def test_tag_parity_boundaries(directory_env, tag):
    """Exercise low/high tag parity groups through a clean write and lookup."""
    read = Read(set_index=12, tag=tag)
    meta = Metadata(state=1, accessed=1, alias=1)
    await directory_env.initialize_set(read.set_index, {0: (tag, meta)})
    await _checked_hit(directory_env, read, way=0, metadata=meta)
