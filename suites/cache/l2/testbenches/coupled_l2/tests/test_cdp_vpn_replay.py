"""Replay the accepted 196-transaction CDP/VPN history on CoupledL2."""

from ucv.runtime import historical_path

import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

import pytest

from ..env.bundle import KEYWORD_INPUTS

from suites.cache.l2.testbenches.coupled_l2.env.bundle import CoupledL2Bundle, Field


WORKSPACE = historical_path("l2", "coupled_l2")
INPUT_DIR = WORKSPACE / "operator_inputs" / "cdp-vpn-196-20261218"
SEPARATE_DIR = INPUT_DIR / "separate"
PORTS_PATH = WORKSPACE / "operator_inputs" / "rtl2spec" / "evidence" / "ports.csv"

REVIEW_SHA = "41ebff1351097ab420460596f1d5631e94f41d4f906cda9bda50f10b77e610d6"
PORTS_SHA = "b451c4657ee9aa44db8acb77374a0cba193a109610eead7e1e11c42cb9643986"
PORTS_INNER_SHA = PORTS_SHA
INNER_SHA = "77a279cebea21fe4a84ec816ca7dcadb106622083ab6e895aa90a300ab118a33"
OUTER_SHA = "478c8492fdbc1b27e3bb28dabf0a27b9d99e7a62a327d914a7e286634cbfc17e"
PARENT_FST_SHA = "34c7953e03efea45db26f487276bb91c8ca8ba5fae6cdd5ecee94c9876da5d01"
TRAINS_SHA = "797d728ccdba362d2088697ce91904870f5cac3434d113e370d108bb3c94b5c7"
EVENTS_SHA = "391aa44c170919da96c91ced572ed02ce29bdb90a034e16c040c89d90bbe1a0a"
TRANSACTION_COUNT = 196
EDGE_COUNT = 7303
LINE_BYTES = 64
PAGE_BYTES = 4096
PA_BASE = 0x81000000
VA_BASE = 0x200000000
CHI = "io_lcreditCHI_"
TOP = "CoupledL2Dut_top.CoupledL2"
CDP = TOP + ".prefetcher.cdp."
L1_A_FIELDS = (
    "opcode", "param", "size", "source", "address", "corrupt",
    "user_alias", "user_needHint", "user_reqSource", "user_vaddr",
)


