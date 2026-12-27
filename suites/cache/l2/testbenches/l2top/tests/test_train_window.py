"""Replay frozen public input histories and check independently mapped translations."""

from ucv.runtime import historical_path
import csv
import hashlib
import json
from collections import deque
from pathlib import Path

import pytest


ROOT = historical_path("l2", "l2top")
HERE = ROOT / "operator_inputs" / "train-window-20261216"
HASHES = {
    "ports": "a67f88e5a8cd2bb76a54bc882a739dbf2c5f7de6b0bb64b2b9ebb97a85e23026",
    "inputs": 221,
    "cases": {
        "long": {
            "fst": "a6a2f72ffd584d6ed40989334047ae4a5e2a7acf3a1eab80b8c3ac43345509c6",
            "vector": "6d15e7cb3f51cb521376badc82bab55d3983bed3636942abcc073dcb4d552daf",
            "edges": 67709,
        },
        "deny": {
            "fst": "4ff690dc9679a635712e5f22bb588da5c2f3c9f2ee79ad18d43e5678c5fde900",
            "vector": "443281572e7108ac863d6e2505882148f1fe4b8709d6e51b3f94d528a4e9b692",
            "edges": 67709,
        },
        "remap": {
            "fst": "0b27ae776fe9879390ed5f137c36c31c4b57e5d568c8f6ce77d9a6b47c8fbbf5",
            "vector": "9040c285008ad055317c20f5f07ce11fe69a4f0d9e5d834edb483b44cf231d43",
            "edges": 67709,
        },
    },
}
LINK = "io_chi_"
PMPLD = "io_l2_pmp_resp_ld"
VIRTUAL_BASE = 0x8001000000
PHYSICAL_BASE = 0x81000000
TARGET_VIRTUAL_PAGE = 0x8001023000
TARGET_PHYSICAL_PAGE = 0x81023000
REMAP_OFFSET = 0x400000


def bits(value, low, width):
    return (value >> low) & ((1 << width) - 1)


def paired(address, expected):
    assert address == expected, (
        f"incorrect physical target {address:#x} != {expected:#x}"
    )


def expected_physical_address(virtual_address, variant):
    assert VIRTUAL_BASE <= virtual_address < VIRTUAL_BASE + 0x1000000
    physical_address = PHYSICAL_BASE + virtual_address - VIRTUAL_BASE
    if variant == "remap" and virtual_address >> 12 == TARGET_VIRTUAL_PAGE >> 12:
        physical_address += REMAP_OFFSET
    return physical_address


