"""Check the real Directory transaction environment and its observation boundary."""

from dataclasses import replace
from types import MappingProxyType

import pytest

from suites.cache.l2.testbenches.directory.transactions import ACQUIRE_BLOCK, GET, RELEASE, RELEASE_DATA, Metadata, MetaWrite, Read


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


async def _sample(directory_env):
    read = Read(set_index=12, tag=0x2155)
    meta = Metadata(state=1, accessed=1, alias=1)
    await directory_env.initialize_set(read.set_index, {0: (read.tag, meta)})
    return read


async def test_env_positive(directory_env):
    read = await _sample(directory_env)
    start = directory_env.position
    quiet = await directory_env.edge(read=read, valid=False)
    accepted = await directory_env.edge(read=read)
    window = await directory_env.finish(start=start)

    assert not quiet.accepted
    edge, result, receipt = window.reads()[accepted.cycle]
    assert edge.read_payload == read.identity
    assert result["hit"] and result["tag"] == read.tag and result["way"] == 0
    assert result["meta"]["accessed"] == 1
    assert receipt.fields >= {"set", "replacer_info", "tag", "hit", "way", "meta"}


@pytest.mark.parametrize(("fault", "failure"), [
    ("field", "ordinary response tag mismatch"),
    ("identity", "ordinary response set mismatch"),
    ("drop", "missing ordinary response"),
    ("duplicate", "unexpected ordinary response"),
])
async def test_env_rejects_bad_observation(directory_env, fault, failure):
    read = await _sample(directory_env)
    earlier_response = None

    def change_one_observation(sample):
        nonlocal earlier_response
        actual = sample.edge.ordinary
        if actual is not None:
            if fault == "drop":
                actual = None
            elif fault == "field":
                actual = MappingProxyType(dict(actual) | {"tag": actual["tag"] ^ 1})
            elif fault == "identity":
                actual = MappingProxyType(dict(actual) | {"set": actual["set"] ^ 1})
            else:
                earlier_response = actual
        elif earlier_response is not None:
            actual, earlier_response = earlier_response, None
        return replace(sample, edge=replace(sample.edge, ordinary=actual))

    directory_env.set_selftest_filter(change_one_observation)
    assert (await directory_env.edge(read=read)).accepted
    with pytest.raises(AssertionError, match=failure):
        await directory_env.finish()


async def test_late_cross_bank_sentinel_corruption_is_rejected(directory_env):
    read, target = Read(12, 0x2155), Read(13, 0xA123)
    sentinel = Metadata(state=1, alias=3)
    original = Metadata(state=1, accessed=1, alias=1)
    updated = replace(original, alias=2)
    await directory_env.initialize_set(read.set_index, {3: (read.tag, sentinel)})
    await directory_env.initialize_set(target.set_index, {3: (target.tag, original)})

    concurrent = await directory_env.offer(read, write=MetaWrite(target.set_index, 3, updated))
    target_offer = await directory_env.offer(target)
    await directory_env.finish()
    assert directory_env.response(concurrent.accepted_uid).payload["meta"]["alias"] == sentinel.alias
    directory_env.require_readback(concurrent.edge.writes[0], target_offer.accepted_uid)

    def corrupt_later_read(sample):
        actual = sample.edge.ordinary
        if actual is None or actual["set"] != read.set_index:
            return sample
        changed = MappingProxyType(dict(actual) | {"meta": dict(actual["meta"]) | {"alias": updated.alias}})
        return replace(sample, edge=replace(sample.edge, ordinary=changed))

    # Leave the overlap response untouched; corrupt only the subsequent same
    # way readback to model the observable result of a late wrong-bank write.
    directory_env.set_selftest_filter(corrupt_later_read)
    assert (await directory_env.offer(read)).accepted_uid is not None
    with pytest.raises(AssertionError, match="ordinary response meta.alias mismatch"):
        await directory_env.finish()


async def test_error_invariance_rejects_changed_ordinary_error(directory_env):
    read = await _sample(directory_env)

    def flip_error_on_marked_read(sample):
        actual = sample.edge.ordinary
        if actual is None or not actual["meta"]["data_err"]:
            return sample
        changed = MappingProxyType(dict(actual) | {"error": actual["error"] ^ 1})
        return replace(sample, edge=replace(sample.edge, ordinary=changed))

    directory_env.set_selftest_filter(flip_error_on_marked_read)
    before = await directory_env.offer(read)
    await directory_env.finish()
    intent = await directory_env.write_intent(
        MetaWrite(read.set_index, 0, Metadata(state=1, accessed=1, alias=1, data_err=1)),
    )
    after = await directory_env.offer(read)
    await directory_env.finish()

    with pytest.raises(AssertionError, match=r"ordinary response error \(baseline .*\) mismatch"):
        directory_env.require_error_invariance(intent, before.accepted_uid, after.accepted_uid)


@pytest.mark.parametrize(("set_index", "tag", "encoding"), [
    (14, 8256, ACQUIRE_BLOCK),
    (13, 8257, ACQUIRE_BLOCK),
    (13, 8257, RELEASE),
    (13, 8256, RELEASE_DATA),
    (12, 8256, (1, 6, 2, 1)),
    (13, 8256, (1, 6, 3, 0)),
    (12, 8256, (4, 7, 2, 0)),
])
def test_read_profile_rejects_unreviewed_encoding(set_index, tag, encoding):
    assert Read(set_index, tag).replacer_info == GET
    with pytest.raises(ValueError, match="reviewed ordinary producer"):
        Read(set_index, tag, encoding)
