"""Bounded lane-0 CopyBack DATA-credit histories from the frozen parent inputs."""

from suites.cache.l2 import ROOT as SUITE_ROOT
from ucv.runtime import historical_path

import hashlib
import json
from pathlib import Path

import pytest

from suites.cache.l2.testbenches.l2top.checker import CopybackLedger, check_copyback_data
from suites.cache.l2.testbenches.l2top.env import replay_public_inputs


WORKSPACE = historical_path("l2", "l2top")
INPUTS = WORKSPACE / "operator_inputs" / "copyback-20261216"
LANE = "auto_inner_l1_l2_fabric_in_0_"
LIBRARY_SHA256 = "0827f857a2d87b6658e3ddc0999303dde9208a0b2262aa82c6eea5f248b34a49"


@pytest.mark.parametrize(
    ("hold", "edge_count", "vector_sha256", "origin_sha256"),
    [
        pytest.param(
            0, 1441,
            "f18c0776f45f41c1b6335fd569d154e3211a7afb81d152e5481412cf6fd9c454",
            "3ea66819a6a8cd066a2b64b59dda804f5d5f3a0ad76150e9d84796392ad2758d",
            id="early",
        ),
        pytest.param(
            52, 1469,
            "0881e4d994dab1da6876a05f173042ec44375063e295341673630b6a0a6034d4",
            "88b2a8f3b8e2a8aaa150383359bab236035dba3e81e546e5fcf7638b977594d6",
            id="delayed",
        ),
    ],
)
def test_copyback_credits(l2top_registered_l2top, record_property, hold, edge_count, vector_sha256, origin_sha256):
    library = SUITE_ROOT / "dut/l2top/libUTL2TopDut.so"
    from suites.cache.l2.testbenches.l2top.env.k3_build import check_k3_library
    check_k3_library(library, LIBRARY_SHA256)
    data = (INPUTS / f"{hold}-inputs.json").read_bytes()
    assert hashlib.sha256(data).hexdigest() == vector_sha256
    vector = json.loads(data)
    assert vector["source"] == origin_sha256 and vector["edges"] == edge_count
    record_property("parent_source_sha256", origin_sha256)
    record_property("parent_vector_sha256", vector_sha256)
    changes = {int(edge): values for edge, values in vector["changes"].items()}
    ledger = CopybackLedger(delayed=bool(hold))

    def observe(edge, read):
        ledger.observe(
            edge,
            lambda channel, name: read(f"{LANE}{channel}_{name}"),
            lambda name: read("io_chi_" + name),
        )

    replay_public_inputs(l2top_registered_l2top, changes, edge_count, observe)
    ledger.finish(edge_count)


@pytest.mark.selftest
def test_copyback_data_rejects_valid_wrong_payload_and_dbid():
    # Independently encoded first beat with DBID 5, little-endian payload 2,
    # odd parity on each byte, full byte enables, and no poison.
    flit = (2 << 4) | (5 << 26) | (2 << 49) | (6 << 55)
    flit |= 0xffffffff << 98
    flit |= 2 << 130
    flit |= 0xfffffffe << 386
    check_copyback_data(flit, dbid=5, beat=0, payload=2)
    wrong_payload = flit ^ (1 << 130) ^ (1 << 386)
    with pytest.raises(AssertionError, match="DAT payload"):
        check_copyback_data(wrong_payload, dbid=5, beat=0, payload=2)
    wrong_dbid = flit ^ (3 << 26)
    with pytest.raises(AssertionError, match="DAT DBID"):
        check_copyback_data(wrong_dbid, dbid=5, beat=0, payload=2)
