"""Replay and check the frozen outer L2Top data-path histories."""

from suites.cache.l2 import ROOT as SUITE_ROOT
from ucv.runtime import historical_path

import csv
import hashlib
import json
from pathlib import Path

import pytest

from suites.cache.l2.testbenches.l2top.checker import (
    _check_cache_grant,
    _check_cache_req,
    check_copyback_data,
    check_recent_request_stream,
    check_serial_cache_stream,
    copyback_field,
)
from suites.cache.l2.testbenches.l2top.env import replay_public_inputs
from suites.cache.l2.testbenches.l2top.env.cache_stream import CacheStreamMonitor, RecentRequestMonitor
from suites.cache.l2.testbenches.l2top.model import cache_copyback_lines, cache_hot_read_lines, cache_reverse_lines


ROOT = historical_path("l2", "l2top")
OPERATIONS = ROOT / "operator_inputs"
NATIVE_SHA = "0827f857a2d87b6658e3ddc0999303dde9208a0b2262aa82c6eea5f248b34a49"
PORTS_SHA = "a67f88e5a8cd2bb76a54bc882a739dbf2c5f7de6b0bb64b2b9ebb97a85e23026"
PEER_SHA = "3ec700b763d349532b88488543c2915e4232cebb04e04a97f179b2a3172550fa"
PREFETCHER_SHA = "f8238e083cecf8f80ab776c6498c906181b71f2e3d5ed390ea481e201ee56a04"

PROJECTIONS = {
    "hot-read": (
        "data-ways-384-20261218/twice", "parent.fst", 10447,
        "a9647e93290b42357fd3111fb1421297921c590488bceb08a39fa09075d0b492",
        "192ecf2f39ba2270838c36d95a7da2c3d81140ea5e132653e43c96ab6f2e60e7",
        "build",
    ),
    "reverse": (
        "reverse-384-20261218/reverse", "parent.fst", 12943,
        "9bb15805b9535cfb1c59dbcc2a5b09f5c440668505a30c6a395113a03bf949cc",
        "92f56405c40e862c825ca2ae965caae0906b5ce8863289185dade6a6913f93d9",
        "build",
    ),
    "copyback": (
        "copybanks-64-20261218/stripe", "wb.fst", 5509,
        "b4f08b94c7c9008739b2bf8d11716c6b6d74236a3d7db4835a20a88e8172a21d",
        "26e54b4480c43201096bf8bb9b7693a654fdd61bbdd87d11c5552c08ca833d0c",
        "build_sha256",
    ),
}
# Fixed negative/positive offsets from Prefetcher.scala:310–347, in issue order.
PBOP = (
    -32, -30, -27, -25, -24, -20, -18, -16, -15, -12, -10, -9, -8, -6, -5, -4, -3, -2, -1,
    1, 2, 3, 4, 5, 6, 8, 9, 10, 12, 15, 16, 18, 20, 24, 25, 27, 30,
)
VBOP = (
    -117, -147, -91, 117, 147, 91, -256, -250, -243, -240, -225, -216, -200,
    -192, -180, -162, -160, -150, -144, -135, -128, -125, -120, -108, -100,
    -96, -90, -81, -80, -75, -72, -64, -60, -54, -50, -48, -45, -40, -36,
    32, 36, 40, 45, 48, 50, 54, 60, 64, 72, 75, 80, 81, 90, 96, 100, 108,
    120, 125, 128, 135, 144, 150, 160, 162, 180, 192, 200, 216, 225, 240, 243, 250,
)


def _bound(path, digest):
    with path.open("rb") as stream:
        assert hashlib.file_digest(stream, "sha256").hexdigest() == digest, path
    return path


def _projection(variant):
    directory, fst, edge_count, fst_sha, vector_sha, build_key = PROJECTIONS[variant]
    source = OPERATIONS / directory
    from suites.cache.l2.testbenches.l2top.env.k3_build import check_k3_library
    check_k3_library(SUITE_ROOT / "dut/l2top/libUTL2TopDut.so", NATIVE_SHA)
    _bound(source / fst, fst_sha)
    assert json.loads((source / "events.json").read_bytes())[build_key] == NATIVE_SHA
    saved = json.loads(_bound(source / "outer.json", vector_sha).read_bytes())
    assert saved["source"] == fst_sha and saved["edges"] == edge_count
    table = _bound(ROOT / "operator_inputs/rtl2spec/evidence/ports.csv", PORTS_SHA)
    with table.open(newline="") as stream:
        widths = {row["name"]: int(row["width"]) for row in csv.DictReader(stream)
                  if row["direction"] == "input" and row["name"] != "clock"}
    changes = {int(edge): values for edge, values in saved["changes"].items()}
    assert len(widths) == 221 and changes[0].keys() == widths.keys()
    for edge, values in changes.items():
        assert 0 <= edge < edge_count
        for pin, value in values.items():
            assert isinstance(value, int) and 0 <= value < 1 << widths[pin], (edge, pin, value)
    assert [(edge, values["reset"]) for edge, values in sorted(changes.items()) if "reset" in values] == [
        (0, 1), (6, 0),
    ]
    return changes, edge_count, fst_sha, vector_sha


