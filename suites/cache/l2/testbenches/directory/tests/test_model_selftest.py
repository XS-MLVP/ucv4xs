"""Check Directory predictions against fixed, input-history answers.

The samples in model.py exercise the P-LOOKUP and P-WRITE leaf slice
from inputs/docs/directory.md. Expected responses below are fixed from
the transactions, and the checker controls use synthetic E0/E1 edges.
"""

import re
from dataclasses import replace
from types import MappingProxyType

import pytest

from suites.cache.l2.testbenches.directory.checker import DirectoryChecker
from suites.cache.l2.testbenches.directory.coverage import EdgeSnapshot
from suites.cache.l2.testbenches.directory.env.monitor import DirectorySample
from suites.cache.l2.testbenches.directory.transactions import Metadata, MetaWrite, Read, TagWrite


pytestmark = [pytest.mark.selftest, pytest.mark.modelcheck]

_REPLACER_INFO = (1, 4, 0, 0)
_META_T = {
    "dirty": 0, "state": 1, "clients": 0, "alias": 0, "prefetch": 0,
    "prefetch_src": 0, "accessed": 0, "tag_err": 0, "data_err": 0,
    "cdp_pf_depth": 0,
}
_META_M = {**_META_T, "alias": 1, "accessed": 1}
_META_N = {**_META_T, "alias": 2, "accessed": 1}
_META_S = {**_META_T, "alias": 3}


def _miss(set_index):
    return {"set": set_index, "replacer_info": _REPLACER_INFO, "hit": False}


def _hit(set_index, tag, way, way_oh, meta):
    return {
        "set": set_index, "replacer_info": _REPLACER_INFO, "hit": True,
        "tag": tag, "way": way, "way_oh": way_oh, "meta": meta,
    }


def _write_entry(model, set_index, way, tag, meta):
    model.record_write(TagWrite(set_index, way, tag))
    model.record_write(MetaWrite(set_index, way, meta))


def _write_invalid_set(model, set_index):
    for way in range(8):
        model.record_write(MetaWrite(set_index, way, Metadata(state=0)))


@pytest.fixture
def known_history(directory_model):
    for set_index in (12, 13, 14):
        _write_invalid_set(directory_model, set_index)
    _write_entry(directory_model, 12, 3, 0x2155, Metadata(state=1, alias=1, accessed=1))
    _write_entry(directory_model, 12, 4, 0x13579, Metadata(state=1, alias=3))
    directory_model.record_write(TagWrite(12, 7, 0x8123))
    _write_entry(directory_model, 13, 0, 0x20002155, Metadata(state=1, alias=3))
    _write_entry(directory_model, 14, 7, 0x20002155, Metadata(state=1))
    return directory_model


@pytest.mark.parametrize(("tag", "expected", "classification"), [
    pytest.param(0x2155, _hit(12, 0x2155, 3, 0x08, _META_M), "unique_hit", id="hit"),
    pytest.param(0x8123, _miss(12), "invalid_same_tag", id="invalid-same-tag"),
    pytest.param(0x20002155, _miss(12), "different_tag", id="bit-29-differs"),
])
def test_lookup_fixed_answers(known_history, tag, expected, classification):
    assert known_history.expect(Read(12, tag)) == (expected, classification)


def _assert_sentinels(model):
    assert model.expect(Read(12, 0x13579)) == (
        _hit(12, 0x13579, 4, 0x10, _META_S), "unique_hit",
    )
    assert model.expect(Read(13, 0x20002155)) == (
        _hit(13, 0x20002155, 0, 0x01, _META_S), "unique_hit",
    )
    assert model.expect(Read(14, 0x20002155)) == (
        _hit(14, 0x20002155, 7, 0x80, _META_T), "unique_hit",
    )


def test_independent_writes_and_isolation(known_history):
    target = Read(12, 0x20002155)
    known_history.record_write(TagWrite(12, 3, 0x20002155))
    assert known_history.expect(target) == (
        _hit(12, 0x20002155, 3, 0x08, _META_M), "unique_hit",
    )
    assert known_history.expect(Read(12, 0x2155)) == (_miss(12), "different_tag")
    _assert_sentinels(known_history)

    known_history.record_write(MetaWrite(12, 3, Metadata(state=1, alias=2, accessed=1)))
    assert known_history.expect(target) == (
        _hit(12, 0x20002155, 3, 0x08, _META_N), "unique_hit",
    )
    _assert_sentinels(known_history)


