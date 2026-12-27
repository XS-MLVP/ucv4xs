"""Check witnessed cold fills at the inner CoupledL2 boundary."""

from ucv.runtime import historical_path

import csv
import hashlib
import json
from pathlib import Path

import pytest

from ..env.bundle import KEYWORD_INPUTS
from toffee import ScoreboardMismatch

from suites.cache.l2.testbenches.coupled_l2.checker import check_copyback_beat as _check_copyback_beat


def _record_all(ut_check, rows):
    first_failure = None
    for matrix_id, expected, actual in rows:
        try:
            ut_check(matrix_id, expected=expected, actual=actual)
        except ScoreboardMismatch as error:
            if first_failure is None:
                first_failure = error
    if first_failure is not None:
        raise first_failure


WORKSPACE = historical_path("l2", "coupled_l2")
SAMPLES = WORKSPACE / "operator_inputs" / "l2top-bank1-order61-20261215" / "inner-samples"
PORTS = WORKSPACE / "operator_inputs" / "rtl2spec" / "evidence" / "ports.csv"
PORTS_SHA = "b451c4657ee9aa44db8acb77374a0cba193a109610eead7e1e11c42cb9643986"
VECTOR_SHA = "364abbeacbc403bc05620dfc59e19901cec19e48634d0f43f38a6121fc438feb"
FST_SHA = "3e85dd8224bb0727bb178b739e16af637368372618ea7b0988b673b5dbc7bf1f"
ORDER_103 = WORKSPACE / "operator_inputs" / "l2top-cold-order103-20261216"
TOP = "CoupledL2Dut_top.CoupledL2"
LINK = "io_lcreditCHI_"
ADDRESS = 0x80000040
SOURCE = 0x92
SIZE = 6

# Independent backing-store fixture from transactions.py.txt (order 61).
# The peer rebinds only the live request TxnID. model.py.txt derives
# AccessAckData from Rocket Edges.scala and the ordered DAT[385:130] beats.
PEER_DAT = (
    0x127dffd40040c0810181c20246c7484a0a8c3fc004554cc0014282ac73bff8062eb70040bfffffffc000000000108008000010000,
    0x3ad861fbf7f9fe00c0c30f5b9fe2bf029ffc448d195fa79c1527dff6eb7a2d1090024023fffffffc000100000108008000010000,
)
TXN_ID_MASK = 0xFFF << 26


def _bits(value, start, width):
    return (value >> start) & ((1 << width) - 1)


def _read_bound(path, digest):
    data = path.read_bytes()
    assert hashlib.sha256(data).hexdigest() == digest, f"source changed: {path}"
    return data.decode("utf-8")


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
def test_slice1_bank0_cold_get(coupled_l2_native_dut, record_property):
    """Check the cold refill, one bank-0 write, and both consumed AccessAckData beats."""
    _check_cold_get(
        coupled_l2_native_dut, record_property,
        vector_path=SAMPLES / "dut-1-inputs.json", vector_sha=VECTOR_SHA, fst_sha=FST_SHA,
        address=ADDRESS, source=SOURCE, lane=1, bank_index=0, expected_set=0, expected_way=0,
    )


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
def test_slice1_bank1_cold_get(coupled_l2_native_dut, record_property):
    """Check cold Get 0x80000140 against the independent CHI peer."""
    _check_cold_get(
        coupled_l2_native_dut, record_property,
        vector_path=ORDER_103 / "dut-0-inputs.json",
        vector_sha="f847fd36bbb880cc742ab8cab905480be9ab2443379e88f91ae4ba047e72fc53",
        fst_sha="ff0e4bf754cb29d8284703fe414d3750fbb771ba2ad293d9bed7d1ae5730d8df",
        address=0x80000140, source=0x90, lane=1, bank_index=1, expected_set=1,
    )


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
def test_slice2_bank1_cold_get(coupled_l2_native_dut, record_property):
    """Check cold Get 0x80000180 against the independent CHI peer."""
    _check_cold_get(
        coupled_l2_native_dut, record_property,
        vector_path=ORDER_103 / "dut-1-inputs.json",
        vector_sha="9f2addd30bee2966dbd9c33e0f34df56f4b43067b53bcc5557c77804539835c6",
        fst_sha="7175c7d072ece3e0ca0abc05d434fdc94bd59bfedeaa17d243dbb0907955b36b",
        address=0x80000180, source=0x90, lane=2, bank_index=1, expected_set=1,
    )