def _templates():
    peer = ROOT / "operator_inputs/l2top-cdp-cross-20261215/peer-template.log"
    lines = _bound(peer, PEER_SHA).read_text().splitlines()
    words = tuple(int(line.split()[-1], 16) for line in lines if line.startswith("RN DAT "))
    assert len(words) == 2
    for beat, word in enumerate(words):
        assert tuple(copyback_field(word, low, width) for low, width in (
            (49, 4), (53, 2), (55, 3), (79, 2), (418, 4),
        )) == (4, 0, 2, 2 * beat, 0)
    assert copyback_field(words[0], 65, 12) == copyback_field(words[1], 65, 12)
    return words


@pytest.mark.parametrize("variant", PROJECTIONS)
def test_serial_cache_data_paths(l2top_reset_asserted_before_first_eval, record_property, variant):
    dut = l2top_reset_asserted_before_first_eval
    changes, edges, fst_sha, vector_sha = _projection(variant)
    templates = _templates()
    if variant == "hot-read":
        lines = cache_hot_read_lines()
    elif variant == "reverse":
        lines = cache_reverse_lines()
    else:
        lines = cache_copyback_lines(copyback_field(templates[0], 65, 12))
    monitor = CacheStreamMonitor(dut)
    training = {}
    if variant == "reverse":
        _bound(OPERATIONS / "reverse-384-20261218/Prefetcher.scala", PREFETCHER_SHA)
        training = {engine: RecentRequestMonitor(dut, engine, offsets)
                    for engine, offsets in (("pbop", PBOP), ("vbop", VBOP))}

    def observe(edge, read):
        monitor.sample(edge, read)
        for rr_monitor in training.values():
            rr_monitor.sample(edge)

    replay_public_inputs(dut, changes, edges, observe)
    check_serial_cache_stream(lines, monitor, templates, edges)
    if training:
        for engine, offsets, width, attribute in (
            ("pbop", PBOP, 7, "pa"), ("vbop", VBOP, 10, "va"),
        ):
            addresses = tuple(getattr(line, attribute) for line in lines)
            hits = check_recent_request_stream(addresses, offsets, width, training[engine].samples)
            record_property(engine + "_rr_hits", hits)
    record_property("parent_source_sha256", fst_sha)
    record_property("parent_vector_sha256", vector_sha)
    record_property("slice_acquisitions", [sum(line.slice == index for line in lines) for index in range(4)])
    print(f"{variant}: {len(lines)} closed lines, {len(monitor.tl)} TL and {len(monitor.chi)} CHI events")


@pytest.mark.selftest
def test_serial_cache_stream_checker_controls():
    cached = cache_hot_read_lines()[0]
    low, high = cached.payload
    assert low != high
    grant = (5, 1, 6, 0, 3, 0, 0, low)
    _check_cache_grant(grant, (3, 1), low)
    with pytest.raises(AssertionError, match="GrantData fields"):
        _check_cache_grant((*grant[:-1], high), (3, 1), low)
    req = (0x26 << 62) | (6 << 69) | (cached.pa << 72)
    _check_cache_req(req, 0x26, cached.pa)
    with pytest.raises(AssertionError, match="CHI request"):
        _check_cache_req(req, 0x26, cached.pa + 64)

    addresses = (0x1040, 0x1000)
    samples = [
        (10, (0, 0x1040, 127), None, None, None),
        (12, None, None, (0, 0), None),
        (13, None, None, None, (0, 0)),
        (14, None, 0x1040, None, None),
        (15, (0, 0x1000, 127), None, None, None),
        (17, None, None, (0, 1), None),
        (18, None, None, None, (0, 1)),
        (19, None, 0x1000, None, None),
    ]
    assert check_recent_request_stream(addresses, (-1,), 7, samples) == 1
    wrong_hit = [*samples[:5], (17, None, None, (0, 0), None), *samples[6:]]
    with pytest.raises(AssertionError, match="RR response"):
        check_recent_request_stream(addresses, (-1,), 7, wrong_hit)

    # Known beat payload 2, with independent odd parity across all 32 bytes.
    dat = ((2 << 4) | (5 << 26) | (2 << 49) | (6 << 55) | (0xFFFFFFFF << 98)
           | (2 << 130) | (0xFFFFFFFE << 386))
    check_copyback_data(dat, 5, 0, 2)
    for bit, diagnostic in (
        (26, "DBID"), (79, "beat order"), (98, "byte enables"),
        (386, "parity"), (418, "poison"), (130, "payload"),
    ):
        with pytest.raises(AssertionError, match=diagnostic):
            check_copyback_data(dat ^ (1 << bit), 5, 0, 2)