def _sha256(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def _read_bound(path, expected_sha):
    raw = path.read_bytes()
    actual_sha = hashlib.sha256(raw).hexdigest()
    assert actual_sha == expected_sha, f"input digest changed for {path}: {actual_sha}"
    return raw


def _bits(value, low, width):
    return (value >> low) & ((1 << width) - 1)


def _fold_xor(value, width):
    mask = (1 << width) - 1
    folded = 0
    while value:
        folded ^= value & mask
        value >>= width
    return folded


def _derive_transaction(index):
    offset = index % 64
    pa = PA_BASE + PAGE_BYTES * index + LINE_BYTES * offset
    va = VA_BASE + (offset << 21) + PAGE_BYTES * index + LINE_BYTES * offset
    va_tag = va >> 25
    return {
        "index": index,
        "pa": pa,
        "va": va,
        "lane": index % 4,
        "alias": (va >> 12) & 3,
        "user_vaddr": va >> 6,
        "main": ((va >> 23) & 3) ^ _fold_xor(va_tag, 2),
        "sub": ((va >> 21) & 3) ^ _fold_xor(va >> 23, 2),
        "tag": _fold_xor(va_tag, 10),
    }


def _equal(label, actual, expected):
    assert actual == expected, (
        f"{label} mismatch: observed={actual!r}, expected={expected!r}"
    )


def _odd_byte_check(payload):
    return sum(
        (byte.bit_count() % 2 == 0) << index
        for index, byte in enumerate(payload.to_bytes(32, "little"))
    )


def _public_fields(pins, lane, channel, fields):
    return tuple(
        int(pins[f"auto_in_{lane}_{channel}_bits_{field}"].value)
        for field in fields
    )


def _sample(pins):
    return tuple(int(pin.value) for pin in pins)


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
def test_cdp_vpn_196_inner_replay(coupled_l2_native_dut, record_property):
    """Check legal per-lane transactions, their CHI peer and VPN train requests."""
    review = _read_bound(INPUT_DIR / "review.md", REVIEW_SHA)
    assert review
    assert _sha256(PORTS_PATH) == PORTS_INNER_SHA
    assert _sha256(SEPARATE_DIR / "outer.json") == OUTER_SHA
    assert _sha256(SEPARATE_DIR / "parent.fst") == PARENT_FST_SHA
    assert _sha256(SEPARATE_DIR / "trains.json") == TRAINS_SHA
    assert _sha256(SEPARATE_DIR / "events.json") == EVENTS_SHA

    inner_raw = _read_bound(SEPARATE_DIR / "inner.json", INNER_SHA)
    vector = json.loads(inner_raw)
    assert vector["source"] == PARENT_FST_SHA
    assert vector["edges"] == EDGE_COUNT

    changes = {int(edge): delta for edge, delta in vector["changes"].items()}
    assert changes and min(changes) == 0 and max(changes) < EDGE_COUNT
    expected_transactions = [
        _derive_transaction(index) for index in range(TRANSACTION_COUNT)
    ]

    port_rows = tuple(
        Field(row["name"], int(row["width"]), row["direction"])
        for row in csv.DictReader(
            _read_bound(PORTS_PATH, PORTS_INNER_SHA).decode().splitlines()
        )
    )
    assert len(port_rows) == 321 and len(changes[0]) == 150
    port_rows += tuple(Field(name, 1, "input") for name in KEYWORD_INPUTS)
    changes[0].update(dict.fromkeys(KEYWORD_INPUTS, 0))
    binding = CoupledL2Bundle(coupled_l2_native_dut, port_rows)
    assert len(binding.metadata) == 325

    port = coupled_l2_native_dut.GetXPort()
    pins = {name: port.Get(name) for name in port.GetKeys()}
    input_pins = {
        name: pin for name, pin in pins.items()
        if name != "clock" and pin.IsInIO()
    }
    widths = {
        row.name: row.width
        for row in port_rows
        if row.direction == "input" and row.name != "clock"
    }
    assert len(input_pins) == 154
    assert input_pins.keys() == widths.keys() == changes[0].keys()

    def bind_internal(name, *, required=True):
        signal = coupled_l2_native_dut.GetInternalSignal(CDP + name)
        if required:
            assert signal is not None, f"native signal unavailable: {CDP + name}"
        return signal

    vpn_valid = bind_internal("vpnTable.io_trainReq_valid")
    vpn_fields = {
        name: bind_internal("vpnTable.io_trainReq_bits_" + name)
        for name in ("mainIdx", "subIdx", "tag", "targetWay", "allocMain", "allocSub")
    }
    vpn_update_gate = bind_internal("vpnTable._GEN_71", required=False)

    filter_valid = bind_internal("filterTable.io_trainReq_valid")
    filter_ready = bind_internal("filterTable.io_trainReq_ready")
    filter_set = bind_internal("filterTable.io_trainReq_bits_set")
    filter_way = bind_internal("filterTable.io_trainReq_bits_way")
    filter_tag = bind_internal("filterTable.io_trainReq_bits_tag")

    def value(name):
        return int(pins[name].value)

    def chi(name):
        return value(CHI + name)

    def tl(lane, channel, suffix):
        return value(f"auto_in_{lane}_{channel}_{suffix}")

    chi_credit_inputs = {
        channel: pins[CHI + channel + "_lcrdv"]
        for channel in ("tx_req", "tx_rsp")
    }
    rx_dat_credit = pins[CHI + "rx_dat_lcrdv"]
    up_pins = tuple(
        pins[CHI + name]
        for name in (
            "tx_linkactivereq", "tx_linkactiveack",
            "rx_linkactivereq", "rx_linkactiveack",
            "rxsactive", "txsactive", "syscoreq", "syscoack",
        )
    )
    rx_destinations = tuple(
        coupled_l2_native_dut.GetInternalSignal(f"{TOP}.slices_{lane}.io_out_rx_dat_valid")
        for lane in range(4)
    )
    assert all(signal is not None for signal in rx_destinations)
    rx_slice_fields = {
        lane: (
            coupled_l2_native_dut.GetInternalSignal(
                f"{TOP}.slices_{lane}.io_out_rx_dat_bits_txnID"
            ),
            coupled_l2_native_dut.GetInternalSignal(
                f"{TOP}.slices_{lane}.io_out_rx_dat_bits_dataID"
            ),
        )
        for lane in range(4)
    }
    assert all(all(fields) for fields in rx_slice_fields.values())

    tx_credits = {"tx_req": 0, "tx_rsp": 0}
    rx_dat_credits = 0
    projected_levels = {}
    current = None
    next_index = 0
    accepted_a = []
    grant_data = []
    grant_acks = []
    releases = []
    release_acks = []
    chi_requests = []
    chi_data = []
    chi_acks = []
    live_transactions = {}
    training = []
    filter_observations = []
    stalled_filter = None
    forbidden_chi = (
        CHI + "tx_dat_flitv",
        CHI + "rx_rsp_flitv",
        CHI + "rx_snp_flitv",
    )
    reset_levels = []
    reset_training_observations = []
    previous_reset = None
    negative_controls = []

    for edge in range(EDGE_COUNT):
        delta = changes.get(edge, {})
        for name, new_value in delta.items():
            assert name in input_pins, (edge, name)
            assert 0 <= new_value < 1 << widths[name], (edge, name, new_value)
            input_pins[name].ImmSet(new_value)
        projected_levels.update(delta)

        assert coupled_l2_native_dut.GetXClock().GetHalfTick() == 2 * edge
        coupled_l2_native_dut.RefreshComb()
        levels = {name: int(pin.value) for name, pin in input_pins.items()}
        _equal(f"pre-rise input projection at edge {edge}", levels, projected_levels)
        assert set(projected_levels) == input_pins.keys()

        if "reset" in delta and delta["reset"] != previous_reset:
            reset_levels.append(delta["reset"])
            previous_reset = delta["reset"]
        if edge == 0:
            assert set(delta) == input_pins.keys()
            assert delta["reset"] == 1
        if value("reset"):
            assert not any(
                tl(lane, channel, "valid")
                for lane in range(4) for channel in ("a", "c", "d", "e")
            ), (edge, "traffic during independent reset")
            assert not any(chi(name) for name in (
                "tx_req_flitv", "tx_rsp_flitv", "rx_dat_flitv",
            )), (edge, "CHI traffic during independent reset")
            reset_training_observations.append({
                "edge": edge,
                "trainReq_valid_observed": int(vpn_valid.value),
                "write_predicate_observed": (
                    int(vpn_update_gate.value)
                    if vpn_update_gate is not None else None
                ),
            })
            coupled_l2_native_dut.Step(1)
            continue

        assert not any(value(name) for name in forbidden_chi), (
            edge, "unexpected CHI channel"
        )
        assert not value("io_l2_tlb_req_req_valid"), (
            edge, "unexpected translation request"
        )

        lane_valids = {}
        for lane in range(4):
            lane_valids[lane] = {
                channel: tl(lane, channel, "valid")
                for channel in ("a", "b", "c", "d", "e")
            }
            assert lane_valids[lane]["b"] == 0, (edge, lane, "unexpected Probe")
        a_lanes = [lane for lane in range(4) if lane_valids[lane]["a"]]
        if a_lanes:
            assert len(a_lanes) == 1 and current is None, (
                edge, "overlapping or duplicate A offer", a_lanes, current
            )
            index = next_index
            assert index < TRANSACTION_COUNT, (edge, "extra A offer", index)
            expected = expected_transactions[index]
            lane = a_lanes[0]
            _equal("A lane route", lane, expected["lane"])
            observed = _public_fields(pins, lane, "a", L1_A_FIELDS)
            expected_fields = (
                6, 0, 6, observed[3], expected["pa"], 0, expected["alias"],
                1, 2, expected["user_vaddr"],
            )
            _equal("NtoB A fields", observed, expected_fields)
            if index == 0:
                with pytest.raises(AssertionError, match="A lane route"):
                    _equal("A lane route", lane ^ 1, expected["lane"])
                with pytest.raises(AssertionError, match="A PA"):
                    _equal("A PA", observed[4] & 0x7FFFFFFF, expected["pa"])
                with pytest.raises(AssertionError, match="A alias"):
                    _equal("A alias", observed[6] ^ 1, expected["alias"])
                negative_controls.extend(("wrong-lane", "truncated-pa", "wrong-alias"))
            if tl(lane, "a", "ready"):
                current = {
                    **expected,
                    "a_source": observed[3],
                    "grant_beats": 0,
                    "grant_sink": None,
                    "grant_cap": None,
                    "e_seen": False,
                    "c_source": None,
                    "chi_tid": None,
                    "chi_req": None,
                    "chi_dbid": None,
                    "chi_data_beats": 0,
                    "chi_ack": False,
                    "slice_data_beats": 0,
                    "release_ack": False,
                }
                accepted_a.append((edge, lane, observed))
                next_index += 1

        if current is not None:
            lane = current["lane"]
            for other_lane in range(4):
                if other_lane != lane:
                    assert not any(lane_valids[other_lane][channel] for channel in ("a", "c", "d", "e")), (
                        edge, other_lane, "unexpected lane activity"
                    )

        if chi("tx_req_flitv"):
            assert current is not None and current["chi_tid"] is None, (
                edge, "CHI REQ without one new accepted A", current
            )
            assert _sample(up_pins) == (1,) * len(up_pins), (
                edge, "CHI link inactive"
            )
            assert tx_credits["tx_req"] > 0, (edge, "REQ credit underflow")
            tx_credits["tx_req"] -= 1
            flit = chi("tx_req_flit")
            _equal("CHI REQ opcode/address/size", (
                _bits(flit, 62, 7), _bits(flit, 72, 48), _bits(flit, 69, 3),
            ), (0x26, current["pa"], 6))
            tid = _bits(flit, 26, 12)
            assert tid not in live_transactions, (edge, "duplicate live TxnID", tid)
            dbid = current["index"] + 1
            current["chi_tid"] = tid
            current["chi_req"] = flit
            current["chi_dbid"] = dbid
            live_transactions[tid] = current
            chi_requests.append((current["index"], edge, tid, dbid, current["pa"]))

        if chi("rx_dat_flitv"):
            assert _sample(up_pins) == (1,) * len(up_pins), (
                edge, "CHI link inactive during CompData"
            )
            assert current is not None and current["chi_tid"] is not None, (
                edge, "CompData without matching REQ"
            )
            assert rx_dat_credits > 0, (edge, "DAT credit underflow")
            rx_dat_credits -= 1
            flit = chi("rx_dat_flit")
            beat = current["chi_data_beats"]
            expected_data_id = 2 * beat
            tid = _bits(flit, 26, 12)
            _equal("CompData transaction identity", tid, current["chi_tid"])
            _equal("CompData DBID/DataID", (
                _bits(flit, 65, 12), _bits(flit, 79, 2),
            ), (current["chi_dbid"], expected_data_id))
            _equal("CompData endpoint", _bits(flit, 4, 11), _bits(current["chi_req"], 15, 11))
            _equal("CompData response fields", (
                _bits(flit, 49, 4), _bits(flit, 53, 2), _bits(flit, 55, 3),
            ), (4, 0, 2))
            _equal("CompData zero line and checks", (
                _bits(flit, 98, 32), _bits(flit, 130, 256),
                _bits(flit, 386, 32), _bits(flit, 418, 4),
            ), (0xFFFFFFFF, 0, _odd_byte_check(0), 0))
            if current["index"] == 0 and beat == 0:
                with pytest.raises(AssertionError, match="CompData DataID"):
                    _equal("CompData DataID", expected_data_id ^ 2, expected_data_id)
                negative_controls.append("wrong-dataid")
            current["chi_data_beats"] += 1
            chi_data.append((current["index"], edge, tid, expected_data_id, current["chi_dbid"]))

        if chi("tx_rsp_flitv"):
            assert _sample(up_pins) == (1,) * len(up_pins), (
                edge, "CHI link inactive during CompAck"
            )
            assert current is not None and current["chi_data_beats"] == 2
            assert not current["chi_ack"], (edge, "duplicate CompAck")
            assert tx_credits["tx_rsp"] > 0, (edge, "CompAck credit underflow")
            tx_credits["tx_rsp"] -= 1
            flit = chi("tx_rsp_flit")
            _equal("CompAck DBID/opcode", (
                _bits(flit, 26, 12), _bits(flit, 38, 5),
            ), (current["chi_dbid"], 2))
            current["chi_ack"] = True
            assert live_transactions.get(current["chi_tid"]) is current
            live_transactions.pop(current["chi_tid"])
            chi_acks.append((current["index"], edge, current["chi_dbid"]))

        destinations = tuple(int(signal.value) for signal in rx_destinations)
        if any(destinations):
            assert current is not None
            _equal("inner CHI slice route", destinations, tuple(
                int(lane == current["lane"]) for lane in range(4)
            ))
            beat = current["slice_data_beats"]
            assert beat < current["chi_data_beats"], (edge, "slice data before CHI beat")
            txn_pin, data_pin = rx_slice_fields[current["lane"]]
            _equal("inner slice CHI identity", (
                int(txn_pin.value), int(data_pin.value),
            ), (current["chi_tid"] & 0x1FF, 2 * beat))
            current["slice_data_beats"] += 1

        if int(vpn_valid.value):
            index = len(training)
            assert index < TRANSACTION_COUNT and index < next_index, (
                edge, "VPN train without earlier accepted A", index, next_index
            )
            expected = expected_transactions[index]
            observed = {
                name: int(signal.value) for name, signal in vpn_fields.items()
            }
            _equal("VPN trainReq folded indices", (
                observed["mainIdx"], observed["subIdx"], observed["tag"],
            ), (expected["main"], expected["sub"], expected["tag"]))
            update_gate = (
                int(vpn_update_gate.value) if vpn_update_gate is not None else None
            )
            training.append({
                "index": index,
                "edge": edge,
                "main": observed["mainIdx"],
                "sub": observed["subIdx"],
                "tag": observed["tag"],
                "targetWay_observed": observed["targetWay"],
                "allocMain_observed": observed["allocMain"],
                "allocSub_observed": observed["allocSub"],
                "writePredicate_observed": update_gate,
            })

        filter_now = (
            int(filter_valid.value), int(filter_ready.value), int(filter_set.value),
            int(filter_way.value), int(filter_tag.value),
        )
        if stalled_filter is not None:
            assert filter_now[0] == 1 and filter_now[2:] == stalled_filter[2:], (
                edge, "FilterTable train payload changed while stalled",
                stalled_filter, filter_now
            )
        if filter_now[0]:
            filter_observations.append((edge, *filter_now))
            if filter_now[1]:
                stalled_filter = None
            else:
                stalled_filter = filter_now
        else:
            stalled_filter = None

        d_lanes = [lane for lane in range(4) if lane_valids[lane]["d"]]
        assert len(d_lanes) <= 1, (edge, "multiple D lanes", d_lanes)
        if d_lanes:
            assert current is not None and d_lanes[0] == current["lane"], (
                edge, "D routed to wrong lane", d_lanes
            )
            lane = d_lanes[0]
            d = _public_fields(
                pins, lane, "d",
                ("opcode", "param", "source", "sink", "denied", "corrupt", "data"),
            )
            if d[0] == 5:
                beat = current["grant_beats"]
                assert beat < 2 and current["chi_data_beats"] == 2
                assert current["slice_data_beats"] == 2, (edge, "GrantData before both slice DAT beats")
                _equal("GrantData fields", (
                    d[0], d[2], d[4], d[5], d[6],
                ), (5, current["a_source"], 0, 0, 0))
                if beat == 0:
                    current["grant_cap"], current["grant_sink"] = d[1], d[3]
                    assert current["grant_cap"] in (0, 1), (edge, d)
                else:
                    _equal("GrantData sink/cap identity", (
                        d[1], d[3],
                    ), (current["grant_cap"], current["grant_sink"]))
                if tl(lane, "d", "ready"):
                    current["grant_beats"] += 1
                    grant_data.append((current["index"], edge, beat, d))
            elif d[0] == 6:
                assert current["e_seen"] and current["c_source"] is not None
                assert current["grant_beats"] == 2 and current["chi_ack"]
                _equal("ReleaseAck fields", (
                    d[0], d[2], d[4], d[5],
                ), (6, current["c_source"], 0, 0))
                if tl(lane, "d", "ready"):
                    assert not current["release_ack"], (edge, "duplicate ReleaseAck")
                    current["release_ack"] = True
                    release_acks.append((current["index"], edge, d))
                    current = None
            else:
                raise AssertionError(f"unexpected D opcode {d[0]} at edge {edge}")

        if current is not None:
            lane = current["lane"]
            if lane_valids[lane]["e"]:
                assert current["grant_beats"] == 2 and not current["e_seen"], (
                    edge, "unexpected or duplicate GrantAck"
                )
                _equal("GrantAck sink", tl(lane, "e", "bits_sink"), current["grant_sink"])
                current["e_seen"] = True
                grant_acks.append((current["index"], edge, current["grant_sink"]))

            if lane_valids[lane]["c"]:
                assert current["e_seen"] and current["c_source"] is None, (
                    edge, "Release before GrantAck or duplicate Release"
                )
                fields = _public_fields(
                    pins, lane, "c",
                    ("opcode", "param", "size", "source", "address", "corrupt"),
                )
                expected_release_param = 1 if current["grant_cap"] == 0 else 2
                _equal("clean Release fields", fields, (
                    6, expected_release_param, 6, fields[3], current["pa"], 0,
                ))
                if tl(lane, "c", "ready"):
                    current["c_source"] = fields[3]
                    releases.append((current["index"], edge, fields))
            if current is not None and current["release_ack"]:
                next_index_after = current["index"]
                raise AssertionError((edge, "transaction did not retire", next_index_after))

        tx_credits["tx_req"] += int(chi_credit_inputs["tx_req"].value)
        tx_credits["tx_rsp"] += int(chi_credit_inputs["tx_rsp"].value)
        rx_dat_credits += int(rx_dat_credit.value)
        coupled_l2_native_dut.Step(1)

    assert reset_levels == [1, 0], reset_levels
    assert next_index == TRANSACTION_COUNT and current is None
    assert len(accepted_a) == len(chi_requests) == len(chi_acks) == TRANSACTION_COUNT
    assert len(chi_data) == len(grant_data) == 2 * TRANSACTION_COUNT
    assert len(grant_acks) == len(releases) == len(release_acks) == TRANSACTION_COUNT
    assert len(training) == TRANSACTION_COUNT
    assert len(live_transactions) == 0 and min(tx_credits.values()) >= 0 and rx_dat_credits >= 0
    assert coupled_l2_native_dut.GetXClock().GetHalfTick() == 2 * EDGE_COUNT

    assert [item[0] for item in chi_requests] == list(range(TRANSACTION_COUNT))
    assert [item[0] for item in chi_acks] == list(range(TRANSACTION_COUNT))
    assert [item[0] for item in release_acks] == list(range(TRANSACTION_COUNT))
    first_identity = (
        chi_requests[0][0], chi_requests[0][2], chi_requests[0][3]
    )
    second_identity = (
        chi_requests[1][0], chi_requests[1][2], chi_requests[1][3]
    )
    with pytest.raises(AssertionError, match="transaction identity"):
        _equal("transaction identity", first_identity, second_identity)
    negative_controls.append("swapped-transaction-identity")

    record_property("accepted_input_sha256", INNER_SHA)
    record_property("outer_context_sha256", OUTER_SHA)
    record_property("parent_fst_sha256", PARENT_FST_SHA)
    record_property("port_inventory_sha256", PORTS_INNER_SHA)
    record_property("independent_mapping", "PA/VA formula from cdp-vpn-196 review.md")
    record_property("transaction_counts", json.dumps({
        "A": len(accepted_a), "CHI_REQ": len(chi_requests),
        "CHI_DAT": len(chi_data), "CHI_CompAck": len(chi_acks),
        "GrantData": len(grant_data), "GrantAck": len(grant_acks),
        "Release": len(releases), "ReleaseAck": len(release_acks),
        "VPN_trainReq": len(training),
    }, sort_keys=True))
    record_property("vpn_train_observations", json.dumps(training, sort_keys=True))
    record_property(
        "vpn_train_valid_during_reset",
        json.dumps(reset_training_observations, sort_keys=True),
    )
    record_property("vpn_way_alloc_observations", json.dumps({
        "targetWay": dict(Counter(item["targetWay_observed"] for item in training)),
        "allocMain": dict(Counter(item["allocMain_observed"] for item in training)),
        "allocSub": dict(Counter(item["allocSub_observed"] for item in training)),
        "writePredicate_available": vpn_update_gate is not None,
        "writePredicate_true": sum(
            item["writePredicate_observed"] == 1 for item in training
        ),
    }, sort_keys=True))
    record_property("filtertable_train_interface", json.dumps({
        "offers": len(filter_observations),
        "handshakes": sum(item[1] and item[2] for item in filter_observations),
        "sets": dict(Counter(item[3] for item in filter_observations)),
        "stalled_at_end": stalled_filter is not None,
    }, sort_keys=True))
    record_property("negative_controls_rejected", json.dumps(negative_controls))
    record_property("credit_balances_at_end", json.dumps({
        **tx_credits, "rx_dat": rx_dat_credits,
    }, sort_keys=True))
