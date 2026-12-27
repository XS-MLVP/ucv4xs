"""Replay the controlled overlap and bypass histories at the registered L2Top boundary."""

from suites.cache.l2 import ROOT as SUITE_ROOT
from ucv.runtime import historical_path
import csv
import hashlib
import json
from pathlib import Path

import pytest

from suites.cache.l2.testbenches.l2top.checker import DualIssueLedger, check_dual_d_data, copyback_field
from suites.cache.l2.testbenches.l2top.env import replay_public_inputs
from suites.cache.l2.testbenches.l2top.transactions import PEER_DAT


WORKSPACE = historical_path("l2", "l2top")
INPUTS = WORKSPACE / "operator_inputs" / "dual-issue-20261217"
PORTS_SHA256 = "a67f88e5a8cd2bb76a54bc882a739dbf2c5f7de6b0bb64b2b9ebb97a85e23026"
LIBRARY_SHA256 = "0827f857a2d87b6658e3ddc0999303dde9208a0b2262aa82c6eea5f248b34a49"
EDGE_COUNT = 1312


@pytest.mark.parametrize(
    ("case", "overlap", "vector_sha256", "source_sha256"),
    [
        pytest.param(
            "dual1", True,
            "38807572227586b7245b3a2ebf69d49d53df7d59e2bc51eaa035eadbdc78b662",
            "339c1321cf5a6056f59a997fd1d3ed5d6bd3f5bb7d5c31577afc5281b9234e69",
            id="overlap",
        ),
        pytest.param(
            "dual2", False,
            "bdcc5c7df1a5680c19805f0e0f693788c82ed6b96818c8f0f7993e201dba494b",
            "43bd34e0131410b86202abef0cee92cd30105abf1bbabad51a8eaeb6851c07f5",
            id="spaced",
        ),
    ],
)
def test_dual_issue_replay(l2top_registered_l2top, record_property, case, overlap, vector_sha256, source_sha256):
    library = SUITE_ROOT / "dut/l2top/libUTL2TopDut.so"
    from suites.cache.l2.testbenches.l2top.env.k3_build import check_k3_library
    check_k3_library(library, LIBRARY_SHA256)
    with (INPUTS / case / "parent.fst").open("rb") as source:
        assert hashlib.file_digest(source, "sha256").hexdigest() == source_sha256

    port_table = (WORKSPACE / "operator_inputs" / "rtl2spec" / "evidence" / "ports.csv").read_bytes()
    assert hashlib.sha256(port_table).hexdigest() == PORTS_SHA256
    widths = {
        row["name"]: int(row["width"])
        for row in csv.DictReader(port_table.decode().splitlines())
        if row["direction"] == "input" and row["name"] != "clock"
    }
    assert len(widths) == 221
    raw = (INPUTS / "dual-outer" / f"{case}.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == vector_sha256
    vector = json.loads(raw)
    assert vector["edges"] == EDGE_COUNT
    changes = {int(edge): values for edge, values in vector["changes"].items()}
    assert changes[0].keys() == widths.keys()
    for edge, values in changes.items():
        for name, value in values.items():
            assert 0 <= value < 1 << widths[name], (edge, name, value)

    record_property("parent_source_sha256", source_sha256)
    record_property("parent_vector_sha256", vector_sha256)
    ledger = DualIssueLedger(overlap=overlap)
    replay_public_inputs(l2top_registered_l2top, changes, EDGE_COUNT, ledger.observe)
    ledger.finish()

    # A fully valid but reordered peer payload must fail the same D comparator.
    wrong_first_beat = copyback_field(PEER_DAT[1], 130, 256)
    with pytest.raises(AssertionError, match="D beat 0 payload"):
        check_dual_d_data(wrong_first_beat, 0)