def _check_cold_get(
    coupled_l2_native_dut, record_property, *, vector_path, vector_sha, fst_sha,
    address, source, lane, bank_index, expected_set, expected_way=None,
    derived_from=None, changed_address_bit=None, rejected_set=None,
):
    vector = json.loads(_read_bound(vector_path, vector_sha))
    assert vector["source"] == fst_sha
    changes = {int(edge): delta for edge, delta in vector["changes"].items()}
    assert vector["edges"] == 1212 and 0 <= min(changes) <= max(changes) < vector["edges"]
    if derived_from is not None:
        assert derived_from ^ address == 1 << changed_address_bit
        assert 0x80000000 <= address < 0x80000000000 and address % 64 == 0
        assert (address >> 6) & 3 == lane
        assert (address >> 8) & 1 == bank_index
        assert (address >> 8) & 0x3FF == expected_set
        address_pin = f"auto_in_{lane}_a_bits_address"
        valid_pin = f"auto_in_{lane}_a_valid"
        offers = [delta for delta in changes.values() if delta.get(valid_pin) == 1]
        assert len(offers) == 1 and offers[0][address_pin] == derived_from
        offers[0][address_pin] = address
        record_property("derived_a_address", f"{derived_from:#x}^{1 << changed_address_bit:#x}={address:#x}")
    record_property("parent_vector_sha256", vector_sha)
    record_property("parent_source_sha256", fst_sha)

    dut = coupled_l2_native_dut
    ports = dut.GetXPort()
    inputs = {
        name: ports.Get(name) for name in ports.GetKeys()
        if name != "clock" and ports.Get(name).IsInIO()
    }
    projected_inputs = {
        row["name"]: int(row["width"])
        for row in csv.DictReader(_read_bound(PORTS, PORTS_SHA).splitlines())
        if row["direction"] == "input" and row["name"] != "clock"
    }
    assert len(projected_inputs) == 150 and projected_inputs.keys() == changes[0].keys()
    projected_inputs.update(dict.fromkeys(KEYWORD_INPUTS, 1))
    changes[0].update(dict.fromkeys(KEYWORD_INPUTS, 0))
    assert len(inputs) == 154 and inputs.keys() == projected_inputs.keys() == changes[0].keys()
    assert changes[0]["reset"] == 1
    for edge, delta in changes.items():
        for name, value in delta.items():
            assert 0 <= value < 1 << projected_inputs[name], (edge, name, value)

    def bind_public(names):
        return tuple(ports.Get(name) for name in names)

    a_valid, a_ready, *a_fields = bind_public(
        (f"auto_in_{lane}_a_valid", f"auto_in_{lane}_a_ready")
        + tuple(f"auto_in_{lane}_a_bits_{name}" for name in (
            "opcode", "param", "size", "source", "address", "corrupt",
            "user_alias", "user_needHint", "user_reqSource", "user_vaddr",
        ))
    )
    d_valid, d_ready, *d_fields = bind_public(
        (f"auto_in_{lane}_d_valid", f"auto_in_{lane}_d_ready")
        + tuple(f"auto_in_{lane}_d_bits_{name}" for name in (
            "opcode", "param", "source", "denied", "corrupt", "data",
        ))
    )
    other_valid = bind_public(
        tuple(f"auto_in_{port}_{channel}_valid"
              for port in range(4) for channel in ("a", "b", "c", "d", "e")
              if (port, channel) not in ((lane, "a"), (lane, "d")))
        + ("auto_mmioBridge_mmio_in_a_valid", "auto_mmioBridge_mmio_in_d_valid")
        + tuple(LINK + name for name in ("tx_dat_flitv", "rx_rsp_flitv", "rx_snp_flitv"))
    )
    tx_req_v, tx_req, tx_rsp_v, tx_rsp, rx_dat_v, rx_dat = bind_public(
        LINK + name for name in (
            "tx_req_flitv", "tx_req_flit", "tx_rsp_flitv", "tx_rsp_flit",
            "rx_dat_flitv", "rx_dat_flit",
        )
    )
    tx_up = bind_public(LINK + name for name in ("tx_linkactivereq", "tx_linkactiveack"))
    rx_up = bind_public(LINK + name for name in ("rx_linkactivereq", "rx_linkactiveack"))
    sys_up = bind_public(LINK + name for name in ("rxsactive", "txsactive", "syscoreq", "syscoack"))
    credit_pins = bind_public(LINK + name for name in ("tx_req_lcrdv", "tx_rsp_lcrdv", "rx_dat_lcrdv"))
    rx_destinations = tuple(
        dut.GetInternalSignal(f"{TOP}.slices_{port}.io_out_rx_dat_valid")
        for port in range(4)
    )
    expected_destination = tuple(int(port == lane) for port in range(4))

    def bind_internal(name):
        pin = dut.GetInternalSignal(f"{TOP}.slices_{lane}.{name}")
        assert pin is not None, f"native probe binding missing: {name}"
        return pin

    # Internal payload aliases remain available in the signed FST. In-process
    # compare the full online flits and D bytes, plus the narrow consumer IDs.
    rx_fields = tuple(bind_internal("io_out_rx_dat_bits_" + name) for name in ("txnID", "dataID"))
    bank = tuple(bind_internal("dataStorage." + name) for name in (
        "bankAccept", "bankAccept_1", "io_req_valid", "io_req_bits_wen",
        "io_req_bits_set", "io_req_bits_way",
    ))

    def sample(pins):
        return tuple(int(pin.value) for pin in pins)

    def check_write(actual, set_index, tick):
        expected_banks = (1 - bank_index, bank_index)
        expected = (*expected_banks, 1, 1, set_index)
        assert actual == expected, f"bank write mismatch at {tick}: {actual} != {expected}"

    beats = tuple(_bits(flit, 130, 256) for flit in PEER_DAT)
    assert beats[0] != beats[1]
    credits = [0, 0, 0]
    accepted, sent, received, delivered, acked, written, consumed = ([] for _ in range(7))
    request_txn = None

    for edge in range(vector["edges"]):
        tick = 2 * edge + 1
        for name, value in changes.get(edge, {}).items():
            inputs[name].ImmSet(value)
        dut.RefreshComb()
        if not dut.reset.value:
            assert not any(sample(other_valid)), (tick, "unexpected other lane or CHI traffic")
            if a_valid.value:
                assert a_ready.value and not accepted, (tick, "A was stalled or duplicated")
                assert all(sample(tx_up + rx_up + sys_up)) and min(credits) > 0, (tick, credits)
                assert sample(a_fields) == (4, 0, SIZE, source, address, 0, 0, 0, 1, 0), tick
                accepted.append(tick)
            if tx_req_v.value:
                assert accepted and accepted[0] < tick and not sent, (tick, accepted, sent)
                assert all(sample(tx_up)) and credits[0] > 0, (tick, credits)
                flit = int(tx_req.value)
                assert (_bits(flit, 62, 7), _bits(flit, 72, 48), _bits(flit, 69, 3),
                        _bits(flit, 15, 11)) == (0x26, address, SIZE, 0), (tick, hex(flit))
                request_txn = _bits(flit, 26, 12)
                sent.append(tick)
                credits[0] -= 1
            if rx_dat_v.value:
                index = len(received)
                assert sent and sent[0] < tick and index < 2, (tick, sent, received)
                assert all(sample(rx_up)) and credits[2] > 0, (tick, credits)
                actual = int(rx_dat.value)
                expected = (PEER_DAT[index] & ~TXN_ID_MASK) | (request_txn << 26)
                assert _bits(actual, 79, 2) == 2 * index, (tick, hex(actual))
                assert actual == expected, (tick, hex(actual), hex(expected))
                received.append(tick)
                credits[2] -= 1
            destinations = sample(rx_destinations)
            if any(destinations):
                index = len(delivered)
                assert destinations == expected_destination, (tick, destinations)
                assert index < len(received) and received[index] < tick, (tick, received, delivered)
                # Slice binding removes wrapper routing bits [10:9] for a cache transaction.
                assert sample(rx_fields) == (request_txn & 0x1FF, 2 * index), (tick, sample(rx_fields))
                delivered.append(tick)
            if tx_rsp_v.value:
                assert len(delivered) == 2 and delivered[-1] < tick and not acked, (tick, delivered)
                assert all(sample(tx_up)) and credits[1] > 0, (tick, credits)
                flit = int(tx_rsp.value)
                # This fixed cold peer supplies HomeNID=2 and DBID=0 on both CompData beats.
                assert (_bits(flit, 38, 5), _bits(flit, 4, 11), _bits(flit, 26, 12)) == (
                    2, 2, 0,
                ), (tick, hex(flit))
                acked.append(tick)
                credits[1] -= 1
            bank0, bank1, valid, wen, set_index, way = sample(bank)
            if valid or bank0 or bank1:
                assert len(delivered) == 2 and delivered[-1] < tick and not written, (tick, written)
                write = (bank0, bank1, valid, wen, set_index)
                check_write(write, expected_set, tick)
                if rejected_set is not None:
                    with pytest.raises(AssertionError, match="bank write mismatch") as rejection:
                        check_write(write, rejected_set, tick)
                    record_property("wrong_set_rejected", str(rejection.value))
                if expected_way is not None:
                    assert way == expected_way, (tick, way, expected_way)
                written.append(tick)
            if d_valid.value:
                index = len(consumed)
                assert d_ready.value and written and written[0] < tick and index < 2, (
                    tick, written, consumed,
                )
                expected = (1, 0, source, 0, 0, beats[index])
                assert sample(d_fields) == expected, (tick, sample(d_fields), expected)
                consumed.append(tick)
            credits = [count + int(pin.value) for count, pin in zip(credits, credit_pins)]
        dut.Step(1)

    counts = tuple(map(len, (accepted, sent, received, delivered, acked, written, consumed)))
    assert counts == (1, 1, 2, 2, 1, 1, 2), (counts, credits)
    assert credits[:2] == [0, 0], credits
    assert 2 * vector["edges"] - 1 - consumed[-1] >= 24, consumed
    assert dut.GetXClock().GetHalfTick() == 2 * vector["edges"]
    record_property("cold_get_preedge_ticks", json.dumps({
        "a": accepted, "req": sent, "txn_id": request_txn, "rxdat": received,
        "slice_rxdat": delivered, "rsp": acked, "bank_write": written, "d": consumed,
    }))


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
def test_cold_page_800001c0(coupled_l2_native_dut, record_property):
    """Check one fresh cold refill from an independently bound single-line request."""
    _check_cold_get(
        coupled_l2_native_dut, record_property,
        vector_path=WORKSPACE / "operator_inputs" / "cold-page-076-20261216" / "dut-0-inputs.json",
        vector_sha="08430c416963f5438cf3235f6f7f24c8a27af10e5964c964a019325df1e58d43",
        fst_sha="18931a5f62fc646fe937239065b663afb46cdd53912713623d879fb130004d75",
        address=0x800001c0, source=0x90, lane=3, bank_index=1, expected_set=1,
    )


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
def test_cold_page_80000fc0(coupled_l2_native_dut, record_property):
    """Check one fresh cold refill from an independently bound single-line request."""
    _check_cold_get(
        coupled_l2_native_dut, record_property,
        vector_path=WORKSPACE / "operator_inputs" / "cold-page-076-20261216" / "dut-1-inputs.json",
        vector_sha="0ba93d60b0240cc388afd09fecac40efa74cd40f0dca1fdf061fa1d3e132a2aa",
        fst_sha="47bccd65d36fd6210a7edbd261e143aa447963c5865c16dd5f93250b20164448",
        address=0x80000fc0, source=0x90, lane=3, bank_index=1, expected_set=15,
    )


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
def test_cold_page_80000e80(coupled_l2_native_dut, record_property):
    """Check one fresh cold refill from an independently bound single-line request."""
    _check_cold_get(
        coupled_l2_native_dut, record_property,
        vector_path=WORKSPACE / "operator_inputs" / "cold-page-076-20261216" / "dut-2-inputs.json",
        vector_sha="097e5d5e4d264ea0993f8c33a4fe8f90efb13cb72be089083211a9fd33005f50",
        fst_sha="b9a57041fb8333a64e229525dd4cda3b9e9025e13feea019f5374a5d46b9babd",
        address=0x80000e80, source=0x90, lane=2, bank_index=0, expected_set=14,
    )


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
def test_cold_page_80000d40(coupled_l2_native_dut, record_property):
    """Check one fresh cold refill from an independently bound single-line request."""
    _check_cold_get(
        coupled_l2_native_dut, record_property,
        vector_path=WORKSPACE / "operator_inputs" / "cold-page-076-20261216" / "dut-3-inputs.json",
        vector_sha="b52ad12502113d765b88d1659721f895a5a0b086af8e91ae2327b221725d2140",
        fst_sha="1b4acf62caab2121fce6827c7f8b138afb896448377663217510f5454abb7767",
        address=0x80000d40, source=0x90, lane=1, bank_index=1, expected_set=13,
    )


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
def test_cold_page_80000b00(coupled_l2_native_dut, record_property):
    """Check one fresh cold refill from an independently bound single-line request."""
    _check_cold_get(
        coupled_l2_native_dut, record_property,
        vector_path=WORKSPACE / "operator_inputs" / "cold-page-076-20261216" / "dut-4-inputs.json",
        vector_sha="c740443d406b195eecdaaf6abd9855731833c3b77f10e59863c4f346c613729c",
        fst_sha="a22c7a73117c2afdb087e1ecfe8323e9bdc98425f5c9f36db289d6e86b9ba7c9",
        address=0x80000b00, source=0x90, lane=0, bank_index=1, expected_set=11,
    )


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
def test_cold_page_80000f00(coupled_l2_native_dut, record_property):
    """Check the same-page bit-10 contrast of the 0x80000b00 cold Get."""
    _check_cold_get(
        coupled_l2_native_dut, record_property,
        vector_path=WORKSPACE / "operator_inputs" / "cold-page-076-20261216" / "dut-4-inputs.json",
        vector_sha="c740443d406b195eecdaaf6abd9855731833c3b77f10e59863c4f346c613729c",
        fst_sha="a22c7a73117c2afdb087e1ecfe8323e9bdc98425f5c9f36db289d6e86b9ba7c9",
        address=0x80000f00, source=0x90, lane=0, bank_index=1, expected_set=15,
        derived_from=0x80000b00, changed_address_bit=10, rejected_set=11,
    )


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
def test_cold_slice2_set_bit9(coupled_l2_native_dut, record_property):
    """Check the bit-17 address contrast with the slice-2 cold fill at set 14."""
    _check_cold_get(
        coupled_l2_native_dut, record_property,
        vector_path=WORKSPACE / "operator_inputs" / "cold-page-076-20261216" / "dut-2-inputs.json",
        vector_sha="097e5d5e4d264ea0993f8c33a4fe8f90efb13cb72be089083211a9fd33005f50",
        fst_sha="b9a57041fb8333a64e229525dd4cda3b9e9025e13feea019f5374a5d46b9babd",
        address=0x80020e80, source=0x90, lane=2, bank_index=0, expected_set=526,
        derived_from=0x80000e80, changed_address_bit=17, rejected_set=14,
    )


COPYBACK_DIR = WORKSPACE / "operator_inputs" / "copyback-20261216"
COPYBACK_INPUTS = {
    0: (
        "2dd7b3965fbfc0f76dbda1224e10d7586ff079f3bb71e44e7b8d26f70169070d",
        "3ea66819a6a8cd066a2b64b59dda804f5d5f3a0ad76150e9d84796392ad2758d",
        1441,
    ),
    52: (
        "42400adcf7cc0998c00cb5c913b4b1cf0624be66d7779a995c7266f7754ec6d4",
        "88b2a8f3b8e2a8aaa150383359bab236035dba3e81e546e5fcf7638b977594d6",
        1469,
    ),
}