@pytest.mark.parametrize("variant", ["long", "deny", "remap"])
def test_train_window(l2top_registered_l2top, record_property, variant):
    dut = l2top_registered_l2top
    ports = dut.GetXPort()
    pins = {key: ports.Get(key) for key in ports.GetKeys()}
    config = HASHES["cases"][variant]

    port_table = (
        ROOT / "operator_inputs" / "rtl2spec" / "evidence" / "ports.csv"
    ).read_bytes()
    assert hashlib.sha256(port_table).hexdigest() == HASHES["ports"]
    widths = {
        row["name"]: int(row["width"])
        for row in csv.DictReader(port_table.decode().splitlines())
        if row["direction"] == "input" and row["name"] != "clock"
    }
    assert len(widths) == HASHES["inputs"]

    raw_vector = (HERE / f"{variant}.json").read_bytes()
    assert hashlib.sha256(raw_vector).hexdigest() == config["vector"]
    record_property("parent_vector_sha256", config["vector"])
    record_property("parent_source_sha256", config["fst"])
    vector = json.loads(raw_vector)
    assert vector["edges"] == config["edges"]
    changes = {int(edge): values for edge, values in vector["changes"].items()}
    assert changes[0].keys() == widths.keys()
    assert changes[0]["reset"] == 1
    assert min(changes) == 0 and max(changes) < vector["edges"]

    from ..env import current_inputs
    live = {name: pin for name, pin in pins.items() if name != "clock" and pin.IsInIO()}
    changes = current_inputs(changes, live)
    for name in widths.keys() & live.keys():
        assert widths[name] == (live[name].W() or 1), name
    widths = {name: pin.W() or 1 for name, pin in live.items()}

    def get(name):
        return int(pins[name].value)

    def chi(name):
        return get(LINK + name)

    demand_addresses = set(
        range(PHYSICAL_BASE, PHYSICAL_BASE + 2209 * 64, 64)
    )
    pending_translations = deque()
    translation_requests = []
    translation_responses = []
    denied_responses = []
    active_transactions = {}
    outstanding_acks = set()
    credits = {"tx_req": 0, "tx_rsp": 0, "rx_dat": 0}
    demand_reads = 0

    for edge in range(vector["edges"]):
        for name, value in changes.get(edge, {}).items():
            assert 0 <= value < 1 << widths[name]
            pins[name].ImmSet(value)

        dut.RefreshComb()
        if not get("reset"):
            if get("io_l2_tlb_req_req_valid"):
                assert get("io_l2_tlb_req_req_bits_fromHwPrefetch")
                virtual_address = get("io_l2_tlb_req_req_bits_vaddr")
                assert VIRTUAL_BASE <= virtual_address < VIRTUAL_BASE + 0x1000000
                pending_translations.append(virtual_address)
                translation_requests.append(virtual_address)

            if get("io_l2_tlb_req_resp_valid"):
                assert pending_translations, "translation response without a request"
                virtual_address = pending_translations.popleft()
                expected_address = expected_physical_address(virtual_address, variant)
                paired(get("io_l2_tlb_req_resp_bits_paddr_0"), expected_address)
                assert not get("io_l2_tlb_req_resp_bits_miss")
                translation_responses.append(virtual_address)

            if get(PMPLD):
                assert variant == "deny"
                denied_responses.append(edge)

            for channel in credits:
                if chi(channel + "_flitv"):
                    assert credits[channel] > 0, (channel, edge)
                    credits[channel] -= 1

            if chi("tx_req_flitv"):
                flit = chi("tx_req_flit")
                address, transaction_id = bits(flit, 72, 48), bits(flit, 26, 12)
                assert bits(flit, 62, 7) == 0x26
                assert bits(flit, 69, 3) == 6
                assert transaction_id not in active_transactions
                active_transactions[transaction_id] = []

                if address in demand_addresses:
                    demand_addresses.remove(address)
                    demand_reads += 1
                else:
                    assert address % 64 == 0
                    assert PHYSICAL_BASE <= address < PHYSICAL_BASE + 0x1000000
                    if address in (
                        TARGET_PHYSICAL_PAGE,
                        TARGET_PHYSICAL_PAGE + REMAP_OFFSET,
                    ):
                        expected_target = expected_physical_address(
                            TARGET_VIRTUAL_PAGE, variant
                        )
                        paired(address, expected_target)

            if chi("rx_dat_flitv"):
                flit = chi("rx_dat_flit")
                transaction_id, dbid = bits(flit, 26, 12), bits(flit, 65, 12)
                assert transaction_id in active_transactions
                assert bits(flit, 49, 4) == 4
                assert bits(flit, 53, 2) == 0
                assert bits(flit, 55, 3) == 2
                assert bits(flit, 130, 256) == 0

                if not active_transactions[transaction_id]:
                    assert dbid not in outstanding_acks
                    outstanding_acks.add(dbid)
                active_transactions[transaction_id].append(
                    (bits(flit, 79, 2), dbid)
                )
                if len(active_transactions[transaction_id]) == 2:
                    assert active_transactions.pop(transaction_id) == [
                        (0, dbid),
                        (2, dbid),
                    ]

            if chi("tx_rsp_flitv"):
                response = chi("tx_rsp_flit")
                assert bits(response, 38, 5) == 2
                assert bits(response, 4, 11) == 2
                outstanding_acks.remove(bits(response, 26, 12))

            for channel in credits:
                credits[channel] += chi(channel + "_lcrdv")

        dut.Step(1)

    assert demand_reads == 2209 and not demand_addresses
    assert not pending_translations
    assert len(translation_requests) == len(translation_responses)
    assert bool(denied_responses) == (variant == "deny")
    assert not active_transactions and not outstanding_acks

    with pytest.raises(AssertionError, match="incorrect physical target"):
        paired(
            expected_physical_address(TARGET_VIRTUAL_PAGE, variant) ^ REMAP_OFFSET,
            expected_physical_address(TARGET_VIRTUAL_PAGE, variant),
        )