@pytest.mark.parametrize("tag", [0x2155, 0x20002155], ids=["low-tag", "high-tag"])
def test_fixture_starts_with_unknown_history(directory_model, tag):
    read = Read(12, tag)
    with pytest.raises(ValueError, match=r"unknown at set=12, way=0"):
        directory_model.expect(read)

    _write_invalid_set(directory_model, 12)
    _write_entry(directory_model, 12, 3, tag, Metadata(state=1))
    assert directory_model.expect(read) == (
        _hit(12, tag, 3, 0x08, _META_T), "unique_hit",
    )


@pytest.mark.parametrize(("missing", "message"), [
    pytest.param("metadata", r"unknown at set=12, way=7", id="metadata"),
    pytest.param("tag", r"lacks a written tag at \(12, 7\)", id="tag"),
])
def test_rejects_incomplete_history(directory_model, missing, message):
    for way in range(7):
        directory_model.record_write(MetaWrite(12, way, Metadata(state=0)))
    if missing == "tag":
        directory_model.record_write(MetaWrite(12, 7, Metadata(state=1)))

    with pytest.raises(ValueError, match=message):
        directory_model.expect(Read(12, 0x2155))


@pytest.mark.parametrize("tag", [0x2155, 0xF123], ids=["requested-tag", "other-tag"])
def test_rejects_duplicate_valid_tags(known_history, tag):
    _write_entry(known_history, 12, 0, 0x2155, Metadata(state=1))
    with pytest.raises(ValueError, match=r"Duplicate valid tags.*set=12.*ways=0,3"):
        known_history.expect(Read(12, tag))


def _e1_comparison(read, expected, classification, actual):
    e0 = EdgeSnapshot(
        epoch=1, cycle=20, reset=False, read_valid=True, read_ready=True,
        read_payload=read.identity, ordinary_request=True, ordinary=None,
        replacement_valid=False, writes=(),
    )
    e1 = replace(e0, cycle=21, read_valid=False, ordinary=MappingProxyType(actual))
    sample = DirectorySample(
        edge=e1, replacement=None, replacement_hold=False, fast_forward=False,
        cmo_hit_invalid=False, snoop_error=False, meta_on_hit=MappingProxyType({}),
    )
    checker = DirectoryChecker()
    checker.expect(e0, expected, classification)
    return checker, sample


@pytest.mark.parametrize(("field", "change"), [
    pytest.param("set", {"set": 13}, id="wrong-set"),
    pytest.param("way", {"way": 4}, id="wrong-way"),
    pytest.param("way_oh", {"way_oh": 0x10}, id="wrong-way-mask"),
    pytest.param("meta.alias", {"meta": _META_M}, id="stale-metadata"),
])
def test_checker_rejects_wrong_hit_prediction(known_history, field, change):
    read = Read(12, 0x20002155)
    known_history.record_write(TagWrite(12, 3, 0x20002155))
    known_history.record_write(MetaWrite(12, 3, Metadata(state=1, alias=2, accessed=1)))
    expected, classification = known_history.expect(read)
    actual = _hit(12, 0x20002155, 3, 0x08, _META_N)

    checker, sample = _e1_comparison(read, expected, classification, actual)
    checker.check(sample)
    checker.require_drained()

    checker, sample = _e1_comparison(read, {**actual, **change}, "unique_hit", actual)
    with pytest.raises(AssertionError, match=rf"ordinary response {re.escape(field)} mismatch"):
        checker.check(sample)


@pytest.mark.parametrize(("tag", "field", "change"), [
    pytest.param(0x8123, "hit", {"hit": True}, id="invalid-match-false-hit"),
    pytest.param(0x20002155, "set", {"set": 13}, id="high-tag-wrong-set"),
])
def test_checker_miss_compares_only_contract_fields(known_history, tag, field, change):
    read = Read(12, tag)
    expected, classification = known_history.expect(read)
    first = {**_miss(12), "tag": 0x2155, "way": 3, "way_oh": 0x08, "meta": _META_M}
    second = {**_miss(12), "tag": 0x13579, "way": 4, "way_oh": 0x10, "meta": _META_S}

    for actual in (first, second):
        checker, sample = _e1_comparison(read, expected, classification, actual)
        checker.check(sample)
        checker.require_drained()

    checker, sample = _e1_comparison(read, expected, classification, {**second, **change})
    with pytest.raises(AssertionError, match=rf"ordinary response {field} mismatch"):
        checker.check(sample)