def _odd_byte_check(payload):
    return sum(
        (byte.bit_count() % 2 == 0) << index
        for index, byte in enumerate(payload.to_bytes(32, "little"))
    )


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.parametrize("hold", [0, 52])
@pytest.mark.scenario("S-CHI-TX-CREDIT")
def test_copyback_credits(coupled_l2_native_dut, record_property, hold, ut_check):
    """Check dirty replacement and flush against a bounded CHI CopyBack peer."""
    # The versioned upstream input profile and CHI IHI 0050E.b rules are
    # documented in COPYBACK_DIR/review.md. FSTs supply only replay inputs.
    vector_sha, fst_sha, edges = COPYBACK_INPUTS[hold]
    vector = json.loads(_read_bound(COPYBACK_DIR / f"{hold}-inputs.json", vector_sha))
    assert vector["source"] == fst_sha and vector["edges"] == edges
    record_property("parent_vector_sha256", vector_sha)
    record_property("parent_source_sha256", fst_sha)

    dut = coupled_l2_native_dut
    ports = dut.GetXPort()
    public = {name: ports.Get(name) for name in ports.GetKeys()}
    inputs = {name: pin for name, pin in public.items() if name != "clock" and pin.IsInIO()}
    widths = {
        row["name"]: int(row["width"])
        for row in csv.DictReader(_read_bound(PORTS, PORTS_SHA).splitlines())
        if row["direction"] == "input" and row["name"] != "clock"
    }
    changes = {int(edge): delta for edge, delta in vector["changes"].items()}
    assert len(widths) == 150 and widths.keys() == changes[0].keys()
    widths.update(dict.fromkeys(KEYWORD_INPUTS, 1))
    changes[0].update(dict.fromkeys(KEYWORD_INPUTS, 0))
    assert len(inputs) == 154 and inputs.keys() == widths.keys() == changes[0].keys()
    assert changes[0]["reset"] == 1 and 0 <= min(changes) <= max(changes) < edges

    def value(name):
        return int(public[name].value)

    def chi(name):
        return value(LINK + name)

    def tl(channel, name):
        return value(f"auto_in_0_{channel}_{name}")

    def fields(channel, *names):
        return tuple(tl(channel, "bits_" + name) for name in names)

    forbidden = [
        f"auto_in_{lane}_{channel}_valid"
        for lane in (1, 2, 3)
        for channel in ("a", "b", "c", "d", "e")
    ] + [
        "auto_in_0_b_valid", "auto_mmioBridge_mmio_in_a_valid",
        "auto_mmioBridge_mmio_in_d_valid", LINK + "rx_snp_flitv",
    ]
    channels = ("tx_req", "tx_rsp", "tx_dat", "rx_rsp", "rx_dat")
    credits = dict.fromkeys(channels, 0)
    credit_grants, sent, tx_dat, replies = [], [], [], []
    negative_controls = []
    zero_credit_flits = 0
    flitpend_after_release = set()
    release_edge_seen = False

    flush_address = 0x80200100
    lines = [flush_address] + [0x80200000 + 0x40000 * index for index in range(9)]
    store = {address: (index + 1, 0) for index, address in enumerate(lines)}
    phase = "acquire"
    slot = 0
    read_txn = None
    read_beats = grant_beats = release_beats = 0
    grant_sink = None
    comp_ack = False
    written = set()
    victims = set()
    awaiting_dbid = {}
    writebacks = {}
    clean_txn = clean_completed = cbo_ack = None

    for edge in range(edges):
        for name, new_value in changes.get(edge, {}).items():
            assert 0 <= new_value < 1 << widths[name], (edge, name, new_value)
            inputs[name].ImmSet(new_value)
        dut.RefreshComb()
        if dut.reset.value:
            assert slot == 0 and phase == "acquire"
            dut.Step(1)
            continue

        if release_edge_seen:
            flitpend_after_release.update(
                chi(channel + "_flitpend") for channel in ("tx_req", "tx_rsp", "tx_dat")
            )
        else:
            release_edge_seen = True
        assert not any(value(name) for name in forbidden), (edge, "unexpected lane or snoop")
        for channel in channels:
            if chi(channel + "_flitv"):
                if credits[channel] <= 0:
                    zero_credit_flits += 1
                direction = channel[:2]
                assert chi(direction + "_linkactivereq") and chi(direction + "_linkactiveack")
                assert credits[channel] > 0, (edge, channel, credits)
                credits[channel] -= 1
        address = lines[min(slot, len(lines) - 1)]

        if tl("a", "valid") and tl("a", "ready"):
            actual = fields("a", "opcode", "param", "size", "source", "address",
                            "user_reqSource", "user_alias", "user_vaddr", "user_needHint", "corrupt")
            if phase == "acquire":
                assert actual == (6, 1, SIZE, 64, address, 3, 0, address >> 6, 1, 0), (edge, actual)
                read_txn = None
                read_beats = grant_beats = 0
                comp_ack = False
                phase = "grant"
            else:
                assert phase == "flush" and actual == (13, 0, SIZE, 81, flush_address, 0, 0, 0, 0, 0)
                phase = "flush_ack"

        if chi("tx_req_flitv"):
            flit = chi("tx_req_flit")
            opcode = _bits(flit, 62, 7)
            pa = _bits(flit, 72, 48)
            txn = _bits(flit, 26, 12)
            assert (_bits(flit, 15, 11), _bits(flit, 69, 3)) == (0, SIZE)
            if opcode == 7:  # ReadUnique
                assert phase == "grant" and pa == address and read_txn is None, (edge, pa, txn)
                assert txn not in awaiting_dbid
                read_txn = txn
            elif opcode == 0x1B:  # WriteBackFull
                assert pa in written - victims and txn not in awaiting_dbid, (edge, pa, written, victims)
                if not victims:
                    # The ninth line displaces a previously released line in its set.
                    # Every eligible dirty resident is an acceptable replacement victim.
                    assert slot == len(lines) - 1 and phase in ("grant", "grant_ack", "release", "release_ack")
                    assert pa != flush_address and (pa >> 6) & 0x7FF == (address >> 6) & 0x7FF
                else:
                    assert len(victims) == 1 and phase == "flush_ack" and pa == flush_address
                assert phase != "grant" or txn != read_txn or comp_ack
                victims.add(pa)
                awaiting_dbid[txn] = pa
            else:
                assert opcode == 9 and phase == "flush_ack" and pa == flush_address
                assert len(victims) == 2 and len(writebacks) == 2 and clean_txn is None
                assert txn not in awaiting_dbid
                clean_txn = txn
            sent.append((edge, opcode, f"{pa:#x}", txn))

        if chi("rx_dat_flitv"):
            flit = chi("rx_dat_flit")
            assert phase == "grant" and read_txn is not None and read_beats < 2
            assert (_bits(flit, 4, 11), _bits(flit, 15, 11), _bits(flit, 26, 12),
                    _bits(flit, 38, 11), _bits(flit, 65, 12)) == (0, 2, read_txn, 2, 0)
            assert (_bits(flit, 49, 4), _bits(flit, 53, 2), _bits(flit, 55, 3),
                    _bits(flit, 79, 2)) == (4, 0, 2, 2 * read_beats)
            assert (_bits(flit, 98, 32), _bits(flit, 130, 256), _bits(flit, 386, 32),
                    _bits(flit, 418, 4)) == (0xFFFFFFFF, 0, _odd_byte_check(0), 0)
            read_beats += 1
        if chi("tx_rsp_flitv"):
            flit = chi("tx_rsp_flit")
            assert read_beats == 2 and not comp_ack, (edge, read_beats)
            assert (_bits(flit, 4, 11), _bits(flit, 15, 11), _bits(flit, 26, 12),
                    _bits(flit, 38, 5)) == (2, 0, 0, 2), (edge, "CompAck")
            comp_ack = True

        if tl("e", "valid"):
            assert phase == "grant_ack" and tl("e", "bits_sink") == grant_sink, (edge, grant_sink)
            release_beats = 0
            phase = "release"
        if tl("c", "valid") and tl("c", "ready"):
            assert phase == "release" and release_beats < 2
            expected = (7, 1, SIZE, 81, address, store[address][release_beats], 0)
            assert fields("c", "opcode", "param", "size", "source", "address", "data", "corrupt") == expected
            release_beats += 1
            if release_beats == 2:
                written.add(address)
                phase = "release_ack"

        if chi("rx_rsp_flitv"):
            flit = chi("rx_rsp_flit")
            opcode, txn, dbid = _bits(flit, 38, 5), _bits(flit, 26, 12), _bits(flit, 54, 12)
            assert (_bits(flit, 4, 11), _bits(flit, 15, 11), _bits(flit, 43, 2),
                    _bits(flit, 45, 3)) == (0, 2, 0, 0), (edge, "CHI response fields")
            if opcode == 5:  # CompDBIDResp
                assert dbid == 5 + len(writebacks) and dbid in (5, 6)
                assert txn in awaiting_dbid, (edge, txn, awaiting_dbid)
                pa = awaiting_dbid.pop(txn)
                writebacks[dbid] = (pa, [])
                replies.append((edge, txn, dbid, f"{pa:#x}"))
            else:  # CleanInvalid completion; the controlled target has consumed both lines.
                assert opcode == 4 and dbid == 0 and clean_txn == txn and clean_completed is None
                assert len(tx_dat) == 4 and not awaiting_dbid and tx_dat[-1][0] < edge
                clean_completed = edge

        if chi("tx_dat_flitv"):
            flit = chi("tx_dat_flit")
            dbid = _bits(flit, 26, 12)
            assert dbid in writebacks, (edge, dbid, writebacks)
            pa, beats = writebacks[dbid]
            index = len(beats)
            assert index < 2 and clean_completed is None
            expected = store[pa][index]
            _check_copyback_beat(flit, dbid, index, expected)
            if index == 0:
                with pytest.raises(AssertionError, match="CopyBack payload"):
                    _check_copyback_beat(flit ^ (1 << 130), dbid, index, expected)
                with pytest.raises(AssertionError, match="CopyBack TxnID"):
                    _check_copyback_beat(flit ^ (1 << 26), dbid, index, expected)
                negative_controls.append(dbid)
            beats.append(edge)
            tx_dat.append((edge, dbid, 2 * index))

        if tl("d", "valid") and tl("d", "ready"):
            opcode, param, source, sink, denied, corrupt, payload = fields(
                "d", "opcode", "param", "source", "sink", "denied", "corrupt", "data"
            )
            assert (denied, corrupt) == (0, 0), (edge, "TL D error")
            if phase == "grant":
                assert (opcode, param, source, payload) == (5, 0, 64, 0) and read_beats == 2
                if grant_beats == 0:
                    grant_sink = sink
                assert sink == grant_sink
                grant_beats += 1
                if grant_beats == 2:
                    phase = "grant_ack"
            elif phase == "release_ack":
                assert (opcode, source) == (6, 81) and comp_ack, (edge, "ReleaseAck")
                slot += 1
                phase = "acquire" if slot < len(lines) else "flush"
            else:
                assert phase == "flush_ack" and (opcode, source) == (8, 81)
                assert clean_completed is not None and clean_completed < edge
                cbo_ack = edge
                phase = "done"

        # Credits driven on this edge are reserved for later visible transfers.
        for channel in channels:
            credits[channel] += chi(channel + "_lcrdv")
        if chi("tx_dat_lcrdv"):
            credit_grants.append(edge)
        dut.Step(1)

    assert phase == "done" and slot == len(lines) and cbo_ack is not None
    assert written == set(lines) and not awaiting_dbid and clean_completed is not None
    assert all(len(beats) == 2 for _, beats in writebacks.values()) and len(tx_dat) == 4
    assert sorted(negative_controls) == [5, 6] and credits["tx_dat"] == 0
    # 1353 is the driver's first grant cycle; the projection adds 12 reset/setup edges.
    assert credit_grants == list(range(1365 + hold, 1369 + hold))
    assert edges - 1 - cbo_ack >= 30 and dut.GetXClock().GetHalfTick() == 2 * edges
    _record_all(ut_check, (
        ("M-CHI-TX-CREDIT-GATE", (0, 4, 4, 0), (
            zero_credit_flits, len(credit_grants), len(tx_dat), credits["tx_dat"],
        )),
        ("M-CHI-TX-FLITPEND", {1}, flitpend_after_release),
    ))
    record_property("copyback_accepted_edges", json.dumps({
        "requests": sent, "comp_dbid_resp": replies, "tx_dat_grants": credit_grants,
        "peer_consumed_tx_dat": tx_dat, "comp_i": clean_completed, "cbo_ack": cbo_ack,
        "rejected_payload_and_txnid_dbids": negative_controls,
    }))


DUAL_EVIDENCE = WORKSPACE / "operator_inputs" / "dual-issue-20261217"
DUAL_INDEX_SHA = "5f76f03236cb3528865318a056430ec4bdd8baa1bef2a497a1c1e64d44b23394"
DUAL_ADDRESS = 0x80000000
DUAL_VADDR = DUAL_ADDRESS + 0x7F80000000
GET_SOURCE = 0x90
ACQUIRE_SOURCE = 0x40


def _check_read_beat(actual, source, index, beats, *, acquire=None):
    opcode, param, observed_source, _, denied, corrupt, data = actual
    assert observed_source == source, "D source mismatch"
    if acquire is None:
        acquire = source != GET_SOURCE
    if not acquire:
        assert (opcode, param) == (1, 0), "expected AccessAckData"
    else:
        assert opcode == 5 and param in (0, 1), "expected GrantData with at least B permission"
    assert (denied, corrupt) == (0, 0), "unexpected read error"
    assert data == beats[index], "D payload mismatch"


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.parametrize("overlap", [True, False], ids=["overlap", "serial"])
def test_same_line_get_and_acquire(coupled_l2_native_dut, record_property, overlap):
    """Compare a buffered same-line Acquire with the serial bypass history."""
    # Two legal producers from dual-issue-20261217/review.md. The ICache
    # deduplicates a same-line fetch at the same virtual index. Here distinct
    # clients reach slice 0 with fabric sources 0x90 and 0x40.
    variant = "dual1" if overlap else "dual2"
    index = json.loads(_read_bound(DUAL_EVIDENCE / "dual-inner/index.json", DUAL_INDEX_SHA))
    case = index["cases"][variant]
    with (DUAL_EVIDENCE / variant / "parent.fst").open("rb") as source_file:
        assert hashlib.file_digest(source_file, "sha256").hexdigest() == case["fst"]
    vector = json.loads(_read_bound(DUAL_EVIDENCE / f"dual-inner/{variant}.json", case["vector"]))
    changes = {int(edge): delta for edge, delta in vector["changes"].items()}
    edges = vector["edges"]
    assert index["ports"] == PORTS_SHA
    assert edges == case["edges"] and 0 == min(changes) <= max(changes) < edges
    assert [delta["reset"] for delta in changes.values() if "reset" in delta] == [1, 0]
    record_property("parent_vector_sha256", case["vector"])
    record_property("parent_source_sha256", case["fst"])

    dut = coupled_l2_native_dut
    ports = dut.GetXPort()
    pins = {name: ports.Get(name) for name in ports.GetKeys()}
    inputs = {name for name, pin in pins.items() if name != "clock" and pin.IsInIO()}
    widths = {
        row["name"]: int(row["width"])
        for row in csv.DictReader(_read_bound(PORTS, PORTS_SHA).splitlines())
        if row["direction"] == "input" and row["name"] != "clock"
    }
    assert len(widths) == 150 and widths.keys() == changes[0].keys()
    widths.update(dict.fromkeys(KEYWORD_INPUTS, 1))
    changes[0].update(dict.fromkeys(KEYWORD_INPUTS, 0))
    assert len(inputs) == index["inputs"] + 4 == 154 and inputs == changes[0].keys() == widths.keys()

    def public(name):
        return int(pins[name].value)

    def tl(channel, name):
        return public(f"auto_in_0_{channel}_{name}")

    def chi(name):
        return public(LINK + name)

    def probe(name):
        pin = dut.GetInternalSignal(f"{TOP}.slices_0.{name}")
        assert pin is not None, f"native probe binding missing: {name}"
        return pin

    request_buffer = {
        name: probe("reqBuf." + name) for name in (
            "io_mshrInfo_0_valid", "io_mshrInfo_0_bits_willFree",
            "io_mshrInfo_0_bits_isPrefetch", "io_mshrInfo_0_bits_set", "io_mshrInfo_0_bits_reqTag",
            "io_in_bits_set", "io_in_bits_tag", "io_in_bits_sourceId",
            "io_in_valid", "io_in_ready", "alloc", "dup", "io_aMergeTask_valid", "doFlow",
            "buffer_0_valid", "buffer_0_rdy", "buffer_0_waitMS",
            "chosenQ.io_enq_valid", "chosenQ.io_enq_ready", "chosenQ.io_enq_bits_bits_task_sourceId",
            "chosenQ.io_deq_valid", "io_out_valid", "io_out_ready", "io_out_bits_sourceId",
        )
    }

    def buf(name):
        return int(request_buffer[name].value)

    forbidden = [
        f"auto_in_{lane}_{channel}_valid"
        for lane in (1, 2, 3) for channel in "abcde"
    ] + ["auto_in_0_b_valid", "auto_in_0_c_valid", "auto_mmioBridge_mmio_in_a_valid",
         "auto_mmioBridge_mmio_in_d_valid", LINK + "tx_dat_flitv", LINK + "rx_rsp_flitv",
         LINK + "rx_snp_flitv"]
    overridden = {LINK + "rx_dat_" + field for field in ("flitpend", "flitv", "flit")}
    overridden.update(("auto_in_0_e_valid", "auto_in_0_e_bits_sink"))
    tx_fields = ("tx_req", "tx_rsp", "rx_dat")
    credits = dict.fromkeys(tx_fields, 0)
    beats = tuple(_bits(flit, 130, 256) for flit in PEER_DAT)
    assert beats[0] != beats[1]
    address_inputs = {
        GET_SOURCE: (4, 0, 6, GET_SOURCE, DUAL_ADDRESS, 1, 0, 0, 0, 0),
        ACQUIRE_SOURCE: (6, 0, 6, ACQUIRE_SOURCE, DUAL_ADDRESS, 2,
                         (DUAL_VADDR >> 12) & 3, DUAL_VADDR >> 6, 1, 0),
    }
    a_fields = ("opcode", "param", "size", "source", "address", "user_reqSource",
                "user_alias", "user_vaddr", "user_needHint", "corrupt")
    d_fields = ("opcode", "param", "source", "sink", "denied", "corrupt", "data")
    accepted, issued, ingress, enqueued, conflicts = [], [], [], [], []
    consumed = {source: [] for source in address_inputs}
    rx_valid, rx_txn, rx_id = (probe("io_out_rx_dat_" + name)
                               for name in ("valid", "bits_txnID", "bits_dataID"))
    reads, compacks, rx_deliveries = [], [], []
    active = None
    response_after = None
    sent_beats = 0
    grant = None
    grant_ack = None
    e_pending = False
    released = None
    has_waited = False
    observed_d = {}

    for edge in range(edges):
        for name, value in changes.get(edge, {}).items():
            assert 0 <= value < 1 << widths[name], (edge, name, value)
            if name not in overridden:
                pins[name].ImmSet(value)
        rx_active = active is not None and sent_beats < len(beats)
        send_dat = rx_active and edge >= response_after and credits["rx_dat"] > 0
        rx_flit = 0
        if send_dat:
            txn, requester, dbid = active
            mask = TXN_ID_MASK | (0x7FF << 4) | (0xFFF << 65)
            rx_flit = (PEER_DAT[sent_beats] & ~mask) | (txn << 26) | (requester << 4) | (dbid << 65)
        for field, value in (("flitpend", rx_active), ("flitv", send_dat), ("flit", rx_flit)):
            pins[LINK + "rx_dat_" + field].ImmSet(int(value))
        pins["auto_in_0_e_valid"].ImmSet(int(e_pending))
        pins["auto_in_0_e_bits_sink"].ImmSet(grant[0] if e_pending else 0)
        dut.RefreshComb()
        if public("reset"):
            dut.Step(1)
            continue

        assert not any(map(public, forbidden)), (edge, "unexpected TL or CHI traffic")
        assert bool(tl("d", "ready")), (edge, "D consumer must be ready in both histories")
        if send_dat:
            assert chi("rx_linkactivereq") and chi("rx_linkactiveack"), (edge, "RX link inactive")
            assert _bits(rx_flit, 79, 2) == 2 * sent_beats
            sent_beats += 1
            credits["rx_dat"] -= 1

        if tl("a", "valid"):
            actual = tuple(tl("a", "bits_" + field) for field in a_fields)
            source = actual[3]
            assert tl("a", "ready") and source in address_inputs, (edge, actual)
            assert actual == address_inputs[source], (edge, actual)
            assert source not in [item[1] for item in accepted], (edge, "duplicate A")
            accepted.append((edge, source))

        if buf("io_mshrInfo_0_valid") and buf("io_mshrInfo_0_bits_willFree") and released is None:
            released = edge
        if buf("io_in_valid") and buf("io_in_ready"):
            source = buf("io_in_bits_sourceId")
            ingress.append((edge, source))
            if source == ACQUIRE_SOURCE and overlap:
                assert buf("io_mshrInfo_0_valid") and not buf("io_mshrInfo_0_bits_willFree")
                assert not buf("io_mshrInfo_0_bits_isPrefetch")
                assert (buf("io_in_bits_set"), buf("io_in_bits_tag")) == (
                    buf("io_mshrInfo_0_bits_set"), buf("io_mshrInfo_0_bits_reqTag"),
                ), (edge, "wrong in-flight line")
                assert buf("alloc") and not any(buf(name) for name in ("dup", "io_aMergeTask_valid", "doFlow"))
                conflicts.append(edge)
            else:
                assert buf("doFlow") and not buf("alloc"), (edge, source, "expected bypass")
                if source == ACQUIRE_SOURCE:
                    assert released is not None and released < edge and len(consumed[GET_SOURCE]) == 2

        if buf("buffer_0_valid") and buf("buffer_0_waitMS"):
            assert not buf("buffer_0_rdy"), (edge, "entry ready while MSHR dependency remains")
            has_waited = True
        if buf("chosenQ.io_enq_valid") and buf("chosenQ.io_enq_ready"):
            assert overlap and has_waited and released is not None and released < edge
            assert buf("chosenQ.io_enq_bits_bits_task_sourceId") == ACQUIRE_SOURCE
            enqueued.append(edge)
        if buf("io_out_valid") and buf("io_out_ready"):
            issued.append((edge, buf("io_out_bits_sourceId")))

        for channel in ("tx_req", "tx_rsp"):
            if chi(channel + "_flitv"):
                assert credits[channel] > 0 and chi("tx_linkactivereq") and chi("tx_linkactiveack")
                credits[channel] -= 1
        if chi("tx_req_flitv"):
            flit = chi("tx_req_flit")
            assert (_bits(flit, 62, 7), _bits(flit, 72, 48), _bits(flit, 69, 3)) == (
                0x26, DUAL_ADDRESS, 6,
            ), (edge, hex(flit))
            assert active is None and len(reads) < len(accepted), (edge, active, reads, accepted)
            active = (_bits(flit, 26, 12), _bits(flit, 15, 11), len(reads) + 1)
            reads.append((edge, *active))
            response_after = edge + 38  # This controlled peer leaves time for the overlapping A.
            sent_beats = 0
        if int(rx_valid.value):
            assert active is not None
            delivered_beats = sum(dbid == active[2] for _, dbid, _ in rx_deliveries)
            assert delivered_beats < sent_beats, (edge, "unexpected slice RXDAT")
            assert (int(rx_txn.value), int(rx_id.value)) == (
                active[0] & 0x1FF, 2 * delivered_beats,
            ), (edge, "misrouted slice RXDAT")
            rx_deliveries.append((edge, active[2], int(rx_id.value)))

        if chi("tx_rsp_flitv"):
            flit = chi("tx_rsp_flit")
            assert active is not None and sent_beats == 2
            assert sum(dbid == active[2] for _, dbid, _ in rx_deliveries) == 2
            assert (_bits(flit, 38, 5), _bits(flit, 4, 11), _bits(flit, 26, 12)) == (
                2, 2, active[2],
            ), (edge, "wrong CompAck", hex(flit), active)
            compacks.append((edge, active[2]))
            active = None

        if e_pending:
            assert tl("e", "valid") and tl("e", "bits_sink") == grant[0]
            # The inner E has no ready pin. GrantBuffer e.ready is constant
            # true; check the allocated grant becomes free after consumption.
            grant_slot = probe(f"grantBuf.inflightGrant_{grant[0]}_valid")
            assert int(grant_slot.value)
            grant_ack = edge
            e_pending = False

        if tl("d", "valid") and tl("d", "ready"):
            actual = tuple(tl("d", "bits_" + field) for field in d_fields)
            source = actual[2]
            index = len(consumed.get(source, ()))
            assert (source in {item[1] for item in accepted} and index < len(beats)
                    and len(rx_deliveries) > index), (edge, "unowned, premature, or duplicate D", actual)
            _check_read_beat(actual, source, index, beats)
            if index == 0:
                observed_d[source] = actual
            consumed[source].append(edge)
            if source == ACQUIRE_SOURCE:
                token = actual[3], actual[1]
                if index == 0:
                    grant = token
                else:
                    assert token == grant, (edge, "GrantData sink or permission changed")
                    assert 0 <= token[0] < 16
                    e_pending = True

        for channel in tx_fields:
            credits[channel] += chi(channel + "_lcrdv")
        dut.Step(1)
        if grant_ack == edge:
            assert not int(grant_slot.value), (edge, "GrantAck did not release local entry")

    sources = [GET_SOURCE, ACQUIRE_SOURCE]
    assert all([source for _, source in events] == sources for events in (accepted, ingress, issued))
    assert all(len(consumed[source]) == 2 for source in sources)
    issue_edges = {source: edge for edge, source in issued}
    assert all(issue_edges[source] < consumed[source][0] for source in sources)
    assert released is not None and grant_ack is not None and not e_pending
    assert active is None and reads and len(compacks) == len(reads)
    assert len(rx_deliveries) == 2 * len(reads)
    assert not any(buf(name) for name in ("io_mshrInfo_0_valid", "buffer_0_valid", "chosenQ.io_deq_valid"))
    assert edges - 1 - grant_ack >= 24 and dut.GetXClock().GetHalfTick() == 2 * edges
    if overlap:
        assert conflicts == [ingress[1][0]] and enqueued and enqueued[0] < issued[1][0]
    else:
        assert not conflicts and not enqueued and not has_waited

    for source, wrong_source in ((GET_SOURCE, ACQUIRE_SOURCE), (ACQUIRE_SOURCE, GET_SOURCE)):
        actual = observed_d[source]
        with pytest.raises(AssertionError, match="D source mismatch"):
            _check_read_beat(actual, wrong_source, 0, beats)
        with pytest.raises(AssertionError, match="D payload mismatch"):
            _check_read_beat(actual, source, 0, (beats[0] ^ 1, beats[1]))
    record_property("same_line_preedge_cycles", json.dumps({
        "a": accepted, "reqbuf_in": ingress, "conflict": conflicts, "will_free": released,
        "enq": enqueued, "reqbuf_out": issued, "chi_req": reads, "compack": compacks,
        "d": consumed, "e": grant_ack,
    }))


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
def test_request_buffer_high_group(coupled_l2_native_dut, record_property):
    """Resolve slot 2 while slots 0 and 1 still wait for distinct cold lines."""
    # As in the dual-issue replay, separate ICache Get and DCache NtoB clients
    # share slice 0. Distinct MSHR source indexes name the distinct requests.
    # The third ordinary memory line exercises set bit 7 and tag bit 9.
    lines = (0x80000000, 0x80000100, 0x88008200)
    gets = {0x90 + index: line for index, line in enumerate(lines)}
    acquires = {0x40 + index: line for index, line in enumerate(lines)}
    requests = gets | acquires
    assert all(0x80000000 <= line < 0x80000000000 and line % 256 == 0 for line in lines)
    set_tag = {line: (_bits(line, 8, 10), line >> 18) for line in lines}
    assert len(set(set_tag.values())) == len(lines)
    backing = {
        line: tuple(_bits(flit, 130, 256) ^ ((index + 1) << (8 * beat))
                    for beat, flit in enumerate(PEER_DAT))
        for index, line in enumerate(lines)
    }
    assert len({beat for pair in backing.values() for beat in pair}) == 6

    dual_index = json.loads(_read_bound(DUAL_EVIDENCE / "dual-inner/index.json", DUAL_INDEX_SHA))
    reset_vector = json.loads(_read_bound(DUAL_EVIDENCE / "dual-inner/dual1.json",
                                         dual_index["cases"]["dual1"]["vector"]))
    startup = {int(edge): delta for edge, delta in reset_vector["changes"].items() if int(edge) < 20}
    assert [delta["reset"] for delta in startup.values() if "reset" in delta] == [1, 0]
    dut = coupled_l2_native_dut
    port = dut.GetXPort()
    pins = {name: port.Get(name) for name in port.GetKeys()}
    assert len(startup[0]) == 150 and startup[0].keys().isdisjoint(KEYWORD_INPUTS)
    startup[0].update(dict.fromkeys(KEYWORD_INPUTS, 0))
    assert startup[0].keys() == {
        name for name, pin in pins.items() if name != "clock" and pin.IsInIO()
    }
    slice_path = f"{TOP}.slices_0."

    def bind(path):
        pin = dut.GetInternalSignal(slice_path + path)
        assert pin is not None, f"native probe binding missing: {path}"
        return pin

    def read(name):
        return int(pins[name].value)

    def tl(channel, field):
        return read(f"auto_in_0_{channel}_{field}")

    def chi(field):
        return read(LINK + field)

    def drive(channel, values):
        for name, value in values.items():
            pins[f"auto_in_0_{channel}_{name}"].ImmSet(int(value))

    buffer_paths = (
        "io_in_valid", "io_in_ready", "io_in_bits_sourceId", "io_in_bits_set", "io_in_bits_tag",
        "alloc", "doFlow", "dup", "io_aMergeTask_valid", "io_out_valid", "io_out_ready",
        "io_out_bits_sourceId", "chosenQ.io_enq_valid", "chosenQ.io_enq_ready",
        "chosenQ.io_enq_bits_bits_task_sourceId", "chosenQ.io_enq_bits_idOH",
        "chosenQ.io_deq_valid", "chosenQ.io_deq_ready", "chosenQ.io_deq_bits_idOH",
        "chosenQ.io_deq_bits_bits_task_sourceId",
        "issueArb.highArb.io_out_valid", "issueArb.highArb.io_out_ready",
        "issueArb.highArb.io_out_bits_task_sourceId",
    )
    buffer_pins = {name: bind("reqBuf." + name) for name in buffer_paths}
    slots = [
        tuple(bind(f"reqBuf.buffer_{index}_{name}") for name in ("valid", "waitMS", "task_sourceId"))
        for index in range(4)
    ]
    mshrs = [
        tuple(bind(f"reqBuf.io_mshrInfo_{index}_{name}")
              for name in ("valid", "bits_willFree", "bits_set", "bits_reqTag"))
        for index in range(16)
    ]
    rx_pins = [bind("io_out_rx_dat_" + name) for name in ("valid", "bits_txnID", "bits_dataID")]

    def buf(name):
        return int(buffer_pins[name].value)

    forbidden = [
        f"auto_in_{lane}_{channel}_valid" for lane in (1, 2, 3) for channel in "abcde"
    ] + ["auto_in_0_b_valid", "auto_in_0_c_valid", "auto_mmioBridge_mmio_in_a_valid",
         "auto_mmioBridge_mmio_in_d_valid", LINK + "tx_dat_flitv", LINK + "rx_rsp_flitv",
         LINK + "rx_snp_flitv"]
    accepted, ingress, issued, released = {}, {}, {}, {}
    captured_d = {}
    delivered = {source: [] for source in requests}
    grants, acknowledged = {}, {}
    pending_e = None
    offer = None
    allocations, enqueues, high_fires, dequeues = [], [], [], []
    reads, live, compacks = {}, {}, {}
    credits = dict.fromkeys(("tx_req", "tx_rsp", "rx_dat"), 0)
    queued = False
    response_order = lines[::-1]
    response_index = 0
    next_response_edge = 0

    for edge in range(1350):
        for name, value in startup.get(edge, {}).items():
            pins[name].ImmSet(value)
        if edge < 1063:
            dut.RefreshComb()
            if not read("reset"):
                for channel in credits:
                    credits[channel] += chi(channel + "_lcrdv")
            dut.Step(1)
            continue

        # Present the next cold request only after the prior cold REQ was issued.
        # Once all three are live, present the distinct-client requests in order.
        if offer is None and len(accepted) < len(requests):
            if len(accepted) == len(reads) or len(reads) == len(gets):
                offer = tuple(requests)[len(accepted)]
        drive("a", {"valid": offer is not None})
        if offer is not None:
            addr = requests[offer]
            acquire = offer in acquires
            vaddr = addr + 0x7F80000000
            drive("a", {
                "bits_source": offer, "bits_address": addr, "bits_size": 6,
                "bits_opcode": 6 if acquire else 4, "bits_param": 0,
                "bits_user_reqSource": 2 if acquire else 1,
                "bits_user_vaddr": vaddr >> 6 if acquire else 0,
                "bits_user_alias": _bits(vaddr, 12, 2) if acquire else 0,
                "bits_user_needHint": acquire, "bits_corrupt": 0,
            })
        drive("e", {"valid": pending_e is not None,
                    "bits_sink": grants[pending_e][0] if pending_e is not None else 0})

        active_line = response_order[response_index] if queued and response_index < len(lines) else None
        flit = 0
        if active_line is not None and edge >= next_response_edge and credits["rx_dat"] > 0:
            txn, requester, dbid, sent = reads[active_line]
            data = backing[active_line][sent]
            replaced = TXN_ID_MASK | (0x7FF << 4) | (0xFFF << 65) | (((1 << 288) - 1) << 130)
            flit = ((PEER_DAT[sent] & ~replaced) | (txn << 26) | (requester << 4) | (dbid << 65)
                    | (data << 130) | (_odd_byte_check(data) << 386))
            assert _bits(flit, 79, 2) == 2 * sent
            reads[active_line][3] += 1
            credits["rx_dat"] -= 1
            if sent == 1:
                response_index += 1
                next_response_edge = edge + 24  # Controlled peer spacing, independent of DUT latency.
        for name, value in (("flitpend", active_line is not None), ("flitv", flit != 0), ("flit", flit)):
            pins[LINK + "rx_dat_" + name].ImmSet(int(value))

        dut.RefreshComb()
        assert not read("reset") and not any(map(read, forbidden)), (edge, "unexpected interface traffic")
        if flit:
            assert chi("rx_linkactivereq") and chi("rx_linkactiveack")
        if tl("a", "valid") and tl("a", "ready"):
            assert offer not in accepted and tl("a", "bits_source") == offer
            assert tl("a", "bits_address") == requests[offer]
            accepted[offer] = edge
            offer = None

        mshr_state = [tuple(int(pin.value) for pin in entry) for entry in mshrs]
        for index, (valid, will_free, set_id, tag) in enumerate(mshr_state):
            if valid and will_free:
                released.setdefault((index, set_id, tag), edge)
        slot_state = [tuple(int(pin.value) for pin in entry) for entry in slots]
        if buf("io_in_valid") and buf("io_in_ready"):
            source = buf("io_in_bits_sourceId")
            assert source in accepted and source not in ingress, (edge, source, ingress)
            ingress[source] = edge
            line = requests[source]
            assert (buf("io_in_bits_set"), buf("io_in_bits_tag")) == set_tag[line]
            if source in acquires:
                matching = [index for index, (valid, free, s, t) in enumerate(mshr_state)
                            if valid and not free and (s, t) == set_tag[line]]
                assert len(matching) == 1 and line in reads, (edge, source, matching, reads)
                assert buf("alloc") and not any(buf(name) for name in ("doFlow", "dup", "io_aMergeTask_valid"))
                allocations.append((edge, source, matching[0]))

        if not queued and len(allocations) == len(acquires):
            expected_slots = [source for source in acquires]
            if [source for valid, wait, source in slot_state if valid and wait] == expected_slots:
                for slot, (_, source, mshr) in zip(slot_state, allocations):
                    assert slot[2] == source and slot[1] & (1 << mshr)
                queued = True
                record_property("all_three_slots_preedge", json.dumps({"edge": edge, "slots": slot_state}))

        if buf("chosenQ.io_enq_valid") and buf("chosenQ.io_enq_ready"):
            source = buf("chosenQ.io_enq_bits_bits_task_sourceId")
            slot = buf("chosenQ.io_enq_bits_idOH")
            assert source in acquires and slot == 1 << tuple(acquires).index(source)
            enqueues.append((edge, source, slot))
            if buf("issueArb.highArb.io_out_valid") and buf("issueArb.highArb.io_out_ready"):
                assert slot == 4 and slot_state[2] == (1, 0, source)
                assert buf("issueArb.highArb.io_out_bits_task_sourceId") == source
                assert requests[source] == lines[2]
                _, _, mshr = allocations[2]
                assert released[(mshr, *set_tag[lines[2]])] < edge
                if not high_fires:
                    assert all(valid and wait for valid, wait, _ in slot_state[:2])
                high_fires.append(edge)

        if buf("io_out_valid") and buf("io_out_ready"):
            source = buf("io_out_bits_sourceId")
            assert source in ingress and source not in issued, (edge, "duplicate issue", source)
            issued[source] = edge
        if buf("chosenQ.io_deq_valid") and buf("chosenQ.io_deq_ready"):
            source = buf("chosenQ.io_deq_bits_bits_task_sourceId")
            slot = buf("chosenQ.io_deq_bits_idOH")
            retired = issued.get(source) == edge
            assert source in acquires and slot == 1 << tuple(acquires).index(source)
            assert retired or not slot_state[slot.bit_length() - 1][0], (edge, "unexpected cancel", source)
            dequeues.append((edge, source, retired))

        for channel in ("tx_req", "tx_rsp"):
            if chi(channel + "_flitv"):
                assert credits[channel] > 0 and chi("tx_linkactivereq") and chi("tx_linkactiveack")
                credits[channel] -= 1
        if chi("tx_req_flitv"):
            req = chi("tx_req_flit")
            line, txn = _bits(req, 72, 48), _bits(req, 26, 12)
            assert (line in lines and line not in reads and txn not in live
                    and _bits(req, 62, 7) == 0x26 and _bits(req, 69, 3) == 6), (edge, hex(req))
            assert next(source for source, addr in gets.items() if addr == line) in issued
            reads[line] = [txn, _bits(req, 15, 11), len(reads) + 1, 0]
            live[txn] = [line, 0]
        rx_valid, rx_txn, rx_id = (int(pin.value) for pin in rx_pins)
        if rx_valid:
            owners = [txn for txn in live if txn & 0x1FF == rx_txn]
            assert len(owners) == 1, (edge, "RXDAT identity", rx_txn, live)
            line, count = live[owners[0]]
            assert count < reads[line][3] and rx_id == 2 * count, (edge, "RXDAT order", line, rx_id)
            live[owners[0]][1] += 1
        if chi("tx_rsp_flitv"):
            rsp = chi("tx_rsp_flit")
            assert (_bits(rsp, 38, 5), _bits(rsp, 4, 11)) == (2, 2)
            dbid = _bits(rsp, 26, 12)
            owners = [txn for txn, (line, _) in live.items() if reads[line][2] == dbid]
            assert len(owners) == 1 and dbid not in compacks, (edge, "CompAck identity", dbid, live)
            _, count = live.pop(owners[0])
            assert count == 2
            compacks[dbid] = edge

        ack_slot = None
        if pending_e is not None:
            sink = grants[pending_e][0]
            assert tl("e", "valid") and tl("e", "bits_sink") == sink
            ack_slot = bind(f"grantBuf.inflightGrant_{sink}_valid")
            assert int(ack_slot.value) and pending_e not in acknowledged
            acknowledged[pending_e] = edge
            pending_e = None
        if tl("d", "valid") and tl("d", "ready"):
            actual = tuple(tl("d", "bits_" + field)
                           for field in ("opcode", "param", "source", "sink", "denied", "corrupt", "data"))
            source = actual[2]
            assert source in issued and len(delivered[source]) < 2, (edge, "unowned or duplicate D", actual)
            line = requests[source]
            beat = len(delivered[source])
            assert line in reads and reads[line][3] > beat
            _check_read_beat(actual, source, beat, backing[line], acquire=source in acquires)
            if beat == 0:
                captured_d[source] = actual
            delivered[source].append(edge)
            if source in acquires:
                grant = (actual[3], actual[1])
                assert 0 <= grant[0] < 16 and grants.setdefault(source, grant) == grant
                if beat == 1:
                    pending_e = source

        for channel in credits:
            credits[channel] += chi(channel + "_lcrdv")
        dut.Step(1)
        if ack_slot is not None:
            assert not int(ack_slot.value), (edge, "GrantAck did not free local sink")

    record_property("high_group_preedge_cycles", json.dumps({
        "a": accepted, "alloc": allocations, "will_free": [(k, v) for k, v in released.items()],
        "high": high_fires, "enq": enqueues, "deq": dequeues, "issue": issued,
        "req": reads, "compack": compacks, "d": delivered, "e": acknowledged,
    }))
    assert queued and high_fires and len(allocations) == 3, (allocations, high_fires, enqueues)
    assert accepted.keys() == ingress.keys() == issued.keys() == requests.keys()
    assert all(len(beats) == 2 for beats in delivered.values()) and acknowledged.keys() == acquires.keys()
    assert reads.keys() == set(lines) and len(compacks) == 3 and not live and pending_e is None
    assert all(not int(entry[0].value) for entry in slots + mshrs)
    assert not buf("chosenQ.io_deq_valid") and dut.GetXClock().GetHalfTick() == 2700
    assert 1349 - max(acknowledged.values()) >= 24
    assert sorted(source for _, source, retired in dequeues if retired) == sorted(acquires)
    third = list(acquires)[2]
    actual = captured_d[third]
    with pytest.raises(AssertionError, match="D source mismatch"):
        _check_read_beat(actual, next(iter(acquires)), 0, backing[lines[2]], acquire=True)
    with pytest.raises(AssertionError, match="D payload mismatch"):
        _check_read_beat(actual, third, 0, backing[lines[0]], acquire=True)


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.parametrize("history", ["parent-0", "parent-8", "released", "slice-two-high-address"])
def test_get_same_line_probe(coupled_l2_native_dut, record_property, history):
    """Compare a Get against a dirty T owner with a Get after TtoN ReleaseAck."""
    # The positive histories replay the 076 vectors without modifying a pin.
    # The release control uses the signed CopyBack acquisition and first
    # release through ReleaseAck, then presents the independent ICache Get.
    held = history != "released"
    high_address = history == "slice-two-high-address"
    address = 0xe1000180 if high_address else 0x80200100
    # Frozen CoupledL2 bank routing uses the two bits above the 64-byte offset.
    lane = _bits(address, 6, 2)
    dirty_data = (1, 0)  # Peer wrote 1 to the first beat and kept the zero-filled second.
    wb_source = 0x40 | 17
    get_edge = 1105
    prefix_edges = 1086
    if held:
        if high_address:
            parent_dir = WORKSPACE / "operator_inputs" / "get-probe-slice2-20261218"
            index_sha = "a65e2fd7762cca03a14d463a607bc2ed284fcdce5cdcdb727f6a6247dcfbde78"
            hold = "8"
        else:
            parent_dir = WORKSPACE / "operator_inputs" / "get-probe-20261218"
            index_sha = "6f8479449bb2a7b5b2a587d51c34121100efd2071fb2c31a0b9ea15ec07092c1"
            hold = history.removeprefix("parent-")
        index = json.loads(_read_bound(parent_dir / "index.json", index_sha))
        case = index[hold]
        vector_sha, fst_sha, edges = case["vector"], case["fst"], case["edges"]
        with (parent_dir / f"{hold}.fst").open("rb") as source_file:
            assert hashlib.file_digest(source_file, "sha256").hexdigest() == fst_sha
        vector = json.loads(_read_bound(parent_dir / f"{hold}-inputs.json", vector_sha))
        assert vector["edges"] == edges
        if high_address:
            assert edges == 1200
            assert all(0 <= int(edge) < edges for edge in vector["changes"])
        stop_replay = edges
    else:
        vector_sha, fst_sha, _ = COPYBACK_INPUTS[0]
        vector = json.loads(_read_bound(COPYBACK_DIR / "0-inputs.json", vector_sha))
        stop_replay = 1094  # Stop before the second acquire in CopyBack.
        edges = get_edge + 96
    assert vector["source"] == fst_sha
    record_property("source_vector_sha256", vector_sha)
    record_property("source_fst_sha256", fst_sha)
    changes = {int(edge): delta for edge, delta in vector["changes"].items()
               if int(edge) < stop_replay}

    dut = coupled_l2_native_dut
    ports = dut.GetXPort()
    pins = {name: ports.Get(name) for name in ports.GetKeys()}
    inputs = {name for name, pin in pins.items() if name != "clock" and pin.IsInIO()}
    widths = {row["name"]: int(row["width"])
              for row in csv.DictReader(_read_bound(PORTS, PORTS_SHA).splitlines())
              if row["direction"] == "input" and row["name"] != "clock"}
    assert len(widths) == 150 and widths.keys() == changes[0].keys()
    widths.update(dict.fromkeys(KEYWORD_INPUTS, 1))
    changes[0].update(dict.fromkeys(KEYWORD_INPUTS, 0))
    assert len(inputs) == 154 and inputs == widths.keys() == changes[0].keys()
    assert [delta["reset"] for delta in changes.values() if "reset" in delta] == [1, 0]

    def value(name):
        return int(pins[name].value)

    def tl(channel, name):
        return value(f"auto_in_{lane}_{channel}_{name}")

    def fields(channel, names):
        return tuple(tl(channel, "bits_" + name) for name in names)

    def drive(channel, valid, names, bits):
        pins[f"auto_in_{lane}_{channel}_valid"].ImmSet(int(valid))
        for name, data in zip(names, bits, strict=True):
            pins[f"auto_in_{lane}_{channel}_bits_{name}"].ImmSet(data)

    slice_path = f"{TOP}.slices_{lane}."
    handles = {}

    def internal(name):
        if name not in handles:
            handles[name] = dut.GetInternalSignal(slice_path + name)
            assert handles[name] is not None, f"native probe binding missing: {name}"
        return int(handles[name].value)

    def transfer(path):
        return internal(path + ".io_out_valid") and internal(path + ".io_out_ready")

    def check_probe(observed_lane, actual):
        assert observed_lane == lane, "B lane mismatch"
        opcode, param, observed_address, data = actual
        assert observed_address == address, "B address mismatch"
        assert (opcode, param, data) == (6, 1, 0), "B Probe toB and alias"

    a_fields = ("opcode", "param", "size", "source", "address", "user_reqSource",
                "user_alias", "user_vaddr", "user_needHint", "corrupt")
    d_fields = ("opcode", "param", "source", "sink", "denied", "corrupt", "data")
    c_fields = ("opcode", "param", "size", "source", "address", "data", "corrupt")
    get = (4, 0, SIZE, GET_SOURCE, address, 1, 0, 0, 0, 0)
    c_bits = (5, 0) if held else (7, 1)  # ProbeAckData TtoB / ReleaseData TtoN.
    tag, cache_set = address >> 18, (address >> 8) & 0x3FF
    source_arb = "mshrCtl.source_b_arb"
    issue_arb = "mshrCtl.sourceB.issueArb"
    channels = ("tx_req", "tx_rsp", "rx_dat")
    credits = dict.fromkeys(channels, 0)
    events = {name: [] for name in ("acquire", "grant", "e", "get", "d", "release_ack",
                                      "b", "c", "mshr_arb", "issue_arb", "sink_c",
                                      "mshr_c", "mshr_free", *channels)}
    forbidden = [f"auto_in_{other_lane}_{channel}_valid"
                 for other_lane in range(4) if other_lane != lane for channel in "abcde"]
    forbidden += ["auto_mmioBridge_mmio_in_a_valid", "auto_mmioBridge_mmio_in_d_valid",
                  LINK + "rx_snp_flitv", LINK + "rx_rsp_flitv", LINK + "tx_dat_flitv"]
    read_txn = grant_sink = probe_mshr = None
    if high_address:
        read_entry = None
        events["slice_req"] = []
        events["slice_rx_dat"] = []
    permission = "N"

    for edge in range(edges):
        for name, data in changes.get(edge, {}).items():
            assert 0 <= data < 1 << widths[name], (edge, name)
            pins[name].ImmSet(data)

        if not held and edge >= stop_replay:
            drive("a", edge >= get_edge and not events["get"], a_fields, get)
        dut.RefreshComb()
        if value("reset"):
            dut.Step(1)
            continue

        assert not any(map(value, forbidden)), (edge, "unexpected lane or CHI transaction")
        if high_address and internal("io_out_tx_req_valid") and internal("io_out_tx_req_ready"):
            assert events["acquire"] and not events["slice_req"]
            read_entry = internal("io_out_tx_req_bits_txnID")
            assert 0 <= read_entry < 1 << 8
            events["slice_req"].append(edge)
        for channel in channels:
            if value(LINK + channel + "_flitv"):
                direction = channel[:2]
                assert value(LINK + direction + "_linkactivereq")
                assert value(LINK + direction + "_linkactiveack")
                assert credits[channel] > 0, (edge, channel)
                credits[channel] -= 1
                flit = value(LINK + channel + "_flit")
                i = len(events[channel])
                assert not events["e"], (edge, "unexpected CHI traffic after the cache fill", channel)
                if channel == "tx_req":
                    assert i == 0 and events["acquire"]
                    assert (_bits(flit, 62, 7), _bits(flit, 72, 48), _bits(flit, 69, 3),
                            _bits(flit, 15, 11)) == (7, address, SIZE, 0)
                    read_txn = _bits(flit, 26, 12)
                    if high_address:
                        # Frozen setSliceID prepends MMIO=0, bank, stash=0 to the entry.
                        assert read_entry is not None and read_txn == (lane << 9) | read_entry
                        assert read_txn == 1024, "CHI identity disagrees with bound parent history"
                elif channel == "rx_dat":
                    assert read_txn is not None and i < 2
                    assert (_bits(flit, 4, 11), _bits(flit, 15, 11), _bits(flit, 26, 12),
                            _bits(flit, 38, 11), _bits(flit, 65, 12)) == (0, 2, read_txn, 2, 0)
                    assert (_bits(flit, 49, 4), _bits(flit, 53, 2), _bits(flit, 55, 3),
                            _bits(flit, 79, 2)) == (4, 0, 2, 2 * i)
                    assert (_bits(flit, 98, 32), _bits(flit, 130, 256), _bits(flit, 386, 32),
                            _bits(flit, 418, 4)) == (0xFFFFFFFF, 0, _odd_byte_check(0), 0)
                else:
                    assert i == 0 and len(events["rx_dat"]) == 2
                    assert (_bits(flit, 4, 11), _bits(flit, 15, 11), _bits(flit, 26, 12),
                            _bits(flit, 38, 5)) == (2, 0, 0, 2)
                events[channel].append(edge)
            credits[channel] += value(LINK + channel + "_lcrdv")

        if high_address and internal("io_out_rx_dat_valid"):
            beat = len(events["slice_rx_dat"])
            assert beat < len(events["rx_dat"])
            assert internal("io_out_rx_dat_bits_txnID") == read_entry
            assert internal("io_out_rx_dat_bits_dataID") == 2 * beat
            events["slice_rx_dat"].append(edge)

        if tl("a", "valid") and tl("a", "ready"):
            actual = fields("a", a_fields)
            is_acquire = actual[0] == 6 if high_address else edge < prefix_edges
            if is_acquire:
                assert not events["acquire"] and actual == (
                    6, 1, SIZE, ACQUIRE_SOURCE, address, 3, 0, address >> 6, 1, 0
                ), (edge, actual)
                events["acquire"].append(edge)
            else:
                assert not events["get"] and actual == get, (edge, actual)
                assert permission == ("T" if held else "N")
                assert events["e"] and bool(events["release_ack"]) != held
                events["get"].append(edge)

        if tl("e", "valid"):
            assert not events["e"] and len(events["grant"]) == 2
            assert tl("e", "bits_sink") == grant_sink and events["tx_rsp"]
            permission = "T"
            events["e"].append(edge)

        probe_phase = bool(events["e"]) if high_address else edge >= prefix_edges
        if probe_phase:
            if transfer(source_arb):
                assert held and events["get"] and not events["mshr_arb"], (edge, events)
                slots = [i for i in range(16)
                         if internal(f"{source_arb}.io_in_{i}_valid")
                         and internal(f"{source_arb}.io_in_{i}_ready")]
                assert len(slots) == 1, (edge, slots)
                probe_mshr = f"mshrCtl.mshrs_{slots[0]}"
                assert tuple(internal(source_arb + ".io_out_bits_" + name)
                             for name in ("tag", "set", "opcode", "param")) == (tag, cache_set, 6, 1)
                groups = [name for name in ("lowArb", "highArb") if transfer(source_arb + "." + name)]
                assert groups == ["lowArb" if slots[0] < 8 else "highArb"]
                events["mshr_arb"].append((edge, slots[0], groups[0]))

            b_fire = bool(tl("b", "valid") and tl("b", "ready"))
            assert b_fire == bool(transfer(issue_arb)), (edge, "B and SourceB handshakes")
            if b_fire:
                assert held and permission == "T" and events["mshr_arb"] and not events["b"]
                assert events["mshr_arb"][0][0] < edge
                observed = fields("b", ("opcode", "param", "address", "data"))
                check_probe(lane, observed)
                opcode, param, observed_address, data = observed
                with pytest.raises(AssertionError, match="B address mismatch"):
                    check_probe(lane, (opcode, param, observed_address ^ (1 << 8), data))
                with pytest.raises(AssertionError, match="Probe toB"):
                    check_probe(lane, (opcode, 2, observed_address, data))
                if high_address:
                    with pytest.raises(AssertionError, match="B lane mismatch"):
                        check_probe(0, observed)
                    with pytest.raises(AssertionError, match="B address mismatch"):
                        check_probe(lane, (opcode, param, observed_address & ((1 << 31) - 1), data))
                groups = [name for name in ("lowArb", "highArb") if transfer(issue_arb + "." + name)]
                assert len(groups) == 1
                events["issue_arb"].append((edge, groups[0]))
                events["b"].append(edge)
            elif tl("b", "valid"):
                pytest.fail(f"unexpected B backpressure at edge {edge}")

        if tl("c", "valid") and tl("c", "ready"):
            assert permission == "T" and len(events["c"]) < 2
            if held:
                assert events["b"] and events["b"][0] < edge
            else:
                assert not events["get"]
            assert fields("c", c_fields) == (*c_bits, SIZE, wb_source, address,
                                             dirty_data[len(events["c"])], 0)
            events["c"].append(edge)
            if len(events["c"]) == 2:
                permission = "B" if held else "N"

        if probe_phase and internal("sinkC.io_resp_valid"):
            assert held and probe_mshr and events["c"][-1:] == [edge], (edge, events)
            i = len(events["sink_c"])
            assert i < 2
            assert tuple(internal("sinkC.io_" + name) for name in (
                "resp_set", "resp_tag", "resp_respInfo_opcode", "resp_respInfo_param",
                "resp_respInfo_last", "resp_respInfo_denied", "resp_respInfo_corrupt",
            )) == (cache_set, tag, 5, 0, i, 0, 0)
            events["sink_c"].append(edge)
        if probe_mshr:
            if internal(probe_mshr + ".io_resps_sinkC_valid"):
                assert events["sink_c"][-1:] == [edge], (edge, "wrong MSHR C delivery")
                events["mshr_c"].append(edge)
            if (internal(probe_mshr + ".io_status_valid")
                    and internal(probe_mshr + ".io_msInfo_bits_willFree")):
                assert len(events["mshr_c"]) == 2 and not events["mshr_free"]
                events["mshr_free"].append(edge)

        if tl("d", "valid") and tl("d", "ready"):
            actual = fields("d", d_fields)
            opcode, param, source, sink, denied, corrupt, data = actual
            assert (denied, corrupt) == (0, 0)
            if opcode == 5:
                assert len(events["grant"]) < 2 and len(events["rx_dat"]) == 2
                if high_address:
                    assert len(events["slice_rx_dat"]) == 2
                assert (param, source, data) == (0, ACQUIRE_SOURCE, 0)
                if not events["grant"]:
                    grant_sink = sink
                    if high_address:
                        # E retires the local sink. The parent recorded outer sink 256.
                        assert grant_sink == 0
                assert sink == grant_sink
                events["grant"].append(edge)
            elif opcode == 6:
                assert not held and len(events["c"]) == 2 and not events["release_ack"]
                assert (param, source) == (0, wb_source)
                events["release_ack"].append(edge)
            else:
                index = len(events["d"])
                assert events["get"] and index < 2 and permission == ("B" if held else "N")
                # D has no public size field. The line-sized A and exact beat count bind it.
                _check_read_beat(actual, GET_SOURCE, index, dirty_data, acquire=False)
                if index == 0:
                    with pytest.raises(AssertionError, match="D payload mismatch"):
                        _check_read_beat((*actual[:-1], 0), GET_SOURCE, index, dirty_data, acquire=False)
                    with pytest.raises(AssertionError, match="D source mismatch"):
                        _check_read_beat(actual, ACQUIRE_SOURCE, index, dirty_data, acquire=False)
                events["d"].append(edge)

        dut.Step(1)

    assert {name: len(events[name]) for name in (
        "acquire", "grant", "e", "get", "c", "d", *channels
    )} == {"acquire": 1, "grant": 2, "e": 1, "get": 1, "c": 2, "d": 2,
           "tx_req": 1, "tx_rsp": 1, "rx_dat": 2}, events
    if held:
        assert len(events["b"]) == len(events["mshr_arb"]) == len(events["issue_arb"]) == 1
        assert events["c"] == events["sink_c"] == events["mshr_c"]
        assert len(events["mshr_free"]) == 1 and events["mshr_free"][0] >= events["c"][-1]
        assert not internal(probe_mshr + ".io_status_valid")
    else:
        assert len(events["release_ack"]) == 1
        assert not any(events[name] for name in ("b", "mshr_arb", "issue_arb", "sink_c", "mshr_c"))
    if high_address:
        assert len(events["slice_req"]) == 1 and len(events["slice_rx_dat"]) == 2
        assert not events["release_ack"] and permission == "B"
        assert not internal(f"grantBuf.inflightGrant_{grant_sink}_valid")
        assert not any(tl(channel, "valid") for channel in "abcde")
        record_property("slice2_probe_identity", json.dumps({
            "lane": lane, "address": hex(address), "read_txnid": read_txn,
            "slice_read_entry": read_entry, "local_sink": grant_sink,
            "b_wait": 0, "b_to_first_c_cycles": events["c"][0] - events["b"][0],
            "remaining_link_credits": credits,
        }))
    assert events["d"][-1] + 30 < edges and dut.GetXClock().GetHalfTick() == 2 * edges
    record_property("same_line_get_probe_edges", json.dumps(events))
